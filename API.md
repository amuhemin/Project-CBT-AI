# CBT-AI V3 Web API
Semua endpoint `/api/*` memakai session cookie HTTP-only. Body dan respons menggunakan JSON `{ok, data, message}`.

## Auth & pendaftaran
- `POST /api/register` — `{id,name,username,password}` (mahasiswa, menunggu persetujuan)
- `POST /api/login` — `{username,password,role}`
- `POST /api/logout`, `GET /api/me`, `GET /api/dashboard`

## Dosen
- `GET/POST /api/questions`; `PUT/DELETE /api/questions/<id>`
- `GET/POST /api/exams`; `PUT/DELETE /api/exams/<id>`
- `GET /api/results`; `PATCH /api/results/<id>/grade` — `{grades:[{questionId,points,note}]}`

## Mahasiswa
- `GET /api/exams`, `GET /api/payments`, `POST /api/payments` — `{examId}`
- `POST /api/exams/<id>/start` — `{token}`
- `PUT /api/exams/<id>/answers` — `{answers:{questionId:answer},doubts:[questionId]}`
- `POST /api/exams/<id>/submit` — `{answers:{...}}`
- `GET /api/results`

## Admin Keuangan
- `GET /api/admin/students`; `PATCH /api/admin/students/<id>` — `{action:approve|reject}`
- `GET/POST /api/admin/lecturers`; `PUT /api/admin/lecturers/<id>`
- `GET /api/payments`; `PATCH /api/payments/<id>` — `{action:approve|reject}`

`GET /health` memeriksa status server. Pembayaran tetap simulasi. Token hanya ditampilkan pada daftar ujian dosen dan setelah admin menyetujui pembayaran.
