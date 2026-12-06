"""Persistent overseas feeder cohorts alongside the domestic HS competition.

These are tracked prospects from overseas youth football, not invented US
high-school competition records. The same player generator/talent ladder
and age development apply. IDs identify their graduating cohort, not a school.
"""
from copy import deepcopy
import random

from scripts.feeder_markets import FEEDER_MARKETS, FEEDER_WEIGHTS, COUNTRY_BY_CODE

INTERNATIONAL_SHARE = .40
GRADES = ("9th", "10th", "11th", "12th")
PREFIX = "INTL-"


def is_international(recruit):
    return recruit.recruit_id.startswith(PREFIX)


def cohort_year(league_year, grade):
    return league_year + 1 + (3 - GRADES.index(grade))


def validate_prospect(prospect, league_year, grade):
    r = prospect.recruit
    prefix = f"{PREFIX}{cohort_year(league_year, grade)}-"
    code = r.hometown.rsplit(",", 1)[-1].strip()
    if (prospect.grade != grade or not r.recruit_id.startswith(prefix)
            or r.region not in FEEDER_MARKETS
            or code not in {m[0] for m in FEEDER_MARKETS[r.region]}
            or code not in COUNTRY_BY_CODE):
        raise ValueError("International prospect has inconsistent cohort or geography")


def overseas_rows(league_year, grade, domestic_count, previous, share, mix=None):
    """Overseas prospects for one grade. A new cohort is drawn only when no
    earlier one exists; `mix` (engine/nationality_mix.py) sets how many come
    from each country, and when it is given its overseas share wins."""
    from engine.recruiting import (
        HSProspect, generate_single_recruit, _apply_hs_development,
        _apply_scouting_noise,
    )
    if not 0 <= share < 1:
        raise ValueError("International share must be between zero and one")
    idx = GRADES.index(grade)
    graduating = cohort_year(league_year, grade)
    rng = random.Random(f"intl-feeder:{graduating}:{grade}")
    old_grade = GRADES[idx - 1] if idx else None
    returning = []
    if previous is not None and old_grade:
        for p in previous.classes.get(old_grade, []):
            if not is_international(p.recruit):
                continue
            q = deepcopy(p)
            q.grade = grade
            dev_rng = random.Random(f"intl-development:{league_year}:{q.recruit.recruit_id}")
            q.development_notes.extend(_apply_hs_development(q, dev_rng))
            q.scouted_stars = _apply_scouting_noise(q.recruit.stars, grade, dev_rng)
            q.recruit.scout_level = "none"
            q.recruit.scouted_attrs = {}
            returning.append(q)
    if returning:
        # Do not redraw or resize an existing cohort as teams enter/exit.
        return returning, []
    from engine.nationality_mix import allot, country_weights, default_mix, overseas_share, with_share
    mix = mix or with_share(default_mix(), share)
    share = overseas_share(mix)
    if not 0 <= share < 1:
        raise ValueError("International share must be between zero and one")
    count = round(domestic_count * share / (1 - share))
    new = []
    # Largest remainder quotas give small nations a stable share without
    # drawing a different country each time the board is opened.
    amounts = allot(count, country_weights(mix))
    slots = [key for key in sorted(amounts) for _ in range(amounts[key])]
    rng.shuffle(slots)
    for i, (region, code) in enumerate(slots):
        rid = f"{PREFIX}{graduating}-{i:05d}"
        r = generate_single_recruit(rid, region=region, rng=rng, hs_year_gap=3-idx)
        _place(r, region, code)
        new.append(HSProspect(recruit=r, grade=grade,
                             scouted_stars=_apply_scouting_noise(r.stars, grade, rng)))
    return new, new


def _place(recruit, region, code):
    """Put a generated prospect in a town of the country her slot is for.
    The town draw has its own seed, so it never moves the class's ratings."""
    if recruit.hometown.rsplit(",", 1)[-1].strip() == code:
        return
    cities = next(m[3] for m in FEEDER_MARKETS[region] if m[0] == code)
    city = random.Random(f"intl-home:{recruit.recruit_id}").choice(cities)
    recruit.hometown = f"{city}, {code}"
    recruit.high_school = f"{city} youth football"
