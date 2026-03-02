from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import yaml
from pathlib import Path


class RuleWindow(BaseModel):
    seconds: int = Field(..., ge=1, le=86400)


class RuleThreshold(BaseModel):
    count: int = Field(..., ge=1, le=100000)


class RuleMatch(BaseModel):
    event_type: Optional[str] = None
    message_contains: Optional[str] = None


class RuleMitre(BaseModel):
    tactic: str
    technique: str
    technique_id: str


class RuleEnrichment(BaseModel):
    add_fields: Dict[str, Any] = {}


class DetectionRule(BaseModel):
    id: str
    name: str
    description: str
    severity: str
    mitre_attack: RuleMitre
    match: RuleMatch
    group_by: List[str] = []
    window: RuleWindow
    threshold: RuleThreshold
    enrichment: RuleEnrichment = RuleEnrichment()


def load_rules(rules_path: str) -> List[DetectionRule]:
    p = Path(rules_path)
    rules: List[DetectionRule] = []
    for f in sorted(p.glob("*.yml")):
        raw = yaml.safe_load(f.read_text(encoding="utf-8"))
        rules.append(DetectionRule.model_validate(raw))
    return rules
