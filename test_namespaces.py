from KmlToCsv import convert_kml_data

# Test KML with namespaces and mixed case
kml = '''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:gx="http://www.google.com/kml/ext/2.2">
<Document>
  <Folder><name>HP COVER</name>
    <gx:Folder><name>A01</name>
      <gx:Placemark><name>HN L-10</name>
        <gx:coordinates>106.845,-6.208,0</gx:coordinates>
      </gx:Placemark>
      <kml:Placemark><kml:name>HN M-1</kml:name>
        <coordinates>106.850,-6.210,0</coordinates>
      </kml:Placemark>
    </gx:Folder>
  </Folder>
</Document>
</kml>'''

print("Converting namespaced KML...")
rows = convert_kml_data(kml)
for r in rows:
    print(f"Name={r['name']}, Folder={r['folder']}, Coords={r['coordinates'][:4]}")
