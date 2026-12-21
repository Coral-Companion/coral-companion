"""Unit tests for BoundingBoxCropper.crop() (pure CPU, no external deps).

Covers average, edge, and error cases using synthetic NumPy images.
"""

import numpy as np
import pytest

from app.cropping.cropper import BoundingBoxCropper
from app.domain.models import BoundingBox, Point, Segment


def _make_segment(bbox: BoundingBox, polygon: list[Point] | None = None) -> Segment:
    if polygon is None:
        polygon = [
            Point(bbox.x, bbox.y),
            Point(bbox.x + bbox.width, bbox.y),
            Point(bbox.x + bbox.width, bbox.y + bbox.height),
            Point(bbox.x, bbox.y + bbox.height),
        ]
    return Segment(
        id=0,
        polygon=polygon,
        bbox=bbox,
        predictedIoU=0.8,
        stabilityScore=0.9,
    )


def _make_rgb_image(
    width: int = 100, height: int = 100, color: int = 128
) -> np.ndarray:
    return np.full((height, width, 3), color, dtype=np.uint8)


class TestBoundingBoxCropperCrop:
    """BoundingBoxCropper.crop() creates a padded square crop around segments."""

    def test_average_case_centered_segment(self):
        """Single segment in the middle of a 100x100 image -> square crop."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        segment = _make_segment(BoundingBox(x=40, y=40, width=20, height=20))
        result = cropper.crop(image, [segment])
        assert result.crop.shape[0] == result.crop.shape[1]  # square
        assert result.crop.shape[0] > 0

    def test_average_case_multiple_segments(self):
        """Two segments -> crop covers both."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        seg1 = _make_segment(BoundingBox(x=20, y=20, width=10, height=10))
        seg2 = _make_segment(BoundingBox(x=60, y=60, width=10, height=10))
        result = cropper.crop(image, [seg1, seg2])
        assert result.crop.shape[0] == result.crop.shape[1]
        assert result.content_box.x == 20
        assert result.content_box.y == 20
        assert result.content_box.x2 == 70
        assert result.content_box.y2 == 70

    def test_average_case_custom_padding_ratio(self):
        """Custom padding_ratio changes padding amount."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        segment = _make_segment(BoundingBox(x=40, y=40, width=20, height=20))
        result_small = cropper.crop(image, [segment], padding_ratio=0.0)
        result_large = cropper.crop(image, [segment], padding_ratio=0.5)
        assert result_large.crop.shape[0] > result_small.crop.shape[0]

    def test_edge_segment_at_image_edge(self):
        """Edge: segment touches image edge -> crop is clamped/padded."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        segment = _make_segment(BoundingBox(x=0, y=0, width=20, height=20))
        result = cropper.crop(image, [segment])
        assert result.crop.shape[0] == result.crop.shape[1]

    def test_edge_segment_beyond_image_bounds(self):
        """Edge: segment bbox extends beyond image -> zero-padding applied."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        segment = _make_segment(BoundingBox(x=90, y=90, width=30, height=30))
        result = cropper.crop(image, [segment])
        # Padded regions should be black (0)
        assert np.any(result.crop == 0)

    def test_error_case_empty_image_raises(self):
        """Error: None image -> ValueError."""
        cropper = BoundingBoxCropper()
        with pytest.raises(ValueError, match="Image is empty"):
            cropper.crop(
                None, [_make_segment(BoundingBox(x=0, y=0, width=10, height=10))]
            )

    def test_error_case_empty_array_image_raises(self):
        """Error: empty np.ndarray image -> ValueError."""
        cropper = BoundingBoxCropper()
        with pytest.raises(ValueError, match="Image is empty"):
            cropper.crop(
                np.array([]),
                [_make_segment(BoundingBox(x=0, y=0, width=10, height=10))],
            )

    def test_error_case_no_segments_raises(self):
        """Error: empty segments list -> ValueError."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        with pytest.raises(ValueError, match="No segments supplied"):
            cropper.crop(image, [])

    def test_error_case_segment_with_none_bbox_raises(self):
        """Error: segment with None bbox -> ValueError."""
        cropper = BoundingBoxCropper()
        image = _make_rgb_image(100, 100)
        segment = Segment(
            id=0,
            polygon=[Point(0, 0), Point(10, 0), Point(10, 10), Point(0, 10)],
            bbox=None,  # type: ignore[arg-type]
            predictedIoU=0.8,
            stabilityScore=0.9,
        )
        with pytest.raises(ValueError, match="Segment has no bounding box"):
            cropper.crop(image, [segment])
