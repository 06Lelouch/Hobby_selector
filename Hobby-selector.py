import sys
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_file(filepath: str) -> tuple[dict[str, float | None], dict[str, str]]:
    """
    Return:
        scores    — {key: score_or_None}  key is lowercased+collapsed for matching
        display   — {key: original_name}  for pretty printing
    """
    scores: dict[str, float | None] = {}
    display: dict[str, str] = {}

    with open(filepath, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            # Split on the last whitespace token so multi-word names work
            parts = line.rsplit(None, 1)
            if len(parts) != 2:
                print(f"  [warning] {filepath}:{lineno} — skipping malformed line: {raw!r}")
                continue

            # Collapse internal whitespace; use lowercase as the lookup key
            raw_name = " ".join(parts[0].split())
            key = raw_name.lower()
            score_str = parts[1].strip()

            if score_str == "?":
                scores[key] = None
            else:
                try:
                    val = float(score_str)
                except ValueError:
                    print(f"  [warning] {filepath}:{lineno} — '{score_str}' is not a number or '?', skipping.")
                    continue
                if not -5 <= val <= 5:
                    print(f"  [warning] {filepath}:{lineno} — score {val} for '{raw_name}' is outside [-5, 5].")
                scores[key] = val

            # Keep the first seen capitalisation as the display name
            display.setdefault(key, raw_name)

    return scores, display


# ---------------------------------------------------------------------------
# Merging
# ---------------------------------------------------------------------------

@dataclass
class Entry:
    name: str
    a: float
    b: float


def merge(scores_a: dict[str, float | None],
          scores_b: dict[str, float | None],
          display_a: dict[str, str],
          display_b: dict[str, str]) -> tuple[list[Entry], list[str]]:
    """
    Returns:
        entries  — list of Entry(name, a, b) where ? is substituted with 0
        to_try   — display names where both people answered ?
    """
    # Merge display maps: prefer person A's capitalisation
    display = {**display_b, **display_a}

    all_keys = sorted(set(scores_a) | set(scores_b))
    entries: list[Entry] = []
    to_try: list[str] = []

    for key in all_keys:
        va = scores_a.get(key, 0.0)   # missing from file → 0
        vb = scores_b.get(key, 0.0)
        label = display.get(key, key)

        if va is None and vb is None:
            to_try.append(label)
        else:
            a = 0.0 if va is None else va
            b = 0.0 if vb is None else vb
            entries.append(Entry(label, a, b))

    return entries, to_try


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_average(a: float, b: float) -> float:
    return (a + b) / 2


def score_product(a: float, b: float) -> float:
    """Shifted product: range 0–100. Penalises disagreement."""
    return (a + 5) * (b + 5)


def score_minimum(a: float, b: float) -> float:
    return min(a, b)


METHODS = [
    ("Average", score_average, "{:+.1f}"),
    ("Product", score_product, "{:.1f}"),
    ("Minimum", score_minimum, "{:+.1f}"),
]


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def display(entries: list[Entry], to_try: list[str],
            name_a: str, name_b: str) -> None:

    if not entries and not to_try:
        print("No entries found.")
        return

    # Pre-compute scores for every method
    scored = []
    for e in entries:
        row = {
            "name": e.name,
            "a": e.a,
            "b": e.b,
        }
        for label, fn, _ in METHODS:
            row[label] = fn(e.a, e.b)
        scored.append(row)

    # Sort by Average (primary ranking shown in table)
    scored.sort(key=lambda r: r["Average"], reverse=True)

    # Column widths
    name_width = max((len(r["name"]) for r in scored), default=10)
    name_width = max(name_width, len("Game Type"))

    header = f" {'#':>3}  {'Game Type':<{name_width}}  {'Avg':>7}  {'Product':>9}  {'Min':>7}"
    sep     = f" {'---':>3}  {'-'*name_width}  {'-------':>7}  {'---------':>9}  {'-------':>7}"

    print()
    print(f"=== Hobby / Game-Type Rankings for {name_a} & {name_b} ===")
    print()
    print(header)
    print(sep)

    for rank, row in enumerate(scored, 1):
        avg_s = f"{row['Average']:+.1f}"
        prd_s = f"{row['Product']:.1f}"
        min_s = f"{row['Minimum']:+.1f}"
        print(f" {rank:>3}.  {row['name']:<{name_width}}  {avg_s:>7}  {prd_s:>9}  {min_s:>7}")

    print()

    # Full ranking per method (up to 10 entries each)
    top_n = min(10, len(scored))
    for label, fn, fmt in METHODS:
        by_method = sorted(scored, key=lambda r: r[label], reverse=True)
        print(f"--- Top {top_n} by {label} ---")
        for rank, row in enumerate(by_method[:top_n], 1):
            val_s = fmt.format(row[label])
            print(f"  {rank:>2}. {row['name']:<{name_width}}  {val_s}")
        print()

    # "To Try" section
    if to_try:
        print()
        print("--- To Try Together (neither has rated these yet) ---")
        for name in sorted(to_try):
            print(f"  {name}")

    # Insights
    if scored:
        print()
        print("--- Insights ---")
        n = len(scored)
        avgs_a  = [r["a"] for r in scored]
        avgs_b  = [r["b"] for r in scored]
        pair_avgs = [r["Average"] for r in scored]

        print(f"  Types rated (both scored):  {n}"
              + (f"  |  To Try Together: {len(to_try)}" if to_try else ""))

        print(f"  {name_a} overall avg score:  {sum(avgs_a)/n:+.2f}  "
              f"(most loved: {max(scored, key=lambda r: r['a'])['name']},"
              f"  least: {min(scored, key=lambda r: r['a'])['name']})")

        print(f"  {name_b} overall avg score:  {sum(avgs_b)/n:+.2f}  "
              f"(most loved: {max(scored, key=lambda r: r['b'])['name']},"
              f"  least: {min(scored, key=lambda r: r['b'])['name']})")

        print(f"  Couple avg across all types: {sum(pair_avgs)/n:+.2f}")

        # Agreement score: how much the pair agrees (low std-dev of a-b diff)
        diffs = [abs(r["a"] - r["b"]) for r in scored]
        avg_diff = sum(diffs) / n
        most_agreed  = min(scored, key=lambda r: abs(r["a"] - r["b"]))
        most_disagreed = max(scored, key=lambda r: abs(r["a"] - r["b"]))
        print(f"  Average disagreement:        {avg_diff:.2f} pts  "
              f"(most agreed: {most_agreed['name']},"
              f"  most split: {most_disagreed['name']})")

    print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    args = sys.argv[1:]

    if len(args) < 2:
        print(__doc__)
        sys.exit(1)

    file_a, file_b = args[0], args[1]
    name_a = args[2] if len(args) > 2 else "Person 1"
    name_b = args[3] if len(args) > 3 else "Person 2"

    print(f"\nReading '{file_a}' ({name_a}) …")
    scores_a, display_a = parse_file(file_a)

    print(f"Reading '{file_b}' ({name_b}) …")
    scores_b, display_b = parse_file(file_b)

    entries, to_try = merge(scores_a, scores_b, display_a, display_b)
    display(entries, to_try, name_a, name_b)


if __name__ == "__main__":
    main()
