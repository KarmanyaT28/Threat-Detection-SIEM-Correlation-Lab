from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

import orjson
import requests
import structlog

from .rules import DetectionRule
from .state import SqliteState


def _get_field(doc: Dict[str, Any], dotted: str) -> Any:
    cur: Any = doc
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _match_rule(doc: Dict[str, Any], rule: DetectionRule) -> bool:
    if rule.match.event_type:
        if _get_field(doc, "event.type") != rule.match.event_type:
            return False
    if rule.match.message_contains:
        msg = (doc.get("message") or "")
        if rule.match.message_contains not in msg:
            return False
    return True


def _group_key(doc: Dict[str, Any], fields: List[str]) -> str:
    parts = []
    for f in fields:
        parts.append(f"{f}={_get_field(doc, f) or 'null'}")
    return "|".join(parts) if parts else "all"


class CorrelatorEngine:
    def __init__(
        self,
        rules: List[DetectionRule],
        state: SqliteState,
        elastic_url: str | None,
        alerts_index: str | None,
        suppression_seconds: int,
    ) -> None:
        self.rules = rules
        self.state = state
        self.elastic_url = elastic_url.rstrip("/") if elastic_url else None
        self.alerts_index = alerts_index
        self.suppression_seconds = suppression_seconds
        self.log = structlog.get_logger("correlator")

    def process_event(self, doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        now = time.time()
        alerts: List[Dict[str, Any]] = []

        for rule in self.rules:
            if not _match_rule(doc, rule):
                continue

            gk = _group_key(doc, rule.group_by)
            self.state.add_hit(rule.id, gk, now)

            since = now - rule.window.seconds
            c = self.state.count_hits(rule.id, gk, since_ts=since)
            if c >= rule.threshold.count:
                if self.state.is_suppressed(rule.id, gk, now, self.suppression_seconds):
                    continue

                alert = {
                    "@timestamp": doc.get("@timestamp"),
                    "rule": {
                        "id": rule.id,
                        "name": rule.name,
                        "severity": rule.severity,
                        "mitre": rule.mitre_attack.model_dump(),
                    },
                    "group_key": gk,
                    "count": c,
                    "sample": doc,
                }
                # Enrichment add_fields supports dotted keys
                for k, v in rule.enrichment.add_fields.items():
                    # write into nested dicts
                    cur = alert
                    parts = k.split(".")
                    for part in parts[:-1]:
                        cur = cur.setdefault(part, {})
                    cur[parts[-1]] = v

                alerts.append(alert)
                self.state.set_suppressed(rule.id, gk, now)

        # prune hits occasionally
        self.state.prune(older_than_ts=now - 86400)
        return alerts

    def emit_alerts(self, alerts: List[Dict[str, Any]]) -> None:
        if not alerts:
            return
        for a in alerts:
            self.log.warning("ALERT", alert=a)

        if self.elastic_url and self.alerts_index:
            self._send_to_elastic(alerts)

    def _send_to_elastic(self, alerts: List[Dict[str, Any]]) -> None:
        # bulk index alerts
        nd = []
        for a in alerts:
            nd.append(orjson.dumps({"index": {"_index": self.alerts_index}}))
            nd.append(orjson.dumps(a))
        payload = b"\n".join(nd) + b"\n"
        r = requests.post(f"{self.elastic_url}/_bulk", data=payload, headers={"Content-Type":"application/x-ndjson"}, timeout=5)
        if r.status_code >= 300:
            self.log.error("elastic_alert_bulk_failed", status=r.status_code, body=r.text[:500])
        else:
            self.log.info("elastic_alert_bulk_ok", status=r.status_code, count=len(alerts))
