"""
AutoLISP Generator Module
Generates AutoLISP (.lsp) scripts from parsed KML data for FTTH network design.
Uses (entmake) for fast entity creation in AutoCAD.

CLEAN OUTPUT VERSION:
- Homepass as small magenta rectangles with labels inside
- ODP labeled neatly at cluster center
- Cable routing as clean polylines (no spider-web)
- Boundary polygons with minimal labels
"""
import os
import math
from datetime import datetime
from modules.coordinate_utils import CoordinateConverter
from modules.rule_manager import RuleManager
from modules.road_fetcher import RoadFetcher


class LispGenerator:
    """Generate AutoLISP scripts for FTTH network design from KML data."""
    
    ODP_CLUSTER_SIZE = 16  # Homepass per ODP
    
    def __init__(self):
        self.converter = CoordinateConverter()
        self.lines = []
        self.log_callback = None
        self._scale_factor = 1.0
        
        # Load rules
        self.rule_manager = RuleManager()
        self.layers = self.rule_manager.get_layer_config()
    
    def set_log_callback(self, callback):
        self.log_callback = callback
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _emit(self, line):
        self.lines.append(line)
    
    def _comment(self, text):
        self._emit(f';; {text}')
    
    def _calculate_scale(self, all_coords):
        """Calculate appropriate symbol/text scale from data extent."""
        if len(all_coords) < 2:
            return 1.0
        
        xs = [self.converter.convert(lat, lng)[0] for lat, lng in all_coords[:50]]
        ys = [self.converter.convert(lat, lng)[1] for lat, lng in all_coords[:50]]
        
        extent_x = max(xs) - min(xs) if xs else 1
        extent_y = max(ys) - min(ys) if ys else 1
        extent = max(extent_x, extent_y)
        
        if extent == 0:
            return 1.0
        
        # Target: drawing fits in ~500-1000 units, scale symbols accordingly
        # For a typical FTTH area (~500-2000m), scale ~1.0-2.0
        scale = max(0.5, extent / 500.0)
        return scale
    
    def generate(self, parsed_data, output_path=None, fetch_roads=False):
        """Generate complete AutoLISP script from parsed KML data."""
        if output_path is None:
            from config import Config
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = os.path.join(Config.OUTPUT_FOLDER, f'FTTH_{timestamp}.lsp')
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self.lines = []
        
        # Collect all coordinates for initialization
        self._log('📐 Initializing UTM coordinate converter...')
        all_coords = []
        for pm in parsed_data.get('placemarks', []):
            all_coords.append((pm['latitude'], pm['longitude']))
        for route in parsed_data.get('routes', []):
            all_coords.extend(route['coordinates'])
        
        if all_coords:
            self.converter.auto_initialize_from_coordinates(all_coords)
        
        self._scale_factor = self._calculate_scale(all_coords)
        self._log(f'📏 Drawing scale factor: {self._scale_factor:.2f}')
        
        # Generate LISP
        self._log('📝 Generating AutoLISP script...')
        self._write_header()
        self._write_layers()
        
        # 1. Boundaries
        self._log('🔲 Drawing boundaries...')
        boundaries = [r for r in parsed_data.get('routes', []) if r['type'] == 'area_coverage']
        self._write_boundaries(boundaries)
        
        # 2. Classify placemarks
        placemarks = parsed_data.get('placemarks', [])
        homepass_points, fdt_points = self._classify_placemarks(placemarks)
        
        # 3. FDT points
        self._log(f'📡 Plotting {len(fdt_points)} FDTs...')
        self._write_fdt_points(fdt_points)
        
        # 4. Homepass points (clean — small dots, no labels)
        self._log(f'🏠 Plotting {len(homepass_points)} Homepass...')
        self._write_homepass_points(homepass_points)
        
        # 5. Cluster into ODPs
        self._log(f'📦 Clustering into ODPs (16 per ODP)...')
        odp_clusters = self._cluster_homepass(homepass_points)
        self._write_odp_blocks(odp_clusters)
        
        # 6. Cable routing (clean polylines, not spider-web)
        self._log('🔌 Routing cables...')
        self._write_cable_routing(odp_clusters, fdt_points)
        
        # 7. Existing KML routes
        routes = [r for r in parsed_data.get('routes', []) if r['type'] != 'area_coverage']
        if routes:
            self._log(f'📏 Drawing {len(routes)} KML routes...')
            self._write_existing_routes(routes)
            
        # 8. OSM Roads
        if fetch_roads:
            self._log('🛣️ Fetching roads from OpenStreetMap...')
            self._fetch_and_write_roads(parsed_data.get('routes', []))
        
        # 8. Footer
        self._write_footer(len(homepass_points), len(odp_clusters), len(fdt_points))
        
        self._log(f'💾 Saving to {os.path.basename(output_path)}...')
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(self.lines))
        
        self._log(f'✅ AutoLISP generated! {len(self.lines)} lines')
        return output_path
    
    # ==========================================
    # Placemark Classification
    # ==========================================
    
    def _classify_placemarks(self, placemarks):
        """Separate placemarks into homepass vs FDT."""
        homepass = []
        fdt = []
        
        for pm in placemarks:
            folder = pm.get('folder', '').lower()
            name = pm.get('name', '').lower()
            ptype = pm.get('type', '')
            
            if ptype == 'odp' or 'fdt' in folder or 'fdt' in name or 'odc' in name:
                fdt.append(pm)
            else:
                homepass.append(pm)
        
        return homepass, fdt
    
    # ==========================================
    # LISP Writers
    # ==========================================
    
    def _write_header(self):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._comment('=' * 60)
        self._comment('FTTH AutoCAD Automation - AutoLISP Script')
        self._comment(f'Generated: {ts}')
        self._comment('Project: ROYAL GARDEN')
        self._comment('Usage: APPLOAD > ketik FTTH-GENERATE')
        self._comment('=' * 60)
        self._emit('')
        self._emit('(defun c:FTTH-GENERATE (/ old-osmode old-cmdecho)')
        self._emit('  (setq old-osmode (getvar "OSMODE"))')
        self._emit('  (setq old-cmdecho (getvar "CMDECHO"))')
        self._emit('  (setvar "OSMODE" 0)')
        self._emit('  (setvar "CMDECHO" 0)')
        self._emit('  (command "_.UNDO" "_Begin")')
        self._emit('  (princ "\\nFTTH Generation started...")')
        self._emit('')
    
    def _write_layers(self):
        self._comment('--- Layer Creation ---')
        for layer_name, props in self.layers.items():
            self._emit(f'  (entmake (list')
            self._emit(f'    \'(0 . "LAYER")')
            self._emit(f'    \'(100 . "AcDbSymbolTableRecord")')
            self._emit(f'    \'(100 . "AcDbLayerTableRecord")')
            self._emit(f'    \'(2 . "{layer_name}")')
            self._emit(f'    \'(70 . 0)')
            self._emit(f'    \'(62 . {props["color"]})')
            self._emit(f'    \'(6 . "{props["linetype"]}")')
            self._emit(f'  ))')
        self._emit('')
    
    def _write_boundaries(self, boundary_routes):
        """Draw boundary polygons — only label the main boundary."""
        self._comment('--- Boundaries ---')
        
        for route in boundary_routes:
            coords = route['coordinates']
            name = route.get('name', 'Boundary')
            if len(coords) < 3:
                continue
            
            is_main = any(kw in name.lower() for kw in ['perum', 'royal', 'boundary perum', 'cluster'])
            layer = 'BOUNDARY' if is_main else 'BOUNDARY_FAT'
            
            self._emit(f'  ;; {name}')
            self._emit(f'  (entmake (list')
            self._emit(f'    \'(0 . "LWPOLYLINE")')
            self._emit(f'    \'(100 . "AcDbEntity")')
            self._emit(f'    \'(8 . "{layer}")')
            self._emit(f'    \'(100 . "AcDbPolyline")')
            self._emit(f'    \'(90 . {len(coords)})')
            self._emit(f'    \'(70 . 1)')
            
            for lat, lng in coords:
                x, y = self.converter.convert(lat, lng)
                self._emit(f'    (cons 10 (list {x:.4f} {y:.4f} 0.0))')
            
            self._emit(f'  ))')
            
            # Only label the main boundary, not every FAT cluster
            if is_main:
                cx = sum(self.converter.convert(lat, lng)[0] for lat, lng in coords) / len(coords)
                cy = sum(self.converter.convert(lat, lng)[1] for lat, lng in coords) / len(coords)
                s = self._scale_factor
                self._write_text(cx, cy, name, 'LABEL', 2.5 * s)
        
        self._emit('')
    
    def _write_fdt_points(self, fdt_points):
        """Draw FDT symbols — double rectangle with label."""
        self._comment('--- FDT Points ---')
        s = self._scale_factor
        
        for pm in fdt_points:
            x, y = self.converter.convert(pm['latitude'], pm['longitude'])
            name = pm.get('name', 'FDT')
            
            hw, hh = 3.0 * s, 2.0 * s
            
            # Outer rect
            self._emit(f'  ;; {name}')
            self._write_rect(x, y, hw, hh, 'FDT')
            # Inner rect
            self._write_rect(x, y, hw - 0.4 * s, hh - 0.4 * s, 'FDT')
            
            # Label below
            self._write_text(x, y - hh - 1.5 * s, name, 'LABEL', 1.2 * s)
        
        self._emit('')
    
    def _write_homepass_points(self, homepass_points):
        """Draw homepass as small magenta rectangles with label text inside."""
        self._comment(f'--- Homepass ({len(homepass_points)}) ---')
        s = self._scale_factor
        hw = 1.8 * s   # half-width of rectangle
        hh = 1.2 * s   # half-height of rectangle
        txt_h = 0.6 * s  # text height inside rect
        
        # Group by folder to generate sequential labels per folder
        folder_counters = {}
        
        for pm in homepass_points:
            x, y = self.converter.convert(pm['latitude'], pm['longitude'])
            
            # Generate label like "HH_L1", "HH_L2" etc.
            name = pm.get('name', '').strip()
            if name:
                label = name
            else:
                folder = pm.get('folder', 'default')
                folder_counters[folder] = folder_counters.get(folder, 0) + 1
                folder_short = folder.replace('LINE ', 'L').replace(' - ', '-').replace(' ', '').upper()
                label = f'HH_{folder_short}{folder_counters[folder]}'
            
            # Rectangle
            self._write_rect(x, y, hw, hh, 'HOMEPASS_POINT')
            
            # Label text inside the rectangle (centered)
            safe = label.replace('\\', '\\\\').replace('"', '\\"')
            self._emit(f'  (entmake (list')
            self._emit(f'    \'(0 . "TEXT")')
            self._emit(f'    \'(100 . "AcDbEntity")')
            self._emit(f'    \'(8 . "HOMEPASS_POINT")')
            self._emit(f'    \'(100 . "AcDbText")')
            self._emit(f'    (cons 10 (list {x:.4f} {y:.4f} 0.0))')
            self._emit(f'    (cons 40 {txt_h:.2f})')
            self._emit(f'    (cons 1 "{safe}")')
            self._emit(f'    \'(72 . 1)')
            self._emit(f'    (cons 11 (list {x:.4f} {y:.4f} 0.0))')
            self._emit(f'    \'(100 . "AcDbText")')
            self._emit(f'    \'(73 . 1)')
            self._emit(f'  ))')
        
        self._emit('')
    
    def _cluster_homepass(self, homepass_points):
        """Cluster homepass into groups of 16 per ODP, ordered by folder."""
        if not homepass_points:
            return []
        
        # Group by folder
        folder_groups = {}
        for i, pm in enumerate(homepass_points):
            folder = pm.get('folder', 'default')
            if folder not in folder_groups:
                folder_groups[folder] = []
            folder_groups[folder].append((i, pm))
        
        clusters = []
        odp_counter = 0
        
        for folder, points in folder_groups.items():
            for chunk_start in range(0, len(points), self.ODP_CLUSTER_SIZE):
                chunk = points[chunk_start:chunk_start + self.ODP_CLUSTER_SIZE]
                
                coords = []
                for idx, pm in chunk:
                    x, y = self.converter.convert(pm['latitude'], pm['longitude'])
                    coords.append((x, y))
                
                cx = sum(c[0] for c in coords) / len(coords)
                cy = sum(c[1] for c in coords) / len(coords)
                
                odp_counter += 1
                
                # Derive short ODP name
                folder_short = folder.replace('LINE ', 'L').replace(' - ', '-').replace(' ', '').upper()
                odp_name = f'ODP-{folder_short}-{odp_counter:02d}'
                
                clusters.append({
                    'cx': cx, 'cy': cy,
                    'name': odp_name,
                    'hp_count': len(chunk),
                    'hp_coords': coords,
                    'folder': folder,
                })
        
        self._log(f'  ✓ {len(clusters)} ODP clusters created')
        return clusters
    
    def _write_odp_blocks(self, clusters):
        """Draw ODP symbols: small rectangle + tiang circle, with label."""
        self._comment(f'--- ODP ({len(clusters)}) ---')
        s = self._scale_factor
        
        for cl in clusters:
            cx, cy = cl['cx'], cl['cy']
            name = cl['name']
            hp = cl['hp_count']
            
            hw, hh = 2.0 * s, 1.5 * s
            
            # ODP rectangle
            self._emit(f'  ;; {name} ({hp} HP)')
            self._write_rect(cx, cy, hw, hh, 'ODP_16_PORT')
            
            # Tiang circle (small)
            r = 1.0 * s
            self._emit(f'  (entmake (list \'(0 . "CIRCLE") \'(100 . "AcDbEntity") \'(8 . "TIANG_T7") \'(100 . "AcDbCircle") (cons 10 (list {cx:.4f} {cy:.4f} 0.0)) (cons 40 {r:.2f})))')
            
            # Label: ODP name only (no HP count to reduce clutter)
            self._write_text(cx, cy + hh + 1.0 * s, name, 'LABEL', 0.8 * s)
        
        self._emit('')
    
    def _write_cable_routing(self, clusters, fdt_points):
        """
        CLEAN cable routing:
        1. FDT → nearest ODP chain via polyline (FO_FEEDER)
        2. ODP-to-ODP chain within same folder (FO_DISTRIBUSI)
        NO spider-web lines from ODP to individual homepass.
        """
        self._comment('--- Cable Routing ---')
        
        if not clusters:
            return
        
        # Convert FDT coords
        fdt_coords = []
        for fdt in fdt_points:
            fx, fy = self.converter.convert(fdt['latitude'], fdt['longitude'])
            fdt_coords.append((fx, fy, fdt.get('name', 'FDT')))
        
        # Group clusters by folder
        folder_clusters = {}
        for cl in clusters:
            folder = cl.get('folder', 'default')
            if folder not in folder_clusters:
                folder_clusters[folder] = []
            folder_clusters[folder].append(cl)
        
        for folder, f_clusters in folder_clusters.items():
            # Sort clusters geographically for clean chain
            # Use nearest-neighbor ordering from the FDT
            if fdt_coords:
                group_cx = sum(c['cx'] for c in f_clusters) / len(f_clusters)
                group_cy = sum(c['cy'] for c in f_clusters) / len(f_clusters)
                nearest_fdt = min(fdt_coords, key=lambda f: (f[0]-group_cx)**2 + (f[1]-group_cy)**2)
                
                # Order clusters by nearest-neighbor chain from FDT
                ordered = self._nearest_neighbor_order(f_clusters, nearest_fdt[0], nearest_fdt[1])
                
                # FEEDER: FDT to first ODP (single line)
                if ordered:
                    first = ordered[0]
                    self._comment(f'Feeder: {nearest_fdt[2]} -> {folder}')
                    self._emit(f'  (entmake (list \'(0 . "LINE") \'(100 . "AcDbEntity") \'(8 . "FO_FEEDER") \'(100 . "AcDbLine") (cons 10 (list {nearest_fdt[0]:.4f} {nearest_fdt[1]:.4f} 0.0)) (cons 11 (list {first["cx"]:.4f} {first["cy"]:.4f} 0.0))))')
            else:
                ordered = f_clusters
            
            # DISTRIBUSI: Chain ODPs together as a polyline
            if len(ordered) >= 2:
                self._comment(f'Distribution chain: {folder}')
                self._emit(f'  (entmake (list')
                self._emit(f'    \'(0 . "LWPOLYLINE")')
                self._emit(f'    \'(100 . "AcDbEntity")')
                self._emit(f'    \'(8 . "FO_DISTRIBUSI")')
                self._emit(f'    \'(100 . "AcDbPolyline")')
                self._emit(f'    \'(90 . {len(ordered)})')
                self._emit(f'    \'(70 . 0)')
                
                for cl in ordered:
                    self._emit(f'    (cons 10 (list {cl["cx"]:.4f} {cl["cy"]:.4f} 0.0))')
                
                self._emit(f'  ))')
        
        self._emit('')
    
    def _nearest_neighbor_order(self, clusters, start_x, start_y):
        """Order clusters by nearest-neighbor from start point for clean routing."""
        remaining = list(clusters)
        ordered = []
        cx, cy = start_x, start_y
        
        while remaining:
            nearest = min(remaining, key=lambda c: (c['cx']-cx)**2 + (c['cy']-cy)**2)
            ordered.append(nearest)
            cx, cy = nearest['cx'], nearest['cy']
            remaining.remove(nearest)
        
        return ordered
    
    def _write_existing_routes(self, routes):
        """Draw polylines from KML linestrings."""
        self._comment('--- KML Routes ---')
        for route in routes:
            coords = route['coordinates']
            if len(coords) < 2:
                continue
            
            name = route.get('name', 'Route')
            rtype = route.get('type', 'kabel_feeder')
            layer = 'FO_FEEDER' if 'feeder' in rtype else 'FO_DISTRIBUSI'
            
            self._emit(f'  ;; {name}')
            self._emit(f'  (entmake (list')
            self._emit(f'    \'(0 . "LWPOLYLINE")')
            self._emit(f'    \'(100 . "AcDbEntity")')
            self._emit(f'    \'(8 . "{layer}")')
            self._emit(f'    \'(100 . "AcDbPolyline")')
            self._emit(f'    \'(90 . {len(coords)})')
            self._emit(f'    \'(70 . 0)')
            
            for lat, lng in coords:
                x, y = self.converter.convert(lat, lng)
                self._emit(f'    (cons 10 (list {x:.4f} {y:.4f} 0.0))')
            
            self._emit(f'  ))')
        
        self._emit('')
    
    # ==========================================
    # Helper writers
    # ==========================================
    
    def _write_rect(self, cx, cy, hw, hh, layer):
        """Draw a closed rectangle centered at (cx, cy)."""
        self._emit(f'  (entmake (list')
        self._emit(f'    \'(0 . "LWPOLYLINE")')
        self._emit(f'    \'(100 . "AcDbEntity")')
        self._emit(f'    \'(8 . "{layer}")')
        self._emit(f'    \'(100 . "AcDbPolyline")')
        self._emit(f'    \'(90 . 4)')
        self._emit(f'    \'(70 . 1)')
        self._emit(f'    (cons 10 (list {cx-hw:.4f} {cy-hh:.4f} 0.0))')
        self._emit(f'    (cons 10 (list {cx+hw:.4f} {cy-hh:.4f} 0.0))')
        self._emit(f'    (cons 10 (list {cx+hw:.4f} {cy+hh:.4f} 0.0))')
        self._emit(f'    (cons 10 (list {cx-hw:.4f} {cy+hh:.4f} 0.0))')
        self._emit(f'  ))')
    
    def _write_text(self, x, y, text, layer, height):
        """Write centered text."""
        safe = text.replace('\\', '\\\\').replace('"', '\\"')
        self._emit(f'  (entmake (list')
        self._emit(f'    \'(0 . "TEXT")')
        self._emit(f'    \'(100 . "AcDbEntity")')
        self._emit(f'    \'(8 . "{layer}")')
        self._emit(f'    \'(100 . "AcDbText")')
        self._emit(f'    (cons 10 (list {x:.4f} {y:.4f} 0.0))')
        self._emit(f'    (cons 40 {height:.2f})')
        self._emit(f'    (cons 1 "{safe}")')
        self._emit(f'    \'(72 . 1)')
        self._emit(f'    (cons 11 (list {x:.4f} {y:.4f} 0.0))')
        self._emit(f'    \'(100 . "AcDbText")')
        self._emit(f'    \'(73 . 1)')
        self._emit(f'  ))')
    
    def _write_footer(self, hp_count, odp_count, fdt_count):
        self._emit('')
        self._comment('--- Cleanup ---')
        self._emit('  (command "_.ZOOM" "_Extents")')
        self._emit('  (command "_.UNDO" "_End")')
        self._emit('  (setvar "OSMODE" old-osmode)')
        self._emit('  (setvar "CMDECHO" old-cmdecho)')
        self._emit(f'  (princ (strcat')
        self._emit(f'    "\\n==============================="')
        self._emit(f'    "\\n  FTTH Generation Complete!"')
        self._emit(f'    "\\n  Homepass: {hp_count}"')
        self._emit(f'    "\\n  ODP (16-port): {odp_count}"')
        self._emit(f'    "\\n  FDT: {fdt_count}"')
        self._emit(f'    "\\n==============================="')
        self._emit(f'  ))')
        self._emit('  (princ)')
        self._emit(')')
        self._emit('')
        self._emit('(princ "\\nFTTH-GENERATE command loaded. Type FTTH-GENERATE to run.")')
        self._emit('(princ)')

    def _fetch_and_write_roads(self, routes):
        """Fetch and draw roads for LISP."""
        boundary = next((r for r in routes if r.get('type') == 'area_coverage'), None)
        
        if not boundary:
            self._log('⚠️ No boundary polygon found for clipping roads.')
            return

        fetcher = RoadFetcher()
        roads = fetcher.fetch_roads_in_polygon(boundary['coordinates'])
        
        if not roads:
            self._log('⚠️ No roads found in area.')
            return
            
        self._log(f'  ✓ Found {len(roads)} road segments.')
        self._comment('--- OSM Roads ---')
        
        for road_coords in roads:
            if len(road_coords) < 2: continue
            
            self._emit(f'  (entmake (list')
            self._emit(f'    \'(0 . "LWPOLYLINE")')
            self._emit(f'    \'(100 . "AcDbEntity")')
            self._emit(f'    \'(8 . "JALAN")')
            self._emit(f'    \'(100 . "AcDbPolyline")')
            self._emit(f'    \'(90 . {len(road_coords)})')
            self._emit(f'    \'(70 . 0)') # Open polyline
            
            for lat, lon in road_coords:
                x, y = self.converter.convert(lat, lon)
                self._emit(f'    (cons 10 (list {x:.4f} {y:.4f} 0.0))')
            
            self._emit(f'  ))')
        
        self._emit('')

