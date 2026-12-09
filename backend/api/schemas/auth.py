from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, SecretStr


class OperatorLoginRequest(BaseModel):
    access_key: SecretStr = Field(min_length=1, max_length=512)


class OperatorLoginResponse(BaseModel):
    session_id: str
    expires_at: datetime


class OperatorSessionResponse(BaseModel):
    authenticated: Literal[True] = True
    auth_mode: Literal["required", "local"]
    expires_at: datetime | None = None
