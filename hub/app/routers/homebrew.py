# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.api.security import require_auth
from app.db.homebrew_repo import HomebrewRepository

router = APIRouter(prefix="/api", tags=["homebrew"])


def _repo() -> HomebrewRepository:
    return HomebrewRepository()


@router.get("/homebrew/entities")
def list_entities(system: str | None = None, category: str | None = None, _: dict = Depends(require_auth)) -> list[dict[str, Any]]:
    return _repo().list_entities(system=system, category=category)


@router.post("/homebrew/entities")
def create_entity(payload: dict[str, Any], _: dict = Depends(require_auth)) -> dict[str, Any]:
    try:
        return _repo().upsert_entity(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/homebrew/entities/{entity_id}")
def update_entity(entity_id: str, payload: dict[str, Any], _: dict = Depends(require_auth)) -> dict[str, Any]:
    body = dict(payload)
    body["id"] = entity_id
    try:
        return _repo().upsert_entity(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/homebrew/entities/{entity_id}")
def delete_entity(entity_id: str, _: dict = Depends(require_auth)) -> dict[str, bool]:
    return {"deleted": _repo().delete_entity(entity_id)}


@router.get("/campaigns/{campaign_id}/rule-overrides")
def list_overrides(campaign_id: str, _: dict = Depends(require_auth)) -> list[dict[str, Any]]:
    return _repo().list_overrides(campaign_id)


@router.put("/campaigns/{campaign_id}/rule-overrides/{target_entity_id}")
def set_override(
    campaign_id: str,
    target_entity_id: str,
    payload: dict[str, Any],
    _: dict = Depends(require_auth),
) -> dict[str, Any]:
    try:
        return _repo().set_override(
            campaign_id,
            target_entity_id,
            str(payload.get("override_mode") or "PATCH"),
            homebrew_entity_id=payload.get("homebrew_entity_id"),
            patch_json=payload.get("patch_json"),
            notes=str(payload.get("notes") or ""),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/campaigns/{campaign_id}/rule-overrides/{target_entity_id}")
def delete_override(
    campaign_id: str,
    target_entity_id: str,
    _: dict = Depends(require_auth),
) -> dict[str, bool]:
    return {"deleted": _repo().delete_override(campaign_id, target_entity_id)}
