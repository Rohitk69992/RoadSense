from urllib.parse import urlsplit

import uvicorn

from core import cfg

if __name__ == "__main__":
    url = urlsplit(cfg.origin)
    if not url.hostname or url.scheme != "http" or not url.port:
        raise SystemExit("For HTTPS, run behind a TLS gateway")
    uvicorn.run(
        "main:app",
        host=url.hostname,
        port=url.port,
        access_log=False,
        proxy_headers=False,
        limit_concurrency=48,
        timeout_graceful_shutdown=15,
    )
