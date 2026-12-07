#!/usr/bin/env python3
"""Summarize paired timing data with dispersion and outlier counts."""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def quantile(values, p):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("empty values")
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * p
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    frac = pos - low
    return ordered[low] * (1 - frac) + ordered[high] * frac


def summarize(pairs, candidate_times):
    ratios = [b / c for b, c in pairs]
    wins = sum(1 for value in ratios if value > 1)
    losses = sum(1 for value in ratios if value < 1)
    ties = len(ratios) - wins - losses
    q1 = quantile(candidate_times, 0.25)
    q3 = quantile(candidate_times, 0.75)
    iqr = q3 - q1
    low = q1 - 1.5 * iqr
    high = q3 + 1.5 * iqr
    outliers = [value for value in candidate_times if value < low or value > high]
    return {
        "n": len(ratios),
        "candidate_faster": wins,
        "candidate_slower": losses,
        "ties": ties,
        "median_speedup": statistics.median(ratios),
        "mean_speedup": statistics.mean(ratios),
        "min_speedup": min(ratios),
        "max_speedup": max(ratios),
        "candidate_time_seconds": {
            "min": min(candidate_times),
            "max": max(candidate_times),
            "median": statistics.median(candidate_times),
            "iqr_outlier_threshold": [low, high],
            "iqr_outliers": outliers,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", type=Path, help="runs.jsonl produced by benchmark.py")
    parser.add_argument("--baseline", default="baseline")
    parser.add_argument("--candidate", default="candidate")
    parser.add_argument("--workload", action="append", help="only summarize this workload")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    rows = [json.loads(line) for line in args.runs.read_text().splitlines() if line.strip()]
    by_workload = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        values = by_workload[row["workload"]][row["variant"]]
        if row["repeat"] in values:
            raise ValueError("duplicate repeat in workload/variant")
        if not math.isfinite(row["seconds"]) or row["seconds"] <= 0:
            raise ValueError("timings must be finite and positive")
        values[row["repeat"]] = row["seconds"]

    selected = sorted(by_workload)
    if args.workload:
        selected = [name for name in selected if name in set(args.workload)]
    if not selected:
        raise SystemExit("no matching workloads")
    missing = [name for name in selected
               if not {args.baseline, args.candidate}.issubset(by_workload[name])]
    if missing:
        raise SystemExit("missing baseline/candidate data for: " + ", ".join(missing))

    report = {
        "source": str(args.runs),
        "baseline_variant": args.baseline,
        "candidate_variant": args.candidate,
        "note": "speedup > 1 means the candidate variant is faster in that repeat",
        "workloads": {},
    }
    for name in selected:
        baseline = by_workload[name][args.baseline]
        candidate = by_workload[name][args.candidate]
        if set(baseline) != set(candidate) or not baseline:
            raise ValueError("baseline/candidate repeat sets must match and be nonempty")
        repeats = sorted(baseline)
        pairs = [(baseline[r], candidate[r]) for r in repeats]
        times = [candidate[r] for r in repeats]
        report["workloads"][name] = summarize(pairs, times)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
