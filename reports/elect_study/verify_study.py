#!/usr/bin/env python3
"""Reproduce the Elect study without changing tracked data."""
import csv
import hashlib
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
EXPECTED = {
    "elect_restart_summary.csv": "1bb2e25ec48a1ae6aae36dc6c40f58ab16281b2bebe35dae5fcbdcbc00d18feb",
    "elect_restart_pairings.csv": "10c7e49c67ac4f7d31f3b5b962af0ddc7fe70096178212ef3f9c3258b8837c26",
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    import numpy as np
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy2(HERE / "elect_return_study.py", work)
        subprocess.run([sys.executable, str(work / "elect_return_study.py")], check=True)
        summary = read(work / "elect_restart_summary.csv")
        pairings = read(work / "elect_restart_pairings.csv")
        assert len(summary) == 225
        assert len(pairings) == 40950
        keys = ("launch", "scenario", "oob_penalty", "accidental_oob", "delta")
        from collections import Counter
        counts = Counter(tuple(r[k] for k in keys) for r in pairings)
        assert len(counts) == 225 and set(counts.values()) == {182}
        assert all(r["kicker"] != r["receiver"] for r in pairings)
        floor = next(r for r in summary if tuple(r[k] for k in keys) ==
                     ("30", "base", "12", "0.05", "10"))
        assert math.isclose(float(floor["election_rate"]), 69/182)
        assert math.isclose(float(floor["mean_gain_if_elect"]), .1074813826086954)
        no_penalty = [r for r in summary if r["oob_penalty"] == "0"]
        assert no_penalty and all(float(r["election_rate"]) == 0 for r in no_penalty)
        archived = read(HERE / "elect_restart_summary.csv")
        assert len(archived) == len(summary)
        for a, b in zip(archived, summary):
            assert a.keys() == b.keys()
            for k in a:
                if k == "scenario":
                    assert a[k] == b[k]
                else:
                    assert math.isclose(float(a[k]), float(b[k]), abs_tol=1e-12, rel_tol=1e-12), (k, a[k], b[k])
        for name, expected in EXPECTED.items():
            actual = digest(work / name)
            if np.__version__ == "2.3.5":
                assert actual == expected, (name, actual, expected)
            else:
                print(name, "hash", actual, "(exact hash pinned to NumPy 2.3.5)")
    print("Verified 225 aggregate conditions, 40,950 pairing rows, and archived results.")


if __name__ == "__main__":
    main()
