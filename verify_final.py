"""Final verification script."""
from HomepassDbGenerator import parse_kml_to_excel
import openpyxl
import io

kml_path = r'c:\Users\tubag\Desktop\RKB000042.kml'
with open(kml_path, 'rb') as f:
    kml_data = f.read()

result = parse_kml_to_excel(kml_data)

if isinstance(result, str):
    print(f"ERROR: {result}")
else:
    wb = openpyxl.load_workbook(io.BytesIO(result))
    ws = wb['LINE A - FDT 1'] # Check one sheet
    rows = list(ws.values)
    
    # Header: FAT ID(0), FAT CODE(6)
    # Check first data row (index 1)
    fat_id = rows[1][0]
    fat_code = rows[1][6]
    
    print(f"FAT ID: '{fat_id}'")
    print(f"FAT CODE: '{fat_code}'")
    
    if fat_id == fat_code:
        print("SUCCESS: FAT CODE matches FAT ID!")
    else:
        print("FAILURE: Mismatch!")
