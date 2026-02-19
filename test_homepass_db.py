from HomepassDbGenerator import parse_kml_to_excel
import openpyxl
import io

# Mock KML
# Structure:
# - HP COVER
#   - A01 (FAT)
#     - HP 1 (Placemark)
#     - HP 2 (Placemark)
#     - Pole 1 (Placemark) -> Should be associated with HP 1 & 2
#   - B02 (FAT)
#     - HP 3 (Placemark)
#     - (No Pole inside) -> Should find nearest global pole? or nearest in KML?
# - Tiang (Folder)
#   - Global Pole (Placemark) -> Should be associated with HP 3 if nearest?

kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <Folder><name>HP COVER</name>
    <Folder><name>A01</name>
      <Placemark><name>HP 1</name><Point><coordinates>106.8001,-6.2001,0</coordinates></Point></Placemark>
      <Placemark><name>HP 2</name><Point><coordinates>106.8002,-6.2002,0</coordinates></Point></Placemark>
      <Placemark><name>Pole A01</name><Point><coordinates>106.8000,-6.2000,0</coordinates></Point></Placemark>
    </Folder>
    <Folder><name>B02</name>
      <Placemark><name>HP 3</name><Point><coordinates>106.8105,-6.2105,0</coordinates></Point></Placemark>
    </Folder>
  </Folder>
  <Folder><name>Tiang</name>
      <Placemark><name>Global Pole</name><Point><coordinates>106.8100,-6.2100,0</coordinates></Point></Placemark>
  </Folder>
</Document>
</kml>"""

print("Generating Homepass DB...")
excel_bytes = parse_kml_to_excel(kml_content)

print("Parsing Excel Result...")
wb = openpyxl.load_workbook(io.BytesIO(excel_bytes))
ws = wb.worksheets[0]  # First sheet = HP data (active sheet is DATA TIANG)

# Check Headers
headers = [c.value for c in ws[1]]
print("Headers:", headers)
expected_headers = ['FAT ID', 'FAT PORT', 'POLE ID', 'POLE LATITUDE', 'POLE LONGITUDE', 'HP TYPE', 'HP NUMBER', 'FAT CODE', 'LATITUDE HOMEPASS', 'LONGITUDE HOMEPASS']
assert headers == expected_headers, f"Headers mismatch. Got {headers}"

# Check Rows
rows = list(ws.values)[1:] # Skip header
print(f"Total Rows: {len(rows)}")

# Logic Checks
# 1. A01 Rows
# HP 1 & HP 2 should have FAT ID="A01", Pole ID="Pole A01"
a01_rows = [r for r in rows if r[0] == 'A01']
assert len(a01_rows) == 2, f"Expected 2 rows for A01, got {len(a01_rows)}"
for r in a01_rows:
    assert r[1] == 2, "FAT PORT should be 2 for A01"
    assert r[2] == 'Pole A01', f"Pole ID should be 'Pole A01', got '{r[2]}'"

# 2. B02 Row
# HP 3 should have FAT ID="B02". Pole ID? 
# "B02" folder has no pole inside.
# Global Pole is at 106.8100, -6.2100. HP 3 is at 106.8105, -6.2105.
# Distance ~ 80m. My logic: verify fallback to global pole works.
b02_rows = [r for r in rows if r[0] == 'B02']
assert len(b02_rows) == 1, "Expected 1 row for B02"
r_b02 = b02_rows[0]
assert r_b02[2] == 'Global Pole', f"Pole ID should be 'Global Pole' (fallback), got '{r_b02[2]}'"

print("\nSUCCESS! Logic Verified.")
