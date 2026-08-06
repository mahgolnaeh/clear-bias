from clear_bias.evaluation import metrics

# Hand-computed and cross-checked against sklearn.metrics.cohen_kappa_score directly.
REFERENCE = ["low", "low", "some_concerns", "high", "high"]
PREDICTED = ["low", "some_concerns", "some_concerns", "high", "low"]


def test_confusion_matrix():
    assert metrics.confusion_matrix(REFERENCE, PREDICTED) == [
        [1, 1, 0],
        [0, 1, 0],
        [1, 0, 1],
    ]


def test_accuracy():
    assert metrics.accuracy(REFERENCE, PREDICTED) == 3 / 5


def test_quadratic_weighted_kappa():
    kappa = metrics.quadratic_weighted_kappa(REFERENCE, PREDICTED)
    assert kappa == 2 / 7


def test_sensitivity_and_specificity_for_high():
    stats = metrics.one_vs_rest_stats(REFERENCE, PREDICTED)["high"]
    assert stats["sensitivity"] == 0.5
    assert stats["specificity"] == 1.0
    assert stats["ppv"] == 1.0
    assert stats["npv"] == 0.75


def test_label_orientation_is_not_swappable():
    # Reference and predicted are not interchangeable: swapping them changes
    # sensitivity/specificity/PPV/NPV, so a caller that swaps human and AI
    # labels by mistake gets silently wrong numbers rather than an error.
    correct = metrics.one_vs_rest_stats(REFERENCE, PREDICTED)["high"]
    swapped = metrics.one_vs_rest_stats(PREDICTED, REFERENCE)["high"]

    assert correct["sensitivity"] == 0.5
    assert swapped["sensitivity"] == 1.0
    assert correct["sensitivity"] != swapped["sensitivity"]
