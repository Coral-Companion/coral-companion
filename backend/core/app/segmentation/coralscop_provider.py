from __future__ import annotations

import logging
import os

import httpx
from fastapi import HTTPException, status
from pydantic import ValidationError

from app.persistence.storage import decode_image_bytes
from app.segmentation.fixture_exporter import export_segmentation_fixture
from app.segmentation.models import SegmentationResult
from app.segmentation.segmentation_provider import SegmentationProvider
from app.utils.env import env_bool

SEGMENTATION_WORKER_URL = os.getenv("SEGMENTATION_WORKER_URL", "http://localhost:8001")
MODAL_KEY = os.getenv("MODAL_KEY", "")
MODAL_SECRET = os.getenv("MODAL_SECRET", "")
PRODUCE_FIXTURES = env_bool("PRODUCE_FIXTURES")


class CoralScopProvider(SegmentationProvider):
    """Calls segmentation service."""

    def __init__(self, base_url: str = SEGMENTATION_WORKER_URL):
        self.base_url = base_url.rstrip("/")
        self.logger = logging.getLogger("uvicorn.error")

    async def segment(
        self,
        image: bytes,
        image_filename: str,
        layers: int = 0,
        points_per_side: int = 10,
        points_per_batch: int = 32,
    ) -> SegmentationResult:
        """
        Sends raw image bytes as multipart/form-data to the segmentation worker
        and returns the parsed SegmentationResult schema.
        """
        url = f"{self.base_url}/api/segment"
        files = {"file": (image_filename, image, "image/jpeg")}
        data = {
            "layers": str(layers),
            "points_per_side": str(points_per_side),
            "points_per_batch": str(points_per_batch),
        }
        timeout = httpx.Timeout(480.0, connect=10.0)
        headers = {
            "Modal-Key": MODAL_KEY,
            "Modal-Secret": MODAL_SECRET,
        }

        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(
                    url,
                    files=files,
                    data=data,
                    headers=headers,
                )
                response.raise_for_status()
                response_json = response.json()
                result = SegmentationResult.model_validate(response_json["result"])

            except ValidationError as e:
                self.logger.exception("Validation error after segmentation", e)
                raise

            except httpx.ConnectError as e:
                self.logger.error(
                    f"Could not connect to segmentation worker at {self.base_url}"
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Segmentation worker service is currently unreachable.",
                ) from e

            except httpx.HTTPStatusError as e:
                self.logger.error(
                    f"Segmentation worker returned error: {e.response.text}"
                )
                raise HTTPException(
                    status_code=e.response.status_code,
                    detail=f"Segmentation worker failed: {e.response.text}",
                ) from e

            except httpx.RequestError as e:
                self.logger.error(f"Request error calling ML worker: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Error communicating with segmentation service.",
                ) from e

        if PRODUCE_FIXTURES:
            try:
                image_array = decode_image_bytes(image)
                export_segmentation_fixture(
                    image_array, image_filename, result.segments
                )
            except Exception as e:
                self.logger.exception(f"Segmentation failed writing fixture. {str(e)}")
                # no need to raise, this is not critical

        return result
