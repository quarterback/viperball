#!/usr/bin/env python3
"""
Viperball Player Name Generator

Generates realistic player names with hometowns, high schools,
and origin tagging to support recruiting pipelines.

Supports both female (CVL) and male (NVL) name generation via the
`gender` parameter.

Usage:
    from scripts.generate_names import generate_player_name

    player = generate_player_name(
        origin='american',
        region='northeast',
        school_recruiting_pipeline={'northeast': 0.5, 'mid_atlantic': 0.3}
    )

    male_player = generate_player_name(gender='male')
"""

import json
try:
    from scripts.feeder_markets import FEEDER_WEIGHTS, FEEDER_MARKETS, feeder_hometown
except ModuleNotFoundError:  # direct script invocation
    from feeder_markets import FEEDER_WEIGHTS, FEEDER_MARKETS, feeder_hometown
import random
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Constants
DATA_DIR = Path(__file__).parent.parent / 'data'
NAME_POOLS_DIR = DATA_DIR / 'name_pools'

# Load name pools (cached at module level)
_name_pools_cache = {}

def load_name_pools(gender: str = 'female'):
    """Load all name pool data files.
    
    Args:
        gender: 'female' for CVL (women's) names, 'male' for NVL (men's) names.
    """
    global _name_pools_cache

    cache_key = gender
    if cache_key in _name_pools_cache:
        return _name_pools_cache[cache_key]

    if gender == 'male':
        with open(NAME_POOLS_DIR / 'male_first_names.json') as f:
            first_names = json.load(f)
    else:
        with open(NAME_POOLS_DIR / 'first_names.json') as f:
            first_names = json.load(f)

    with open(NAME_POOLS_DIR / 'surnames.json') as f:
        surnames = json.load(f)

    with open(NAME_POOLS_DIR / 'cities.json') as f:
        cities = json.load(f)

    with open(NAME_POOLS_DIR / 'high_schools.json') as f:
        high_schools = json.load(f)

    pools = {
        'first_names': first_names,
        'surnames': surnames,
        'cities': cities,
        'high_schools': high_schools
    }

    _name_pools_cache[cache_key] = pools
    return pools

# Default pipeline: 41% domestic (US), 59% international
# Reflects viperball's global expansion — comparable to college tennis (61-68% intl)
DEFAULT_PIPELINE = {
    # Domestic US (41%)
    'northeast': 0.075,
    'mid_atlantic': 0.065,
    'south': 0.075,
    'midwest': 0.070,
    'west_coast': 0.065,
    'texas_southwest': 0.060,
    # ── Africa (15% of intl) ──
    'african': 0.019,             # West Africa (Nigeria, Ghana, Senegal, etc.)
    'ethiopian': 0.019,           # Ethiopia
    'east_african': 0.027,        # Uganda, Rwanda, DR Congo, Kenya, Tanzania, Malawi
    'lusophone_african': 0.012,   # Angola
    'malagasy': 0.012,            # Madagascar
    # ── Canada (11% of intl) ──
    'canadian_english': 0.039,
    'canadian_french': 0.026,
    # ── Europe (18% of intl — UK & Nordic dominant) ──
    'nordic': 0.022,             # Scandinavia — dominant
    'uk_european': 0.022,        # UK — dominant
    'irish_european': 0.012,     # Ireland
    'french': 0.008,
    'german': 0.008,
    'spanish': 0.006,
    'italian': 0.006,
    'dutch': 0.006,
    'portuguese': 0.006,
    'polish': 0.006,
    'czech': 0.006,
    'russian': 0.006,
    'turkish': 0.006,
    # ── Pacific / Australia (10% of intl) ──
    'australian': 0.038,
    'pacific_islander': 0.021,
    # ── New Zealand (1.4% of total) ──
    'new_zealand': 0.014,
    # ── Caribbean (24% of intl — the sport's heartland) ──
    'caribbean': 0.143,
    # ── Latin America (3% of intl) ──
    'latin_american': 0.019,
    # ── Arab World / South Asia (8% of intl) ──
    'arabic': 0.024,
    'indian': 0.024,
    # ── Other International (5% of intl) ──
    'southeast_asian': 0.007,
    'vietnamese': 0.007,
    'cambodian': 0.007,
    'east_asian': 0.007,
    'central_asian': 0.006,
}

# International baseline (sums to 0.59) — applied on top of any school's domestic pipeline
INTERNATIONAL_BASELINE = {
    # Africa (~8.9%)
    'african': 0.019,
    'ethiopian': 0.019,
    'east_african': 0.027,
    'lusophone_african': 0.012,
    'malagasy': 0.012,
    # Canada (~6.5%)
    'canadian_english': 0.039,
    'canadian_french': 0.026,
    # Europe (~10.6% — UK & Nordic dominant)
    'nordic': 0.022,
    'uk_european': 0.022,
    'irish_european': 0.012,
    'french': 0.008,
    'german': 0.008,
    'spanish': 0.006,
    'italian': 0.006,
    'dutch': 0.006,
    'portuguese': 0.006,
    'polish': 0.006,
    'czech': 0.006,
    'russian': 0.006,
    'turkish': 0.006,
    # Pacific / Australia (~5.9%)
    'australian': 0.038,
    'pacific_islander': 0.021,
    # New Zealand (1.4%)
    'new_zealand': 0.014,
    # Caribbean (~14.3%)
    'caribbean': 0.143,
    # Latin America (~1.9%)
    'latin_american': 0.019,
    # Arab World / South Asia (~4.8%)
    'arabic': 0.024,
    'indian': 0.024,
    # Other International (~3.4%)
    'southeast_asian': 0.007,
    'vietnamese': 0.007,
    'cambodian': 0.007,
    'east_asian': 0.007,
    'central_asian': 0.006,
}

# Preserve the 41/59 opening-roster split, with three quarters of the overseas
# draw in the established feeder markets and the rest in the wider world.
_other_markets = {k: v for k, v in INTERNATIONAL_BASELINE.items()
                  if k not in FEEDER_WEIGHTS}
INTERNATIONAL_BASELINE = {
    **{k: .59 * .25 * v / sum(_other_markets.values())
       for k, v in _other_markets.items()},
    **{k: .59 * .75 * v / sum(FEEDER_WEIGHTS.values())
       for k, v in FEEDER_WEIGHTS.items()},
}
DEFAULT_PIPELINE = {**{k: DEFAULT_PIPELINE[k] for k in (
    'northeast', 'mid_atlantic', 'south', 'midwest', 'west_coast', 'texas_southwest')},
    **INTERNATIONAL_BASELINE}

# Keys considered domestic (US) regions
DOMESTIC_KEYS = {'northeast', 'mid_atlantic', 'south', 'midwest', 'west_coast', 'texas_southwest'}

# Map region -> (origin, nationality)
REGION_TO_ORIGIN = {
    'northeast': ('american', 'American'),
    'mid_atlantic': ('american', 'American'),
    'south': ('american', 'American'),
    'midwest': ('american', 'American'),
    'west_coast': ('american', 'American'),
    'texas_southwest': ('american', 'American'),
    'australian': ('australian', 'Australian'),
    'canadian_english': ('canadian_english', 'Canadian'),
    'canadian_french': ('canadian_french', 'Canadian'),
    'new_zealand': ('new_zealand', 'New Zealander'),
    'pacific_islander': ('pacific_islander', 'Pacific Islander'),
    'uk_european': ('uk_european', 'European'),
    'latin_american': ('latin_american', 'Latin American'),
    'african': ('african', 'African'),
    'caribbean': ('caribbean', 'Caribbean'),
    'nordic': ('nordic', 'Nordic'),
    'east_asian': ('east_asian', 'East Asian'),
    'southeast_asian': ('southeast_asian', 'Southeast Asian'),
    'french': ('french', 'French'),
    'german': ('german', 'German'),
    'spanish': ('spanish', 'Spanish'),
    'italian': ('italian', 'Italian'),
    'dutch': ('dutch', 'Dutch'),
    'russian': ('russian', 'Russian'),
    'turkish': ('turkish', 'Turkish'),
    'arabic': ('arabic', 'Arabic'),
    'indian': ('indian', 'Indian'),
    'portuguese': ('portuguese', 'Portuguese'),
    'polish': ('polish', 'Polish'),
    'czech': ('czech', 'Czech'),
    'central_asian': ('central_asian', 'Central Asian'),
    'irish_european': ('irish_european', 'Irish'),
    'ethiopian': ('ethiopian', 'Ethiopian'),
    'east_african': ('east_african', 'East African'),
    'malagasy': ('malagasy', 'Malagasy'),
    'lusophone_african': ('lusophone_african', 'Angolan'),
    'vietnamese': ('vietnamese', 'Vietnamese'),
    'cambodian': ('cambodian', 'Cambodian'),
    'fijian': ('fijian', 'Fijian'),
    'samoan': ('samoan', 'Samoan'),
    'tongan': ('tongan', 'Tongan'),
    'south_african': ('south_african', 'South African'),
    'melanesian': ('melanesian', 'Melanesian'),
    'cook_islands_niue': ('cook_islands_niue', 'Cook Islander'),
    'kenyan': ('kenyan', 'Kenyan'),
    'ugandan': ('east_african', 'Ugandan'),
    'ghanaian': ('ghanaian', 'Ghanaian'),
    'nigerian': ('nigerian', 'Nigerian'),
    'maltese': ('maltese', 'Maltese'),
    'hong_kong': ('hong_kong', 'Hong Konger'),
    'other_intl': ('irish_european', 'Irish'),
}

# Map US state abbreviations to primary recruiting region
STATE_TO_REGION: Dict[str, str] = {
    # Northeast
    'VT': 'northeast', 'ME': 'northeast', 'NH': 'northeast', 'MA': 'northeast',
    'RI': 'northeast', 'CT': 'northeast', 'NY': 'northeast', 'NJ': 'northeast',
    'PA': 'northeast',
    # Mid-Atlantic
    'DC': 'mid_atlantic', 'MD': 'mid_atlantic', 'VA': 'mid_atlantic',
    'DE': 'mid_atlantic', 'WV': 'mid_atlantic',
    # South
    'NC': 'south', 'SC': 'south', 'TN': 'south', 'GA': 'south', 'FL': 'south',
    'AL': 'south', 'MS': 'south', 'AR': 'south', 'KY': 'south', 'OK': 'south',
    'LA': 'south',
    # Midwest
    'OH': 'midwest', 'IN': 'midwest', 'IL': 'midwest', 'WI': 'midwest',
    'MI': 'midwest', 'MN': 'midwest', 'IA': 'midwest', 'MO': 'midwest',
    'ND': 'midwest', 'SD': 'midwest', 'NE': 'midwest', 'KS': 'midwest',
    # West Coast
    'CA': 'west_coast', 'OR': 'west_coast', 'WA': 'west_coast',
    'ID': 'west_coast', 'MT': 'west_coast',
    # Texas / Southwest
    'TX': 'texas_southwest', 'AZ': 'texas_southwest', 'NM': 'texas_southwest',
    'CO': 'texas_southwest', 'UT': 'texas_southwest', 'NV': 'texas_southwest',
    'WY': 'texas_southwest',
}

# Adjacent/neighboring regions for spillover recruiting
REGION_NEIGHBORS: Dict[str, List[str]] = {
    'northeast':       ['mid_atlantic', 'midwest'],
    'mid_atlantic':    ['northeast', 'south', 'midwest'],
    'south':           ['mid_atlantic', 'midwest', 'texas_southwest'],
    'midwest':         ['northeast', 'mid_atlantic', 'south', 'west_coast', 'texas_southwest'],
    'west_coast':      ['midwest', 'texas_southwest'],
    'texas_southwest': ['south', 'midwest', 'west_coast'],
}

def build_geo_pipeline(state: str) -> Dict[str, float]:
    """
    Build a domestic recruiting pipeline for a school based on its US state.

    Priority:
      - Home region: 50%
      - 1st neighbor: 20%
      - 2nd neighbor: 15%
      - Remaining regions split remaining 15%

    The international baseline is added automatically in select_origin().
    Returns only domestic region weights (will be normalized to 41% in select_origin).
    """
    home = STATE_TO_REGION.get(state, 'midwest')
    neighbors = REGION_NEIGHBORS.get(home, [])
    all_domestic = sorted(DOMESTIC_KEYS)
    others = [r for r in all_domestic if r != home and r not in neighbors]

    pipeline: Dict[str, float] = {home: 0.50}
    if neighbors:
        pipeline[neighbors[0]] = 0.20
        if len(neighbors) > 1:
            pipeline[neighbors[1]] = 0.15
        # Distribute remaining among further neighbors + others
        remaining = 0.15
        far = neighbors[2:] + others
        if far:
            per = remaining / len(far)
            for r in far:
                pipeline[r] = per
    else:
        # No neighbors — split evenly among others
        if others:
            per = 0.50 / len(others)
            for r in others:
                pipeline[r] = per
    return pipeline

def select_origin(recruiting_pipeline: Optional[Dict[str, float]] = None) -> Tuple[str, str]:
    """
    Select origin and region based on recruiting pipeline weights.

    When a school-specific pipeline is provided, its domestic region weights are
    normalized to 41% of the total, and the international baseline (59%) is
    always blended in so every team reflects the league's international composition.

    Args:
        recruiting_pipeline: Dictionary of region weights

    Returns:
        Tuple of (origin, region)
    """
    if not recruiting_pipeline:
        pipeline = DEFAULT_PIPELINE
    else:
        # Separate domestic keys from any legacy international keys
        domestic = {k: v for k, v in recruiting_pipeline.items() if k in DOMESTIC_KEYS and v > 0}
        if domestic:
            # Normalize domestic portion to 41% of total
            dom_total = sum(domestic.values())
            domestic_norm = {k: v / dom_total * 0.41 for k, v in domestic.items()}
        else:
            # Fallback: use default domestic distribution at 41%
            default_dom = {k: v for k, v in DEFAULT_PIPELINE.items() if k in DOMESTIC_KEYS}
            dom_total = sum(default_dom.values())
            domestic_norm = {k: v / dom_total * 0.41 for k, v in default_dom.items()}
        # School overseas weights are relative within the international share.
        overseas = {k: v for k, v in recruiting_pipeline.items()
                    if k in INTERNATIONAL_BASELINE and v > 0}
        if overseas:
            total_overseas = sum(overseas.values())
            overseas = {k: .59 * v / total_overseas for k, v in overseas.items()}
        pipeline = {**domestic_norm, **(overseas or INTERNATIONAL_BASELINE)}

    # Normalize weights
    total = sum(pipeline.values())
    normalized = {k: v/total for k, v in pipeline.items()}

    # Select region
    rand = random.random()
    cumulative = 0
    selected_region = None

    for region, weight in normalized.items():
        cumulative += weight
        if rand <= cumulative:
            selected_region = region
            break

    if not selected_region:
        selected_region = list(normalized.keys())[0]

    # Map to origin
    if selected_region in REGION_TO_ORIGIN:
        origin, _ = REGION_TO_ORIGIN[selected_region]
    else:
        # Unknown region — default to american midwest
        origin = 'american'
        selected_region = 'midwest'

    return origin, selected_region

def select_first_name(origin: str, region: str, pools: Dict) -> str:
    """Select a first name based on origin and region."""
    first_names = pools['first_names']

    pool_key_map = {
        'american': {
            'northeast': 'american_northeast',
            'mid_atlantic': 'american_northeast',
            'south': 'american_south',
            'midwest': 'american_midwest',
            'west_coast': 'american_west',
            'texas_southwest': 'american_texas_southwest',
        },
        'australian': 'australian',
        'canadian_english': 'canadian_english',
        'canadian_french': 'canadian_french',
        'new_zealand': 'new_zealand',
        'pacific_islander': 'pacific_islander',
        'uk_european': 'uk_european',
        'latin_american': 'latin_american',
        'african': 'african',
        'caribbean': 'caribbean',
        'nordic': 'nordic',
        'irish_european': 'irish_european',
        'east_asian': 'east_asian',
        'southeast_asian': 'southeast_asian',
        'french': 'french',
        'german': 'german',
        'spanish': 'spanish',
        'italian': 'italian',
        'dutch': 'dutch',
        'russian': 'russian',
        'turkish': 'turkish',
        'arabic': 'arabic',
        'indian': 'indian',
        'portuguese': 'portuguese',
        'polish': 'polish',
        'czech': 'czech',
        'central_asian': 'central_asian',
        'ethiopian': 'ethiopian',
        'east_african': 'east_african',
        'malagasy': 'malagasy',
        'lusophone_african': 'lusophone_african',
        'vietnamese': 'vietnamese',
        'cambodian': 'cambodian',
    }

    if origin == 'american':
        pool_key = pool_key_map['american'].get(region, 'american_midwest')
    elif origin in first_names:
        pool_key = origin
    elif origin in pool_key_map:
        pool_key = pool_key_map[origin]
    else:
        pool_key = 'american_midwest'

    if pool_key in first_names:
        return random.choice(first_names[pool_key])
    return random.choice(first_names['american_midwest'])

def select_surname(origin: str, region: str, pools: Dict) -> str:
    """Select a surname based on origin and region."""
    surnames = pools['surnames']

    if origin == 'american':
        # Mix of ethnic surnames weighted by region
        weights = {
            'american_general': 0.50,
            'irish': 0.10,
            'italian': 0.08,
            'german': 0.07,
            'latino_hispanic': 0.10,
            'black_american': 0.08,
            'chinese': 0.02,
            'korean': 0.02,
            'vietnamese': 0.02,
            'filipino': 0.01
        }
        if region == 'northeast':
            weights['irish'] = 0.15
            weights['italian'] = 0.12
        elif region == 'south':
            weights['black_american'] = 0.15
            weights['latino_hispanic'] = 0.12
        elif region == 'texas_southwest':
            weights['latino_hispanic'] = 0.25
        elif region == 'west_coast':
            weights['latino_hispanic'] = 0.15
            weights['chinese'] = 0.05
            weights['filipino'] = 0.03
        total = sum(weights.values())
        weights = {k: v/total for k, v in weights.items()}
        rand = random.random()
        cumulative = 0
        selected_pool = 'american_general'
        for pool, weight in weights.items():
            cumulative += weight
            if rand <= cumulative:
                selected_pool = pool
                break
        if selected_pool not in surnames:
            selected_pool = 'american_general'

    elif origin == 'australian':
        selected_pool = 'australian'
    elif origin in ('canadian_english', 'canadian_french'):
        if origin == 'canadian_french':
            selected_pool = 'canadian_french'
        else:
            # English Canadian — mix of British + American surnames
            if random.random() < 0.4:
                selected_pool = random.choice(['irish', 'australian'])
            else:
                selected_pool = 'american_general'
    elif origin == 'new_zealand':
        selected_pool = 'new_zealand'
    elif origin == 'pacific_islander':
        selected_pool = 'pacific_islander'
    elif origin == 'uk_european':
        selected_pool = 'uk_european'
    elif origin == 'latin_american':
        selected_pool = 'latin_american'
    elif origin == 'african':
        selected_pool = 'african'
    elif origin == 'caribbean':
        selected_pool = 'caribbean'
    elif origin == 'nordic':
        selected_pool = 'nordic' if 'nordic' in surnames else 'scandinavian'
    elif origin == 'irish_european':
        selected_pool = 'irish'
    elif origin == 'east_asian':
        selected_pool = 'east_asian'
    elif origin == 'southeast_asian':
        selected_pool = 'southeast_asian'
    elif origin == 'french':
        selected_pool = 'french'
    elif origin == 'german':
        selected_pool = 'german'
    elif origin == 'spanish':
        selected_pool = 'spanish'
    elif origin == 'italian':
        selected_pool = 'italian'
    elif origin == 'dutch':
        selected_pool = 'dutch'
    elif origin == 'russian':
        selected_pool = 'russian'
    elif origin == 'turkish':
        selected_pool = 'turkish'
    elif origin == 'arabic':
        selected_pool = 'arabic'
    elif origin == 'indian':
        selected_pool = 'indian'
    elif origin == 'portuguese':
        selected_pool = 'portuguese'
    elif origin == 'polish':
        selected_pool = 'polish'
    elif origin == 'czech':
        selected_pool = 'czech'
    elif origin == 'central_asian':
        selected_pool = 'central_asian'
    elif origin == 'ethiopian':
        selected_pool = 'ethiopian'
    elif origin == 'east_african':
        selected_pool = 'east_african'
    elif origin == 'malagasy':
        selected_pool = 'malagasy'
    elif origin == 'lusophone_african':
        selected_pool = 'lusophone_african'
    elif origin == 'vietnamese':
        selected_pool = 'vietnamese'
    elif origin == 'cambodian':
        selected_pool = 'cambodian'
    elif origin in surnames:
        selected_pool = origin
    else:
        selected_pool = 'american_general'

    if selected_pool in surnames:
        return random.choice(surnames[selected_pool])
    return random.choice(surnames['american_general'])

def select_hometown(origin: str, region: str, pools: Dict) -> Dict[str, str]:
    """Select a hometown based on origin and region."""
    cities = pools['cities']

    # Existing Australian and Canadian records carry state/province codes.
    # Other primary feeder markets use specific country-coded locations.
    if origin in FEEDER_MARKETS and origin not in ('australian', 'canadian_english', 'canadian_french'):
        return feeder_hometown(origin, random)

    if origin == 'australian':
        city_pool = cities['australia']['major'] + cities['australia']['secondary']
        city_full = random.choice(city_pool)
        parts = city_full.split()
        city = ' '.join(parts[:-1]) if len(parts) > 1 else parts[0]
        state = parts[-1] if len(parts) > 1 else 'VIC'
        return {'city': city, 'state': state, 'country': 'Australia', 'region': 'australian'}

    elif origin == 'pacific_islander':
        city = random.choice(cities['pacific_islands'])
        if ' HI' in city:
            return {'city': city.replace(' HI', ''), 'state': 'HI', 'country': 'USA', 'region': 'pacific_islander'}
        else:
            return {'city': city, 'state': '', 'country': 'Pacific Islands', 'region': 'pacific_islander'}

    elif origin in ('canadian_english', 'canadian_french'):
        canada = cities['canada']
        city_pool = canada['major'] + canada['secondary'] + canada['small']
        city_full = random.choice(city_pool)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        province = parts[1] if len(parts) > 1 else 'ON'
        return {'city': city, 'state': province, 'country': 'Canada', 'region': origin}

    elif origin == 'new_zealand':
        city = random.choice(cities['new_zealand'])
        return {'city': city, 'state': '', 'country': 'New Zealand', 'region': 'new_zealand'}

    elif origin == 'uk_european':
        uke = cities['uk_europe']
        all_cities = []
        for sub in uke.values():
            all_cities.extend(sub)
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'ENG'
        country_map = {
            'ENG': 'England', 'SCO': 'Scotland', 'WAL': 'Wales', 'NIR': 'Northern Ireland',
            'FRA': 'France', 'GER': 'Germany', 'ESP': 'Spain', 'NED': 'Netherlands',
            'BEL': 'Belgium', 'POR': 'Portugal', 'ITA': 'Italy',
            'SWE': 'Sweden', 'NOR': 'Norway', 'DEN': 'Denmark'
        }
        country = country_map.get(country_code, 'Europe')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'uk_european'}

    elif origin == 'latin_american':
        la = cities['latin_america']
        all_cities = []
        for sub in la.values():
            all_cities.extend(sub)
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'BRA'
        country_map = {
            'BRA': 'Brazil', 'ARG': 'Argentina', 'COL': 'Colombia',
            'PER': 'Peru', 'CHI': 'Chile', 'MEX': 'Mexico',
            'VEN': 'Venezuela', 'URU': 'Uruguay', 'PAR': 'Paraguay',
            'ECU': 'Ecuador', 'CRC': 'Costa Rica', 'GTM': 'Guatemala', 'PAN': 'Panama',
            'NIC': 'Nicaragua', 'SLV': 'El Salvador', 'BOL': 'Bolivia'
        }
        country = country_map.get(country_code, 'Latin America')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'latin_american'}

    elif origin == 'african':
        af = cities['africa']
        all_cities = []
        for sub in af.values():
            all_cities.extend(sub)
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'NGA'
        country_map = {
            'NGA': 'Nigeria', 'GHA': 'Ghana', 'SEN': 'Senegal', 'CIV': "Côte d'Ivoire",
            'GIN': 'Guinea', 'MLI': 'Mali', 'TOG': 'Togo',
            'KEN': 'Kenya', 'UGA': 'Uganda', 'TZA': 'Tanzania',
            'ETH': 'Ethiopia', 'RWA': 'Rwanda',
            'ZAF': 'South Africa', 'ZWE': 'Zimbabwe', 'ZMB': 'Zambia', 'BWA': 'Botswana',
            'COD': 'DR Congo', 'MDG': 'Madagascar', 'AGO': 'Angola',
            'MWI': 'Malawi', 'CAF': 'Central African Republic'
        }
        country = country_map.get(country_code, 'Africa')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'african'}

    elif origin == 'ethiopian':
        ea = cities['africa']['east_africa']
        eth_cities = [c for c in ea if c.endswith(' ETH')]
        if not eth_cities:
            eth_cities = ['Addis Ababa ETH']
        city_full = random.choice(eth_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'ETH', 'country': 'Ethiopia', 'region': 'ethiopian'}

    elif origin == 'east_african':
        ea = cities['africa']['east_africa']
        ea_codes = {'KEN', 'UGA', 'TZA', 'RWA', 'COD', 'MWI'}
        ea_cities = [c for c in ea if any(c.endswith(' ' + code) for code in ea_codes)]
        if not ea_cities:
            ea_cities = ['Nairobi KEN', 'Kampala UGA']
        city_full = random.choice(ea_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'KEN'
        country_map = {
            'KEN': 'Kenya', 'UGA': 'Uganda', 'TZA': 'Tanzania',
            'RWA': 'Rwanda', 'COD': 'DR Congo', 'MWI': 'Malawi'
        }
        country = country_map.get(country_code, 'East Africa')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'east_african'}

    elif origin == 'malagasy':
        ea = cities['africa']['east_africa']
        mdg_cities = [c for c in ea if c.endswith(' MDG')]
        if not mdg_cities:
            mdg_cities = ['Antananarivo MDG']
        city_full = random.choice(mdg_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'MDG', 'country': 'Madagascar', 'region': 'malagasy'}

    elif origin == 'lusophone_african':
        sa = cities['africa']['southern_africa']
        ago_cities = [c for c in sa if c.endswith(' AGO')]
        if not ago_cities:
            ago_cities = ['Luanda AGO']
        city_full = random.choice(ago_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'AGO', 'country': 'Angola', 'region': 'lusophone_african'}

    elif origin == 'vietnamese':
        sea = cities.get('southeast_asia', {'major': ['Hanoi VNM'], 'secondary': []})
        all_cities = sea['major'] + sea.get('secondary', [])
        vnm_cities = [c for c in all_cities if c.endswith(' VNM')]
        if not vnm_cities:
            vnm_cities = ['Hanoi VNM', 'Ho Chi Minh City VNM']
        city_full = random.choice(vnm_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'VNM', 'country': 'Vietnam', 'region': 'vietnamese'}

    elif origin == 'cambodian':
        sea = cities.get('southeast_asia', {'major': ['Phnom Penh KHM'], 'secondary': []})
        all_cities = sea['major'] + sea.get('secondary', [])
        khm_lao_cities = [c for c in all_cities if c.endswith((' KHM', ' LAO'))]
        if not khm_lao_cities:
            khm_lao_cities = ['Phnom Penh KHM', 'Vientiane LAO']
        city_full = random.choice(khm_lao_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'KHM'
        country_map = {'KHM': 'Cambodia', 'LAO': 'Laos'}
        country = country_map.get(country_code, 'Cambodia')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'cambodian'}

    elif origin == 'nordic':
        nrd = cities['nordic']
        all_cities = []
        for sub in nrd.values():
            all_cities.extend(sub)
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'FIN'
        country_map = {
            'FIN': 'Finland', 'SWE': 'Sweden', 'NOR': 'Norway'
        }
        country = country_map.get(country_code, 'Nordic')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'nordic'}

    elif origin == 'caribbean':
        city_full = random.choice(cities['caribbean'])
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'JAM'
        country_map = {
            'JAM': 'Jamaica', 'TTO': 'Trinidad and Tobago', 'BRB': 'Barbados',
            'BAH': 'Bahamas', 'HAI': 'Haiti', 'DOM': 'Dominican Republic',
            'PRI': 'Puerto Rico', 'GUY': 'Guyana', 'SUR': 'Suriname',
            'LCA': 'Saint Lucia', 'DMA': 'Dominica', 'SKN': 'Saint Kitts',
            'GRN': 'Grenada', 'BEL': 'Belize'
        }
        country = country_map.get(country_code, 'Caribbean')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'caribbean'}

    elif origin == 'east_asian':
        ea = cities.get('east_asia', {'major': ['Tokyo JPN'], 'secondary': []})
        all_cities = ea['major'] + ea.get('secondary', [])
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'JPN'
        country_map = {
            'JPN': 'Japan', 'KOR': 'South Korea', 'TWN': 'Taiwan',
        }
        country = country_map.get(country_code, 'East Asia')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'east_asian'}

    elif origin == 'southeast_asian':
        sea = cities.get('southeast_asia', {'major': ['Bangkok THA'], 'secondary': []})
        all_cities = sea['major'] + sea.get('secondary', [])
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'THA'
        country_map = {
            'THA': 'Thailand', 'VNM': 'Vietnam', 'PHL': 'Philippines',
            'IDN': 'Indonesia', 'SGP': 'Singapore', 'MYS': 'Malaysia',
            'KHM': 'Cambodia', 'LAO': 'Laos',
        }
        country = country_map.get(country_code, 'Southeast Asia')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'southeast_asian'}

    elif origin == 'irish_european':
        # Treat as UK/European
        uke = cities['uk_europe']
        eng_cities = uke.get('england', []) + uke.get('other_uk', [])
        city_full = random.choice(eng_cities) if eng_cities else 'London ENG'
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'ENG', 'country': 'United Kingdom', 'region': 'uk_european'}

    elif origin == 'french':
        fr = cities['uk_europe'].get('france', ['Paris FRA'])
        city_full = random.choice(fr)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'FRA', 'country': 'France', 'region': 'french'}

    elif origin == 'german':
        de = cities['uk_europe'].get('germany', ['Berlin GER'])
        city_full = random.choice(de)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'GER', 'country': 'Germany', 'region': 'german'}

    elif origin == 'spanish':
        es = cities['uk_europe'].get('spain', ['Madrid ESP'])
        city_full = random.choice(es)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'ESP', 'country': 'Spain', 'region': 'spanish'}

    elif origin == 'italian':
        ita = cities['uk_europe'].get('other_europe', [])
        ita_cities = [c for c in ita if c.endswith(' ITA')]
        if not ita_cities:
            ita_cities = ['Rome ITA', 'Milan ITA']
        city_full = random.choice(ita_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'ITA', 'country': 'Italy', 'region': 'italian'}

    elif origin == 'dutch':
        ned = cities['uk_europe'].get('other_europe', [])
        ned_cities = [c for c in ned if c.endswith(' NED')]
        if not ned_cities:
            ned_cities = ['Amsterdam NED', 'Rotterdam NED']
        city_full = random.choice(ned_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'NED', 'country': 'Netherlands', 'region': 'dutch'}

    elif origin == 'russian':
        rus = cities.get('russia', {'major': ['Moscow RUS'], 'secondary': []})
        all_cities = rus['major'] + rus.get('secondary', [])
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'RUS', 'country': 'Russia', 'region': 'russian'}

    elif origin == 'turkish':
        tur = cities.get('turkey', {'major': ['Istanbul TUR'], 'secondary': []})
        all_cities = tur['major'] + tur.get('secondary', [])
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'TUR', 'country': 'Turkey', 'region': 'turkish'}

    elif origin == 'arabic':
        me = cities.get('middle_east', {})
        all_cities = []
        for sub in me.values():
            all_cities.extend(sub)
        if not all_cities:
            all_cities = ['Riyadh KSA']
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'KSA'
        country_map = {
            'KSA': 'Saudi Arabia', 'UAE': 'United Arab Emirates',
            'IRN': 'Iran', 'EGY': 'Egypt', 'MAR': 'Morocco', 'YEM': 'Yemen',
        }
        country = country_map.get(country_code, 'Middle East')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'arabic'}

    elif origin == 'indian':
        ind = cities.get('india', {'major': ['Mumbai IND'], 'secondary': []})
        all_cities = ind['major'] + ind.get('secondary', [])
        city_full = random.choice(all_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'IND', 'country': 'India', 'region': 'indian'}

    elif origin == 'portuguese':
        eur = cities['uk_europe'].get('other_europe', [])
        por_cities = [c for c in eur if c.endswith(' POR')]
        if not por_cities:
            por_cities = ['Lisbon POR', 'Porto POR']
        city_full = random.choice(por_cities)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        return {'city': city, 'state': 'POR', 'country': 'Portugal', 'region': 'portuguese'}

    elif origin == 'polish':
        # Use Warsaw as default; no dedicated city pool yet
        return {'city': 'Warsaw', 'state': 'POL', 'country': 'Poland', 'region': 'polish'}

    elif origin == 'czech':
        return {'city': 'Prague', 'state': 'CZE', 'country': 'Czech Republic', 'region': 'czech'}

    elif origin == 'central_asian':
        ca = cities.get('central_asia', ['Almaty KAZ'])
        city_full = random.choice(ca)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        country_code = parts[1] if len(parts) > 1 else 'KAZ'
        country_map = {
            'KAZ': 'Kazakhstan', 'UZB': 'Uzbekistan',
            'KGZ': 'Kyrgyzstan', 'TJK': 'Tajikistan', 'TKM': 'Turkmenistan',
        }
        country = country_map.get(country_code, 'Central Asia')
        return {'city': city, 'state': country_code, 'country': country, 'region': 'central_asian'}

    else:  # American
        if region == 'northeast':
            city_pool = cities['northeast']['major'] + cities['northeast']['secondary']
        elif region == 'mid_atlantic':
            city_pool = cities['mid_atlantic']['major'] + cities['mid_atlantic']['secondary']
        elif region == 'south':
            city_pool = cities['south']['major'] + cities['south']['secondary']
        elif region == 'midwest':
            city_pool = cities['midwest']['major'] + cities['midwest']['secondary']
        elif region == 'west_coast':
            city_pool = cities['west_coast_california'] + cities['west_coast_northwest']
        elif region == 'texas_southwest':
            city_pool = cities['texas_southwest']['major'] + cities['texas_southwest']['secondary']
        else:
            city_pool = cities['midwest']['major']

        city_full = random.choice(city_pool)
        parts = city_full.rsplit(' ', 1)
        city = parts[0]
        state = parts[1] if len(parts) > 1 else ''
        return {'city': city, 'state': state, 'country': 'USA', 'region': region}

def select_high_school(origin: str, hometown: Dict, pools: Dict) -> str:
    """Select a high school based on origin and hometown."""
    high_schools = pools['high_schools']

    if origin in ('fijian', 'samoan', 'tongan', 'south_african'):
        return f"{hometown['city']} youth football"

    if origin == 'australian':
        if random.random() < 0.3:
            return random.choice(high_schools['aflw_academies'])
        city = hometown['city'].lower()
        if city in high_schools['australian_real_schools']:
            return random.choice(high_schools['australian_real_schools'][city])
        template = random.choice(high_schools['australian_schools'])
        return template.replace('{City}', hometown['city'])

    elif origin == 'pacific_islander':
        return f"{hometown['city']} High School"

    elif origin in ('canadian_english', 'canadian_french'):
        return f"{hometown['city']} Secondary School"

    elif origin == 'new_zealand':
        return f"{hometown['city']} High School"

    elif origin in ('uk_european', 'irish_european'):
        return f"{hometown['city']} Academy"

    elif origin == 'latin_american':
        return f"Colegio {hometown['city']}"

    elif origin == 'african':
        return f"{hometown['city']} Secondary School"

    elif origin == 'caribbean':
        return f"{hometown['city']} High School"

    elif origin == 'nordic':
        country_code = hometown.get('state', 'FIN')
        if country_code == 'FIN':
            return f"{hometown['city']} lukio"
        elif country_code == 'SWE':
            return f"{hometown['city']} gymnasium"
        else:
            return f"{hometown['city']} videregående skole"

    elif origin == 'french':
        return f"Lycée {hometown['city']}"

    elif origin == 'german':
        return f"{hometown['city']} Gymnasium"

    elif origin == 'spanish':
        return f"Instituto {hometown['city']}"

    elif origin == 'italian':
        return f"Liceo {hometown['city']}"

    elif origin == 'dutch':
        return f"{hometown['city']} Lyceum"

    elif origin == 'russian':
        return f"{hometown['city']} Sports School"

    elif origin == 'turkish':
        return f"{hometown['city']} Lisesi"

    elif origin == 'arabic':
        return f"{hometown['city']} Academy"

    elif origin == 'indian':
        return f"{hometown['city']} Public School"

    elif origin == 'portuguese':
        return f"Escola {hometown['city']}"

    elif origin == 'polish':
        return f"Liceum {hometown['city']}"

    elif origin == 'czech':
        return f"Gymnázium {hometown['city']}"

    elif origin == 'central_asian':
        return f"{hometown['city']} Sports Academy"

    elif origin == 'east_asian':
        country_code = hometown.get('state', 'JPN')
        if country_code == 'JPN':
            return f"{hometown['city']} High School"
        elif country_code == 'KOR':
            return f"{hometown['city']} High School"
        else:
            return f"{hometown['city']} Senior High School"

    elif origin == 'southeast_asian':
        return f"{hometown['city']} High School"

    else:  # American
        city = hometown['city'].lower().replace(' ', '_')
        if city in high_schools['real_schools']:
            return random.choice(high_schools['real_schools'][city])
        # Only use templates that have {City} and no other unresolved placeholders
        city_templates = [t for t in high_schools['templates'] if '{City}' in t and '{Name}' not in t and '{Mascot}' not in t]
        template = random.choice(city_templates if city_templates else ['{City} High School'])
        return template.replace('{City}', hometown['city'])

def get_nationality(origin: str, region: str) -> str:
    """Get nationality string from origin/region."""
    if origin == 'american':
        return 'American'
    key = region if region in REGION_TO_ORIGIN else origin
    _, nationality = REGION_TO_ORIGIN.get(key, ('american', 'American'))
    return nationality

def generate_player_name(
    origin: Optional[str] = None,
    region: Optional[str] = None,
    school_recruiting_pipeline: Optional[Dict[str, float]] = None,
    recruiting_class: int = 2024,
    year: str = 'freshman',
    gender: str = 'female'
) -> Dict:
    """
    Generate a player name with hometown and background.

    Args:
        origin: Specific origin ('american', 'australian', 'canadian_english', etc.)
        region: Geographic region ('northeast', 'south', 'australian', 'canadian_french', etc.)
        school_recruiting_pipeline: School's recruiting territories (weighted dict)
        recruiting_class: Year the player was recruited
        year: Current class year (freshman/sophomore/junior/senior)
        gender: 'female' for CVL (women's) names, 'male' for NVL (men's) names

    Returns:
        Dictionary with player_id, first_name, last_name, display_name, full_name,
        hometown, high_school, origin_tags, nationality, recruiting_class, year
    """
    pools = load_name_pools(gender=gender)

    if not origin or not region:
        origin, region = select_origin(school_recruiting_pipeline)

    first_name = select_first_name(origin, region, pools)
    last_name = select_surname(origin, region, pools)

    display_name = f"{first_name[0]}. {last_name}"
    full_name = f"{first_name} {last_name}"

    hometown = select_hometown(origin, region, pools)
    high_school = select_high_school(origin, hometown, pools)

    origin_tags = [origin, region]
    nationality = hometown.get('nationality') or get_nationality(origin, region)

    player_id = f"{first_name.lower().replace(' ', '_')}_{last_name.lower().replace(' ', '_')}_{random.randint(1000, 9999)}"

    return {
        'player_id': player_id,
        'first_name': first_name,
        'last_name': last_name,
        'display_name': display_name,
        'full_name': full_name,
        'hometown': hometown,
        'high_school': high_school,
        'origin_tags': origin_tags,
        'nationality': nationality,
        'recruiting_class': recruiting_class,
        'year': year
    }

if __name__ == "__main__":
    print("Testing Name Generator for Viperball\n")

    print("=== Female (CVL) Names ===")
    print("1. American Northeast player:")
    player1 = generate_player_name(origin='american', region='northeast')
    print(json.dumps(player1, indent=2, ensure_ascii=False))

    print("\n2. Australian player:")
    player2 = generate_player_name(origin='australian', region='australian')
    print(json.dumps(player2, indent=2, ensure_ascii=False))

    print("\n=== Male (NVL) Names ===")
    print("3. American Northeast male player:")
    player3 = generate_player_name(origin='american', region='northeast', gender='male')
    print(json.dumps(player3, indent=2, ensure_ascii=False))

    print("\n4. Canadian French male player:")
    player4 = generate_player_name(origin='canadian_french', region='canadian_french', gender='male')
    print(json.dumps(player4, indent=2, ensure_ascii=False))

    print("\n5. African male player:")
    player5 = generate_player_name(origin='african', region='african', gender='male')
    print(json.dumps(player5, indent=2, ensure_ascii=False))

    print("\n6. Default pipeline male (36 unique names test):")
    names = set()
    for _ in range(36):
        p = generate_player_name(gender='male')
        names.add(p['full_name'])
    print(f"  Generated {len(names)} unique names out of 36")

    print("\n7. Default pipeline (66/34 split):")
    counts = {}
    for _ in range(1000):
        _, region = select_origin()
        _, nat = REGION_TO_ORIGIN.get(region, ('american', 'American'))
        counts[nat] = counts.get(nat, 0) + 1
    for nat, count in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {nat}: {count/10:.1f}%")
