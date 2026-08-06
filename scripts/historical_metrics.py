"""Stage 3 -- historical Taneri ChatGPT judgments measured against the
human Cochrane judgments in taneri_cases.csv.

Reads the CSV directly. Writes nothing to the database and creates no run.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.evaluation import historical  # noqa: E402

CSV_PATH = ROOT / "data" / "datasets" / "taneri" / "processed" / "taneri_cases.csv"


def print_domain(domain, result):
    print(f"=== {domain.upper()} ===")
    print(f"kappa (quadratic weighted): {result['kappa']:.4f}")
    print(f"accuracy: {result['accuracy']:.4f}")
    print("confusion matrix (rows=human, cols=taneri_gpt; order low/some_concerns/high):")
    for row in result["confusion_matrix"]:
        print(" ", row)
    print("one-vs-rest per class:")
    for label, stats in result["per_class"].items():
        print(f"  {label}: sensitivity={stats['sensitivity']:.4f} "
              f"specificity={stats['specificity']:.4f} "
              f"ppv={stats['ppv']:.4f} npv={stats['npv']:.4f}")
    print()


def main():
    rows = historical.load_rows(CSV_PATH)
    results = historical.compute_historical_metrics(rows)
    for domain, result in results.items():
        print_domain(domain, result)


if __name__ == "__main__":
    main()
