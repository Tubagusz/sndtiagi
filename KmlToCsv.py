"""
KML to CSV Converter

Extracts LineString coordinate data from KML files and converts to CSV format.
Coordinates are reordered from [Lon, Lat, Alt] to [Lat, Lon] pairs.

Dependencies: beautifulsoup4, lxml, openpyxl
"""

from bs4 import BeautifulSoup
import csv
import io


def process_coordinate_string(coord_str):
    """
    Take the coordinate string from the KML file, and break it up into [Lat,Lon,Lat,Lon...] for a CSV row.
    """
    space_splits = coord_str.strip().split()
    ret = []
    for split in space_splits:
        split = split.strip()
        if not split:
            continue
        comma_split = split.split(',')
        if len(comma_split) >= 2:
            ret.append(comma_split[1])    # lat
            ret.append(comma_split[0])    # lon
    return ret


def convert_kml_data(kml_content):
    """
    Convert KML content (string or bytes) to a list of rows.
    Each row is a dict: {'name': str, 'description': str, 'coordinates': [lat, lon, ...]}
    """
    if isinstance(kml_content, bytes):
        kml_content = kml_content.decode('utf-8', errors='replace')

    soup = BeautifulSoup(kml_content, 'xml')
    rows = []
    
    import re

    # Find Placemarks regardless of namespace or case
    placemarks = soup.find_all(re.compile(r'Placemark$', re.IGNORECASE))

    for placemark in placemarks:
        # Extract name (ignore namespace/case)
        name_tag = placemark.find(re.compile(r'name$', re.IGNORECASE))
        name = name_tag.string.strip() if name_tag and name_tag.string else ''

        # Extract description
        desc_tag = placemark.find(re.compile(r'description$', re.IGNORECASE))
        description = desc_tag.string.strip() if desc_tag and desc_tag.string else ''

        # Collect all parent Folder names (walk up to root)
        folder_parts = []
        parent = placemark.parent
        while parent and parent.name and not re.match(r'(Document|kml|\[document\])$', parent.name, re.IGNORECASE):
            # Check if parent is a Folder (ignore namespace/case)
            if re.search(r'Folder$', parent.name, re.IGNORECASE):
                fn_tag = parent.find(re.compile(r'name$', re.IGNORECASE), recursive=False)
                if fn_tag and fn_tag.string:
                    folder_parts.append(fn_tag.string.strip())
            parent = parent.parent
        
        # Reverse so root folder comes first: "HP COVER / A01"
        folder_parts.reverse()
        
        # Use full folder path for better context
        # e.g., "HP COVER / A01"
        folder_name = '/'.join(folder_parts) if folder_parts else ''

        # Extract coordinates (support MultiGeometry by finding ALL coordinates tags)
        # Using findAll to get every <coordinates> tag inside this Placemark
        coords_tags = placemark.find_all(re.compile(r'coordinates$', re.IGNORECASE))
        
        for coords_tag in coords_tags:
            if coords_tag and coords_tag.string:
                coord_list = process_coordinate_string(coords_tag.string)
                if coord_list:
                    rows.append({
                        'name': name,
                        'description': description,
                        'folder': folder_name,
                        'coordinates': coord_list
                    })

    # Fallback: if no Placemarks found, try raw coordinates (old behavior)
    if not rows:
        for coords in soup.find_all(re.compile(r'coordinates$', re.IGNORECASE)):
            if coords.string:
                coord_list = process_coordinate_string(coords.string)
                if coord_list:
                    rows.append({
                        'name': '',
                        'description': '',
                        'folder': '',
                        'coordinates': coord_list
                    })

    return rows


def rows_to_csv_string(rows):
    """Convert rows to a CSV string. Each coordinate pair becomes its own row."""
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(['Name', 'Description', 'Folder', 'Latitude', 'Longitude'])

    for row in rows:
        coords = row['coordinates']
        for i in range(0, len(coords), 2):
            if i + 1 < len(coords):
                writer.writerow([
                    row['name'],
                    row['description'],
                    row['folder'],
                    coords[i],      # lat
                    coords[i + 1]   # lon
                ])

    return output.getvalue()


def rows_to_excel_bytes(rows):
    """Convert rows to Excel bytes. Create one sheet per Folder."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    import re

    wb = Workbook()
    # Remove default sheet
    default_ws = wb.active
    wb.remove(default_ws)

    # Group rows by folder
    folder_groups = {}
    for row in rows:
        folder = row['folder'] if row['folder'] else "Uncategorized"
        if folder not in folder_groups:
            folder_groups[folder] = []
        folder_groups[folder].append(row)

    # Styles
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="6C5CE7", end_color="6C5CE7", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(bottom=Side(style="thin", color="CCCCCC"))

    headers = ['Name', 'Description', 'Folder', 'Latitude', 'Longitude']

    # Create a sheet for each folder
    # Sort folders to make output predictable
    for folder_name in sorted(folder_groups.keys()):
        # Sanitize sheet name for Excel (max 31 chars, no invalid chars)
        safe_name = re.sub(r'[\\/*?:\[\]]', '_', folder_name)
        # If path is long "HP COVER / A01", take last part "A01" if possible, else truncate
        if len(safe_name) > 31:
            # Try splitting by '/' (our separator) and taking last part
            parts = folder_name.split('/')
            if parts and len(parts[-1]) <= 31:
                safe_name = parts[-1]
            else:
                safe_name = safe_name[:31]
        
        # Ensure unique sheet name
        original_safe_name = safe_name
        counter = 1
        while safe_name in wb.sheetnames:
            suffix = f"_{counter}"
            safe_name = original_safe_name[:31-len(suffix)] + suffix
            counter += 1

        ws = wb.create_sheet(title=safe_name)

        # Write Header
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align

        # Write Data
        row_num = 2
        for row in folder_groups[folder_name]:
            coords = row['coordinates']
            for i in range(0, len(coords), 2):
                if i + 1 < len(coords):
                    ws.cell(row=row_num, column=1, value=row['name'])
                    ws.cell(row=row_num, column=2, value=row['description'])
                    ws.cell(row=row_num, column=3, value=row['folder']) # Keep full path in data
                    try:
                        ws.cell(row=row_num, column=4, value=float(coords[i]))
                        ws.cell(row=row_num, column=5, value=float(coords[i + 1]))
                    except ValueError:
                        ws.cell(row=row_num, column=4, value=coords[i])
                        ws.cell(row=row_num, column=5, value=coords[i + 1])
                    
                    for c in range(1, 6):
                        ws.cell(row=row_num, column=c).border = thin_border
                    row_num += 1

        # Auto-width
        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                if cell.value:
                    try:
                        max_len = max(max_len, len(str(cell.value)))
                    except: pass
            ws.column_dimensions[col_letter].width = min(max_len + 4, 40)
            
        # Freeze header
        ws.freeze_panes = 'A2'

    # If no sheets created (empty data), create one empty sheet
    if not wb.sheetnames:
        wb.create_sheet("Empty")

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()


def main():
    """
    CLI mode: Open doc.kml, convert, write to out.csv.
    """
    with open('doc.kml', 'r', encoding='utf-8') as f:
        kml_content = f.read()

    rows = convert_kml_data(kml_content)

    with open('out.csv', 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        for row in rows:
            writer.writerow(row)

    print(f"Converted {len(rows)} coordinate sets to out.csv")


if __name__ == "__main__":
    main()
