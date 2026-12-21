from sqlmodel import SQLModel

from app.api.models import ObservationSummary
from app.domain.models import Metric


class ObservationComparison(SQLModel):
    
    baseline: ObservationSummary | None
    observation: ObservationSummary
    metrics: list[Metric]