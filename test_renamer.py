import unittest
from KmlRenamer import process_kml_renaming

class TestKmlRenamer(unittest.TestCase):
    def test_renaming(self):
        kml_input = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <name>RUMAH 01</name>
    </Placemark>
    <Placemark>
      <name>rumah 02</name>
    </Placemark>
    <Placemark>
      <name>KONTRAKAN 05</name>
    </Placemark>
    <Placemark>
      <name>Kontrakan</name>
    </Placemark>
    <Placemark>
      <name>MASJID</name>
    </Placemark>
    <Placemark>
      <name>RUKO 12</name>
    </Placemark>
    <Placemark>
      <name>TOKO BUKU</name>
    </Placemark>
  </Document>
</kml>"""

        expected_outputs = [
            "NN 01",
            "NN 02",
            "KN 05",
            "KN",
            "TI",
            "RK 12",
            "TOKO BUKU"
        ]

        result_kml, count = process_kml_renaming(kml_input)
        
        self.assertEqual(count, 6) # TOKO BUKU shouldn't change
        
        for expected in expected_outputs:
            self.assertIn(f"<name>{expected}</name>", result_kml)

if __name__ == '__main__':
    unittest.main()
