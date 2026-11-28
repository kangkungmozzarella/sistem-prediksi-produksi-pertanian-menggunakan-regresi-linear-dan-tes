# Sistem Prediksi Produksi Pertanian: Regresi Linear vs Triple Exponential Smoothing

Aplikasi web Flask untuk membandingkan dua metode peramalan, **Regresi Linear** dan
**Triple Exponential Smoothing (Holt-Winters)**, pada data historis hasil produksi pertanian
Kabupaten Bener Meriah tahun 2015–2024 (240 observasi).

Model dilatih di notebook Jupyter. Hasilnya (metrik, prediksi, parameter model) disimpan ke
folder `outputs/`, lalu dibaca dan divisualisasikan oleh aplikasi web.

## Fitur

| Halaman | Isi |
|---|---|
| Dashboard | Ringkasan metrik dan grafik data historis dengan penanda periode uji |
| Dataset | Data mentah dari MySQL: unggah CSV, cari, urutkan, ekspor, hapus |
| Evaluasi model | MAE, MSE, RMSE, MAPE; grafik aktual vs prediksi; koefisien Regresi Linear; parameter α, β, γ TES |
| Data uji | Tabel 48 observasi uji beserta error tiap metode, bisa dicari dan diurutkan |
| Prediksi 2025–2029 | Proyeksi 60 bulan dari kedua metode, ringkasan per tahun, ekspor CSV |
| Pengguna | Kelola akun admin (password disimpan sebagai hash) |

## Struktur

```
├── app.py                               # Aplikasi Flask
├── Prediksi_Regresi_Linear_&_TES.ipynb  # Notebook pelatihan dan evaluasi model
├── data_produksi.csv                    # Data mentah
├── db/kopi-prediksi.sql                 # Skema MySQL + data awal + akun admin
├── outputs/
│   ├── data/            # Metrik, prediksi, data latih/uji (CSV/JSON)
│   ├── models/          # Model Regresi Linear (.pkl), scaler, parameter TES
│   └── visualizations/  # Figur Plotly (JSON) dari notebook
├── skema.html                           # Diagram alur algoritma
├── static/              # app.css, app.js, charts.js
└── templates/
```

## Menjalankan

Prasyarat: Python 3.10+, MySQL atau MariaDB (misalnya XAMPP).

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# Buat database dan data awal
mysql -u root -p < db/kopi-prediksi.sql

# Konfigurasi
copy .env.example .env          # Windows (cp di macOS / Linux), lalu isi SECRET_KEY dan DB_*

python app.py
```

Buka http://127.0.0.1:5000 dan masuk dengan `admin` / `admin`. Segera ganti password lewat
halaman **Pengguna**.

Halaman Dashboard, Evaluasi, Data uji, Prediksi, dan Tentang hanya membaca folder `outputs/`,
sehingga tetap bisa dibuka walau isi tabel dataset berubah. Jika data mentah diganti,
jalankan ulang notebook untuk memperbarui hasilnya.

## Metode

**Regresi Linear.** Fitur: indeks waktu, luas lahan, jumlah petani, dan bulan. Fitur numerik
distandardisasi dengan `StandardScaler`.

**Triple Exponential Smoothing.** Holt-Winters aditif dengan panjang musim 12. Parameter dicari
dengan L-BFGS-B dengan meminimalkan MSE pada data latih.

**Evaluasi.** Data dibagi berurutan menurut waktu, 80% latih (192) dan 20% uji (48).

| Metrik | Regresi Linear | TES |
|---|---:|---:|
| MAE | 36,89 | 0,32 |
| RMSE | 39,10 | 0,41 |
| MAPE | 77,56% | 0,62% |

## Catatan metodologi

Hal-hal berikut perlu diketahui sebelum memakai angka di atas sebagai kesimpulan:

1. **Error TES di data uji tidak setara dengan error Regresi Linear.** Di fungsi
   `triple_exponential_smoothing`, nilai pada titik *t* dihitung *setelah* level diperbarui
   memakai nilai aktual di titik *t* itu sendiri. Dengan α optimal = 0,99, hasilnya hampir sama
   dengan nilai aktual, sehingga MAPE hanya 0,62%. Evaluasi yang adil adalah peramalan dari akhir
   data latih (atau one-step-ahead yang hanya memakai data sampai *t−1*).
2. **Regresi Linear mengekstrapolasi.** Luas lahan di periode uji (sampai 1,28 ha) melampaui rentang
   data latih (maksimal 1,103 ha), dan produksi di data uji (31–83 ton) jauh di atas data latih
   (11–38 ton). R² data uji bernilai −4,23.
3. **Panjang musim.** Data berisi sekitar 24 observasi per tahun dengan tanggal tidak beraturan,
   sedangkan TES memakai panjang musim 12 observasi (setengah tahun, bukan satu tahun).
4. **Proyeksi 2025–2029.** Regresi Linear menahan luas lahan dan jumlah petani pada nilai terakhir
   (rata-rata sekitar 8 ton), sedangkan TES meneruskan tren 12 observasi terakhir secara linear
   (naik sampai sekitar 140 ton). Keduanya jauh dari rata-rata historis sekitar 25 ton.

## Teknologi

Python, Flask, PyMySQL, pandas, NumPy, scikit-learn, SciPy, Jupyter, Plotly.js.
