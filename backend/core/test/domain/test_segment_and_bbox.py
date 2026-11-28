"""Unit tests for Segment.score() and BoundingBox properties (pure domain logic).

Covers average, edge, and error cases with no external dependencies.
"""

import pytest

from app.domain.models import Segment, BoundingBox, Point


# ---------------------------------------------------------------------------
# Segment.score()
# ---------------------------------------------------------------------------


class TestSegmentScore:
    """Segment.score() = bbox.width * bbox.height * predictedIoU."""

    def test_average_case(self):
        """Typical segment: area 100, IoU 0.8 -> score 80.0."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(10, 0), Point(10, 10), Point(0, 10)],
            bbox=BoundingBox(x=0, y=0, width=10, height=10),
            predictedIoU=0.8,
            stabilityScore=0.9,
        )
        assert segment.score() == pytest.approx(80.0)

    def test_score_zero_when_iou_is_zero(self):
        """Edge: predictedIoU of 0 yields score 0 regardless of area."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(10, 0), Point(10, 10), Point(0, 10)],
            bbox=BoundingBox(x=0, y=0, width=10, height=10),
            predictedIoU=0.0,
            stabilityScore=0.9,
        )
        assert segment.score() == 0.0

    def test_score_equals_area_when_iou_is_one(self):
        """Edge: predictedIoU of 1.0 yields score equal to bbox area."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(5, 0), Point(5, 5), Point(0, 5)],
            bbox=BoundingBox(x=3, y=7, width=5, height=5),
            predictedIoU=1.0,
            stabilityScore=1.0,
        )
        assert segment.score() == pytest.approx(25.0)

    def test_score_zero_when_width_is_zero(self):
        """Edge: zero-width bbox yields score 0."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(0, 0), Point(0, 10), Point(0, 10)],
            bbox=BoundingBox(x=0, y=0, width=0, height=10),
            predictedIoU=0.8,
            stabilityScore=0.9,
        )
        assert segment.score() == 0.0

    def test_score_zero_when_height_is_zero(self):
        """Edge: zero-height bbox yields score 0."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(10, 0), Point(10, 0), Point(0, 0)],
            bbox=BoundingBox(x=0, y=0, width=10, height=0),
            predictedIoU=0.8,
            stabilityScore=0.9,
        )
        assert segment.score() == 0.0

    def test_score_with_negative_predicted_iou(self):
        """Edge: negative predictedIoU yields negative score (no validation in model)."""
        segment = Segment(
            id=1,
            polygon=[Point(0, 0), Point(10, 0), Point(10, 10), Point(0, 10)],
            bbox=BoundingBox(x=0, y=0, width=10, height=10),
            predictedIoU=-0.5,
            stabilityScore=0.9,
        )
        assert segment.score() == pytest.approx(-50.0)


# ---------------------------------------------------------------------------
# BoundingBox properties
# ---------------------------------------------------------------------------


class TestBoundingBoxProperties:
    """BoundingBox.x2, y2, center derived properties."""

    def test_average_case_x2_y2_center(self):
        """Typical box at (10, 20) size 30x40."""
        box = BoundingBox(x=10, y=20, width=30, height=40)
        assert box.x2 == 40
        assert box.y2 == 60
        assert box.center == (25.0, 40.0)

    def test_zero_size_box(self):
        """Edge: zero width/height -> x2 == x, y2 == y, center == (x, y)."""
        box = BoundingBox(x=5, y=5, width=0, height=0)
        assert box.x2 == 5
        assert box.y2 == 5
        assert box.center == (5.0, 5.0)

    def test_negative_coordinates(self):
        """Edge: negative x/y (possible after padding in cropper)."""
        box = BoundingBox(x=-10, y=-5, width=20, height=15)
        assert box.x2 == 10
        assert box.y2 == 10
        assert box.center == (0.0, 2.5)

    def test_single_pixel_box(self):
        """Edge: 1x1 box."""
        box = BoundingBox(x=100, y=200, width=1, height=1)
        assert box.x2 == 101
        assert box.y2 == 201
        assert box.center == (100.5, 200.5)
