from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import orjson
import yaml
import structlog
from dateutil import parser as dtparser
from flask import Flask, request, Response

from .models import IngestBatch, NormalizedEvent
from .normalize import normalize_event
from .outputs.elastic import ElasticBulkSink


@dataclass(frozen=True)
class AppConfig:
    log_level: str
    max_payload_bytes: int
    request_id_header: str
    elastic_enabled: bool
    elastic_url: str
    elastic_events_index: str


def _load_config() -> dict:
    cfg_path = os.environ.get("CFG_PATH", "/app/config/config.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _build_config(cfg: dict) -> AppConfig:
    return AppConfig(
        log_level=cfg["app"]["log_level"],
        max_payload_bytes=int(cfg["ingest_api"]["max_payload_bytes"]),
        request_id_header=str(cfg["ingest_api"].get("request_id_header", "X-Request-Id")),
        elastic_enabled=bool(cfg["outputs"]["elastic"]["enabled"]),
        elastic_url=str(cfg["outputs"]["elastic"]["url"]),
        elastic_events_index=str(cfg["outputs"]["elastic"]["index_events"]),
    )


def create_app() -> Flask:
    raw_cfg = _load_config()
    cfg = _build_config(raw_cfg)

    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(getattr(__import__("logging"), cfg.log_level)),
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
    )
    log = structlog.get_logger("ingest-api")

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = cfg.max_payload_bytes

    elastic_sink: Optional[ElasticBulkSink] = None
    if cfg.elastic_enabled:
        elastic_sink = ElasticBulkSink(base_url=cfg.elastic_url, index=cfg.elastic_events_index, logger=log)

    @app.get("/health")
    def health() -> Response:
        return Response(orjson.dumps({"ok": True, "ts": time.time()}), mimetype="application/json")

    @app.post("/v1/ingest")
    def ingest() -> Response:
        rid = request.headers.get(cfg.request_id_header) or str(uuid.uuid4())
        log_ctx = log.bind(request_id=rid)

        payload = request.get_json(silent=True)
        if payload is None:
            return Response(orjson.dumps({"error": "invalid_json", "request_id": rid}), status=400, mimetype="application/json")

        try:
            batch = IngestBatch.model_validate(payload)
        except Exception as e:
            log_ctx.warning("validation_failed", error=str(e))
            return Response(orjson.dumps({"error": "validation_failed", "detail": str(e), "request_id": rid}), status=400, mimetype="application/json")

        norm_events: List[Dict[str, Any]] = []
        for ev in batch.events:
            try:
                norm: NormalizedEvent = normalize_event(ev, raw_cfg)
                norm_events.append(norm.model_dump())
            except Exception as e:
                log_ctx.warning("normalize_failed", error=str(e))

        if elastic_sink and norm_events:
            elastic_sink.write_events(norm_events)

        log_ctx.info("ingest_ok", received=len(batch.events), normalized=len(norm_events))
        return Response(orjson.dumps({"request_id": rid, "received": len(batch.events), "normalized": len(norm_events)}), mimetype="application/json")

    return app
