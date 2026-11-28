# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterator

PACKS_ROOT = Path("pf2e-git/packs/pf2e")
SYSTEM_MANIFEST = Path("pf2e-git/system.pf2e.json")

UUID_RE = re.compile(r"@UUID\[([^\]]+)\]")
COMPENDIUM_RE = re.compile(r"@Compendium\[([^\]]+)\]")
TAG_RE = re.compile(r"<[^>]+>")
SLUG_RE = re.compile(r"[^a-z0-9]+")

ACTOR_TYPES = {"npc", "character", "familiar", "vehicle", "hazard"}
CATEGORY_BY_PACK = {
    "spells": "spell",
    "rituals": "spell",
    "feats": "feat",
    "actions": "action",
    "adventure-specific-actions": "action",
    "conditions": "condition",
    "equipment": "equipment",
    "classes": "class",
    "class-features": "class_feature",
    "ancestries": "ancestry",
    "heritages": "heritage",
    "backgrounds": "background",
    "deities": "deity",
    "hazards": "hazard",
    "feat-effects": "effect",
    "spell-effects": "effect",
    "equipment-effects": "effect",
    "bestiary-effects": "effect",
    "other-effects": "effect",
    "campaign-effects": "effect",
    "buffs": "effect",
}
CATEGORY_BY_TYPE = {
    "spell": "spell",
    "feat": "feat",
    "action": "action",
    "condition": "condition",
    "equipment": "equipment",
    "weapon": "equipment",
    "armor": "equipment",
    "shield": "equipment",
    "consumable": "equipment",
    "treasure": "equipment",
    "class": "class",
    "classfeature": "class_feature",
    "ancestry": "ancestry",
    "heritage": "heritage",
    "background": "background",
    "deity": "deity",
    "effect": "effect",
    "hazard": "hazard",
}
CORE_OVERRIDES = {
    "pathfinder-monster-core": ("Pathfinder Monster Core", "ORC", 1),
    "pathfinder-monster-core-2": ("Pathfinder Monster Core 2", "ORC", 1),
    "pathfinder-npc-core": ("Pathfinder NPC Core", "ORC", 1),
    "pathfinder-bestiary": ("Pathfinder Bestiary", "OGL", 0),
    "pathfinder-bestiary-2": ("Pathfinder Bestiary 2", "OGL", 0),
    "pathfinder-bestiary-3": ("Pathfinder Bestiary 3", "OGL", 0),
    "bestiary-ability-glossary-srd": ("Bestiary Ability Glossary", "OGL", 0),
    "bestiary-family-ability-glossary": ("Bestiary Family Ability Glossary", "ORC", 1),
}
REMASTER_PACKS = {
    "pathfinder-monster-core",
    "pathfinder-monster-core-2",
    "pathfinder-npc-core",
    "battlecry-bestiary",
    "draconic-codex-bestiary",
    "bestiary-family-ability-glossary",
}
ALLOWED_LICENSES = {"ORC", "OGL", "CUP", "UNKNOWN"}


def slugify(value: str) -> str:
    text = html.unescape(str(value or "")).strip().lower()
    text = SLUG_RE.sub("-", text).strip("-")
    return text or "unnamed"


def strip_html(value: str) -> str:
    return " ".join(html.unescape(TAG_RE.sub(" ", str(value or ""))).split())


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def load_pack_labels(external_root: Path) -> dict[str, str]:
    path = external_root / SYSTEM_MANIFEST
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    labels: dict[str, str] = {}
    for pack in data.get("packs", []):
        if not isinstance(pack, dict):
            continue
        name = pack.get("name")
        label = pack.get("label")
        if isinstance(name, str) and isinstance(label, str):
            labels[name] = label
    return labels


def category_for(pack_dir: str, doc_type: str, category_hint: str) -> str:
    if category_hint in ("bestiary", "hazard"):
        return category_hint
    if doc_type in ACTOR_TYPES:
        return "hazard" if doc_type == "hazard" or pack_dir == "hazards" else "bestiary"
    if pack_dir in CATEGORY_BY_PACK:
        return CATEGORY_BY_PACK[pack_dir]
    if pack_dir.endswith("-effects"):
        return "effect"
    if pack_dir.endswith("-bestiary"):
        return "bestiary"
    return CATEGORY_BY_TYPE.get(doc_type, "other")


def clean_publication(pub: Any) -> tuple[str, str, int] | None:
    if not isinstance(pub, dict):
        return None
    title = str(pub.get("title") or "").strip()
    if not title:
        return None
    license_id = str(pub.get("license") or "").strip().upper()
    if license_id not in ALLOWED_LICENSES:
        license_id = "UNKNOWN"
    remaster = 1 if pub.get("remaster") is True else 0
    return title, license_id, remaster


def source_waterfall(
    pack_dir: str,
    system: dict[str, Any],
    doc: dict[str, Any],
    labels: dict[str, str],
) -> tuple[str, str, int]:
    direct = clean_publication(system.get("publication"))
    if direct is not None:
        return direct
    override = CORE_OVERRIDES.get(pack_dir)
    if override is not None:
        return override
    label = labels.get(pack_dir)
    if label:
        remaster = 1 if pack_dir in REMASTER_PACKS else 0
        return label, "ORC" if remaster else "OGL", remaster
    candidates: Counter[tuple[str, str, int]] = Counter()
    for item in as_list(doc.get("items")):
        if not isinstance(item, dict):
            continue
        item_system = item.get("system")
        if not isinstance(item_system, dict):
            continue
        found = clean_publication(item_system.get("publication"))
        if found is not None:
            candidates[found] += 1
    if candidates:
        return candidates.most_common(1)[0][0]
    return "Unknown Source", "UNKNOWN", 0


def collect_uuids(value: Any, found: set[str]) -> None:
    if isinstance(value, str):
        match_groups = UUID_RE.findall(value) + COMPENDIUM_RE.findall(value)
        for group in match_groups:
            head = group.split("|", 1)[0].strip()
            if head:
                found.add(head)
        return
    if isinstance(value, dict):
        for child in value.values():
            collect_uuids(child, found)
        return
    if isinstance(value, list):
        for child in value:
            collect_uuids(child, found)


def uuid_label(value: str) -> str:
    if "|" in value:
        return value.split("|", 1)[1].strip()
    return value.rsplit(".", 1)[-1].replace("-", " ").strip()


def mechanics_for(
    system: dict[str, Any],
    category: str,
    doc: dict[str, Any],
    traits: dict[str, Any],
    traditions: list[str],
) -> dict[str, Any]:
    mechanics: dict[str, Any] = {
        "actions": system.get("actions"),
        "actionType": system.get("actionType"),
        "traditions": traditions,
        "level": system.get("level"),
        "rarity": traits.get("rarity", "common"),
        "size": (traits.get("size") or {}).get("value") if isinstance(traits.get("size"), dict) else None,
        "prerequisites": (system.get("prerequisites") or {}).get("value")
        if isinstance(system.get("prerequisites"), dict)
        else None,
        "heightening": system.get("heightening"),
        "area": system.get("area"),
        "range": system.get("range"),
        "target": system.get("target"),
        "defense": system.get("defense"),
        "duration": system.get("duration"),
        "time": system.get("time"),
        "rules": system.get("rules", []),
    }
    if category in ("bestiary", "hazard"):
        items = [item for item in as_list(doc.get("items")) if isinstance(item, dict)]
        mechanics["attributes"] = system.get("attributes")
        mechanics["abilities"] = system.get("abilities")
        mechanics["skills"] = system.get("skills")
        mechanics["strikes"] = [
            {
                "name": item.get("name"),
                "type": item.get("type"),
                "attack": (item.get("system") or {}).get("attack"),
                "damage": (item.get("system") or {}).get("damage"),
                "traits": (item.get("system") or {}).get("traits"),
            }
            for item in items
            if item.get("type") in ("melee", "ranged", "weapon")
        ]
        mechanics["spellcasting"] = [
            {
                "name": item.get("name"),
                "level": (item.get("system") or {}).get("level"),
                "spells": [
                    nested.get("name")
                    for nested in as_list(item.get("items"))
                    if isinstance(nested, dict)
                ],
            }
            for item in items
            if item.get("type") == "spellcastingEntry"
        ]
    return mechanics


def raw_text_for(
    name: str,
    category: str,
    level: Any,
    traits: list[str],
    source_book: str,
    system: dict[str, Any],
) -> str:
    description = system.get("description")
    if isinstance(description, dict):
        body = str(description.get("value") or "")
    else:
        body = str(description or "")
    body = UUID_RE.sub(lambda match: uuid_label(match.group(1)), body)
    body = COMPENDIUM_RE.sub(lambda match: uuid_label(match.group(1)), body)
    body = strip_html(body)
    level_text = str(level.get("value")) if isinstance(level, dict) and level.get("value") is not None else ""
    if not level_text:
        level_text = str(level) if level is not None else "-"
    header = f"{name} | 2E {category} | Level {level_text} | {', '.join(traits[:8])} | {source_book}"
    return f"{header}\n{body}" if body else header


def iter_documents(external_root: Path) -> Iterator[dict[str, Any]]:
    packs_root = external_root / PACKS_ROOT
    labels = load_pack_labels(external_root)
    paths = sorted(path for path in packs_root.rglob("*.json") if not path.name.startswith("_"))
    for path in paths:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        relative = path.relative_to(packs_root)
        pack_dir = relative.parts[0]
        doc_type = str(doc.get("type") or "")
        system = doc.get("system")
        if not isinstance(system, dict):
            system = {}
        traits = system.get("traits")
        if not isinstance(traits, dict):
            traits = {}
        category = category_for(pack_dir, doc_type, "")
        name = str(doc.get("name") or path.stem).strip() or path.stem
        slug = str(system.get("slug") or "").strip() or slugify(name)
        source_book, license_id, remaster = source_waterfall(pack_dir, system, doc, labels)
        trait_values = [str(value) for value in as_list(traits.get("value")) if value]
        traditions = [
            str(value)
            for value in as_list(traits.get("traditions"))
            if value
        ]
        if not traditions:
            nested = system.get("traditions")
            if isinstance(nested, dict):
                traditions = [str(value) for value in as_list(nested.get("value")) if value]
        trait_values.extend(f"tradition:{value}" for value in traditions)
        doc_id = str(doc.get("_id") or path.stem)
        found_uuids: set[str] = set()
        collect_uuids(doc, found_uuids)
        edges: list[dict[str, Any]] = []
        for uuid in sorted(found_uuids):
            edges.append({"rel_type": "UUID_REF", "dst_raw": uuid, "meta": None})
        if category in ("bestiary", "hazard"):
            for item in as_list(doc.get("items")):
                if not isinstance(item, dict) or item.get("type") != "spell":
                    continue
                item_system = item.get("system") if isinstance(item.get("system"), dict) else {}
                target = str(
                    item_system.get("sourceId")
                    or item.get("name")
                    or ""
                )
                if target:
                    edges.append(
                        {
                            "rel_type": "CASTS_SPELL",
                            "dst_raw": target,
                            "meta": {"item_id": item.get("_id")},
                        }
                    )
        prerequisites = system.get("prerequisites")
        prereq_values: list[Any] = []
        if isinstance(prerequisites, dict):
            prereq_values = as_list(prerequisites.get("value"))
        elif isinstance(prerequisites, list):
            prereq_values = prerequisites
        for prereq in prereq_values:
            text = prereq.get("value") if isinstance(prereq, dict) else prereq
            if text:
                edges.append(
                    {"rel_type": "REQUIRES_FEAT", "dst_raw": str(text), "meta": None}
                )
        actor_type = "Actor" if category in ("bestiary", "hazard") else "Item"
        upstream_uuid = f"Compendium.pf2e.{pack_dir}.{actor_type}.{doc_id}"
        entity = {
            "id": f"2E:{category}:{slug}",
            "system": "2E",
            "category": category,
            "slug": slug,
            "name": name,
            "level": (system.get("level") or {}).get("value")
            if isinstance(system.get("level"), dict)
            else system.get("level"),
            "rarity": str(traits.get("rarity") or "common"),
            "source_book": source_book,
            "license": license_id,
            "is_remaster": remaster,
            "upstream_uuid": upstream_uuid,
            "mechanics": mechanics_for(system, category, doc, traits, traditions),
            "raw_text": raw_text_for(name, category, system.get("level"), trait_values, source_book, system),
        }
        yield {"entity": entity, "traits": trait_values, "edges": edges}
