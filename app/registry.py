"""Registre des composants.

Chaque dossier de `components/` qui contient un `component.yaml` est un
composant. Ajouter un composant = ajouter un dossier, rien d'autre.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

TYPES = {"str": str, "int": int, "bool": bool, "float": float, "list": list}


class ConfigError(ValueError):
    """Erreur de configuration YAML, avec un message lisible."""


@dataclass
class Component:
    name: str
    path: Path
    props: dict
    has_css: bool = False
    has_js: bool = False
    template_source: str = field(default="", repr=False)

    def validate(self, block_id: str, given: dict) -> dict:
        """Vérifie les props d'un bloc et renvoie les props complétées."""
        given = given or {}
        unknown = set(given) - set(self.props)
        if unknown:
            raise ConfigError(
                f"Bloc '{block_id}' : props inconnues pour '{self.name}' : {sorted(unknown)}"
            )

        clean = {}
        for key, spec in self.props.items():
            if key not in given:
                if spec.get("required"):
                    raise ConfigError(f"Bloc '{block_id}' : prop obligatoire manquante '{key}'")
                clean[key] = spec.get("default")
                continue

            value = given[key]
            expected = TYPES[spec.get("type", "str")]
            if not isinstance(value, expected):
                raise ConfigError(
                    f"Bloc '{block_id}' : '{key}' doit être de type {spec['type']}, "
                    f"reçu {type(value).__name__}"
                )
            choices = spec.get("choices")
            if choices and value not in choices:
                raise ConfigError(f"Bloc '{block_id}' : '{key}' doit valoir l'un de {choices}")
            clean[key] = value
        return clean


class Registry:
    def __init__(self, root: Path):
        self.root = root
        self.components: dict[str, Component] = {}
        self.reload()

    def reload(self) -> None:
        self.components.clear()
        for spec_file in sorted(self.root.glob("*/component.yaml")):
            folder = spec_file.parent
            spec = yaml.safe_load(spec_file.read_text(encoding="utf-8")) or {}
            name = spec.get("name", folder.name)
            self.components[name] = Component(
                name=name,
                path=folder,
                props=spec.get("props", {}),
                has_css=(folder / "style.css").exists(),
                has_js=(folder / "script.js").exists(),
                template_source=(folder / "template.html").read_text(encoding="utf-8"),
            )

    def get(self, name: str) -> Component:
        if name not in self.components:
            raise ConfigError(
                f"Composant inconnu '{name}'. Disponibles : {sorted(self.components)}"
            )
        return self.components[name]
