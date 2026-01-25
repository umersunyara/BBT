import openpyxl
import sys

file_path = "/Users/ahmadabdullah/Downloads/akti management system/Copy of student_All details_report-159.xlsx"

try:
    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheet = wb.active
    
    # Get headers (first row)
    headers = [cell.value for cell in sheet[1]]
    print("Headers Found:")
    for i, h in enumerate(headers):
        print(f"{i}: {h}")
        
    print("\nFirst row of data (for sample):")
    if sheet.max_row > 1:
        first_row = [cell.value for cell in sheet[2]]
        print(first_row)

except Exception as e:
    print(f"Error reading excel: {e}")
