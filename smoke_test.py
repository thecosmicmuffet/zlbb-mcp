"""Smoke-test HTTP helpers without starting MCP stdio."""
from server import _get_json, _dumps, _download_file, CACHE_DIR, zlbb_status


def main() -> None:
    print("=== status ===")
    print(zlbb_status())
    puzzles = _get_json("/om/puzzles")
    print(f"count={len(puzzles)} first={puzzles[0] if puzzles else None}")
    print(_dumps(_get_json("/om/puzzle/P014"))[:500])
    recs = _get_json("/om/puzzle/P014/records", {"includeFrontier": "true"})
    print(f"records={len(recs)}")
    info = _download_file("/om/puzzle/P014/file", CACHE_DIR / "puzzles" / "P014.puzzle")
    print(info)
    print("OK")


if __name__ == "__main__":
    main()
