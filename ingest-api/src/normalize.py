from __future__ import annotations

from typing import Any, Dict
from dateutil import parser as dtparser

from .models import RawEvent, NormalizedEvent


def normalize_event(ev: RawEvent, cfg: dict) -> NormalizedEvent:
    ts = dtparser.parse(ev.ts).isoformat()

    # Map Windows Event IDs -> event.type (lab mapping)
    event_type = "generic"
    if ev.platform.lower() == "windows" and ev.event_id:
        event_type = cfg["normalization"]["windows_eventid_map"].get(str(ev.event_id), "windows_event")
    elif ev.platform.lower() == "linux" and ev.message:
        msg = ev.message
        if "Failed password" in msg:
            event_type = "authentication_failure"
        elif "Accepted password" in msg:
            event_type = "authentication_success"
        elif "sudo" in msg:
            event_type = "privilege_escalation"
        else:
            event_type = "linux_event"

    doc: Dict[str, Any] = {
        "@timestamp": ts,
        "event": {
            "type": event_type,
            "id": ev.event_id,
            "dataset": ev.source,
            "original": ev.raw or {},
        },
        "host": {"name": ev.host, "os": {"platform": ev.platform.lower()}},
        "message": ev.message,
        "tags": ["lab", "normalized"],
    }

    if ev.user:
        doc["user"] = {"name": ev.user}
    if ev.src_ip:
        doc["src"] = {"ip": ev.src_ip}
    if ev.dst_ip:
        doc["dst"] = {"ip": ev.dst_ip}

    return NormalizedEvent.model_validate(doc)
