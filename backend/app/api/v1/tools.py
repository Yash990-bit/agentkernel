from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.auth import require_api_key
from app.api.deps import get_container

router = APIRouter(prefix="/api/v1/tools", tags=["tools"], dependencies=[Depends(require_api_key)])


@router.get("")
async def list_tools() -> dict[str, object]:
    tools = get_container().registry.list_all()
    return {
        "tools": [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
                "risk_level": t.risk_level.value,
                "requires_approval": t.requires_approval,
                "source": t.source,
                "output_provenance": t.output_provenance.value,
            }
            for t in tools
        ]
    }
