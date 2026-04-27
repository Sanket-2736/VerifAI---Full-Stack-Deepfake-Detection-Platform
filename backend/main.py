import asyncio
import os
import json
import logging
from datetime import datetime, timezone

import httpx
import websockets
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect


app = FastAPI(title="VerifAI Backend", version="0.1.0")

ML_MODEL_URL = os.getenv("ML_MODEL_URL", "http://ml_model:8002")
DOCKER_MANAGER_URL = os.getenv("DOCKER_MANAGER_URL", "http://docker_manager:8001")
NOVNC_WS_TEMPLATE = os.getenv(
    "NOVNC_WS_TEMPLATE", "ws://{container_id}:6080/websockify"
)
LOG_PATH = os.getenv("BACKEND_LOG_PATH", "/logs/app.log")


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra"):
            payload["extra"] = record.extra
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def build_logger() -> logging.Logger:
    logger = logging.getLogger("verifai-backend")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    log_dir = os.path.dirname(LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    handler = logging.FileHandler(LOG_PATH)
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    return logger


logger = build_logger()


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self.active_connections.discard(websocket)

    async def broadcast(self, event: dict) -> None:
        async with self._lock:
            connections = list(self.active_connections)

        if not connections:
            return

        disconnected: list[WebSocket] = []
        for connection in connections:
            try:
                await connection.send_json(event)
            except Exception:
                disconnected.append(connection)

        if disconnected:
            async with self._lock:
                for connection in disconnected:
                    self.active_connections.discard(connection)


threat_feed_manager = ConnectionManager()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "backend"}


@app.get("/services/health")
async def services_health() -> dict:
    """Simple health fan-out to verify all internal services are reachable."""
    async with httpx.AsyncClient(timeout=5.0) as client:
        ml_resp = await client.get(f"{ML_MODEL_URL}/health")
        dm_resp = await client.get(f"{DOCKER_MANAGER_URL}/health")

    return {
        "backend": "ok",
        "ml_model": ml_resp.json(),
        "docker_manager": dm_resp.json(),
    }


@app.get("/api/health")
async def api_health() -> dict:
    async with httpx.AsyncClient(timeout=5.0) as client:
        checks = await asyncio.gather(
            client.get(f"{ML_MODEL_URL}/health", follow_redirects=True),
            client.get(f"{DOCKER_MANAGER_URL}/health", follow_redirects=True),
            return_exceptions=True,
        )

    ml_status: dict = {"status": "unavailable"}
    dm_status: dict = {"status": "unavailable"}

    if not isinstance(checks[0], Exception):
        ml_status = (
            checks[0].json()
            if checks[0].status_code == 200
            else {"status": "error", "http_status": checks[0].status_code}
        )
    if not isinstance(checks[1], Exception):
        dm_status = (
            checks[1].json()
            if checks[1].status_code == 200
            else {"status": "error", "http_status": checks[1].status_code}
        )

    response = {"backend": {"status": "ok"}, "ml_service": ml_status, "docker_manager": dm_status}
    logger.info("Health check requested", extra={"extra": response})
    return response


async def _forward_file_to_ml(
    client: httpx.AsyncClient, uploaded_file: UploadFile
) -> dict:
    filename = uploaded_file.filename or "unnamed"
    content_type = uploaded_file.content_type or "application/octet-stream"
    content = await uploaded_file.read()
    await uploaded_file.seek(0)

    endpoint = "/analyze/video" if content_type.startswith("video/") else "/analyze/image"
    files = {"file": (filename, content, content_type)}

    try:
        response = await client.post(f"{ML_MODEL_URL}{endpoint}", files=files, timeout=30.0)
        response.raise_for_status()
        result = {"filename": filename, "endpoint": endpoint, "result": response.json()}
        logger.info("ML analysis completed", extra={"extra": {"file": filename, "endpoint": endpoint}})
        return result
    except Exception as exc:
        logger.exception(
            "ML analysis failed",
            extra={"extra": {"file": filename, "endpoint": endpoint, "error": str(exc)}},
        )
        return {
            "filename": filename,
            "endpoint": endpoint,
            "error": str(exc),
        }


def _extract_fake_events(aggregated_results: list[dict]) -> list[dict]:
    events: list[dict] = []
    now = datetime.now(timezone.utc).isoformat()

    for item in aggregated_results:
        if "result" not in item:
            continue

        media_type = "video" if item.get("endpoint") == "/analyze/video" else "image"
        result_payload = item.get("result", {})

        if media_type == "image":
            for face_result in result_payload.get("results", []):
                fake_prob = float(face_result.get("fake_probability", 0.0))
                verdict = str(face_result.get("verdict", "")).upper()
                if verdict == "FAKE":
                    events.append(
                        {
                            "timestamp": now,
                            "media_type": "image",
                            "fake_probability": fake_prob,
                            "region": face_result.get("face_location"),
                        }
                    )
        else:
            verdict = str(result_payload.get("overall_verdict", "")).upper()
            if verdict == "FAKE":
                events.append(
                    {
                        "timestamp": now,
                        "media_type": "video",
                        "fake_probability": float(
                            result_payload.get("fake_frame_percentage", 0.0)
                        )
                        / 100.0,
                        "region": "sampled_frames",
                    }
                )

    return events


@app.post("/api/detect/batch")
async def detect_batch(files: list[UploadFile] = File(...)) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required")
    if len(files) > 5:
        raise HTTPException(status_code=400, detail="Maximum 5 files allowed")

    async with httpx.AsyncClient() as client:
        tasks = [_forward_file_to_ml(client, file) for file in files]
        results = await asyncio.gather(*tasks)

    aggregated = {
        "total_files": len(files),
        "succeeded": sum(1 for item in results if "result" in item),
        "failed": sum(1 for item in results if "error" in item),
        "results": results,
    }

    fake_events = _extract_fake_events(results)
    for event in fake_events:
        await threat_feed_manager.broadcast(event)

    logger.info("Batch detection completed", extra={"extra": aggregated})
    return aggregated


@app.websocket("/ws/feed")
async def ws_feed(websocket: WebSocket) -> None:
    await threat_feed_manager.connect(websocket)
    logger.info("Threat feed client connected")
    try:
        while True:
            # Keep connection alive; ignore incoming payloads.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await threat_feed_manager.disconnect(websocket)
        logger.info("Threat feed client disconnected")
    except Exception:
        await threat_feed_manager.disconnect(websocket)
        logger.exception("Threat feed websocket error")


@app.websocket("/ws/stream/{session_id}")
async def stream_session(session_id: str, websocket: WebSocket) -> None:
    await websocket.accept()
    logger.info("WebSocket stream accepted", extra={"extra": {"session_id": session_id}})

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            status_response = await client.get(
                f"{DOCKER_MANAGER_URL}/session/{session_id}/status"
            )
        if status_response.status_code != 200:
            await websocket.send_json({"error": "Session not found"})
            await websocket.close(code=4404)
            return

        container_id = status_response.json().get("container_id")
        if not container_id:
            await websocket.send_json({"error": "Session missing container reference"})
            await websocket.close(code=4400)
            return

        upstream_url = NOVNC_WS_TEMPLATE.format(container_id=container_id, session_id=session_id)
        async with websockets.connect(upstream_url, max_size=None) as upstream:
            logger.info(
                "Connected to noVNC upstream",
                extra={"extra": {"session_id": session_id, "upstream_url": upstream_url}},
            )

            async def client_to_upstream() -> None:
                while True:
                    message = await websocket.receive()
                    if message.get("type") == "websocket.disconnect":
                        break
                    if "bytes" in message and message["bytes"] is not None:
                        await upstream.send(message["bytes"])
                    elif "text" in message and message["text"] is not None:
                        await upstream.send(message["text"])

            async def upstream_to_client() -> None:
                while True:
                    data = await upstream.recv()
                    if isinstance(data, bytes):
                        await websocket.send_bytes(data)
                    else:
                        await websocket.send_text(data)

            await asyncio.gather(client_to_upstream(), upstream_to_client())

    except WebSocketDisconnect:
        logger.info("Client disconnected stream", extra={"extra": {"session_id": session_id}})
    except Exception as exc:
        logger.exception(
            "WebSocket proxy failed",
            extra={"extra": {"session_id": session_id, "error": str(exc)}},
        )
        try:
            await websocket.close(code=1011)
        except Exception:
            pass
