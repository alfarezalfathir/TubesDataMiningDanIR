import math
import os
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

import backend

FOLDER_DEFAULT = str(Path(__file__).resolve().parent / "dokumen_uji")


# =====================================================================
# BAGIAN 1 - IR ENGINE (murni Python, tanpa Streamlit)
# =====================================================================

# TF (Term Frequency): bobot kemunculan term di satu dokumen
#   raw : TF = f(t,d)               -> jumlah kemunculan apa adanya
#   log : TF = 1 + log10(f(t,d))    -> peredam kata yang sangat sering muncul
def hitung_tf(jumlah_per_term: dict, mode: str = "raw") -> dict:
    if mode == "log":
        return {t: 1 + math.log10(f) for t, f in jumlah_per_term.items() if f > 0}
    return {t: float(f) for t, f in jumlah_per_term.items() if f > 0}


# DF (Document Frequency): berapa banyak dokumen yang memuat term tersebut
def hitung_df(korpus: dict) -> dict:
    df = Counter()
    for jumlah_per_term in korpus.values():
        df.update(set(jumlah_per_term.keys()))
    return dict(df)


# IDF (Inverse Document Frequency): IDF = log10(N / DF)
# Term yang ada di semua dokumen (DF = N) bernilai 0 -> tidak membedakan dokumen
def hitung_idf(df: dict, n_dokumen: int) -> dict:
    return {t: math.log10(n_dokumen / d) for t, d in df.items()}


# Bobot TF-IDF: W(t,d) = TF(t,d) x IDF(t). Term di luar kosakata korpus diabaikan
def hitung_bobot(tf: dict, idf: dict) -> dict:
    return {t: v * idf[t] for t, v in tf.items() if t in idf}


# Panjang (norma Euclidean) vektor: |v| = sqrt(sum(w^2))
def panjang_vektor(bobot: dict) -> float:
    return math.sqrt(sum(w * w for w in bobot.values()))


# Cosine similarity: cos(q,d) = (q . d) / (|q| x |d|). Bernilai 0 jika salah satu vektor nol
def cosine_similarity(q: dict, d: dict) -> tuple[float, float]:
    dot = sum(w * d[t] for t, w in q.items() if t in d)
    pq, pd_ = panjang_vektor(q), panjang_vektor(d)
    if pq == 0 or pd_ == 0:
        return dot, 0.0
    return dot, dot / (pq * pd_)


# Membangun indeks dari hasil backend: TF, DF, IDF, dan bobot TF-IDF tiap dokumen
def bangun_indeks(hasil_backend: list[dict], mode_tf: str = "raw") -> dict:
    dokumen_ok = [h for h in hasil_backend if h["status"] == "ok"]
    korpus = {h["nama_file"]: h["jumlah_kata_dasar_per_term"] for h in dokumen_ok}
    n = len(korpus)
    df = hitung_df(korpus)
    idf = hitung_idf(df, n) if n else {}
    tf = {nama: hitung_tf(c, mode_tf) for nama, c in korpus.items()}
    bobot = {nama: hitung_bobot(tf[nama], idf) for nama in korpus}
    return {
        "n": n,
        "mode_tf": mode_tf,
        "korpus": korpus,
        "df": df,
        "idf": idf,
        "tf": tf,
        "bobot": bobot,
        "panjang": {nama: panjang_vektor(b) for nama, b in bobot.items()},
        "teks_asli": {h["nama_file"]: h["teks_asli"] for h in dokumen_ok},
    }


# Memproses query (preprocessing yang sama dengan dokumen) lalu menghitung skor semua dokumen
def cari(query: str, indeks: dict) -> dict:
    pre = backend.preprocess_teks(query)
    jumlah_query = pre["jumlah_kata_dasar_per_term"]
    tf_q = hitung_tf(jumlah_query, indeks["mode_tf"])
    bobot_q = hitung_bobot(tf_q, indeks["idf"])
    tidak_dikenal = [t for t in tf_q if t not in indeks["idf"]]

    skor = []
    for nama, bobot_d in indeks["bobot"].items():
        dot, cos = cosine_similarity(bobot_q, bobot_d)
        skor.append(
            {
                "nama_file": nama,
                "dot": dot,
                "panjang_d": indeks["panjang"][nama],
                "cosine": cos,
            }
        )
    # Urut dari skor terbesar; jika sama, urut nama agar hasil konsisten
    skor.sort(key=lambda x: (-x["cosine"], x["nama_file"]))
    for i, s in enumerate(skor, start=1):
        s["peringkat"] = i

    return {
        "pre": pre,
        "tf_q": tf_q,
        "bobot_q": bobot_q,
        "panjang_q": panjang_vektor(bobot_q),
        "tidak_dikenal": tidak_dikenal,
        "skor": skor,
    }


# =====================================================================
# BAGIAN 2 - UI STREAMLIT
# =====================================================================

# Tanda tangan folder (nama + waktu ubah file) agar cache otomatis ter-refresh jika ada file berubah
def _signature_folder(folder: str) -> tuple:
    sig = []
    for nama in backend.list_dokumen(folder):
        try:
            sig.append((nama, os.path.getmtime(os.path.join(folder, nama))))
        except OSError:
            sig.append((nama, 0))
    return tuple(sig)


# Preprocessing (stemming Sastrawi cukup lambat) di-cache supaya tidak diulang tiap interaksi
@st.cache_data(show_spinner="Membaca & memproses dokumen...")
def muat_dokumen(folder: str, signature: tuple) -> list[dict]:
    return backend.proses_folder(folder)


def fmt(df: pd.DataFrame, desimal: int):
    return df.style.format(precision=desimal)


def tampil_status_dokumen(hasil: list[dict]):
    baris = []
    for h in hasil:
        ok = h["status"] == "ok"
        baris.append(
            {
                "Nama File": h["nama_file"],
                "Tipe": os.path.splitext(h["nama_file"])[1].lower(),
                "Status": "Berhasil" if ok else "Gagal",
                "Total Kata Dasar": h["total_kata_dasar"] if ok else None,
                "Kata Dasar Unik": h["jumlah_kata_dasar_unik"] if ok else None,
                "Keterangan": "" if ok else h["error"],
            }
        )
    st.dataframe(pd.DataFrame(baris), hide_index=True)


def tab_pencarian(indeks: dict, desimal: int):
    with st.form("form_query"):
        query = st.text_input(
            "Masukkan query pencarian",
            placeholder="contoh: stemming kata dasar bahasa indonesia",
        )
        st.form_submit_button("Cari", type="primary")

    if not query.strip():
        st.info("Ketik query lalu tekan Enter / tombol Cari untuk melihat ranking dokumen.")
        return

    hasil = cari(query, indeks)
    pre = hasil["pre"]

    st.subheader("Preprocessing Query")
    c1, c2 = st.columns(2)
    c1.markdown("**Case folding**")
    c1.code(pre["case_folding"] or "(kosong)", language=None)
    c2.markdown("**Tokenizing**")
    c2.code(str(pre["tokenizing"]), language=None)
    c3, c4 = st.columns(2)
    c3.markdown("**Filtering (stopword dihapus)**")
    c3.code(str(pre["filtering"]), language=None)
    c4.markdown("**Stemming (term query akhir)**")
    c4.code(str(pre["stemming"]), language=None)

    if hasil["tidak_dikenal"]:
        st.warning(
            "Term berikut tidak ada di kosakata dokumen, sehingga diabaikan: "
            + ", ".join(f"`{t}`" for t in hasil["tidak_dikenal"])
        )
    if not hasil["bobot_q"]:
        st.error(
            "Query tidak punya term yang berbobot (semua term hilang saat preprocessing, "
            "tidak ada di dokumen, atau IDF-nya 0). Semua skor menjadi 0."
        )

    st.subheader("Hasil Ranking (Cosine Similarity)")
    baris = []
    for s in hasil["skor"]:
        teks = indeks["teks_asli"][s["nama_file"]].replace("\n", " ")
        baris.append(
            {
                "Peringkat": s["peringkat"],
                "Dokumen": s["nama_file"],
                "Skor Cosine": s["cosine"],
                "Cuplikan Isi": (teks[:110] + "...") if len(teks) > 110 else teks,
            }
        )
    df_rank = pd.DataFrame(baris)
    st.dataframe(
        df_rank.style.format({"Skor Cosine": f"{{:.{desimal}f}}"}),
        hide_index=True,
        column_config={"Skor Cosine": st.column_config.ProgressColumn(
            "Skor Cosine", min_value=0.0, max_value=1.0, format=f"%.{desimal}f"
        )},
    )

    with st.expander("Detail perhitungan VSM (untuk dicocokkan dengan hitungan manual)"):
        nama_docs = list(indeks["bobot"].keys())
        term_q = sorted(hasil["tf_q"].keys())
        st.markdown("**Bobot term query pada tiap dokumen** &nbsp; (W = TF x IDF)")
        if term_q:
            rows = []
            for t in term_q:
                row = {
                    "Term": t,
                    "TF query": hasil["tf_q"][t],
                    "DF": indeks["df"].get(t, 0),
                    "IDF": indeks["idf"].get(t, float("nan")),
                    "W query": hasil["bobot_q"].get(t, float("nan")),
                }
                for n in nama_docs:
                    row[f"W {n}"] = indeks["bobot"][n].get(t, 0.0)
                rows.append(row)
            st.dataframe(fmt(pd.DataFrame(rows), desimal), hide_index=True)

        st.markdown("**Perhitungan cosine tiap dokumen**")
        st.caption(
            "cos(q,d) = (q . d) / (|q| x |d|), dengan |v| = akar dari jumlah kuadrat bobot. "
            f"Panjang vektor query |q| = {hasil['panjang_q']:.{desimal}f}"
        )
        rows = [
            {
                "Dokumen": s["nama_file"],
                "q . d": s["dot"],
                "|q|": hasil["panjang_q"],
                "|d|": s["panjang_d"],
                "Cosine": s["cosine"],
            }
            for s in hasil["skor"]
        ]
        st.dataframe(fmt(pd.DataFrame(rows), desimal), hide_index=True)


def tab_preprocessing(hasil_backend: list[dict]):
    ok = [h for h in hasil_backend if h["status"] == "ok"]
    if not ok:
        st.info("Belum ada dokumen yang berhasil diproses.")
        return
    nama = st.selectbox("Pilih dokumen", [h["nama_file"] for h in ok])
    h = next(x for x in ok if x["nama_file"] == nama)

    st.markdown("**1. Teks asli**")
    st.text_area("Teks asli", h["teks_asli"], height=120, disabled=True, label_visibility="collapsed")
    st.markdown("**2. Case folding**")
    st.code(h["case_folding"], language=None)
    st.markdown("**3. Tokenizing**")
    st.code(str(h["tokenizing"]), language=None)
    st.markdown("**4. Filtering (stopword removal)**")
    st.code(str(h["filtering"]), language=None)
    st.markdown("**5. Stemming (Nazief & Adriani / Sastrawi)**")
    st.dataframe(
        pd.DataFrame(h["pasangan_stemming"]).rename(columns={"sebelum": "Sebelum", "sesudah": "Kata Dasar"}),
        hide_index=True,
    )
    st.markdown("**Frekuensi kata dasar**")
    freq = pd.DataFrame(
        sorted(h["jumlah_kata_dasar_per_term"].items(), key=lambda x: (-x[1], x[0])),
        columns=["Kata Dasar", "Frekuensi"],
    )
    st.dataframe(freq, hide_index=True)


def tab_tfidf(indeks: dict, desimal: int):
    nama_docs = list(indeks["korpus"].keys())
    terms = sorted(indeks["df"].keys())
    ket = "TF = f(t,d)" if indeks["mode_tf"] == "raw" else "TF = 1 + log10 f(t,d)"
    st.caption(f"Jumlah dokumen N = {indeks['n']}  |  {ket}  |  IDF = log10(N / DF)  |  W = TF x IDF")

    st.markdown("**Tabel DF dan IDF**")
    st.dataframe(
        fmt(
            pd.DataFrame(
                {"Term": terms, "DF": [indeks["df"][t] for t in terms], "IDF": [indeks["idf"][t] for t in terms]}
            ),
            desimal,
        ),
        hide_index=True,
    )

    st.markdown("**Matriks TF** (term x dokumen)")
    tf_df = pd.DataFrame({n: [indeks["tf"][n].get(t, 0) for t in terms] for n in nama_docs}, index=terms)
    st.dataframe(fmt(tf_df, desimal))

    st.markdown("**Matriks bobot TF-IDF** (term x dokumen)")
    w_df = pd.DataFrame({n: [indeks["bobot"][n].get(t, 0.0) for t in terms] for n in nama_docs}, index=terms)
    st.dataframe(fmt(w_df, desimal))

    st.markdown("**Panjang vektor dokumen |d|**")
    st.dataframe(
        fmt(pd.DataFrame({"Dokumen": nama_docs, "|d|": [indeks["panjang"][n] for n in nama_docs]}), desimal),
        hide_index=True,
    )


def main():
    st.set_page_config(page_title="Sistem Temu Balik Informasi - VSM", layout="wide")
    st.title("Sistem Temu Balik Informasi")
    st.caption("Model Ruang Vektor (VSM) dengan pembobotan TF-IDF dan Cosine Similarity - Bahasa Indonesia")

    with st.sidebar:
        st.header("Pengaturan")
        folder = st.text_input("Folder dokumen", FOLDER_DEFAULT)
        mode_tf = st.radio(
            "Rumus TF",
            ["raw", "log"],
            format_func=lambda m: "Raw: f(t,d)" if m == "raw" else "Log: 1 + log10 f(t,d)",
            help="Pilih sama persis dengan rumus yang dipakai di hitungan manual (Anggota 3).",
        )
        desimal = st.slider("Angka di belakang koma", 2, 8, 4)
        if st.button("Muat ulang dokumen"):
            st.cache_data.clear()
            st.rerun()

    if not os.path.isdir(folder):
        st.error(f"Folder tidak ditemukan: {folder}")
        st.stop()

    hasil_backend = muat_dokumen(folder, _signature_folder(folder))
    if not hasil_backend:
        st.warning("Tidak ada file .txt / .pdf / .doc / .docx di folder ini.")
        st.stop()

    indeks = bangun_indeks(hasil_backend, mode_tf)
    gagal = [h for h in hasil_backend if h["status"] != "ok"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("File terdeteksi", len(hasil_backend))
    m2.metric("Berhasil diproses", indeks["n"])
    m3.metric("Gagal dibaca", len(gagal))
    m4.metric("Kosakata (term unik)", len(indeks["df"]))

    if gagal:
        st.warning(
            "Sebagian file gagal dibaca dan tidak ikut dihitung: "
            + ", ".join(f"{h['nama_file']}" for h in gagal)
        )
    if indeks["n"] == 0:
        tampil_status_dokumen(hasil_backend)
        st.stop()
    if indeks["n"] == 1:
        st.warning("Hanya 1 dokumen berhasil dibaca, IDF semua term = 0 sehingga skor selalu 0.")

    t1, t2, t3, t4 = st.tabs(["Pencarian", "Preprocessing", "TF-IDF", "Daftar Dokumen"])
    with t1:
        tab_pencarian(indeks, desimal)
    with t2:
        tab_preprocessing(hasil_backend)
    with t3:
        tab_tfidf(indeks, desimal)
    with t4:
        tampil_status_dokumen(hasil_backend)


if __name__ == "__main__":
    main()