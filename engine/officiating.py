"""What the officials call: fouls, no calls and missed calls.

The penalty catalog says how often each foul happens on the field.  Officials
do not flag all of them, and real games show three outcomes for a foul:

- Called: a flag.
- No call: the official sees it and lets it go because it did not affect the
  play.  The NFL's officiating chief described holding away from the point of
  attack this way: no one wants a flag on every play.  Graders treat these as
  correct.
- Missed call: a foul that mattered and was not flagged.  In the NBA's Last
  Two Minute reports, incorrect non-calls far outnumber incorrect calls, and
  the NFL has put its graded misses at about 4 to 5 per game.

Fouls also differ in how visible they are.  A false start is in front of
every official; holding inside a pile is seen by one.  So each class of foul
has its own share that matter, its own chance a material foul is seen, and
its own chance an immaterial one is flagged anyway.

Crews differ (the NFL's loosest and strictest crews threw 13 and 20 flags a
game in the same season), college crews differ more than pro ones (LEVELS),
and officials lean toward not deciding a close game late (omission bias, the
"let them play" whistle).
"""
from __future__ import annotations

import random
from typing import Dict, Tuple

# class: (share of infractions that affect the play,
#         chance a material foul is flagged,
#         chance an immaterial foul is flagged anyway)
FOUL_CLASSES: Dict[str, Tuple[float, float, float]] = {
    # Pre snap and procedure: in plain view of the whole crew.
    "procedural": (0.95, 0.92, 0.40),
    # Holding and illegal blocks: happen often, mostly away from the ball.
    "blocking": (0.30, 0.70, 0.06),
    # Coverage contact on laterals and kick passes: judgment calls.
    "coverage": (0.55, 0.68, 0.12),
    # Player safety: officials are told to err toward the flag.
    "safety": (0.85, 0.80, 0.45),
    # Ball rules: forward laterals, illegal kicks, touches.
    "ball": (0.90, 0.85, 0.35),
    # After the play: most of it is managed with a word, not a flag.
    "conduct": (0.30, 0.80, 0.08),
}

_CLASS_BY_NAME = {}
for _cls, _names in {
    "procedural": (
        "False Start", "Offsides", "Encroachment", "Delay of Game", "Delay of Game (Defense)",
        "Illegal Formation", "Illegal Defensive Formation",
        "Too Many Men on Field", "Illegal Substitution",
        "Illegal Viper Substitution", "Missing Viper Jersey", "Illegal Motion", "Illegal Shift",
        "Illegal Snap", "Disconcerting Signals", "Player Out of Bounds at Snap",
        "Illegal Kickpass Formation", "Illegal Lateral Formation", "Illegal Free Kick Formation",
        "Offside on Kick", "Illegal Participation",
    ),
    "blocking": (
        "Holding", "Illegal Block", "Illegal Block in Back", "Illegal Use of Hands", "Clipping",
        "Chop Block", "Blindside Block", "Blocking Below the Waist", "Tripping", "Illegal Screen",
        "Leverage", "Assisting the Runner", "Interlocked Interference", "Wedge Formation",
        "Illegal Wedge Formation", "Shielding the Kickpass",
    ),
    "coverage": (
        "Defensive Holding", "Lateral Interference", "Contact Before Lateral Arrives",
        "Illegal Contact", "Illegal Viper Contact", "Contact on Kickpass Receiver",
        "Kickpass Interference", "Offensive Kickpass Interference", "Kick Catch Interference",
        "Fair Catch Interference",
    ),
    "safety": (
        "Facemask", "Horse Collar", "Roughing the Zeroback", "Roughing the Kicker",
        "Roughing the Kickpasser", "Targeting", "Helmet-to-Helmet Contact",
        "Hit on Defenseless Kickpass Receiver", "Excessive Contact on Lateral Receiver",
        "Unnecessary Roughness", "Personal Foul", "Striking", "Hurdling", "Lowering the Helmet",
        "Hands to the Face", "Illegal Contact Against Snapper", "Late Hit", "Late Hit Out of Bounds",
        "Piling On", "Fouling Out of Play", "Running Into Kicker",
    ),
    "ball": (
        "Illegal Forward Lateral", "Double Forward Lateral", "Illegal Lateral Beyond Scrimmage",
        "Illegal Double Kickpass", "Kickpass Out of Bounds", "Illegal Kick", "Illegal Bat",
        "Illegal Touch", "Illegal Kickpass Touch", "Concealing the Ball", "Illegal Viper Handoff",
        "Free Kick Out of Bounds", "Player Out of Bounds During Kick",
    ),
    "conduct": (
        "Taunting", "Unsportsmanlike Conduct", "Excessive Celebration", "Sideline Interference",
        "Bench Area Violation", "Persons Illegally on Field", "Player Not Returning Ball",
        "Removal of Helmet", "Continued Play Without Helmet", "Spiking the Ball",
        "Provoking Ill Will", "Obscene Language", "Throwing Punch", "Fighting",
        "Kicker Simulating Being Roughed",
    ),
}.items():
    for _n in _names:
        _CLASS_BY_NAME[_n] = _cls

# Judgment classes get the late game "let them play" lean; plain view ones do not.
JUDGMENT_CLASSES = ("blocking", "coverage", "conduct")
LATE_CLOSE_CALL_FACTOR = 0.85
PLAYOFF_CALL_FACTOR = 0.95


def foul_class(name: str) -> str:
    return _CLASS_BY_NAME.get(name, "blocking")


# Officiating by level.  Pro crews are full time officials, graded on every
# play, drawn from a small pool: tight around a high standard (the NFL's
# loosest and strictest crews threw 13 and 20 flags a game).  College has many
# more crews of uneven training and review, so crews sit further apart in
# accuracy, strictness and home lean; high school further still.
#   acc_mean: average crew accuracy
#   acc_spread: how far crew accuracy spreads, relative to the referee pool
#   strict_sd: spread of how tightly crews call a game
#   favor_spread: spread of home lean, relative to the referee pool
LEVELS = {
    "pro": {"acc_mean": 0.965, "acc_spread": 0.5, "strict_sd": 0.09, "favor_spread": 0.5},
    "college": {"acc_mean": 0.94, "acc_spread": 1.5, "strict_sd": 0.18, "favor_spread": 1.5},
    "high_school": {"acc_mean": 0.91, "acc_spread": 2.0, "strict_sd": 0.25, "favor_spread": 2.0},
}
POOL_MEAN_ACCURACY = 0.945


def apply_level(crew, level: str = "college") -> None:
    """Set a game crew's accuracy, home lean, error rates and strictness for
    its level.  Safe to call twice."""
    if crew is None or getattr(crew, "_level_applied", None):
        return
    cfg = LEVELS.get(level, LEVELS["college"])
    acc = getattr(crew, "accuracy", POOL_MEAN_ACCURACY) or POOL_MEAN_ACCURACY
    acc = cfg["acc_mean"] + (acc - POOL_MEAN_ACCURACY) * cfg["acc_spread"]
    acc = max(0.80, min(0.995, acc))
    crew.accuracy = round(acc, 4)
    crew.home_favor = max(-0.5, min(0.5, (getattr(crew, "home_favor", 0.0) or 0.0) * cfg["favor_spread"]))
    inaccuracy = 1.0 - acc
    crew.phantom_flag_rate = round(0.0005 + inaccuracy * 0.01, 5)
    crew.spot_error_rate = round(0.001 + inaccuracy * 0.015, 5)
    import zlib
    seed = zlib.crc32(f"{getattr(crew, 'name', '')}|{level}".encode())
    sd = cfg["strict_sd"]
    crew.strictness = max(1 - 2.5 * sd, min(1 + 2.5 * sd, random.Random(seed).gauss(1.0, sd)))
    crew.level = level
    crew._level_applied = level


def crew_strictness(crew) -> float:
    """How tight a crew calls the game (set by apply_level)."""
    s = getattr(crew, "strictness", None)
    if s is None:
        apply_level(crew, getattr(crew, "level", "college"))
        s = getattr(crew, "strictness", 1.0)
    return s


def decide(name: str, crew, late_close: bool = False, playoff: bool = False,
           against_home: bool = False, rng=random) -> Tuple[str, bool]:
    """Return (outcome, material) for a foul that happened.

    outcome is "called", "no_call" (immaterial, let go) or "missed" (material,
    not flagged).
    """
    from engine.discipline import IMMEDIATE_EJECTION
    if name in IMMEDIATE_EJECTION:
        # Serious misconduct is always material; an unseen foul is a miss,
        # never a discretionary no-call. No late-game omission discount.
        accuracy = getattr(crew, "accuracy", 0.95) or 0.95
        return ("called" if rng.random() < min(0.99, accuracy) else "missed"), True
    cls = foul_class(name)
    material_share, see_material, call_immaterial = FOUL_CLASSES[cls]
    material = rng.random() < material_share
    strict = crew_strictness(crew)
    factor = strict
    if cls in JUDGMENT_CLASSES:
        if late_close:
            factor *= LATE_CLOSE_CALL_FACTOR
        if playoff:
            factor *= PLAYOFF_CALL_FACTOR
    # A home leaning crew misses a few more home fouls on close calls.
    lean = getattr(crew, "home_favor", 0.0) or 0.0
    if cls in JUDGMENT_CLASSES:
        factor *= (1.0 - 0.15 * lean) if against_home else (1.0 + 0.15 * lean)
    if material:
        accuracy = getattr(crew, "accuracy", 0.95) or 0.95
        # A less accurate crew sees fewer of the fouls that matter.
        p = see_material * factor * (accuracy / 0.95) ** 3
        return ("called" if rng.random() < min(0.99, p) else "missed"), True
    p = call_immaterial * factor
    return ("called" if rng.random() < min(0.95, p) else "no_call"), False


# ── Replay review (college only) ────────────────────────────────────────────
#
# Pro and high school games have no replay.  In college the booth reviews
# every score, every turnover and every ejection foul, and inside the 3
# minute warning it reviews every flag and spot.  Elsewhere a coach may
# challenge a flag that was thrown or the spot of the ball.  A foul that was
# not called cannot be challenged.
#
# A review only overturns a call the officials really got wrong, and only
# when the video shows it.  Fouls in plain view show on video almost always;
# holding inside a pile rarely does, so a bad holding flag often stands.
VIDEO_PROOF: Dict[str, float] = {
    "procedural": 0.95,
    "ball": 0.92,
    "safety": 0.85,
    "coverage": 0.70,
    "conduct": 0.60,
    "blocking": 0.45,
}
SPOT_VIDEO_PROOF = 0.85

# The coach's read of the sideline replay.  Her S&C coach watches it and
# tells her how sure she is.  What the S&C coach sees is noisy, and the
# noise shrinks with her replay judgment.  Every staff believes its own eye
# is good, so a poor one is sure of calls she has wrong and challenges too
# often.  A flag or spot is challenged when that belief, weighed by how much
# the call matters, clears the bar.
REPLAY_NOISE_POOR = 0.60       # signal noise at replay judgment 0
REPLAY_NOISE_GAIN = 0.40       # noise removed at replay judgment 1
REPLAY_NOISE_BELIEVED = 0.35   # the noise every staff thinks it has
CHALLENGE_BAR = 0.50
FLAG_PRIOR = 0.04              # share of flags a staff expects to be wrong
SPOT_PRIOR = 0.03              # share of close spots a staff expects to be wrong

# On field rulings on scores and turnovers (did the ball cross, was he down
# before the ball came out) are wrong now and then.  The booth reviews every
# one and reverses a wrong ruling, so the game always gets the right result;
# the crew is charged with the call it got wrong on the field.
RULING_ERROR_BASE = 0.004
RULING_ERROR_PER_INACCURACY = 0.2


def video_proof(name: str) -> float:
    return VIDEO_PROOF[foul_class(name)]


def ruling_error_rate(crew) -> float:
    accuracy = getattr(crew, "accuracy", 0.95) or 0.95
    return RULING_ERROR_BASE + RULING_ERROR_PER_INACCURACY * (1.0 - accuracy)


def replay_belief(wrong: bool, eye: float, prior: float, rng=random) -> float:
    """How sure a staff is that a call is wrong after seeing the replay.

    `eye` is the S&C coach's replay judgment, 0 to 1."""
    import math
    noise = REPLAY_NOISE_POOR - REPLAY_NOISE_GAIN * max(0.0, min(1.0, eye))
    signal = (1.0 if wrong else 0.0) + rng.gauss(0.0, noise)
    llr = (signal - 0.5) / (REPLAY_NOISE_BELIEVED ** 2)
    odds = prior / (1.0 - prior) * math.exp(max(-30.0, min(30.0, llr)))
    return odds / (1.0 + odds)


def wants_challenge(belief: float, stakes: float) -> bool:
    return belief >= CHALLENGE_BAR / max(0.25, stakes)


# ── Scorecard (after Umpire Scorecards) ─────────────────────────────────────
#
# Every call a crew makes goes on its scorecard: each foul it saw or did not
# see, each flag for a foul that did not happen, each bad spot and each wrong
# ruling on a score or turnover.  For every one the engine knows the truth,
# what the call was worth in expected points, which side it helped, and how
# likely an average crew at the same level was to miss it.  From those:
#
#   accuracy            share of calls right
#   expected accuracy   what an average crew would have managed on the
#                       same calls (hard games lower it, easy games raise it)
#   above expected      the difference
#   impact              points the crew's uncorrected mistakes moved
#   favor               of that, how much went to the home side (negative
#                       means toward the visitors)
#   overturned          calls reversed by the booth or a coach's challenge
#   value               points saved against an average crew: the impact
#                       an average crew would have had, minus this crew's
#                       impact, minus half of what its overturned calls
#                       would have cost.  A call fixed on review still
#                       counts against the crew, at half weight.
OVERTURN_WEIGHT = 0.5
#: Typical expected points of a bad flag and of a bad spot (measured over
#: simulated college games), used for the share an average crew would make.
PHANTOM_TYPICAL_IMPACT = 0.6
SPOT_TYPICAL_IMPACT = 0.35


def level_accuracy(crew) -> float:
    return LEVELS.get(getattr(crew, "level", "college") or "college", LEVELS["college"])["acc_mean"]


def average_miss_chance(name: str, crew, late_close: bool = False,
                        playoff: bool = False) -> float:
    """Chance an average crew at this crew's level misses a foul that
    affected the play."""
    from engine.discipline import IMMEDIATE_EJECTION
    acc = level_accuracy(crew)
    if name in IMMEDIATE_EJECTION:
        return 1.0 - min(0.99, acc)
    cls = foul_class(name)
    see = FOUL_CLASSES[cls][1]
    factor = 1.0
    if cls in JUDGMENT_CLASSES:
        if late_close:
            factor *= LATE_CLOSE_CALL_FACTOR
        if playoff:
            factor *= PLAYOFF_CALL_FACTOR
    return 1.0 - min(0.99, see * factor * (acc / 0.95) ** 3)


def average_phantom_rate(crew) -> float:
    return 0.0005 + (1.0 - level_accuracy(crew)) * 0.01


def average_spot_rate(crew) -> float:
    return 0.001 + (1.0 - level_accuracy(crew)) * 0.015


def average_ruling_rate(crew) -> float:
    return RULING_ERROR_BASE + RULING_ERROR_PER_INACCURACY * (1.0 - level_accuracy(crew))


def scorecard(crew) -> dict:
    """One game's scorecard for a crew."""
    calls = list(getattr(crew, "call_log", None) or [])
    decisions = len(calls)
    wrong = [c for c in calls if c.get("wrong")]
    x_errors = sum(c.get("x", 0.0) for c in calls) + getattr(crew, "x_errors_extra", 0.0)
    x_impact = (sum(c.get("x", 0.0) * c.get("raw", 0.0) for c in calls)
                + getattr(crew, "x_impact_extra", 0.0))
    impact = sum(c.get("actual", 0.0) for c in wrong)
    favor = sum(c.get("actual", 0.0) * (1 if c.get("benefit") == "home" else -1)
                for c in wrong if c.get("benefit") in ("home", "away"))
    overturned = [c for c in wrong if c.get("overturned")]
    fixed_raw = sum(c.get("raw", 0.0) for c in overturned)
    value = x_impact - impact - OVERTURN_WEIGHT * fixed_raw
    acc = 1.0 - len(wrong) / decisions if decisions else 1.0
    x_acc = 1.0 - x_errors / decisions if decisions else 1.0
    by_kind = {}
    for c in wrong:
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
    reviews = list(getattr(crew, "review_log", None) or [])
    return {
        "calls": decisions,
        "correct": decisions - len(wrong),
        "errors": len(wrong),
        "expected_errors": round(x_errors, 2),
        "accuracy": round(100 * acc, 1),
        "expected_accuracy": round(100 * x_acc, 1),
        "above_expected": round(100 * (acc - x_acc), 1),
        "impact": round(impact, 2),
        "favor": round(favor, 2),
        "overturned": len(overturned),
        "value": round(value, 2),
        "errors_by_kind": by_kind,
        "reviews": len(reviews),
        "booth_reviews": sum(1 for r in reviews if r.get("by") == "booth"),
        "challenges": sum(1 for r in reviews if r.get("by") != "booth"),
        "worst": sorted(({k: c.get(k) for k in ("kind", "name", "quarter", "time", "raw",
                                                   "actual", "benefit", "overturned", "reviewed_by")}
                         for c in wrong), key=lambda c: -(c.get("raw") or 0))[:5],
    }
