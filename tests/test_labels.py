"""Tests for choosing which zone names fit."""

from ..labels import LabelBox, pick_labels


def test_overlapping_labels_keep_the_important_one() -> None:
    boxes = [LabelBox("a", 0, 2, 0, 1, 1), LabelBox("b", 1, 3, 0, 1, 5),
             LabelBox("c", 4, 5, 0, 1, 0)]
    assert pick_labels(boxes) == {"b", "c"}


def test_equal_labels_keep_the_first() -> None:
    boxes = [LabelBox("a", 0, 2, 0, 1, 1), LabelBox("b", 1, 3, 0, 1, 1)]
    assert pick_labels(boxes) == {"a"}
