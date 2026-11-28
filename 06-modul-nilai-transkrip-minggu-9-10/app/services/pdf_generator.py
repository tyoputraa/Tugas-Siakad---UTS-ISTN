"""Generator PDF Transkrip Akademik Resmi menggunakan ReportLab (dengan dukungan opsional WeasyPrint).

Menghasilkan dokumen PDF formal A4 dengan struktur:
1. Header: Logo Universitas (placeholder PNG yang mudah diganti), Nama Universitas, Fakultas, Alamat, Judul TRANSKRIP AKADEMIK.
2. Biodata Mahasiswa: NIM, Nama Mahasiswa, Program Studi, Angkatan, Status.
3. Tabel Akademik per Semester: Kode MK, Nama MK, SKS, Nilai, Mutu + subtotal IPS per semester.
4. Summary: Total SKS, Total Mutu, IPK (format 2 desimal konsisten), Predikat Kelulusan.
5. Footer: Area Stempel Universitas, Tempat & Tanggal Penerbitan, Tanda Tangan & Nama Dekan.
"""

from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw
from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import settings

# Palet warna akademik formal (Navy + Gold + Slate)
NAVY = colors.HexColor("#102A43")
NAVY_MID = colors.HexColor("#1E3A5F")
GOLD = colors.HexColor("#B78628")
SLATE_DARK = colors.HexColor("#243B53")
SLATE_MUTED = colors.HexColor("#52606D")
BORDER_COLOR = colors.HexColor("#BCCCDC")
ROW_ALT = colors.HexColor("#F8FAFC")
HEADER_BG = colors.HexColor("#102A43")
SUBHEADER_BG = colors.HexColor("#EBF1F6")
SUMMARY_BG = colors.HexColor("#F0F4F8")
WARN_BG = colors.HexColor("#FFFBEB")
WARN_BORDER = colors.HexColor("#D97706")


def ensure_university_logo_png(target_path: Path | None = None) -> Path:
    """Buat placeholder logo universitas PNG beresolusi tinggi jika file belum ada.

    Admin dapat mengganti logo universitas kapan saja cukup dengan mengganti file
    `app/static/img/logo_universitas.png`.
    """
    logo_path = target_path or settings.UNIVERSITY_LOGO_PNG
    if logo_path.exists():
        return logo_path

    logo_path.parent.mkdir(parents=True, exist_ok=True)
    size = 320
    img = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)

    navy_rgb = (16, 42, 67, 255)
    gold_rgb = (183, 134, 40, 255)
    white_rgb = (255, 255, 255, 255)
    light_blue = (235, 241, 246, 255)

    # Lingkaran luar lambang universitas
    draw.ellipse([10, 10, size - 10, size - 10], fill=navy_rgb, outline=gold_rgb, width=8)
    draw.ellipse([28, 28, size - 28, size - 28], fill=navy_rgb, outline=white_rgb, width=3)

    # Perisai akademis di bagian tengah
    shield_points = [
        (92, 82),
        (228, 82),
        (228, 178),
        (160, 245),
        (92, 178),
    ]
    draw.polygon(shield_points, fill=light_blue, outline=gold_rgb)
    draw.line(shield_points + [shield_points[0]], fill=gold_rgb, width=5)

    # Ikon buku terbuka di dalam perisai
    draw.polygon([(115, 132), (158, 144), (158, 198), (115, 186)], fill=navy_rgb)
    draw.polygon([(205, 132), (162, 144), (162, 198), (205, 186)], fill=navy_rgb)
    draw.line([(160, 142), (160, 200)], fill=gold_rgb, width=4)

    # Bintang / obor emas di atas buku
    cx, cy = 160, 110
    star_pts = []
    for i in range(10):
        angle = math.radians(i * 36 - 90)
        r = 18 if i % 2 == 0 else 8
        star_pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(star_pts, fill=gold_rgb)

    # Garis pita emas di bawah
    draw.rounded_rectangle([88, 256, 232, 282], radius=8, fill=gold_rgb)

    img.save(logo_path, format="PNG")
    return logo_path


def _cubic_bezier_points(p0, p1, p2, p3, steps: int = 40):
    """Hitung titik-titik halus kurva Bezier kubik untuk goresan tanda tangan."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
        y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def ensure_dean_signature_png(target_path: Path | None = None) -> Path:
    """Buat placeholder tanda tangan Dekan PNG transparan jika aset resmi belum tersedia.

    Admin dapat mengganti tanda tangan kapan saja dengan menimpa file
    `app/static/img/ttd_dekan.png`.
    """
    sig_path = target_path or settings.DEAN_SIGNATURE_PNG
    if sig_path.exists():
        return sig_path

    sig_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 560, 192
    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    ink = (16, 42, 67, 240)
    ink_soft = (16, 42, 67, 195)

    # Rangkaian kurva kaligrafi tanda tangan formal
    strokes = [
        ((44, 136), (64, 48), (104, 24), (120, 44)),
        ((120, 44), (132, 60), (88, 116), (68, 144)),
        ((68, 144), (96, 112), (140, 68), (164, 80)),
        ((164, 80), (180, 88), (144, 128), (168, 130)),
        ((168, 130), (192, 132), (224, 72), (248, 76)),
        ((248, 76), (264, 80), (236, 124), (260, 126)),
        ((260, 126), (284, 128), (304, 88), (324, 92)),
        ((324, 92), (340, 96), (324, 126), (348, 124)),
        ((348, 124), (376, 122), (412, 68), (436, 52)),
        ((436, 52), (448, 44), (416, 116), (444, 120)),
        ((444, 120), (472, 124), (500, 96), (520, 92)),
    ]
    for seg in strokes:
        pts = _cubic_bezier_points(*seg, steps=45)
        draw.line(pts, fill=ink, width=6, joint="curve")

    # Goresan palang huruf & garis bawah flourish
    draw.line(_cubic_bezier_points((56, 100), (104, 92), (172, 88), (232, 94), 35), fill=ink_soft, width=4)
    draw.line(_cubic_bezier_points((80, 158), (192, 144), (356, 140), (496, 150), 45), fill=ink_soft, width=4)
    draw.line(_cubic_bezier_points((144, 172), (240, 164), (344, 162), (432, 168), 35), fill=(16, 42, 67, 155), width=2)

    img.save(sig_path, format="PNG")
    return sig_path


def _build_stamp_drawing(university_short: str = "UTN") -> Drawing:
    """Buat ilustrasi vektor area stempel universitas untuk footer transkrip."""
    d = Drawing(42 * mm, 32 * mm)
    cx, cy = 21 * mm, 16 * mm
    stamp_color = colors.HexColor("#1E3A8A")
    stamp_soft = colors.HexColor("#93A3B8")

    # Lingkaran stempel bergaya resmi (dashed outer + solid inner)
    outer = Circle(cx, cy, 14.5 * mm)
    outer.fillColor = None
    outer.strokeColor = stamp_soft
    outer.strokeWidth = 1.1
    outer.strokeDashArray = [3, 2]
    d.add(outer)

    inner = Circle(cx, cy, 11.2 * mm)
    inner.fillColor = None
    inner.strokeColor = stamp_soft
    inner.strokeWidth = 0.7
    d.add(inner)

    d.add(Line(cx - 10 * mm, cy + 3.2 * mm, cx + 10 * mm, cy + 3.2 * mm, strokeColor=stamp_soft, strokeWidth=0.6))
    d.add(Line(cx - 10 * mm, cy - 3.2 * mm, cx + 10 * mm, cy - 3.2 * mm, strokeColor=stamp_soft, strokeWidth=0.6))

    d.add(
        String(
            cx,
            cy + 5.3 * mm,
            "STEMPEL RESMI",
            fontName="Helvetica-Bold",
            fontSize=5.5,
            fillColor=stamp_color,
            textAnchor="middle",
        )
    )
    d.add(
        String(
            cx,
            cy - 1.5 * mm,
            university_short,
            fontName="Helvetica-Bold",
            fontSize=8,
            fillColor=stamp_color,
            textAnchor="middle",
        )
    )
    d.add(
        String(
            cx,
            cy - 7.5 * mm,
            "UNIVERSITAS",
            fontName="Helvetica",
            fontSize=5.5,
            fillColor=stamp_color,
            textAnchor="middle",
        )
    )
    return d


def _page_footer_canvas(canvas, doc) -> None:
    """Gambar garis bawah & nomor halaman pada setiap halaman PDF."""
    canvas.saveState()
    width, _ = A4
    y = 11 * mm
    canvas.setStrokeColor(BORDER_COLOR)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, y + 4 * mm, width - 18 * mm, y + 4 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SLATE_MUTED)
    canvas.drawString(
        18 * mm,
        y,
        "Dokumen resmi dihasilkan oleh Sistem Informasi Akademik — Modul Nilai & Transkrip",
    )
    canvas.drawRightString(width - 18 * mm, y, f"Halaman {canvas.getPageNumber()}")
    canvas.restoreState()


def generate_transcript_pdf(transcript_data: Dict[str, Any]) -> bytes:
    """Generate bytes PDF Transkrip Akademik dari data hasil `get_transcript(nim)`."""
    logo_path = ensure_university_logo_png()
    signature_path = ensure_dean_signature_png()
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=15 * mm,
        bottomMargin=19 * mm,
        title=f"Transkrip Akademik - {transcript_data['student']['nim']}",
        author=transcript_data["institution"]["university_name"],
    )

    styles = getSampleStyleSheet()
    style_uni = ParagraphStyle(
        "UniName",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        alignment=TA_CENTER,
        textColor=NAVY,
    )
    style_fac = ParagraphStyle(
        "FacName",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        alignment=TA_CENTER,
        textColor=NAVY_MID,
    )
    style_addr = ParagraphStyle(
        "UniAddr",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.5,
        alignment=TA_CENTER,
        textColor=SLATE_MUTED,
    )
    style_title = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        leading=17,
        alignment=TA_CENTER,
        textColor=NAVY,
        spaceBefore=4,
        spaceAfter=1,
    )
    style_docno = ParagraphStyle(
        "DocNo",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        alignment=TA_CENTER,
        textColor=SLATE_MUTED,
        spaceAfter=6,
    )
    style_bio_label = ParagraphStyle(
        "BioLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11.5,
        textColor=SLATE_DARK,
    )
    style_bio_val = ParagraphStyle(
        "BioVal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.black,
    )
    style_sem_title = ParagraphStyle(
        "SemTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=NAVY,
    )
    style_cell = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.3,
        leading=10.5,
        textColor=colors.HexColor("#102A43"),
    )
    style_cell_center = ParagraphStyle(
        "CellCenter", parent=style_cell, alignment=TA_CENTER
    )
    style_cell_right = ParagraphStyle(
        "CellRight", parent=style_cell, alignment=TA_RIGHT
    )
    style_th = ParagraphStyle(
        "ThText",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.3,
        leading=10.5,
        alignment=TA_CENTER,
        textColor=colors.white,
    )
    style_th_left = ParagraphStyle("ThLeft", parent=style_th, alignment=TA_LEFT)
    style_note = ParagraphStyle(
        "NoteText",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.5,
        leading=10,
        textColor=SLATE_MUTED,
    )
    style_sign = ParagraphStyle(
        "SignText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12,
        alignment=TA_LEFT,
        textColor=SLATE_DARK,
    )
    style_sign_bold = ParagraphStyle(
        "SignBold",
        parent=style_sign,
        fontName="Helvetica-Bold",
        textColor=NAVY,
    )

    inst = transcript_data["institution"]
    student = transcript_data["student"]
    summary = transcript_data["summary"]
    semesters: List[Dict[str, Any]] = transcript_data["semesters"]

    content_width = A4[0] - 36 * mm  # 174 mm
    elements: List[Any] = []

    # 1. HEADER RESMI UNIVERSITAS
    logo_img = RLImage(str(logo_path), width=20 * mm, height=20 * mm)
    header_center = [
        Paragraph(inst["university_name"], style_uni),
        Paragraph(inst["faculty_name"], style_fac),
        Spacer(1, 1.5 * mm),
        Paragraph(inst["university_address"], style_addr),
    ]
    header_table = Table(
        [[logo_img, header_center, ""]],
        colWidths=[24 * mm, content_width - 48 * mm, 24 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 2 * mm))
    elements.append(HRFlowable(width="100%", thickness=2.0, color=NAVY, spaceAfter=1.2))
    elements.append(HRFlowable(width="100%", thickness=0.7, color=GOLD, spaceAfter=6))

    elements.append(Paragraph("TRANSKRIP AKADEMIK", style_title))
    elements.append(
        Paragraph(f"Nomor Dokumen: {transcript_data['document_number']}", style_docno)
    )

    # 2. BIODATA MAHASISWA
    bio_rows = [
        [
            Paragraph("NIM", style_bio_label),
            Paragraph(f": {student['nim']}", style_bio_val),
            Paragraph("Program Studi", style_bio_label),
            Paragraph(f": {student['program_studi']}", style_bio_val),
        ],
        [
            Paragraph("Nama Mahasiswa", style_bio_label),
            Paragraph(f": {student['name']}", style_bio_val),
            Paragraph("Angkatan", style_bio_label),
            Paragraph(f": {student['angkatan']}", style_bio_val),
        ],
        [
            Paragraph("Status Akademik", style_bio_label),
            Paragraph(f": {student['status']}", style_bio_val),
            Paragraph("Tanggal Terbit", style_bio_label),
            Paragraph(f": {inst['issued_date']}", style_bio_val),
        ],
    ]
    bio_table = Table(
        bio_rows,
        colWidths=[30 * mm, 57 * mm, 30 * mm, 57 * mm],
    )
    bio_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SUMMARY_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(bio_table)
    elements.append(Spacer(1, 5 * mm))

    # Peringatan bila data belum lengkap / belum ada nilai
    if transcript_data.get("warnings"):
        warn_lines = "<br/>".join(f"• {w}" for w in transcript_data["warnings"])
        warn_tbl = Table(
            [
                [
                    Paragraph(
                        f"<b>Catatan Kelengkapan Data:</b><br/>{warn_lines}",
                        ParagraphStyle(
                            "WarnStyle",
                            parent=style_cell,
                            fontSize=8.2,
                            textColor=colors.HexColor("#92400E"),
                        ),
                    )
                ]
            ],
            colWidths=[content_width],
        )
        warn_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                    ("BOX", (0, 0), (-1, -1), 0.8, WARN_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(warn_tbl)
        elements.append(Spacer(1, 4 * mm))

    # 3. TABEL AKADEMIK PER SEMESTER
    if not semesters:
        empty_tbl = Table(
            [
                [
                    Paragraph(
                        "Belum terdapat catatan nilai mata kuliah untuk mahasiswa ini.",
                        ParagraphStyle(
                            "EmptyCenter",
                            parent=style_cell,
                            alignment=TA_CENTER,
                            textColor=SLATE_MUTED,
                        ),
                    )
                ]
            ],
            colWidths=[content_width],
        )
        empty_tbl.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 0.7, BORDER_COLOR),
                    ("TOPPADDING", (0, 0), (-1, -1), 14),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        elements.append(empty_tbl)
        elements.append(Spacer(1, 5 * mm))
    else:
        col_widths = [10 * mm, 24 * mm, 84 * mm, 16 * mm, 20 * mm, 20 * mm]
        for sem in semesters:
            sem_header_bar = Table(
                [
                    [
                        Paragraph(
                            f"Semester: {sem['semester_name']} ({sem['semester_code']})",
                            style_sem_title,
                        ),
                        Paragraph(
                            f"IPS Semester: <b>{sem['ips_formatted']}</b>",
                            ParagraphStyle(
                                "SemIpsRight",
                                parent=style_sem_title,
                                alignment=TA_RIGHT,
                                textColor=NAVY_MID,
                            ),
                        ),
                    ]
                ],
                colWidths=[content_width * 0.65, content_width * 0.35],
            )
            sem_header_bar.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), SUBHEADER_BG),
                        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )

            rows = [
                [
                    Paragraph("No", style_th),
                    Paragraph("Kode MK", style_th),
                    Paragraph("Nama MK", style_th_left),
                    Paragraph("SKS", style_th),
                    Paragraph("Nilai", style_th),
                    Paragraph("Mutu", style_th),
                ]
            ]

            for c in sem["courses"]:
                markers = ""
                if c["is_retake"]:
                    markers += " *"
                if not c["is_passed"]:
                    markers += " **"

                nilai_display = f"{c['nilai_huruf']} ({c['nilai_angka']:.2f})"
                rows.append(
                    [
                        Paragraph(str(c["no"]), style_cell_center),
                        Paragraph(c["kode_mk"], style_cell_center),
                        Paragraph(f"{c['nama_mk']}{markers}", style_cell),
                        Paragraph(str(c["sks"]), style_cell_center),
                        Paragraph(nilai_display, style_cell_center),
                        Paragraph(f"{c['mutu']:.2f}", style_cell_right),
                    ]
                )

            # Subtotal baris semester (teks diletakkan di kolom 0 karena SPAN (0,-1)-(2,-1))
            rows.append(
                [
                    Paragraph(
                        f"<b>Subtotal Semester (SKS Lulus: {sem['sks_passed']} / Diambil: {sem['sks_taken']})</b>",
                        ParagraphStyle("SubLbl", parent=style_cell, alignment=TA_RIGHT),
                    ),
                    "",
                    "",
                    Paragraph(f"<b>{sem['sks_passed']}</b>", style_cell_center),
                    Paragraph(f"<b>IPS: {sem['ips_formatted']}</b>", style_cell_center),
                    Paragraph(f"<b>{sem['mutu_total']:.2f}</b>", style_cell_right),
                ]
            )

            course_tbl = Table(rows, colWidths=col_widths, repeatRows=1)
            tbl_style = [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("BACKGROUND", (0, -1), (-1, -1), SUMMARY_BG),
                ("SPAN", (0, -1), (2, -1)),
            ]
            # Zebra striping untuk baris mata kuliah
            for row_idx in range(1, len(rows) - 1):
                if row_idx % 2 == 0:
                    tbl_style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), ROW_ALT))
            course_tbl.setStyle(TableStyle(tbl_style))

            elements.append(KeepTogether([sem_header_bar, course_tbl, Spacer(1, 4.5 * mm)]))

    # Keterangan catatan kaki bila ada MK ulang / tidak lulus
    footnotes = []
    if transcript_data.get("has_retake"):
        footnotes.append(
            "* Mata kuliah diulang pada lebih dari satu semester; perhitungan IPK mengambil nilai tertinggi."
        )
    if transcript_data.get("has_failed"):
        footnotes.append(
            "** Mata kuliah belum lulus (nilai < D / 2.00); tidak dihitung dalam SKS lulus maupun IPK."
        )
    if footnotes:
        elements.append(Paragraph("<br/>".join(footnotes), style_note))
        elements.append(Spacer(1, 3.5 * mm))

    # 4. SUMMARY KUMULATIF
    sum_rows = [
        [
            Paragraph("<b>RINGKASAN PRESTASI AKADEMIK</b>", style_th_left),
            "",
            "",
            "",
        ],
        [
            Paragraph("Total SKS Lulus", style_bio_label),
            Paragraph(f": <b>{summary['total_sks']} SKS</b>", style_bio_val),
            Paragraph("Indeks Prestasi Kumulatif (IPK)", style_bio_label),
            Paragraph(
                f": <b>{summary['ipk_formatted']}</b>",
                ParagraphStyle(
                    "IpkHighlight",
                    parent=style_bio_val,
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=NAVY,
                ),
            ),
        ],
        [
            Paragraph("Total Bobot Mutu", style_bio_label),
            Paragraph(f": {summary['total_mutu']:.2f}", style_bio_val),
            Paragraph("Predikat Kelulusan", style_bio_label),
            Paragraph(
                f": <b>{summary['predikat']}</b>",
                ParagraphStyle(
                    "PredHighlight",
                    parent=style_bio_val,
                    fontName="Helvetica-Bold",
                    textColor=NAVY_MID,
                ),
            ),
        ],
    ]
    summary_table = Table(
        sum_rows, colWidths=[34 * mm, 44 * mm, 48 * mm, 48 * mm]
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("SPAN", (0, 0), (-1, 0)),
                ("BACKGROUND", (0, 1), (-1, -1), SUMMARY_BG),
                ("BOX", (0, 0), (-1, -1), 0.8, NAVY),
                ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    # 5. FOOTER (TEMPAT & TANGGAL, AREA STEMPEL, TANDA TANGAN DEKAN)
    stamp_drawing = _build_stamp_drawing("UTN")
    stamp_block = [
        Paragraph(
            "<b>Area Stempel Universitas</b>",
            ParagraphStyle(
                "StampTitle",
                parent=style_note,
                fontName="Helvetica-Bold",
                alignment=TA_CENTER,
            ),
        ),
        Spacer(1, 1.5 * mm),
        stamp_drawing,
    ]

    sig_img = RLImage(str(signature_path), width=42 * mm, height=14.4 * mm)
    sig_img.hAlign = "LEFT"

    sign_block = [
        Paragraph(f"{inst['issued_place']}, {inst['issued_date']}", style_sign),
        Paragraph(inst["dean_title"], style_sign),
        Spacer(1, 2.5 * mm),
        sig_img,
        Spacer(1, 1.5 * mm),
        Paragraph(f"<u>{inst['dean_name']}</u>", style_sign_bold),
        Paragraph(f"NIP. {inst['dean_nip']}", style_sign),
    ]

    footer_table = Table(
        [[stamp_block, "", sign_block]],
        colWidths=[54 * mm, 46 * mm, 74 * mm],
    )
    footer_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )

    elements.append(KeepTogether([summary_table, Spacer(1, 9 * mm), footer_table]))

    doc.build(
        elements,
        onFirstPage=_page_footer_canvas,
        onLaterPages=_page_footer_canvas,
    )
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
