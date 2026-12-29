"""Run in the isolated child only. Read business configuration once via stdin."""

import json
import sys
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    import service

    service.resources = json.load(sys.stdin)
    sys.stdin.close()
    uvicorn.run("server:app", uds="app.sock", access_log=False)
