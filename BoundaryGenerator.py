import math
import re
from bs4 import BeautifulSoup
import uuid
import os
from collections import defaultdict
from modules.groq_ai import GroqAI
from modules.ai_service import AIService
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
import time

from modules.NetworkUtils import (
    calculate_centroid, 
    monotone_chain_convex_hull, 
    cluster_points_greedy
)
from shapely.geometry import Point, MultiPoint, Polygon
from shapely.ops import voronoi_diagram
from modules.osm_geometry import OSMGeometry


# --- Core Logic Class ---

class BoundaryGenerator:
    def __init__(self):
        self.groq_ai = GroqAI()
        self.ai_service = AIService()
        # Initialize Geocoder with a user_agent to comply with OSM policy
        self.geocoder = Nominatim(user_agent="kml_boundary_gen_v1")
        self.log_callback = None

    def set_log_callback(self, callback):
        """Set a callback function for logging."""
        self.log_callback = callback

    def _log(self, message):
        """Send log message to callback if defined, else print."""
        if self.log_callback:
            self.log_callback(message)
        else:
            print(message)

    def get_address_from_centroid(self, cluster_members):
        """
        Calculates centroid and fetches address using Reverse Geocoding.
        Returns address string or None.
        """
        if not cluster_members:
            return None
            
        points = [(p['lat'], p['lon']) for p in cluster_members]
        lat, lon = calculate_centroid(points)
        
        try:
            # Reverse geocode (lat, lon)
            # language='id' requests Indonesian result if available
            location = self.geocoder.reverse((lat, lon), language='id', timeout=10)
            if location:
                return location.address
        except (GeocoderTimedOut, GeocoderServiceError) as e:
            self._log(f"Geocoding Error: {e}")
            return None
        except Exception as e:
            self._log(f"Unexpected Geocoding Error: {e}")
            return None
        return None

    def parse_input_kml(self, kml_content):
        """
        Parses KML content to find Homepasses AND Zone Polygons.
        Returns:
            homepasses: list of dicts
            zones: list of shapely Polygons
        """
        # Encode/Decode handling
        if isinstance(kml_content, bytes):
            for enc in ['utf-8-sig', 'utf-8', 'latin-1']:
                try:
                    kml_content = kml_content.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue

        soup = BeautifulSoup(kml_content, 'xml')
        homepasses = []
        zones = []

        # 1. Parse Placemarks (Homepasses & Polygons)
        for pm in soup.find_all('Placemark'):
            name_tag = pm.find('name')
            name = name_tag.string.strip() if name_tag and name_tag.string else "Unnamed"
            
            # Check for Polygon (Zone)
            poly_tag = pm.find('Polygon')
            if poly_tag:
                coords_tag = poly_tag.find('coordinates')
                if coords_tag and coords_tag.string:
                    txt = coords_tag.string.strip()
                    parts = re.split(r'\s+', txt)
                    poly_points = []
                    for part in parts:
                        xyz = part.split(',')
                        if len(xyz) >= 2:
                            try:
                                lon, lat = float(xyz[0]), float(xyz[1])
                                poly_points.append((lon, lat)) # Shapely uses (x, y)
                            except ValueError: continue
                    
                    if len(poly_points) >= 3:
                        try:
                            p = Polygon(poly_points)
                            if not p.is_valid: p = p.buffer(0)
                        
                            # Store both geometry and name
                            zones.append({'name': name, 'geometry': p})
                        except Exception as e:
                             self._log(f"Polygon Error: {e}")
            
                    continue # Skip HP check if it's a polygon

            # Check for Point (Homepass)
            coords_tag = pm.find('coordinates')
            if coords_tag and coords_tag.string:
                parts = coords_tag.string.strip().split(',')
                if len(parts) >= 2:
                    try:
                        lon = float(parts[0])
                        lat = float(parts[1])
                        
                        desc_tag = pm.find('description')
                        desc = desc_tag.string.strip() if desc_tag and desc_tag.string else ""
                        
                        homepasses.append({
                            'name': name,
                            'lat': lat,
                            'lon': lon,
                            'description': desc
                        })
                    except ValueError:
                        continue
        
        return homepasses, zones

    def filter_outliers(self, homepasses, threshold_m=50):
        """
        Removes points that are more than threshold_m away from ANY other point.
        Brute force O(N^2) is fine for N < 2000.
        """
        if len(homepasses) < 2:
            return homepasses
            
        kept = []
        from modules.NetworkUtils import haversine_distance
        
        for i, p1 in enumerate(homepasses):
            has_neighbor = False
            for j, p2 in enumerate(homepasses):
                if i == j: continue
                dist = haversine_distance(p1['lat'], p1['lon'], p2['lat'], p2['lon'])
                if dist <= threshold_m:
                    has_neighbor = True
                    break
            
            if has_neighbor:
                kept.append(p1)
                
        return kept

    def cluster_homepasses(self, homepasses, max_size=16):
        """
        Clusters homepasses into groups of max_size (16).
        Delegates to NetworkUtils.
        """
        # OPTIONAL: Filter outliers first?
        # User said "jika homepass dirasa jauh dari homepass lain makan biarkan saja itu diluar boundary"
        filtered_hps = self.filter_outliers(homepasses, threshold_m=60) # 60m threshold
        
        return cluster_points_greedy(filtered_hps, max_size)

    def generate_boundary_name_ai(self, cluster_members):
        """
        Uses AI Service (Gemini/Groq) to generate a name.
        """
        # 1. Get Real Address for context
        real_address = self.get_address_from_centroid(cluster_members)
        address_context = f"Lokasi Cluster (Geocoding): {real_address}" if real_address else "Lokasi: Tidak ditemukan di peta"
        
        # 2. Try Gemini First (via AIService)
        ai_name = self.ai_service.generate_boundary_name(cluster_members, context=address_context)
        if ai_name:
            return ai_name
            
        # 3. Fallback to Groq (Legacy) if initialized
        if self.groq_ai.is_available():
            names = [p['name'] for p in cluster_members]
            names_str = ", ".join(names[:8])
            
            prompt = f"""
            Saya memiliki sekumpulan rumah (Homepass) dalam satu cluster.
            
            {address_context}
            
            Nama-nama Homepass di dalam cluster:
            [{names_str}...]
            
            Tugasmu:
            Buatlah SATU nama pendek dan deskriptif untuk area cluster ini.
            Prioritaskan menggunakan Nama Jalan Utama atau Nama Daerah dari data Lokasi Geocoding.
            Jika Geocoding tidak jelas, gunakan nama jalan yang mungkin muncul di nama homepass.
            
            Format jawaban: HANYA NAMA AREA. Jangan pakai tanda kutip.
            Contoh: "Cluster Jalan Merdeka", "Area Pondok Indah", "RW 05 Kebon Jeruk"
            
            Bahasa: Indonesia.
            """
            
            try:
                response = self.groq_ai.client.chat.completions.create(
                    model=self.groq_ai.model,
                    messages=[
                        {"role": "system", "content": "Kamu adalah asisten penamaan wilayah. Jawab singkat padat jelas."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=25
                )
                return response.choices[0].message.content.strip().replace('"', '')
            except Exception as e:
                self._log(f"Groq Naming Failed: {e}")
                return None
        
        return None

    def create_kml_output(self, homepasses, zones, use_ai=True):
        """
        Generates KML output with Strict Zone Clipping.
        Returns: (kml_string, geojson_dict)
        """
        kml = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<kml xmlns="http://www.opengis.net/kml/2.2">',
            '<Document>',
            '<name>Homepass Boundaries</name>',
            '  <Style id="polyStyle">',
            '    <LineStyle><color>ff0000ff</color><width>2</width></LineStyle>',
            '    <PolyStyle><color>4d0000ff</color></PolyStyle>', 
            '  </Style>',
            '  <Style id="hpStyle">',
            '    <IconStyle>',
            '      <color>ff00ff00</color>', 
            '      <scale>0.8</scale>',
            '      <Icon><href>http://maps.google.com/mapfiles/kml/shapes/homegardenbusiness.png</href></Icon>',
            '    </IconStyle>',
            '  </Style>'
        ]
        kml.append('<Folder><name>Boundaries</name>')

        # Initialize GeoJSON
        geojson = {
            "type": "FeatureCollection",
            "features": []
        }

        # --- PREPARE OSM ---
        osm_geom = OSMGeometry()
        try:
            self._log("Fetching OSM Data for buildings...")
            flat_hps = [{'lat': hp['lat'], 'lon': hp['lon']} for hp in homepasses]
            buildings = osm_geom.fetch_buildings_around_points(flat_hps)
        except Exception as e:
            self._log(f"OSM Fetch Error: {e}")
            buildings = []

        # --- PROCESS PER ZONE ---
        if not zones:
            # Fallback: Treat whole area as one zone (Global Hull)
            all_pts = [(hp['lat'], hp['lon']) for hp in homepasses]
            if all_pts:
                 hull_pts = monotone_chain_convex_hull(all_pts)
                 global_poly = Polygon([(lon, lat) for lat, lon in hull_pts]).buffer(0.0005)
                 zones = [{'name': 'Global Area', 'geometry': global_poly}]
            else:
                 return "", geojson

        boundary_count = 1
        
        for zone_idx, zone_data in enumerate(zones):
            # Zone info
            zone_poly = zone_data.get('geometry')
            zone_name = zone_data.get('name', f'Zone {zone_idx+1}')
            
            # Start Zone Folder
            kml.append(f'<Folder><name>{zone_name}</name>')

            # 1. Identify HPs inside this Zone (Smart Expansion)
            zone_hps = []
            
            # Initial search with larger buffer to catch nearby intended HPs
            search_buffer_dist = 5e-4 # approx 55 meters
            search_zone = zone_poly.buffer(search_buffer_dist)
            
            max_dist_found = 0
            
            for hp in homepasses:
                pt = Point(hp['lon'], hp['lat'])
                if search_zone.contains(pt):
                    zone_hps.append(hp)
                    # Check distance to original zone
                    dist = zone_poly.distance(pt)
                    if dist > max_dist_found:
                        max_dist_found = dist
            
            # If we found points outside the original zone, expand the zone to include them
            if max_dist_found > 0:
                # Buffer zone by max distance + small margin to ensure containment
                zone_poly = zone_poly.buffer(max_dist_found + 1e-5)
            
            if not zone_hps: 
                kml.append('</Folder>') # Close empty zone folder
                continue


            # 3. Cluster
            from modules.NetworkUtils import cluster_points_greedy
            clusters = cluster_points_greedy(zone_hps, max_size=16)

            # 4. Voronoi Seeds
            seeds = []
            cluster_map = {}
            for idx, cluster in enumerate(clusters):
                lat_sum, lon_sum, count = 0, 0, 0
                for hp in cluster:
                    pt = Point(hp['lon'], hp['lat'])
                    matched_b = None
                    for b in buildings:
                        if b.contains(pt) or b.distance(pt) < 0.0001:
                            matched_b = b
                            break
                    if matched_b:
                        c = matched_b.centroid
                        lat_sum += c.y
                        lon_sum += c.x
                    else:
                        lat_sum += hp['lat']
                        lon_sum += hp['lon']
                    count += 1
                
                if count > 0:
                    center = (lat_sum/count, lon_sum/count)
                    seeds.append(Point(center[1], center[0]))
                    cluster_map[len(seeds)-1] = idx

            # 5. Generate Voronoi & Clip directly to ZONE POLY
            regions_polys = []
            if len(seeds) < 2:
                regions_polys.append((0, zone_poly)) # Single cluster takes whole zone
            else:
                try:
                    # Voronoi envelope is the Zone
                    vr = voronoi_diagram(MultiPoint(seeds), envelope=zone_poly)
                    for geom in vr.geoms:
                        if not isinstance(geom, Polygon): continue
                        for s_idx, seed in enumerate(seeds):
                            if geom.contains(seed) or geom.distance(seed) < 1e-9:
                                # Strict Clip to Zone
                                clipped = geom.intersection(zone_poly)
                                if not clipped.is_empty:
                                    regions_polys.append((s_idx, clipped))
                                break
                except Exception as e:
                    self._log(f"Voronoi Error: {e}")

            # 6. Generate KML for this Zone's clusters
            processed_indices = set()
            for s_idx, poly in regions_polys:
                cluster_idx = cluster_map.get(s_idx)
                if cluster_idx is None: continue
                
                cluster = clusters[cluster_idx]
                processed_indices.add(cluster_idx)
                
                b_name = f"Boundary {boundary_count}"
                if use_ai:
                    ai = self.generate_boundary_name_ai(cluster)
                    if ai: b_name = ai

                # Write Polygon
                if isinstance(poly, Polygon): exterior = poly.exterior.coords
                else: exterior = poly.convex_hull.exterior.coords
                coords_str = " ".join([f"{lon},{lat},0" for lon, lat in exterior])

                kml.append(f'<Folder><name>{b_name}</name>')
                kml.append(f'<Placemark><name>Area</name><styleUrl>#polyStyle</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>{coords_str}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>')
                
                # Add to GeoJSON
                props = {"name": b_name, "type": "boundary", "zone": zone_name}
                coords = [[x, y] for x, y in exterior] # Shapely coords are already x,y (lon,lat)
                geojson['features'].append({
                    "type": "Feature",
                    "properties": props,
                    "geometry": { "type": "Polygon", "coordinates": [coords] }
                })
                
                for hp in cluster:
                    kml.append(f'<Placemark><name>{hp["name"]}</name><styleUrl>#hpStyle</styleUrl><Point><coordinates>{hp["lon"]},{hp["lat"]},0</coordinates></Point></Placemark>')
                    # GeoJSON HP
                    geojson['features'].append({
                        "type": "Feature",
                        "properties": {"name": hp['name'], "description": hp['description'], "type": "homepass", "boundary": b_name, "zone": zone_name},
                        "geometry": { "type": "Point", "coordinates": [hp['lon'], hp['lat']] }
                    })
                    
                kml.append('</Folder>')
                boundary_count += 1
            
            # Handle missed clusters (fallback to Hull, but clipped to Zone if possible)
            for i in range(len(clusters)):
                if i not in processed_indices:
                     cluster = clusters[i]
                     points = [(p['lat'], p['lon']) for p in cluster]
                     hull = monotone_chain_convex_hull(points)
                     if hull:
                        if hull[0] != hull[-1]: hull.append(hull[0])
                        poly = Polygon([(lon, lat) for lat, lon in hull])
                        # Try to clip to Zone
                        try:
                            poly = poly.intersection(zone_poly)
                        except: pass
                        
                        if isinstance(poly, Polygon): exterior = poly.exterior.coords
                        else: exterior = poly.convex_hull.exterior.coords
                        coords_str = " ".join([f"{lon},{lat},0" for lon, lat in exterior])

                        kml.append(f'<Folder><name>Boundary {boundary_count} (Fallback)</name>')
                        kml.append(f'<Placemark><name>Area</name><styleUrl>#polyStyle</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>{coords_str}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>')
                        
                        # Add Fallback GeoJSON
                        coords = [[x, y] for x, y in exterior]
                        geojson['features'].append({
                            "type": "Feature",
                            "properties": {"name": f"Boundary {boundary_count} (Fallback)", "type": "boundary", "zone": zone_name},
                            "geometry": { "type": "Polygon", "coordinates": [coords] }
                        })

                        for hp in cluster:
                            kml.append(f'<Placemark><name>{hp["name"]}</name><styleUrl>#hpStyle</styleUrl><Point><coordinates>{hp["lon"]},{hp["lat"]},0</coordinates></Point></Placemark>')
                            geojson['features'].append({
                                "type": "Feature",
                                "properties": {"name": hp['name'], "description": hp['description'], "type": "homepass", "boundary": f"Boundary {boundary_count}", "zone": zone_name},
                                "geometry": { "type": "Point", "coordinates": [hp['lon'], hp['lat']] }
                            })
                            
                        kml.append('</Folder>')
                        boundary_count += 1
            
            # Close Zone Folder
            kml.append('</Folder>')

        kml.append('</Folder></Document></kml>')
        return "\n".join(kml), geojson

    def create_geojson_output(self, clusters, use_ai=True):
        """
        Generates GeoJSON FeatureCollection for boundaries and homepasses.
        """
        features = []
        
        count = 1
        for cluster in clusters:
             # 1. Determine Name
            cluster_name = f"Boundary {count}"
            if use_ai:
                ai_name = self.generate_boundary_name_ai(cluster)
                if ai_name:
                    cluster_name = ai_name

            # 2. Polygon
            points = [(p['lat'], p['lon']) for p in cluster]
            hull = monotone_chain_convex_hull(points)

            # 2b. Buffer (Neatness)
            if hull:
                cy = sum(p[0] for p in hull) / len(hull)
                cx = sum(p[1] for p in hull) / len(hull)
                buffered_hull = []
                scale = 1.1
                for lat, lon in hull:
                    new_lat = cy + (lat - cy) * scale
                    new_lon = cx + (lon - cx) * scale
                    buffered_hull.append((new_lat, new_lon))
                hull = buffered_hull

            if hull:
                if hull[0] != hull[-1]:
                    hull.append(hull[0])
                
                # GeoJSON coordinates are [lon, lat]
                coords = [[lon, lat] for lat, lon in hull]
                
                features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [coords]
                    },
                    "properties": {
                        "type": "BOUNDARY",
                        "name": cluster_name,
                        "style": {"fillColor": "#ff0000", "color": "#ff0000", "weight": 2, "fillOpacity": 0.3}
                    }
                })

            # 3. Homepasses
            for hp in cluster:
                features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [hp['lon'], hp['lat']]
                    },
                    "properties": {
                        "type": "HOMEPASS",
                        "name": hp['name'],
                        "description": hp['description'],
                        "boundary": cluster_name
                    }
                })
            
            count += 1
            
        return {
            "type": "FeatureCollection",
            "features": features
        }

# --- Wrapper Function for App ---

