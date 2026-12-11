from fastapi import FastAPI
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

DEFAULT_TIME = "100/minute"

# TODO: Before deploying: behind Traefik, every request seems to come from Traefik's IP,
#  so all users share one limit. The fix is in compose.yml; this file needs no change:
#  1. Give the default network a fixed subnet (compose "networks" -> "ipam").
#  2. Set FORWARDED_ALLOW_IPS on the backend to that subnet, so Uvicorn trusts
#     Traefik's X-Forwarded-For header and puts the real IP in request.client.host.
#  Check: call the API through Traefik (localhost:80); the backend log should no longer
#  show Traefik's IP. Keep get_remote_address; don't switch to get_ipaddr (spoofable).
#  Also: default_limits below does nothing (there's no SlowAPIMiddleware), so remove it.
limiter =Limiter(key_func=get_remote_address, default_limits=[DEFAULT_TIME])


def limiter_init(app: FastAPI):
    app.state.limiter = limiter
    # Docs: https://slowapi.readthedocs.io/en/latest/
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore Docs say to do it this way
