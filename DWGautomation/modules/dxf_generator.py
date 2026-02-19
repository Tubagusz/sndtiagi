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


class DXFGenerator:
    """Generate AutoCAD DXF files for FTTH network designs."""
    
    def __init__(self, project_name='FTTH Project', scale=1.0):
        self.project_name = project_name
        self.scale = scale
        self.doc = None
        self.msp = None
        self.converter = CoordinateConverter()
        self.log_callback = None
    
    def set_log_callback(self, callback):
        """Set a callback function for logging progress."""
        self.log_callback = callback
    
    def _log(self, message):
        """Log a message via callback if available."""
        if self.log_callback:
            self.log_callback(message)
    
    def generate(self, parsed_data, output_path=None, project_info=None):
        """
        Generate a complete DXF file from parsed KML data.
        
        Args:
            parsed_data: dict from KMLParser.parse_file() with 'placemarks' and 'routes'
            output_path: Path for output DXF file (auto-generated if None)
            project_info: dict with project metadata (name, location, designer, etc.)
            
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
        
        self._log('📍 Placing components...')
        self._place_placemarks(parsed_data.get('placemarks', []))
        
        self._log('🔌 Drawing cable routes...')
        self._draw_routes(parsed_data.get('routes', []))
        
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
        for layer_name, color_index in Config.LAYER_COLORS.items():
            self.doc.layers.new(
                name=layer_name,
                dxfattribs={'color': color_index}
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
            
            # Insert HOMEPASS block (magenta rectangle)
            self.msp.add_blockref(
                'HOMEPASS',
                insert=(x, y),
                dxfattribs={
                    'layer': 'HOMEPASS_POINT',
                    'xscale': 1.0,
                    'yscale': 1.0,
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
        
        # Place other components (tiang, ODP, ODC, etc.) as before
        for i, pm in enumerate(other_points):
            x, y = self.converter.convert(pm['latitude'], pm['longitude'])
            comp_type = pm.get('type', 'tiang')
            block_name = BLOCK_MAP.get(comp_type, 'TIANG')
            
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
    
    def _draw_routes(self, routes):
        """Draw all cable routes as polylines."""
        for i, route in enumerate(routes):
            if not route['coordinates']:
                continue
            
            # Convert coordinates
            dxf_coords = self.converter.convert_batch(route['coordinates'])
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
                        'color': Config.LAYER_COLORS.get(layer, 7),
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
