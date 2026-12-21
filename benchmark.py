"""
Benchmark suite for regex2dfa.

Measures the cost of each stage of the pipeline (parse -> NFA -> DFA ->
minimize -> format), the end-to-end conversion, cache behaviour, and how
performance scales with pattern size. Pure standard library, no third-party
dependencies, matching the library itself.

Usage:
    python benchmark.py              # full run, human-readable tables
    python benchmark.py --quick      # fewer iterations, faster
    python benchmark.py --json       # emit machine-readable JSON
    python benchmark.py --stages     # only the per-stage breakdown
"""

import argparse
import gc
import json
import sys
import time
from collections.abc import Callable

from regex2dfa import (
    Regex2DFA,
    build_nfa,
    clear_cache,
    format_att,
    minimize_dfa,
    nfa_to_dfa,
    parse_regex,
    regex2dfa,
)

# --------------------------------------------------------------------------- #
# Timing helpers
# --------------------------------------------------------------------------- #

_TARGET_WINDOW = 0.02   # aim for ~20ms per timing window
_BUDGET = 1.0           # hard wall-clock cap per measurement (seconds)


def measure(fn: Callable[[], object], repeats: int = 5) -> float:
    """
    Return the best per-call time in seconds for ``fn``.

    Picks a loop count so one window is ~``_TARGET_WINDOW`` long, then takes the
    minimum across up to ``repeats`` windows (minimum is the most stable
    estimator: it filters out scheduling/GC noise). A per-measurement wall-clock
    budget keeps expensive patterns from making the whole run open-ended.
    """
    # One calibration call to size the loop count.
    start = time.perf_counter()
    fn()
    single = time.perf_counter() - start
    loops = max(1, int(_TARGET_WINDOW / single)) if single > 0 else 1000

    best = float("inf")
    deadline = time.perf_counter() + _BUDGET
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        for _ in range(repeats):
            start = time.perf_counter()
            for _ in range(loops):
                fn()
            elapsed = time.perf_counter() - start
            best = min(best, elapsed / loops)
            if time.perf_counter() > deadline:
                break
    finally:
        if gc_was_enabled:
            gc.enable()
    return best


def fmt_time(seconds: float) -> str:
    """Human-readable time with adaptive units."""
    if seconds < 1e-6:
        return f"{seconds * 1e9:7.1f} ns"
    if seconds < 1e-3:
        return f"{seconds * 1e6:7.2f} us"
    if seconds < 1.0:
        return f"{seconds * 1e3:7.2f} ms"
    return f"{seconds:7.3f} s"


# --------------------------------------------------------------------------- #
# Benchmark patterns
# --------------------------------------------------------------------------- #

# Representative patterns spanning the supported feature set. Each exercises a
# different mix of parser/NFA/DFA/minimizer work.
FEATURE_PATTERNS: dict[str, str] = {
    "literal_short": "abc",
    "literal_long": "the_quick_brown_fox_jumps",
    "alternation": "(cat|dog|bird|fish|snake)",
    "kleene_star": "a*",
    "kleene_plus": "(ab)+",
    "optional_chain": "colou?r",
    "char_class": "[a-z]+",
    "any_char_star": ".*",
    "negated_class": "[^0-9]+",
    "digits_words": r"\d+\w*",
    "nested_groups": "((a|b)(c|d))+",
    "email_like": r"\w+@\w+",
    "ipv4_octet": r"(\d\d\d|\d\d|\d)",
    "phone_like": r"\d\d\d-\d\d\d-\d\d\d\d",
}


def scaling_patterns() -> dict[str, dict[str, str]]:
    """
    Families of patterns that grow in size, for measuring how each algorithm
    scales. Returns {family: {size_label: regex}}.
    """
    families: dict[str, dict[str, str]] = {}

    # Long alternations expose repeated traversal of epsilon paths at joins.
    families["alternation_N"] = {
        str(n): "(" + "|".join(f"w{i}" for i in range(n)) + ")"
        for n in (5, 10, 25, 50, 100, 200, 400)
    }

    # Long concatenation exercises direct construction of a minimal DFA.
    families["concat_N"] = {
        str(n): "a" * n for n in (10, 50, 100, 250, 500)
    }

    # Each state has one transition, but the alphabet grows with the pattern.
    families["distinct_literals_N"] = {
        str(n): "".join(chr(0x400 + i) for i in range(n))
        for n in (16, 32, 64, 128, 256, 512)
    }

    # Repeated stars produce large epsilon closures.
    families["nested_star_N"] = {
        str(n): "(a|b)*" * n for n in (2, 4, 8, 16, 32)
    }

    # Each '.' contributes 256 transitions to the chain and its text output.
    families["dot_chain_N"] = {
        str(n): "." * n for n in (2, 4, 8, 16, 32)
    }

    return families


# --------------------------------------------------------------------------- #
# Benchmarks
# --------------------------------------------------------------------------- #

def measure_cold(regex: str, repeats: int) -> float:
    """Measure a conversion with no cached result."""

    def convert():
        clear_cache()
        return regex2dfa(regex)

    return measure(convert, repeats)


def conversion_stats(converter: Regex2DFA, repeats: int) -> dict:
    """Collect timings and sizes common to both benchmark tables."""
    return {
        "end_to_end": measure_cold(converter.regex, repeats),
        "nfa_states": len(converter.nfa.states),
        "dfa_states": len(converter.dfa.states),
        "min_states": len(converter.minimized_dfa.states),
    }


def bench_stages(patterns: dict[str, str], repeats: int) -> list[dict]:
    """Measure each stage separately with its input prepared in advance."""
    rows = []
    for name, regex in patterns.items():
        converter = Regex2DFA(regex)
        stats = conversion_stats(converter, repeats)
        rows.append({
            "name": name,
            "regex": regex,
            "parse": measure(lambda r=regex: parse_regex(r), repeats),
            "build_nfa": measure(lambda p=converter.postfix: build_nfa(p), repeats),
            "nfa_to_dfa": measure(lambda n=converter.nfa: nfa_to_dfa(n), repeats),
            "minimize": measure(lambda d=converter.dfa: minimize_dfa(d), repeats),
            "format": measure(lambda d=converter.minimized_dfa: format_att(d), repeats),
            **stats,
        })
    return rows


def bench_cache(repeats: int) -> dict:
    """Compare a cold conversion against a warm cache hit."""
    regex = "(a|b|c|d)+[0-9]*xyz"
    cold = measure_cold(regex, repeats)
    # The last cold conversion left the result in the cache.
    warm = measure(lambda: regex2dfa(regex), repeats)
    return {"cold": cold, "warm": warm, "speedup": cold / warm if warm else float("inf")}


def bench_scaling(repeats: int) -> dict[str, list[dict]]:
    """End-to-end timing across growing pattern families."""
    return {
        family: [
            {"size": label, **conversion_stats(Regex2DFA(regex), repeats)}
            for label, regex in sizes.items()
        ]
        for family, sizes in scaling_patterns().items()
    }


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

def print_stages(rows: list[dict]) -> None:
    print("\n=== Per-stage breakdown (best per-call time) ===\n")
    print("Stage timings and state counts use the full pipeline. "
          "End-to-end timings include shortcuts.\n")
    header = (f"{'pattern':<18} {'parse':>10} {'nfa':>10} {'subset':>10} "
              f"{'minimize':>10} {'format':>10} {'e2e':>10}  "
              f"{'N/D/M states':>14}")
    print(header)
    print("-" * len(header))
    for r in rows:
        sizes = f"{r['nfa_states']}/{r['dfa_states']}/{r['min_states']}"
        print(f"{r['name']:<18} "
              f"{fmt_time(r['parse']):>10} "
              f"{fmt_time(r['build_nfa']):>10} "
              f"{fmt_time(r['nfa_to_dfa']):>10} "
              f"{fmt_time(r['minimize']):>10} "
              f"{fmt_time(r['format']):>10} "
              f"{fmt_time(r['end_to_end']):>10}  "
              f"{sizes:>14}")

    # Aggregate the individually timed stages of the full pipeline.
    stages = ["parse", "build_nfa", "nfa_to_dfa", "minimize", "format"]
    totals = {s: sum(r[s] for r in rows) for s in stages}
    grand = sum(totals.values())
    print("\n--- Aggregate stage share (sum across patterns) ---")
    for s in stages:
        pct = (100.0 * totals[s] / grand) if grand else 0.0
        bar = "#" * int(pct / 2)
        print(f"  {s:<12} {fmt_time(totals[s])}  {pct:5.1f}%  {bar}")


def print_cache(info: dict) -> None:
    print("\n=== Cache ===\n")
    print(f"  cold (compute):  {fmt_time(info['cold'])}")
    print(f"  warm (cache hit):{fmt_time(info['warm'])}")
    print(f"  speedup:         {info['speedup']:.0f}x")


def print_scaling(results: dict[str, list[dict]]) -> None:
    print("\n=== Scaling (end-to-end) ===")
    for family, rows in results.items():
        print(f"\n  {family}")
        print(f"    {'size':>6} {'e2e':>12} {'nfa':>8} {'dfa':>8} {'min':>8}")
        for r in rows:
            print(f"    {r['size']:>6} {fmt_time(r['end_to_end']):>12} "
                  f"{r['nfa_states']:>8} {r['dfa_states']:>8} "
                  f"{r['min_states']:>8}")


def throughput(rows: list[dict]) -> None:
    print("\n=== Throughput ===\n")
    avg = sum(r["end_to_end"] for r in rows) / len(rows)
    print(f"  mean end-to-end conversion: {fmt_time(avg)}")
    print(f"  ~{1.0 / avg:,.0f} conversions/sec (single core, cache cold)")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark regex2dfa")
    parser.add_argument("--quick", action="store_true",
                        help="fewer repeats for a faster run")
    parser.add_argument("--json", action="store_true",
                        help="emit machine-readable JSON")
    parser.add_argument("--stages", action="store_true",
                        help="only run the per-stage breakdown")
    args = parser.parse_args()

    repeats = 3 if args.quick else 7

    stage_rows = bench_stages(FEATURE_PATTERNS, repeats)
    payload: dict[str, object] = {"stages": stage_rows}

    if not args.stages:
        payload["cache"] = bench_cache(repeats)
        payload["scaling"] = bench_scaling(repeats)

    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print("regex2dfa benchmark")
    print(f"Python {sys.version.split()[0]}  |  repeats={repeats}")
    print_stages(stage_rows)
    throughput(stage_rows)
    if not args.stages:
        print_cache(payload["cache"])
        print_scaling(payload["scaling"])
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
