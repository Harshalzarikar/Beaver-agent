"""
Production API — FastAPI application with health checks, error handling, CORS,
rate limiting, input validation, and API key authentication.
"""

import asyncio
import time
import uvicorn
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import json
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from src.core.graph import graph
from src.config import settings
from src.utils.db import db
from src.utils.logger import get_logger
from src.middleware.auth import verify_api_key
from typing import Optional

logger = get_logger(__name__)

# --- Rate Limiter ---
limiter = Limiter(key_func=get_remote_address)


# --- Lifespan (modern FastAPI pattern) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    logger.info(f"🚀 {settings.app_name} started (debug={settings.debug})")
    yield
    logger.info(f"🛑 {settings.app_name} shutting down.")


# --- App ---
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Production Multi-Agent Sales Orchestrator",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,  # hide Swagger in production
    redoc_url="/redoc" if settings.debug else None,
)

# Attach rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# --- CORS: restricted to configured origins ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# --- Request / Response Models ---
class ProcessRequest(BaseModel):
    email_text: str = Field(
        ...,
        min_length=1,
        max_length=settings.max_email_length,
        description="Raw inbound email content to process.",
    )
    thread_id: Optional[str] = Field(
        default=None,
        description="Optional correlation id stored with the history record.",
    )


class ProcessResponse(BaseModel):
    thread_id: str
    category: str
    company: Optional[str]
    draft: str
    revisions: int
    time_ms: int
    trace: list[str]


class HistoryRecord(BaseModel):
    thread_id: str
    category: str
    company: Optional[str]
    draft: str
    created_at: str
    time_ms: int = 0


# --- Endpoints ---
@app.get("/", tags=["System"])
async def root():
    """Returns API metadata at the service root."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs" if settings.debug else "disabled in production",
    }


@app.get("/health", tags=["System"])
async def health():
    """Returns API health status. Safe to call without authentication."""
    return {"status": "healthy", "service": settings.app_name}


@app.get("/json/version", tags=["System"])
async def json_version():
    """Compatibility endpoint for tooling that expects a JSON version payload."""
    return {
        "version": "1.0.0",
        "service": settings.app_name,
        "status": "ok",
    }


@app.post(
    "/process",
    tags=["Agent Pipeline"],
)
@limiter.limit("20/minute")
async def process_email(
    request: Request,
    req: ProcessRequest,
    user_id: Optional[str] = Depends(verify_api_key),
):
    """
    Main endpoint: Runs the full multi-agent orchestrator on an inbound email.
    Streams progress using Server-Sent Events (SSE).
    """
    thread_id = req.thread_id or str(uuid.uuid4())
    logger.info(
        f"📨 New email [Thread: {thread_id}] user={user_id or 'anon'} ({len(req.email_text)} chars)"
    )

    async def event_generator():
        start = time.time()
        final_state = {}
        try:
            # Send initial event
            yield f"data: {json.dumps({'type': 'start', 'thread_id': thread_id})}\n\n"

            async for event in graph.astream(
                {
                    "initial_email": req.email_text,
                    "messages": [f"📨 Request received (Thread: {thread_id})"],
                },
                {
                    "recursion_limit": settings.recursion_limit,
                    "configurable": {"thread_id": thread_id},
                },
                stream_mode="updates",
            ):
                # event is a dict where key is the node name and value is the state update
                for node_name, state_update in event.items():
                    # stream_mode=updates returns each node's delta. messages
                    # would otherwise be replaced by the last node only.
                    update = dict(state_update)
                    if update.get("messages") is not None:
                        prior = list(final_state.get("messages") or [])
                        update["messages"] = prior + list(update["messages"])
                    final_state.update(update)

                    progress = {"type": "update", "node": node_name, "state": update}
                    yield f"data: {json.dumps(progress)}\n\n"

            # After the stream completes, save to the database
            category = final_state.get("category", "Unknown")
            company = final_state.get("company_name")
            draft = final_state.get("draft_email", "No response generated.")
            revisions = final_state.get("revision_count", 0)
            trace = final_state.get("messages", [])
            elapsed_ms = int((time.time() - start) * 1000)

            try:
                await asyncio.to_thread(
                    db.save_record,
                    category=category,
                    company=company or "N/A",
                    draft=draft,
                    thread_id=thread_id,
                    user_id=user_id,
                    time_ms=elapsed_ms,
                )
            except Exception as e:
                logger.error(f"DB save failed: {e}")

            logger.info(f"✅ Done in {elapsed_ms}ms | {category} | Thread={thread_id}")

            result = {
                "thread_id": thread_id,
                "category": category,
                "company": company,
                "draft": draft,
                "revisions": revisions,
                "time_ms": elapsed_ms,
                "trace": trace,
            }
            yield f"data: {json.dumps({'type': 'complete', 'result': result})}\n\n"

        except Exception as e:
            logger.error(f"Graph execution failed: {e}")
            yield f"data: {json.dumps({'type': 'error', 'detail': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get(
    "/history",
    response_model=list[HistoryRecord],
    tags=["Data"],
)
async def get_history(
    limit: int = 20,
    user_id: Optional[str] = Depends(verify_api_key),
):
    """Returns the most recent processed email records (max 100)."""
    if limit > 100:
        limit = 100
    try:
        filter_id = user_id if user_id != "system_api" else None
        records = await asyncio.to_thread(
            db.get_recent_records, limit=limit, user_id=filter_id
        )
        for record in records:
            record["time_ms"] = int(record.get("time_ms") or 0)
            record["created_at"] = str(record.get("created_at") or "")
        return records
    except Exception as e:
        logger.error(f"History fetch failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve history.")


@app.get("/usage", tags=["Data"])
async def get_usage(user_id: Optional[str] = Depends(verify_api_key)):
    """
    Returns email processing stats for the current month.
    Used by the dashboard.
    """
    try:
        filter_id = user_id if user_id != "system_api" else None
        stats = await asyncio.to_thread(db.get_usage_stats, user_id=filter_id)
        return stats
    except Exception as e:
        logger.error(f"Usage fetch failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve usage.")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
