# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any, Iterator

import yaml

SYSTEM_REPO = Path("pf1e-git")
CONTENT_REPO = Path("pf1e-content-git")
SOURCE_REGISTRY = Path("pf1e-git/module/registry/sources.mjs")
SKIP_PACKS = {"macros", "roll-tables", "tables", "magic-tables", "encounter-tables"}
SUFFIX_RE = re.compile(r"(?:\.|_)([A-Za-z0-9]{16})$")
UUID_RE = re.compile(r"@UUID\[([^\]]+)\]")
COMPENDIUM_RE = re.compile(r"@Compendium\[([^\]]+)\]")
TAG_RE = re.compile(r"<[^>]+>")
SLUG_RE = re.compile(r"[^a-z0-9]+")
REGISTRY_RE = re.compile(r'([A-Za-z0-9_]+):\s*\{[^}]*?name:\s*"([^"]+)"', re.DOTALL)

CATEGORY_BY_DIR = {
    "spells": "spell",
    "pf-spells": "spell",
    "occult-rituals": "spell",
    "pf-occult-rituals": "spell",
    "feats": "feat",
    "pf-feats": "feat",
    "basic-monsters": "bestiary",
    "companions": "bestiary",
    "pf-companions": "bestiary",
    "pf-familiars": "bestiary",
    "monster-templates": "bestiary",
    "template-abilities": "bestiary",
    "monster-abilities": "bestiary",
    "universal-monster-rules": "bestiary",
    "pf-universal-monster-rules": "bestiary",
    "racial-hd": "bestiary",
    "pf-racial-hd": "bestiary",
    "traps-and-haunts": "rule",
    "pf-traps-and-haunts": "rule",
    "items": "equipment",
    "pf-items": "equipment",
    "goods-services": "equipment",
    "pf-goods-services": "equipment",
    "magic-items": "equipment",
    "pf-magic-items": "equipment",
    "wondrous": "equipment",
    "pf-wondrous": "equipment",
    "artifacts": "equipment",
    "pf-artifacts": "equipment",
    "cursed-items": "equipment",
    "pf-cursed-items": "equipment",
    "intelligent-items": "equipment",
    "pf-intelligent-items": "equipment",
    "scaling-items": "equipment",
    "pf-scaling-items": "equipment",
    "technology": "equipment",
    "pf-technology": "equipment",
    "armors-and-shields": "equipment",
    "weapons-and-ammo": "equipment",
    "ultimate-equipment": "equipment",
    "classes": "class",
    "pf-classes": "class",
    "class-abilities": "class_feature",
    "pf-class-abilities": "class_feature",
    "companion-features": "class_feature",
    "pf-companion-features": "class_feature",
    "pf-eidolon-evolutions": "class_feature",
    "pf-eidolon-forms": "class_feature",
    "mythic-paths": "archetype",
    "races": "race",
    "pf-races": "race",
    "pf-racial-traits": "trait",
    "pf-traits": "trait",
    "traits": "trait",
    "buffs": "buff",
    "pf-buffs": "buff",
    "effects": "effect",
    "pf-special-qualities": "effect",
    "templates": "effect",
    "rules": "rule",
    "pf-rules": "rule",
    "skills-core": "rule",
    "skills-consolidated": "rule",
    "skills-background": "rule",
    "gm-quick-reference": "rule",
    "pf-35-content": "rule",
    "deities": "rule",
    "pf-deities": "rule",
    "pf-society": "rule",
    "pf-third-party": "rule",
    "pf-collab-content": "rule",
    "pf-encounter-tables": "rule",
    "pf-magic-tables": "rule",
    "pf-tables": "rule",
    "harrow-deck": "rule",
}
PACK_SOURCE = {
    "rules": "Pathfinder 1e Rules (OGL)",
    "pf-rules": "Pathfinder 1e Rules (OGL)",
    "gm-quick-reference": "GameMastery Guide",
    "harrow-deck": "Harrow Deck",
    "skills-core": "Core Rulebook",
    "skills-consolidated": "Pathfinder 1e Rules (OGL)",
    "skills-background": "Pathfinder 1e Rules (OGL)",
}
SOURCE_RE = re.compile(r"@Source\[([^\]]+)\]")
MECHANICS_KEYS = (
    "level",
    "learnedAt",
    "components",
    "castingTime",
    "range",
    "duration",
    "save",
    "sr",
    "bab",
    "hd",
    "price",
    "slot",
    "changes",
    "contextNotes",
    "school",
    "subschool",
    "descriptors",
    "subType",
    "type",
    "subtypes",
)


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


def load_source_registry(external_root: Path) -> dict[str, str]:
    path = external_root / SOURCE_REGISTRY
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8")
    return {key.upper(): name for key, name in REGISTRY_RE.findall(text)}


def source_for(
    system: dict[str, Any],
    doc: dict[str, Any],
    registry: dict[str, str],
    directory: str,
) -> tuple[str, str]:
    sources = system.get("sources")
    if isinstance(sources, dict):
        sources = [sources]
    for entry in as_list(sources):
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("title") or "").strip()
        if title:
            return title, "OGL"
        source_id = str(entry.get("id") or "").strip()
        if source_id:
            name = registry.get(source_id.upper(), source_id)
            license_id = "CUP" if "community" in name.lower() or "cup" in name.lower() else "OGL"
            return name, license_id
    inline = system.get("source")
    if isinstance(inline, dict):
        inline = inline.get("title") or inline.get("id")
    if inline:
        text = str(inline).strip()
        return registry.get(text.upper(), text), "OGL"
    text = yaml.safe_dump(system, allow_unicode=True)
    for group in SOURCE_RE.findall(text):
        head = group.split(";", 1)[0].strip()
        if head.upper() in registry:
            return registry[head.upper()], "OGL"
        if head:
            return head, "OGL"
    fallback = PACK_SOURCE.get(directory)
    if fallback:
        return fallback, "OGL"
    if directory:
        return f"PF1e {directory.replace('pf-', '').replace('-', ' ').title()}", "OGL"
    return "Unknown Source", "UNKNOWN"


def category_for(directory: str, doc_type: str) -> str:
    if directory in CATEGORY_BY_DIR:
        return CATEGORY_BY_DIR[directory]
    if directory.startswith("pf-feats"):
        return "feat"
    if directory.startswith("pf-spells"):
        return "spell"
    if directory.startswith("pf-") and "monster" in directory:
        return "bestiary"
    if directory.startswith("pf-") and "trait" in directory:
        return "trait"
    if directory.startswith("pf-") and "rule" in directory:
        return "rule"
    if directory.startswith("pf-") and "item" in directory:
        return "equipment"
    if directory.startswith("pf-") and "class" in directory:
        return "class_feature"
    if doc_type in ("npc", "character"):
        return "bestiary"
    return "other"


def clean_name(path: Path, doc: dict[str, Any]) -> str:
    name = str(doc.get("name") or "").strip()
    if name:
        return name
    stem = path.stem
    match = SUFFIX_RE.search(stem)
    if match:
        stem = stem[: match.start()]
    return stem.replace("_", " ").strip() or path.stem


def collect_uuids(value: Any, found: set[str]) -> None:
    if isinstance(value, str):
        for group in UUID_RE.findall(value) + COMPENDIUM_RE.findall(value):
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


def trait_values(system: dict[str, Any]) -> list[str]:
    values: list[str] = []
    for key in ("tags", "traits", "subtypes", "descriptors"):
        for value in as_list(system.get(key)):
            if isinstance(value, str) and value:
                values.append(value)
    for key in ("school", "subschool", "subType", "type"):
        value = system.get(key)
        if isinstance(value, str) and value:
            values.append(value)
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def mechanics_for(system: dict[str, Any]) -> dict[str, Any]:
    return {key: system.get(key) for key in MECHANICS_KEYS if key in system}


def raw_text_for(name: str, category: str, level: Any, traits: list[str], source_book: str, system: dict[str, Any]) -> str:
    description = system.get("description")
    if isinstance(description, dict):
        body = str(description.get("value") or "")
    else:
        body = str(description or "")
    body = UUID_RE.sub(lambda match: match.group(1).rsplit(".", 1)[-1], body)
    body = COMPENDIUM_RE.sub(lambda match: match.group(1).rsplit(".", 1)[-1], body)
    body = strip_html(body)
    level_text = str(level) if level is not None else "-"
    header = f"{name} | 1E {category} | Level {level_text} | {', '.join(traits[:8])} | {source_book}"
    return f"{header}\n{body}" if body else header


def iter_paths(external_root: Path) -> Iterator[tuple[Path, str, str]]:
    system_root = external_root / SYSTEM_REPO / "packs"
    if system_root.is_dir():
        for path in sorted(system_root.rglob("*.yaml")):
            relative = path.relative_to(system_root)
            if relative.parts[0] in SKIP_PACKS or path.name.startswith("_"):
                continue
            yield path, relative.parts[0], "pf1"
        for path in sorted(system_root.rglob("*.yml")):
            relative = path.relative_to(system_root)
            if relative.parts[0] in SKIP_PACKS or path.name.startswith("_"):
                continue
            yield path, relative.parts[0], "pf1"
    content_root = external_root / CONTENT_REPO / "src"
    if content_root.is_dir():
        for path in sorted(content_root.rglob("*.yaml")):
            relative = path.relative_to(content_root)
            if relative.parts[0] in SKIP_PACKS or path.name.startswith("_"):
                continue
            yield path, relative.parts[0], "pf-content"
        for path in sorted(content_root.rglob("*.yml")):
            relative = path.relative_to(content_root)
            if relative.parts[0] in SKIP_PACKS or path.name.startswith("_"):
                continue
            yield path, relative.parts[0], "pf-content"


def iter_documents(external_root: Path) -> Iterator[dict[str, Any]]:
    registry = load_source_registry(external_root)
    for path, directory, compendium in iter_paths(external_root):
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError, UnicodeDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        name = clean_name(path, doc)
        slug = slugify(name)
        system = doc.get("system")
        if not isinstance(system, dict):
            system = {}
        category = category_for(directory, str(doc.get("type") or ""))
        source_book, license_id = source_for(system, doc, registry, directory)
        traits = trait_values(system)
        level = system.get("level")
        if isinstance(level, dict):
            level = level.get("value")
        found_uuids: set[str] = set()
        collect_uuids(doc, found_uuids)
        edges: list[dict[str, Any]] = []
        for uuid in sorted(found_uuids):
            edges.append({"rel_type": "UUID_REF", "dst_raw": uuid, "meta": None})
        traditions: list[str] = []
        for entry in as_list(system.get("learnedAt")):
            if isinstance(entry, dict):
                text = entry.get("name") or entry.get("value") or ""
            else:
                text = entry
            if text:
                traditions.append(str(text))
        traits.extend(f"class_spell:{value}" for value in traditions)
        prereqs = system.get("prerequisites")
        if isinstance(prereqs, dict):
            prereqs = prereqs.get("value")
        for entry in as_list(prereqs):
            if isinstance(entry, dict):
                text = entry.get("value") or entry.get("text") or ""
            else:
                text = entry
            if text:
                edges.append({"rel_type": "REQUIRES_FEAT", "dst_raw": str(text), "meta": None})
        doc_type = str(doc.get("type") or "")
        type_segment = "Actor" if doc_type in ("npc", "character") else "Item"
        doc_id = str(doc.get("_id") or "")
        if not doc_id:
            suffix_match = SUFFIX_RE.search(path.stem)
            doc_id = suffix_match.group(1) if suffix_match else path.stem
        upstream_uuid = f"Compendium.{compendium}.{directory}.{type_segment}.{doc_id}"
        entity = {
            "id": f"1E:{category}:{slug}",
            "system": "1E",
            "category": category,
            "slug": slug,
            "name": name,
            "level": level if isinstance(level, int) else None,
            "rarity": str(system.get("rarity") or "common"),
            "source_book": source_book,
            "license": license_id,
            "is_remaster": 0,
            "upstream_uuid": upstream_uuid,
            "mechanics": mechanics_for(system),
            "raw_text": raw_text_for(name, category, level, traits, source_book, system),
        }
        yield {"entity": entity, "traits": traits, "edges": edges}
