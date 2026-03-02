from __future__ import annotations

import json
import random
from datetime import datetime, timezone, timedelta

def iso(dt):
    return dt.astimezone(timezone.utc).isoformat()

now = datetime.now(timezone.utc)
events = []

# Simulate Windows 4625 failures from one IP
src_ip = "203.0.113.9"
user = "kt"
for i in range(10):
    events.append({
        "ts": iso(now - timedelta(seconds=5*i)),
        "host": "win10-lab",
        "platform": "windows",
        "source": "security",
        "event_id": "4625",
        "user": user,
        "src_ip": src_ip,
        "message": f"An account failed to log on. user={user} ip={src_ip}",
        "raw": {"EventID": 4625, "Status": "0xC000006A"}
    })

# Simulate Linux ssh failures
for i in range(12):
    ip = "198.51.100.77"
    events.append({
        "ts": iso(now - timedelta(seconds=7*i)),
        "host": "ubuntu-lab",
        "platform": "linux",
        "source": "auth",
        "user": "student",
        "src_ip": ip,
        "message": f"Failed password for invalid user test from {ip} port 51234 ssh2",
        "raw": {"program":"sshd"}
    })

print(json.dumps({"events": events}))
