# zlbb-mcp (read-only)

MCP server for the community Zachtronics leaderboard at [zlbb.faendir.com](https://zlbb.faendir.com/).

**Read-only:** no submit, no game-api writes.

## Setup

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Grok `~/.grok/config.toml`:

```toml
[mcp_servers.zlbb]
command = "C:\\git\\zlbb-mcp\\.venv\\Scripts\\python.exe"
args = ["C:\\git\\zlbb-mcp\\server.py"]
enabled = true
```

Restart Grok / new session so `zlbb` tools appear.

## Smoke test

```bash
.venv\Scripts\python.exe smoke_test.py
```
