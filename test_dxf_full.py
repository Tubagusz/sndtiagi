from KmlToCsv import convert_kml_data
from KmlToDxf import kml_to_dxf_bytes
import os

kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <Folder><name>Layer_A</name>
    <Placemark>
      <name>Point 1</name>
      <Point><coordinates>106.8456,-6.2088,0</coordinates></Point>
    </Placemark>
  </Folder>
  <Folder><name>Layer_B</name>
    <Placemark>
      <name>Line 1</name>
      <LineString><coordinates>106.8456,-6.2088,0 106.8460,-6.2090,0</coordinates></LineString>
    </Placemark>
  </Folder>
</Document>
</kml>"""

print("Converting KML...")
rows = convert_kml_data(kml_content)
print(f"Rows: {len(rows)}")

print("Generating DXF...")
dxf_bytes = kml_to_dxf_bytes(rows)
print(f"DXF Bytes: {len(dxf_bytes)}")

with open("test_output.dxf", "wb") as f:
    f.write(dxf_bytes)

print("Saved test_output.dxf")

# Validate file content start
with open("test_output.dxf", "r", encoding="utf-8", errors="ignore") as f:
    head = f.read(100)
    print(f"Header start: {head[:50]}")
    if "SECTION" in head:
        print("VALID DXF STRUCTURE DETECTED")
    else:
        print("INVALID DXF STRUCTURE")
