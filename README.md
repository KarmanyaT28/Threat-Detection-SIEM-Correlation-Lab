# Cloud-Native Threat Detection Platform (Lab)

A **defensive, lab-safe** platform for ingesting Windows/Linux logs, normalizing them, sending them to **Elastic** (or Splunk HEC), and running a **correlation engine** with rules mapped to **MITRE ATT&CK**.

> **Scope & safety:** This project is for log analytics and detection engineering. It does **not** include offensive payloads or exploitation code.

## What’s inside
- `ingest-api/` — Flask REST API for log ingestion + normalization + routing
- `correlator/` — rule engine that runs correlation logic over normalized events
- `rules/` — YAML detection rules (MITRE mapped)
- `docker-compose.yml` — Elastic + Kibana + platform services (lab)
- `k8s/` — Kubernetes manifests (foundational) to deploy the platform
- `scripts/` — helpers to generate sample logs and replay them
- `s3-archiver/` — optional S3 archival (lab) for raw logs

## Quick start (Docker Compose)
1. Install Docker + Docker Compose
2. From this folder:
   ```bash
   docker compose up --build
   ```
3. Kibana: http://localhost:5601
4. Ingest API: http://localhost:8080/health

### Send a sample event
```bash
python scripts/generate_sample_events.py |   curl -s -X POST http://localhost:8080/v1/ingest   -H 'Content-Type: application/json'   -d @-
```

## API (Ingest)
- `POST /v1/ingest` — ingest a batch of events
- `GET /health` — health

## Rule engine
Rules live in `rules/*.yml`. The correlator:
- loads rules
- evaluates event predicates
- supports simple aggregation windows (e.g., brute-force attempts per user/ip)
- emits alerts to stdout + optional Elastic index

## Notes
- Elastic is used as a reference sink. If you prefer Splunk, enable Splunk HEC output via config.
- Config is in `config/config.yaml`.

