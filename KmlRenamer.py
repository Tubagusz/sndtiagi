import re
from bs4 import BeautifulSoup

def process_kml_renaming(kml_content):
    """
    Renames Placemarks in KML content based on specific rules.
    
    Rules:
    - RUMAH -> NN (Preserve number)
    - KONTRAKAN -> KN
    - MASJID -> TI
    - RUKO -> RK
    
    Args:
        kml_content (bytes or str): The raw KML content.
        
    Returns:
        str: The modified KML content.
    """
    if isinstance(kml_content, bytes):
        # Decode efficiently, default to utf-8
        try:
            kml_string = kml_content.decode('utf-8')
        except UnicodeDecodeError:
            kml_string = kml_content.decode('latin-1')
    else:
        kml_string = kml_content

    # Use xml parser to preserve structure as much as possible
    soup = BeautifulSoup(kml_string, 'xml')
    
    placemarks = soup.find_all('Placemark')
    count = 0
    
    for pm in placemarks:
        name_tag = pm.find('name')
        if name_tag and name_tag.string:
            original_name = name_tag.string.strip()
            new_name = original_name
            
            # Apply replacements (Case Insensitive)
            # Using regex with \b to ensure we match whole words if possible, 
            # though usually these are the start of the name.
            
            # Rule 1: RUMAH -> NN
            new_name = re.sub(r'\bRUMAH\b', 'NN', new_name, flags=re.IGNORECASE)
            
            # Rule 2: KONTRAKAN -> KN
            new_name = re.sub(r'\bKONTRAKAN\b', 'KN', new_name, flags=re.IGNORECASE)
            
            # Rule 3: MASJID -> TI
            new_name = re.sub(r'\bMASJID\b', 'TI', new_name, flags=re.IGNORECASE)
            
            # Rule 4: RUKO -> RK
            new_name = re.sub(r'\bRUKO\b', 'RK', new_name, flags=re.IGNORECASE)
            
            if new_name != original_name:
                name_tag.string = new_name
                count += 1
                
    return str(soup), count
