"""
ContractorFlow scheduled Groq project monitor.

Run as a separate Railway service using:
    python monitor_worker.py

Keep this worker at one replica unless a distributed lock is added. It reads
tenant-scoped project records, asks Groq for evidence-based risk findings,
deduplicates alerts in PostgreSQL, and emails company administrators about
new high/critical alerts. It never writes to budgets, invoices, payments,
tasks or approvals.
"""
import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta

from sqlalchemy import select

from app import (
    SessionLocal, Project, User, Task, Expense, Invoice, ChangeOrder,
    DailyReport, ProjectEntry, ProjectAIPlanItem, WorkPackage, Payment,
    AIProjectAlert, _groq_chat_completion, _groq_project_snapshot, send_email,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("contractorflow.monitor")


def _as_json(raw):
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Groq monitor response must be a JSON object")
    return data


def _monitor_one_project(session, project):
    # Build the same company/project-scoped snapshot used by the interactive AI.
    owner = session.scalar(select(User).where(
        User.company_id == project.company_id,
        User.active.is_(True),
        User.verified.is_(True),
        User.role.in_(["owner_admin", "operations_manager", "project_manager"])
    ).order_by(User.id))
    if owner is None:
        log.info("No active project manager for project_id=%s; skipping notification", project.id)
        return 0

    snapshot = _groq_project_snapshot(session, owner, project)
    prompt = (
        "Review this current construction project snapshot for actionable risks. "
        "Return ONLY JSON: {\"alerts\":[{\"severity\":\"low|medium|high|critical\","
        "\"title\":\"short title\",\"details\":\"evidence-based explanation and recommended next step\"}]}. "
        "Only report issues supported by the supplied data. Do not infer a delay without a planned date "
        "and status evidence. Flag missing critical project data as low/medium severity. "
        "Do not invent costs, dates, compliance status, engineering conclusions or events. "
        "Maximum 8 alerts. If no supported risks exist, return an empty alerts array.\n\n"
        "CURRENT DATABASE SNAPSHOT:\n" + json.dumps(snapshot, default=str, ensure_ascii=False)[:26000]
    )
    raw, model = _groq_chat_completion([
        {"role": "system", "content": "You are ContractorFlow's cautious construction risk monitor. Return JSON only."},
        {"role": "user", "content": prompt},
    ], max_tokens=2200, temperature=0.1)
    data = _as_json(raw)
    items = data.get("alerts") or []
    if not isinstance(items, list):
        raise ValueError("Groq alerts field is not a list")

    new_alerts = []
    now = datetime.utcnow()
    for item in items[:8]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()[:220]
        details = str(item.get("details", "")).strip()[:4000]
        severity = str(item.get("severity", "medium")).lower()
        if not title or not details:
            continue
        if severity not in {"low", "medium", "high", "critical"}:
            severity = "medium"
        # Stable fingerprint prevents the same active issue being re-created every cycle.
        fingerprint = hashlib.sha256(
            f"{project.company_id}|{project.id}|{severity}|{title.casefold()}".encode()
        ).hexdigest()
        existing = session.scalar(select(AIProjectAlert).where(
            AIProjectAlert.company_id == project.company_id,
            AIProjectAlert.project_id == project.id,
            AIProjectAlert.fingerprint == fingerprint,
            AIProjectAlert.status == "open",
        ))
        if existing:
            existing.last_seen_at = now
            existing.details = details
            continue
        alert = AIProjectAlert(
            company_id=project.company_id, project_id=project.id,
            severity=severity, title=title, details=details,
            fingerprint=fingerprint, status="open",
            created_at=now, last_seen_at=now,
        )
        session.add(alert)
        new_alerts.append(alert)

    session.commit()
    if new_alerts:
        # Notify authorised managers only for high/critical alerts to avoid noise.
        urgent = [a for a in new_alerts if a.severity in {"high", "critical"}]
        if urgent:
            recipients = list(session.scalars(select(User.email).where(
                User.company_id == project.company_id,
                User.active.is_(True), User.verified.is_(True),
                User.role.in_(["owner_admin", "operations_manager", "project_manager"])
            ).distinct()))
            body = (
                f"ContractorFlow AI detected new high-priority risks in project "
                f"'{project.name}'.\n\n" +
                "\n\n".join(f"[{a.severity.upper()}] {a.title}\n{a.details}" for a in urgent) +
                "\n\nOpen ContractorFlow to review and resolve these alerts. "
                "AI alerts are recommendations; verify facts before acting."
            )
            for recipient in recipients:
                try:
                    send_email(recipient, f"ContractorFlow AI alert: {project.name}", body)
                except Exception:
                    log.exception("Could not email monitor alert to a project manager")
    log.info("Monitored project_id=%s model=%s new_alerts=%s", project.id, model, len(new_alerts))
    return len(new_alerts)


def run_cycle():
    session = SessionLocal()
    try:
        projects = list(session.scalars(select(Project).where(
            Project.status.notin_(["completed", "cancelled", "archived"])
        ).order_by(Project.company_id, Project.id)))
        total = 0
        for project in projects:
            try:
                total += _monitor_one_project(session, project)
            except Exception:
                session.rollback()
                log.exception("Project monitor failed for project_id=%s", project.id)
        log.info("Monitoring cycle complete: projects=%s new_alerts=%s", len(projects), total)
    finally:
        session.close()


def main():
    enabled = os.getenv("AI_MONITOR_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
    if not enabled:
        log.warning("AI_MONITOR_ENABLED is false; monitor worker exiting.")
        return
    interval = max(900, int(os.getenv("AI_MONITOR_INTERVAL_SECONDS", "1800")))
    log.info("Starting ContractorFlow AI monitor; interval_seconds=%s", interval)
    while True:
        started = time.monotonic()
        run_cycle()
        elapsed = time.monotonic() - started
        time.sleep(max(30, interval - elapsed))


if __name__ == "__main__":
    main()
