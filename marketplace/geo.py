import json
import math
import urllib.error
import urllib.parse
import urllib.request


def _fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            return json.load(resp).get("result") or {}
    except (urllib.error.URLError, ValueError, OSError):
        return {}


def geocode_postcode(postcode):
    """Return (lat, lng) for a UK postcode or outward code like 'SW1A', or None.
    Uses the free postcodes.io service."""
    postcode = (postcode or "").strip()
    if not postcode:
        return None
    quoted = urllib.parse.quote(postcode)
    result = _fetch("https://api.postcodes.io/postcodes/" + quoted)
    if not result:
        result = _fetch("https://api.postcodes.io/outcodes/" + quoted)
    lat, lng = result.get("latitude"), result.get("longitude")
    if lat is None or lng is None:
        return None
    return float(lat), float(lng)


def distance_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))