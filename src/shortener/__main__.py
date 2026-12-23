"""Start the server: ``python -m shortener``."""

import os
import sys

import uvicorn

from .app import create_app
from .config import ConfigError


def main() -> None:
    try:
        app = create_app()
    except ConfigError as error:
        sys.exit(f"Configuration error: {error}")
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        access_log=False,  # our JSON middleware logs requests
        timeout_keep_alive=5,
        limit_concurrency=100,
    )


if __name__ == "__main__":
    main()
