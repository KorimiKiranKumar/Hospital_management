"""Shared CSV, Excel (.xlsx), and PDF export builders."""
import csv
import io
import pymupdf as fitz
import openpyxl
from django.http import HttpResponse
from django.utils import timezone


def build_table_pdf(title: str, headers: list[str], rows: list[list]) -> bytes:
    doc = fitz.open()
    page_w, page_h = 842, 595  # Landscape A4 for tabular reports
    margin = 30
    teal = (8 / 255, 127 / 255, 140 / 255)
    navy = (23 / 255, 43 / 255, 58 / 255)
    bg_light = (243 / 255, 248 / 255, 250 / 255)
    border = (217 / 255, 229 / 255, 231 / 255)

    usable_w = page_w - 2 * margin
    col_count = max(1, len(headers))
    col_w = usable_w / col_count
    row_h = 20
    header_y = 75

    def start_page(page_num: int):
        p = doc.new_page(width=page_w, height=page_h)
        p.draw_rect(fitz.Rect(0, 0, page_w, 54), color=teal, fill=teal)
        p.insert_text((margin, 32), title, fontsize=14, fontname="helv", color=(1, 1, 1))
        p.insert_text(
            (page_w - 230, 32),
            f"Generated: {timezone.localtime():%Y-%m-%d %H:%M} | Page {page_num}",
            fontsize=8,
            fontname="helv",
            color=(0.9, 0.97, 0.98),
        )
        p.draw_rect(fitz.Rect(margin, header_y, page_w - margin, header_y + row_h + 2), color=border, fill=bg_light, width=0.8)
        for ci, h in enumerate(headers):
            x = margin + ci * col_w + 4
            p.insert_text((x, header_y + 14), str(h)[:20], fontsize=7.5, fontname="helv", color=navy)
        return p

    page_num = 1
    page = start_page(page_num)
    y = header_y + row_h + 2

    if not rows:
        page.insert_text((margin + 10, y + 20), "No records found matching the selected criteria.", fontsize=9, fontname="helv", color=navy)
    else:
        for idx, row in enumerate(rows):
            if y + row_h > page_h - 35:
                page_num += 1
                page = start_page(page_num)
                y = header_y + row_h + 2
            if idx % 2 == 1:
                page.draw_rect(fitz.Rect(margin, y, page_w - margin, y + row_h), color=None, fill=(0.97, 0.99, 1.0))
            page.draw_line((margin, y + row_h), (page_w - margin, y + row_h), color=border, width=0.5)
            for ci, val in enumerate(row):
                x = margin + ci * col_w + 4
                page.insert_text((x, y + 13), str(val)[:24], fontsize=7.0, fontname="helv", color=navy)
            y += row_h

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def export_response(export_fmt: str, filename_base: str, title: str, headers: list[str], rows: list[list]):
    fmt = export_fmt.lower().strip()
    if fmt in ("xlsx", "excel"):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = title[:31]
        ws.append(headers)
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{filename_base}.xlsx"'
        return resp

    if fmt == "pdf":
        pdf_bytes = build_table_pdf(title, headers, rows)
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename_base}.pdf"'
        return resp

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    resp = HttpResponse(buf.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{filename_base}.csv"'
    return resp
