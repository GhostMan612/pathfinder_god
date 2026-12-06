# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.security import require_auth
from app.db.homebrew_repo import HomebrewRepository

router = APIRouter(prefix="/api", tags=["homebrew"])


class HomebrewEntityResponse(BaseModel):
    """One homebrew entity, allow-listed to the shape the spoke decodes
    (HomebrewEntityDto). The repo returns raw row dicts; the model is the
    contract, so a future table column cannot leak onto the wire."""

    id: str
    system: str
    category: str
    slug: str
    name: str
    level: int | None = None
    rarity: str = "common"
    source_book: str = "Homebrew"
    license: str = "HOMEBREW"
    is_remaster: int = 1
    mechanics_json: str = "{}"
    raw_text: str = ""
    traits: list[str] = []
    created_at: str = ""
    updated_at: str = ""


class CampaignRuleOverrideResponse(BaseModel):
    """One campaign rule override, as the spoke's CampaignRuleOverrideDto."""

    campaign_id: str
    target_entity_id: str
    override_mode: str
    homebrew_entity_id: str | None = None
    patch_json: str | None = None
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""


class DeletedResponse(BaseModel):
    deleted: bool = False


def _repo() -> HomebrewRepository:
    return HomebrewRepository()


@router.get("/homebrew/entities", response_model=list[HomebrewEntityResponse])
def list_entities(system: str | None = None, category: str | None = None, _: dict = Depends(require_auth)) -> list[HomebrewEntityResponse]:
    return [HomebrewEntityResponse(**e) for e in _repo().list_entities(system=system, category=category)]


@router.post("/homebrew/entities", response_model=HomebrewEntityResponse)
def create_entity(payload: dict[str, Any], _: dict = Depends(require_auth)) -> HomebrewEntityResponse:
    try:
        return HomebrewEntityResponse(**_repo().upsert_entity(payload))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/homebrew/entities/{entity_id}", response_model=HomebrewEntityResponse)
def update_entity(entity_id: str, payload: dict[str, Any], _: dict = Depends(require_auth)) -> HomebrewEntityResponse:
    body = dict(payload)
    body["id"] = entity_id
    try:
        return HomebrewEntityResponse(**_repo().upsert_entity(body))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/homebrew/entities/{entity_id}", response_model=DeletedResponse)
def delete_entity(entity_id: str, _: dict = Depends(require_auth)) -> DeletedResponse:
    return DeletedResponse(deleted=_repo().delete_entity(entity_id))


@router.get("/campaigns/{campaign_id}/rule-overrides", response_model=list[CampaignRuleOverrideResponse])
def list_overrides(campaign_id: str, _: dict = Depends(require_auth)) -> list[CampaignRuleOverrideResponse]:
    return [CampaignRuleOverrideResponse(**o) for o in _repo().list_overrides(campaign_id)]


@router.put("/campaigns/{campaign_id}/rule-overrides/{target_entity_id}", response_model=CampaignRuleOverrideResponse)
def set_override(
    campaign_id: str,
    target_entity_id: str,
    payload: dict[str, Any],
    _: dict = Depends(require_auth),
) -> CampaignRuleOverrideResponse:
    try:
        return CampaignRuleOverrideResponse(
            **_repo().set_override(
                campaign_id,
                target_entity_id,
                str(payload.get("override_mode") or "PATCH"),
                homebrew_entity_id=payload.get("homebrew_entity_id"),
                patch_json=payload.get("patch_json"),
                notes=str(payload.get("notes") or ""),
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/campaigns/{campaign_id}/rule-overrides/{target_entity_id}", response_model=DeletedResponse)
def delete_override(
    campaign_id: str,
    target_entity_id: str,
    _: dict = Depends(require_auth),
) -> DeletedResponse:
    return DeletedResponse(deleted=_repo().delete_override(campaign_id, target_entity_id))
