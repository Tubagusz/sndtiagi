from KmlToCsv import convert_kml_data

kml = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <Folder><name>HP COVER</name>
    <Folder><name>A01</name>
      <Placemark><name>HN L-10</name>
        <coordinates>106.845,-6.208,0</coordinates>
      </Placemark>
      <Placemark><name>HN M-1</name>
        <coordinates>106.850,-6.210,0</coordinates>
      </Placemark>
    </Folder>
    <Folder><name>B02</name>
      <Placemark><name>HN X-1</name>
        <coordinates>107.000,-6.300,0</coordinates>
      </Placemark>
    </Folder>
  </Folder>
</Document>
</kml>'''

rows = convert_kml_data(kml)
for r in rows:
    print(f"Name={r['name']}, Folder={r['folder']}, Coords={r['coordinates'][:4]}")
