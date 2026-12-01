"""How far a school is from a player's home, in miles.

States only: the distance between the middle of her home state and the
middle of the school's state. Same state counts as a short drive. Players
from outside the United States have no distance; every school is far.
"""
import math
from typing import Optional

# Rough middle of each state (latitude, longitude).
STATE_LATLON = {
    "AL": (32.8, -86.8), "AK": (64.0, -150.0), "AZ": (34.2, -111.7), "AR": (34.9, -92.4),
    "CA": (36.5, -119.5), "CO": (39.0, -105.5), "CT": (41.6, -72.7), "DE": (39.0, -75.5),
    "DC": (38.9, -77.0), "FL": (28.6, -82.4), "GA": (32.7, -83.4), "HI": (20.8, -156.3),
    "ID": (44.4, -114.6), "IL": (40.0, -89.2), "IN": (39.9, -86.3), "IA": (42.1, -93.5),
    "KS": (38.5, -98.4), "KY": (37.5, -85.3), "LA": (31.1, -92.0), "ME": (45.4, -69.2),
    "MD": (39.1, -76.8), "MA": (42.3, -71.8), "MI": (43.3, -84.5), "MN": (46.3, -94.3),
    "MS": (32.7, -89.7), "MO": (38.4, -92.5), "MT": (47.0, -109.6), "NE": (41.5, -99.8),
    "NV": (39.3, -116.6), "NH": (43.7, -71.6), "NJ": (40.2, -74.7), "NM": (34.4, -106.1),
    "NY": (42.9, -75.5), "NC": (35.6, -79.4), "ND": (47.5, -100.5), "OH": (40.3, -82.8),
    "OK": (35.6, -97.5), "OR": (43.9, -120.6), "PA": (40.9, -77.8), "RI": (41.7, -71.5),
    "SC": (33.9, -80.9), "SD": (44.4, -100.2), "TN": (35.9, -86.4), "TX": (31.5, -99.3),
    "UT": (39.3, -111.7), "VT": (44.0, -72.7), "VA": (37.5, -78.9), "WA": (47.4, -120.5),
    "WV": (38.6, -80.6), "WI": (44.6, -89.9), "WY": (43.0, -107.5),
}

SAME_STATE_MILES = 60.0


def miles(home_state: str, school_state: str) -> Optional[float]:
    """Miles between two states, or None when either is unknown."""
    a = STATE_LATLON.get((home_state or "").strip().upper())
    b = STATE_LATLON.get((school_state or "").strip().upper())
    if a is None or b is None:
        return None
    if a == b:
        return SAME_STATE_MILES
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return max(SAME_STATE_MILES, 3959.0 * 2 * math.asin(math.sqrt(h)))
