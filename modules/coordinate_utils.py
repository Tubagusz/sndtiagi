"""
Coordinate Utilities
Convert WGS84 (lat/lng) from Google Earth KML to local Cartesian coordinates for DXF.
Uses UTM projection via pyproj if available, otherwise falls back to simple math conversion.
"""
import math

# Try importing pyproj; fall back to simple math if unavailable
try:
    from pyproj import Transformer, CRS
    HAS_PYPROJ = True
except ImportError:
    HAS_PYPROJ = False


class CoordinateConverter:
    """Converts geographic coordinates (WGS84) to projected coordinates for DXF."""
    
    def __init__(self):
        self.transformer = None
        self.origin_lat = 0
        self.origin_lng = 0
        self.origin_x = 0
        self.origin_y = 0
        self.scale = 1.0
        self._initialized = False
    
    def _get_utm_zone(self, longitude):
        """Calculate UTM zone from longitude."""
        return int((longitude + 180) / 6) + 1
    
    def _get_utm_crs(self, latitude, longitude):
        """Get the appropriate UTM CRS for a given lat/lng."""
        zone = self._get_utm_zone(longitude)
        hemisphere = 'north' if latitude >= 0 else 'south'
        epsg = 32600 + zone if hemisphere == 'north' else 32700 + zone
        return CRS.from_epsg(epsg)
    
    def initialize(self, reference_lat, reference_lng, scale=1.0):
        """
        Initialize converter with a reference point.
        All other coordinates will be relative to this origin.
        """
        self.scale = scale
        self.origin_lat = reference_lat
        self.origin_lng = reference_lng
        
        if HAS_PYPROJ:
            utm_crs = self._get_utm_crs(reference_lat, reference_lng)
            wgs84 = CRS.from_epsg(4326)
            self.transformer = Transformer.from_crs(wgs84, utm_crs, always_xy=True)
            self.origin_x, self.origin_y = self.transformer.transform(reference_lng, reference_lat)
        
        self._initialized = True
    
    def convert(self, latitude, longitude):
        """
        Convert a single WGS84 coordinate to local DXF coordinate.
        
        Returns:
            Tuple (x, y) in DXF units (meters from origin)
        """
        if not self._initialized:
            self.initialize(latitude, longitude)
        
        if HAS_PYPROJ and self.transformer:
            x, y = self.transformer.transform(longitude, latitude)
            local_x = (x - self.origin_x) * self.scale
            local_y = (y - self.origin_y) * self.scale
        else:
            # Fallback: simple equirectangular projection (good enough for small areas)
            # 1 degree latitude ≈ 111,320 meters
            # 1 degree longitude ≈ 111,320 * cos(latitude) meters
            dlat = latitude - self.origin_lat
            dlng = longitude - self.origin_lng
            local_y = dlat * 111320.0 * self.scale
            local_x = dlng * 111320.0 * math.cos(math.radians(self.origin_lat)) * self.scale
        
        return (round(local_x, 4), round(local_y, 4))
    
    def convert_batch(self, coordinates):
        """Convert a list of (lat, lng) tuples to DXF coordinates."""
        return [self.convert(lat, lng) for lat, lng in coordinates]
    
    def auto_initialize_from_coordinates(self, all_coordinates):
        """Auto-initialize using the centroid of all coordinates."""
        if not all_coordinates:
            return
        
        avg_lat = sum(c[0] for c in all_coordinates) / len(all_coordinates)
        avg_lng = sum(c[1] for c in all_coordinates) / len(all_coordinates)
        self.initialize(avg_lat, avg_lng)
    
    def get_distance(self, coord1, coord2):
        """Calculate distance between two WGS84 coordinates in meters."""
        dxf1 = self.convert(*coord1)
        dxf2 = self.convert(*coord2)
        
        dx = dxf2[0] - dxf1[0]
        dy = dxf2[1] - dxf1[1]
        
        return math.sqrt(dx * dx + dy * dy) / self.scale
