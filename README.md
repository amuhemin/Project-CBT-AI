# CBT-AI V3 — HTML, CSS, JavaScript + LocalStorage

CBT-AI V3 adalah prototipe Computer Based Test yang dapat dibuka langsung melalui browser. Versi ini tidak membutuhkan PHP, Python, Flask, MySQL, XAMPP, atau koneksi internet.

## Cara menjalankan di Windows

1. Ekstrak folder `CBT-AI-V3-Web` dari ZIP.
2. Buka folder tersebut menggunakan Visual Studio Code.
3. Buka file `index.html`.
4. Buka `index.html` langsung dengan Chrome atau Edge, atau klik kanan dan pilih **Open with Live Server**. Versi ini mendukung kedua cara tersebut.
5. Masuk menggunakan salah satu akun demo di bawah.

> Gunakan satu alamat lokal yang sama setiap kali membuka proyek. Browser dapat memisahkan LocalStorage berdasarkan alamat atau origin.

## Akun demo

| Peran | Username | Password |
|---|---|---|
| Dosen | `dosen` | `dosen123` |
| Mahasiswa | `mahasiswa` | `mhs123` |
| Admin Keuangan | `admin` | `admin123` |

Data awal juga memuat akun contoh mahasiswa lain. Akun dan data awal disalin ke LocalStorage saat aplikasi pertama kali dibuka. Perubahan setelahnya disimpan di browser dan tidak mengubah file seed.

## Fitur

- Login dan logout lokal untuk tiga peran.
- Pendaftaran mahasiswa dan persetujuan Admin Keuangan.
- Dosen: tambah, ubah, dan hapus bank soal pilihan ganda/esai.
- Dosen: membuat, mengubah, mengaktifkan/menutup, dan menghapus paket ujian.
- Mahasiswa: daftar ujian, pengajuan pembayaran simulasi, penggunaan token, pengerjaan ujian, timer, penyimpanan jawaban otomatis, dan pengiriman jawaban.
- Penilaian otomatis untuk pilihan ganda dan koreksi esai oleh dosen.
- Riwayat dan detail hasil ujian serta ekspor rekap ke CSV.
- Cadangkan data ke file JSON dan pulihkan data dari file cadangan.

## Penyimpanan dan batasan

- Seluruh data berada di `LocalStorage` browser pada perangkat yang digunakan.
- Data tidak tersinkronisasi dengan perangkat/browser lain dan tidak dapat dibagikan antar komputer secara otomatis.
- Menghapus data situs/browser dapat menghapus data CBT-AI. Gunakan **Cadangkan Data** secara berkala.
- Ini adalah mode demo/lokal. Login, peran, token, kunci jawaban, dan data di sisi browser tidak memiliki keamanan setara server. Pengguna yang memahami browser dapat memeriksa atau mengubah data. Jangan gunakan untuk ujian resmi, data pribadi sensitif, atau pembayaran sungguhan.
- Pembayaran hanya simulasi dan tidak memproses uang.
- Timer dan pengiriman otomatis berjalan selama halaman aplikasi terbuka. Jangan menutup browser ketika ujian berlangsung.

## Struktur folder

```text
CBT-AI-V3-Web/
├── README.md
├── TEST_REPORT.md
├── index.html
└── static/
    ├── css/
    │   └── style.css
    └── js/
        ├── seed-data.js
        ├── local-api.js
        └── app.js
```

## Memulai ulang data demo

Aplikasi tidak menyediakan tombol reset agar data tidak terhapus tanpa sengaja. Untuk mengulang dari data demo, buka Developer Tools browser (F12) → Console, jalankan:

```js
localStorage.removeItem('cbt_ai_v3_database');
localStorage.removeItem('cbt_ai_v3_session');
location.reload();
```

Perintah tersebut menghapus database lokal CBT-AI pada origin browser yang sedang dibuka. Cadangkan data terlebih dahulu jika masih diperlukan.
