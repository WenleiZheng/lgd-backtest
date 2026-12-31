"""Draw the leakage figure from reports/results.md: python scripts/make_figures.py (needs matplotlib)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#191919", "#666666"


def term_audit() -> tuple[list[str], list[float], list[float]]:
    lines = (ROOT / "reports" / "results.md").read_text().splitlines()
    title = next(i for i, line in enumerate(lines) if line.startswith("## Term audit"))
    start = next(i for i in range(title, len(lines)) if lines[i].startswith("|"))
    cohorts, charged_off, paid = [], [], []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        cohorts.append(str(int(float(cells[0]))))
        charged_off.append(float(cells[1]) * 100)
        paid.append(float(cells[2]) * 100)
    return cohorts, charged_off, paid


def main():
    cohorts, charged_off, paid = term_audit()
    plt.rcParams.update({"font.size": 11, "text.color": INK, "xtick.color": INK,
                         "ytick.color": MUTED})
    fig, ax = plt.subplots(figsize=(8.5, 4))
    for i, (label, values, colour) in enumerate(
            [("charged off", charged_off, ORANGE), ("paid in full", paid, BLUE)]):
        x = [j + (i - 0.5) * 0.36 for j in range(len(cohorts))]
        ax.bar(x, values, width=0.34, color=colour, label=label)
        for xi, value in zip(x, values, strict=True):
            ax.text(xi, value + 2, f"{value:.0f}%", ha="center", fontsize=10)
    ax.set_xticks(range(len(cohorts)), [f"from {c}" for c in cohorts])
    ax.set_ylabel("loan term is not a whole number of years (%)")
    ax.set_ylim(0, 115)
    ax.set_title("One leak of three: the 'loan term' already knows the outcome", loc="left",
                 fontsize=12, fontweight="bold")
    ax.legend(frameon=False, ncols=2, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(ROOT / "reports" / "figures" / "term_leak.png", dpi=160, facecolor="white")


if __name__ == "__main__":
    main()
