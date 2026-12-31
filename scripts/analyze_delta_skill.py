"""Read the Delta skill benchmark and write reports/delta_skill/baseline.json.

Measures how coordinator power play and penalty kill ratings move points per
drive above what the start spot usually scores, how much one drive varies, and
how many drives a team needs before its own numbers say more than the league
average does.

    python scripts/analyze_delta_skill.py /tmp/a.jsonl /tmp/b.jsonl
"""
import json, os, sys, math, statistics as st
from collections import defaultdict

rows = []
for path in sys.argv[1:]:
    for line in open(path):
        r = json.loads(line)
        if r.get('start') is None:
            continue
        rows.append(r)

def edge(rating):
    return max(-0.5, min(0.5, 0.5 * (rating - 70) / 25))

def bucket(r):
    dc = r.get('dc') or 0
    return 'power_play' if dc < 0 else ('penalty_kill' if dc > 0 else 'neutral')

# Expected points by start spot (5 yard bins), from every drive.
bins = defaultdict(list)
for r in rows:
    bins[min(95, max(0, int(r['start']) // 5 * 5))].append(r['pts'])
ep = {b: st.mean(v) for b, v in bins.items()}
for r in rows:
    r['res'] = r['pts'] - ep[min(95, max(0, int(r['start']) // 5 * 5))]
    r['b'] = bucket(r)

def ols(y, xs):
    """Least squares y = a + sum b_i x_i, with standard errors (normal equations)."""
    n, k = len(y), len(xs) + 1
    X = [[1.0] + [x[i] for x in xs] for i in range(n)]
    XtX = [[sum(X[r][a] * X[r][b] for r in range(n)) for b in range(k)] for a in range(k)]
    Xty = [sum(X[r][a] * y[r] for r in range(n)) for a in range(k)]
    # invert XtX (small)
    m = [row[:] + [1.0 if i == j else 0.0 for j in range(k)] for i, row in enumerate(XtX)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(m[r][c])); m[c], m[p] = m[p], m[c]
        pv = m[c][c]; m[c] = [v / pv for v in m[c]]
        for r in range(k):
            if r != c:
                f = m[r][c]; m[r] = [a - f * b for a, b in zip(m[r], m[c])]
    inv = [row[k:] for row in m]
    beta = [sum(inv[a][b] * Xty[b] for b in range(k)) for a in range(k)]
    resid = [y[i] - sum(beta[j] * X[i][j] for j in range(k)) for i in range(n)]
    s2 = sum(e * e for e in resid) / (n - k)
    se = [math.sqrt(s2 * inv[j][j]) for j in range(k)]
    return beta, se, math.sqrt(s2)

out = {'drives': len(rows), 'games': len({r['g'] for r in rows})}
print(f"drives {out['drives']}  games {out['games']}")
for b in ('power_play', 'penalty_kill', 'neutral'):
    sub = [r for r in rows if r['b'] == b]
    print(f"\n{b}: {len(sub)} drives, {st.mean(r['pts'] for r in sub):.2f} pts/drive, "
          f"{st.mean(r['res'] for r in sub):+.2f} above start spot")
    if b == 'power_play':
        xo, xd = [edge(r['o_pp']) for r in sub], [edge(r['d_pk']) for r in sub]
        names = ('offense power play edge', 'defense penalty kill edge')
    elif b == 'penalty_kill':
        xo, xd = [edge(r['o_pk']) for r in sub], [edge(r['d_pp']) for r in sub]
        names = ('offense penalty kill edge', 'defense power play edge')
    else:
        xo, xd = [edge(r['o_pp']) for r in sub], [edge(r['d_pp']) for r in sub]
        names = ('offense power play edge (placebo)', 'defense power play edge (placebo)')
    beta, se, sd = ols([r['res'] for r in sub], [xo, xd])
    print(f"  {names[0]}: {beta[1]:+.2f} pts/drive per unit edge (se {se[1]:.2f})")
    print(f"  {names[1]}: {beta[2]:+.2f} (se {se[2]:.2f})")
    print(f"  residual sd per drive {sd:.2f}")
    sdo = st.pstdev(xo)
    out[b] = {'n': len(sub), 'ppd': st.mean(r['pts'] for r in sub), 'above_spot': st.mean(r['res'] for r in sub),
              'off_slope': beta[1], 'off_se': se[1], 'def_slope': beta[2], 'def_se': se[2], 'resid_sd': sd,
              'edge_sd': sdo}

# Rating spread across coordinators in the benchmark
ratings = [r['o_pp'] for r in rows] + [r['o_pk'] for r in rows]
out['rating_mean'] = st.mean(ratings); out['rating_sd'] = st.pstdev(ratings)
print(f"\ncoordinator ratings: mean {out['rating_mean']:.1f}, sd {out['rating_sd']:.1f}")

# Reliability of a team's season reading, combining its own unit's true spread with noise
print()
for b, n_season in (('power_play', 30), ('penalty_kill', 16)):
    o = out[b]
    true_sd = abs(o['off_slope']) * o['edge_sd']
    var_true, var_noise = true_sd ** 2, o['resid_sd'] ** 2
    K = var_noise / var_true if var_true > 0 else float('inf')
    rel = n_season / (n_season + K) if K != float('inf') else 0.0
    o.update({'true_sd': true_sd, 'K': K, 'season_drives': n_season, 'season_reliability': rel})
    print(f"{b}: true spread {true_sd:.3f} pts/drive across coordinators, noise sd {o['resid_sd']:.2f}; "
          f"K = {K:.0f} drives; a {n_season} drive season keeps {rel:.0%} of its raw reading")

# Close games late
late = [r for r in rows if r['q'] == 4 and abs(r['margin']) <= 9 and r['b'] != 'neutral']
print(f"\nQ4 within one touchdown, Delta drives: {len(late)}")
for b in ('power_play', 'penalty_kill'):
    sub = [r for r in late if r['b'] == b]
    if len(sub) > 200:
        x = [edge(r['o_pp'] if b == 'power_play' else r['o_pk']) for r in sub]
        beta, se, sd = ols([r['res'] for r in sub], [x])
        print(f"  {b}: {len(sub)} drives, offense edge {beta[1]:+.2f} (se {se[1]:.2f})")
        out['late_' + b] = {'n': len(sub), 'slope': beta[1], 'se': se[1]}

# Season estimate for each unit and each rating. A unit's raw reading over n drives
# keeps n / (n + K) of its distance from the league mean; the rest is noise.
esd = (out['power_play']['edge_sd'] + out['penalty_kill']['edge_sd']) / 2
team_games = out['games'] * 2
per_game = {'ppo': out['power_play']['n'] / team_games, 'pko': out['penalty_kill']['n'] / team_games}
per_game['pkd'], per_game['ppd'] = per_game['ppo'], per_game['pko']
units = {'ppo': (out['power_play']['off_slope'], out['power_play']['resid_sd'], 'power_play'),
         'ppd': (-out['penalty_kill']['def_slope'], out['penalty_kill']['resid_sd'], 'power_play'),
         'pko': (out['penalty_kill']['off_slope'], out['penalty_kill']['resid_sd'], 'penalty_kill'),
         'pkd': (-out['power_play']['def_slope'], out['power_play']['resid_sd'], 'penalty_kill')}
est = {'edge_sd': esd, 'per_team_game_drives': per_game, 'units': {}, 'ratings': {}}
for u, (slope, sd, rating) in units.items():
    K = (sd / (slope * esd)) ** 2
    n12 = per_game[u] * 12
    est['units'][u] = {'slope_per_edge': slope, 'noise_sd': sd, 'true_sd': slope * esd, 'K_drives': round(K),
                       'drives_12_games': n12, 'reliability_12_games': n12 / (n12 + K)}
for rating in ('power_play', 'penalty_kill'):
    us = [u for u in units if units[u][2] == rating]
    prec = sum(per_game[u] * 12 * units[u][0] ** 2 / units[u][1] ** 2 for u in us)
    full = sum(per_game[u] * 12 * units[u][0] for u in us)
    est['ratings'][rating] = {'season_points_best_vs_worst': full, 'season_points_per_sd': full * esd,
                              'reliability_12_games': prec / (prec + 1 / esd ** 2),
                              'seasons_for_half': (1 / esd ** 2) / prec}
out['estimation'] = est

def rnd(x):
    if isinstance(x, float): return round(x, 3)
    if isinstance(x, dict): return {k: rnd(v) for k, v in x.items()}
    return x
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = os.path.join(root, 'reports', 'delta_skill', 'baseline.json')
os.makedirs(os.path.dirname(path), exist_ok=True)
json.dump(rnd(out), open(path, 'w'), indent=1)
print('wrote', path)
