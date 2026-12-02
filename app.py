"""Moteur du SaaS : lit les YAML d'un client et rend sa page.

URL /<client>/<page>  ->  tenants/<client>/tenant.yaml
                          tenants/<client>/pages/<page>.yaml
"""
import os
import re
from pathlib import Path

import yaml
from flask import Flask, abort, jsonify, redirect, render_template, send_from_directory
from markupsafe import Markup

from actions import ACTIONS

ROOT = Path(__file__).parent
TENANTS = ROOT / "tenants"
COMPONENTS = ROOT / "components"

# Sécurité : ce qui vient de l'URL ou du YAML doit avoir une forme connue.
SAFE_NAME = re.compile(r"^[a-z0-9_-]+$")    # pas de "../" vers d'autres dossiers
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")  # les couleurs finissent dans du CSS

# Les 3 zones d'une page, dans l'ordre :  ┌──────── header ────────┐
#                                         ├ sidebar ┬──── main ────┤
#                                         └─────────┴──────────────┘
ZONES = ("header", "sidebar", "main")

app = Flask(__name__, static_folder="public/static")


class ConfigError(Exception):
    """Un YAML est faux : on l'affiche clairement au lieu de casser en silence."""


def read_yaml(path: Path) -> dict:
    if not path.exists():
        abort(404)
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_page(tenant: str, page: str) -> dict:
    if not (SAFE_NAME.match(tenant) and SAFE_NAME.match(page)):
        abort(404)

    client = read_yaml(TENANTS / tenant / "tenant.yaml")
    content = read_yaml(TENANTS / tenant / "pages" / f"{page}.yaml")

    theme = client.get("theme", {})
    for key, color in theme.items():
        if not HEX_COLOR.match(str(color)):
            raise ConfigError(f"{tenant} : la couleur '{key}' doit être au format #rrggbb")

    unknown = set(content) - {"title", *ZONES}
    if unknown:
        raise ConfigError(f"{page}.yaml : zone inconnue {sorted(unknown)}, zones possibles : {ZONES}")

    zones, seen = {}, set()
    for zone in ZONES:
        zones[zone] = content.get(zone) or []
        for block in zones[zone]:
            block_id = block.get("id")
            if not block_id or block_id in seen:
                raise ConfigError(f"Zone '{zone}' : chaque bloc doit avoir un id unique ('{block_id}')")
            seen.add(block_id)
            name = block.get("component", "")
            if not SAFE_NAME.match(name) or not (COMPONENTS / name).is_dir():
                raise ConfigError(f"Bloc '{block_id}' : composant inconnu '{name}'")
            check_props(block, read_yaml(COMPONENTS / name / "component.yaml"))

    return {"tenant": tenant, "page": page, "name": client.get("name", tenant),
            "theme": theme, "title": content.get("title", ""), "zones": zones,
            "blocks": [b for zone in ZONES for b in zones[zone]]}


def check_values(values: dict, rules: dict, where: str, rows_rules: dict) -> None:
    """Vérifie un dict de valeurs contre des règles du type
    `title: required`, `rows: required list`, `progress: optional number`."""
    if not isinstance(values, dict):
        raise ConfigError(f"{where} : doit être une liste de champs (clé: valeur)")

    for key, value in values.items():
        if key not in rules:
            raise ConfigError(f"{where} : champ inconnu '{key}'")
        kind = rules[key].split()[-1]  # "required list" -> "list"
        if kind == "list":
            if not isinstance(value, list):
                raise ConfigError(f"{where} : '{key}' doit être une liste")
            for i, item in enumerate(value, 1):
                check_values(item, rows_rules, f"{where}, {key} n°{i}", {})
        elif kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"{where} : '{key}' doit être un nombre")
        elif not isinstance(value, str):
            raise ConfigError(f"{where} : '{key}' doit être un texte")

    for key, rule in rules.items():
        if rule.startswith("required") and key not in values:
            raise ConfigError(f"{where} : champ obligatoire manquant '{key}'")


def check_props(block: dict, spec: dict) -> None:
    """Compare les props du bloc au contrat du composant (component.yaml).
    `fields` décrit les champs autorisés dans chaque ligne d'une prop `list`."""
    props = block.setdefault("props", {})
    check_values(props, spec.get("props", {}), f"Bloc '{block.get('id')}'", spec.get("fields", {}))


def render_block(block: dict, site: dict | None = None) -> Markup:
    source = (COMPONENTS / block["component"] / "template.html").read_text(encoding="utf-8")
    # from_string + autoescape : le texte des props est échappé, pas de HTML injecté.
    template = app.jinja_env.from_string(source)
    # `site` donne au bloc le nom du client (ex. pour la barre du haut).
    return Markup(template.render(block=block, props=block["props"], site=site or {}))


@app.errorhandler(ConfigError)
def config_error(err):
    return f"Erreur de configuration YAML : {err}", 500, {"Content-Type": "text/plain; charset=utf-8"}


@app.get("/")
def home():
    return redirect(f"/{os.environ.get('DEFAULT_TENANT', 'demo')}/")


@app.get("/<tenant>/")
@app.get("/<tenant>/<page>")
def show_page(tenant, page="home"):
    data = load_page(tenant, page)
    # Composants présents sur la page : on ne charge que leur CSS/JS, s'ils existent.
    used = [{"name": n, "css": (COMPONENTS / n / "style.css").exists(), "js": (COMPONENTS / n / "script.js").exists()}
            for n in dict.fromkeys(b["component"] for b in data["blocks"])]
    site = {"name": data["name"], "tenant": tenant}
    html = {zone: [render_block(b, site) for b in blocks] for zone, blocks in data["zones"].items()}
    return render_template("page.html", **data, used=used, html=html)


@app.get("/components/<name>/<file>")
def component_file(name, file):
    # Seuls ces deux fichiers sont publics (jamais component.yaml ni template.html).
    if file not in ("style.css", "script.js") or not SAFE_NAME.match(name):
        abort(404)
    return send_from_directory(COMPONENTS / name, file)


@app.post("/api/<tenant>/<page>/<block_id>")
def run_action(tenant, page, block_id):
    data = load_page(tenant, page)
    block = next((b for b in data["blocks"] if b.get("id") == block_id), None)
    if block is None:
        abort(404)
    # L'action vient du YAML, pas du navigateur : on ne peut lancer que ce qui est prévu.
    action = ACTIONS.get(block["props"].get("action"))
    if action is None:
        return jsonify(error="Action non déclarée"), 400
    return jsonify(action(client=data["name"], block_id=block_id))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
