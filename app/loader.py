"""Lecture des tenants et des pages YAML."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .registry import ConfigError, Registry

SAFE_NAME = re.compile(r"^[a-z0-9_-]+$")
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass
class Block:
    id: str
    component: str
    props: dict


@dataclass
class Page:
    tenant_id: str
    tenant_name: str
    theme: dict
    title: str
    blocks: list[Block]

    @property
    def components_used(self) -> list[str]:
        """Composants présents sur la page, sans doublon, dans l'ordre."""
        return list(dict.fromkeys(b.component for b in self.blocks))


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(path)
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_page(tenants_root: Path, registry: Registry, tenant_id: str, page_id: str) -> Page:
    # Les noms viennent de l'URL : on refuse tout ce qui pourrait sortir du dossier.
    if not (SAFE_NAME.match(tenant_id) and SAFE_NAME.match(page_id)):
        raise FileNotFoundError(f"{tenant_id}/{page_id}")

    tenant = _read_yaml(tenants_root / tenant_id / "tenant.yaml")
    page = _read_yaml(tenants_root / tenant_id / "pages" / f"{page_id}.yaml")

    blocks, seen = [], set()
    for i, raw in enumerate(page.get("blocks", [])):
        block_id = raw.get("id") or f"block-{i}"
        if block_id in seen:
            raise ConfigError(f"Identifiant de bloc en double : '{block_id}'")
        seen.add(block_id)

        component = registry.get(raw.get("component", ""))
        blocks.append(Block(block_id, component.name, component.validate(block_id, raw.get("props"))))

    theme = tenant.get("theme", {}) or {}
    for key, value in theme.items():
        # Les couleurs finissent dans du CSS : on n'accepte que du #hex.
        if not (isinstance(value, str) and HEX_COLOR.match(value)):
            raise ConfigError(f"Thème '{tenant_id}' : '{key}' doit être une couleur #rrggbb")

    return Page(
        tenant_id=tenant_id,
        tenant_name=tenant.get("name", tenant_id),
        theme=theme,
        title=page.get("title", ""),
        blocks=blocks,
    )
