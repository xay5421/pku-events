"""Fetch events from xiaobei API and store in database."""

import hashlib
import sys
import time
from datetime import datetime, timezone, timedelta

import httpx

from config import API_BASE, EVENT_TYPES, FETCH_LIMIT
from db_setup import get_db, init_db


def url_hash(event: dict) -> str:
    """Generate a unique hash for deduplication."""
    key = f"{event.get('event_name', '')}|{event.get('start_time', '')}|{event.get('url', '')}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def parse_time(raw: str) -> str | None:
    """Parse 'Tue, 31 Mar 2026 10:10:00 GMT' to ISO format with +08:00."""
    if not raw:
        return None
    try:
        dt = datetime.strptime(raw, "%a, %d %b %Y %H:%M:%S %Z")
        dt = dt.replace(tzinfo=timezone.utc)
        dt_local = dt.astimezone(timezone(timedelta(hours=8)))
        return dt_local.isoformat()
    except ValueError:
        return raw


def fetch_type(client: httpx.Client, event_type: str, offset: int = 0, limit: int = FETCH_LIMIT) -> list[dict]:
    """Fetch one page of events for a given type."""
    resp = client.get(API_BASE, params={
        "event_type": event_type,
        "offset": offset,
        "limit": limit,
    })
    resp.raise_for_status()
    data = resp.json()
    return data.get("activity", [])


def store_events(events: list[dict], event_type: str) -> int:
    """Store events in DB, return count of newly inserted."""
    conn = get_db()
    inserted = 0
    for ev in events:
        h = url_hash(ev)
        try:
            conn.execute(
                """INSERT INTO events
                   (event_type, event_name, account, event_organizer,
                    event_location, start_time, event_introduction, url, url_hash)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event_type,
                    ev.get("event_name", ""),
                    ev.get("account", ""),
                    ev.get("event_organizer", ""),
                    ev.get("event_location", ""),
                    parse_time(ev.get("start_time", "")),
                    ev.get("event_introduction", ""),
                    ev.get("url", ""),
                    h,
                ),
            )
            inserted += 1
        except Exception:
            # duplicate, skip
            pass
    conn.commit()
    conn.close()
    return inserted


def fetch_all():
    """Fetch all event types and store."""
    init_db()
    total_new = 0
    client = httpx.Client(
        headers={"User-Agent": "Mozilla/5.0 (pku-event-bot/1.0)"},
        timeout=30,
    )
    for et in EVENT_TYPES:
        try:
            events = fetch_type(client, et)
            n = store_events(events, et)
            total_new += n
            print(f"[{et}] fetched {len(events)}, new {n}")
        except Exception as e:
            print(f"[{et}] error: {e}", file=sys.stderr)
        time.sleep(1)  # be polite
    client.close()
    print(f"Done. Total new: {total_new}")
    return total_new


if __name__ == "__main__":
    fetch_all()
