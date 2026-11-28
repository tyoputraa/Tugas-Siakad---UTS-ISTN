# Architecture Decision Record (ADR) – Modul KRS

## ADR-001: Chain of Responsibility untuk Validasi Pengisian KRS
- **Status**: Accepted
- **Konteks**: Validasi KRS memiliki banyak aturan bisnis independen (duplikasi mata kuliah, batas maksimal 24 SKS, bentrok jadwal hari/jam, dan kelulusan prasyarat minimal nilai C).
- **Keputusan**: Menggunakan pola *Chain of Responsibility* (`DuplicateValidator -> SKSValidator -> ConflictValidator -> PrerequisiteValidator`) dengan mekanisme *fail-fast* (berhenti seketika dan mengembalikan pesan error pertama yang gagal).
- **Konsekuensi**: Setiap aturan terisolasi dalam satu class yang mudah diuji secara terpisah dan mudah ditambah/diurutkan ulang tanpa mengubah `KRSManager`.

## ADR-002: State Machine Eksplisit untuk Siklus Hidup KRS
- **Status**: Accepted
- **Konteks**: Perubahan status KRS harus mematuhi alur akademik (`DRAFT -> SUBMITTED -> APPROVED` atau `SUBMITTED -> REVISION -> SUBMITTED`) dan mencegah lompatan status ilegal (misalnya `DRAFT -> APPROVED`).
- **Keputusan**: Memisahkan matriks transisi pada modul `app/services/krs_state.py` melalui fungsi `transition(krs, target_status)` yang melempar `InvalidStateTransitionError` jika transisi tidak valid.
- **Konsekuensi**: Integritas alur persetujuan dosen PA terjamin di service layer maupun database constraint (`CHECK status IN (...)`).

## ADR-003: Optimasi Query Prasyarat dengan `NOT EXISTS` dan Composite Index
- **Status**: Accepted
- **Konteks**: Pengecekan prasyarat membutuhkan gabungan tabel `prerequisite`, `krs`, `krs_detail`, dan `skala_nilai`.
- **Keputusan**: Menggunakan query `NOT EXISTS` dengan perbandingan bobot nilai (`sn_mhs.bobot >= sn_req.bobot`) serta menambahkan index pada `prerequisite(kode_mk)`, `krs(nim, semester)`, dan `krs_detail(krs_id, kode_mk)`.
- **Konsekuensi**: Pencarian riwayat kelulusan mahasiswa menggunakan *index seek/search* tanpa melakukan *full table scan* berulang.
