# Kopiku

Kasir kafe lokal untuk satu komputer. Memakai Python 3.11+ dengan SQLite bawaan. Tidak perlu memasang paket atau memakai CDN.

## Cara pakai

1. Di folder proyek, jalankan `python app.py`.
2. Buka [Kopiku](http://127.0.0.1:8765) di browser pada komputer yang sama. Biarkan terminal tetap berjalan.
3. Sesuaikan 16 menu contoh di **Kelola Menu**. Klik menu untuk mengganti nama, harga, kategori, foto atau status tersedia. Hilangkan centang ketersediaan jika habis.
4. Di **Kasir**, klik produk untuk menambahkan. Klik **Pelanggan Umum** untuk mengatur nama, jenis pesanan dan nomor meja. Sesuaikan kuantitas dan diskon bila perlu.
5. Klik **Bayar Pesanan**. Untuk tunai, isi jumlah diterima atau pilih **Uang pas**. Untuk QRIS atau kartu, proses pembayaran secara terpisah lalu periksa keberhasilannya sebelum konfirmasi. Aplikasi hanya mencatat pembayaran.
6. Pilih **Selesaikan**, lalu **Cetak Struk** untuk membuka dialog cetak browser. Struk juga bisa dicetak ulang di **Riwayat**. **Laporan** menampilkan penjualan setelah diskon, jumlah transaksi, diskon, rincian pembayaran dan menu terjual per tanggal lokal komputer.
7. Tekan Ctrl+C di terminal untuk menghentikan server.

## Data dan batasan

- Database berada di `data/kopiku.sqlite3`. Untuk cadangan, hentikan server lalu salin file tersebut ke tempat aman. Riwayat menyimpan nama dan harga produk saat transaksi.
- Keranjang disimpan sementara di tab browser. Transaksi selesai disimpan di SQLite. Jangan masukkan data kartu atau informasi sensitif ke kolom pelanggan.
- Semua nominal memakai rupiah bulat. Diskon berlaku untuk satu pesanan, nilai potongan dibulatkan ke bawah. Harga menu dianggap harga akhir, tanpa penambahan pajak atau biaya layanan.
- Tidak ada akun atau pembagian hak akses. Siapa pun yang bisa mengakses aplikasi lokal bisa mengelola harga dan mencatat penjualan. Server mendengarkan di 127.0.0.1 saja.
- Untuk simulasi terpisah jalankan `python app.py --port 8766 --db data/latihan.sqlite3` lalu buka http://127.0.0.1:8766.
- Jalankan `python -m unittest -v` untuk tes transaksi dengan database sementara.

## Desain dan aset

Referensi UI [Cashiez di Dribbble](https://dribbble.com/shots/17339977-Cashiez-POS-System-of-Coffee-Shop). Ikon SVG dibuat di proyek ini. Foto contoh [static/menu.png](static/menu.png) dibuat dengan imagegen bawaan. Gambar grid 4 × 4 ditampilkan per produk lewat CSS.

<details>
<summary>Prompt akhir gambar menu</summary>

Use case: product-mockup
Asset: a single photographic sprite atlas of 16 separate cafe products, landscape 3:2 canvas. A strict uniform 4 by 4 grid, FOUR equal-width columns and FOUR equal-height rows. Edge-to-edge absolutely seamless, with one shared uniform very light gray background (#f1f1f1) throughout. NO lines, NO borders, NO typography. Every cell is a 3:2 landscape product shot, will be cut apart. Each object's center at exactly center of its cell (12.5%,37.5%,62.5%,87.5%). IMPORTANT fully isolated objects with empty space around each, never touching, no crops. Soft short natural contact shadows below each item.
Art direction: premium commercial cafe photography, photo-realistic lifelike glossy crisp, juicy appetizing bright color on seamless cool light gray studio floor. Bright softbox from upper left, slightly directional delicate soft shadows. Camera from slightly above for drinks and 40 degree angle for foods. Drinks fill 78 to 82% of individual cell HEIGHT. Upright, whole drink visible. Foods fill 65-70% of cell WIDTH. Minimal styling. No texture in background. No text or logos or graphics anywhere. No props. No coffee beans. No straws. No lids. No other objects.
Order precisely left to right:
Row 1: (1) Iced brown sugar latte, handsome clear tumbler with caramel brown espresso swirling into creamy beige milk under glistening ice. (2) Hot cappuccino with gorgeous white rosetta latte art in a white ceramic cup with handle and saucer viewed from above at a 45 degree angle. (3) vivid green layered iced matcha latte with white milk and green tea in a tall clear glass with ice cubes. (4) ONE beautiful golden flaky French butter croissant, no plate.
Row 2: (1) iced Americano black coffee in a transparent glass with translucent dark amber base and crystal ice cubes. (2) toast sandwich cut into two stacked triangles with green lettuce tomato and grilled chicken, no plate. (3) Fresh iced lemon tea amber with real lemon slice and mint leaves in a tall clear glass. (4) A triangular slice of creamy golden burnt basque cheesecake, no plate.
Row 3: (1) hot latte with heart latte art in a muted blue ceramic cup with saucer. (2) a small bowl full of crispy golden french fries with a tiny red ketchup dipping cup. (3) iced dark chocolate milk with chocolate drizzle in clear glass. (4) Indonesian fried rice dome topped with fried egg, cucumber and crackers on white ceramic plate.
Row 4: (1) strong espresso in a tiny white cup on saucer with golden crema. (2) stack of three thick chocolate chip cookies. (3) pink strawberry milk with chunky strawberry puree bottom and ice in tall glass. (4) spaghetti aglio olio with chili, garlic and parsley on white plate.
Strictly aligned grid of sixteen separate subjects, NO DIVIDERS OR LINES, shared solid light gray backdrop.

</details>
