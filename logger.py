"""
AgentWatch Call Logger
Persists all intercepted API calls to JSONL log files.
"""

import json
import os
import time
from datetime import datetime


class CallLogger:
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        self.log_file = os.path.join(log_dir, f"calls_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl")

    def log_call(
        self,
        path: str,
        request_body: dict,
        response_body: dict,
        status_code: int,
        elapsed: float,
    ) -> dict:
        record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "path": path,
            "status_code": status_code,
            "elapsed": round(elapsed, 4),
            "request_body": request_body,
            "response_body": response_body,
        }

        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

        return record
