"""Compare results to hand labels: per-field accuracy and every miss.

    python eval.py output/results_rules.csv data/labels.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

FIELDS = ["sender_email", "company", "request_type", "urgency"]


def load(path: str) -> dict[str, dict[str, str]]:
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def main(pred_path: str, gold_path: str) -> None:
    pred, gold = load(pred_path), load(gold_path)
    lines = [f"# Eval: {Path(pred_path).name} vs {Path(gold_path).name} ({len(gold)} emails)", "",
             "| field | correct | accuracy |", "|---|---|---|"]
    misses = []
    all_ok = 0
    for i, g in gold.items():
        p = pred.get(i, {})
        row_ok = True
        for fld in FIELDS:
            if p.get(fld, "").strip().lower() != g[fld].strip().lower():
                misses.append(f"| {i} | {fld} | {g[fld] or '(empty)'} | {p.get(fld) or '(empty)'} |")
                row_ok = False
        all_ok += row_ok
    for fld in FIELDS:
        ok = sum(pred.get(i, {}).get(fld, "").strip().lower() == g[fld].strip().lower() for i, g in gold.items())
        lines.append(f"| {fld} | {ok}/{len(gold)} | {ok / len(gold):.0%} |")
    lines.append(f"| **all 4 fields right** | {all_ok}/{len(gold)} | {all_ok / len(gold):.0%} |")
    lines += ["", "## Misses", "", "| id | field | expected | got |", "|---|---|---|---|"] + (misses or ["| - | - | - | - |"])
    report = "\n".join(lines) + "\n"
    Path(pred_path).with_name(Path(pred_path).stem + "_eval.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    main(*sys.argv[1:3])
