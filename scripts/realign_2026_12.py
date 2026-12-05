#!/usr/bin/env python3
"""December 2026 expansion and realignment: 205 programs to 338.

Adds the 40 FBS programs that were missing, the 54 schools left in
data/schools/d1_non_football.json (New Mexico State is counted with FBS),
the rest of the UAA and NESCAC, a handful of small college powers and
eight HBCUs and the SAA (with Hendrix), then sets every program's conference.

    python scripts/realign_2026_12.py            # write files
    python scripts/realign_2026_12.py --check    # report only

Safe to run twice: existing team files keep their rosters and staffs; only
team_info.conference changes. data/conferences.json and
data/cvl_conference_directory.txt are rebuilt from the result.
"""
import argparse
import json
import random
import sys
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TEAMS = ROOT / "data" / "teams"
D1_LIST = ROOT / "data" / "schools" / "d1_non_football.json"

# ── New programs ────────────────────────────────────────────────────────────
# id: (name, abbreviation, mascot, city, state, colors, academic tier)
NEW = {
    # American
    "charlotte": ("Charlotte", "CLT", "49ers", "Charlotte", "NC", ["Green", "White"], "standard"),
    "east_carolina": ("East Carolina", "ECU", "Pirates", "Greenville", "NC", ["Purple", "Gold"], "standard"),
    "florida_atlantic": ("Florida Atlantic", "FAU", "Owls", "Boca Raton", "FL", ["Navy", "Red"], "standard"),
    "temple": ("Temple", "TEM", "Owls", "Philadelphia", "PA", ["Cherry", "White"], "standard"),
    "tulsa": ("Tulsa", "TLSA", "Golden Hurricane", "Tulsa", "OK", ["Royal Blue", "Old Gold"], "above_average"),
    "uab": ("UAB", "UAB", "Blazers", "Birmingham", "AL", ["Forest Green", "Gold"], "standard"),
    "usf": ("USF", "USF", "Bulls", "Tampa", "FL", ["Green", "Gold"], "standard"),
    # Conference USA
    "fiu": ("FIU", "FIU", "Panthers", "Miami", "FL", ["Navy", "Gold"], "flexible"),
    "jacksonville_state": ("Jacksonville State", "JVST", "Gamecocks", "Jacksonville", "AL", ["Red", "White"], "flexible"),
    "kennesaw_state": ("Kennesaw State", "KSU", "Owls", "Kennesaw", "GA", ["Black", "Gold"], "standard"),
    "liberty": ("Liberty", "LIB", "Flames", "Lynchburg", "VA", ["Red", "Navy"], "standard"),
    "middle_tennessee": ("Middle Tennessee", "MTSU", "Blue Raiders", "Murfreesboro", "TN", ["Royal Blue", "White"], "standard"),
    "new_mexico_state": ("New Mexico State", "NMSU", "Aggies", "Las Cruces", "NM", ["Crimson", "White"], "flexible"),
    "sam_houston": ("Sam Houston", "SHSU", "Bearkats", "Huntsville", "TX", ["Orange", "White"], "flexible"),
    "western_kentucky": ("Western Kentucky", "WKU", "Hilltoppers", "Bowling Green", "KY", ["Red", "White"], "standard"),
    # MAC
    "akron": ("Akron", "AKR", "Zips", "Akron", "OH", ["Navy", "Gold"], "flexible"),
    "ball_state": ("Ball State", "BALL", "Cardinals", "Muncie", "IN", ["Cardinal", "White"], "standard"),
    "bowling_green": ("Bowling Green", "BGSU", "Falcons", "Bowling Green", "OH", ["Orange", "Brown"], "standard"),
    "central_michigan": ("Central Michigan", "CMICH", "Chippewas", "Mount Pleasant", "MI", ["Maroon", "Gold"], "standard"),
    "eastern_michigan": ("Eastern Michigan", "EMU", "Eagles", "Ypsilanti", "MI", ["Green", "White"], "flexible"),
    "kent_state": ("Kent State", "KENT", "Golden Flashes", "Kent", "OH", ["Navy", "Gold"], "standard"),
    "miami_oh": ("Miami (OH)", "M-OH", "RedHawks", "Oxford", "OH", ["Red", "White"], "above_average"),
    "ohio": ("Ohio", "OHIO", "Bobcats", "Athens", "OH", ["Green", "White"], "standard"),
    # Mountain West and Pac-12 football schools
    "new_mexico": ("New Mexico", "UNM", "Lobos", "Albuquerque", "NM", ["Cherry", "Silver"], "standard"),
    "northern_illinois": ("Northern Illinois", "NIU", "Huskies", "DeKalb", "IL", ["Cardinal", "Black"], "standard"),
    "utah_state": ("Utah State", "USU", "Aggies", "Logan", "UT", ["Navy", "White"], "standard"),
    # Sun Belt
    "app_state": ("App State", "APP", "Mountaineers", "Boone", "NC", ["Black", "Gold"], "standard"),
    "arkansas_state": ("Arkansas State", "ARST", "Red Wolves", "Jonesboro", "AR", ["Scarlet", "Black"], "flexible"),
    "coastal_carolina": ("Coastal Carolina", "CCU", "Chanticleers", "Conway", "SC", ["Teal", "Copper"], "standard"),
    "georgia_southern": ("Georgia Southern", "GASO", "Eagles", "Statesboro", "GA", ["Navy", "White"], "standard"),
    "james_madison": ("James Madison", "JMU", "Dukes", "Harrisonburg", "VA", ["Purple", "Gold"], "standard"),
    "louisiana": ("Louisiana", "ULL", "Ragin' Cajuns", "Lafayette", "LA", ["Vermillion", "White"], "standard"),
    "louisiana_tech": ("Louisiana Tech", "LT", "Bulldogs", "Ruston", "LA", ["Royal Blue", "Red"], "standard"),
    "marshall": ("Marshall", "MRSH", "Thundering Herd", "Huntington", "WV", ["Green", "White"], "standard"),
    "old_dominion": ("Old Dominion", "ODU", "Monarchs", "Norfolk", "VA", ["Navy", "Silver"], "standard"),
    "south_alabama": ("South Alabama", "USA", "Jaguars", "Mobile", "AL", ["Navy", "Red"], "standard"),
    "southern_miss": ("Southern Miss", "USM", "Golden Eagles", "Hattiesburg", "MS", ["Black", "Gold"], "standard"),
    "troy": ("Troy", "TROY", "Trojans", "Troy", "AL", ["Cardinal", "Silver"], "flexible"),
    "ul_monroe": ("UL Monroe", "ULM", "Warhawks", "Monroe", "LA", ["Maroon", "Gold"], "flexible"),
    # Independent
    "uconn": ("UConn", "CONN", "Huskies", "Storrs", "CT", ["Navy", "White"], "above_average"),
    # UAA
    "case_western": ("Case Western", "CWRU", "Spartans", "Cleveland", "OH", ["Blue", "Gray"], "high_academic"),
    "emory": ("Emory", "EMRY", "Eagles", "Atlanta", "GA", ["Navy", "Gold"], "high_academic"),
    # NESCAC
    "amherst": ("Amherst", "AMH", "Mammoths", "Amherst", "MA", ["Purple", "White"], "elite_academic"),
    "bates": ("Bates", "BATES", "Bobcats", "Lewiston", "ME", ["Garnet", "White"], "high_academic"),
    "bowdoin": ("Bowdoin", "BOW", "Polar Bears", "Brunswick", "ME", ["Black", "White"], "elite_academic"),
    "colby": ("Colby", "COLBY", "Mules", "Waterville", "ME", ["Royal Blue", "Gray"], "high_academic"),
    "connecticut_college": ("Connecticut College", "CONNC", "Camels", "New London", "CT", ["Navy", "White"], "high_academic"),
    "hamilton": ("Hamilton", "HAM", "Continentals", "Clinton", "NY", ["Navy", "Sand"], "high_academic"),
    "tufts": ("Tufts", "TUFTS", "Jumbos", "Medford", "MA", ["Navy", "Light Blue"], "high_academic"),
    "wesleyan": ("Wesleyan", "WES", "Cardinals", "Middletown", "CT", ["Cardinal", "Black"], "high_academic"),
    "williams": ("Williams", "WILL", "Ephs", "Williamstown", "MA", ["Purple", "Gold"], "elite_academic"),
    # Small college powers
    "mount_union": ("Mount Union", "MTU", "Purple Raiders", "Alliance", "OH", ["Purple", "White"], "standard"),
    "north_central": ("North Central", "NCC", "Cardinals", "Naperville", "IL", ["Cardinal", "White"], "standard"),
    "mary_hardin_baylor": ("Mary Hardin-Baylor", "UMHB", "Crusaders", "Belton", "TX", ["Purple", "Gold"], "flexible"),
    "wisconsin_whitewater": ("Wisconsin-Whitewater", "UWW", "Warhawks", "Whitewater", "WI", ["Purple", "White"], "flexible"),
    "pittsburg_state": ("Pittsburg State", "PITST", "Gorillas", "Pittsburg", "KS", ["Crimson", "Gold"], "flexible"),
    "valdosta_state": ("Valdosta State", "VSU", "Blazers", "Valdosta", "GA", ["Red", "Black"], "flexible"),
    "minnesota_state": ("Minnesota State", "MNSU", "Mavericks", "Mankato", "MN", ["Purple", "Gold"], "flexible"),
    "loras": ("Loras", "LOR", "Duhawks", "Dubuque", "IA", ["Purple", "Gold"], "standard"),
    "carroll": ("Carroll", "CARR", "Fighting Saints", "Helena", "MT", ["Purple", "Gold"], "standard"),
    "grand_view": ("Grand View", "GV", "Vikings", "Des Moines", "IA", ["Navy", "Gold"], "flexible"),
    # SAA: its 2026 to 2027 members with Hendrix (a founding member that left in 2025)
    # and Colorado College in place of Maryville, by the owner's choice
    "berry": ("Berry", "BERRY", "Vikings", "Mount Berry", "GA", ["Navy", "Gray"], "above_average"),
    "centre": ("Centre", "CENT", "Colonels", "Danville", "KY", ["Old Gold", "White"], "high_academic"),
    "colorado_college": ("Colorado College", "COLC", "Tigers", "Colorado Springs", "CO", ["Black", "Gold"], "high_academic"),
    "millsaps": ("Millsaps", "MILL", "Majors", "Jackson", "MS", ["Purple", "White"], "above_average"),
    "oglethorpe": ("Oglethorpe", "OGLE", "Stormy Petrels", "Atlanta", "GA", ["Black", "Gold"], "above_average"),
    "rhodes": ("Rhodes", "RHO", "Lynx", "Memphis", "TN", ["Cardinal", "Black"], "high_academic"),
    "sewanee": ("Sewanee", "SEW", "Tigers", "Sewanee", "TN", ["Purple", "White"], "high_academic"),
    "southwestern": ("Southwestern", "SWU", "Pirates", "Georgetown", "TX", ["Gold", "Black"], "above_average"),
    "trinity": ("Trinity", "TRIN", "Tigers", "San Antonio", "TX", ["Maroon", "White"], "high_academic"),
    "hendrix": ("Hendrix", "HEN", "Warriors", "Conway", "AR", ["Orange", "Black"], "high_academic"),
    # Liberty League rivals of RPI, for the Northern Shield
    "union": ("Union", "UNION", "Garnet Chargers", "Schenectady", "NY", ["Garnet", "White"], "above_average"),
    "st_lawrence": ("St. Lawrence", "STLAW", "Saints", "Canton", "NY", ["Scarlet", "Brown"], "above_average"),
    # Old Yankee Conference football member, for the new football Yankee Conference
    "william_mary": ("William & Mary", "WM", "Tribe", "Williamsburg", "VA", ["Green", "Gold"], "high_academic"),
    # Owner's additions for the Border Conference and Mountain West
    "chicago_state": ("Chicago State", "CHST", "Cougars", "Chicago", "IL", ["Green", "White"], "flexible"),
    "tarleton_state": ("Tarleton State", "TAR", "Texans", "Stephenville", "TX", ["Purple", "White"], "flexible"),
    # HBCUs
    "spelman": ("Spelman", "SPEL", "Jaguars", "Atlanta", "GA", ["Royal Blue", "White"], "high_academic"),
    "tuskegee": ("Tuskegee", "TUSK", "Golden Tigers", "Tuskegee", "AL", ["Crimson", "Old Gold"], "standard"),
    "alcorn_state": ("Alcorn State", "ALCN", "Braves", "Lorman", "MS", ["Purple", "Gold"], "flexible"),
    "prairie_view_am": ("Prairie View A&M", "PVAMU", "Panthers", "Prairie View", "TX", ["Purple", "Gold"], "flexible"),
    "alabama_am": ("Alabama A&M", "AAMU", "Bulldogs", "Huntsville", "AL", ["Maroon", "White"], "flexible"),
    "nc_at": ("North Carolina A&T", "NCAT", "Aggies", "Greensboro", "NC", ["Royal Blue", "Gold"], "standard"),
    "morgan_state": ("Morgan State", "MORG", "Bears", "Baltimore", "MD", ["Royal Blue", "Orange"], "standard"),
    "norfolk_state": ("Norfolk State", "NORF", "Spartans", "Norfolk", "VA", ["Green", "Gold"], "flexible"),
    "southern": ("Southern", "SU", "Jaguars", "Baton Rouge", "LA", ["Royal Blue", "Gold"], "flexible"),
    "arkansas_pine_bluff": ("Arkansas-Pine Bluff", "UAPB", "Golden Lions", "Pine Bluff", "AR", ["Black", "Gold"], "flexible"),
}

# Display names and tiers for the schools taken from d1_non_football.json.
D1_NAMES = {
    "umass_lowell": ("UMass Lowell", "UML", "standard"), "albany": ("Albany", "UALB", "standard"),
    "stony_brook": ("Stony Brook", "SBU", "above_average"), "binghamton": ("Binghamton", "BING", "above_average"),
    "hartford": ("Hartford", "HART", "standard"), "northeastern": ("Northeastern", "NU", "high_academic"),
    "st_johns": ("St. John's", "SJU", "standard"), "seton_hall": ("Seton Hall", "SHU", "standard"),
    "fordham": ("Fordham", "FOR", "above_average"), "hofstra": ("Hofstra", "HOF", "standard"),
    "fairfield": ("Fairfield", "FAIR", "standard"), "loyola_md": ("Loyola Maryland", "LOYMD", "above_average"),
    "american": ("American", "AU", "above_average"), "manhattan": ("Manhattan", "MAN", "standard"),
    "iona": ("Iona", "IONA", "standard"), "depaul": ("DePaul", "DEP", "standard"),
    "loyola_chicago": ("Loyola Chicago", "LUC", "above_average"), "xavier": ("Xavier", "XAV", "above_average"),
    "detroit_mercy": ("Detroit Mercy", "UDM", "standard"), "cleveland_state": ("Cleveland State", "CLEV", "flexible"),
    "uic": ("UIC", "UIC", "standard"), "milwaukee": ("Milwaukee", "MKE", "flexible"),
    "wright_state": ("Wright State", "WRST", "flexible"), "green_bay": ("Green Bay", "GB", "flexible"),
    "northern_kentucky": ("Northern Kentucky", "NKU", "flexible"), "vcu": ("VCU", "VCU", "standard"),
    "george_mason": ("George Mason", "GMU", "standard"), "saint_louis": ("Saint Louis", "SLU", "above_average"),
    "richmond": ("Richmond", "RICH", "high_academic"), "la_salle": ("La Salle", "LAS", "standard"),
    "charleston": ("Charleston", "COFC", "standard"), "unc_asheville": ("UNC Asheville", "UNCA", "standard"),
    "high_point": ("High Point", "HPU", "standard"), "winthrop": ("Winthrop", "WIN", "flexible"),
    "uncg": ("UNC Greensboro", "UNCG", "flexible"), "valparaiso": ("Valparaiso", "VALP", "standard"),
    "belmont": ("Belmont", "BEL", "standard"), "lipscomb": ("Lipscomb", "LIP", "standard"),
    "evansville": ("Evansville", "EVAN", "standard"), "murray_state": ("Murray State", "MUR", "flexible"),
    "oral_roberts": ("Oral Roberts", "ORU", "flexible"), "ut_arlington": ("UT Arlington", "UTA", "flexible"),
    "grand_canyon": ("Grand Canyon", "GCU", "flexible"), "seattle": ("Seattle U", "SEA", "standard"),
    "utah_valley": ("Utah Valley", "UVU", "flexible"), "idaho_state": ("Idaho State", "IDST", "flexible"),
    "northern_arizona": ("Northern Arizona", "NAU", "flexible"), "north_dakota": ("North Dakota", "UND", "standard"),
    "pepperdine": ("Pepperdine", "PEPP", "above_average"), "uci": ("UC Irvine", "UCI", "above_average"),
    "ucsb": ("UC Santa Barbara", "UCSB", "above_average"), "csuf": ("Cal State Fullerton", "CSUF", "flexible"),
    "long_beach_state": ("Long Beach State", "LBSU", "standard"), "uc_riverside": ("UC Riverside", "UCR", "standard"),
}
COLOR_FIX = {"Cardinal Red": "Cardinal", "Fire Engine Red": "Red"}

# ── The alignment ───────────────────────────────────────────────────────────
ALIGNMENT = {
    "ACC": ["Alabama State", "Cincinnati", "Duke", "Georgia Tech", "Kentucky", "Louisville", "Maryland",
           "Miami", "NC State", "Norfolk State", "North Carolina", "South Carolina State", "Virginia",
           "Virginia Tech", "Wake Forest", "West Virginia"],
    "SEC": ["Alabama", "Arkansas", "Auburn", "Clemson", "Florida", "Florida A&M", "Florida State", "Georgia",
           "Grambling", "Jackson State", "Mississippi State", "Oklahoma", "Ole Miss", "South Carolina",
           "Tennessee", "Texas", "Texas A&M", "Vanderbilt"],
    "Big 12": ["Alcorn State", "Arizona", "Baylor", "Colorado", "Houston", "Iowa State", "Kansas State",
              "Prairie View A&M", "SMU", "TCU", "Texas Tech", "Utah"],
    "Big Ten": ["Illinois", "Indiana", "Iowa", "Kansas", "Michigan", "Michigan State", "Minnesota",
               "Missouri", "Nebraska", "Northwestern", "Ohio State", "Oregon", "Penn State", "Purdue",
               "UCLA", "USC", "Washington", "Wisconsin"],
    "Big East": ["Butler", "Creighton", "DePaul", "Georgetown", "Marquette", "Providence", "Seton Hall",
                "St. John's", "Villanova", "Xavier"],
    "Pac-16": ["Air Force", "Arizona State", "BYU", "Boise State", "California", "Colorado State",
              "Fresno State", "Gonzaga", "LSU", "Memphis", "North Carolina A&T", "Oklahoma State",
              "San Diego State", "Stanford", "Texas Southern", "Texas State"],
    "American": ["Alabama A&M", "Charlotte", "East Carolina", "Florida Atlantic", "North Texas",
                "Tennessee State", "Tulsa", "UAB", "UCF", "USF", "UTSA"],
    "Sun Belt": ["App State", "Arkansas State", "Coastal Carolina", "Georgia Southern", "Georgia State",
                "James Madison", "Louisiana", "Louisiana Tech", "South Alabama", "Southern Miss", "Troy",
                "UL Monroe"],
    "Conference USA": ["Delaware", "FIU", "Jacksonville State", "Kennesaw State", "Liberty", "Marshall",
                      "Middle Tennessee", "Missouri State", "Old Dominion", "Western Kentucky"],
    "MAC": ["Akron", "Ball State", "Bowling Green", "Buffalo", "Central Michigan", "Eastern Michigan",
           "Kent State", "Miami (OH)", "Northern Illinois", "Ohio", "Toledo", "UMass", "Western Michigan"],
    "Mountain West": ["Colorado Mines", "Hawaii", "Idaho", "Nevada", "New Mexico", "North Dakota State",
                     "Oregon State", "Rice", "San Jose State", "Tarleton State", "Tulane", "UNLV",
                     "Utah State", "Washington State", "Wyoming"],
    "Border Conference": ["Chicago State", "East Texas A&M", "Grand Canyon", "Mary Hardin-Baylor",
                         "New Mexico State", "Oral Roberts", "Sam Houston", "UALR", "UT Arlington", "UTEP"],
    "Moonshine League": ["Carroll", "Denver", "Idaho State", "Montana", "Montana State", "Northern Arizona",
                        "Northern Colorado", "Utah Valley", "Weber State"],
    "West Coast Conference": ["Loyola Marymount", "Pacific", "Pepperdine", "Portland", "Saint Mary's",
                             "San Diego", "San Francisco", "Santa Clara", "Seattle U"],
    "Pacific Rim": ["Alaska Anchorage", "Cal Poly", "Cal State Fullerton", "Linfield", "Long Beach State",
                   "Portland State", "Sacramento State", "Southern Oregon", "UC Davis", "UC Irvine",
                   "UC Riverside", "UC Santa Barbara", "Western Washington"],
    "Heritage League": ["Arkansas-Pine Bluff", "Bethune-Cookman", "Delaware State", "Hampton",
                       "Kentucky State", "Mississippi Valley State", "Morgan State",
                       "North Carolina Central", "Southern", "Tuskegee"],
    "Ivy League": ["Brown", "Columbia", "Cornell", "Dartmouth", "Harvard", "Howard", "Penn", "Princeton",
                  "Spelman", "Yale"],
    "Patriot League": ["American", "BU", "Colgate", "Fairfield", "Fordham", "Hofstra", "Holy Cross",
                      "Lafayette", "Lehigh", "Loyola Maryland"],
    "Galactic League": ["Davidson", "Dayton", "Duquesne", "George Mason", "Iona", "La Salle",
                       "Loyola Chicago", "Manhattan", "Quinnipiac", "Rhode Island", "Richmond",
                       "Saint Louis", "VCU"],
    "Southern Sun Conference": ["Belmont", "Charleston", "Florida Gulf Coast", "High Point", "Lipscomb",
                               "North Florida", "UNC Asheville", "UNC Greensboro", "Valdosta State",
                               "Winthrop"],
    "Midwest States": ["Bradley", "Drake", "Evansville", "Illinois State", "Indiana State", "Murray State",
                      "Northern Iowa", "Southern Illinois", "Valparaiso", "Wichita State"],
    "Plains Athletic Conference": ["Minnesota State", "Nebraska Omaha", "North Dakota",
                                  "Northwest Missouri State", "Pittsburg State", "South Dakota",
                                  "South Dakota State", "St. Thomas", "Western Illinois"],
    "Prairie Athletic Union": ["Grand View", "Greenville", "Grinnell", "Lake Forest", "Lawrence", "Loras",
                              "Monmouth", "Mount Union", "North Central", "Oberlin", "Wisconsin-River Falls",
                              "Wisconsin-Whitewater"],
    "UAA": ["Brandeis", "Carnegie Mellon", "Case Western", "Chicago", "Emory", "Johns Hopkins", "NYU",
           "Rochester", "Wash U"],
    "NESCAC": ["Amherst", "Bates", "Bowdoin", "Colby", "Connecticut College", "Hamilton", "Middlebury",
              "Tufts", "Wesleyan", "Williams"],
    "SAA": ["Berry", "Centre", "Colorado College", "Hendrix", "Millsaps", "Oglethorpe", "Rhodes", "Sewanee",
           "Southwestern", "Trinity"],
    "Northern Shield": ["Coast Guard", "Haverford", "Ithaca", "Oswego State", "RPI", "SUNY Plattsburgh",
                       "St. Lawrence", "Swarthmore", "Union"],
    "America East": ["Albany", "Binghamton", "Hartford", "Maine", "NJIT", "New Hampshire", "Northeastern",
                    "Stony Brook", "UMBC", "UMass Lowell", "Vermont"],
    "Yankee Conference": ["Army", "Boston College", "Navy", "Notre Dame", "Pittsburgh", "Rutgers",
                         "Syracuse", "Temple", "UConn", "William & Mary"],
    "Horizon League": ["Cleveland State", "Detroit Mercy", "Ferris State", "Grand Valley State", "Green Bay",
                      "Milwaukee", "Northern Kentucky", "UIC", "Wright State"],
}

TIER_ACADEMICS = {  # (median GPA, median VAT) centers, from the existing files
    "elite_academic": (3.85, 1460), "high_academic": (3.65, 1380), "above_average": (3.40, 1240),
    "standard": (3.10, 1080), "flexible": (2.85, 950),
}
IDENTITY_CHOICES = {
    "style": (["balanced", "conservative", "aggressive"], [80, 59, 65]),
    "philosophy": (["kick_heavy", "ground_and_pound", "hybrid", "lateral_heavy"], [46, 44, 62, 50]),
    "tempo": (["fast", "slow", "variable"], [66, 46, 88]),
    "two_way_emphasis": (["medium", "low", "high"], [60, 53, 58]),
}


def _rng(school_id: str) -> random.Random:
    return random.Random(zlib.crc32(school_id.encode()) ^ 2026)


def new_school_records() -> list:
    """Every new program as a generate_roster school dict."""
    d1 = {s["school_id"]: s for s in json.loads(D1_LIST.read_text())["schools"]}
    out = []
    for sid, (name, abbr, tier) in D1_NAMES.items():
        s = dict(d1[sid])
        s.update(school_name=name, abbreviation=abbr, academic_tier=tier,
                 colors=[COLOR_FIX.get(c, c) for c in s["colors"]])
        out.append(s)
    for sid, (name, abbr, mascot, city, state, colors, tier) in NEW.items():
        rng = _rng(sid)
        identity = {k: rng.choices(v, weights=w)[0] for k, (v, w) in IDENTITY_CHOICES.items()}
        out.append(dict(school_id=sid, school_name=name, abbreviation=abbr, mascot=mascot, city=city,
                        state=state, colors=colors, identity=identity, academic_tier=tier))
    return out


def build_team_file(school: dict) -> dict:
    """A team file in the current format: roster from the roster script,
    staff from the coaching module, academics from the tier."""
    from scripts.generate_rosters import generate_roster
    from engine.coaching import generate_coaching_staff
    sid = school["school_id"]
    rng = _rng(sid)
    random.seed(zlib.crc32(sid.encode()))
    data = generate_roster(school)
    ti = data["team_info"]
    gpa, vat = TIER_ACADEMICS[school["academic_tier"]]
    ti["academic_tier"] = school["academic_tier"]
    ti["median_gpa"] = round(gpa + rng.uniform(-0.08, 0.08), 2)
    ti["median_vat"] = int(round(vat + rng.uniform(-40, 40), -1))
    data["rating_scale"] = "current"
    stats = data["team_stats"]
    quality = (stats["avg_speed"] + stats["avg_stamina"] + stats["kicking_strength"]
               + stats["lateral_proficiency"] + stats["defensive_strength"]) / 5
    prestige = max(15, min(95, int(quality * 1.4 + 10)))
    staff = generate_coaching_staff(team_name=ti["school_name"], prestige=prestige, year=2026, rng=rng)
    hc = staff.get("head_coach")
    if hc:
        # The card's tactics are tied to its coach id, so the file's coaching
        # block takes the card's name rather than the other way round.
        data.setdefault("coaching", {}).update(head_coach=f"{hc.first_name} {hc.last_name}",
                                               head_coach_gender=hc.gender)
    data["coaching_staff"] = {role: card.to_dict() for role, card in staff.items()}
    return data


def current_files() -> dict:
    """school name -> path for every team file."""
    out = {}
    for path in sorted(TEAMS.glob("*.json")):
        ti = json.loads(path.read_text())["team_info"]
        out[ti.get("school_name") or ti.get("school")] = path
    return out


def check(files: dict) -> list:
    problems = []
    seen = Counter(t for members in ALIGNMENT.values() for t in members)
    problems += [f"{t} is in {n} conferences" for t, n in seen.items() if n > 1]
    problems += [f"{t} has no team file" for t in seen if t not in files]
    problems += [f"{t} is in no conference" for t in files if t not in seen]
    problems += [f"{c} has {len(m)} programs" for c, m in ALIGNMENT.items() if not 8 <= len(m) <= 20]
    return problems


def write_directory(files: dict):
    conf_json, lines = {}, []
    total = sum(len(m) for m in ALIGNMENT.values())
    lines += ["=" * 70, "COLLEGIATE VIPERBALL LEAGUE (CVL)",
              f"Conference Directory: {total} Teams, {len(ALIGNMENT)} Conferences", "=" * 70, ""]
    for conf in sorted(ALIGNMENT):
        members = []
        lines += ["-" * 70, f"{conf.upper()} ({len(ALIGNMENT[conf])} teams)", "-" * 70]
        for i, name in enumerate(sorted(ALIGNMENT[conf]), 1):
            ti = json.loads(files[name].read_text())["team_info"]
            members.append({"id": files[name].stem, "name": name})
            lines.append(f"   {i:>2}. {name} ({ti['abbreviation']}), {ti['mascot']}, {ti['city']}, {ti['state']}")
        conf_json[conf] = members
        lines.append("")
    (ROOT / "data" / "conferences.json").write_text(json.dumps(conf_json, indent=2) + "\n")
    (ROOT / "data" / "cvl_conference_directory.txt").write_text("\n".join(lines))


def fix_rivalry_types(lookup: dict) -> int:
    """Protected rivalries stay; their type follows the new conferences."""
    path = ROOT / "data" / "rivalries.json"
    text = path.read_text()
    data = json.loads(text)
    flipped = 0
    for entry in data["protected_rivalries"]:
        same = lookup.get(entry["team_a"]) == lookup.get(entry["team_b"])
        want = "conference" if same else "non_conference"
        if entry.get("type") != want:
            old = json.dumps(entry)
            entry["type"] = want
            text = text.replace(old.replace('", "', '", "'), json.dumps(entry), 1)
            flipped += 1
    path.write_text(text if json.loads(text) == data else json.dumps(data, indent=2) + "\n")
    return flipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    schools = new_school_records()
    files = current_files()
    to_make = [s for s in schools if s["school_name"] not in files]
    print(f"{len(files)} team files; {len(to_make)} new programs to create")
    if args.check:
        planned = dict(files)
        planned.update({s["school_name"]: TEAMS / f"{s['school_id']}.json" for s in to_make})
        for p in check(planned):
            print("  ", p)
        return

    for school in to_make:
        data = build_team_file(school)
        path = TEAMS / f"{school['school_id']}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    files = current_files()
    problems = check(files)
    if problems:
        print("\n".join(problems))
        sys.exit(1)

    lookup = {t: c for c, members in ALIGNMENT.items() for t in members}
    moved = 0
    for name, path in files.items():
        text = path.read_text()
        current = json.loads(text)["team_info"].get("conference")
        if current != lookup[name]:
            # Change only the conference line so the rest of the file stays byte for byte.
            old_line = f'"conference": {json.dumps(current)}'
            assert text.count(old_line) >= 1, path
            text = text.replace(old_line, f'"conference": {json.dumps(lookup[name])}', 1)
            assert json.loads(text)["team_info"]["conference"] == lookup[name], path
            path.write_text(text)
            moved += 1
    write_directory(files)
    flipped = fix_rivalry_types(lookup)
    print(f"{flipped} protected rivalries changed between conference and non conference")
    print(f"{len(files)} programs in {len(ALIGNMENT)} conferences; {moved} conference fields changed")


if __name__ == "__main__":
    main()
