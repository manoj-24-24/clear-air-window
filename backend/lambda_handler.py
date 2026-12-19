"""AWS Lambda entry point for the Clear Air Window FastAPI app.

Used only when the app runs on AWS Lambda behind API Gateway (HTTP API).
It is not needed for local development.

The handler needs the ``mangum`` package, which is bundled by
scripts/build_aws.py. Because Lambda has no startup event here (lifespan="off"),
sample grounds are seeded once on cold start.
"""

from __future__ import annotations

import os

try:
    from mangum import Mangum  # type: ignore
except Exception:  # pragma: no cover - optional dependency for local runs
    Mangum = None  # type: ignore

if Mangum is not None:
    from . import grounds
    from .main import app

    try:
        grounds.init_sample_grounds()
    except Exception:  # table may not exist yet during first deploy
        pass

    # API Gateway HTTP API with a named stage (for example /prod) keeps the
    # stage in the raw path. Strip it so FastAPI sees /health, /api/... .
    stage_path = os.getenv("API_STAGE_PATH") or None
    handler = Mangum(app, lifespan="off", api_gateway_base_path=stage_path)
else:
    handler = None
