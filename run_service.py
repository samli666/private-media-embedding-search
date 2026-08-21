"""Executable entry point for the media delivery service."""

import uvicorn

from media_delivery import create_service


service = create_service()


if __name__ == "__main__":
    uvicorn.run(service, host="127.0.0.1", port=8000)
