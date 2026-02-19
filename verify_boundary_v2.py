
import logging
from BoundaryGenerator import BoundaryGenerator
from shapely.geometry import Point

# Mock data
mock_clusters = [
    [
        {'name': 'HP1', 'lat': -5.999, 'lon': 106.000, 'description': ''},
        {'name': 'HP2', 'lat': -5.998, 'lon': 106.001, 'description': ''}
    ],
    [
        {'name': 'HP3', 'lat': -5.998, 'lon': 105.999, 'description': ''},
        {'name': 'HP4', 'lat': -5.997, 'lon': 106.000, 'description': ''}
    ]
]

def test_boundary_gen():
    bg = BoundaryGenerator()
    print("Testing generate_boundary_name_ai (Mocked or Real if key exists)...")
    
    # Disable AI for speed or mock it if needed
    # bg.groq_ai.is_available = lambda: False 
    
    # Mock OSM fetch
    # Since OSMGeometry is imported in BoundaryGenerator, we patch it there
    class MockAGeo:
        def fetch_buildings_around_points(self, points):
            print("MOCK: Fetching buildings...")
            return [] # Return empty list (no buildings found)
            
    # Monkey patch the CLASS in the module namespace
    import BoundaryGenerator as BG_Module
    BG_Module.OSMGeometry = MockAGeo
    
    # Now instantiate
    bg = BoundaryGenerator()
    
    # Add outlier to mock clusters? 
    # The clustering happens INSIDE create_kml if we call it from app, 
    # but here we are calling create_kml_output directly with ALREADY CLUSTERED points.
    
    # To test outlier filtering, we must test `cluster_homepasses`
    print("Testing Outlier Removal...")
    raw_hps = [
        {'name': 'HP1', 'lat': -5.999, 'lon': 106.000, 'description': ''},
        {'name': 'HP2', 'lat': -5.998, 'lon': 106.000, 'description': ''}, # Close
        {'name': 'OUTLIER', 'lat': -5.900, 'lon': 106.100, 'description': ''} # Far away
    ]
    
    clusters = bg.cluster_homepasses(raw_hps)
    total_pts = sum(len(c) for c in clusters)
    if total_pts == 2:
        print("SUCCESS: Outlier removed.")
    else:
        print(f"FAILURE: Outlier kept. Total points: {total_pts}")

    print("Testing create_kml_output with Strict Zone Clipping...")
    try:
        # Mock Zone (a triangle)
        from shapely.geometry import Polygon
        zone_poly = Polygon([(105.999, -6.000), (106.002, -6.000), (106.0005, -5.997)])
        
        # Flatten mock clusters to HPs
        flat_hps = []
        for c in mock_clusters: flat_hps.extend(c)
        
        kml = bg.create_kml_output(flat_hps, [zone_poly], use_ai=False)
        
        if "<Polygon>" in kml:
            print("SUCCESS: Polygons generated.")
        else:
            print("FAILURE: No polygons found in KML.")
            
        with open("test_boundary_strict.kml", "w") as f:
            f.write(kml)
        print("Written test_boundary_strict.kml")
        
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        
        if "<Polygon>" in kml:
            print("SUCCESS: Polygons generated.")
        else:
            print("FAILURE: No polygons found in KML.")
            
        if "Boundary 1" in kml and "Boundary 2" in kml:
             print("SUCCESS: Clusters named correctly.")
             
        # Check for coords
        if "106.000,-5.999,0" not in kml and "106.0" in kml:
            print("SUCCESS: Coordinates present (fuzzy match).")
            
        with open("test_boundary_output.kml", "w") as f:
            f.write(kml)
        print("Written test_boundary_output.kml")
        
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_boundary_gen()
