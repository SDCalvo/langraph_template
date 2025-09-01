from fastapi import APIRouter, WebSocket
from app.services.graph import GRAPH, stream_via_graph_messages
from langchain_core.messages import HumanMessage
import json


router = APIRouter()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.websocket("/ws/generate")
async def ws_generate(websocket: WebSocket):
    await websocket.accept()
    try:
        # Expect a JSON message with either {"prompt": str} or
        # {"prompt": str, "image_url": str} etc. For simplicity, we only
        # support text prompts here; clients can extend to images later.
        data = await websocket.receive_json()
        prompt = data.get("prompt", "")

        # Use built-in streaming: tokens via stream_mode="messages"
        # Canonical LangGraph streaming: tokens + final via updates
        sent_final = False
        async for stream_type, payload in GRAPH.astream(
            {"messages": [HumanMessage(content=prompt)]},
            stream_mode=["messages", "updates"],
        ):
            if stream_type == "messages":
                chunk = payload[0] if isinstance(payload, (list, tuple)) else payload
                text = getattr(chunk, "content", None) or getattr(chunk, "delta", None)
                if isinstance(text, list):
                    text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
                if text:
                    await websocket.send_json({"type": "token", "content": text})
            elif stream_type == "updates" and not sent_final:
                if isinstance(payload, dict):
                    msgs = payload.get("messages")
                    if msgs:
                        last = msgs[-1]
                        final_text = getattr(last, "content", None)
                        if final_text is not None:
                            await websocket.send_json({"type": "final", "content": final_text})
                            sent_final = True
    except Exception as exc:  # pragma: no cover
        await websocket.send_json({"error": str(exc)})
    finally:
        await websocket.close()


