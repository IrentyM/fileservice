import uuid

import pytest
from pydantic import ValidationError

from app.schemas.api import SelectionMode, StatisticsRequest


def test_selected_mode_requires_ids() -> None:
    with pytest.raises(ValidationError):
        StatisticsRequest(selection_mode=SelectionMode.SELECTED)


def test_all_mode_accepts_exclusions() -> None:
    excluded = uuid.uuid4()
    request = StatisticsRequest(selection_mode=SelectionMode.ALL, excluded_ids=[excluded])
    assert request.excluded_ids == [excluded]
