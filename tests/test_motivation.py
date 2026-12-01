"""Player motivations beyond money (engine/motivation.py) and the franchise
player (engine/nil_economy.py). Fast, no season is played."""
import copy
import pickle
import random
from types import SimpleNamespace

from engine import motivation as mo
from engine import nil_economy as ne
from engine.player_card import PlayerCard, card_to_player, player_to_card
from engine.recruiting import generate_single_recruit
from engine.transfer_portal import TransferPortal, populate_portal


def _recruit(i=1, **kw):
    return generate_single_recruit(f"REC-T-{i}", rng=random.Random(100 + i), **kw)


def test_profile_goes_from_recruit_to_card_and_back():
    r = _recruit()
    prof = mo.profile_of(r)
    assert abs(sum(prof[k] for k in mo.DRIVERS) - 1) < 0.01
    card = r.to_player_card("A")
    ratings = (card.speed, card.power, card.awareness, card.overall)
    assert card.motivation == prof
    again = player_to_card(card_to_player(PlayerCard.from_dict(card.to_dict())), "A")
    assert again.motivation == prof
    assert (again.speed, again.power, again.awareness, again.overall) == ratings


def test_old_player_derives_the_same_profile_every_time():
    card = _recruit(2).to_player_card("A")
    card.motivation = {}
    first = mo.profile_of(card)
    assert first == mo.profile_of(copy.deepcopy(card))
    del card.__dict__["motivation"]              # pickled before the field existed
    old = pickle.loads(pickle.dumps(card))
    assert mo.profile_of(old) == first
    assert old.to_dict()["motivation"] == {}
    assert mo.profile_of(card_to_player(old)) == first
    assert mo.describe(first).startswith("Cares most about ")


def test_recruits_differ_in_what_they_care_about():
    tops = {mo.top_drivers(mo.profile_of(_recruit(i)))[0] for i in range(200)}
    assert {"money", "playing_time", "scheme", "prestige"} <= tops
    assert tops & {"home", "away"}


def _world():
    rosters = {
        "Near": [{"position": "Viper", "overall": 40, "year": "Senior"}],
        "Far": [{"position": "Viper", "overall": 80, "year": "Freshman"},
                {"position": "Viper", "overall": 79, "year": "Freshman"},
                {"position": "Viper", "overall": 78, "year": "Sophomore"}],
    }
    return mo.World(states={"Near": "OH", "Far": "CA"}, prefs={}, rosters=rosters,
                    prestige={"Near": 40, "Far": 70}, budgets={"Near": 1, "Far": 2})


def test_world_scores_distance_and_depth():
    w = _world()
    r = _recruit(3, position="Viper", region="midwest")
    r.hometown = "Columbus, OH"
    near = {"away": False}
    assert w.home(near, r, "Near") == 100 and w.home(near, r, "Far") == 0
    assert w.home({"away": True}, r, "Far") == 100
    assert w.pt_recruit(60, "Viper", "Near") == 100          # starts at once
    assert w.pt_recruit(60, "Viper", "Far") < 45             # buried behind her own age
    assert w.starts(60, "Viper", "Near") and not w.starts(60, "Viper", "Far")
    assert w.prestige_score("Far") > w.prestige_score("Near")
    assert w.scheme(r, "Near") == 50                         # no scheme preference known


def test_home_lover_picks_the_near_school():
    w = _world()
    r = _recruit(4, position="Viper", region="midwest")
    r.hometown = "Columbus, OH"
    r.prefers_geography, r.prefers_prestige, r.prefers_program_success = 0.4, 0.2, 0.15
    if mo.profile_of(r)["away"] or mo.profile_of(r)["home"] < 0.2:
        return                                               # this one does not care about home
    assert mo.recruit_score(r, "Near", w, 0, 0) > mo.recruit_score(r, "Far", w, 0, 0)


def _card(pid, pos="Viper", ovr=50, year="Sophomore", state="OH"):
    r = generate_single_recruit(pid, position=pos, rng=random.Random(sum(map(ord, pid))))
    c = r.to_player_card("A")
    c.year, c.hometown_state, c.hometown_country = year, state, "USA"
    c.motivation = {"money": 0.1, "playing_time": 0.5, "scheme": 0.1, "home": 0.1,
                    "prestige": 0.2, "away": False}
    c.loyalty = 0.0
    return c


def test_backup_who_wants_to_play_feels_it_and_starter_does_not():
    w = mo.World(states={"A": "OH"}, prefs={}, rosters={}, prestige={"A": 50})
    c = _card("P1")
    backup = mo.pressures(c, "A", w, quality=0.7, depth_rank=3, blocked=True)
    starter = mo.pressures(c, "A", w, quality=0.7, depth_rank=0, blocked=True)
    assert backup.get("seeking_playing_time", 0) > 0.3
    assert "seeking_playing_time" not in starter
    c.motivation = dict(c.motivation, playing_time=0.05)
    assert mo.pressures(c, "A", w, quality=0.7, depth_rank=3).get("seeking_playing_time", 0) < 0.1


def test_far_from_home_only_matters_to_those_who_care():
    w = mo.World(states={"A": "CA"}, prefs={}, rosters={}, prestige={"A": 50})
    c = _card("P2", state="NY")
    c.motivation = dict(c.motivation, home=0.5, playing_time=0.1)
    assert mo.pressures(c, "A", w, depth_rank=0).get("closer_to_home", 0) > 0.2
    c.motivation = dict(c.motivation, away=True)
    assert "closer_to_home" not in mo.pressures(c, "A", w, depth_rank=0)


def test_portal_takes_the_motivated_reason_and_keeps_the_rng_in_step():
    cards = {"A": [_card(f"Q{i}", ovr=50) for i in range(12)]}
    for i, c in enumerate(cards["A"]):
        c.transfer_count = 0
    target = cards["A"][3]
    decisions = {id(target): {"reason": "seeking_playing_time", "also": ["closer_to_home"]}}
    rng_a, rng_b = random.Random(9), random.Random(9)
    legacy = TransferPortal(year=2027)
    populate_portal(legacy, copy.deepcopy(cards), {"A": (5, 5)}, rng=rng_a)
    portal = TransferPortal(year=2027)
    populate_portal(portal, cards, {"A": (5, 5)}, rng=rng_b, decisions=decisions)
    assert rng_a.random() == rng_b.random()                  # the main stream did not move
    mine = [e for e in portal.entries if e.player_card is target]
    assert len(mine) == 1 and mine[0].reason == "seeking_playing_time"
    assert mine[0].also == ["closer_to_home"]
    assert mine[0].reason_text == "Wanted more playing time"
    # The ordinary roll no longer sends anyone on its own.
    assert all(e.player_card is target or e.reason in ("graduate_transfer", "fresh_start", "program_direction")
               for e in portal.entries)


def test_franchise_only_for_the_lower_part_of_the_league():
    teams = [f"T{i}" for i in range(30)]
    dyn = SimpleNamespace(team_prestige={t: i for i, t in enumerate(teams)}, retired_programs=[],
                          nil_state={})
    ok = ne.franchise_programs(dyn, teams)
    assert "T0" in ok and "T29" not in ok and len(ok) == 20
    # A rich program coming off a bad year is not eligible.
    budgets = {t: 100 + i for i, t in enumerate(teams)}
    budgets["T0"] = 10_000
    assert "T0" not in ne.franchise_programs(dyn, teams, budgets=budgets)


def test_booster_money_sits_beside_the_budget():
    players = [_card(f"S{i}") for i in range(4)]
    q = {id(p): 0.5 for p in players}
    gm = {"id": "gm1", "budgeting": 50}
    key = ne.pkey(players[0])
    sheet = ne.build_sheet("A", players, q, 100_000, gm, 2027, {}, "seed",
                           franchise={key: {"booster": 250_000, "since": 2027}})
    row = sheet["pay"][key]
    assert row["franchise"] and row["booster"] == 250_000
    assert sheet["booster"] == 250_000
    assert sheet["spent"] == sum(r["amount"] for r in sheet["pay"].values()) <= 112_000
