"""National quality wins count games. Only the Power Index uses tier points."""
import unittest

from engine.live_saves import _pack, _unpack
from engine.season import Game, PollRanking, Season, WeeklyPoll


class QualityWinsTest(unittest.TestCase):
    def test_poll_rankings_and_both_sides_of_bubble(self):
        teams = ["Indiana", "A", "B", "C", "D"]
        season = Season("Poll test", dict.fromkeys(teams))
        season.weekly_polls = [WeeklyPoll(1, full_ranking_map={"Elite": 3, "Solid": 30})]
        for name, record in season.standings.items():
            record.wins, record.losses, record.games_played = 7, 3, 10
            season.schedule.extend([
                Game(2, name, "Elite", 30, 20, True),
                Game(3, "Solid", name, 20, 30, True),
            ])
            for week in range(4, 12):
                season.schedule.append(Game(week, name, str(week), 30, 20 if week < 9 else 40, True))
        self.assertEqual(season._quality_win_totals("Indiana"), (2, 12))
        season._generate_weekly_poll(11)
        for row in season.weekly_polls[-1].rankings:
            self.assertEqual(row.record, "7-3")
            self.assertIs(type(row.quality_wins), int)
            self.assertEqual(row.quality_wins, 2)
        for _, _, wins in season.get_all_power_rankings():
            self.assertEqual(wins, 2)
        bracket = season.get_bracketology(4)
        for group in ("field", "bubble_in", "bubble_out"):
            self.assertTrue(bracket[group])
            for row in bracket[group]:
                self.assertEqual(row["quality_wins"], 2)

    def test_tiers_and_power_index_cap(self):
        season = Season("Weights", {"A": None})
        ranks = [1, 5, 6, 10, 11, 25, 26, 50, 51, 100, 101]
        season.weekly_polls = [WeeklyPoll(1, full_ranking_map={str(r): r for r in ranks})]
        season.schedule = [Game(2, "A", str(r), 21, 10, True) for r in ranks]
        season.standings["A"].wins = season.standings["A"].games_played = len(ranks)
        self.assertEqual(season._quality_win_totals("A"), (10, 42))
        score = season.calculate_power_index("A")
        season.weekly_polls.clear()
        self.assertEqual(score - season.calculate_power_index("A"), 20)

    def test_only_prior_polls_and_completed_wins_count(self):
        season = Season("Timing", {"A": None, "B": None})
        season.schedule = [Game(1, "A", "B", 20, 10, True)]
        season.standings["B"].games_played = 1
        self.assertEqual(season._quality_win_totals("A"), (0, 0))
        season.weekly_polls = [
            WeeklyPoll(1, [PollRanking(4, "B", "0-1", "", 70)]),
            WeeklyPoll(3, full_ranking_map={"B": 101}),
            WeeklyPoll(4, full_ranking_map={"B": 1}),
        ]
        season.schedule.extend([
            Game(3, "B", "A", 10, 20, True),
            Game(3, "A", "B", 20, 20, True),
            Game(3, "A", "B", 10, 20, True),
            Game(3, "A", "B", 20, 10, False),
            Game(4, "A", "B", 20, 10, True),
        ])
        self.assertEqual(season._quality_win_totals("A"), (1, 10))
        self.assertEqual(season._loss_quality_score("A"), 0.5)

    def test_old_save_repairs_each_week_without_reranking(self):
        season = Season("Legacy", {"A": None})
        season.weekly_polls = [
            WeeklyPoll(0, full_ranking_map={"B": 1}),
            WeeklyPoll(1, [PollRanking(7, "A", "1-0", "", 72, quality_wins=10.0)],
                       full_ranking_map={"B": 30}),
            WeeklyPoll(2, [PollRanking(5, "A", "2-0", "", 78, quality_wins=12.0)]),
        ]
        season.schedule = [Game(i, "A", "B", 20, 10, True) for i in (1, 2)]
        for _ in range(2):
            packed = _pack("test", {"season": season}, inline=True)
            season = _unpack(packed, "test")["season"]
            rows = [poll.rankings[0] for poll in season.weekly_polls[1:]]
            self.assertEqual([(r.rank, r.poll_score, r.quality_wins) for r in rows],
                             [(7, 72, 1), (5, 78, 2)])
