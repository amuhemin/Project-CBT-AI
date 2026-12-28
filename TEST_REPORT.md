# Laporan pengujian CBT-AI V3 — LocalStorage

## Hasil pemeriksaan statis
- `index.html` menggunakan file CSS dan JavaScript lokal; tidak ada lagi template Flask/Jinja.
- Backend Python/Flask, `requirements.txt`, dan endpoint server dihapus dari paket final.
- `static/js/local-api.js` menyediakan lapisan data lokal dengan `localStorage`.
- `static/js/seed-data.js` memuat data awal proyek dan dipakai untuk inisialisasi pertama.
- `static/js/app.js` lolos pemeriksaan sintaks JavaScript.
- CSS dipertahankan dari versi web sebelumnya agar gaya visual tetap konsisten.

## Hasil uji otomatis lapisan data
- Inisialisasi database dan jumlah data awal.
- Login dan pembacaan sesi untuk peran dosen, mahasiswa, dan admin keuangan.
- Pembacaan dashboard, bank soal, daftar ujian, pembayaran, pengguna, dan hasil.
- Pembuatan, perubahan, dan penghapusan soal.
- Pembuatan, perubahan status, dan penghapusan ujian.
- Pengajuan dan verifikasi pembayaran simulasi.
- Pendaftaran, persetujuan mahasiswa, serta pembuatan akun dosen.
- Mulai ujian dengan token, simpan jawaban, submit, penilaian pilihan ganda, dan koreksi esai.
- Ekspor dan impor cadangan JSON.

## Batas pengujian
- Uji browser manual tetap disarankan pada komputer pengguna karena tampilan, interaksi DOM, dan perilaku LocalStorage dapat berbeda menurut browser.
- Mode LocalStorage adalah prototipe satu perangkat. Ini bukan pengganti backend aman untuk ujian resmi atau data sensitif.

## Catatan lingkungan pengujian
- Pengujian otomatis berbasis Node.js untuk lapisan LocalStorage lulus, termasuk alur pembayaran mahasiswa → persetujuan admin → token → mulai ujian.
- Percobaan otomasi tampilan browser pada lingkungan pembuatan diblokir oleh kebijakan browser lingkungan (`ERR_BLOCKED_BY_ADMINISTRATOR`). Karena itu, pengujian visual/interaksi akhir perlu dilakukan di Chrome atau Edge pada laptop pengguna.

## Perbaikan login langsung dari file Windows
- Ditemukan bahwa URL API berawalan `/api/` diproses browser sebagai jalur `/C:/api/...` saat halaman dibuka dengan protokol `file://`.
- Lapisan API lokal diperbaiki agar mempertahankan jalur `/api/...` dan tetap kompatibel dengan Live Server.
- Uji Node.js dengan konteks `file:///C:/CBT-AI/index.html` berhasil untuk login dan dashboard Dosen, Mahasiswa, serta Admin Keuangan.
