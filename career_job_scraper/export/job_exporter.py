"""
Professional Multi-Sheet Excel (.xlsx) and CSV Exporter for Career Job Scraper.
Generates styled workbooks separating 'Recommended Jobs', 'Scraped Jobs', and 'Application Tracker'.
"""

import os
import csv
from datetime import datetime


def write_styled_sheet(ws, title, jobs_list, openpyxl_modules):
    Font, PatternFill, Alignment, Border, Side, get_column_letter = openpyxl_modules
    ws.title = title

    headers = [
        "Match %", "Company Name", "Job Title", "Department", "Location", 
        "Date Posted", "Source", "Status", "Direct Apply URL"
    ]

    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    thin_border = Border(
        left=Side(style='thin', color='E5E7EB'),
        right=Side(style='thin', color='E5E7EB'),
        top=Side(style='thin', color='E5E7EB'),
        bottom=Side(style='thin', color='E5E7EB')
    )

    ws.row_dimensions[1].height = 28
    for col_num, header_title in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header_title)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align

    alt_fill = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")
    link_font = Font(name="Segoe UI", size=10, color="2563EB", underline="single")
    regular_font = Font(name="Segoe UI", size=10)

    for row_idx, job in enumerate(jobs_list, start=2):
        ws.row_dimensions[row_idx].height = 22
        is_alt = (row_idx % 2 == 0)

        score_val = f"{job.get('match_score', 0)}%" if job.get('match_score') else "N/A"
        row_values = [
            score_val,
            job.get("company_name", ""),
            job.get("title", ""),
            job.get("department", ""),
            job.get("location", ""),
            job.get("date_posted", ""),
            job.get("ats_source", ""),
            job.get("status", "New"),
            job.get("apply_url", "")
        ]

        for col_idx, val in enumerate(row_values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            cell.font = regular_font
            if is_alt:
                cell.fill = alt_fill

            if col_idx == 9 and val:
                cell.value = "👉 Click to Apply"
                cell.hyperlink = val
                cell.font = link_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in [1, 6, 7, 8]:
                cell.value = val
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.value = val
                cell.alignment = Alignment(horizontal="left", vertical="center")

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 14)


def export_to_excel(jobs_data, output_filepath=None):
    """
    Exports jobs into a styled Excel workbook.
    jobs_data can be:
      - A list of jobs (writes single sheet)
      - A dict of {'Sheet Name': jobs_list} (writes multi-sheet workbook)
    """
    if not output_filepath:
        export_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")
        os.makedirs(export_dir, exist_ok=True)
        filename = f"Job_Finder_Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        output_filepath = os.path.join(export_dir, filename)

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        openpyxl_modules = (Font, PatternFill, Alignment, Border, Side, get_column_letter)
    except ImportError:
        # Fallback to CSV
        if isinstance(jobs_data, dict):
            flat = []
            for k, v in jobs_data.items():
                flat.extend(v)
            return export_to_csv(flat, output_filepath.replace(".xlsx", ".csv"))
        return export_to_csv(jobs_data, output_filepath.replace(".xlsx", ".csv"))

    wb = openpyxl.Workbook()

    if isinstance(jobs_data, dict):
        sheet_names = list(jobs_data.keys())
        first_sheet = True
        for name in sheet_names:
            j_list = jobs_data[name]
            if first_sheet:
                ws = wb.active
                first_sheet = False
            else:
                ws = wb.create_sheet()
            write_styled_sheet(ws, name, j_list, openpyxl_modules)
    else:
        ws = wb.active
        write_styled_sheet(ws, "Jobs", jobs_data, openpyxl_modules)

    wb.save(output_filepath)
    return output_filepath


def export_to_csv(jobs_list, output_filepath=None):
    if not output_filepath:
        export_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")
        os.makedirs(export_dir, exist_ok=True)
        filename = f"Job_Finder_Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        output_filepath = os.path.join(export_dir, filename)

    headers = [
        "match_score", "company_name", "title", "department", "location", 
        "date_posted", "ats_source", "status", "apply_url"
    ]

    with open(output_filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for job in jobs_list:
            writer.writerow(job)

    return output_filepath
