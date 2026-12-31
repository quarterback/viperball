"""No API key is written into the code.

A PixelLab key sat in two scripts at the top of this public repo. This fails
if a key is given as a default for an environment variable again.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP = {"node_modules", "dist", "build", ".git", ".venv", "attached_assets"}
# os.environ.setdefault("X_API_KEY", "long value") and X_API_KEY = "long value"
PATTERN = re.compile(
    r"""(API_KEY|SECRET|TOKEN)["']?\s*(,|=)\s*["'][A-Za-z0-9_\-]{20,}["']""")


def test_no_key_is_written_into_a_python_file():
    found = []
    for path in ROOT.rglob("*.py"):
        if SKIP & set(path.relative_to(ROOT).parts) or path.name == "test_no_keys_in_code.py":
            continue
        for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
            if PATTERN.search(line):
                found.append(f"{path.relative_to(ROOT)}:{number}")
    assert not found, found
