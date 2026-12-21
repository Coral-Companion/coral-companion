from __future__ import annotations

import logging
import os
import uuid
from dataclasses import asdict

import numpy as np
from sqlalchemy.dialects.postgresql import JSONB

from app.cropping.cropper import BoundingBoxCropper
from app.domain.models import ObservationCandidate, Segment
from app.domain.observation import Observation
from app.embedding.embedding import EmbeddingService
from app.orchestration.models import ConfirmResult, IdentifyResult
from app.persistence.observation_repository import ObservationRepository
from app.persistence.storage import upload_image_to_bucket
from app.segmentation.models import SegmentationResult
from app.segmentation.provider_factory import get_segmentation_provider
from app.utils.performance_profiler import performance_stage
from app.vision.vision_service import VisionService


class CoralService:
    """
    Business logic for coral segmentation and identification.
    """

    EMBEDDING_VECTOR_DISTANCE_THRESHOLD = float(
        os.environ.get("EMBEDDING_VECTOR_DISTANCE_THRESHOLD", "0.2")
    )

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
        segmenter=None,
        cropper=None,
        embedding_service=None,
        vision_service=None,
    ) -> None:
        self._segmenter = segmenter or get_segmentation_provider()
        self._cropper = cropper or BoundingBoxCropper()
        self._embedding_service = embedding_service or EmbeddingService()
        self._vision_service = vision_service or VisionService()
        self._observation_repository = observation_repository or ObservationRepository()
        self.logger = logging.getLogger(__name__)

    async def segment_image(
        self,
        image: bytes,
        filename: str,
        layers: int = 0,
        points_per_side: int = 10,
        points_per_batch: int = 32,
    ) -> SegmentationResult:
        """
        Runs CoralSCOP (or fixture provider) to find coral segment(s) in the given picture.

        Returns SegmentationResult.
        """

        with performance_stage("Full Segmentation"):
            result = await self._segmenter.segment(
                image,
                filename,
                layers=layers,
                points_per_side=points_per_side,
                points_per_batch=points_per_batch,
            )

        return result

    def find_similar_observations(
        self, image: np.ndarray, segments: list[Segment]
    ) -> list[ObservationCandidate]:
        """
        Finds similar observations by first calculating the embedding and then comparing it against
        what is stored in the db.
        """

        identify_result = self.identify(image, segments)

        candidates = self._observation_repository.find_similar(
            identify_result.embedding
        )

        return self.apply_embedding_distance_filter(candidates)

    def apply_embedding_distance_filter(self, candidates):
        """
        Filter the given candidates according to configured threshold.
        Can be controlled by environment variable EMBEDDING_VECTOR_DISTANCE_THRESHOLD with values [0..1]
        """

        return [
            candidate
            for candidate in candidates
            if candidate.distance < self.EMBEDDING_VECTOR_DISTANCE_THRESHOLD
        ]

    def identify(self, image: np.ndarray, segments: list[Segment]) -> IdentifyResult:
        """
        Creates one merged crop from the selected segments, masks the crop and
        generates an embedding.
        """
        if not segments:
            raise ValueError("No segments selected.")

        mask_result = self._vision_service.mask(image=image, segments=segments)
        crop_result = self._cropper.crop(
            image=mask_result.masked_image, segments=segments
        )
        original_embedding = self._embedding_service.generate_vector_embedding(
            crop_result.crop
        )

        return IdentifyResult(
            crop=crop_result.crop,
            masked_image=mask_result.masked_image,
            embedding=original_embedding,
            selected_segments=segments,
        )

    def prepare_segments_for_db(self, segments: list[Segment]) -> JSONB:
        return [asdict(segment) for segment in segments]

    def confirm_observation(
        self,
        image: np.ndarray,
        segments: list[Segment],
        dive_site: str,
        coral_name: str,
        survey_id: str,
    ) -> ConfirmResult:

        identifyResult = self.identify(image, segments)

        observation = Observation()
        observation.coral_name = coral_name
        observation.dive_site = dive_site
        observation.embedding = identifyResult.embedding

        path_to_coral_in_bucket = f"sites/{dive_site}/{coral_name}"
        creation_timestamp = observation.created_at
        original_image_key = upload_image_to_bucket(
            image, f"{path_to_coral_in_bucket}/original/{creation_timestamp}"
        )
        observation.image_filename = str(creation_timestamp)
        height, width = image.shape[:2]
        observation.image_height = height
        observation.image_width = width
        observation.original_image_key = original_image_key

        observation.cropped_image_key = upload_image_to_bucket(
            identifyResult.crop,
            f"{path_to_coral_in_bucket}/cropped/{creation_timestamp}",
        )

        observation.survey_id = uuid.UUID(survey_id)

        observation.segments = self.prepare_segments_for_db(segments)

        self._observation_repository.save(observation)

        result = ConfirmResult(observation)
        return result
