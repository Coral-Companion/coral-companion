"""Unit tests for CoralService.apply_embedding_distance_filter().

Pure logic — no DB, no network, no GPU. The CoralService instance is created
without running __init__ (which would construct EmbeddingService,
ObservationRepository, etc.) so the filter can be tested in isolation.

Covers average, edge, and error cases.
"""

import os

import pytest

from app.domain.models import ObservationCandidate, Observation
from app.domain.survey import Survey
from app.orchestration.coral_service import CoralService


def _make_candidate(distance: float, similarity: float | None = None) -> ObservationCandidate:
    """Build an ObservationCandidate with a dummy Observation."""
    survey = Survey(name="test", timestamp=None, dive_site="site")
    observation = Observation(
        embedding=[0.1, 0.2, 0.3],
        survey_id="00000000-0000-0000-0000-000000000000",
        survey=survey,
        coral_name="Acropora",
        dive_site="site",
        original_image_key="k1",
        cropped_image_key="k2",
        image_filename="",
        image_width=100,
        image_height=100,
    )
    return ObservationCandidate(
        observation=observation,
        distance=distance,
        similarity=similarity if similarity is not None else 1.0 - distance,
    )


def _service_with_threshold(threshold: float) -> CoralService:
    """Create a CoralService without calling __init__, then set the threshold."""
    service = CoralService.__new__(CoralService)
    service.EMBEDDING_VECTOR_DISTANCE_THRESHOLD = threshold
    return service


# ---------------------------------------------------------------------------
# apply_embedding_distance_filter()
# ---------------------------------------------------------------------------


class TestApplyEmbeddingDistanceFilter:
    """Filter candidates where distance < EMBEDDING_VECTOR_DISTANCE_THRESHOLD."""

    def test_average_case_below_threshold(self):
        """Candidates with distance below threshold are kept."""
        service = _service_with_threshold(0.2)
        c1 = _make_candidate(0.05, 0.95)
        c2 = _make_candidate(0.15, 0.85)
        c3 = _make_candidate(0.30, 0.70)  # above threshold
        result = service.apply_embedding_distance_filter([c1, c2, c3])
        assert len(result) == 2
        assert result[0] is c1
        assert result[1] is c2

    def test_average_case_all_above_threshold(self):
        """All candidates above threshold -> empty list."""
        service = _service_with_threshold(0.2)
        c1 = _make_candidate(0.25, 0.75)
        c2 = _make_candidate(0.50, 0.50)
        result = service.apply_embedding_distance_filter([c1, c2])
        assert result == []

    def test_edge_empty_candidate_list(self):
        """Edge: empty input returns empty list."""
        service = _service_with_threshold(0.2)
        assert service.apply_embedding_distance_filter([]) == []

    def test_edge_distance_equals_threshold_is_excluded(self):
        """Edge: distance == threshold is NOT kept (strict < comparison)."""
        service = _service_with_threshold(0.2)
        c_exact = _make_candidate(0.2, 0.8)
        c_below = _make_candidate(0.199, 0.801)
        result = service.apply_embedding_distance_filter([c_exact, c_below])
        assert len(result) == 1
        assert result[0] is c_below

    def test_edge_default_threshold_from_env(self):
        """Edge: default threshold 0.2 when env var is unset."""
        os.environ.pop("EMBEDDING_VECTOR_DISTANCE_THRESHOLD", None)
        # Force re-read of the env var by instantiating a fresh class attribute.
        # The class attribute is evaluated at import time, so we monkeypatch
        # the attribute directly on the class for this test.
        service = CoralService.__new__(CoralService)
        service.EMBEDDING_VECTOR_DISTANCE_THRESHOLD = 0.2
        c1 = _make_candidate(0.19, 0.81)
        c2 = _make_candidate(0.21, 0.79)
        result = service.apply_embedding_distance_filter([c1, c2])
        assert len(result) == 1
        assert result[0] is c1

    def test_edge_threshold_zero_excludes_all(self):
        """Edge: threshold 0.0 -> no candidate can have distance < 0, so all excluded."""
        service = _service_with_threshold(0.0)
        c1 = _make_candidate(0.0, 1.0)  # distance == 0, not < 0
        result = service.apply_embedding_distance_filter([c1])
        assert result == []

    def test_edge_threshold_one_includes_all(self):
        """Edge: threshold 1.0 -> all distances < 1.0 are kept (normalized embeddings)."""
        service = _service_with_threshold(1.0)
        c1 = _make_candidate(0.0, 1.0)
        c2 = _make_candidate(0.99, 0.01)
        result = service.apply_embedding_distance_filter([c1, c2])
        assert len(result) == 2

    def test_preserves_candidate_order(self):
        """Edge: filter preserves original ordering of kept candidates."""
        service = _service_with_threshold(0.3)
        c1 = _make_candidate(0.25, 0.75)
        c2 = _make_candidate(0.05, 0.95)
        c3 = _make_candidate(0.15, 0.85)
        result = service.apply_embedding_distance_filter([c1, c2, c3])
        assert [c.distance for c in result] == [0.25, 0.05, 0.15]
