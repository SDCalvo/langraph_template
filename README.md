# LangGraph FastAPI Template (Orange Pi)

Minimal template to build LangGraph apps with FastAPI, REST + WebSocket streaming, and an optional webcam tool (OpenCV) on Orange Pi/Linux.

## Features
- FastAPI server with REST and WebSocket endpoints
- LangGraph agent (MessagesState + ToolNode) with tools: time, webcam
- REST = non‑streaming; WebSocket = token streaming
- Startup camera setup via v4l2-ctl; clears `captures/`

## Requirements
- Python 3.11 (pyenv recommended)
- pipenv

## Install
```bash
cd /home/orangepi/Desktop/projects/first_project
pipenv install
printf 'OPENAI_API_KEY=sk-...\nOPENAI_MODEL=gpt-4o-mini\n' >> .env
```

## Run
```bash
pipenv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- On startup: `captures/` is cleared and camera defaults applied.

## Endpoints
- GET `/health`
- POST `/generate`
  - Body (example):
    ```json
    { "prompt": "Say hello" }
    ```
  - Example call:
    ```bash
    curl -X POST http://localhost:8000/generate \
      -H 'Content-Type: application/json' \
      -d '{"prompt":"Say hello"}'
    ```
- WS `/ws/generate`
  - Client sends once: `{"prompt":"Stream a short hello"}`
  - Server streams:
    - `{ "type": "token", "content": "..." }`
    - `{ "type": "final", "content": "..." }`
  - Quick test:
    ```bash
    pipenv run python - << 'PY'
    import asyncio, json, websockets
    async def main():
        uri = "ws://localhost:8000/ws/generate"
        async with websockets.connect(uri) as ws:
            await ws.send(json.dumps({"prompt": "Stream a short hello"}))
            try:
                while True:
                    print(await ws.recv())
            except websockets.ConnectionClosed:
                pass
    asyncio.run(main())
    PY
    ```

## Camera (optional)
- Webcam snapshots saved to `captures/` (auto‑cleared on startup)
- Auto‑detects first working `/dev/video*`
- Defaults in `app/services/camera_setup.py` (1080p MJPG, manual exposure baseline, AWB on)

## Code Map
```
app/
  main.py
  routes/
    health.py          # /health + /ws/generate (streaming)
    generate.py        # POST /generate (non‑stream)
  services/
    graph.py           # LangGraph graph + sync/async/stream helpers
    camera_setup.py    # v4l2 camera defaults at startup
    webcam.py          # OpenCV capture util
    captures.py        # Clear captures/ on startup
  tools/
    basic.py           # get_time tool
    webcam.py          # take_picture tool
  models/
    request_models.py  # Pydantic models
```

## Notes
- `.env` and `captures/` are git‑ignored.
- Debug config under `.vscode/` points to Pipenv interpreter.

## License
MIT
