#!/usr/bin/env python3
"""Fetch PKU events and send daily summary to Feishu as interactive cards.

Runs independently of OpenClaw — zero token cost.
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta

import httpx

# --- Project imports ---
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scraper import fetch_all
from db_setup import get_db

# --- Config (from config_local.py, fallback to env vars) ---
try:
    from config_local import FEISHU_APP_ID, FEISHU_APP_SECRET
    from config_local import FEISHU_OPEN_IDS  # list of open_ids
except ImportError:
    try:
        from config_local import FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_OPEN_ID
        FEISHU_OPEN_IDS = [FEISHU_OPEN_ID]
    except ImportError:
        FEISHU_APP_ID = os.environ["FEISHU_APP_ID"]
        FEISHU_APP_SECRET = os.environ["FEISHU_APP_SECRET"]
        # Comma-separated list of open_ids, or single value
        _ids = os.environ.get("FEISHU_OPEN_IDS", os.environ.get("FEISHU_OPEN_ID", ""))
        FEISHU_OPEN_IDS = [x.strip() for x in _ids.split(",") if x.strip()]
FEISHU_API = "https://open.feishu.cn/open-apis"

TZ = timezone(timedelta(hours=8))

TYPE_EMOJI = {
    "lecture": "🎓",
    "show": "🎭",
    "recruitment": "💼",
    "other": "📌",
}
TYPE_LABEL = {
    "lecture": "讲座",
    "show": "演出",
    "recruitment": "招聘",
    "other": "其他",
}
TYPE_COLOR = {
    "lecture": "green",
    "show": "purple",
    "recruitment": "blue",
    "other": "grey",
}


def get_tenant_token() -> str:
    """Get Feishu tenant access token."""
    resp = httpx.post(
        f"{FEISHU_API}/auth/v3/tenant_access_token/internal",
        json={"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Failed to get token: {data}")
    return data["tenant_access_token"]


def get_upcoming_events(days: int = 7) -> list[dict]:
    """Query DB for events starting within the next N days."""
    now = datetime.now(TZ)
    end = now + timedelta(days=days)

    conn = get_db()
    rows = conn.execute(
        """SELECT event_type, event_name, event_location, start_time, 
                  event_organizer, event_introduction, url
           FROM events 
           WHERE start_time >= ? AND start_time <= ?
           ORDER BY start_time ASC""",
        (now.isoformat(), end.isoformat()),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_recent_new_events(hours: int = 24) -> list[dict]:
    """Get events fetched in the last N hours that start within 7 days."""
    now = datetime.now(TZ)
    end = now + timedelta(days=7)
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    rows = conn.execute(
        """SELECT event_type, event_name, event_location, start_time,
                  event_organizer, event_introduction, url
           FROM events
           WHERE fetched_at >= ?
             AND start_time >= ? AND start_time <= ?
           ORDER BY start_time ASC""",
        (cutoff, now.isoformat(), end.isoformat()),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def dedup_events(events: list[dict]) -> list[dict]:
    """Remove duplicate events (same name + same start time)."""
    seen = set()
    result = []
    for ev in events:
        key = (ev["event_name"], ev.get("start_time", ""))
        if key not in seen:
            seen.add(key)
            result.append(ev)
    return result


def build_event_element(ev: dict) -> list[dict]:
    """Build card elements for a single event."""
    emoji = TYPE_EMOJI.get(ev["event_type"], "📌")
    label = TYPE_LABEL.get(ev["event_type"], ev["event_type"])
    color = TYPE_COLOR.get(ev["event_type"], "grey")
    name = ev["event_name"]
    location = ev["event_location"] or "未知地点"

    # Parse time
    time_str = ""
    if ev["start_time"]:
        try:
            dt = datetime.fromisoformat(ev["start_time"])
            time_str = dt.strftime("%m/%d %H:%M")
        except ValueError:
            time_str = ev["start_time"]

    intro = (ev["event_introduction"] or "")[:100]
    if len(ev.get("event_introduction", "") or "") > 100:
        intro += "..."

    elements = []

    # Event title with tag
    columns = [
        {
            "tag": "column",
            "width": "weighted",
            "weight": 1,
            "vertical_align": "top",
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"**{emoji} {name}**",
                    },
                },
            ],
        },
        {
            "tag": "column",
            "width": "auto",
            "vertical_align": "top",
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"<font color='{color}'>**{label}**</font>",
                    },
                },
            ],
        },
    ]
    elements.append({
        "tag": "column_set",
        "flex_mode": "none",
        "background_style": "default",
        "columns": columns,
    })

    # Time + location
    info_parts = []
    if time_str:
        info_parts.append(f"🕐 {time_str}")
    info_parts.append(f"📍 {location}")
    elements.append({
        "tag": "div",
        "text": {
            "tag": "lark_md",
            "content": "  ".join(info_parts),
        },
    })

    # Introduction
    if intro:
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": intro,
            },
        })

    # Link button
    if ev.get("url"):
        elements.append({
            "tag": "action",
            "actions": [
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "查看详情"},
                    "type": "primary",
                    "multi_url": {
                        "url": ev["url"],
                    },
                },
            ],
        })

    return elements


def build_card(upcoming: list[dict], new_events: list[dict]) -> dict:
    """Build the interactive card JSON."""
    now = datetime.now(TZ)
    upcoming = dedup_events(upcoming)

    elements = []

    # Summary line
    if upcoming:
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"⏰ 未来 7 天共 **{len(upcoming)}** 条活动",
            },
        })
        elements.append({"tag": "hr"})

        for i, ev in enumerate(upcoming):
            elements.extend(build_event_element(ev))
            if i < len(upcoming) - 1:
                elements.append({"tag": "hr"})
    else:
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": "⏰ 未来 7 天暂无活动",
            },
        })

    # New events section
    if new_events:
        new_events = dedup_events(new_events)
        upcoming_keys = {(e["event_name"], e.get("start_time", "")) for e in upcoming}
        truly_new = [e for e in new_events if (e["event_name"], e.get("start_time", "")) not in upcoming_keys]
        if truly_new:
            elements.append({"tag": "hr"})
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"🆕 最近 24h 新增 **{len(truly_new)}** 条",
                },
            })
            elements.append({"tag": "hr"})
            for i, ev in enumerate(truly_new):
                elements.extend(build_event_element(ev))
                if i < len(truly_new) - 1:
                    elements.append({"tag": "hr"})

    # Footer
    elements.append({
        "tag": "note",
        "elements": [
            {
                "tag": "plain_text",
                "content": f"自动推送 · 数据来源: 小北平台 · {now.strftime('%H:%M')}",
            },
        ],
    })

    card = {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {
                "tag": "plain_text",
                "content": f"📅 北大活动日报 · {now.strftime('%Y-%m-%d %A')}",
            },
            "template": "indigo",
        },
        "elements": elements,
    }
    return card


def send_feishu_card(token: str, open_id: str, card: dict):
    """Send interactive card to a Feishu user."""
    resp = httpx.post(
        f"{FEISHU_API}/im/v1/messages",
        params={"receive_id_type": "open_id"},
        headers={"Authorization": f"Bearer {token}"},
        json={
            "receive_id": open_id,
            "msg_type": "interactive",
            "content": json.dumps(card),
        },
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Send to {open_id} failed: {data}")
    print(f"Card sent to {open_id}: {data['data']['message_id']}")


def send_to_all(token: str, open_ids: list[str], card: dict):
    """Send card to multiple users. Continues on individual failures."""
    success, failed = 0, 0
    for oid in open_ids:
        try:
            send_feishu_card(token, oid, card)
            success += 1
        except Exception as e:
            print(f"Failed to send to {oid}: {e}", file=sys.stderr)
            failed += 1
    print(f"Send complete: {success} succeeded, {failed} failed, {len(open_ids)} total")


def main():
    # Step 1: Fetch latest events
    print("Fetching events...")
    try:
        new_count = fetch_all()
        print(f"Fetched {new_count} new events")
    except Exception as e:
        print(f"Fetch error (continuing with existing data): {e}", file=sys.stderr)

    # Step 2: Query upcoming + new
    upcoming = get_upcoming_events(days=7)
    new_events = get_recent_new_events(hours=24)

    if not upcoming and not new_events:
        print("No upcoming or new events, sending brief update anyway")

    # Step 3: Build card
    card = build_card(upcoming, new_events)

    # Step 4: Send to Feishu
    if not FEISHU_OPEN_IDS:
        print("No recipients configured (FEISHU_OPEN_IDS is empty)", file=sys.stderr)
        sys.exit(1)
    print(f"Sending to {len(FEISHU_OPEN_IDS)} recipient(s)...")
    token = get_tenant_token()
    send_to_all(token, FEISHU_OPEN_IDS, card)
    print("Done!")


if __name__ == "__main__":
    main()
