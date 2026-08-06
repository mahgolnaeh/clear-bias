"""Access to the Taneri source CSV and its historical metrics.

Shared by scripts/historical_metrics.py (Stage 3) and scripts/run_metrics.py
(Stage 6), so the CSV is read and its baseline metrics computed in one
place instead of twice.
"""

import csv

from . import metrics


def load_rows(csv_path):
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compute_historical_metrics(rows):
    """Historical taneri_gpt_* judgments vs. human d1..overall, per domain."""
    return {
        domain: metrics.compute_metrics(
            [row[domain] for row in rows],
            [row[f"taneri_gpt_{domain}"] for row in rows],
        )
        for domain in metrics.DOMAINS
    }
