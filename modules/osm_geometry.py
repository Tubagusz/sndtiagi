
import requests
import time
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.ops import transform
import logging

class OSMGeometry:
    """Fetches building footprints from OpenStreetMap via Overpass API."""
    
    OVERPASS_URL = "https://overpass-api.de/api/interpreter"
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def fetch_buildings_around_points(self, points, buffer_deg=0.002):
        """
        Fetch buildings in the BBOX containing all points + buffer.
        
        Args:
            points: List of dicts {'lat': float, 'lon': float}
            buffer_deg: Roughly 200m buffer (0.002 deg)
            
        Returns:
            List of Shapely Polygons representing buildings.
        """
        if not points:
            return []
            
        lats = [p['lat'] for p in points]
        lons = [p['lon'] for p in points]
        
        min_lat, max_lat = min(lats) - buffer_deg, max(lats) + buffer_deg
        min_lon, max_lon = min(lons) - buffer_deg, max(lons) + buffer_deg
        
        # Overpass Query (south, west, north, east)
        bbox_str = f"{min_lat},{min_lon},{max_lat},{max_lon}"
        
        query = f"""
        [out:json][timeout:25];
        (
          way["building"]({bbox_str});
          relation["building"]({bbox_str});
        );
        out body;
        >;
        out skel qt;
        """
        
        try:
            response = requests.post(self.OVERPASS_URL, data=query)
            response.raise_for_status()
            data = response.json()
            
            return self._parse_buildings(data)
            
        except Exception as e:
            self.logger.error(f"Error fetching OSM building data: {e}")
            print(f"Error fetching OSM building data: {e}")
            return []

    def _parse_buildings(self, data):
        """Parse OSM JSON into Shapely Polygons."""
        nodes = {}
        for element in data.get('elements', []):
            if element['type'] == 'node':
                nodes[element['id']] = (element['lon'], element['lat']) # x, y
        
        buildings = []
        for element in data.get('elements', []):
            if element['type'] == 'way':
                way_nodes = element.get('nodes', [])
                way_coords = []
                
                for node_id in way_nodes:
                    if node_id in nodes:
                        way_coords.append(nodes[node_id])
                
                if len(way_coords) < 3:
                    continue
                    
                # Ensure closed
                if way_coords[0] != way_coords[-1]:
                    way_coords.append(way_coords[0])
                    
                try:
                    poly = Polygon(way_coords)
                    if poly.is_valid:
                        buildings.append(poly)
                    else:
                        buildings.append(poly.buffer(0)) # Fix invalid
                except Exception:
                    continue
                    
        return buildings

    def associate_points_to_buildings(self, points, buildings):
        """
        Link each point to its containing building, or nearest building within threshold.
        
        Args:
            points: List of dicts {'lat': float, 'lon': float, ...}
            buildings: List of Shapely Polygons
        
        Returns:
            Dictionary {point_index: building_centroid_tuple (lat, lon) or None}
            If a point is inside a building, use the building centroid.
        """
        if not buildings:
            return {}
            
        point_map = {}
        
        # Build spatial index or just brute force for small N? 
        # Brute force O(N*M) is fine for N, M < 1000.
        
        for i, p_data in enumerate(points):
            pt = Point(p_data['lon'], p_data['lat'])
            
            # 1. Check strict containment
            match = None
            for b in buildings:
                if b.contains(pt):
                    match = b
                    break
            
            # 2. If not contained, check nearest distance (e.g. 10m tolerance)
            if not match:
                nearest_dist = float('inf')
                nearest_b = None
                for b in buildings:
                    dist = b.distance(pt) # degrees, roughly.
                    # 0.0001 deg ~ 11 meters
                    if dist < 0.00015 and dist < nearest_dist: 
                        nearest_dist = dist
                        nearest_b = b
                match = nearest_b
            
            if match:
                # Use building centroid
                # Shapely centroid is (lon, lat)
                c = match.centroid
                point_map[i] = (c.y, c.x) # (lat, lon)
                
        return point_map
