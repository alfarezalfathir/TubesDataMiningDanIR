import os
import re
from collections import Counter
from pypdf import PdfReader
import docx2txt
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

# Load sekali di awal biar gak ngulang tiap file
_stemmer = StemmerFactory().create_stemmer()
_stopwords = set(StopWordRemoverFactory().get_stop_words())
EXT_DIDUKUNG = (".txt", ".pdf", ".docx", ".doc")


# Mengambil daftar nama file yang didukung di folder (mengabaikan file temp Word ~$...)
def list_dokumen(folder_path: str) -> list[str]:
    if not os.path.isdir(folder_path):
        return []
    return [
        f
        for f in sorted(os.listdir(folder_path))
        if f.lower().endswith(EXT_DIDUKUNG) and not f.startswith("~$")
    ]


# Membaca isi teks satu file sesuai ekstensinya (.txt, .pdf, .docx, atau fallback .doc)
def baca_dokumen(file_path: str) -> str:
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"File tidak ditemukan: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    if ext == ".pdf":
        reader = PdfReader(file_path)
        return "\n".join((p.extract_text() or "") for p in reader.pages).strip()
    if ext == ".docx":
        return (docx2txt.process(file_path) or "").strip()
    if ext == ".doc":
        try:
            import pythoncom
            import win32com.client

            pythoncom.CoInitialize()
            word = doc = None
            try:
                word = win32com.client.Dispatch("Word.Application")
                word.Visible = False
                doc = word.Documents.Open(os.path.abspath(file_path), ReadOnly=True)
                return (doc.Content.Text or "").replace("\r", "\n").strip()
            finally:
                if doc:
                    doc.Close(False)
                if word:
                    word.Quit()
                pythoncom.CoUninitialize()
        except Exception as exc:
            raise RuntimeError(f"Gagal baca .doc (pakai .docx / pywin32 + MS Word): {exc}")
    raise ValueError(f"Ekstensi tidak didukung: {ext}")


# Menjalankan 4 tahap preprocessing + rekap frekuensi kata dasar untuk 1 teks
def preprocess_teks(teks: str) -> dict:
    # 1. Case folding: ubah ke huruf kecil, buang tanda baca/angka/simbol, rapikan spasi
    case_folding = re.sub(r"\s+", " ", re.sub(r"[^a-z\s]", " ", (teks or "").lower())).strip()

    # 2. Tokenizing: pecah teks bersih menjadi daftar kata (token)
    tokens = case_folding.split() if case_folding else []

    # 3. Filtering: buang stopword bahasa Indonesia (kata umum seperti 'yang', 'dan', 'di')
    filtered = [t for t in tokens if t not in _stopwords]

    # 4. Stemming: kembalikan kata berimbuhan ke kata dasar (Nazief & Adriani via Sastrawi)
    stemmed = [_stemmer.stem(t) for t in filtered]

    # Hitung frekuensi tiap kata dasar untuk kebutuhan TF/DF di tahap berikutnya
    hitung = dict(Counter(stemmed))

    return {
        "teks_asli": teks,
        "case_folding": case_folding,
        "tokenizing": tokens,
        "filtering": filtered,
        "stemming": stemmed,
        "pasangan_stemming": [{"sebelum": a, "sesudah": b} for a, b in zip(filtered, stemmed)],
        "jumlah_kata_dasar_per_term": hitung,
        "total_kata_dasar": len(stemmed),
        "jumlah_kata_dasar_unik": len(hitung),
    }


# Memproses semua file di folder secara batch; error 1 file tidak mematikan file lain
def proses_folder(folder_path: str = "dokumen_uji") -> list[dict]:
    hasil = []
    for nama in list_dokumen(folder_path):
        path = os.path.join(folder_path, nama)
        try:
            pre = preprocess_teks(baca_dokumen(path))
            hasil.append({"nama_file": nama, "path_file": path, "status": "ok", "error": None, **pre})
        except Exception as exc:
            hasil.append({"nama_file": nama, "path_file": path, "status": "error", "error": str(exc)})
    return hasil


if __name__ == "__main__":
    folder = "dokumen_uji"
    print(f"Jumlah file terdeteksi di '{folder}': {len(list_dokumen(folder))}")
    for item in proses_folder(folder):
        print("\n" + "=" * 60)
        print(f"File   : {item['nama_file']} [{item['status']}]")
        if item["status"] != "ok":
            print(f"Error  : {item['error']}")
            continue
        print(f"Tokens : {item['tokenizing']}")
        print(f"Filter : {item['filtering']}")
        print(f"Stem   : {item['stemming']}")
        print(f"Count  : {item['jumlah_kata_dasar_per_term']}")
        print(f"Total  : {item['total_kata_dasar']} (unik: {item['jumlah_kata_dasar_unik']})")