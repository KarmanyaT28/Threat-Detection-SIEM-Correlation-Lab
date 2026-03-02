from __future__ import annotations

import os
import time
import yaml
import requests
import structlog

from .rules import load_rules
from .state import SqliteState
from .engine import CorrelatorEngine


def _load_cfg() -> dict:
    cfg_path = os.environ.get("CFG_PATH", "/app/config/config.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _pull_recent_events(elastic_url: str, index: str, size: int = 250) -> list[dict]:
    # For lab simplicity: query last few minutes. In production you'd use Kafka/Beats or change streams.
    q = {
        "size": size,
        "sort": [{"@timestamp": "desc"}],
        "query": {"range": {"@timestamp": {"gte": "now-10m"}}},
    }
    r = requests.get(f"{elastic_url.rstrip('/')}/{index}/_search", json=q, timeout=5)
    r.raise_for_status()
    hits = r.json().get("hits", {}).get("hits", [])
    return [h.get("_source", {}) for h in hits]


def main() -> None:
    cfg = _load_cfg()
    log = structlog.get_logger("correlator-main")

    rules_path = cfg["correlator"]["rules_path"]
    rules = load_rules(rules_path)

    state = SqliteState(cfg["correlator"]["sqlite_path"])
    elastic_cfg = cfg["outputs"]["elastic"]
    engine = CorrelatorEngine(
        rules=rules,
        state=state,
        elastic_url=elastic_cfg["url"] if elastic_cfg["enabled"] else None,
        alerts_index=elastic_cfg["index_alerts"] if elastic_cfg["enabled"] else None,
        suppression_seconds=int(cfg["correlator"]["alert_suppression_seconds"]),
    )

    seen_hashes: set[str] = set()
    while True:
        try:
            if not elastic_cfg["enabled"]:
                log.info("elastic_disabled_sleep")
                time.sleep(5)
                continue

            docs = _pull_recent_events(elastic_cfg["url"], elastic_cfg["index_events"])
            for d in docs:
                h = hash(orjson.dumps(d))
                if h in seen_hashes:
                    continue
                seen_hashes.add(h)
                alerts = engine.process_event(d)
                engine.emit_alerts(alerts)

            # keep memory bounded
            if len(seen_hashes) > 10000:
                seen_hashes = set(list(seen_hashes)[-3000:])

        except Exception as e:
            log.error("loop_error", error=str(e))

        time.sleep(int(cfg["correlator"]["poll_interval_seconds"]))


if __name__ == "__main__":
    main()
