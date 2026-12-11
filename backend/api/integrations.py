from dataclasses import asdict
from typing import List

from fastapi import APIRouter, Depends

from authentication.dependencies import get_current_user
from database.models import User
from integrations.registry import get_integrations_status
from tools.registry import get_tool_registry

router = APIRouter(tags=["Integrations & Tools"])


@router.get("/integrations")
async def list_integrations(
    current_user: User = Depends(get_current_user),
) -> List[dict]:
    items = await get_integrations_status()
    return [item.to_dict() for item in items]


@router.get("/tools")
async def list_tools(
    current_user: User = Depends(get_current_user),
) -> List[dict]:
    return [asdict(tool) for tool in get_tool_registry().list_tools()]
