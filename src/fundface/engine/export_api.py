"""Optional stateless export endpoints for the generated card and report.

Routes (registered by :func:`fundface.engine.api.create_app`):

- ``POST /export/card``   -> ``image/png``   (540x820 rating card)
- ``POST /export/report`` -> ``application/pdf`` (full breakdown)

Both accept only an already-reduced, PII-scanned ``Result`` JSON. A CAS PDF is
never accepted on the server. Nothing is cached, logged or persisted: each
request validates its own payload, renders bytes in memory and returns them as
an attachment. Renderer dependencies are optional; a missing one yields 503.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from .analyze import Result
from .export import ExportUnavailable, render_card_png, render_report_pdf
from .privacy import find_pii

_SAFE_NAME = re.compile(r"[^0-9A-Za-z._-]+")


def _filename(prefix: str, as_of: str, suffix: str) -> str:
    return f"{prefix}-{_SAFE_NAME.sub('-', as_of).strip('-')}.{suffix}"


def build_export_router() -> Any:
    """Build the export router. Imports FastAPI lazily, like ``create_app``."""
    try:
        from fastapi import APIRouter, HTTPException, Response
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "The API needs the optional 'api' extra: pip install 'fundface[api]'."
        ) from exc

    router = APIRouter(prefix="/export", tags=["export"])

    def parse_result(payload: dict[str, Any]) -> Result:
        if find_pii(json.dumps(payload)):
            raise HTTPException(status_code=400, detail="Payload contains PII-like data.")
        try:
            result = Result.model_validate(payload)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail="Invalid Result payload.") from exc
        if find_pii(result.model_dump_json()):
            raise HTTPException(status_code=500, detail="Refusing to export PII-like output.")
        return result

    def attachment(content: bytes, media_type: str, filename: str) -> Response:
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @router.post("/card")
    def export_card(payload: dict[str, Any]) -> Response:
        result = parse_result(payload)
        try:
            png = render_card_png(result)
        except ExportUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return attachment(png, "image/png", _filename("foliox-card", result.as_of, "png"))

    @router.post("/report")
    def export_report(payload: dict[str, Any]) -> Response:
        result = parse_result(payload)
        try:
            pdf = render_report_pdf(result)
        except ExportUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return attachment(pdf, "application/pdf", _filename("foliox-report", result.as_of, "pdf"))

    return router
