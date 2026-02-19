
import requests
import time
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import clip_by_rect
import logging

class RoadFetcher:
    """Fetches road data from OpenStreetMap via Overpass API."""
    
    OVERPASS_URL = "https://overpass-api.de/api/interpreter"
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def fetch_roads_in_polygon(self, polygon_coords):
        """
        Fetch roads inside a polygon.
        
        Args:
            polygon_coords: List of (lat, lon) tuples defining the boundary.
            
        Returns:
            List of dicts: [{'coordinates': [(lat, lon), ...], 'type': 'residential'}, ...]
        """
        if not polygon_coords or len(polygon_coords) < 3:
            return []
            
        # Create Shapely polygon
        # Shapely uses (x, y) = (lon, lat)
        poly_points = [(lon, lat) for lat, lon in polygon_coords]
        boundary_polygon = Polygon(poly_points)
        
        if not boundary_polygon.is_valid:
            boundary_polygon = boundary_polygon.buffer(0)
            
        # Get bounding box for query
        min_lon, min_lat, max_lon, max_lat = boundary_polygon.bounds
        
        # Overpass Query (south, west, north, east)
        bbox_str = f"{min_lat},{min_lon},{max_lat},{max_lon}"
        
        query = f"""
        [out:json][timeout:25];
        (
          way["highway"]({bbox_str});
        );
        out body;
        >;
        out skel qt;
        """
        
        try:
            response = requests.post(self.OVERPASS_URL, data=query)
            response.raise_for_status()
            data = response.json()
            
            return self._parse_and_clip(data, boundary_polygon)
            
        except Exception as e:
            self.logger.error(f"Error fetching OSM data: {e}")
            print(f"Error fetching OSM data: {e}")
            return []

    def _parse_and_clip(self, data, boundary_polygon):
        """Parse OSM JSON and clip lines to the polygon."""
        nodes = {}
        for element in data.get('elements', []):
            if element['type'] == 'node':
                nodes[element['id']] = (element['lon'], element['lat'])
        
        roads = []
        for element in data.get('elements', []):
            if element['type'] == 'way':
                # Skip footways/cycleways if desired? 
                # For now keep all "highway" tags as requested, maybe filter later.
                highway = element.get('tags', {}).get('highway', 'residential')
                
                way_nodes = element.get('nodes', [])
                way_coords = []
                
                for node_id in way_nodes:
                    if node_id in nodes:
                        way_coords.append(nodes[node_id])
                
                if len(way_coords) < 2:
                    continue
                    
                # Create LineString
                line = LineString(way_coords)
                
                # Check intersection
                if boundary_polygon.intersects(line):
                    intersection = boundary_polygon.intersection(line)
                    
                    if intersection.is_empty:
                        continue
                        
                    if isinstance(intersection, LineString):
                        # Convert back to (lat, lon) format
                        # Shapely is (lon, lat), we need (lat, lon)
                        coords = [(lat, lon) for lon, lat in intersection.coords]
                        roads.append({'coordinates': coords, 'type': highway})
                    elif hasattr(intersection, 'geoms'): # MultiLineString or GeometryCollection
                        for geom in intersection.geoms:
                            if isinstance(geom, LineString):
                                coords = [(lat, lon) for lon, lat in geom.coords]
                                roads.append({'coordinates': coords, 'type': highway})
                                
        return roads
