"""
query_hits.py
=============
Example queries against the aggregated AACR 2026 corpus.

Usage:
    python examples/query_hits.py --outputs-dir outputs/
"""

import argparse
import csv
import json
from pathlib import Path
from collections import Counter


def load_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def top_cd_hits(cd_rows: list[dict], n: int = 20):
    """Print top N cognitive dissonance hits from clinical trial readouts."""
    clinical = [r for r in cd_rows if r.get("presentation_type") == "clinical_trial_readout"]
    print(f"\n=== TOP {n} CD HITS (clinical trial readouts) ===")
    for i, row in enumerate(clinical[:n], 1):
        print(f"\n#{i} {row['speaker_name']} | {row['institution'][:50]}")
        print(f"   {row['session_title'][:70]}")
        print(f"   {row['cognitive_dissonance'][:200]}")


def top_crispro_opps(opp_rows: list[dict], opp_type: str = None, n: int = 20):
    """Print top N CrisPRO opportunities, optionally filtered by type."""
    rows = opp_rows
    if opp_type:
        rows = [r for r in rows if r.get("opportunity_type") == opp_type]
    high = [r for r in rows if r.get("priority") == "high"]
    print(f"\n=== TOP {n} CrisPRO OPPORTUNITIES (high priority{', type='+opp_type if opp_type else ''}) ===")
    for i, row in enumerate(high[:n], 1):
        print(f"\n#{i} [{row['opportunity_type']}] {row['speaker_name']}")
        print(f"   {row['description'][:150]}")
        print(f"   Evidence: {row['transcript_evidence'][:120]}")


def clinical_data_by_tumor(clin_rows: list[dict], tumor: str):
    """Print all clinical data entries for a given tumor type."""
    hits = [r for r in clin_rows if tumor.lower() in r.get("tumor_types", "").lower()]
    print(f"\n=== CLINICAL DATA: {tumor} ({len(hits)} entries) ===")
    for row in hits:
        print(f"  {row['speaker_name']} | {row['metric']}: {row['value']} (n={row['n']}) | {row['population'][:60]}")


def company_frequency(b_rows: list[dict]):
    """Count company mentions across all Schema B records."""
    companies = []
    for row in b_rows:
        for co in row.get("companies_to_monitor", "").split(";"):
            co = co.strip()
            if co:
                companies.append(co)
    counts = Counter(companies)
    print("\n=== COMPANY MENTION FREQUENCY ===")
    for co, count in counts.most_common(25):
        print(f"  {co}: {count}x")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outputs-dir", default="outputs/")
    args = parser.parse_args()

    out = Path(args.outputs_dir)

    cd_rows = load_csv(out / "cognitive_dissonance_all.csv")
    opp_rows = load_csv(out / "crispro_opportunities_all.csv")
    clin_rows = load_csv(out / "clinical_data_all.csv")
    b_rows = load_csv(out / "schema_b_master.csv")

    print(f"Loaded: {len(cd_rows)} CD hits, {len(opp_rows)} CrisPRO opps, {len(clin_rows)} clinical entries")

    top_cd_hits(cd_rows, n=10)
    top_crispro_opps(opp_rows, opp_type="biomarker_stratification_gap", n=10)
    clinical_data_by_tumor(clin_rows, tumor="pancreatic")
    company_frequency(b_rows)


if __name__ == "__main__":
    main()
