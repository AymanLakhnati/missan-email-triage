"""Extract sender, company, request type and urgency from a folder of .eml files.

    python run.py                        # rules mode, data/emails -> output/
    python run.py data/heldout/emails --out output/heldout
    python run.py --mode llm             # needs ANTHROPIC_API_KEY + pip install -r requirements-llm.txt
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from triage.parse import load_dir
from triage.pipeline import triage
from triage.rules import load_clients

COLUMNS = ["id", "sender_name", "sender_email", "company", "company_source",
           "request_type", "urgency", "action", "flags"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default="data/emails")
    ap.add_argument("--clients", default="data/clients.csv")
    ap.add_argument("--mode", choices=["rules", "llm"], default="rules")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()

    client = None
    if args.mode == "llm":
        from triage.llm import make_client
        client = make_client()

    rows = triage(load_dir(Path(args.folder)), load_clients(Path(args.clients)), client)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / f"results_{args.mode}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([getattr(r, c) if c != "flags" else ";".join(r.flags) for c in COLUMNS])

    md = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in rows:
        cells = [str(getattr(r, c)) if c != "flags" else "<br>".join(r.flags) for c in COLUMNS]
        md.append("| " + " | ".join(cells) + " |")
    (out / f"results_{args.mode}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    main()
