#!/usr/bin/env python3
"""GitHub-hosted ten-year republish job for 《给未来的一封信》.

Run by .github/workflows/tenyear.yml (daily, twice a day, forever).
There is no final year: the next due date is computed from the current year.
When a ten-year date is due (and has not been done yet), the script bumps the
visible release stamp, republishes the same 5 files to deed.page, and records
the new state. The workflow commits the state and site changes back to this
repository. A heartbeat commit about once a month keeps GitHub's scheduled
workflows from being disabled for 60 days of repository inactivity.

It never edits docs/letter.txt. The original text is checked against the
SHA-256 stored in docs/manifest.json before anything happens.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs"
STATE_FILE = ROOT / "state" / "cloud_state.json"
RELEASES = ROOT / "releases.md"
TZ = ZoneInfo("Asia/Shanghai")
HEARTBEAT_DAYS = 30

MANIFEST = json.loads((SITE / "manifest.json").read_text(encoding="utf-8"))
URL = MANIFEST["canonical_url"]
SLUG = URL.split("//", 1)[1].split(".deed.page", 1)[0]
EXPECTED_SHA = MANIFEST["original_text_sha256"]
STAMP_RE = re.compile(
    r'<span id="release-stamp">Time Capsule 001 · Release (\d+) · (\d{4})\.(\d{2})\.(\d{2})</span>'
)
FILES = {
    "index.html": "text/html; charset=utf-8",
    "letter.txt": "text/plain; charset=utf-8",
    "letter.md": "text/markdown; charset=utf-8",
    "llms.txt": "text/plain; charset=utf-8",
    "manifest.json": "application/json; charset=utf-8",
}


def now_cn() -> datetime:
    return datetime.now(timezone.utc).astimezone(TZ)


def due_decade_year(now: datetime) -> int | None:
    """The most recent ten-year anniversary that should already be published.

    2036-12-21, 2046-12-21, ... — no final year. Returning the due year
    (rather than only an exact-day match) is a catch-up: if the scheduled job
    did not run on 12-21, the next daily run still republishes the same node.
    """
    if now.year < 2036:
        return None
    y = 2036 + ((now.year - 2036) // 10) * 10
    if now.date() < date(y, 12, 21):
        y -= 10
    return y if y >= 2036 else None


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"last_decade_year": None, "last_version": None, "heartbeat": "2026-12-21"}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def note(text: str) -> None:
    stamp = now_cn().isoformat(timespec="seconds")
    with RELEASES.open("a", encoding="utf-8", newline="\n") as f:
        f.write(f"- {stamp} — {text}\n")
    print(stamp, text)


def http_with_retry(method: str, url: str, *, attempts: int = 4, **kwargs):
    last = None
    for i in range(1, attempts + 1):
        try:
            r = requests.request(method, url, timeout=(20, 120), **kwargs)
            if r.status_code >= 500:
                print("HTTP", r.status_code, "server error, retry", i)
                last = r
                time.sleep(4)
                continue
            return r
        except Exception as e:
            last = e
            print("HTTP attempt", i, "failed:", type(e).__name__)
            time.sleep(4)
    if isinstance(last, Exception):
        raise last
    return last


def bump_release(due_year: int) -> None:
    """Advance the visible release stamp + manifest to make this a new version."""
    due_date = date(due_year, 12, 21)
    stamp = f"{due_year}.12.21"
    html_path = SITE / "index.html"
    html_text = html_path.read_text(encoding="utf-8")
    m = STAMP_RE.search(html_text)
    if not m:
        raise RuntimeError("release-stamp span not found in docs/index.html")
    old_num = int(m.group(1))
    new_num = old_num + 1 if m.group(2) != str(due_year) else old_num
    new_span = f'<span id="release-stamp">Time Capsule 001 · Release {new_num} · {stamp}</span>'
    html_path.write_text(html_text[: m.start()] + new_span + html_text[m.end():], encoding="utf-8")
    manifest = json.loads((SITE / "manifest.json").read_text(encoding="utf-8"))
    manifest["release_number"] = new_num
    manifest["release_date"] = due_date.isoformat()
    (SITE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("release stamp ->", new_num, stamp)


def republish(due_year: int) -> int:
    token = os.environ.get("DEEDPAGE_TOKEN", "").strip()
    if not token:
        print("ERROR: DEEDPAGE_TOKEN secret is missing from the GitHub workflow.")
        return 1
    bump_release(due_year)
    files = {name: (name, (SITE / name).read_bytes(), ctype) for name, ctype in FILES.items()}
    headers = {
        "Authorization": "Bearer " + token,
        "X-Client": "GitHub Actions / ten-year-republish",
        "X-Merge": "1",
    }
    r = http_with_retry(
        "POST",
        "https://deed.page/v1/sites?slug=" + SLUG,
        files=files,
        headers=headers,
        attempts=3,
    )
    print("deed.page HTTP", r.status_code)
    try:
        data = r.json()
    except Exception:
        print(r.text[:1000])
        return 4
    print(json.dumps({k: v for k, v in data.items() if k not in ("token", "agent_note", "next_steps", "badge")},
                     ensure_ascii=False)[:1000])
    if r.status_code != 200 or not data.get("ok"):
        print("deed.page republish failed:", data.get("message"), data.get("error"))
        return 4
    state = load_state()
    state["last_decade_year"] = due_year
    state["last_version"] = data.get("version", state.get("last_version"))
    state["heartbeat"] = now_cn().date().isoformat()
    state["last_republish_at"] = now_cn().isoformat(timespec="seconds")
    save_state(state)
    note(f"十年节点 {due_year}-12-21 自动重发成功：{URL} · version {data.get('version', '?')} · 由 GitHub Actions 完成")
    return 0


def main() -> int:
    now = now_cn()
    state = load_state()

    actual = hashlib.sha256((SITE / "letter.txt").read_bytes()).hexdigest()
    if actual != EXPECTED_SHA:
        print("ABORT: docs/letter.txt SHA-256 does not match docs/manifest.json")
        print("actual:", actual, "expected:", EXPECTED_SHA)
        return 2
    print("original text hash OK:", actual)

    # Heartbeat: an occasional state commit keeps scheduled workflows active
    # (GitHub disables schedules after 60 days of repository inactivity).
    changed = False
    try:
        age = (now.date() - date.fromisoformat(state.get("heartbeat", "2026-12-21"))).days
    except Exception:
        age = 9999
    if age >= HEARTBEAT_DAYS:
        state["heartbeat"] = now.date().isoformat()
        save_state(state)
        changed = True
        print("heartbeat updated:", state["heartbeat"])
    else:
        print("heartbeat age:", age, "days (no change)")

    due = due_decade_year(now)
    print("now:", now.isoformat(timespec="seconds"), "| due:", due,
          "| last_done:", state.get("last_decade_year"))
    if due is None:
        print("not due yet; next due will be 2036-12-21")
        return 0
    if state.get("last_decade_year") is not None and int(state["last_decade_year"]) >= due:
        print("already republished for", due)
        return 0
    return republish(due)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        raise
