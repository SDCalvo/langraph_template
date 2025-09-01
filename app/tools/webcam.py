from langchain_core.tools import tool

from app.services.webcam import capture_image_base64


@tool("take_picture")
def take_picture() -> str:
    """Capture a single frame from the default webcam and return a data URI string."""
    result = capture_image_base64(mime_type="image/jpeg", jpeg_quality=90)
    # Optionally include saved path in logs by returning a small JSON string,
    # but for the model to "see" the image, we must return the data URI.
    return f"data:{result['mime_type']};base64,{result['b64']}"


