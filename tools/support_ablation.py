"""Verify the paired factorial comparison using only development evidence."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import exclusive
from autocurriculum.support.ablation import measure


if __name__ == "__main__":
    with exclusive(ROOT):
        info, _ = measure(SeriesBudget(3, ROOT, allow_acceptance=True))
        print("Verified first five observations and four practice windows", info["same_prefix"])
        print("SD cases", info["cases"])
        for a, b, label, k, fraction, mean, plus, tied, minus in info["effects"]:
            if k in ("auc", "end"):
                print(a, b, label, k, round(mean, 7), plus, tied, minus)
