"""Segmentation-dependent tests using FixtureProvider + dev_fixtures.

No GPU, no network. Sets SEGMENTATION_PROVIDER=fixture so CoralSCOP is not used.
Tests average, edge, and error cases for segment_image() and provider_factory().
"""

import asyncio
import pathlib

import pytest

from app.orchestration.coral_service import CoralService
from app.segmentation.fixture_provider import FixtureProvider
from app.segmentation.models import SegmentationResult
from app.segmentation.provider_factory import get_segmentation_provider

FIXTURES_DIR = pathlib.Path(__file__).parents[2] / "dev_fixtures"


def _fixture_image_bytes(coral_name: str, image_name: str) -> bytes:
    path = FIXTURES_DIR / coral_name / image_name
    return path.read_bytes()


# ---------------------------------------------------------------------------
# CoralService.segment_image() with FixtureProvider
# ---------------------------------------------------------------------------


class TestCoralServiceSegmentImageFixture:
    """segment_image() using FixtureProvider with real dev_fixtures images."""

    @pytest.fixture(autouse=True)
    def _set_fixture_provider(self, monkeypatch):
        monkeypatch.setenv("SEGMENTATION_PROVIDER", "fixture")

    def _service_with_fixture_segmenter(self) -> CoralService:
        """Create CoralService without __init__ (avoids DB/embedding deps),
        wiring in a FixtureProvider directly."""
        service = CoralService.__new__(CoralService)
        service._segmenter = FixtureProvider()
        return service

    def test_average_case_returns_segments(self):
        """Valid fixture image + filename -> SegmentationResult with segments."""
        service = self._service_with_fixture_segmenter()
        image_bytes = _fixture_image_bytes("islalarga_c001", "20260730_2223.jpg")

        result = asyncio.run(
            service.segment_image(image_bytes, "20260730_2223.jpg")
        )

        assert isinstance(result, SegmentationResult)
        assert result.image_width > 0
        assert result.image_height > 0
        assert len(result.segments) > 0
        assert all(hasattr(s, "bbox") and hasattr(s, "polygon") for s in result.segments)

    def test_average_case_segment_fields_populated(self):
        """Each segment has valid bbox, polygon, predictedIoU, stabilityScore."""
        service = self._service_with_fixture_segmenter()
        image_bytes = _fixture_image_bytes("islalarga_c001", "20260730_2223.jpg")

        result = asyncio.run(
            service.segment_image(image_bytes, "20260730_2223.jpg")
        )

        seg = result.segments[0]
        assert seg.id >= 0
        assert seg.bbox.width > 0
        assert seg.bbox.height > 0
        assert seg.bbox.x >= 0
        assert seg.bbox.y >= 0
        assert len(seg.polygon) >= 3
        assert 0.0 <= seg.predictedIoU <= 1.0
        assert 0.0 <= seg.stabilityScore <= 1.0

    def test_average_case_multiple_segments(self):
        """Fixture image produces at least one segment."""
        service = self._service_with_fixture_segmenter()
        image_bytes = _fixture_image_bytes("islalarga_c001", "20260730_2223.jpg")

        result = asyncio.run(
            service.segment_image(image_bytes, "20260730_2223.jpg")
        )

        assert len(result.segments) >= 1

    def test_edge_fixture_directory_not_found(self, tmp_path):
        """Edge: FixtureProvider with empty dir -> FileNotFoundError on segment."""
        empty_dir = tmp_path / "empty_dir"
        empty_dir.mkdir()
        service = self._service_with_fixture_segmenter()
        service._segmenter = FixtureProvider(fixtures_dir=str(empty_dir))
        image_bytes = b"fake image bytes"

        with pytest.raises(FileNotFoundError, match="Image fixture not found"):
            asyncio.run(
                service.segment_image(image_bytes, "nonexistent.jpg")
            )

    def test_error_case_missing_fixture_file(self):
        """Error: unknown image filename -> FileNotFoundError."""
        service = self._service_with_fixture_segmenter()
        image_bytes = b"fake image bytes"

        with pytest.raises(FileNotFoundError, match="Image fixture not found"):
            asyncio.run(
                service.segment_image(image_bytes, "does_not_exist.jpg")
            )

    def test_error_case_missing_json_fixture(self, tmp_path):
        """Error: image exists but no sidecar JSON -> FileNotFoundError."""
        # Create an image file without a matching .json
        img_path = tmp_path / "orphan.jpg"
        img_path.write_bytes(b"fake image")

        service = self._service_with_fixture_segmenter()
        service._segmenter = FixtureProvider(fixtures_dir=tmp_path)

        with pytest.raises(FileNotFoundError, match="JSON fixture not found"):
            asyncio.run(
                service.segment_image(b"fake image bytes", "orphan.jpg")
            )


# ---------------------------------------------------------------------------
# provider_factory()
# ---------------------------------------------------------------------------


class TestProviderFactory:
    """get_segmentation_provider() returns correct provider based on env var."""

    def test_average_case_fixture_provider(self, monkeypatch):
        """SEGMENTATION_PROVIDER=fixture -> FixtureProvider."""
        monkeypatch.setenv("SEGMENTATION_PROVIDER", "fixture")
        provider = get_segmentation_provider()
        assert isinstance(provider, FixtureProvider)

    def test_error_case_unsupported_provider(self, monkeypatch):
        """Error: unknown provider name -> ValueError."""
        monkeypatch.setenv("SEGMENTATION_PROVIDER", "bogus_provider")
        with pytest.raises(ValueError, match="Unsupported segmentation provider"):
            get_segmentation_provider()
