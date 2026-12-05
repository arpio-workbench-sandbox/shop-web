"""AWS Lambda entry point: runs the FastAPI app behind API Gateway (HTTP API, payload v2)."""

from mangum import Mangum

from .app import app

# lifespan="off": the app has no startup/shutdown hooks, so skip that protocol per invocation.
handler = Mangum(app, lifespan="off")
