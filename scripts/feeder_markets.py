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

# Initial international intake targets; relative weights, deliberately not
# empirical participation data. Preserve the established Caribbean heartland.
FEEDER_WEIGHTS = {
    "caribbean": 25, "irish_european": 17, "australian": 15,
    "uk_european": 12, "new_zealand": 8, "canadian_english": 8,
    "canadian_french": 4, "south_african": 5, "fijian": 3,
    "samoan": 2, "tongan": 1,
}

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
