import hashlib
import math

EARTH_RADIUS_KM = 6371.0088

# Cebu City approximate center (for rejecting live coordinates > 60 km outside Cebu)
CEBU_CITY_CENTER = (10.3157, 123.8854)
MAX_CEBU_DISTANCE_KM = 60.0

# 1 km to 10 km slider bounds (default 2 km)
MIN_RADIUS_KM = 1
MAX_RADIUS_KM = 10
DEFAULT_RADIUS_KM = 2


def haversine_km(lat1, lng1, lat2, lng2):
    """Return great-circle distance in kilometres between two WGS84 points."""
    lat1_f, lng1_f = float(lat1), float(lng1)
    lat2_f, lng2_f = float(lat2), float(lng2)

    d_lat = math.radians(lat2_f - lat1_f)
    d_lng = math.radians(lng2_f - lng1_f)
    rad_lat1 = math.radians(lat1_f)
    rad_lat2 = math.radians(lat2_f)

    a = (
        math.sin(d_lat / 2.0) ** 2
        + math.cos(rad_lat1) * math.cos(rad_lat2) * math.sin(d_lng / 2.0) ** 2
    )
    c = 2.0 * math.asin(min(1.0, math.sqrt(a)))
    return EARTH_RADIUS_KM * c


def vendor_point(vendor, location=None):
    """
    Compute an approximate, privacy-preserving map point (lat, lng) for a vendor.

    - If the vendor voluntarily saved an approximate store pin (pinned_lat/pinned_lng),
      that rounded point is used as the base (never live device GPS).
    - Otherwise, falls back to the vendor's barangay centroid (Location.latitude/longitude).
    - Always applies a small deterministic offset (~100 m to 300 m) derived from vendor.pk
      so vendors in the same barangay do not stack on top of each other and an exact
      street address or doorstep is never revealed.
    - Returns None if neither a store pin nor barangay coordinates exist.
    """
    loc = location if location is not None else getattr(vendor, 'location', None)

    if getattr(vendor, 'pinned_lat', None) is not None and getattr(vendor, 'pinned_lng', None) is not None:
        base_lat = float(vendor.pinned_lat)
        base_lng = float(vendor.pinned_lng)
    elif loc is not None and loc.latitude is not None and loc.longitude is not None:
        base_lat = float(loc.latitude)
        base_lng = float(loc.longitude)
    else:
        return None

    # Deterministic pseudo-random angle and radius (0.10 km – 0.30 km) from vendor PK
    digest = hashlib.sha256(f"kalocal-vendor-{vendor.pk}".encode('utf-8')).digest()
    angle_ratio = int.from_bytes(digest[0:4], 'big') / 0xFFFFFFFF
    radius_ratio = int.from_bytes(digest[4:8], 'big') / 0xFFFFFFFF

    angle = angle_ratio * 2.0 * math.pi
    offset_km = 0.10 + (radius_ratio * 0.20)  # 100 m to 300 m

    d_lat = (offset_km * math.cos(angle)) / 111.32
    cos_lat = max(0.01, math.cos(math.radians(base_lat)))
    d_lng = (offset_km * math.sin(angle)) / (111.32 * cos_lat)

    return (round(base_lat + d_lat, 6), round(base_lng + d_lng, 6))