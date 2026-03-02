from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict


class RawEvent(BaseModel):
    model_config = ConfigDict(extra="allow")
    ts: str = Field(..., description="Timestamp in ISO8601 (or parseable) format")
    host: str = Field(..., description="Hostname or agent id")
    platform: str = Field(..., description="windows|linux")
    source: str = Field(..., description="log source (e.g., security, syslog, auth)")
    message: Optional[str] = None
    event_id: Optional[str] = None
    user: Optional[str] = None
    src_ip: Optional[str] = None
    dst_ip: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None


class IngestBatch(BaseModel):
    events: List[RawEvent] = Field(..., min_length=1, max_length=5000)


class NormalizedEvent(BaseModel):
    model_config = ConfigDict(extra="allow")
    "@timestamp": str
    event: Dict[str, Any]
    host: Dict[str, Any]
    user: Dict[str, Any] = {}
    src: Dict[str, Any] = {}
    dst: Dict[str, Any] = {}
    message: Optional[str] = None
    tags: List[str] = []
