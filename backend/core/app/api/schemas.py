import json
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.domain.models import BoundingBox, ObservationCandidate, Point, Segment
from app.domain.survey import Survey
from app.persistence.storage import get_url_from_key
from app.segmentation.models import SegmentationResult


class SurveyCreate(BaseModel):
    name: str
    timestamp: datetime
    diveSite: str

    def to_domain(self) -> Survey:
        return Survey(name=self.name, timestamp=self.timestamp, dive_site=self.diveSite)


class ObservationComparisonRequest(BaseModel):
    observationIds: list[UUID]


def parse_segments_form_data(segments_json_str: str) -> list[Segment]:
    """
    Helper to parse stringified JSON from multipart/form-data into Domain models.
    """
    try:
        payload = json.loads(segments_json_str)
        segments_data = payload.get("selectedSegments", [])
        return [
            Segment(
                id=seg["id"],
                bbox=BoundingBox(
                    x=seg["bbox"]["x"],
                    y=seg["bbox"]["y"],
                    width=seg["bbox"]["width"],
                    height=seg["bbox"]["height"],
                ),
                polygon=[Point(x=p[0], y=p[1]) for p in seg["polygon"]],
                predictedIoU=seg["predictedIoU"],
                stabilityScore=seg["stabilityScore"],
            )
            for seg in segments_data
        ]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise ValueError(f"Invalid segments payload provided: {str(e)}") from e


class ImageDimensionsResponse(BaseModel):
    height: int
    width: int


class BoundingBoxResponse(BaseModel):
    x: int
    y: int
    width: int
    height: int


class SegmentResponse(BaseModel):
    id: str
    bbox: BoundingBoxResponse
    polygon: list[tuple[int, int]]
    predictedIoU: float
    stabilityScore: float


class ObservationCandidateResponse(BaseModel):
    id: UUID
    coralId: UUID
    coralName: str
    surveyDate: datetime
    visualSimilarity: float
    diveSite: str
    imageUrl: str

    @classmethod
    def from_domain(
        cls, candidate: ObservationCandidate
    ) -> "ObservationCandidateResponse":
        return cls(
            id=candidate.observation.id,
            coralId=candidate.observation.id,
            coralName=candidate.observation.coral_name,
            surveyDate=candidate.observation.survey.timestamp,
            visualSimilarity=candidate.similarity,
            diveSite=candidate.observation.dive_site,
            imageUrl=get_url_from_key(candidate.observation.cropped_image_key),
        )


class ImageUploadResponse(BaseModel):
    image: ImageDimensionsResponse
    segments: list[SegmentResponse]
    observationCandidates: list[ObservationCandidateResponse]

    @classmethod
    def from_domain(
        cls, result: SegmentationResult, candidates: list[ObservationCandidate]
    ) -> "ImageUploadResponse":
        return cls(
            image=ImageDimensionsResponse(
                height=result.image_height, width=result.image_width
            ),
            segments=[
                SegmentResponse(
                    id=str(segment.id),
                    bbox=BoundingBoxResponse(
                        x=segment.bbox.x,
                        y=segment.bbox.y,
                        width=segment.bbox.width,
                        height=segment.bbox.height,
                    ),
                    polygon=[(point.x, point.y) for point in segment.polygon],
                    predictedIoU=segment.predictedIoU,
                    stabilityScore=segment.stabilityScore,
                )
                for segment in result.segments
            ],
            observationCandidates=[
                ObservationCandidateResponse.from_domain(c) for c in candidates
            ],
        )


class IdentifyResponse(BaseModel):
    candidates: list[ObservationCandidateResponse]


class ConfirmCoralResponse(BaseModel):
    observationId: UUID


class CreateSurveyResponse(BaseModel):
    surveyId: UUID
