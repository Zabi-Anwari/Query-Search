"""Run the API for development and restart it whenever a Python file changes.

Usage (from ``backend``): ``python -m api.dev [--port 8000] [--host 127.0.0.1]``

``uvicorn --reload`` restarts its worker on Windows by sending it a Ctrl+C console
event. A server started from a script (``scripts/dev.ps1``) never receives that
event, so the reload hung and the old code kept running. watchfiles, which
uvicorn uses to watch files anyway, stops the old process directly and starts a
fresh one, on every platform.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn
from watchfiles import PythonFilter, run_process

BACKEND = Path(__file__).resolve().parents[1]
WATCHED = [BACKEND / "api", BACKEND / "library_search"]


def serve(host: str, port: int) -> None:
    """One server process; a change stops it and starts another."""
    uvicorn.run("api.main:app", host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the API and restart it when a Python file changes.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print(f"Watching {', '.join(str(p) for p in WATCHED)} for changes", flush=True)
    run_process(*WATCHED, target=serve, args=(args.host, args.port), watch_filter=PythonFilter())


if __name__ == "__main__":
    main()
