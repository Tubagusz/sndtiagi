"""

DXF Generator Module

Generates AutoCAD DXF files from parsed KML data using ezdxf.

Creates a complete FTTH network drawing with layers, blocks, labels, and title block.

"""

import os

import ezdxf

from ezdxf import colors

from datetime import datetime

from config import Config

from modules.coordinate_utils import CoordinateConverter

from modules.ftth_components import create_ftth_blocks, BLOCK_MAP

from modules.rule_manager import RuleManager

from modules.road_fetcher import RoadFetcher
from modules.ai_service import AIService





class DXFGenerator:

    """Generate AutoCAD DXF files for FTTH network designs."""

    

    def __init__(self, project_name='FTTH Project', scale=1.0):

        self.project_name = project_name

        self.scale = scale

        self.doc = None

        self.msp = None

        self.converter = CoordinateConverter()

        self.log_callback = None

        

        # Load rules

        self.rule_manager = RuleManager()

        self.layers = self.rule_manager.get_layer_config()

        self.block_map = self.rule_manager.get_block_mapping()
        
        # Cache for roads (for rotation calculation)
        self.cached_roads = []
        
        # AI Service
        self.ai_service = AIService()

    

    def set_log_callback(self, callback):

        """Set a callback function for logging progress."""

        self.log_callback = callback

    

    def _log(self, message):

        """Log a message via callback if available."""

        if self.log_callback:

            self.log_callback(message)

    

    def generate(self, parsed_data, output_path=None, project_info=None, fetch_roads=False, use_ai=False):

        """

        Generate a complete DXF file from parsed KML data.

        

        Args:

            parsed_data: dict from KMLParser.parse_file() with 'placemarks' and 'routes'

            output_path: Path for output DXF file (auto-generated if None)

            project_info: dict with project metadata (name, location, designer, etc.)

            fetch_roads: bool, if True fetch OSM roads inside boundary

            

        Returns:

            Path to generated DXF file

        """

        if output_path is None:

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

            output_path = os.path.join(Config.OUTPUT_FOLDER, f'FTTH_{timestamp}.dxf')

        

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        

        self._log('🔧 Initializing DXF document...')

        self._init_document()

        

        self._log('📐 Setting up coordinate system...')

        self._init_coordinates(parsed_data)

        

        self._log('🏗️ Creating FTTH component blocks...')

        create_ftth_blocks(self.doc)

        

        if fetch_roads:
            self._log('🛣️ Fetching roads from OpenStreetMap...')
            self._fetch_and_draw_roads(parsed_data.get('routes', []))

        # Place components AFTER roads (to allow rotation based on roads)
        self._log('📍 Placing components...')
        self._place_placemarks(parsed_data.get('placemarks', []))
        
        self._log('🔌 Drawing cable routes...')
        self._draw_routes(parsed_data.get('routes', []), use_ai=use_ai)

        

        self._log('📝 Adding title block...')

        self._add_title_block(project_info or {})

        

        self._log(f'💾 Saving DXF to {os.path.basename(output_path)}...')

        self.doc.saveas(output_path)

        

        self._log(f'✅ DXF file generated successfully!')

        return output_path

    

    def _init_document(self):

        """Initialize a new DXF document with layers."""

        self.doc = ezdxf.new(Config.DXF_VERSION)

        self.msp = self.doc.modelspace()

        

        # Create layers

        # Create layers

        for layer_name, props in self.layers.items():

            color = props.get('color', 7) if isinstance(props, dict) else props

            self.doc.layers.new(

                name=layer_name,

                dxfattribs={'color': color}

            )

    

    def _init_coordinates(self, parsed_data):

        """Initialize coordinate converter from all data points."""

        all_coords = []

        

        for pm in parsed_data.get('placemarks', []):

            all_coords.append((pm['latitude'], pm['longitude']))

        

        for route in parsed_data.get('routes', []):

            all_coords.extend(route['coordinates'])

        

        if all_coords:

            self.converter.auto_initialize_from_coordinates(all_coords)

            self.converter.scale = self.scale

    

    def _place_placemarks(self, placemarks):

        """Place all placemarks as block inserts with labels.

        Homepass points get the HOMEPASS block (magenta rectangle) with label inside.

        """

        # Classify: homepass vs other components (same logic as LISP generator)

        homepass_points = []

        other_points = []

        

        for pm in placemarks:

            folder = pm.get('folder', '').lower()

            name = pm.get('name', '').lower()

            ptype = pm.get('type', '')

            

            if ptype == 'odp' or 'fdt' in folder or 'fdt' in name or 'odc' in name or ptype in ('odc', 'olt', 'closure'):

                other_points.append(pm)

            else:

                homepass_points.append(pm)

        

        # Place homepass as magenta rectangles with label

        for i, pm in enumerate(homepass_points):

            x, y = self.converter.convert(pm['latitude'], pm['longitude'])

            

            # Calculate rotation to face nearest road
            rotation = 0
            if self.cached_roads:
                 rotation = self._calculate_rotation((x, y))

            # Insert HOMEPASS block (magenta rectangle)

            self.msp.add_blockref(

                'HOMEPASS',

                insert=(x, y),

                dxfattribs={
                    'layer': 'HOMEPASS_POINT',
                    'xscale': 1.0,
                    'yscale': 1.0,
                    'rotation': rotation
                }
            )



            

            # Label inside the rectangle

            label_text = pm.get('name', f'HH-{i+1}')

            self.msp.add_text(

                label_text,

                height=0.8,

                dxfattribs={

                    'layer': 'HOMEPASS_POINT',

                    'color': 6,  # Magenta

                    'halign': ezdxf.const.CENTER,

                    'valign': ezdxf.const.MIDDLE,

                    'insert': (x, y),

                    'align_point': (x, y),

                }

            )

            

            if (i + 1) % 50 == 0:

                self._log(f'  Placed {i + 1}/{len(homepass_points)} homepass...')

        

        self._log(f'  ✓ Placed {len(homepass_points)} homepass points')
        
    def _calculate_rotation(self, point):
        """Find nearest road segment and calculate angle to face it."""
        if not self.cached_roads:
            return 0
            
        px, py = point
        min_dist = float('inf')
        best_angle = 0
        
        import math
        
        # Iterate all fetched roads (already converted to DXF coords in cached_roads)
        # Note: We need to cache converted roads first! 
        # Revision: road fetching happens AFTER placemarks if we follow current order.
        # We need to fetch roads BEFORE placing placemarks if we want rotation.
        # OR we just accept that we need to re-fetch/cache them.
        
        for road_poly in self.cached_roads:
            points = road_poly
            for i in range(len(points) - 1):
                p1 = points[i]
                p2 = points[i+1]
                
                # Distance from point to segment p1-p2
                # Project point onto line
                l2 = (p2[0]-p1[0])**2 + (p2[1]-p1[1])**2
                if l2 == 0: continue
                
                t = ((px-p1[0])*(p2[0]-p1[0]) + (py-p1[1])*(p2[1]-p1[1])) / l2
                t = max(0, min(1, t))
                
                proj_x = p1[0] + t * (p2[0]-p1[0])
                proj_y = p1[1] + t * (p2[1]-p1[1])
                
                dist = (px-proj_x)**2 + (py-proj_y)**2
                
                if dist < min_dist:
                    min_dist = dist
                    # Angle of the road segment
                    dx = p2[0] - p1[0]
                    dy = p2[1] - p1[1]
                    angle_rad = math.atan2(dy, dx)
                    angle_deg = math.degrees(angle_rad)
                    
                    # We want the block to align with the road
                    # usually means rotation = road_angle
                    best_angle = angle_deg
        
        return best_angle

        

        # Place other components (tiang, ODP, ODC, etc.) as before

        for i, pm in enumerate(other_points):

            x, y = self.converter.convert(pm['latitude'], pm['longitude'])

            comp_type = pm.get('type', 'tiang')

            block_name = self.block_map.get(comp_type, 'TIANG')

            

            self.msp.add_blockref(

                block_name,

                insert=(x, y),

                dxfattribs={

                    'layer': self._get_layer_for_type(comp_type),

                    'xscale': 1.0,

                    'yscale': 1.0,

                }

            )

            

            label_text = pm.get('name', f'{comp_type.upper()}-{i+1}')

            self.msp.add_text(

                label_text,

                height=1.5,

                dxfattribs={

                    'layer': 'LABEL',

                    'color': 7,

                    'halign': ezdxf.const.CENTER,

                    'insert': (x, y + 3),

                    'align_point': (x, y + 3),

                }

            )

        

        self._log(f'  ✓ Placed {len(other_points)} other components')

    

    def _draw_routes(self, routes, use_ai=False):

        """Draw all cable routes as polylines."""

        for i, route in enumerate(routes):

            if not route['coordinates']:

                continue

            

            # Convert coordinates

            # Try AI Routing first if enabled
            points = route['coordinates']
            if use_ai and len(points) >= 2:
                start = points[0]
                end = points[-1]
                # Only use AI for straight lines (start and end only), 
                # implying user wants a path between them
                if len(points) == 2:
                    ai_path = self.ai_service.suggest_cable_route(start, end)
                    if ai_path:
                        points = ai_path
                        self._log(f"  ✨ AI routed connection {i+1}")
            
            # Convert coordinates
            dxf_coords = self.converter.convert_batch(points)

            route_type = route.get('type', 'kabel_feeder')

            

            # Determine layer and style

            if route_type == 'kabel_feeder':

                layer = 'KABEL_FEEDER'

                lineweight = 50  # 0.50mm

            elif route_type == 'kabel_distribusi':

                layer = 'KABEL_DISTRIBUSI'

                lineweight = 30  # 0.30mm

            elif route_type == 'area_coverage':

                layer = 'AREA_COVERAGE'

                lineweight = 13  # 0.13mm

            else:

                layer = 'KABEL_FEEDER'

                lineweight = 50

            

            # Draw polyline

            self.msp.add_lwpolyline(

                dxf_coords,

                dxfattribs={

                    'layer': layer,

                    'const_width': 0.3 if route_type != 'area_coverage' else 0.1,

                }

            )

            

            # Add route label at midpoint

            if len(dxf_coords) >= 2:

                mid_idx = len(dxf_coords) // 2

                mid_x, mid_y = dxf_coords[mid_idx]

                

                self.msp.add_text(

                    route.get('name', f'Route-{i+1}'),

                    height=1.2,

                    dxfattribs={

                        'layer': 'LABEL',

                        'color': 7,

                        'halign': ezdxf.const.CENTER,

                        'insert': (mid_x, mid_y + 2),

                        'align_point': (mid_x, mid_y + 2),

                    }

                )

        

        self._log(f'  ✓ Drew {len(routes)} cable routes')

    

    def _add_title_block(self, project_info):

        """Add a title block in the lower-right area of the drawing."""

        # Calculate drawing extents

        extents = self._get_drawing_extents()

        if not extents:

            return

        

        min_x, min_y, max_x, max_y = extents

        

        # Title block position (bottom-right, with margin)

        tb_width = 80

        tb_height = 40

        tb_x = max_x + 20

        tb_y = min_y

        

        # Border

        border_points = [

            (tb_x, tb_y),

            (tb_x + tb_width, tb_y),

            (tb_x + tb_width, tb_y + tb_height),

            (tb_x, tb_y + tb_height),

            (tb_x, tb_y),

        ]

        self.msp.add_lwpolyline(

            border_points,

            dxfattribs={'layer': 'TITLE_BLOCK', 'const_width': 0.5}

        )

        

        # Horizontal dividers

        for offset_y in [8, 16, 24, 32]:

            self.msp.add_line(

                start=(tb_x, tb_y + offset_y),

                end=(tb_x + tb_width, tb_y + offset_y),

                dxfattribs={'layer': 'TITLE_BLOCK'}

            )

        

        # Title block content

        text_x = tb_x + 4

        texts = [

            (tb_y + 35, f"PROJECT: {project_info.get('name', self.project_name)}", 2.5),

            (tb_y + 27, f"LOCATION: {project_info.get('location', '-')}", 1.8),

            (tb_y + 19, f"DESIGNER: {project_info.get('designer', '-')}", 1.8),

            (tb_y + 11, f"DATE: {datetime.now().strftime('%Y-%m-%d')}", 1.8),

            (tb_y + 3, f"SCALE: {project_info.get('scale', '1:1')} | FTTH AutoCAD Automation", 1.5),

        ]

        

        for ty, text, height in texts:

            self.msp.add_text(

                text,

                height=height,

                dxfattribs={

                    'layer': 'TITLE_BLOCK',

                    'insert': (text_x, ty),

                }

            )

    

    def _get_drawing_extents(self):

        """Calculate the bounding box of all drawing entities."""

        min_x = min_y = float('inf')

        max_x = max_y = float('-inf')

        found = False

        

        for entity in self.msp:

            try:

                if hasattr(entity, 'dxf') and hasattr(entity.dxf, 'insert'):

                    x, y = entity.dxf.insert.x, entity.dxf.insert.y

                    min_x = min(min_x, x)

                    min_y = min(min_y, y)

                    max_x = max(max_x, x)

                    max_y = max(max_y, y)

                    found = True

            except Exception:

                continue

        

        if not found:

            return None

        

        return (min_x, min_y, max_x, max_y)

    

    def _get_layer_for_type(self, comp_type):

        """Map component type to DXF layer name."""

        # Simple mapping: component type -> Block Name -> Layer Name (often same)

        # Default fallback

        block = self.block_map.get(comp_type, 'TIANG')

        

        # Check if block name is also a layer name

        if block in self.layers:

            return block

            

        # Fallback to hardcoded common mappings if not found directly

        layer_map = {

            'tiang': 'TIANG',

            'odp': 'ODP',

            'odc': 'ODC',

            'olt': 'OLT',

            'closure': 'TIANG',

            'otp': 'ODP',

            'kabel': 'KABEL_FEEDER',

        }

        return layer_map.get(comp_type, 'TIANG')

    def _fetch_and_draw_roads(self, routes):
        """Fetch roads inside boundary and draw them."""
        # Find boundary polygon (area_coverage)
        boundary = next((r for r in routes if r.get('type') == 'area_coverage'), None)
        
        if not boundary:
            self._log('⚠️ No boundary polygon found. Using bounding box of all elements.')
            # Calculate bounding box from all placemarks and routes
            all_lat = []
            all_lon = []
            
            # From route coordinates
            for r in routes:
               for lat, lon in r['coordinates']:
                   all_lat.append(lat)
                   all_lon.append(lon)
                   
            # From placemarks (we need to access them, but they are not passed to this method directly)
            # However, routes usually span the area. If no routes, we can't do much.
            
            if not all_lat:
                self._log('❌ No coordinates found to determine road area.')
                return

            min_lat, max_lat = min(all_lat), max(all_lat)
            min_lon, max_lon = min(all_lon), max(all_lon)
            
            # Create a rectangle polygon (Start -> TopRight -> BottomRight -> BottomLeft -> Start)
            # Shapely/OSM expects (lat, lon)
            boundary_coords = [
                (min_lat, min_lon),
                (max_lat, min_lon),
                (max_lat, max_lon),
                (min_lat, max_lon),
                (min_lat, min_lon) # Close loop
            ]
        else:
            boundary_coords = boundary['coordinates']

        fetcher = RoadFetcher()
        roads = fetcher.fetch_roads_in_polygon(boundary_coords)
        
        if not roads:
            self._log('⚠️ No roads found in area.')
            return
            
        self._log(f'  ✓ Found {len(roads)} road segments.')
        
        self._log(f'  ✓ Found {len(roads)} road segments.')
        
        # Draw roads
        layer = 'JALAN' 
        if layer not in self.doc.layers:
             self.doc.layers.new(name=layer, dxfattribs={'color': 9})

        for road_data in roads:
            # Handle both new dict format and legacy list format (just in case)
            if isinstance(road_data, dict):
                coords = road_data['coordinates']
                rtype = road_data.get('type', 'residential')
            else:
                coords = road_data
                rtype = 'residential'
                
            dxf_coords = self.converter.convert_batch(coords)
            
            # Cache for rotation calculation
            self.cached_roads.append(dxf_coords)
            
            # Determine width based on type (meters)
            # Converted to drawing units (assuming 1 unit = 1 meter)
            if rtype in ['primary', 'trunk', 'motorway']:
                width = 8.0
            elif rtype in ['secondary', 'tertiary']:
                width = 6.0
            else:
                width = 4.0 # Residential default
            
            self._draw_road_with_width(dxf_coords, width, layer)

    
    def _draw_road_with_width(self, points, width, layer):
        """Draw a road as two parallel lines (visual width)."""
        if len(points) < 2:
            return

        # Simple offset algorithm
        # For each segment, calculate normal vector and offset left/right
        left_side = []
        right_side = []
        
        half_width = width / 2.0
        
        import math
        
        for i in range(len(points) - 1):
            p1 = points[i]
            p2 = points[i+1]
            
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            dist = math.sqrt(dx*dx + dy*dy)
            
            if dist == 0: continue
            
            # Unit normal vector (-dy, dx)
            nx = -dy / dist
            ny = dx / dist
            
            # Offset points
            # P1 Left
            p1_l = (p1[0] + nx * half_width, p1[1] + ny * half_width)
            # P1 Right
            p1_r = (p1[0] - nx * half_width, p1[1] - ny * half_width)
            
            # P2 Left
            p2_l = (p2[0] + nx * half_width, p2[1] + ny * half_width)
            # P2 Right
            p2_r = (p2[0] - nx * half_width, p2[1] - ny * half_width)
            
            left_side.extend([p1_l, p2_l])
            right_side.extend([p1_r, p2_r])
            
        # Draw outlines
        # Note: This simple offset creates gaps at sharp turns. 
        # For true parallel curves, we'd need intersection logic.
        # But for visual effect at this scale, disconnected segments or simple polyline is okay.
        # Better approach: Create separate polylines for left/right
        
        # We will draw individual segments to avoid "spaghetti" at turns for now,
        # or just one polyline if points are ordered (they are, but duplicates exist).
        # Let's try drawing simple continuous lines by just checking continuity or relying on visual overlap.
        
        # Improved: Just draw the computed contour? 
        # Actually, simpler visual hack: Draw thick lwpolyline? 
        # User wants "Real" look. Thick line is okay, but double line looks more like a map.
        # Let's try drawing the left and right borders.
        
        # To make it cleaner, let's just offset the original polyline points.
        # But we need to handle corners. 
        
        # Minimal viable "Real" look: Draw center line with distinct thickness?
        # User said "not just one line". Double line is preferred.
        
        # Let's draw the generated segments.
        for i in range(0, len(left_side), 2):
            self.msp.add_line(left_side[i], left_side[i+1], dxfattribs={'layer': layer, 'color': 9})
            self.msp.add_line(right_side[i], right_side[i+1], dxfattribs={'layer': layer, 'color': 9})
