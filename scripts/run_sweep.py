"""Sweep ambulance count x accident count and compare Nearest vs Hungarian.

Same seed -> same scenario for both strategies, so results are PAIRED.
Positive "gain" = Hungarian is better (lower value than Nearest).

Run from the project root:
    PYTHONPATH=backend python scripts/run_sweep.py
    PYTHONPATH=backend python scripts/run_sweep.py --seeds 30 --minutes 20
"""
import argparse
import statistics

from scipy import stats

from app.core.config import AMBULANCE_SEED
from app.core.seeds import load_ambulances
from app.services.assignment import assign_hungarian, assign_nearest
from app.simulation.engine import make_scenario, simulate, summarize

p = argparse.ArgumentParser()
p.add_argument("--seeds", type=int, default=20)
p.add_argument("--minutes", type=int, default=30)
p.add_argument("--ambulances", type=int, nargs="+", default=[6, 8, 12])
p.add_argument("--accidents", type=int, nargs="+", default=[20, 30, 40])
args = p.parse_args()

fleet = load_ambulances(AMBULANCE_SEED)
METRICS = ["mean", "weighted", "p90", "wait"]

print(f"{args.seeds} seeds, {args.minutes} min. gain% > 0 means Hungarian better.\n")
header = f"{'amb':>4}{'acc':>5}  " + "".join(f"{m + ' gain%':>14}" for m in METRICS) \
    + f"{'W/T/L (mean)':>14}{'p (mean)':>10}"
print(header)

for n_amb in args.ambulances:
    ambulances = fleet[:n_amb]
    for n_acc in args.accidents:
        near, hung = [], []
        for seed in range(args.seeds):
            incidents = make_scenario(seed, n_acc, args.minutes * 60)
            near.append(summarize(*simulate(assign_nearest, ambulances, incidents)))
            hung.append(summarize(*simulate(assign_hungarian, ambulances, incidents)))

        row = f"{n_amb:>4}{n_acc:>5}  "
        for m in METRICS:
            n_mean = statistics.mean(r[m] for r in near)
            h_mean = statistics.mean(r[m] for r in hung)
            gain = 100 * (n_mean - h_mean) / n_mean if n_mean else 0.0
            row += f"{gain:>14.1f}"

        diffs = [n["mean"] - h["mean"] for n, h in zip(near, hung)]
        wins = sum(d > 1e-9 for d in diffs)
        losses = sum(d < -1e-9 for d in diffs)
        ties = len(diffs) - wins - losses
        try:
            pval = stats.wilcoxon(diffs).pvalue
        except ValueError:          # all differences are zero
            pval = float("nan")
        row += f"{f'{wins}/{ties}/{losses}':>14}{pval:>10.3f}"
        print(row)

print("\nW/T/L = seeds where Hungarian won / tied / lost on mean response time.")
print("p < 0.05 (Wilcoxon, paired) is the usual bar for calling a difference real.")
