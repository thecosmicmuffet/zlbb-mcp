#!/usr/bin/env python3
"""Read-only MCP server for the community Zachtronics leaderboard (zlbb.faendir.com).

READ-ONLY by design: no submit, no game-api POSTs.
Polite User-Agent; optional local cache for file downloads.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

BASE_URL = os.environ.get("ZLBB_BASE_URL", "https://zlbb.faendir.com").rstrip("/")
CACHE_DIR = Path(os.environ.get("ZLBB_CACHE_DIR", Path(__file__).resolve().parent / "cache"))
USER_AGENT = os.environ.get(
    "ZLBB_USER_AGENT",
    "zlbb-mcp/0.1 (read-only; games-participation wedge; +https://github.com/thecosmicmuffet)",
)
TIMEOUT_SEC = float(os.environ.get("ZLBB_TIMEOUT_SEC", "30"))

_READ_PREFIXES = (
    "/om/",
    "/tis/",
    "/sc/",
    "/sz/",
    "/exa/",
    "/if/",
    "/kz/",
    "/cw/",
    "/fp/",
    "/fc/",
)

server = MCPServer(
    name="zlbb",
    title="Zachtronics Leaderboard Bot (read-only)",
    description=(
        "Read-only access to zlbb.faendir.com community leaderboards: "
        "puzzles, records, metrics, and file downloads. No submit."
    ),
    version="0.1.0",
    instructions=(
        "Use for Opus Magnum and other Zachtronics community records. "
        "Default game prefix is om (Opus Magnum). Never attempt submissions via this server."
    ),
)


def _safe_path(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    if ".." in path or path.startswith("//") or "://" in path:
        raise ValueError(f"unsafe path: {path}")
    if not any(path.startswith(p) for p in _READ_PREFIXES):
        raise ValueError(f"path not under allowed read prefixes: {path}")
    return path


def _get_json(path: str, query: dict[str, Any] | None = None) -> Any:
    path = _safe_path(path)
    url = BASE_URL + path
    if query:
        q = {k: v for k, v in query.items() if v is not None}
        if q:
            url += "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            body = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "json" in ctype or body[:1] in (b"{", b"["):
                return json.loads(body.decode("utf-8"))
            return {"_raw_content_type": ctype, "_raw_bytes": len(body)}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {e.code} for {path}: {detail}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"network error for {path}: {e}") from e


def _download_file(path: str, dest: Path) -> dict[str, Any]:
    path = _safe_path(path)
    url = BASE_URL + path
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        method="GET",
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            data = resp.read()
            ctype = resp.headers.get("Content-Type", "application/octet-stream")
            cd = resp.headers.get("Content-Disposition", "")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {e.code} for {path}: {detail}") from e

    m = re.search(r'filename="?([^\";]+)"?', cd)
    if m:
        safe = re.sub(r"[^\w.\-]+", "_", m.group(1))
        dest = dest.with_name(safe)

    dest.write_bytes(data)
    return {
        "path": str(dest),
        "bytes": len(data),
        "content_type": ctype,
        "source_url": url,
        "api_path": path,
    }


def _dumps(obj: Any, limit: int = 120_000) -> str:
    text = json.dumps(obj, indent=2, ensure_ascii=False, default=str)
    if len(text) > limit:
        return text[:limit] + f"\n… truncated ({len(text)} chars total)"
    return text


@server.tool(description="List Opus Magnum puzzles (id, displayName, group, type). Optional name substring filter.")
def om_list_puzzles(name_contains: str | None = None) -> str:
    puzzles = _get_json("/om/puzzles")
    if name_contains:
        needle = name_contains.lower()
        puzzles = [
            p
            for p in puzzles
            if needle in str(p.get("displayName", "")).lower()
            or needle in str(p.get("id", "")).lower()
        ]
    return _dumps({"count": len(puzzles), "puzzles": puzzles})


@server.tool(description="Get one Opus Magnum puzzle by id (e.g. P014).")
def om_get_puzzle(puzzle_id: str) -> str:
    return _dumps(_get_json(f"/om/puzzle/{urllib.parse.quote(puzzle_id)}"))


@server.tool(
    description="List records for an OM puzzle. include_frontier=true adds frontier entries when supported."
)
def om_list_records(puzzle_id: str, include_frontier: bool = True) -> str:
    data = _get_json(
        f"/om/puzzle/{urllib.parse.quote(puzzle_id)}/records",
        {"includeFrontier": str(include_frontier).lower()},
    )
    slim: list[Any] = []
    for rec in data if isinstance(data, list) else []:
        if isinstance(rec, dict):
            r = dict(rec)
            for key in ("solution", "gif"):
                if key in r and r[key] is not None:
                    val = r[key]
                    if isinstance(val, str) and len(val) > 80:
                        r[key] = f"<{key} present, {len(val)} chars — use om_download_record_file>"
                    elif not isinstance(val, str):
                        r[key] = f"<{key} present, type={type(val).__name__}>"
            slim.append(r)
        else:
            slim.append(rec)
    return _dumps({"count": len(slim), "records": slim})


@server.tool(description="Get the record for a puzzle+category pair.")
def om_get_record(puzzle_id: str, category_id: str) -> str:
    return _dumps(
        _get_json(
            f"/om/puzzle/{urllib.parse.quote(puzzle_id)}/category/{urllib.parse.quote(category_id)}/record"
        )
    )


@server.tool(description="List OM scoring categories.")
def om_list_categories() -> str:
    return _dumps(_get_json("/om/categories"))


@server.tool(description="List OM puzzle groups.")
def om_list_groups() -> str:
    return _dumps(_get_json("/om/groups"))


@server.tool(description="List OM collections (campaigns / DLC packs etc.).")
def om_list_collections() -> str:
    return _dumps(_get_json("/om/collections"))


@server.tool(description="List OM manifolds (metric manifolds for Pareto-style views).")
def om_list_manifolds() -> str:
    return _dumps(_get_json("/om/manifolds"))


@server.tool(description="List OM metrics definitions.")
def om_list_metrics() -> str:
    return _dumps(_get_json("/om/metrics"))


@server.tool(
    description="Download OM puzzle .puzzle file to local cache; returns path and size. Read-only."
)
def om_download_puzzle_file(puzzle_id: str) -> str:
    dest = CACHE_DIR / "puzzles" / f"{puzzle_id}.puzzle"
    info = _download_file(f"/om/puzzle/{urllib.parse.quote(puzzle_id)}/file", dest)
    return _dumps(info)


@server.tool(
    description="Download a record's solution file to local cache by puzzle_id and record_id."
)
def om_download_record_file(puzzle_id: str, record_id: str) -> str:
    dest = CACHE_DIR / "solutions" / f"{puzzle_id}_{record_id}.solution"
    info = _download_file(
        f"/om/puzzle/{urllib.parse.quote(puzzle_id)}/record/{urllib.parse.quote(record_id)}/file",
        dest,
    )
    return _dumps(info)


@server.tool(description="New OM records since ISO timestamp or epoch-ish path segment used by zlbb.")
def om_records_new(since: str) -> str:
    return _dumps(_get_json(f"/om/records/new/{urllib.parse.quote(since, safe='')}"))


@server.tool(description="OM record changes since a zlbb since token.")
def om_records_changes(since: str) -> str:
    return _dumps(_get_json(f"/om/records/changes/{urllib.parse.quote(since, safe='')}"))


@server.tool(
    description=(
        "Generic GET under allowed game prefixes (om, tis, sc, sz, …). "
        "path example: /om/puzzles or /tis/puzzles. Read-only."
    )
)
def zlbb_get(path: str, query_json: str | None = None) -> str:
    q = json.loads(query_json) if query_json else None
    return _dumps(_get_json(path, q))


@server.tool(description="Server status: base URL, cache dir, read-only flag.")
def zlbb_status() -> str:
    return _dumps(
        {
            "base_url": BASE_URL,
            "cache_dir": str(CACHE_DIR),
            "read_only": True,
            "submit_enabled": False,
            "user_agent": USER_AGENT,
        }
    )


if __name__ == "__main__":
    server.run(transport="stdio")
