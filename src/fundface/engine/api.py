"""Optional thin stateless HTTP endpoint: ``POST /analyze``.

FastAPI is an OPTIONAL extra, not a hard dependency -- importing this module
without it raises a clear error. The endpoint never accepts a CAS file (that
would put a CAS on the server, which v1 explicitly rules out). It accepts an
already-reduced, PII-free ``Portfolio`` payload, checks it for PII patterns,
computes, checks the response again, and returns. No database, no auth, no
module-level user data: every request builds its own reference provider and all
request/result objects are local and released when the response is sent.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable

from pydantic import ValidationError

from .analyze import analyze
from .models import Portfolio
from .privacy import find_pii
from .reference import ReferenceData, get_reference


def create_app(reference_factory: Callable[[], ReferenceData] = get_reference):
    """Build a FastAPI app. ``reference_factory`` is injectable for tests."""
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.middleware.cors import CORSMiddleware
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "The API needs the optional 'api' extra: pip install 'fundface[api]'."
        ) from exc

    app = FastAPI(title="fundface engine", version="1.0")

    # The website runs on :3000 and calls only the two stateless export routes.
    # Origins are configurable so a hosted site can be added without code edits.
    origins = [
        origin.strip()
        for origin in os.environ.get("FOLIOXI_CORS_ORIGINS", "http://127.0.0.1:3000").split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["POST", "OPTIONS"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    # Export endpoints are optional at import time: Pillow/reportlab are only
    # needed when one of these routes is actually called.
    from .export_api import build_export_router

    app.include_router(build_export_router())

    @app.post("/analyze")
    def analyze_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
        if find_pii(json.dumps(payload)):
            raise HTTPException(status_code=400, detail="Payload contains PII-like data.")
        try:
            portfolio = Portfolio.model_validate(payload)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail="Invalid portfolio payload.") from exc

        reference = reference_factory()
        result = analyze(portfolio, reference)
        output = result.model_dump(mode="json")
        # Request-derived objects are local; they are released when this handler
        # returns. Nothing is cached, logged or persisted.
        del portfolio, result, reference
        if find_pii(json.dumps(output)):
            raise HTTPException(status_code=500, detail="Refusing to return PII-like output.")
        return output

    return app
