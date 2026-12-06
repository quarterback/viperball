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


def overseas_rows(league_year, grade, domestic_count, previous, share):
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
    count = round(domestic_count * share / (1 - share))
    new = []
    markets = tuple(FEEDER_WEIGHTS)
    # Largest remainder quotas give small markets a stable share without
    # drawing a different country each time the board is opened.
    quotas = [count * FEEDER_WEIGHTS[k] / sum(FEEDER_WEIGHTS.values()) for k in markets]
    amounts = [int(q) for q in quotas]
    order = sorted(range(len(markets)), key=lambda i: (-(quotas[i] - amounts[i]), i))
    for i in order[:count - sum(amounts)]:
        amounts[i] += 1
    regions = [k for k, n in zip(markets, amounts) for _ in range(n)]
    rng.shuffle(regions)
    for i, region in enumerate(regions):
        rid = f"{PREFIX}{graduating}-{i:05d}"
        r = generate_single_recruit(rid, region=region, rng=rng, hs_year_gap=3-idx)
        new.append(HSProspect(recruit=r, grade=grade,
                             scouted_stars=_apply_scouting_noise(r.stars, grade, rng)))
    return new, new
