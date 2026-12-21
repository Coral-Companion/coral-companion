from dataclasses import dataclass

import numpy as np

from app.domain.models import BoundingBox


@dataclass
class CropResult:
    crop: np.ndarray

    content_box: BoundingBox
    square_box: BoundingBox

    padding: int
