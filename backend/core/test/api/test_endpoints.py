from io import BytesIO
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.api.main as api_main
from app.api.main import app
from app.domain.models import BoundingBox, ObservationCandidate, Point, Segment
from app.domain.survey import Survey
from app.orchestration.models import ConfirmResult
from app.segmentation.models import SegmentationResult


def _encode_jpeg(image_array: np.ndarray) -> bytes:
    """Encode a numpy image array as JPEG bytes."""
    success, buf = cv2.imencode(".jpg", image_array)
    assert success
    return buf.tobytes()


def _make_upload_image() -> tuple[bytes, str]:
    """Return (jpeg_bytes, filename) for a valid test image."""
    arr = np.zeros((100, 100, 3), dtype=np.uint8)
    arr[30:70, 30:70] = 255  # white square in the middle
    return _encode_jpeg(arr), "test.jpg"


class FakeCoralService:
    """Fake replacement for CoralService module-level instance."""

    def __init__(self):
        self.segment_image_called = False
        self.find_similar_called = False
        self.confirm_called = False
        self.segmentation_result = SegmentationResult(
            image_width=100,
            image_height=100,
            segments=[
                Segment(
                    id=0,
                    polygon=[Point(0, 0), Point(10, 0), Point(10, 10), Point(0, 10)],
                    bbox=BoundingBox(x=0, y=0, width=10, height=10),
                    predictedIoU=0.8,
                    stabilityScore=0.9,
                )
            ],
        )
        self.candidates = []

    async def segment_image(
        self,
        image: bytes,
        filename: str,
        layers: int = 0,
        points_per_side: int = 10,
        points_per_batch: int = 32,
    ) -> SegmentationResult:
        self.segment_image_called = True
        return self.segmentation_result

    def find_similar_observations(
        self, image: np.ndarray, segments: list[Segment]
    ) -> list[ObservationCandidate]:
        """Synchronous — matches how the endpoint calls it (no await)."""
        self.find_similar_called = True
        return self.candidates

    def confirm_observation(
        self,
        image: np.ndarray,
        segments: list[Segment],
        dive_site: str,
        coral_name: str,
        survey_id: str,
    ) -> ConfirmResult:
        self.confirm_called = True
        obs = MagicMock()
        obs.id = uuid4()
        return ConfirmResult(observation=obs)


class FakeComparisonService:
    """Fake replacement for ComparisonService module-level instance."""

    def __init__(self):
        self.comparisons = []

    def compare_observations(self, observation_ids: list[UUID]):
        return self.comparisons


class FakeAnalysisService:
    """Fake replacement for AnalysisService module-level instance."""

    def __init__(self):
        self.visualizations = {
            "sobel": "data:image/png;base64,abc",
            "laplacian": "data:image/png;base64,def",
        }

    def analyse_visually(self, observation_id: UUID):
        return self.visualizations


class FakeSurveyRepository:
    """Fake replacement for SurveyRepository module-level instance."""

    def __init__(self):
        self.saved = None
        self.all_surveys = []

    def save(self, survey):
        self.saved = survey
        survey.id = uuid4()
        self.all_surveys.append(survey)
        return survey

    def find_all(self):
        return self.all_surveys


class FakeObservationRepository:
    """Fake replacement for ObservationRepository module-level instance."""

    def __init__(self):
        self.all_summaries = []
        self.amount_per_session = {}

    def find_all_summaries(self):
        return self.all_summaries

    def find_amount_per_session(self):
        return self.amount_per_session


# ---------------------------------------------------------------------------
# TestClient fixture with monkeypatched services
# ---------------------------------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    """TestClient with all module-level services replaced by fakes."""
    fake_coral = FakeCoralService()
    fake_comparison = FakeComparisonService()
    fake_analysis = FakeAnalysisService()
    fake_survey_repo = FakeSurveyRepository()
    fake_obs_repo = FakeObservationRepository()

    monkeypatch.setattr(api_main, "coral_service", fake_coral)
    monkeypatch.setattr(api_main, "comparison_service", fake_comparison)
    monkeypatch.setattr(api_main, "analysis_service", fake_analysis)
    monkeypatch.setattr(api_main, "survey_repository", fake_survey_repo)
    monkeypatch.setattr(api_main, "observation_repository", fake_obs_repo)

    return (
        TestClient(app, raise_server_exceptions=False),
        fake_coral,
        fake_comparison,
        fake_analysis,
        fake_survey_repo,
        fake_obs_repo,
    )


# ---------------------------------------------------------------------------
# POST /api/upload-coral-image
# ---------------------------------------------------------------------------


class TestUploadCoralImage:
    """POST /api/upload-coral-image"""

    def test_average_case_structure_of_response(self, client):
        """Valid image upload -> 200 with segments and candidates."""
        test_client, fake_coral, *_ = client
        image_bytes, filename = _make_upload_image()

        response = test_client.post(
            "/api/upload-coral-image",
            files={"image": (filename, BytesIO(image_bytes), "image/jpeg")},
        )

        assert response.status_code == 200
        data = response.json()
        assert "image" in data
        assert "segments" in data
        assert "observationCandidates" in data
        assert fake_coral.segment_image_called

    def test_edge_empty_image(self, client):
        """Edge: invalid image bytes -> decode_image_bytes raises ValueError -> 400."""
        test_client, *_ = client

        response = test_client.post(
            "/api/upload-coral-image",
            files={"image": ("test.jpg", BytesIO(b"\x00\x01\x02\x03"), "image/jpeg")},
        )

        assert response.status_code == 400

    def test_error_case_no_file(self, client):
        """Error: no image file -> 422 (FastAPI validation)."""
        test_client, *_ = client

        response = test_client.post("/api/upload-coral-image")
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/identify-by-segments
# ---------------------------------------------------------------------------


class TestIdentifyBySegments:
    """POST /api/identify-by-segments"""

    def test_average_case(self, client):
        """Valid segments + image -> 200 with candidates."""
        test_client, fake_coral, *_ = client
        image_bytes, _ = _make_upload_image()
        segments_json = (
            '{"selectedSegments": [{"id": 0, "bbox": {"x": 0, "y": 0, '
            '"width": 10, "height": 10}, "polygon": [[0, 0], [10, 0], '
            '[10, 10], [0, 10]], "predictedIoU": 0.8, "stabilityScore": 0.9}]}'
        )

        response = test_client.post(
            "/api/identify-by-segments",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
            data={"segments": segments_json},
        )

        assert response.status_code == 200
        assert fake_coral.find_similar_called

    def test_error_case_malformed_segments(self, client):
        """Error: malformed segments JSON -> ValueError -> 400."""
        test_client, *_ = client
        image_bytes, _ = _make_upload_image()

        response = test_client.post(
            "/api/identify-by-segments",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
            data={"segments": "not valid json"},
        )

        assert response.status_code == 400


# ---------------------------------------------------------------------------
# POST /api/confirm-coral
# ---------------------------------------------------------------------------


class TestConfirmCoral:
    """POST /api/confirm-coral"""

    def test_average_case(self, client):
        """Valid confirm request -> 200 with observationId."""
        test_client, fake_coral, *_ = client
        image_bytes, _ = _make_upload_image()
        segments_json = (
            '{"selectedSegments": [{"id": 0, "bbox": {"x": 0, "y": 0, '
            '"width": 10, "height": 10}, "polygon": [[0, 0], [10, 0], '
            '[10, 10], [0, 10]], "predictedIoU": 0.8, "stabilityScore": 0.9}]}'
        )
        survey_id = str(uuid4())

        response = test_client.post(
            "/api/confirm-coral",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
            data={
                "segments": segments_json,
                "diveSite": "Isla Larga",
                "coralName": "Acropora",
                "surveyId": survey_id,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "observationId" in data
        assert fake_coral.confirm_called

    def test_error_case_invalid_survey_id(self, client):
        """Error: invalid surveyId UUID -> 422."""
        test_client, *_ = client
        image_bytes, _ = _make_upload_image()

        response = test_client.post(
            "/api/confirm-coral",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
            data={
                "segments": "[]",
                "diveSite": "Isla Larga",
                "coralName": "Acropora",
                "surveyId": "not-a-uuid",
            },
        )

        assert response.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/surveys + GET /api/surveys
# ---------------------------------------------------------------------------


class TestSurveys:
    """Survey CRUD endpoints."""

    def test_average_case_create_survey(self, client):
        """POST /api/surveys -> 200 with surveyId."""
        test_client, _, _, _, fake_survey_repo, _ = client

        response = test_client.post(
            "/api/surveys",
            json={
                "name": "Survey 1",
                "timestamp": "2026-01-01T00:00:00",
                "diveSite": "Isla Larga",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "surveyId" in data
        assert fake_survey_repo.saved is not None
        assert fake_survey_repo.saved.name == "Survey 1"

    def test_average_case_list_surveys(self, client):
        """GET /api/surveys -> 200 with list of surveys."""
        test_client, _, _, _, fake_survey_repo, fake_obs_repo = client

        from datetime import datetime

        survey = Survey(name="Test", timestamp=datetime(2026, 1, 1), dive_site="Site")
        survey.id = uuid4()
        fake_survey_repo.all_surveys = [survey]
        fake_obs_repo.amount_per_session = {str(survey.id): 3}

        response = test_client.get("/api/surveys")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "Test"
        assert data[0]["diveSite"] == "Site"
        assert data[0]["observationCount"] == 3


# ---------------------------------------------------------------------------
# GET /api/observation-summaries
# ---------------------------------------------------------------------------


class TestObservationSummaries:
    """GET /api/observation-summaries"""

    def test_average_case(self, client):
        """GET /api/observation-summaries -> 200 with list."""
        test_client, _, _, _, _, fake_obs_repo = client

        summary = MagicMock()
        summary.id = uuid4()
        summary.coral_name = "Acropora"
        summary.dive_site = "Isla Larga"
        summary.observed_at = "2026-01-01T00:00:00"
        summary.image_key = "key1"
        summary.survey_name = "Survey 1"
        summary.survey_id = uuid4()
        fake_obs_repo.all_summaries = [summary]

        response = test_client.get("/api/observation-summaries")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1


# ---------------------------------------------------------------------------
# POST /api/observations/comparisons
# ---------------------------------------------------------------------------


class TestComparisons:
    """POST /api/observations/comparisons"""

    def test_average_case(self, client):
        """POST /api/observations/comparisons -> 200 with comparisons."""
        test_client, _, fake_comparison, _, _, _ = client

        fake_comparison.comparisons = [{"id": str(uuid4()), "metrics": []}]

        response = test_client.post(
            "/api/observations/comparisons",
            json={"observationIds": [str(uuid4()), str(uuid4())]},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1


# ---------------------------------------------------------------------------
# GET /api/observations/{id}/metrics/visualizations
# ---------------------------------------------------------------------------


class TestVisualizations:
    """GET /api/observations/{id}/metrics/visualizations"""

    def test_average_case(self, client):
        """GET /api/observations/{id}/metrics/visualizations -> 200 with visualizations."""
        test_client, _, _, fake_analysis, _, _ = client
        obs_id = str(uuid4())

        response = test_client.get(f"/api/observations/{obs_id}/metrics/visualizations")

        assert response.status_code == 200
        data = response.json()
        assert "sobel" in data
        assert "laplacian" in data


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------


class TestErrorHandlers:
    """Global exception handlers."""

    def test_value_error_returns_400(self, client):
        """ValueError in endpoint -> 400 with error message."""
        test_client, fake_coral, *_ = client

        async def raising_segment(
            image, filename, layers=0, points_per_side=10, points_per_batch=32
        ):
            raise ValueError("Something went wrong")

        fake_coral.segment_image = raising_segment

        image_bytes, _ = _make_upload_image()
        response = test_client.post(
            "/api/upload-coral-image",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
        )

        assert response.status_code == 400
        data = response.json()
        assert "error" in data

    def test_unhandled_exception_returns_500(self, client):
        """Unhandled exception -> 500 with generic message."""
        test_client, fake_coral, *_ = client

        async def raising_segment(
            image, filename, layers=0, points_per_side=10, points_per_batch=32
        ):
            raise RuntimeError("Unexpected")

        fake_coral.segment_image = raising_segment

        image_bytes, _ = _make_upload_image()
        response = test_client.post(
            "/api/upload-coral-image",
            files={"image": ("test.jpg", BytesIO(image_bytes), "image/jpeg")},
        )

        assert response.status_code == 500
        data = response.json()
        assert "error" in data
