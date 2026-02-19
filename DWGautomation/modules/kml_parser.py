"""
KML Parser Module
Parse KML files from Google Earth Pro and extract FTTH network elements.
Handles BOM, namespaces, and various KML structures.
"""
import os
import re
import zipfile
import tempfile
from lxml import etree


# KML namespace
KML_NS = '{http://www.opengis.net/kml/2.2}'


class KMLParser:
    """Parse KML/KMZ files and extract FTTH network data."""
    
    # Keywords to identify FTTH components from placemark names/descriptions
    COMPONENT_KEYWORDS = {
        'tiang': ['tiang', 'pole', 'tg', 'p-'],
        'odp': ['odp', 'optical distribution point', 'fd', 'fat'],
        'odc': ['odc', 'optical distribution cabinet'],
        'olt': ['olt', 'optical line terminal'],
        'closure': ['closure', 'joint', 'sambungan', 'splice'],
        'otp': ['otp', 'ont', 'onu', 'roset'],
        'kabel': ['kabel', 'cable', 'feeder', 'distribusi'],
    }
    
    def __init__(self):
        self.placemarks = []
        self.routes = []
        self.folders = []
        self.raw_tree = None
    
    def parse_file(self, filepath):
        """
        Parse a KML or KMZ file.
        
        Args:
            filepath: Path to the KML/KMZ file
            
        Returns:
            dict with 'placemarks', 'routes', 'folders', and 'summary'
        """
        # Detect actual format by checking magic bytes, not just extension
        # ZIP/KMZ files start with PK (0x50 0x4B)
        is_zip = False
        with open(filepath, 'rb') as f:
            magic = f.read(4)
            is_zip = magic[:2] == b'PK'
        
        if is_zip:
            kml_content = self._extract_kmz(filepath)
        else:
            kml_content = self._read_kml(filepath)
        
        # Parse XML
        self.raw_tree = etree.fromstring(kml_content)
        
        # Extract data
        self._parse_document(self.raw_tree)
        
        return {
            'placemarks': self.placemarks,
            'routes': self.routes,
            'folders': self.folders,
            'summary': self._generate_summary()
        }
    
    def _read_kml(self, filepath):
        """Read KML file, handling BOM and encoding issues."""
        with open(filepath, 'rb') as f:
            content = f.read()
        
        # Remove BOM if present
        if content.startswith(b'\xef\xbb\xbf'):
            content = content[3:]
        
        # Try to detect and fix encoding declaration
        try:
            text = content.decode('utf-8')
        except UnicodeDecodeError:
            text = content.decode('latin-1')
        
        # Ensure proper XML declaration
        if not text.strip().startswith('<?xml'):
            text = '<?xml version="1.0" encoding="UTF-8"?>\n' + text
        
        return text.encode('utf-8')
    
    def _extract_kmz(self, filepath):
        """Extract KML content from a KMZ file."""
        with zipfile.ZipFile(filepath, 'r') as zf:
            for name in zf.namelist():
                if name.endswith('.kml'):
                    content = zf.read(name)
                    # Remove BOM
                    if content.startswith(b'\xef\xbb\xbf'):
                        content = content[3:]
                    return content
        raise ValueError("No KML file found inside KMZ archive")
    
    def _parse_document(self, root):
        """Parse the entire KML document tree."""
        self.placemarks = []
        self.routes = []
        self.folders = []
        
        # Find all folders
        for folder in root.iter(f'{KML_NS}Folder'):
            folder_name = self._get_text(folder, f'{KML_NS}name')
            self.folders.append(folder_name)
        
        # Find all placemarks
        for pm in root.iter(f'{KML_NS}Placemark'):
            self._parse_placemark(pm)
    
    def _parse_placemark(self, pm_element):
        """Parse a single Placemark element."""
        name = self._get_text(pm_element, f'{KML_NS}name') or 'Unnamed'
        description = self._get_text(pm_element, f'{KML_NS}description') or ''
        
        # Get parent folder
        parent = pm_element.getparent()
        folder = ''
        if parent is not None and parent.tag == f'{KML_NS}Folder':
            folder = self._get_text(parent, f'{KML_NS}name') or ''
        
        # Check for Point geometry
        point = pm_element.find(f'.//{KML_NS}Point/{KML_NS}coordinates')
        if point is not None:
            coords = self._parse_coordinates(point.text)
            if coords:
                component_type = self._identify_component(name, description, folder)
                self.placemarks.append({
                    'name': name.strip(),
                    'description': description.strip(),
                    'type': component_type,
                    'folder': folder,
                    'latitude': coords[0][0],
                    'longitude': coords[0][1],
                    'altitude': coords[0][2] if len(coords[0]) > 2 else 0,
                })
        
        # Check for LineString geometry (cable routes)
        linestring = pm_element.find(f'.//{KML_NS}LineString/{KML_NS}coordinates')
        if linestring is not None:
            coords = self._parse_coordinates(linestring.text)
            if coords:
                route_type = self._identify_route_type(name, description, folder)
                self.routes.append({
                    'name': name.strip(),
                    'description': description.strip(),
                    'type': route_type,
                    'folder': folder,
                    'coordinates': [(c[0], c[1]) for c in coords],
                })
        
        # Check for Polygon geometry (coverage areas)
        polygon = pm_element.find(f'.//{KML_NS}Polygon//{KML_NS}coordinates')
        if polygon is not None:
            coords = self._parse_coordinates(polygon.text)
            if coords:
                self.routes.append({
                    'name': name.strip(),
                    'description': description.strip(),
                    'type': 'area_coverage',
                    'folder': folder,
                    'coordinates': [(c[0], c[1]) for c in coords],
                })
    
    def _parse_coordinates(self, coord_text):
        """
        Parse KML coordinate string.
        KML format: longitude,latitude,altitude (space separated for multiple)
        
        Returns list of (latitude, longitude, altitude) tuples.
        """
        if not coord_text:
            return []
        
        coords = []
        # Split by whitespace (handles spaces, newlines, tabs)
        parts = coord_text.strip().split()
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            values = part.split(',')
            if len(values) >= 2:
                try:
                    lng = float(values[0])
                    lat = float(values[1])
                    alt = float(values[2]) if len(values) > 2 else 0.0
                    coords.append((lat, lng, alt))
                except ValueError:
                    continue
        
        return coords
    
    def _identify_component(self, name, description, folder):
        """Identify FTTH component type from name/description/folder."""
        search_text = f"{name} {description} {folder}".lower()
        
        for comp_type, keywords in self.COMPONENT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in search_text:
                    return comp_type
        
        return 'tiang'  # Default to tiang/pole
    
    def _identify_route_type(self, name, description, folder):
        """Identify route/cable type."""
        search_text = f"{name} {description} {folder}".lower()
        
        if any(kw in search_text for kw in ['feeder', 'fd']):
            return 'kabel_feeder'
        elif any(kw in search_text for kw in ['distribusi', 'dist', 'drop']):
            return 'kabel_distribusi'
        else:
            return 'kabel_feeder'  # Default
    
    def _get_text(self, element, tag):
        """Safely get text content of a child element."""
        child = element.find(tag)
        if child is not None and child.text:
            return child.text
        return ''
    
    def _generate_summary(self):
        """Generate a summary of parsed data."""
        type_counts = {}
        for pm in self.placemarks:
            t = pm['type']
            type_counts[t] = type_counts.get(t, 0) + 1
        
        route_counts = {}
        for r in self.routes:
            t = r['type']
            route_counts[t] = route_counts.get(t, 0) + 1
        
        total_route_length = 0
        for r in self.routes:
            if len(r['coordinates']) > 1:
                for i in range(len(r['coordinates']) - 1):
                    # Approximate distance in degrees (rough estimate for summary)
                    dlat = r['coordinates'][i+1][0] - r['coordinates'][i][0]
                    dlng = r['coordinates'][i+1][1] - r['coordinates'][i][1]
                    total_route_length += (dlat**2 + dlng**2) ** 0.5 * 111000  # rough meters
        
        return {
            'total_placemarks': len(self.placemarks),
            'total_routes': len(self.routes),
            'total_folders': len(self.folders),
            'component_counts': type_counts,
            'route_counts': route_counts,
            'estimated_cable_length_m': round(total_route_length, 1),
        }
