"""The tape carries faces for the players on the field and the head coaches."""
from engine import ViperballEngine, load_team_from_json
from stats_site import game_tape


def _game():
    home = load_team_from_json("data/teams/indiana.json")
    away = load_team_from_json("data/teams/alabama.json")
    fr = ViperballEngine(home, away, seed=7).simulate_game()
    game = {"home_team": "Indiana", "away_team": "Alabama",
            "home_score": fr["final_score"]["home"]["score"], "away_score": fr["final_score"]["away"]["score"]}
    faces = {"home": {p.name: f"/f/{i}.png" for i, p in enumerate(home.players)},
             "away": {p.name: f"/g/{i}.png" for i, p in enumerate(away.players)}}
    return fr, game, faces


def test_tape_faces_and_coaches():
    fr, game, faces = _game()
    coaches = {"home": {"name": "Diana Reynolds", "face": "/c.png"}}
    tp = game_tape.build(fr, game, faces=faces, coaches=coaches)
    assert tp["coaches"] == coaches
    on_field = set()
    for p in tp["plays"]:
        on_field.update(s.split(" ", 1)[1] for s in p["off"] + p["def"] if " " in s)
        on_field.update(p["who"])
        assert len(p["who"]) <= 2
    named = set(tp["faces"]["home"]) | set(tp["faces"]["away"])
    assert named and named <= on_field


def test_tape_without_faces_still_builds():
    fr, game, _ = _game()
    tp = game_tape.build(fr, game)
    assert tp["faces"] == {"home": {}, "away": {}}
    assert tp["plays"]
