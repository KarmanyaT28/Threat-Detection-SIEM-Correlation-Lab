from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import requests
import orjson


class ElasticBulkSink:
    def __init__(self, base_url: str, index: str, logger, timeout_seconds: int = 5) -> None:
        self.base_url = base_url.rstrip("/")
        self.index = index
        self.timeout = timeout_seconds
        self.log = logger.bind(component="elastic_sink", index=index)

    def _bulk_payload(self, docs: List[Dict[str, Any]]) -> bytes:
        # NDJSON for _bulk
        lines = []
        for d in docs:
            lines.append(orjson.dumps({"index": {"_index": self.index}}))
            lines.append(orjson.dumps(d))
        return b"\n".join(lines) + b"\n"

    def write_events(self, docs: List[Dict[str, Any]]) -> None:
        if not docs:
            return
        url = f"{self.base_url}/_bulk"
        payload = self._bulk_payload(docs)
        headers = {"Content-Type": "application/x-ndjson"}
        t0 = time.time()
        r = requests.post(url, data=payload, headers=headers, timeout=self.timeout)
        dt = round((time.time() - t0) * 1000, 2)
        if r.status_code >= 300:
            self.log.warning("bulk_failed", status=r.status_code, ms=dt, body=r.text[:500])
        else:
            self.log.info("bulk_ok", status=r.status_code, ms=dt, bytes=len(payload))
