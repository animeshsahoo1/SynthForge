"""``python -m synthforge.api`` starts the server on 0.0.0.0 (port from APP_PORT, default 8080)."""

import os

import uvicorn

from .app import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("APP_PORT", "8080")))
