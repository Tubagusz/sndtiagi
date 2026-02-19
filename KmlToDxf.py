import ezdxf
import utm
import io
import re

def kml_to_dxf_bytes(rows):
    """
    Convert KML rows to DXF bytes.
    Projects WGS84 coordinates to UTM and centers drawings relative to the bounding box.
    """
    # 1. Gather all points and convert to UTM
    # We need to find the bounding box to center the drawing
    all_utm_points = [] # list of (easting, northing)
    
    # Structure to hold processed data for drawing
    # [ { 'row': row, 'utm_coords': [(x,y), ...] } ]
    processed_rows = []

    min_x = float('inf')
    min_y = float('inf')
    max_x = float('-inf')
    max_y = float('-inf')

    zone_number = None
    zone_letter = None

    for row in rows:
        raw_coords = row.get('coordinates', [])
        path_utm = []
        
        # raw_coords is [lat, lon, lat, lon...]
        for i in range(0, len(raw_coords), 2):
            if i + 1 < len(raw_coords):
                try:
                    lat = float(raw_coords[i])
                    lon = float(raw_coords[i+1])
                    
                    # Convert to UTM
                    # Force zone if we already have one to ensure continuity?
                    # Generally for a single KML files usually are in one zone.
                    # If not, utm library handles it but coordinates might jump.
                    # We'll rely on utm default behavior for now.
                    if zone_number is None:
                         easting, northing, zn, zl = utm.from_latlon(lat, lon)
                         zone_number = zn
                         zone_letter = zl
                    else:
                         # Force same zone to avoid huge jumps if near border
                         easting, northing, _, _ = utm.from_latlon(lat, lon, force_zone_number=zone_number, force_zone_letter=zone_letter)

                    path_utm.append((easting, northing))
                    
                    if easting < min_x: min_x = easting
                    if northing < min_y: min_y = northing
                    if easting > max_x: max_x = easting
                    if northing > max_y: max_y = northing

                except (ValueError, IndexError):
                    continue
        
        if path_utm:
            processed_rows.append({'row': row, 'utm_coords': path_utm})

    # If no data, return empty DXF
    if not processed_rows:
        doc = ezdxf.new('R2010')
        out = io.StringIO()
        doc.write(out)
        return out.getvalue().encode('utf-8')

    # 2. Initialize DXF
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Add Origin Note in a separate layer
    try:
        doc.layers.new(name="0_INFO", dxfattribs={'color': 7})
    except Exception:
        pass # Layer might exist

    origin_msg = f"ORIGIN (0,0) corresponds to UTM Zone {zone_number}{zone_letter} E:{min_x:.2f} N:{min_y:.2f}"
    msp.add_text(origin_msg, dxfattribs={
        'layer': '0_INFO', 
        'height': 2.0,
        'insert': (0, -5)
    })

    # 3. Draw Entities
    for item in processed_rows:
        row = item['row']
        coords = item['utm_coords']
        
        # Layer Name (Sanitized)
        folder = row.get('folder', 'Uncategorized')
        # Allowed chars: letters, digits, space, -, _, . (AutoCAD strict is better)
        layer_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', folder)
        
        # Create layer if not exists
        if layer_name not in doc.layers:
            try:
                doc.layers.new(name=layer_name)
            except Exception:
                pass # Already exists or error

            
        # Shift coordinates
        shifted_coords = [(x - min_x, y - min_y) for x, y in coords]
        
        # Name Label
        placemark_name = row.get('name', 'No Name')
        
        # Draw Geometry
        if len(shifted_coords) == 1:
            # Point
            point = shifted_coords[0]
            msp.add_point(point, dxfattribs={'layer': layer_name})
            # Label
            msp.add_text(placemark_name, dxfattribs={
                'layer': layer_name, 
                'height': 1.0,
                'insert': (point[0] + 0.5, point[1] + 0.5)
            })
            
        elif len(shifted_coords) > 1:
            # Polyline
            msp.add_lwpolyline(shifted_coords, dxfattribs={'layer': layer_name})
            # Label at first point
            start_pt = shifted_coords[0]
            msp.add_text(placemark_name, dxfattribs={
                'layer': layer_name, 
                'height': 1.0,
                'insert': (start_pt[0] + 0.5, start_pt[1] + 0.5)
            })

    # 4. Output to bytes
    # ezdxf.write() expects a stream
    # We can use io.StringIO because DXF is text-based (mostly)
    # BUT app.py expects bytes for download.
    # We'll encode the string output to bytes.
    output_stream = io.StringIO()
    doc.write(output_stream)
    return output_stream.getvalue().encode('utf-8')
