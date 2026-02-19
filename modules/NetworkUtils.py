
import math
import re
import io
import zipfile
from bs4 import BeautifulSoup

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two lat/lon points in meters."""
    R = 6371000  # Radius of Earth in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calculate_centroid(points):
    """Calculate the centroid of a list of (lat, lon) points."""
    if not points:
        return (0, 0)
    x_coords = [p[1] for p in points]
    y_coords = [p[0] for p in points]
    _len = len(points)
    return (sum(y_coords) / _len, sum(x_coords) / _len)

def cross_product(o, a, b):
    """2D cross product of OA and OB vectors."""
    return (a[1] - o[1]) * (b[0] - o[0]) - (a[0] - o[0]) * (b[1] - o[1])

def monotone_chain_convex_hull(points):
    """Computes the convex hull of a set of 2D points (lat, lon)."""
    # Map to (lon, lat) -> (x, y) for standard algo
    cartesian_points = sorted(list(set([(p[1], p[0]) for p in points])))

    if len(cartesian_points) <= 1:
        return [(p[1], p[0]) for p in cartesian_points]

    # Build lower hull 
    lower = []
    for p in cartesian_points:
        while len(lower) >= 2 and cross_product(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)

    # Build upper hull
    upper = []
    for p in reversed(cartesian_points):
        while len(upper) >= 2 and cross_product(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)

    hull_coords = lower[:-1] + upper[:-1]
    return [(p[1], p[0]) for p in hull_coords]

def cluster_points_greedy(points, max_size=16):
    """
    Clusters points into groups of max_size using a 'Corner-In' Greedy strategy.
    1. Find the South-Westernmost point (min lat+lon) to start "eating" from a corner.
    2. Form a cluster with its N-1 nearest neighbors.
    3. Repeat until all points are clustered.
    This reduces 'snake' artifacts and creates more compact, block-y clusters.
    """
    if not points:
        return []

    remaining = points[:]
    clusters = []

    while remaining:
        # 1. Pick Seed: South-Westernmost point (min lat + lon)
        # We normalize lat/lon scales roughly if needed, but simple sum works for small areas
        # Sort remaining to find the corner
        remaining.sort(key=lambda p: p['lat'] + p['lon'])
        seed = remaining[0]
        
        # 2. Find nearest neighbors to this seed
        distances = []
        for p in remaining:
            # We include the seed itself (dist=0)
            d = haversine_distance(seed['lat'], seed['lon'], p['lat'], p['lon'])
            distances.append((d, p))
            
        distances.sort(key=lambda x: x[0])
        
        # 3. Form Cluster
        cluster_members = [d[1] for d in distances[:max_size]]
        clusters.append(cluster_members)
        
        # 4. Remove from remaining
        member_ids = {id(m) for m in cluster_members}
        remaining = [p for p in remaining if id(p) not in member_ids]
            
    return clusters

def bearing(lat1, lon1, lat2, lon2):
    """Bearing in degrees from point 1 to point 2."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360

def interpolate(lat1, lon1, lat2, lon2, fraction):
    """Interpolate a point between two coordinates at a given fraction (0-1)."""
    p1, l1 = math.radians(lat1), math.radians(lon1)
    p2, l2 = math.radians(lat2), math.radians(lon2)
    dp = p2 - p1
    dl = l2 - l1
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    d = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    if d < 1e-12:
        return lat1, lon1

    A = math.sin((1 - fraction) * d) / math.sin(d)
    B = math.sin(fraction * d) / math.sin(d)

    x = A * math.cos(p1) * math.cos(l1) + B * math.cos(p2) * math.cos(l2)
    y = A * math.cos(p1) * math.sin(l1) + B * math.cos(p2) * math.sin(l2)
    z = A * math.sin(p1) + B * math.sin(p2)

    lat = math.atan2(z, math.sqrt(x * x + y * y))
    lon = math.atan2(y, x)
    return math.degrees(lat), math.degrees(lon)

def extract_linestring_coords(kml_content):
    """Extract all LineString coordinate sequences from KML/KMZ."""
    # Handle KMZ
    if isinstance(kml_content, bytes) and kml_content[:2] == b'PK':
        try:
            with zipfile.ZipFile(io.BytesIO(kml_content)) as zf:
                kml_files = [n for n in zf.namelist() if n.lower().endswith('.kml')]
                if kml_files:
                    kml_content = zf.read(kml_files[0])
        except zipfile.BadZipFile:
            pass

    # Decode
    if isinstance(kml_content, bytes):
        for enc in ['utf-8-sig', 'utf-8', 'latin-1']:
            try:
                kml_content = kml_content.decode(enc)
                break
            except UnicodeDecodeError:
                continue

    soup = BeautifulSoup(kml_content, 'xml')
    routes = []

    # Find all LineString elements
    for ls in soup.find_all(re.compile(r'LineString$', re.IGNORECASE)):
        coords_tag = ls.find(re.compile(r'coordinates$', re.IGNORECASE))
        if not coords_tag or not coords_tag.string:
            continue
        
        points = []
        # Robust parsing using Regex to find coordinate tuples (lon,lat[,alt])
        # Matches: number, number [, number]
        # Ignores whitespace around commas
        txt = coords_tag.string.strip()
        # Pattern: (lon), (lat) [, (alt)]
        # [\d\.-]+ matches numbers like 106.8, -6.2, 0.5, .5
        matches = re.findall(r'([\d\.-]+)\s*,\s*([\d\.-]+)(?:\s*,\s*([\d\.-]+))?', txt)
        
        for match in matches:
            try:
                lon = float(match[0])
                lat = float(match[1])
                points.append((lat, lon))
            except ValueError:
                continue
                
        if len(points) >= 2:
            routes.append(points)

    return routes

def compute_mst(points):
    """
    Computes Minimum Spanning Tree using Prim's Algorithm.
    Input: list of (lat, lon) tuples.
    Output: list of edges [(start_index, end_index), ...]
    """
    n = len(points)
    if n < 2:
        return []

    # distance matrix
    # Optimization: calculate on demand or pre-calc? For <100 points pre-calc is fine.
    # Let's use Prim's
    visited = [False] * n
    min_dist = [float('inf')] * n
    parent = [-1] * n
    
    # Start at 0
    min_dist[0] = 0
    
    for _ in range(n):
        # Find min dist node not yet visited
        u = -1
        for i in range(n):
            if not visited[i] and (u == -1 or min_dist[i] < min_dist[u]):
                u = i
                
        if min_dist[u] == float('inf'):
            break
            
        visited[u] = True
        
        # Update neighbors
        for v in range(n):
            if not visited[v]:
                dist = haversine_distance(points[u][0], points[u][1], points[v][0], points[v][1])
                if dist < min_dist[v]:
                    min_dist[v] = dist
                    parent[v] = u
                    
    edges = []
    for i in range(1, n):
        if parent[i] != -1:
            edges.append((parent[i], i))
            
    return edges
