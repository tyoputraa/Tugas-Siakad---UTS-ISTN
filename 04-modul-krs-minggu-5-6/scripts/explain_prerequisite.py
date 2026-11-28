from sqlalchemy import text

from app.database import SessionLocal

PREREQUISITE_EXPLAIN_SQL = """
EXPLAIN QUERY PLAN
SELECT
    p.prasyarat_kode_mk AS prasyarat_kode_mk,
    mk_req.nama_mk AS prasyarat_nama_mk,
    p.min_nilai AS min_nilai,
    sn_req.bobot AS min_bobot
FROM prerequisite p
JOIN matakuliah mk_req
    ON mk_req.kode_mk = p.prasyarat_kode_mk
JOIN skala_nilai sn_req
    ON sn_req.huruf = p.min_nilai
WHERE p.kode_mk = :kode_mk
  AND NOT EXISTS (
      SELECT 1
      FROM krs k_prev
      JOIN krs_detail kd_prev
          ON kd_prev.krs_id = k_prev.id
      JOIN skala_nilai sn_mhs
          ON sn_mhs.huruf = kd_prev.nilai_huruf
      WHERE k_prev.nim = :nim
        AND k_prev.semester < :current_semester
        AND k_prev.status = 'APPROVED'
        AND kd_prev.kode_mk = p.prasyarat_kode_mk
        AND sn_mhs.bobot >= sn_req.bobot
  )
ORDER BY p.prasyarat_kode_mk ASC;
"""


def main() -> None:
    with SessionLocal() as db:
        rows = db.execute(
            text(PREREQUISITE_EXPLAIN_SQL),
            {"kode_mk": "IF202", "nim": "2025001-0001", "current_semester": 2},
        ).all()
        print("=== HASIL EXPLAIN QUERY PLAN (SQLite) ===")
        for row in rows:
            print(row)


if __name__ == "__main__":
    main()
