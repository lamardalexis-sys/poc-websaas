"""Serveur Flask : YAML -> page HTML + API d'actions."""
from __future__ import annotations

import os
from pathlib import Path

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_from_directory, url_for)
from markupsafe import Markup

from .actions import ACTIONS
from .loader import load_page
from .registry import ConfigError, Registry

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS_DIR = ROOT / "components"
TENANTS_DIR = ROOT / "tenants"
ASSETS = {"style.css", "script.js"}


def create_app() -> Flask:
    # Les fichiers statiques sont dans public/static/ : sur Vercel, le CDN les
    # sert directement depuis public/ ; en local, Flask les sert à la même URL.
    app = Flask(__name__, static_folder=str(ROOT / "public" / "static"), static_url_path="/static")
    registry = Registry(COMPONENTS_DIR)

    def render_block(block) -> Markup:
        component = registry.get(block.component)
        template = app.jinja_env.from_string(component.template_source)
        return Markup(template.render(block=block, props=block.props))

    def get_page(tenant: str, page: str):
        if app.debug:
            registry.reload()  # en dev, un composant modifié est pris en compte sans redémarrer
        try:
            return load_page(TENANTS_DIR, registry, tenant, page)
        except FileNotFoundError:
            abort(404)

    @app.errorhandler(ConfigError)
    def config_error(err):
        return render_template("error.html", message=str(err)), 500

    @app.get("/")
    def index():
        # La racine envoie sur l'espace par défaut (variable DEFAULT_TENANT, sinon "demo").
        return redirect(url_for("page_view", tenant=os.environ.get("DEFAULT_TENANT", "demo")))

    @app.get("/<tenant>/")
    @app.get("/<tenant>/<page>")
    def page_view(tenant: str, page: str = "home"):
        p = get_page(tenant, page)
        return render_template(
            "layout.html",
            page=p,
            page_id=page,
            blocks_html=[render_block(b) for b in p.blocks],
            components=[registry.get(c) for c in p.components_used],
        )

    @app.get("/components/<name>/<asset>")
    def component_asset(name: str, asset: str):
        if asset not in ASSETS or name not in registry.components:
            abort(404)
        return send_from_directory(registry.get(name).path, asset)

    @app.post("/api/<tenant>/<page>/blocks/<block_id>/action")
    def run_action(tenant: str, page: str, block_id: str):
        p = get_page(tenant, page)
        block = next((b for b in p.blocks if b.id == block_id), None)
        if block is None:
            abort(404)

        # L'action exécutée est celle déclarée dans le YAML, pas celle envoyée
        # par le navigateur : on ne peut pas déclencher une action d'un autre bloc.
        name = block.props.get("action")
        handler = ACTIONS.get(name)
        if handler is None:
            return jsonify(error=f"Action '{name}' non déclarée côté serveur"), 400

        payload = request.get_json(silent=True) or {}
        ctx = {"tenant_id": tenant, "tenant_name": p.tenant_name, "block_id": block_id, "payload": payload}
        return jsonify(handler(ctx))

    return app
