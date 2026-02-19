
import sys
import os

# Add current directory to path so we can import BoundaryGenerator
sys.path.append(os.getcwd())

try:
    from BoundaryGenerator import generate_boundaries
except ImportError as e:
    print(f"FAILED: Could not import BoundaryGenerator: {e}")
    sys.exit(1)

def create_mock_kml():
    """Creates a simple KML with 40 points."""
    kml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        '<Document>',
        '<Folder><name>Homepasses</name>'
    ]
    
    # Create 40 points in a grid
    for i in range(40):
        lat = -6.200000 + (i // 5) * 0.0001
        lon = 106.800000 + (i % 5) * 0.0001
        kml.append(f'''
        <Placemark>
            <name>HP {i+1}</name>
            <description>Test HP</description>
            <Point><coordinates>{lon},{lat},0</coordinates></Point>
        </Placemark>
        ''')
    
    kml.append('</Folder></Document></kml>')
    return "\n".join(kml)

def test_generation():
    print("Testing Boundary Generation...")
    kml_content = create_mock_kml()
    
    # Test without AI first (fast)
    print("1. Testing without AI (KML + GeoJSON)...")
    try:
        # Request GeoJSON
        result_kml, result_geojson = generate_boundaries(kml_content, use_ai=False, return_geojson=True)
        
        # Verify KML
        if "Boundaries" in result_kml and "<Polygon>" in result_kml:
            print("   PASS: Boundary KML generated with Polygons.")
        else:
            print("   FAIL: KML missing Boundaries.")

def verify_boundary_gen():
    print("Verifying Boundary Generation...")
    
    # Mock KML Content
    kml_content = """<?xml version="1.0" encoding="UTF-8"?>
    <kml xmlns="http://www.opengis.net/kml/2.2">
    <Document>
    <Placemark>
        <name>Homepass 1</name>
        <Point><coordinates>106.827183,-6.175392,0</coordinates></Point>
    </Placemark>
    <Placemark>
        <name>Homepass 2</name>
        <Point><coordinates>106.827200,-6.175400,0</coordinates></Point>
    </Placemark>
    </Document>
    </kml>"""

    bg = BoundaryGenerator()
    try:
        # 1. Test Parse
        hps, zones = bg.parse_input_kml(kml_content)
        print(f"Parsed {len(hps)} Homepasses and {len(zones)} Zones.")
        
        if not hps:
            print("FAILED: No homepasses parsed.")
            return

        # 2. Test Generate
        print("Generating KML...")
        result_kml, result_geojson = bg.create_kml_output(hps, zones, use_ai=False)
        
        if "<Folder>" in result_kml:
            print("SUCCESS: KML generated with folders.")
        else:
            print("WARNING: KML might be empty.")
            
        if result_geojson and result_geojson['features']:
             print(f"SUCCESS: GeoJSON generated with {len(result_geojson['features'])} features.")
        else:
             print("WARNING: GeoJSON is empty.")

    except Exception as e:
        print(f"FAILED with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    verify_boundary_gen()
