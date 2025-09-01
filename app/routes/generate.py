from fastapi import APIRouter, HTTPException

from app.models.request_models import GenerateRequest, GenerateResponse
from app.services.graph import generate_via_graph_async


router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    try:
        text = await generate_via_graph_async(
            prompt=request.prompt,
            image_url=request.image_url,
            image_b64=request.image_b64,
            image_mime_type=request.image_mime_type,
        )
        return GenerateResponse(response=text)
    except Exception as exc:  # pragma: no cover - simple pass-through
        raise HTTPException(status_code=500, detail=str(exc)) from exc


