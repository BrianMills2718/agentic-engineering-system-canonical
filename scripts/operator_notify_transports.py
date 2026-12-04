"""Transport helpers for `operator_notify_router`: Windows toast store check and ntfy push/verification."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from email.header import Header
from pathlib import Path

WINDOWS_NOTIFICATION_DB = (
    "AppData/Local/Microsoft/Windows/Notifications/wpndatabase.db"
)
NTFY_HOST = "https://ntfy.sh"
NTFY_TOPIC_ENV = "OPERATOR_NTFY_TOPIC"
NTFY_SETTLE_ATTEMPTS = 4
NTFY_SETTLE_SECONDS = 1.5
MIN_NTFY_WINDOW_SECONDS = 60
SECRETS_FILE_ENV = "OPERATOR_SECRETS_FILE"


@dataclass(frozen=True)
class DeliveryResult:
    """What one route did, and how strongly that is known."""

    route: str
    delivered: bool
    evidence: str
    detail: str | None = None


def windows_notification_db(user: str | None = None) -> Path | None:
    """Return the Windows notification store, or None when not reachable."""
    if user is None:
        user = os.environ.get("WINDOWS_USER", "")
    if not user:
        return None
    path = Path("/mnt/c/Users") / user / WINDOWS_NOTIFICATION_DB
    return path if path.exists() else None


def verify_toast_arrival(
    needle: str,
    *,
    since: datetime,
    db_path: Path | None = None,
) -> DeliveryResult:
    """Ask Windows whether a toast actually arrived, rather than asking the sender."""
    db = db_path or windows_notification_db()
    if db is None:
        return DeliveryResult(
            route="toast",
            delivered=False,
            evidence="unverifiable",
            detail="Windows notification store not reachable from here",
        )
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "wpndatabase.db"
        try:
            local.write_bytes(db.read_bytes())
            for suffix in ("-wal", "-shm"):
                sidecar = db.with_name(db.name + suffix)
                if sidecar.exists():
                    local.with_name(local.name + suffix).write_bytes(sidecar.read_bytes())
            conn = sqlite3.connect(local)
            cutoff = int((since - datetime(1601, 1, 1, tzinfo=timezone.utc)).total_seconds() * 10_000_000)
            rows = conn.execute(
                "SELECT Payload FROM Notification WHERE ArrivalTime >= ?", (cutoff,)
            ).fetchall()
        except (OSError, sqlite3.Error) as exc:
            return DeliveryResult(
                route="toast",
                delivered=False,
                evidence="unverifiable",
                detail=f"could not read the notification store: {exc}",
            )
    target = needle.encode("utf-8", "ignore")
    for (payload,) in rows:
        blob = payload if isinstance(payload, bytes) else str(payload).encode("utf-8", "ignore")
        if target in blob:
            return DeliveryResult(route="toast", delivered=True, evidence="observed_arrival")
    return DeliveryResult(
        route="toast",
        delivered=False,
        evidence="observed_absence",
        detail=f"not present among {len(rows)} notification(s) since {since.isoformat()}",
    )


def _secret_from_file(name: str) -> str:
    """Read only one named line from the workspace secrets file; never printed."""
    path = Path(os.environ.get(SECRETS_FILE_ENV, str(Path.home() / ".secrets" / "api_keys.env")))
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        key, sep, value = line.strip().removeprefix("export ").partition("=")
        if sep and key.strip() == name:
            return value.strip().strip("'\"")
    return ""


def _topic_from_secrets_file() -> str:
    return _secret_from_file(NTFY_TOPIC_ENV)


def ntfy_topic(topic: str | None = None) -> str | None:
    """Return the configured ntfy topic, or None when the route is not set up."""
    resolved = topic if topic is not None else (os.environ.get(NTFY_TOPIC_ENV, "") or _topic_from_secrets_file())
    return resolved.strip() or None


def _ntfy_missing(evidence: str) -> DeliveryResult:
    return DeliveryResult(
        route="ntfy",
        delivered=False,
        evidence=evidence,
        detail=f"no ntfy topic configured; set {NTFY_TOPIC_ENV}",
    )


def verify_ntfy_arrival(
    needle: str,
    *,
    since: datetime,
    topic: str | None = None,
    host: str = NTFY_HOST,
    timeout: float = 15.0,
) -> DeliveryResult:
    """Ask ntfy's server what it is holding, rather than trusting the POST's 200."""
    resolved = ntfy_topic(topic)
    if resolved is None:
        return _ntfy_missing("unverifiable")
    window = max(int((datetime.now(timezone.utc) - since).total_seconds()), MIN_NTFY_WINDOW_SECONDS)
    url = f"{host}/{resolved}/json?poll=1&since={window}s"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            payload = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return DeliveryResult(
            route="ntfy",
            delivered=False,
            evidence="unverifiable",
            detail=f"could not read the ntfy topic: {exc}",
        )
    messages = []
    for line in payload.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event") == "message":
            messages.append(event)
    for message in messages:
        haystack = f"{message.get('title', '')}\n{message.get('message', '')}"
        if needle in haystack:
            return DeliveryResult(route="ntfy", delivered=True, evidence="observed_at_broker")
    return DeliveryResult(
        route="ntfy",
        delivered=False,
        evidence="observed_absence",
        detail=f"not present among {len(messages)} message(s) in the last {window}s",
    )


def deliver_ntfy(
    title: str,
    body: str,
    *,
    topic: str | None = None,
    host: str = NTFY_HOST,
    timeout: float = 15.0,
    priority: str | None = None,
    tags: str | None = None,
    markdown: bool = True,
) -> DeliveryResult:
    """Publish to ntfy, then check the broker rather than trusting the POST."""
    resolved = ntfy_topic(topic)
    if resolved is None:
        return _ntfy_missing("not_configured")
    sent_at = datetime.now(timezone.utc)
    title_header = title if title.isascii() else Header(title, "utf-8").encode()
    headers = {"Title": title_header, "Priority": priority or "default"}
    if tags:
        headers["Tags"] = tags
    if not markdown:
        headers["Markdown"] = "no"
    request = urllib.request.Request(
        f"{host}/{resolved}",
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return DeliveryResult(route="ntfy", delivered=False, evidence="send_failed", detail=str(exc))
    if status != 200:
        return DeliveryResult(route="ntfy", delivered=False, evidence="send_failed", detail=f"ntfy returned HTTP {status}")
    result = DeliveryResult(route="ntfy", delivered=False, evidence="unverifiable", detail="arrival check did not run")
    for attempt in range(NTFY_SETTLE_ATTEMPTS):
        if attempt:
            time.sleep(NTFY_SETTLE_SECONDS)
        result = verify_ntfy_arrival(body[:64], since=sent_at, topic=resolved, host=host, timeout=timeout)
        if result.delivered:
            return result
    return result
