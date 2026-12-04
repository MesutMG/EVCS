"""Summarize independent replications and paired Alternative-minus-Base differences."""

import csv
import math
from functools import lru_cache
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

LABELS = {
    "mean_wait_min": "Mean wait (min)",
    "ac_util_pct": "AC utilization (%)",
    "dc_util_pct": "DC utilization (%)",
    "balk_pct": "Balking rate (%)",
    "renege_pct": "Reneging rate (%)",
    "energy_delivered_kwh": "Energy delivered (kWh)",
    "completed_energy_kwh": "Completed-session energy (kWh)",
    "mean_queue": "Mean queue (EV)",
    "max_queue": "Maximum queue (EV)",
    "arrivals": "Arrivals (EV)",
    "served": "Completed charges (EV)",
    "balked": "Balked (EV)",
    "reneged": "Reneged (EV)",
    "started": "Charging starts (EV)",
    "waiting_end": "Waiting at cutoff (EV)",
    "charging_end": "Charging at cutoff (EV)",
    "interarrival_sum_min": "Interarrival sum (min)",
    "mean_interarrival_min": "Mean interarrival (min)",
}


@lru_cache(maxsize=None)
def critical(df):
    # Integrate the Student t density after substituting t = sqrt(df) * tan(angle).
    normalizer = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(math.pi)
    low, high = 0.0, math.pi / 2
    for _ in range(40):
        angle = (low + high) / 2
        step = angle / 256
        integral = 1 + math.cos(angle) ** (df - 1)
        for i in range(1, 256):
            integral += (4 if i % 2 else 2) * math.cos(i * step) ** (df - 1)
        cdf = .5 + normalizer * step * integral / 3
        if cdf < .975:
            low = angle
        else:
            high = angle
    return math.sqrt(df) * math.tan((low + high) / 2)


def read_pairs(path):
    pairs = {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            seed, design = row.pop("seed"), row.pop("design")
            group = pairs.setdefault(seed, {})
            if design in group:
                raise ValueError(f"Duplicate {design} replication for seed {seed}")
            group[design] = {metric: float(row[metric]) for metric in LABELS}
    for seed, pair in pairs.items():
        if set(pair) != {"Base", "Alternative"}:
            raise ValueError(f"Unmatched pair for seed {seed}")
        for output in pair.values():
            assert output["arrivals"] == sum(output[key] for key in (
                "served", "waiting_end", "charging_end", "balked", "reneged"))
            assert output["started"] == output["served"] + output["charging_end"]
            assert output["energy_delivered_kwh"] + 1e-7 >= output["completed_energy_kwh"]
        for key in ("arrivals", "interarrival_sum_min", "mean_interarrival_min"):
            assert pair["Base"][key] == pair["Alternative"][key]
    return pairs


def summarize(values):
    n = len(values)
    center, deviation = mean(values), stdev(values)
    half_width = critical(n - 1) * deviation / math.sqrt(n)
    prediction = critical(n - 1) * deviation * math.sqrt(1 + 1 / n)
    planned = n
    if deviation:
        while critical(planned - 1) * deviation / math.sqrt(planned) > .9 * half_width:
            planned += 1
    return {
        "n": n,
        "mean": center,
        "sd": deviation,
        "ci_low": center - half_width,
        "ci_high": center + half_width,
        "pi_low": center - prediction,
        "pi_high": center + prediction,
        "planned_runs": planned,
        "additional_runs": planned - n,
    }


def write_summary(pairs):
    rows = []
    for metric in LABELS:
        base = [pair["Base"][metric] for pair in pairs.values()]
        alternative = [pair["Alternative"][metric] for pair in pairs.values()]
        for design, values in (
            ("Base", base), ("Alternative", alternative),
            ("Alternative - Base", [a - b for a, b in zip(alternative, base)]),
        ):
            rows.append({"metric": metric, "design": design, **summarize(values)})
    with (RESULTS / "statistics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_sensitivity():
    columns = ("arrivals", "served", "mean_wait_min", "balk_pct", "renege_pct", "mean_queue", "energy_delivered_kwh")
    cases = (("replications.csv", 10, 15), ("queue-0.csv", 0, 15),
             ("queue-5.csv", 5, 15), ("queue-15.csv", 15, 15), ("dc-30.csv", 10, 30))
    with (RESULTS / "sensitivity.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("design", "queue_capacity", "dc_kw", "replications", *columns))
        for filename, capacity, power in cases:
            pairs = read_pairs(RESULTS / filename)
            for design in ("Base", "Alternative"):
                writer.writerow((design, capacity, power, len(pairs),
                                 *(mean(pair[design][metric] for pair in pairs.values()) for metric in columns)))


if __name__ == "__main__":
    assert abs(critical(49) - 2.009575237) < 1e-7
    write_summary(read_pairs(RESULTS / "replications.csv"))
    write_sensitivity()
