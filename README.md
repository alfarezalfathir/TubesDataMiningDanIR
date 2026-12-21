
# Sistem Temu Balik Informasi (Vector Space Model & TF-IDF)

Aplikasi temu balik dokumen berbahasa Indonesia berbasis Vector Space Model (VSM) dengan pembobotan TF-IDF dan Cosine Similarity. Proyek ini disusun untuk memenuhi Tugas Besar mata kuliah Data Mining dan Information Retrieval.

## Fitur Utama

1. **Pembacaan Dokumen Multi-Format (`backend.py`)**
   - Membaca daftar file dalam direktori dan mengabaikan file temporary Microsoft Word (`~$`).
   - Mengekstrak teks dari format `.txt`, `.pdf`, `.docx`, serta dukungan fallback `.doc` pada lingkungan Windows.
2. **Praproses Teks Bahasa Indonesia (`backend.py`)**
   - Case folding (konversi huruf kecil dan pembersihan karakter non-alfabet).
   - Tokenizing berdasarkan spasi.
   - Filtering (stopword removal) menggunakan daftar stopword Sastrawi.
   - Stemming menggunakan algoritma Nazief dan Adriani melalui library Sastrawi.
   - Perhitungan frekuensi kemunculan kata dasar per dokumen.
3. **Mesin Temu Balik dan Antarmuka Web (`app.py`)**
   - Pembobotan TF (mendukung mode Raw `f(t,d)` dan Log `1 + log10(f(t,d))`), DF, dan IDF (`log10(N / DF)`).
   - Perhitungan kemiripan antara query dan dokumen menggunakan Cosine Similarity.
   - Antarmuka interaktif berbasis Streamlit yang menampilkan hasil pencarian, detail praproses, matriks TF-IDF, dan status pembacaan dokumen.

## Struktur Direktori

```text
DataMiningTubes/
├── backend.py          # Modul ekstraksi dokumen dan praproses teks
├── app.py              # Modul perhitungan TF-IDF, VSM, dan antarmuka Streamlit
├── dokumen_uji/        # Folder korpus utama untuk pengujian sistem
├── dokumen_cadangan/   # Folder cadangan dokumen (misal file .doc terpisah)
├── requirements.txt    # Daftar dependensi Python
├── .gitignore          # Konfigurasi pengecualian file Git
└── README.md           # Dokumentasi proyek
```

## Library yang Digunakan

* **Backend (`backend.py`):** `Sastrawi`, `pypdf`, `docx2txt`, serta `pywin32` (opsional, untuk membaca file `.doc` lama di Windows).
* **Frontend & IR Engine (`app.py`):** `streamlit`, `pandas`.

## Cara Instalasi dan Menjalankan

1. **Clone repositori dan masuk ke direktori proyek**
   **Bash**

   ```shell
   git clone [https://github.com/alfarezalfathir/TubesDataMining.git](https://github.com/alfarezalfathir/TubesDataMining.git)
   cd TubesDataMining
   ```
2. **Buat dan aktifkan virtual environment**
   **PowerShell**

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. **Install semua library yang dibutuhkan**
   **PowerShell**

   ```powershell
   pip install Sastrawi pypdf docx2txt streamlit pandas
   ```

   *(Tambahkan `pip install pywin32` jika menggunakan Windows dan ingin membaca file `.doc`)*
4. **Jalankan pengujian backend (opsional)**
   **PowerShell**

   ```powershell
   python backend.py
   ```
5. **Jalankan aplikasi utama Streamlit**
   **PowerShell**

   ```powershell
   streamlit run app.py
   ```

   Aplikasi akan terbuka secara otomatis di browser melalui alamat `http://localhost:8501`.

## Catatan Penggunaan

* Pastikan tidak terdapat file duplikat dengan isi yang sama dalam dua format berbeda (misalnya `.doc` dan `.docx` sekaligus) di dalam folder `dokumen_uji/` agar nilai `N` dan `DF` pada perhitungan IDF tidak terhitung ganda.
* Pastikan mode rumus TF pada sidebar aplikasi (`Raw` atau `Log`) disesuaikan dengan acuan perhitungan manual pada laporan.
