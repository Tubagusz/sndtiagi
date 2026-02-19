"""Test with user's actual KML file."""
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
    print(f"Success! Excel size: {len(result)} bytes")
    wb = openpyxl.load_workbook(io.BytesIO(result))
    print(f"Sheets: {wb.sheetnames}")
    
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.values)
        print(f"\n--- {sheet_name} ({len(rows)-1} data rows) ---")
        print(f"Headers: {rows[0]}")
        for r in rows[1:6]:  # First 5 data rows
            print(f"  {r}")
        if len(rows) > 6:
            print(f"  ... +{len(rows)-6} more")
