# Bukti Visual Perbandingan Before–After (PBO Minggu 2 — Sevima Mini)

Seluruh file PNG di folder ini dirender secara nyata menggunakan **Mermaid v11** langsung dari file sumber `.mmd` hasil iterasi AI (*before*) dan revisi manual final (*after*).

| No | File Gambar | Keterangan & Fokus Perbandingan |
| :-: | :--- | :--- |
| 1 | `class-before-minggu1.png` | **Class Diagram Sebelum Revisi (Minggu 1):** 14 class dasar sebelum penambahan service modular, repository interface, ISP, *Factory*, *Observer*, dan *Strategy*. |
| 2 | `class-after-minggu2.png` | **Class Diagram Setelah Revisi (Minggu 2 Final):** 34 class & interface berbasis *Modular Monolith* (S-O-L-I-D penuh, maks 7 method per class, 0 *circular dependency*). |
| 3 | `usecase-final.png` | **Use Case Diagram Final:** 5 aktor di luar *system boundary* `Sevima Mini`, 7 relasi `«include»` dan 2 relasi `«extend»` berarah tepat (termasuk `Menolak Pendaftaran PMB`). |
| 4 | `sequence-pmb-before.png` | **Sequence PMB Sebelum Revisi (Prompt 2):** Hanya *happy path* tanpa fragmen `alt`, tanpa `generateNIM()`, dan email dikirim secara *synchronous*. |
| 5 | `sequence-pmb-after.png` | **Sequence PMB Setelah Revisi (Final):** Happy path lengkap + 7 *alternate flow* (`alt`), `UserFactory.generateNIM()`, serta notifikasi *asynchronous* (`-)`) terisolasi. |
| 6 | `sequence-krs-before.png` | **Sequence KRS Sebelum Revisi (Prompt 3 — Bukti God Object):** Seluruh logika menumpuk pada 1 partisipan `Sistem` tanpa `loop`, tanpa *self-call* 24 SKS, dan error generik. |
| 7 | `sequence-krs-after.png` | **Sequence KRS Setelah Revisi (Final — Bukti Refactor God Object & Alternate Flow):** 8 participant modular, `loop` per MK, *self-call* 24 SKS, 6 *alternate flow*, pengumpulan seluruh error di 1 `ValidationResult`, dan notifikasi *asynchronous* ke `DosenPA`. |

Analisis terperinci untuk setiap revisi tersedia di [`docs/validasi-dan-revisi.md`](../../docs/validasi-dan-revisi.md) dan [`prompts/ai-usage-log.md`](../../prompts/ai-usage-log.md).
