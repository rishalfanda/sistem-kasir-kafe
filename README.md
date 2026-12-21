# Kopiku — Sistem Kasir Kafe

Kopiku adalah aplikasi kasir berbasis web untuk satu komputer. Kasir bisa mencatat pesanan, menghitung kembalian, mencetak struk, dan melihat penjualan harian. Aplikasi berjalan lokal dengan Python dan SQLite, tanpa paket tambahan atau koneksi internet setelah proyek disalin.

[Menjalankan proyek](#menjalankan-proyek) · [Fitur](#fitur) · [Contoh transaksi](#contoh-transaksi) · [Pengujian](#pengujian)

![Kasir Kopiku dengan katalog menu dan pesanan lima item untuk meja 07 setelah diskon 10%](docs/screenshots/kasir.png)

## Menjalankan proyek

Siapkan **Python 3.11 atau lebih baru** dan browser modern. Gunakan Git untuk menyalin repositori, atau unduh dan ekstrak ZIP dari GitHub.

1. Salin repositori dan masuk ke folder proyek. Jika menggunakan ZIP, buka terminal langsung di folder yang berisi `app.py`.

   ```sh
   git clone https://github.com/rishalfanda/sistem-kasir-kafe.git
   cd sistem-kasir-kafe
   ```

2. Jalankan server lokal.

   ```sh
   python app.py
   ```

   Jika perintah `python` tidak tersedia, coba `py -3 app.py` di Windows atau `python3 app.py` di macOS dan Linux.

3. Buka [http://127.0.0.1:8765](http://127.0.0.1:8765) di komputer yang sama. Saat pertama dijalankan, Kopiku membuat database `data/kopiku.sqlite3` dengan 16 menu contoh. Biarkan terminal terbuka selama aplikasi digunakan.

4. Tekan **Ctrl+C** di terminal untuk menghentikan server.

## Fitur

| Menu | Yang bisa dilakukan |
| --- | --- |
| **Kasir** | Cari dan urutkan produk, filter kategori, ubah jumlah item, dan terapkan diskon persentase. |
| **Pesanan** | Pilih makan di tempat atau bawa pulang. Nama pelanggan dan nomor meja bisa dikosongkan. |
| **Pembayaran** | Hitung kembalian tunai, catat pembayaran QRIS atau kartu, lalu cetak struk lewat browser. |
| **Riwayat** | Cari transaksi berdasarkan tanggal, lihat rincian harga saat transaksi, dan cetak ulang struk. |
| **Laporan** | Lihat penjualan setelah diskon, jumlah transaksi, total diskon, rincian per metode pembayaran, dan jumlah produk terjual. |
| **Kelola Menu** | Tambah atau edit produk, atur kategori dan harga, pilih foto yang tersedia, dan tandai menu yang habis. |

> **QRIS dan kartu memerlukan konfirmasi manual.** Proses pembayaran melalui QRIS kafe atau mesin EDC. Pastikan pembayaran berhasil sebelum mencatatnya di Kopiku.

## Contoh transaksi

Untuk mencoba kasir tanpa memengaruhi laporan kafe, jalankan server dengan database latihan terpisah lalu buka [http://127.0.0.1:8766](http://127.0.0.1:8766).

```sh
python app.py --port 8766 --db data/latihan.sqlite3
```

1. Di **Kasir**, pilih 2 Es Kopi Susu, 1 Matcha Latte, 1 Butter Croissant, dan 1 Chicken Sandwich. Dengan harga bawaan, subtotalnya **Rp124.000**.
2. Klik **Pelanggan Umum** untuk mengisi meja 07. Pilih **Tambah Diskon** dan terapkan 10%. Totalnya menjadi **Rp111.600**.
3. Pilih **Bayar Pesanan → Tunai**, masukkan Rp120.000, lalu klik **Selesaikan**. Kembaliannya **Rp8.400**.
4. Pilih **Cetak Struk** atau buka **Riwayat** untuk melihat transaksi yang tersimpan.

| Pesanan | Struk tunai | Laporan harian |
| :---: | :---: | :---: |
| ![Rincian lima item dan diskon meja 07](docs/screenshots/pesanan.png) | ![Struk pembayaran tunai dengan kembalian Rp8.400](docs/screenshots/struk.png) | ![Laporan tiga transaksi simulasi dengan total penjualan Rp241.600](docs/screenshots/laporan.png) |

*Semua gambar memakai data contoh. Laporan mencakup transaksi tunai di atas serta dua simulasi pembayaran lain melalui QRIS dan kartu.*

## Data dan akses

- Keranjang tersimpan sementara di tab browser. Menu dan transaksi selesai tersimpan di SQLite. Perubahan harga menu tidak mengubah struk lama.
- Harga menggunakan rupiah bulat dan sudah dianggap final. Potongan diskon dibulatkan ke bawah. Aplikasi tidak menambahkan pajak atau biaya layanan.
- Server hanya menerima koneksi dari komputer yang menjalankannya (`127.0.0.1`). Aplikasi belum memiliki login atau pembatasan peran. Gunakan di komputer yang aksesnya terkontrol.
- Untuk membuat cadangan, hentikan server dan salin file database ke lokasi aman. Folder `data/` diabaikan oleh Git. Jangan unggah database, struk pelanggan, atau data kartu ke repositori.

## Pengujian

Jalankan tes dari folder proyek. Tes menggunakan database sementara sehingga riwayat penjualan lokal tetap terpisah.

```sh
python -m unittest -v
```

Tes mencakup perhitungan tunai, validasi input, konfirmasi pembayaran, permintaan pembayaran berulang, perubahan harga, dan menu habis.

## Desain dan aset

Tampilan terinspirasi dari [Cashiez di Dribbble](https://dribbble.com/shots/17339977-Cashiez-POS-System-of-Coffee-Shop). Ikon menggunakan SVG. [Foto menu contoh](static/menu.png) dibuat dengan ImageGen dan disusun dalam grid 4 × 4. Lihat [prompt pembuatan foto](docs/foto-menu.md).
