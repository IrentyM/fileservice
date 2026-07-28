import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db

DbSession = Annotated[Session, Depends(get_db)]


def request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", uuid.uuid4()))
