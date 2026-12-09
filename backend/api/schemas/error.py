from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Safe error payload returned for unexpected failures."""

    detail: str
