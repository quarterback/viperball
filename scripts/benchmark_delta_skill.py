"""Delta skill benchmark: how much do special teams coordinators' power play and
penalty kill ratings move points on Delta drives?

Plays random matchups between the shipped teams with freshly generated coaching
staffs and writes one JSON line per drive. Run two copies with different seeds to
use two cores, then read the files with scripts/analyze_delta_skill.py.

    python scripts/benchmark_delta_skill.py 2500 101 /tmp/a.jsonl
    python scripts/benchmark_delta_skill.py 2500 202 /tmp/b.jsonl
"""
import sys, os, json, random, glob, time, logging
START = os.getcwd()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
logging.disable(logging.CRITICAL)
from engine import ViperballEngine, load_team_from_json
from engine.coaching import generate_coaching_staff

def run(n_games, seed0, out_path):
    files = sorted(glob.glob('data/teams/*.json'))
    rng = random.Random(seed0)
    out = open(out_path, 'a')
    t0 = time.time()
    for g in range(n_games):
        a, b = rng.sample(files, 2)
        home, away = load_team_from_json(a), load_team_from_json(b)
        hs = generate_coaching_staff(home.name, 50, rng=random.Random(rng.random()))
        as_ = generate_coaching_staff(away.name, 50, rng=random.Random(rng.random()))
        seed = rng.randrange(1 << 30)
        try:
            fr = ViperballEngine(home, away, seed=seed, home_coaching=hs, away_coaching=as_).simulate_game()
        except Exception as e:
            print('fail', a, b, e, file=sys.stderr); continue
        rat = {s: (st['stc'].power_play, st['stc'].penalty_kill) for s, st in (('home', hs), ('away', as_))}
        prev = {'home': 0.0, 'away': 0.0}
        for d in fr.get('drive_summary') or []:
            side = d.get('team'); other = 'away' if side == 'home' else 'home'
            after = {'home': d.get('home_score_after', 0), 'away': d.get('away_score_after', 0)}
            pts = after[side] - prev[side]
            margin_before = prev[side] - prev[other]
            out.write(json.dumps({'g': f'{seed0}:{g}', 'side': side, 'q': d.get('quarter'),
                'start': d.get('start_yard_line'), 'dc': d.get('delta_cost'), 'bonus': d.get('bonus_drive'),
                'origin': d.get('possession_origin'), 'pts': pts, 'margin': margin_before,
                'o_pp': rat[side][0], 'o_pk': rat[side][1], 'd_pp': rat[other][0], 'd_pk': rat[other][1],
                'off_team': home.name if side == 'home' else away.name}) + '\n')
            prev = after
        if g % 50 == 49:
            out.flush(); print(f'{seed0}: {g+1} games {time.time()-t0:.0f}s', flush=True)
    out.close()

if __name__ == '__main__':
    run(int(sys.argv[1]), int(sys.argv[2]), os.path.join(START, sys.argv[3]))
