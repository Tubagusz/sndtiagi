"""
KML Pole Automation Generator

Parses KML route (LineString), places poles at regular intervals,
detects corners, and assigns descriptions per business rules:
  - First pole: PU-AS-HL
  - Corner pole: PU-AS-HL
  - Every 5th straight pole: PU-AS-HL
  - Others: PU-AS-SC
"""

import math
from modules.NetworkUtils import (
    haversine_distance, 
    bearing, 
    interpolate, 
    extract_linestring_coords
)

def _angle_diff(b1, b2):
    """Smallest angle difference between two bearings in degrees."""
    diff = abs(b1 - b2) % 360
    return min(diff, 360 - diff)

def calculate_poles(kml_content, distance_m=50, pole_prefix='TE', angle_threshold=25):
    """
    Core logic to calculate pole positions from KML routes.
    Returns: list of pole dicts [{'num': 1, 'lat': ..., 'lon': ..., 'desc': ...}]
             or None if error.
    """
    routes = extract_linestring_coords(kml_content)
    if not routes:
        return None  # No routes found

    all_poles = []
    pole_counter = 0

    for route_points in routes:
        # Pre-compute segment bearings
        seg_bearings = []
        for i in range(len(route_points) - 1):
            b = bearing(
                route_points[i][0], route_points[i][1],
                route_points[i + 1][0], route_points[i + 1][1]
            )
            seg_bearings.append(b)

        # Track which original vertices are corners
        corner_indices = set()
        for i in range(1, len(seg_bearings)):
            if _angle_diff(seg_bearings[i - 1], seg_bearings[i]) >= angle_threshold:
                corner_indices.add(i)  # vertex index i is a corner

        # Walk along route placing poles
        seg_idx = 0
        seg_offset = 0.0  # how far along current segment we are
        dist_since_last = 0.0  # distance accumulated since last pole

        # Place first pole at start
        pole_counter += 1
        straight_count = 0
        first_lat, first_lon = route_points[0]
        all_poles.append({
            'num': pole_counter,
            'lat': first_lat,
            'lon': first_lon,
            'desc': 'PU-AS-HL',  # first pole
        })

        while seg_idx < len(route_points) - 1:
            p1 = route_points[seg_idx]
            p2 = route_points[seg_idx + 1]
            seg_len = haversine_distance(p1[0], p1[1], p2[0], p2[1])
            available = seg_len - seg_offset
            
            # Check if the END of this segment (vertex seg_idx+1) is a corner
            next_vertex_is_corner = (seg_idx + 1) in corner_indices

            # Distance needed to reach end of segment from current position
            dist_to_end = available
            
            # Distance needed to place next regular pole
            dist_to_next_pole = distance_m - dist_since_last

            if next_vertex_is_corner and dist_to_end <= dist_to_next_pole + distance_m * 0.3:
                # Place any regular poles before the corner
                while dist_since_last + available >= distance_m and available > distance_m * 0.3:
                    # There's room for a regular pole before the corner
                    needed = distance_m - dist_since_last
                    # Only place if there's enough gap to the corner (>30% of distance)
                    remaining_after = available - needed
                    if remaining_after < distance_m * 0.3:
                        break  # too close to corner, skip this regular pole
                    fraction = (seg_offset + needed) / seg_len if seg_len > 0 else 0
                    lat, lon = interpolate(p1[0], p1[1], p2[0], p2[1], fraction)
                    seg_offset += needed
                    available -= needed

                    pole_counter += 1
                    straight_count += 1
                    if straight_count >= 5:
                        desc = 'PU-AS-HL'
                        straight_count = 0
                    else:
                        desc = 'PU-AS-SC'
                    all_poles.append({
                        'num': pole_counter,
                        'lat': lat,
                        'lon': lon,
                        'desc': desc,
                    })
                    dist_since_last = 0.0

                # Now place corner pole exactly at the corner vertex
                corner_lat, corner_lon = route_points[seg_idx + 1]
                pole_counter += 1
                straight_count = 0  # reset after corner
                all_poles.append({
                    'num': pole_counter,
                    'lat': corner_lat,
                    'lon': corner_lon,
                    'desc': 'PU-AS-HL',
                })

                # Move to next segment, reset distances
                seg_idx += 1
                seg_offset = 0.0
                dist_since_last = 0.0

            elif dist_since_last + available >= distance_m:
                # Place a regular pole within this segment
                needed = distance_m - dist_since_last
                fraction = (seg_offset + needed) / seg_len if seg_len > 0 else 0
                lat, lon = interpolate(p1[0], p1[1], p2[0], p2[1], fraction)
                seg_offset += needed

                pole_counter += 1
                straight_count += 1

                if straight_count >= 5:
                    desc = 'PU-AS-HL'
                    straight_count = 0
                else:
                    desc = 'PU-AS-SC'

                all_poles.append({
                    'num': pole_counter,
                    'lat': lat,
                    'lon': lon,
                    'desc': desc,
                })

                dist_since_last = 0.0
            else:
                # Move to next segment, accumulate distance
                dist_since_last += available
                seg_idx += 1
                seg_offset = 0.0
                
    return all_poles


def generate_poles(kml_content, distance_m=50, pole_prefix='TE', angle_threshold=25):
    """
    Generate poles along KML routes.
    """
    all_poles = calculate_poles(kml_content, distance_m, pole_prefix, angle_threshold)
    
    if all_poles is None:
        return "Error: Tidak ditemukan LineString/route di KML."
        
    if not all_poles:
        return "Error: Tidak ada tiang yang bisa digenerate. Route terlalu pendek."

    # Build output KML
    kml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        '<Document>',
        '  <name>Generated Poles</name>',
        '  <Style id="poleIcon">',
        '    <IconStyle>',
        '      <Icon>',
        '        <href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href>',
        '      </Icon>',
        '    </IconStyle>',
        '  </Style>',
        '  <Folder>',
        '    <name>TIANG</name>',
    ]

    for pole in all_poles:
        name = f"{pole_prefix}-{pole['num']:03d}"
        kml_lines.extend([
            '    <Placemark>',
            f'      <name>{name}</name>',
            f'      <description>{pole["desc"]}</description>',
            '      <styleUrl>#poleIcon</styleUrl>',
            '      <Point>',
            f'        <coordinates>{pole["lon"]:.7f},{pole["lat"]:.7f},0</coordinates>',
            '      </Point>',
            '    </Placemark>',
        ])

    kml_lines.extend([
        '  </Folder>',
        '</Document>',
        '</kml>',
    ])

    return '\n'.join(kml_lines)
