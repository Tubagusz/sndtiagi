"""
HOMEPASS DATABASE Generator
Parses KML/KMZ using BeautifulSoup and generates multi-sheet Excel.

KML Structure:
  ROOT
  ├── LINE A - FDT 1
  │   ├── FAT (RYGDN-1.019.A01, ...)   ← FAT location placemarks
  │   ├── HP COVER
  │   │   ├── A01 (HN L-10, HN L-12, ...)  ← Homepass placemarks
  │   │   └── A02 (...)
  │   ├── NEW POLE 7-3 (MR.RYGDN-1.P001, ...) ← Pole placemarks
  │   ├── EXISTING POLE EMR 7-4 (MR.RKB.RYGDN-1.P011, ...)
  │   └── ...
"""
from KmlToCsv import convert_kml_data
from bs4 import BeautifulSoup
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import io
import re
import zipfile
import math


def _extract_kml_from_kmz(raw_bytes):
    """Extract KML content from KMZ (ZIP) file."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            kml_files = [n for n in zf.namelist() if n.lower().endswith('.kml')]
            if not kml_files:
                return None
            return zf.read(kml_files[0])
    except zipfile.BadZipFile:
        return None


def _haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two lat/lon points in meters."""
    try:
        lat1, lon1, lat2, lon2 = float(lat1), float(lon1), float(lat2), float(lon2)
    except (ValueError, TypeError):
        return float('inf')
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _get_coords(placemark, soup_ns=None):
    """Extract lat, lon from a Placemark element."""
    coords_tag = placemark.find(re.compile(r'coordinates$', re.IGNORECASE))
    if coords_tag and coords_tag.string:
        parts = coords_tag.string.strip().split(',')
        if len(parts) >= 2:
            try:
                lon = float(parts[0].strip())
                lat = float(parts[1].split()[0].strip())
                return lat, lon
            except ValueError:
                pass
    return None, None


def _find_nearest_pole(fat_lat, fat_lon, poles):
    """Find the nearest pole to a FAT location."""
    if not poles or fat_lat is None or fat_lon is None:
        return None
    
    nearest = None
    min_dist = float('inf')
    for pole in poles:
        dist = _haversine_distance(fat_lat, fat_lon, pole['lat'], pole['lon'])
        if dist < min_dist:
            min_dist = dist
            nearest = pole
    return nearest


def parse_kml_to_excel(kml_content):
    """
    Parse KML/KMZ and generate multi-sheet Excel.
    """
    # Handle KMZ (ZIP) files
    if isinstance(kml_content, bytes) and kml_content[:2] == b'PK':
        extracted = _extract_kml_from_kmz(kml_content)
        if not extracted:
            return "Error: KMZ file tidak berisi file KML."
        kml_content = extracted
    
    # Decode if bytes
    if isinstance(kml_content, bytes):
        for enc in ['utf-8-sig', 'utf-8', 'latin-1']:
            try:
                kml_content = kml_content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    
    # Parse with BeautifulSoup
    soup = BeautifulSoup(kml_content, 'xml')
    
    # Find root document
    doc = soup.find('Document')
    if not doc:
        return "Error: Tidak ditemukan element Document di KML."
    
    # Find LINE-level folders (e.g., "LINE A - FDT 1", "LINE B - FDT 2")
    # These are inside the root cluster folder
    root_folder = doc.find('Folder', recursive=False)
    if not root_folder:
        return "Error: Struktur folder KML tidak ditemukan."
    
    # Get all LINE folders
    line_folders = []
    for f in root_folder.find_all('Folder', recursive=False):
        fname = f.find('name', recursive=False)
        fname_text = fname.string.strip() if fname and fname.string else ''
        if 'line' in fname_text.lower():
            line_folders.append((fname_text, f))
    
    if not line_folders:
        # Fallback: treat all top-level folders as line folders
        for f in root_folder.find_all('Folder', recursive=False):
            fname = f.find('name', recursive=False)
            fname_text = fname.string.strip() if fname and fname.string else 'Unknown'
            line_folders.append((fname_text, f))
    
    if not line_folders:
        return "Error: Tidak ada folder LINE yang ditemukan."
    
    # Structure to hold all data
    # { line_name: { fat_id: { 'hps': [...], 'fat_location': (lat,lon) } }, 'poles': [...] }
    sheets_data = {}
    
    for line_name, line_folder in line_folders:
        # 1. Find all Poles in this LINE (from POLE folders)
        poles = []
        for subfolder in line_folder.find_all('Folder', recursive=False):
            sf_name = subfolder.find('name', recursive=False)
            sf_name_text = sf_name.string.strip() if sf_name and sf_name.string else ''
            
            if 'pole' in sf_name_text.lower():
                for pm in subfolder.find_all('Placemark', recursive=False):
                    pm_name = pm.find('name', recursive=False)
                    pm_name_text = pm_name.string.strip() if pm_name and pm_name.string else ''
                    lat, lon = _get_coords(pm)
                    if pm_name_text and lat is not None:
                        poles.append({
                            'name': pm_name_text,
                            'lat': lat,
                            'lon': lon,
                            'pole_type': sf_name_text
                        })
        
        # 2. Find FAT locations (from FAT folder)
        fat_locations = {}
        for subfolder in line_folder.find_all('Folder', recursive=False):
            sf_name = subfolder.find('name', recursive=False)
            sf_name_text = sf_name.string.strip() if sf_name and sf_name.string else ''
            
            # Match folders named exactly "FAT" (not "BOUNDARY FAT")
            if sf_name_text.upper() == 'FAT':
                for pm in subfolder.find_all('Placemark', recursive=False):
                    pm_name = pm.find('name', recursive=False)
                    pm_name_text = pm_name.string.strip() if pm_name and pm_name.string else ''
                    lat, lon = _get_coords(pm)
                    
                    # Extract FAT ID from name like "RYGDN-1.019.A01" -> "A01"
                    fat_code_parts = pm_name_text.split('.')
                    fat_id = fat_code_parts[-1] if fat_code_parts else pm_name_text
                    
                    fat_locations[fat_id] = {
                        'full_name': pm_name_text,
                        'lat': lat,
                        'lon': lon
                    }
        
        # 3. Find HP COVER folder and extract HPs per FAT
        hp_cover = None
        for subfolder in line_folder.find_all('Folder', recursive=False):
            sf_name = subfolder.find('name', recursive=False)
            sf_name_text = sf_name.string.strip() if sf_name and sf_name.string else ''
            if sf_name_text.upper() == 'HP COVER':
                hp_cover = subfolder
                break
        
        if not hp_cover:
            continue
        
        fat_data = {}
        for fat_folder in hp_cover.find_all('Folder', recursive=False):
            fat_name = fat_folder.find('name', recursive=False)
            fat_id = fat_name.string.strip() if fat_name and fat_name.string else 'Unknown'
            
            hps = []
            for pm in fat_folder.find_all('Placemark', recursive=False):
                pm_name = pm.find('name', recursive=False)
                pm_name_text = pm_name.string.strip() if pm_name and pm_name.string else ''
                lat, lon = _get_coords(pm)
                if pm_name_text:
                    hps.append({
                        'name': pm_name_text,
                        'lat': lat,
                        'lon': lon
                    })
            
            if hps:
                fat_data[fat_id] = hps
        
        # 4. Match each FAT to its nearest pole
        fat_pole_map = {}
        for fat_id in fat_data:
            fat_loc = fat_locations.get(fat_id)
            if fat_loc and fat_loc['lat'] is not None:
                nearest = _find_nearest_pole(fat_loc['lat'], fat_loc['lon'], poles)
                fat_pole_map[fat_id] = nearest
            else:
                # Fallback: use first HP's location to find nearest pole
                first_hp = fat_data[fat_id][0]
                if first_hp['lat'] is not None:
                    nearest = _find_nearest_pole(first_hp['lat'], first_hp['lon'], poles)
                    fat_pole_map[fat_id] = nearest
                else:
                    fat_pole_map[fat_id] = None
        
        sheets_data[line_name] = {
            'fat_data': fat_data,
            'fat_pole_map': fat_pole_map,
            'fat_locations': fat_locations,
            'poles': poles
        }
    
    # === BUILD EXCEL ===
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="2D6A4F", end_color="2D6A4F", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(bottom=Side(style="thin", color="CCCCCC"))
    
    headers_hp = [
        'FAT ID', 'FAT PORT', 'POLE ID', 'POLE LATITUDE', 'POLE LONGITUDE',
        'HP TYPE', 'HP NUMBER', 'FAT CODE', 'LATITUDE HOMEPASS', 'LONGITUDE HOMEPASS'
    ]
    
    all_poles_for_sheet2 = []
    
    for line_name in sorted(sheets_data.keys()):
        data = sheets_data[line_name]
        fat_data = data['fat_data']
        fat_pole_map = data['fat_pole_map']
        fat_locations = data['fat_locations']
        poles = data['poles']
        
        # Sanitize sheet name
        safe_name = re.sub(r'[\\/*?:\[\]]', '_', line_name)[:31]
        original = safe_name
        counter = 1
        while safe_name in wb.sheetnames:
            suffix = f"_{counter}"
            safe_name = original[:31 - len(suffix)] + suffix
            counter += 1
        
        ws = wb.create_sheet(title=safe_name)
        ws.append(headers_hp)
        
        for fat_id in sorted(fat_data.keys()):
            hps = fat_data[fat_id]
            pole = fat_pole_map.get(fat_id)
            
            pole_name = pole['name'] if pole else ''
            pole_lat = pole['lat'] if pole else ''
            pole_lon = pole['lon'] if pole else ''
            
            # FAT CODE (Same as FAT ID)
            fat_code = fat_id
            
            # Sequential FAT PORT (1, 2, 3, ...)
            for port_num, hp in enumerate(hps, 1):
                hp_parts = hp['name'].split(' ', 1)
                hp_type = hp_parts[0] if hp_parts else ''
                hp_number = hp_parts[1] if len(hp_parts) > 1 else ''
                ws.append([
                    fat_id,
                    port_num,
                    pole_name,
                    pole_lat,
                    pole_lon,
                    hp_type,
                    hp_number,
                    fat_code,
                    hp['lat'],
                    hp['lon']
                ])
        
        # Collect poles for DATA TIANG
        for pole in poles:
            all_poles_for_sheet2.append({
                'name': pole['name'],
                'line': line_name,
                'type': pole.get('pole_type', ''),
                'lat': pole['lat'],
                'lon': pole['lon']
            })
    
    # --- SHEET: DATA TIANG ---
    ws_pole = wb.create_sheet(title="DATA TIANG")
    headers_pole = ['POLE NAME', 'AREA (LINE)', 'TIPE TIANG', 'LATITUDE', 'LONGITUDE']
    ws_pole.append(headers_pole)
    
    for p in all_poles_for_sheet2:
        ws_pole.append([p['name'], p['line'], p['type'], p['lat'], p['lon']])
    
    # Apply styles to ALL sheets
    for ws in wb.worksheets:
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
        
        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                except:
                    pass
            ws.column_dimensions[col_letter].width = min(max_len + 4, 40)
        
        for row_cells in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row_cells:
                cell.border = thin_border
        
        ws.freeze_panes = 'A2'
    
    if not wb.sheetnames:
        wb.create_sheet("Empty")
    
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()