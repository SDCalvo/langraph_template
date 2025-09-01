from typing import Optional
from pydantic import BaseModel


class GenerateRequest(BaseModel):
    prompt: Optional[str] = None
    image_url: Optional[str] = None
    image_b64: Optional[str] = None
    image_mime_type: Optional[str] = "image/jpeg"


class GenerateResponse(BaseModel):
    response: str


