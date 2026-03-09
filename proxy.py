"""
AgentWatch Proxy Server
Intercepts all Claude API calls, logs them, and runs anomaly detection.
"""

import json
import time
import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse

load_dotenv()

from logger import CallLogger
from detector import AnomalyDetector

app = FastAPI(title="AgentWatch Proxy")

ANTHROPIC_BASE_URL = "https://api.anthropic.com"
logger = CallLogger()
detector = AnomalyDetector()


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def proxy(request: Request, path: str):
    upstream_url = f"{ANTHROPIC_BASE_URL}/{path}"

    body_bytes = await request.body()
    body = {}
    if body_bytes:
        try:
            body = json.loads(body_bytes)
        except json.JSONDecodeError:
            pass

    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "accept-encoding", "content-length")
    }
    is_streaming = body.get("stream", False)
    start_time = time.time()

    async with httpx.AsyncClient(timeout=120.0) as client:
        if is_streaming:
            async def stream_generator():
                chunks = []
                async with client.stream(
                    method=request.method,
                    url=upstream_url,
                    headers=headers,
                    content=body_bytes,
                    params=dict(request.query_params),
                ) as resp:
                    async for chunk in resp.aiter_bytes():
                        chunks.append(chunk)
                        yield chunk

                elapsed = time.time() - start_time
                raw = b"".join(chunks).decode("utf-8", errors="replace")
                record = logger.log_call(path, body, {"streaming_raw": raw}, 200, elapsed)
                detector.analyze(record)

            return StreamingResponse(stream_generator(), media_type="text/event-stream")

        resp = await client.request(
            method=request.method,
            url=upstream_url,
            headers=headers,
            content=body_bytes,
            params=dict(request.query_params),
        )
        elapsed = time.time() - start_time

        try:
            response_body = resp.json()
        except Exception:
            response_body = {"raw": resp.text}

        record = logger.log_call(path, body, response_body, resp.status_code, elapsed)
        detector.analyze(record)

        # Strip encoding/length headers — proxy already decoded the content
        resp_headers = {
            k: v for k, v in resp.headers.items()
            if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")
        }
        return Response(content=resp.content, status_code=resp.status_code, headers=resp_headers)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
