import os
import sys
import csv
import time
from datetime import datetime
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Ensure UTF-8 output on Windows terminal
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

load_dotenv()

SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")
WORKSHEET_NAME = None
EXPORTS_DIR = os.path.abspath("exports")


def get_sheet():
    """Authenticates and loads the target Google Sheet."""
    service_account_file = "service_account.json"
    if not os.path.exists(service_account_file):
        raise FileNotFoundError(
            f"Missing '{service_account_file}' in {os.path.abspath('.')}.\n"
            "Please place your Google Cloud Service Account credentials JSON file named 'service_account.json' in this folder."
        )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(service_account_file, scopes=scopes)
    client = gspread.authorize(creds)

    if WORKSHEET_NAME:
        return client.open_by_key(SHEET_ID).worksheet(WORKSHEET_NAME)
    return client.open_by_key(SHEET_ID).sheet1


def export_leads_to_excel(rows_data, headers, filename):
    """Generates a beautifully styled, formatted Excel (.xlsx) file with auto-sized columns and color badges."""
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    file_path = os.path.join(EXPORTS_DIR, filename)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Qualified Leads"

    # Header styling
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")  # Slate dark
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Borders
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    # Color fills for badges
    hot_lead_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")      # Soft red/orange
    hot_lead_font = Font(name="Calibri", size=10, bold=True, color="991B1B")

    warning_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")       # Soft yellow
    warning_font = Font(name="Calibri", size=10, bold=True, color="92400E")

    success_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")       # Soft green
    success_font = Font(name="Calibri", size=10, bold=True, color="166534")

    replied_fill = PatternFill(start_color="BBF7D0", end_color="BBF7D0", fill_type="solid")       # Emerald
    replied_font = Font(name="Calibri", size=10, bold=True, color="14532D")

    sent_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")          # Soft blue
    sent_font = Font(name="Calibri", size=10, color="1E40AF")

    # Write headers
    ws.append(headers)
    ws.row_dimensions[1].height = 26

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = thin_border

    # Write data rows
    for r_idx, row in enumerate(rows_data, start=2):
        ws.append(row)
        ws.row_dimensions[r_idx].height = 20

        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="center")
            val_str = str(val).strip()

            header_name = headers[c_idx - 1].lower() if c_idx <= len(headers) else ""

            # Lead Tag highlighting
            if "tag" in header_name:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if "no website" in val_str.lower() or "only" in val_str.lower():
                    cell.fill = hot_lead_fill
                    cell.font = hot_lead_font
                elif "free" in val_str.lower() or "broken" in val_str.lower():
                    cell.fill = warning_fill
                    cell.font = warning_font
                elif "has custom" in val_str.lower():
                    cell.fill = success_fill
                    cell.font = success_font

            # WhatsApp / Email Status highlighting
            elif "status" in header_name:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if "replied" in val_str.lower():
                    cell.fill = replied_fill
                    cell.font = replied_font
                elif "sent" in val_str.lower():
                    cell.fill = sent_fill
                    cell.font = sent_font

            # Rating / Reviews center align
            elif "rating" in header_name or "review" in header_name:
                cell.alignment = Alignment(horizontal="center", vertical="center")

    # Auto-adjust column widths
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    wb.save(file_path)
    return file_path


def export_leads_to_csv(rows_data, headers, filename):
    """Generates standard UTF-8 encoded CSV file ready for CRM/spreadsheet import."""
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    file_path = os.path.join(EXPORTS_DIR, filename)

    with open(file_path, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows_data)

    return file_path


def run_export_pipeline():
    """Interactive exporter menu to export Google Sheet leads into Excel/CSV."""
    print("=" * 68)
    print("       📊 XWAKED LEADS EXPORT & CRM FORMATTER ENGINE")
    print("=" * 68)

    print("\n[INFO] Connecting to Google Sheet...")
    sheet = get_sheet()
    all_values = sheet.get_all_values()

    if not all_values:
        print("[ERROR] Google Sheet is empty! Nothing to export.")
        return

    headers = all_values[0]
    data_rows = all_values[1:]

    print(f"[INFO] Successfully loaded {len(data_rows)} qualified lead rows from sheet.")

    print("\n" + "-" * 68)
    print("📁 SELECT EXPORT FORMAT:")
    print("  1️⃣  📊 Styled Excel Spreadsheet (.xlsx) [RECOMMENDED - Color Badges]")
    print("  2️⃣  📄 Universal CRM CSV (.csv)")
    print("  3️⃣  🚀 Both (.xlsx + .csv)")
    print("-" * 68)
    format_choice = input("Enter choice (1/2/3, default 1): ").strip()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"Leads_Export_{timestamp}"

    exported_files = []

    if format_choice in ["1", "3", ""]:
        xlsx_file = export_leads_to_excel(data_rows, headers, f"{base_name}.xlsx")
        exported_files.append(xlsx_file)
        print(f"\n[✓ EXCEL EXPORT SUCCESS] Saved to:\n    👉 {xlsx_file}")

    if format_choice in ["2", "3"]:
        csv_file = export_leads_to_csv(data_rows, headers, f"{base_name}.csv")
        exported_files.append(csv_file)
        print(f"\n[✓ CSV EXPORT SUCCESS] Saved to:\n    👉 {csv_file}")

    print("\n" + "=" * 68)
    print(f"🎉 [EXPORT COMPLETE] Total Leads Exported: {len(data_rows)}")
    print("=" * 68)

    # Attempt to open the export folder in Windows Explorer
    try:
        os.startfile(EXPORTS_DIR)
    except Exception:
        pass


if __name__ == "__main__":
    run_export_pipeline()
