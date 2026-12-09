"""Monitoring agent — vital-sign trend analysis and alerting."""

from __future__ import annotations

from pydantic import Field

from acdss.agents.base import Agent, AgentInput, AgentOutput


class MonitoringOutput(AgentOutput):
    """Detected trends and any triggered alerts."""

    agent: str = "monitoring"
    alerts: list[str] = Field(default_factory=list)
    trends: dict[str, str] = Field(default_factory=dict, description="metric -> 'rising'|'falling'|'stable'")


class MonitoringAgent(Agent[AgentInput, MonitoringOutput]):
    """Analyzes the vitals series for deterioration signals (e.g. early-warning scores)."""

    name = "monitoring"

    THRESHOLDS = {  # label-substring -> (low, high); pilot deterioration signals
        "heart_rate": (40, 110), "sbp": (90, 999), "resp": (8, 22),
        "spo2": (92, 101), "temp": (36.0, 38.3), "map": (65, 999),
    }

    def run(self, inp: AgentInput) -> MonitoringOutput:
        """Deterministic: per-metric trend (first vs last third) + threshold alerts."""
        alerts: list[str] = []
        trends: dict[str, str] = {}
        by_label: dict[str, list] = {}
        for v in sorted(inp.context.patient.vitals, key=lambda x: x.charttime):
            by_label.setdefault(v.label.lower(), []).append(v)
        for label, series in by_label.items():
            vals = [v.value for v in series]
            third = max(1, len(vals) // 3)
            delta = (sum(vals[-third:]) / third) - (sum(vals[:third]) / third)
            span = max(abs(x) for x in vals) or 1.0
            trends[label] = ("rising" if delta > 0.05 * span
                             else "falling" if delta < -0.05 * span else "stable")
            for key, (lo, hi) in self.THRESHOLDS.items():
                if key in label and not (lo <= vals[-1] <= hi):
                    alerts.append(f"{label}={vals[-1]} outside [{lo},{hi}]")
        inp.context.active_alerts = alerts
        return MonitoringOutput(
            alerts=alerts, trends=trends,
            summary=f"{len(alerts)} alert(s); {len(trends)} metrics trended",
            confidence=1.0, rationale="rule-based thresholds and trend slopes")
