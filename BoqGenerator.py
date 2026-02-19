from KmlToCsv import convert_kml_data
import openpyxl
import io
import utm
import math
import re

def parse_excel_database(excel_bytes):
    """
    Parses the Excel file and returns a list of dictionaries (rows).
    Assumes headers are in the first row.
    """
    wb = openpyxl.load_workbook(filename=io.BytesIO(excel_bytes), data_only=True)
    sheet = wb.active # Assume data is in the first sheet
    
    rows = []
    headers = []
    
    for i, row in enumerate(sheet.iter_rows(values_only=True)):
        if i == 0:
            headers = [str(h).strip() if h else f"col_{j}" for j, h in enumerate(row)]
            continue
        
        # Create dict for row
        row_data = {}
        has_data = False
        for j, value in enumerate(row):
            if j < len(headers):
                row_data[headers[j]] = value
                if value is not None:
                    has_data = True
        
        if has_data:
            rows.append(row_data)
            
    return rows

def get_coords_from_kml(kml_rows, name_monitor):
    """
    Search KML rows for a placemark with specific name and return its coords (lat, lon).
    Returns None if not found.
    """
    # Create a lookup if not already (optimization possible, but for now linear search is safer for "contains" logic or exact match)
    # We assume 'name' in KML row matches 'Pole ID'
    for row in kml_rows:
        if row.get('name') == name_monitor:
            # coords is a list of strings [lat, lon, lat, lon...]
            # We take the first pair
            coords = row.get('coordinates', [])
            if len(coords) >= 2:
                try:
                    return float(coords[0]), float(coords[1]) # Lat, Lon
                except:
                    pass
    return None

def calculate_distance_meters(lat1, lon1, lat2, lon2):
    """
    Calculate Euclidean distance in meters using UTM projection.
    """
    try:
        u1 = utm.from_latlon(lat1, lon1)
        u2 = utm.from_latlon(lat2, lon2)
        
        # Check zones
        if u1[2] != u2[2]:
            # Different zones, naive calculation might be off, but usually acceptable for drop cable lengths (short)
            # or we could force zone.
            # let's just use Euclidean on the easting/northing as if they are in same grid 
            # (only accurate if close to border, but better than Haversine for "cable length" on projected plane?)
            # Actually Haversine is safer for cross-zone. 
            pass

        dx = u1[0] - u2[0]
        dy = u1[1] - u2[1]
        return math.sqrt(dx*dx + dy*dy)
    except:
        return 0

def generate_boq_data(kml_content, excel_bytes):
    """
    Main function to generate BOQ.
    """
    # 1. Parse KML
    kml_rows = convert_kml_data(kml_content)
    
    # 3. Analyze / Sync
    boq_items = {
        'FDT': {'count': 0, 'unit': 'EA', 'spec': 'MCT10.012 (Based on Cluster)'},
        'FAT': {'count': 0, 'unit': 'Unit', 'spec': 'Fiber Access Terminal'}, 
        'HP': {'count': 0, 'unit': 'EA', 'spec': 'Homepass'},
        'Tiang': {'count': 0, 'unit': 'Batang', 'spec': 'Tiang Akses'},
        'Kabel Drop': {'count': 0.0, 'unit': 'Meter', 'spec': 'Drop Cable 1 Core'},
        'Wallplate': {'count': 0, 'unit': 'EA', 'spec': 'Roset/Wallplate'},
        'FAT Port': {'count': 0, 'unit': 'Port', 'spec': 'Used Ports (Active)'}
    }

    # Helper to check if a name looks like a Pole
    def is_pole(name):
        n = name.lower()
        return any(x in n for x in ['tiang', 'pole', ' p-', 'tr-']) or n.startswith('p-') or n.startswith('p0')

    # Helper to check if a name looks like FDT
    def is_fdt(name):
        n = name.lower()
        return any(x in n for x in ['fdt', 'mct', 'odc'])

    # --- KML ONLY LOGIC ---
    
    poles = []
    fdt_list = []
    homepasses = []
    
    # 1. Classify Placemarks
    for row in kml_rows:
        name = row.get('name', '')
        folder = row.get('folder', '')
        coords = row.get('coordinates', [])
        
        # Get Lat/Lon
        lat, lon = None, None
        if len(coords) >= 2:
            try:
                lat, lon = float(coords[0]), float(coords[1])
            except:
                pass
                
        obj_data = {'name': name, 'folder': folder, 'lat': lat, 'lon': lon}
        
        if is_fdt(name):
            fdt_list.append(obj_data)
        elif is_pole(name):
            poles.append(obj_data)
        else:
            # Assume Homepass
            homepasses.append(obj_data)

    # 2. Counts
    boq_items['FDT']['count'] = len(fdt_list) if fdt_list else 1 # Default 1 if missing
    boq_items['Tiang']['count'] = len(poles)
    boq_items['HP']['count'] = len(homepasses)
    boq_items['Wallplate']['count'] = len(homepasses)
    
    # 3. FAT Logic
    # Group HPs by immediate folder
    fat_folders = set()
    fat_port_count = 0
    
    for hp in homepasses:
        folder = hp['folder']
        parts = folder.split('/')
        if parts:
            # Immediate parent is the FAT
            fat_name = parts[-1].strip()
            # Filter out top level folders if they are just "HP COVER"?
            # Usually KML is Root > HP COVER > A01 > HP.
            # So immediate parent is A01.
            # If KML is simple, might be Root > HP.
            if fat_name.lower() not in ['hp cover', 'root', 'doc']:
                fat_folders.add(fat_name)
        fat_port_count += 1 # Every HP uses 1 port
        
    boq_items['FAT']['count'] = len(fat_folders)
    boq_items['FAT Port']['count'] = fat_port_count

    # 4. Drop Cable Calculation (Nearest Pole)
    total_cable = 0.0
    
    if not poles:
        # Fallback: 35m per HP
        total_cable = len(homepasses) * 35.0
    else:
        # Find nearest pole for each HP
        for hp in homepasses:
            if hp['lat'] is None: continue
            
            min_dist = float('inf')
            
            # Simple optimization: if poles > 1000, maybe KDTree? 
            # For typical project (hundreds), N*M is fine.
            for p in poles:
                if p['lat'] is None: continue
                dist = calculate_distance_meters(hp['lat'], hp['lon'], p['lat'], p['lon'])
                if dist < min_dist:
                    min_dist = dist
            
            if min_dist != float('inf'):
                total_cable += min_dist
    
    boq_items['Kabel Drop']['count'] = total_cable
    
    return boq_items

def boq_to_excel_bytes(boq_data, cluster_name="MUARA CIUJUNG TIMUR RW 10"):
    """
    Convert BOQ dictionary to Excel bytes.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    
    # Headers
    headers = ["No", "Item Name", "Spesifikasi", "Quantity", "Unit"]
    ws.append(headers)
    
    # Data Rows
    items_order = ['FDT', 'FAT', 'HP', 'Tiang', 'Kabel Drop', 'Wallplate', 'FAT Port']
    
    for i, key in enumerate(items_order, 1):
        if key in boq_data:
            item = boq_data[key]
            # Use specific spec or cluster name
            spec = item['spec']
            if key == 'FDT':
                spec = f"MCT10.012 (Cluster: {cluster_name})"
                
            qty = item['count']
            if isinstance(qty, float):
                qty = round(qty, 2)
                
            ws.append([i, key, spec, qty, item['unit']])
            
    # Styling (optional)
    for cell in ws[1]:
        cell.font = openpyxl.styles.Font(bold=True)
        
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()
