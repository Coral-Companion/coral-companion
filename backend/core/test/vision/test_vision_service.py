"""Unit tests for VisionService (pure CPU, OpenCV/NumPy, no external deps).

Covers average, edge, and error cases using synthetic NumPy images.
"""

import numpy as np
import pytest

from app.vision.vision_service import VisionService
from app.domain.models import Segment, BoundingBox, Point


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


def _make_rgb_image(width: int = 64, height: int = 64, color: int = 128) -> np.ndarray:
    return np.full((height, width, 3), color, dtype=np.uint8)


class TestVisionServiceMask:
    """VisionService.mask() -> RGBA image with alpha channel from segment polygons."""

    def test_average_case_single_segment(self):
        """Single segment -> masked image is RGBA, alpha=255 inside polygon."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        segment = _make_segment(BoundingBox(x=10, y=10, width=20, height=20))
        result = service.mask(image, [segment])
        assert result.masked_image.shape == (64, 64, 4)
        # Inside the polygon, alpha should be 255
        assert result.masked_image[15, 15, 3] == 255
        # Outside the polygon, alpha should be 0
        assert result.masked_image[5, 5, 3] == 0

    def test_edge_empty_segments(self):
        """Edge: no segments -> all alpha is 0 (fully transparent)."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        result = service.mask(image, [])
        assert result.masked_image.shape == (64, 64, 4)
        assert np.all(result.masked_image[:, :, 3] == 0)

    def test_edge_outside_mask_is_black(self):
        """Edge: area outside mask has alpha 0 and RGB set to 0."""
        service = VisionService()
        image = _make_rgb_image(64, 64, color=200)
        segment = _make_segment(BoundingBox(x=10, y=10, width=20, height=20))
        result = service.mask(image, [segment])
        # Outside mask: RGB should be 0
        assert np.all(result.masked_image[5, 5, :3] == 0)
        # Inside mask: RGB should be preserved
        assert np.all(result.masked_image[15, 15, :3] == 200)


class TestVisionServiceRotateImage:
    """VisionService.rotate_image() rotates by 0/90/180/270 degrees."""

    def test_average_case_angle_zero(self):
        """Angle 0 returns a copy of the original image."""
        service = VisionService()
        image = _make_rgb_image(64, 64, color=100)
        result = service.rotate_image(image, 0)
        assert np.array_equal(result, image)

    def test_average_case_angle_90(self):
        """Angle 90 rotates clockwise; dimensions swap."""
        service = VisionService()
        image = np.zeros((10, 20, 3), dtype=np.uint8)
        image[2, 5] = [255, 0, 0]
        result = service.rotate_image(image, 90)
        assert result.shape == (20, 10, 3)

    def test_average_case_angle_180(self):
        """Angle 180 rotates upside down; dimensions unchanged."""
        service = VisionService()
        image = _make_rgb_image(20, 10, color=50)
        result = service.rotate_image(image, 180)
        assert result.shape == (10, 20, 3)

    def test_average_case_angle_270(self):
        """Angle 270 rotates counter-clockwise; dimensions swap."""
        service = VisionService()
        image = np.zeros((10, 20, 3), dtype=np.uint8)
        result = service.rotate_image(image, 270)
        assert result.shape == (20, 10, 3)


class TestVisionServiceApplyUnderwaterCorrections:
    """VisionService.apply_underwater_corrections() -> same shape, preserves alpha."""

    def test_average_case_rgb_image(self):
        """RGB input -> RGB output, same shape."""
        service = VisionService()
        image = _make_rgb_image(64, 64, color=100)
        result = service.apply_underwater_corrections(image)
        assert result.shape == (64, 64, 3)
        assert result.dtype == np.uint8

    def test_edge_rgba_image_preserves_alpha(self):
        """Edge: RGBA input -> RGBA output, alpha channel preserved."""
        service = VisionService()
        image = np.full((64, 64, 4), 100, dtype=np.uint8)
        image[:, :, 3] = 200  # alpha = 200
        result = service.apply_underwater_corrections(image)
        assert result.shape == (64, 64, 4)
        assert np.all(result[:, :, 3] == 200)

    def test_error_case_empty_image_raises(self):
        """Error: None image -> ValueError."""
        service = VisionService()
        with pytest.raises(ValueError, match="Empty image matrix"):
            service.apply_underwater_corrections(None)  # type: ignore[arg-type]

    def test_error_case_empty_array_raises(self):
        """Error: empty np.ndarray -> ValueError."""
        service = VisionService()
        with pytest.raises(ValueError, match="Empty image matrix"):
            service.apply_underwater_corrections(np.array([]))


class TestVisionServiceDrawMask:
    """VisionService.draw_mask() -> red overlay on image."""

    def test_average_case_rgb_image(self):
        """RGB image + binary mask -> red overlay blended with alpha 0.7."""
        service = VisionService()
        image = _make_rgb_image(64, 64, color=100)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[20:40, 20:40] = 255
        result = service.draw_mask(image, mask, alpha=0.7)
        assert result.shape == (64, 64, 3)
        # Masked pixels should be reddish (B channel high)
        assert result[30, 30, 2] > 100  # B channel elevated
        # Unmasked pixels unchanged
        assert np.all(result[5, 5] == 100)

    def test_edge_grayscale_image(self):
        """Edge: 2D grayscale image is converted to BGR first."""
        service = VisionService()
        image = np.full((64, 64), 100, dtype=np.uint8)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[10:20, 10:20] = 255
        result = service.draw_mask(image, mask, alpha=0.5)
        assert result.shape == (64, 64, 3)

    def test_error_case_invalid_alpha_raises(self):
        """Error: alpha > 1.0 -> ValueError."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        mask = np.zeros((64, 64), dtype=np.uint8)
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            service.draw_mask(image, mask, alpha=1.5)

    def test_error_case_alpha_negative_raises(self):
        """Error: alpha < 0 -> ValueError."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        mask = np.zeros((64, 64), dtype=np.uint8)
        with pytest.raises(ValueError, match="Alpha must be between 0 and 1"):
            service.draw_mask(image, mask, alpha=-0.1)

    def test_error_case_mask_dimension_mismatch_raises(self):
        """Error: mask shape != image shape -> ValueError."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        mask = np.zeros((32, 32), dtype=np.uint8)
        with pytest.raises(ValueError, match="Mask dimensions must match"):
            service.draw_mask(image, mask)

    def test_error_case_invalid_image_ndim_raises(self):
        """Error: 4D image -> ValueError."""
        service = VisionService()
        image = np.zeros((10, 10, 10, 3), dtype=np.uint8)
        mask = np.zeros((10, 10), dtype=np.uint8)
        with pytest.raises(ValueError, match="Image must have shape"):
            service.draw_mask(image, mask)


class TestVisionServiceFindFeretDiameter:
    """VisionService.find_feret_diameter() -> max distance between convex hull points."""

    def test_average_case_square_polygon(self):
        """Square polygon -> feret diameter is diagonal length."""
        service = VisionService()
        polygon = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.float32)
        hull, pa, pb, diameter = service.find_feret_diameter(polygon)
        assert diameter == pytest.approx(np.sqrt(200), abs=1e-6)  # ~14.14

    def test_edge_line_polygon(self):
        """Edge: two points -> feret diameter is distance between them."""
        service = VisionService()
        polygon = np.array([[0, 0], [5, 0]], dtype=np.float32)
        hull, pa, pb, diameter = service.find_feret_diameter(polygon)
        assert diameter == pytest.approx(5.0, abs=1e-6)

    def test_error_case_single_point_raises(self):
        """Error: single point -> convex hull < 2 points -> ValueError."""
        service = VisionService()
        polygon = np.array([[5, 5]], dtype=np.float32)
        with pytest.raises(ValueError, match="invalid convex hull"):
            service.find_feret_diameter(polygon)

    def test_error_case_empty_polygon_raises(self):
        """Error: empty polygon -> ValueError."""
        service = VisionService()
        polygon = np.array([], dtype=np.float32).reshape(0, 2)
        with pytest.raises(ValueError, match="invalid convex hull"):
            service.find_feret_diameter(polygon)


class TestVisionServiceRotateImageEdgeCases:
    """Additional edge cases for rotate_image."""

    def test_error_case_unsupported_angle_raises(self):
        """Error: angle 45 -> ValueError."""
        service = VisionService()
        image = _make_rgb_image(64, 64)
        with pytest.raises(ValueError, match="Unsupported rotation angle"):
            service.rotate_image(image, 45)
