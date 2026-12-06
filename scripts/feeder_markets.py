"""Recruiting market geography shared by opening rosters and college intake.

Region keys are markets, not ethnicity or ability. Country and nationality
come from the selected location. The same talent model applies in all markets.
"""
from random import Random

# (country code, country, nationality, candidate hometowns).
# The list describes candidate locations, not a census of player participation.
FEEDER_MARKETS = {
    "irish_european": (
        ("IRL", "Ireland", "Irish", ("Dublin", "Cork", "Galway", "Limerick", "Waterford", "Kilkenny", "Clonmel", "Ennis", "Tralee", "Killarney", "Castlebar", "Ballina", "Westport", "Sligo", "Letterkenny", "Donegal Town", "Cavan", "Monaghan", "Navan", "Trim", "Drogheda", "Dundalk", "Wexford", "Gorey", "Carlow", "Portlaoise", "Tullamore", "Mullingar", "Athlone", "Longford", "Roscommon", "Nenagh", "Thurles", "Mallow", "Skibbereen", "Listowel", "Dingle", "Tuam", "Athenry", "Newbridge", "Naas", "Wicklow")),
    ),
    "uk_european": (
        ("ENG", "England", "British", ("London", "Manchester", "Birmingham", "Liverpool", "Leeds", "Sheffield", "Bristol", "Newcastle upon Tyne", "Exeter", "Bath", "Gloucester", "Leicester", "Coventry", "York", "Nottingham", "Northampton", "Worcester", "Plymouth", "Reading", "Cambridge", "Oxford", "Brighton")),
        ("SCO", "Scotland", "British", ("Edinburgh", "Glasgow", "Aberdeen", "Dundee", "Perth", "Stirling", "Inverness", "Hawick", "Melrose", "Galashiels", "Selkirk", "Dumfries", "Ayr")),
        ("WAL", "Wales", "British", ("Cardiff", "Swansea", "Newport", "Llanelli", "Bridgend", "Pontypridd", "Neath", "Carmarthen", "Aberystwyth", "Wrexham", "Bangor", "Merthyr Tydfil")),
        ("NIR", "Northern Ireland", "British", ("Belfast", "Derry", "Newry", "Armagh", "Omagh", "Enniskillen", "Dungannon", "Downpatrick", "Ballymena", "Coleraine")),
    ),
    "australian": (
        ("AUS", "Australia", "Australian", ("Melbourne", "Sydney", "Brisbane", "Perth", "Adelaide", "Geelong", "Ballarat", "Bendigo", "Hobart", "Launceston", "Darwin", "Canberra", "Gold Coast", "Sunshine Coast", "Townsville", "Cairns", "Toowoomba", "Rockhampton", "Mackay", "Newcastle", "Wollongong", "Wagga Wagga", "Albury", "Dubbo", "Tamworth", "Orange", "Mildura", "Shepparton", "Warrnambool", "Mount Gambier", "Port Lincoln", "Bunbury", "Albany", "Geraldton", "Broome", "Alice Springs")),
    ),
    "new_zealand": (
        ("NZL", "New Zealand", "New Zealander", ("Auckland", "Wellington", "Christchurch", "Hamilton", "Dunedin", "Tauranga", "Palmerston North", "Nelson", "Rotorua", "Napier", "Hastings", "Gisborne", "Whangārei", "New Plymouth", "Whanganui", "Invercargill", "Timaru", "Taupō", "Masterton", "Whakatāne", "Pukekohe", "Cambridge", "Te Awamutu", "Ōpōtiki", "Kaitaia", "Kerikeri")),
    ),
    "canadian_english": (
        ("CAN", "Canada", "Canadian", ("Toronto", "Vancouver", "Calgary", "Edmonton", "Winnipeg", "Victoria", "Saskatoon", "Regina", "Halifax", "Hamilton", "Ottawa", "Kingston", "London", "Guelph", "Waterloo", "Kitchener", "Barrie", "Sudbury", "Thunder Bay", "Kelowna", "Kamloops", "Nanaimo", "Lethbridge", "Red Deer", "Medicine Hat", "Brandon", "Fredericton", "Moncton", "Saint John", "Charlottetown", "St. John's")),
    ),
    "canadian_french": (
        ("CAN", "Canada", "Canadian", ("Montréal", "Québec", "Laval", "Gatineau", "Sherbrooke", "Trois-Rivières", "Saguenay", "Drummondville", "Rimouski", "Victoriaville", "Saint-Hyacinthe", "Saint-Jean-sur-Richelieu", "Longueuil", "Granby", "Rouyn-Noranda", "Val-d'Or", "Rivière-du-Loup", "Dieppe", "Caraquet", "Edmundston", "Bathurst")),
    ),
    "fijian": (
        ("FIJ", "Fiji", "Fijian", ("Suva", "Nadi", "Lautoka", "Labasa", "Ba", "Sigatoka", "Nausori", "Savusavu", "Rakiraki", "Levuka", "Tavua", "Navua")),
    ),
    "samoan": (
        ("SAM", "Samoa", "Samoan", ("Apia", "Vaitele", "Faleula", "Malie", "Leulumoega", "Mulifanua", "Salelologa", "Safotu", "Asau", "Lalomanu", "Falealili", "Siumu")),
    ),
    "tongan": (
        ("TGA", "Tonga", "Tongan", ("Nuku'alofa", "Neiafu", "Haveluloto", "Vaini", "Mu'a", "Pangai", "Kolovai", "Nukunuku", "Houma", "Ohonua")),
    ),
    "south_african": (
        ("RSA", "South Africa", "South African", ("Cape Town", "Johannesburg", "Pretoria", "Durban", "Gqeberha", "Bloemfontein", "East London", "Pietermaritzburg", "Stellenbosch", "Paarl", "George", "Kimberley", "Makhanda", "Polokwane", "Rustenburg", "Mbombela", "Mahikeng", "Worcester", "Queenstown", "Soweto")),
    ),
    "melanesian": (
        ("PNG", "Papua New Guinea", "Papua New Guinean", ("Port Moresby", "Lae", "Mount Hagen", "Goroka", "Madang", "Wewak", "Kokopo", "Kimbe", "Alotau", "Popondetta", "Mendi", "Kundiawa", "Wabag", "Kavieng", "Lorengau", "Daru", "Vanimo", "Kerema", "Buka", "Tari")),
        ("SOL", "Solomon Islands", "Solomon Islander", ("Honiara", "Auki", "Gizo", "Tulagi", "Kirakira", "Buala")),
        ("VAN", "Vanuatu", "Ni-Vanuatu", ("Port Vila", "Luganville", "Isangel", "Lakatoro", "Saratamata", "Norsup")),
    ),
    "cook_islands_niue": (
        ("COK", "Cook Islands", "Cook Islander", ("Avarua", "Arorangi", "Titikaveka", "Ngatangiia", "Matavera", "Arutanga", "Amuri", "Oneroa")),
        ("NIU", "Niue", "Niuean", ("Alofi", "Avatele", "Hakupu", "Liku", "Tamakautoga", "Mutalau", "Makefu", "Tuapa", "Hikutavake", "Lakepa")),
    ),
    "kenyan": (
        ("KEN", "Kenya", "Kenyan", ("Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret", "Thika", "Kakamega", "Nyeri", "Machakos", "Kericho", "Kisii", "Naivasha", "Nanyuki", "Bungoma", "Meru", "Embu", "Kitale", "Malindi", "Kitui", "Narok")),
    ),
    "ugandan": (
        ("UGA", "Uganda", "Ugandan", ("Kampala", "Entebbe", "Jinja", "Mbarara", "Gulu", "Mbale", "Masaka", "Fort Portal", "Lira", "Soroti", "Kabale", "Mukono", "Arua", "Hoima")),
    ),
    "ghanaian": (
        ("GHA", "Ghana", "Ghanaian", ("Accra", "Kumasi", "Tamale", "Takoradi", "Cape Coast", "Tema", "Koforidua", "Ho", "Sunyani", "Obuasi", "Techiman", "Winneba", "Bolgatanga", "Wa", "Nkawkaw", "Teshie", "Madina", "Kasoa")),
    ),
    "nigerian": (
        ("NGA", "Nigeria", "Nigerian", ("Lagos", "Abuja", "Ibadan", "Kano", "Port Harcourt", "Benin City", "Enugu", "Kaduna", "Jos", "Ilorin", "Abeokuta", "Owerri", "Calabar", "Uyo", "Warri", "Onitsha", "Akure", "Asaba", "Makurdi", "Osogbo", "Aba", "Ado Ekiti")),
    ),
    "maltese": (
        ("MLT", "Malta", "Maltese", ("Valletta", "Birkirkara", "Mosta", "Qormi", "Sliema", "Żabbar", "San Ġwann", "Naxxar", "Żejtun", "Fgura", "Rabat", "Marsaskala", "Swieqi", "Paola", "Birżebbuġa", "Victoria", "Gżira", "Attard", "Żebbuġ", "Mellieħa", "St Julian's", "Ħamrun")),
    ),
    "hong_kong": (
        ("HKG", "Hong Kong", "Hong Konger", ("Kowloon", "Sha Tin", "Tsuen Wan", "Tuen Mun", "Yuen Long", "Tai Po", "Sai Kung", "Wan Chai", "Causeway Bay", "Aberdeen", "Stanley", "Tseung Kwan O", "Tung Chung", "Mong Kok", "Kwun Tong", "Sham Shui Po", "Happy Valley", "Discovery Bay", "Fanling", "Sheung Shui")),
    ),
    "caribbean": (
        ("JAM", "Jamaica", "Jamaican", ("Kingston", "Montego Bay", "Spanish Town", "Mandeville", "Portmore", "May Pen", "Ocho Rios", "Savanna-la-Mar")),
        ("TTO", "Trinidad and Tobago", "Trinidadian and Tobagonian", ("Port of Spain", "San Fernando", "Arima", "Chaguanas", "Scarborough", "Point Fortin")),
        ("BRB", "Barbados", "Barbadian", ("Bridgetown", "Speightstown", "Oistins", "Holetown")),
        ("BAH", "Bahamas", "Bahamian", ("Nassau", "Freeport", "Marsh Harbour")),
        ("GUY", "Guyana", "Guyanese", ("Georgetown", "Linden", "New Amsterdam")),
        ("LCA", "Saint Lucia", "Saint Lucian", ("Castries", "Vieux Fort", "Soufrière")),
        ("GRN", "Grenada", "Grenadian", ("St. George's", "Grenville", "Gouyave")),
        ("DMA", "Dominica", "Dominican", ("Roseau", "Portsmouth")),
        ("SKN", "Saint Kitts and Nevis", "Kittitian and Nevisian", ("Basseterre", "Charlestown")),
        ("HAI", "Haiti", "Haitian", ("Port-au-Prince", "Cap-Haïtien", "Jacmel")),
        ("DOM", "Dominican Republic", "Dominican", ("Santo Domingo", "Santiago de los Caballeros", "La Romana")),
        ("PRI", "Puerto Rico", "Puerto Rican", ("San Juan", "Ponce", "Mayagüez")),
    ),
}

# Default overseas intake by country, in percent of overseas players. These
# are game design weights, not participation data. They follow where the
# rugby codes are strongest in the Commonwealth and its associated states,
# using the International Rugby League rankings and membership and World
# Rugby's women's rankings, and keep the Caribbean as the largest market.
# The editor (engine/nationality_mix.py) lets a player change them.
COUNTRY_WEIGHTS = {
    ("caribbean", "JAM"): 4, ("caribbean", "TTO"): 2.5, ("caribbean", "BRB"): 1.5,
    ("caribbean", "BAH"): 1, ("caribbean", "GUY"): 1, ("caribbean", "LCA"): 1,
    ("caribbean", "GRN"): 1, ("caribbean", "DMA"): .75, ("caribbean", "SKN"): .75,
    ("caribbean", "HAI"): 1, ("caribbean", "DOM"): 1, ("caribbean", "PRI"): 1,
    ("irish_european", "IRL"): 11.5,
    ("uk_european", "ENG"): 5.5, ("uk_european", "SCO"): 2.5,
    ("uk_european", "WAL"): 2, ("uk_european", "NIR"): 1,
    ("australian", "AUS"): 14, ("new_zealand", "NZL"): 9,
    ("canadian_english", "CAN"): 7, ("canadian_french", "CAN"): 3,
    ("south_african", "RSA"): 4,
    ("fijian", "FIJ"): 3, ("samoan", "SAM"): 3, ("tongan", "TGA"): 2,
    ("melanesian", "PNG"): 4, ("melanesian", "SOL"): .5, ("melanesian", "VAN"): .5,
    ("cook_islands_niue", "COK"): 1.5, ("cook_islands_niue", "NIU"): .5,
    ("kenyan", "KEN"): 2.5, ("ugandan", "UGA"): 1,
    ("ghanaian", "GHA"): 1.5, ("nigerian", "NGA"): 1.5,
    ("maltese", "MLT"): 1, ("hong_kong", "HKG"): 1.5,
}

# Region totals, for code that draws a region first.
FEEDER_WEIGHTS = {}
for (_region, _code), _w in COUNTRY_WEIGHTS.items():
    FEEDER_WEIGHTS[_region] = FEEDER_WEIGHTS.get(_region, 0) + _w

# One source of truth for country and nationality on newly generated recruits.
COUNTRY_BY_CODE = {code: (country, nationality)
                   for markets in FEEDER_MARKETS.values()
                   for code, country, nationality, _ in markets}


def feeder_hometown(region, rng):
    """Return an actual market location, or None for an unrelated region."""
    markets = FEEDER_MARKETS.get(region)
    if not markets:
        return None
    # Select from all candidate towns rather than equally weighting countries.
    code, country, nationality, cities = rng.choices(
        markets, weights=[len(m[3]) for m in markets], k=1)[0]
    return {"city": rng.choice(cities), "state": code, "country": country,
            "nationality": nationality, "region": region}


def market_for_country(country, state=""):
    """Identify an established feeder market for roster-network matching."""
    if country == "Canada":
        return "canadian_french" if state in ("QC",) else "canadian_english"
    for region, markets in FEEDER_MARKETS.items():
        if any(country == m[1] for m in markets):
            return region
    return None
