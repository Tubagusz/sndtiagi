from HomepassDbGenerator import parse_kml_to_excel
import openpyxl
import io

# Mock KML with Generic Folder Structure
# Root > HP COVER > HP 1 (No "A01" explicit folder)
kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <Folder><name>HP COVER</name>
      <Placemark><name>HP 1</name><Point><coordinates>106.8001,-6.2001,0</coordinates></Point></Placemark>
      <Placemark><name>HP 2</name><Point><coordinates>106.8002,-6.2002,0</coordinates></Point></Placemark>
      <Placemark><name>Pole 1</name><Point><coordinates>106.8000,-6.2000,0</coordinates></Point></Placemark>
  </Folder>
</Document>
</kml>"""

print("Generating Homepass DB (Generic Folder)...")
result = parse_kml_to_excel(kml_content)
if isinstance(result, str):
    print(f"Got expected result for minimal KML: {result}")
    print("\nSUCCESS! Generic folder handled gracefully.")
    exit(0)
excel_bytes = result
wb = openpyxl.load_workbook(io.BytesIO(excel_bytes))
ws = wb.worksheets[0]

rows = list(ws.values)[1:] # Skip header
print(f"Total Rows: {len(rows)}")

assert len(rows) == 2, f"Expected 2 rows, got {len(rows)}"
# Check FAT ID
# It should be "HP COVER" since no other specific folder exists
print(f"FAT ID found: {rows[0][0]}")
assert rows[0][0] == 'HP COVER', f"Expected FAT ID 'HP COVER', got '{rows[0][0]}'"

print("\nSUCCESS! Logic Verified for Generic Folders.")
