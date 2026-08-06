"""Shared RoB 2 evaluation metrics for D1-D5 and Overall judgments.

Operates on plain label lists. It has no knowledge of CSV files, the
database, or run records, so Stage 3 (historical Taneri ChatGPT judgments)
and Stage 6 (Clear-BIAS run judgments) call these functions unchanged.
"""

from sklearn.metrics import cohen_kappa_score

LABELS = ("low", "some_concerns", "high")
DOMAINS = ("d1", "d2", "d3", "d4", "d5", "overall")


def confusion_matrix(reference, predicted, labels=LABELS):
    index = {label: i for i, label in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for ref, pred in zip(reference, predicted):
        matrix[index[ref]][index[pred]] += 1
    return matrix


def accuracy(reference, predicted):
    n = len(reference)
    correct = sum(1 for ref, pred in zip(reference, predicted) if ref == pred)
    return correct / n


def quadratic_weighted_kappa(reference, predicted, labels=LABELS):
    return cohen_kappa_score(reference, predicted, labels=list(labels), weights="quadratic")


def one_vs_rest_stats(reference, predicted, labels=LABELS):
    stats = {}
    for label in labels:
        tp = sum(1 for r, p in zip(reference, predicted) if r == label and p == label)
        fn = sum(1 for r, p in zip(reference, predicted) if r == label and p != label)
        fp = sum(1 for r, p in zip(reference, predicted) if r != label and p == label)
        tn = sum(1 for r, p in zip(reference, predicted) if r != label and p != label)
        stats[label] = {
            "sensitivity": tp / (tp + fn) if (tp + fn) else None,
            "specificity": tn / (tn + fp) if (tn + fp) else None,
            "ppv": tp / (tp + fp) if (tp + fp) else None,
            "npv": tn / (tn + fn) if (tn + fn) else None,
        }
    return stats


def compute_metrics(reference, predicted, labels=LABELS):
    """Compute kappa, accuracy, confusion matrix, and one-vs-rest stats.

    `reference` is the human/gold label list, `predicted` is the AI label
    list. Kappa and accuracy are symmetric in the two arguments; sensitivity,
    specificity, PPV, and NPV are not, so the order must not be swapped.
    """
    return {
        "kappa": quadratic_weighted_kappa(reference, predicted, labels),
        "accuracy": accuracy(reference, predicted),
        "confusion_matrix": confusion_matrix(reference, predicted, labels),
        "per_class": one_vs_rest_stats(reference, predicted, labels),
    }
