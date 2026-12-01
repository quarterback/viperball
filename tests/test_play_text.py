"""One play sentence builder: the game page, the live replay and the player
page read the same headline and sentence for the same play, from the full
play by play or from the compact tape every game keeps."""
import re

import pytest

from engine import ViperballEngine, load_team_from_json
from engine.play_log import encode_tape, tape_plays, trim
from stats_site import game_day, game_tape, play_text

PAIRS = [("indiana", "alabama"), ("ohio_state", "michigan"), ("oregon", "texas"),
         ("georgia", "lsu"), ("air_force", "arizona"), ("alabama_state", "alaska_anchorage")]

# What each case looks for: (name, test on a raw play).
CASES = {
    "run": lambda p: p["play_type"] == "run" and p["result"] in ("gain", "first_down"),
    "kick pass": lambda p: p["play_type"] == "kick_pass" and p["result"] in ("gain", "first_down")
    and p.get("kick_pass_subfamily") != "kick_lateral" and "SACKED" not in p["description"],
    "lateral chain": lambda p: p["play_type"] == "lateral_chain" and p["result"] in ("gain", "first_down"),
    "field goal": lambda p: p["play_type"] == "place_kick" and p["result"] == "successful_kick",
    "snap kick": lambda p: p["play_type"] == "drop_kick" and p["result"] == "successful_kick",
    "punt": lambda p: p["play_type"] == "punt",
    "penalty": lambda p: p["play_type"] == "penalty",
    "interception": lambda p: p["result"] in ("kick_pass_intercepted", "lateral_intercepted"),
    "discount": lambda p: p["result"] == "int_return_td",
    "fumble": lambda p: p["result"] == "fumble",
    "turnover on downs": lambda p: p["result"] == "turnover_on_downs",
}


@pytest.fixture(scope="module")
def games():
    out, found = [], set()
    seed = 11
    for _ in range(6):
        for h, a in PAIRS:
            home = load_team_from_json(f"data/teams/{h}.json")
            away = load_team_from_json(f"data/teams/{a}.json")
            fr = ViperballEngine(home, away, seed=seed).simulate_game()
            seed += 1
            game = {"home_team": home.name, "away_team": away.name,
                    "home_score": fr["final_score"]["home"]["score"],
                    "away_score": fr["final_score"]["away"]["score"]}
            out.append((fr, game))
            for name, test in CASES.items():
                if any(test(p) for p in fr["play_by_play"]):
                    found.add(name)
            if found == set(CASES):
                return out
    return out


def _views(fr, game):
    names = {"home": game["home_team"], "away": game["away_team"]}
    page = game_tape.build(fr, game)["plays"]
    live = game_day.live_payload(fr, game["home_team"], game["away_team"])["plays"]
    return names, page, live


def test_every_case_is_covered(games):
    found = {name for fr, _ in games for name, test in CASES.items() if any(test(p) for p in fr["play_by_play"])}
    assert found == set(CASES)


@pytest.mark.parametrize("case", list(CASES))
def test_same_words_on_both_pages(games, case):
    seen = 0
    for fr, game in games:
        names, page, live = _views(fr, game)
        assert len(page) == len(live) == len(fr["play_by_play"])
        for i, p in enumerate(fr["play_by_play"]):
            if not CASES[case](p):
                continue
            seen += 1
            assert page[i]["head"] == live[i]["head"]
            assert page[i]["text"] == live[i]["call"]
            assert page[i]["meta"] == live[i]["det"]
            # The player page reads the play on its own: same headline, full names.
            head, text = play_text.one(p, names)
            assert head == page[i]["head"]
            assert not re.search(r"\b[A-Z]{2}\d+\b", text), text
    assert seen


def test_wording(games):
    by_case = {}
    for fr, game in games:
        names, page, _ = _views(fr, game)
        for i, p in enumerate(fr["play_by_play"]):
            for case, test in CASES.items():
                if test(p):
                    by_case.setdefault(case, []).append((p, page[i]))
    for p, o in by_case["field goal"]:
        assert re.search(r"puts the \d+ yard field goal through\.$", o["text"]), o["text"]
        assert o["head"].startswith("Field goal, ")
    for p, o in by_case["snap kick"]:
        assert "snap kick through." in o["text"] and o["head"].startswith("Snap kick, ")
    for p, o in by_case.get("discount", []):
        assert o["head"].startswith("Discount, ") and o["text"].endswith("for a discount.")
    for p, o in by_case["turnover on downs"]:
        assert o["head"] == "Turnover on downs" and "takes over on downs." in o["text"]
    for p, o in by_case["penalty"]:
        assert o["text"].startswith("Flag on ") and o["head"].startswith("Flag on the ")
    for p, o in by_case["interception"]:
        assert "picks" in o["text"]
    for p, o in by_case["lateral chain"]:
        assert "starts a lateral chain" in o["text"]
    for p, o in by_case["fumble"]:
        assert "fumble" in o["text"] or "comes loose" in o["text"]


def test_plain_sentences(games):
    for fr, game in games:
        _, page, _ = _views(fr, game)
        for o in page:
            t = o["text"]
            # A position tag only ever comes before a surname, never alone.
            assert not re.search(r"\b[A-Z]{2}\d+\b(?! [A-Z])", t), t
            assert "—" not in t and "→" not in t and " - " not in t, t
            for code in ("HEAVY", "SPREAD", "TIGHT", "TOUCHDOWN", "FUMBLE", "PENALTY", "INTERCEPTED"):
                assert code not in t, t
            # AP numbers: one through nine spelled out.
            assert not re.search(r"\bfor [1-9] yards?\b|\bgoes [1-9] yards?\b", t), t


def test_full_name_then_tag_and_surname(games):
    fr, game = games[0]
    _, page, _ = _views(fr, game)
    texts = " ".join(o["text"] for o in page)
    label = next(x for p in fr["play_by_play"] for x in p.get("players") or [] if " " in x)
    tag, name = label.split(" ", 1)
    first = texts.find(name)
    later = texts.find(f"{tag} {name.split()[-1]}")
    assert first >= 0 and (later < 0 or first < later)


def test_tape_reads_the_same_as_the_full_log(games):
    for fr, game in games:
        t = trim(fr)
        assert t["trimmed"] and t["tape"]
        full = game_tape.build(fr, game)
        short = game_tape.build(t, game)
        assert full["full"] and short["full"]
        assert full["detail"] and not short["detail"]
        assert full["plays"] == short["plays"]
        assert game_day.live_payload(fr, "H", "A") == game_day.live_payload(t, "H", "A")


def test_tape_is_small(games):
    import base64
    sizes = [len(base64.b64decode(encode_tape(fr["play_by_play"]))) for fr, _ in games]
    assert max(sizes) < 12_000, sizes


def test_old_results_without_a_tape_fall_back(games):
    fr, game = games[0]
    old = {k: v for k, v in trim(fr).items() if k != "tape"}
    assert not game_day.has_play_by_play(old)
    tp = game_tape.build(old, game)
    assert tp and not tp["full"] and tp["plays"] == []
    assert tp["line"]  # the line score still reads from the short log
    assert game_day.live_payload(old, "H", "A")["plays"] == []
    assert tape_plays("not a tape") == [] and tape_plays(None) == []
