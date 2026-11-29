"""Banner prompts ask for no lettering and vary their look."""
from engine import banner_generator as b


def test_every_prompt_asks_for_no_text():
    for i in range(50):
        assert "no text" in b.build_banner_prompt(i)
    assert "no text" in b.build_team_prompt("Indiana", "crimson and cream")


def test_prompts_vary():
    stadiums = {next(s for s in b.STADIUM_TYPES if s in b.build_banner_prompt(i)) for i in range(60)}
    times = {next(t for t in b.TIMES if t in b.build_banner_prompt(i)) for i in range(60)}
    assert len(stadiums) >= 8 and len(times) >= 4


def test_school_banner_wins_over_pool(tmp_path):
    (tmp_path / "banner_000.png").write_bytes(b"x")
    assert b.get_banner_url("Indiana", banners_dir=str(tmp_path)).endswith("banner_000.png")
    b.team_banner_path("Indiana", str(tmp_path)).write_bytes(b"x")
    assert b.get_banner_url("Indiana", banners_dir=str(tmp_path)).endswith("team_indiana.png")
    assert "crimson and cream" in b.build_team_prompt("Indiana", "crimson and cream")
