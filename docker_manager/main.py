import asyncio
import os
import time
import uuid
from dataclasses import dataclass

import docker
from docker.errors import DockerException, NotFound
from fastapi import FastAPI, HTTPException


app = FastAPI(title="VerifAI Docker Manager", version="0.1.0")

SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "300"))
SESSION_IMAGE = "secure-browser:latest"


@dataclass
class SessionInfo:
    container_id: str
    created_at: float


docker_client = docker.from_env()
active_sessions: dict[str, SessionInfo] = {}
session_lock = asyncio.Lock()


async def _kill_session(session_id: str) -> bool:
    async with session_lock:
        session = active_sessions.pop(session_id, None)
    if not session:
        return False

    try:
        container = await asyncio.to_thread(docker_client.containers.get, session.container_id)
        await asyncio.to_thread(container.stop, timeout=2)
        await asyncio.to_thread(container.remove, force=True, v=True)
        return True
    except NotFound:
        return True
    except DockerException:
        return False


async def _cleanup_expired_sessions() -> None:
    while True:
        await asyncio.sleep(5)
        now = time.time()
        async with session_lock:
            expired_ids = [
                session_id
                for session_id, session in active_sessions.items()
                if now - session.created_at >= SESSION_TTL_SECONDS
            ]
        for session_id in expired_ids:
            await _kill_session(session_id)


@app.on_event("startup")
async def startup_event() -> None:
    app.state.cleanup_task = asyncio.create_task(_cleanup_expired_sessions())


@app.on_event("shutdown")
async def shutdown_event() -> None:
    cleanup_task: asyncio.Task | None = getattr(app.state, "cleanup_task", None)
    if cleanup_task:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "service": "docker_manager",
        "session_ttl_seconds": SESSION_TTL_SECONDS,
        "active_sessions": len(active_sessions),
    }


@app.post("/session/create")
async def create_session() -> dict:
    try:
        container = await asyncio.to_thread(
            docker_client.containers.run,
            SESSION_IMAGE,
            detach=True,
            mem_limit="512m",
            cpu_quota=50000,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges"],
            tmpfs={"/tmp": ""},
        )
    except DockerException as exc:
        raise HTTPException(status_code=500, detail=f"Failed to create container: {exc}") from exc

    session_id = str(uuid.uuid4())
    async with session_lock:
        active_sessions[session_id] = SessionInfo(
            container_id=container.id,
            created_at=time.time(),
        )
    return {"session_id": session_id, "container_id": container.id}


@app.delete("/session/{session_id}")
async def delete_session(session_id: str) -> dict:
    deleted = await _kill_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted", "session_id": session_id}


@app.get("/session/{session_id}/status")
async def get_session_status(session_id: str) -> dict:
    async with session_lock:
        session = active_sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        container = await asyncio.to_thread(docker_client.containers.get, session.container_id)
        await asyncio.to_thread(container.reload)
        return {
            "session_id": session_id,
            "container_id": session.container_id,
            "container_state": container.status,
            "created_at": session.created_at,
            "ttl_seconds": SESSION_TTL_SECONDS,
            "expires_in_seconds": max(
                0.0, SESSION_TTL_SECONDS - (time.time() - session.created_at)
            ),
        }
    except NotFound as exc:
        async with session_lock:
            active_sessions.pop(session_id, None)
        raise HTTPException(status_code=404, detail="Container no longer exists") from exc
    except DockerException as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read container status: {exc}") from exc
