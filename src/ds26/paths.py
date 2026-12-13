"""Where things live in the course repo."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
CHAPTERS_DIR = REPO_ROOT / "chapters"


def chapter_dir(number: int) -> Path:
    """Return the folder of a chapter, e.g. chapter_dir(13) -> chapters/13-embeddings-to-llms."""
    if not 1 <= number <= 15:
        raise ValueError(f"chapters run from 1 to 15 (15 = capstone), got {number}")
    matches = sorted(CHAPTERS_DIR.glob(f"{number:02d}-*"))
    if not matches:
        raise FileNotFoundError(f"no folder for chapter {number} under {CHAPTERS_DIR}")
    return matches[0]
