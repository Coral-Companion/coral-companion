import json

import pytest

from app.api.schemas import parse_segments_form_data
from app.domain.models import BoundingBox, Point, Segment


class TestParseSegmentsFormData:
    """Parse stringified JSON from multipart/form-data into Segment domain models."""

    def _valid_payload(self, n_segments: int = 2) -> str:
        segments = []
        for i in range(n_segments):
            segments.append(
                {
                    "id": i,
                    "bbox": {"x": i * 10, "y": i * 10, "width": 20, "height": 20},
                    "polygon": [[0, 0], [10, 0], [10, 10], [0, 10]],
                    "predictedIoU": 0.8,
                    "stabilityScore": 0.9,
                }
            )
        return json.dumps({"selectedSegments": segments})

    def test_average_case_multiple_segments(self):
        """Valid JSON with two segments returns two Segment objects."""
        payload = self._valid_payload(2)
        segments = parse_segments_form_data(payload)
        assert len(segments) == 2
        assert isinstance(segments[0], Segment)
        assert segments[0].id == 0
        assert segments[0].bbox == BoundingBox(x=0, y=0, width=20, height=20)
        assert segments[0].polygon == [
            Point(0, 0),
            Point(10, 0),
            Point(10, 10),
            Point(0, 10),
        ]
        assert segments[0].predictedIoU == 0.8
        assert segments[0].stabilityScore == 0.9
        assert segments[1].id == 1
        assert segments[1].bbox == BoundingBox(x=10, y=10, width=20, height=20)

    def test_case_single_segment(self):
        """Valid JSON with one segment returns a single-item list."""
        payload = self._valid_payload(1)
        segments = parse_segments_form_data(payload)
        assert len(segments) == 1
        assert segments[0].id == 0

    def test_empty_selected_segments(self):
        """Edge: selectedSegments is an empty list -> returns empty list."""
        payload = json.dumps({"selectedSegments": []})
        assert parse_segments_form_data(payload) == []

    def test_missing_selected_segments_key(self):
        """Edge: no selectedSegments key -> .get default [] -> empty list."""
        payload = json.dumps({"other": "data"})
        assert parse_segments_form_data(payload) == []

    def test_malformed_json_raises_valueerror(self):
        """Error: invalid JSON string raises ValueError."""
        with pytest.raises(ValueError, match="Invalid segments payload provided"):
            parse_segments_form_data("not json at all")

    def test_missing_segment_field_raises_valueerror(self):
        """Error: segment missing required field (e.g. bbox) raises ValueError (KeyError)."""
        payload = json.dumps(
            {
                "selectedSegments": [
                    {
                        "id": 0,
                        "polygon": [[0, 0]],
                        "predictedIoU": 0.8,
                        "stabilityScore": 0.9,
                    }
                ]
            }
        )
        with pytest.raises(ValueError, match="Invalid segments payload provided"):
            parse_segments_form_data(payload)

    def test_invalid_segment_type_raises_valueerror(self):
        """Error: segment with wrong types (e.g. bbox as string) raises ValueError (TypeError)."""
        payload = json.dumps(
            {
                "selectedSegments": [
                    {
                        "id": 0,
                        "bbox": "not-a-dict",
                        "polygon": [[0, 0]],
                        "predictedIoU": 0.8,
                        "stabilityScore": 0.9,
                    }
                ]
            }
        )
        with pytest.raises(ValueError, match="Invalid segments payload provided"):
            parse_segments_form_data(payload)

    def test_empty_string_raises_valueerror(self):
        """Error: empty string is not valid JSON -> ValueError."""
        with pytest.raises(ValueError, match="Invalid segments payload provided"):
            parse_segments_form_data("")

    def test_none_raises_valueerror(self):
        """Error: None input -> TypeError from json.loads -> ValueError."""
        with pytest.raises(ValueError, match="Invalid segments payload provided"):
            parse_segments_form_data(None)  # type: ignore[arg-type]
