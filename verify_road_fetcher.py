from modules.road_fetcher import RoadFetcher
import logging

# Setup basic logging
logging.basicConfig(level=logging.INFO)

print("--- Testing RoadFetcher ---")

# Define a small polygon (Monas area, Jakarta roughly)
# In (lat, lon) format
polygon = [
    (-6.1751, 106.8268), # NW
    (-6.1751, 106.8276), # NE
    (-6.1757, 106.8276), # SE
    (-6.1757, 106.8268), # SW
    (-6.1751, 106.8268)  # Close loop
]

fetcher = RoadFetcher()

print("Fetching roads for small polygon area...")
try:
    roads = fetcher.fetch_roads_in_polygon(polygon)
    print(f"Fetch complete. Found {len(roads)} road segments.")
    
    if len(roads) > 0:
        print("First road segment coords:", roads[0][:2], "...")
        print("✅ RoadFetcher verification PASSED (Data found)")
    else:
        print("⚠️ RoadFetcher returned 0 roads. Might be empty area or API issue.")
        
except Exception as e:
    print(f"❌ RoadFetcher verification FAILED: {e}")
