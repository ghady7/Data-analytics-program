"""One-command launcher for DataCraft 7-Day Data Analytics Mastery Bootcamp."""

from __future__ import annotations

import uvicorn

from app.data_generator import ensure_data_ready
from app.database import init_db


def main() -> None:
    print("Preparing NovaCart Star Schema & Exports...")
    ensure_data_ready()
    init_db()
    print("DataCraft Bootcamp ready at: http://127.0.0.1:8000")
    print("Press Ctrl+C to stop the server.")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
