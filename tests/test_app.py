import json

import pytest

from app import app


@pytest.fixture
def client():
    return app.test_client()


def test_home_matches_capture(client):
    """Accueil : pas de sidebar ; titre, 4 tuiles, encart, tableau, dans cet ordre."""
    html = client.get("/demo/").get_data(as_text=True)
    assert 'class="zone-sidebar"' not in html
    order = [html.index(x) for x in ('c-topbar', 'c-title', 'cols-4', 'c-callout', 'c-table')]
    assert order == sorted(order)
    assert html.count('class="c-stat') == 4
    assert "--brand: #0f5c45" in html and "Cabinet Démo" in html


def test_dossier_page_has_sidebar_and_agent(client):
    html = client.get("/demo/dossier-arvel").get_data(as_text=True)
    sidebar, main = html.index('class="zone-sidebar"'), html.index('class="zone-main"')
    assert sidebar < html.index("c-status") < main
    assert 'data-follow="note-synthese"' in html                # la sidebar suit l'agent
    assert main < html.index('data-component="agent_flow"')
    assert html.count("data-step=") == 4 and html.count("data-input=") == 4
    assert 'href="/demo/home"' in html                          # fil d'Ariane


def test_links_between_pages(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert 'href="/demo/dossier-arvel"' in html                 # bouton + « Ouvrir »
    assert client.get("/demo/dossier-arvel").status_code == 200


def test_orvanne_removed(client):
    assert client.get("/orvanne/").status_code == 404
    assert "Orvanne" not in client.get("/demo/").get_data(as_text=True)


def test_structure_errors(tmp_path, monkeypatch):
    import app as m
    (tmp_path / "t" / "pages").mkdir(parents=True)
    (tmp_path / "t" / "tenant.yaml").write_text("name: T")
    monkeypatch.setattr(m, "TENANTS", tmp_path)
    page = tmp_path / "t" / "pages" / "home.yaml"
    ok = "{id: a, component: stat_tile, props: {value: '1', label: x}}"
    for bad in (
        "footer: []",                                                    # zone inconnue
        f"main:\n  - {ok}",                                             # bloc sans section
        f"main:\n  - {{section: s, colonnes: 2, blocks: [{ok}]}}",      # clé de section inconnue
        f"main:\n  - {{section: s, columns: 5, blocks: [{ok}]}}",       # trop de colonnes
        "main:\n  - {section: s, columns: 2, blocks: [{id: a, component: stat_tile, span: 3, props: {value: '1', label: x}}]}",
        "main:\n  - {section: s, blocks: [{component: stat_tile, props: {value: '1', label: x}}]}",  # id manquant
        f"main:\n  - {{section: s, blocks: [{ok}, {ok}]}}",             # id en double
        "main:\n  - {section: s, blocks: [{id: a, component: callout, props: {title: x, buttons: [{label: y, page: 'https://evil.com'}]}}]}",
    ):
        page.write_text(bad)
        with pytest.raises(m.ConfigError):
            m.load_page("t", "home")


def test_no_404_for_missing_component_files(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert "/components/topbar/script.js" not in html            # topbar n'a pas de JS


def test_root_redirects_to_demo(client):
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/demo/")


def test_button_runs_yaml_action(client):
    """Bouton de l'agent : action longue, la réponse arrive en plusieurs événements."""
    r = client.post("/api/demo/dossier-arvel/note-synthese")
    assert r.status_code == 200 and "ndjson" in r.headers["Content-Type"]
    events = [json.loads(line) for line in r.get_data(as_text=True).splitlines()]
    assert [e["type"] for e in events].count("input") == 8      # 4 pièces : lecture puis lu
    steps_done = [e for e in events if e["type"] == "step" and e["state"] == "done"]
    assert [e["progress"] for e in steps_done] == [25, 50, 75, 100]
    assert events[-1]["type"] == "done" and events[-1]["status"] == "Prête à relire"


def test_agent_refuses_missing_inputs(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    page = demo / "pages" / "dossier-arvel.yaml"
    page.write_text(page.read_text(encoding="utf-8").replace(
        "detail: Pour recouper le résultat, kind: pdf }", "detail: Pas encore arrêtés, kind: pdf, state: missing }"),
        encoding="utf-8")
    c = m.app.test_client()
    html = c.get("/demo/dossier-arvel").get_data(as_text=True)
    assert "En attente des pièces manquantes" in html and "disabled" in html
    r = c.post("/api/demo/dossier-arvel/note-synthese")          # appel direct à l'API
    assert r.status_code == 400 and "Comptes annuels 2025" in r.get_json()["error"]


def test_follow_must_target_a_block(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    page = demo / "pages" / "dossier-arvel.yaml"
    page.write_text(page.read_text(encoding="utf-8").replace("follow: note-synthese", "follow: inconnu"),
                    encoding="utf-8")
    with pytest.raises(m.ConfigError):
        m.load_page("demo", "dossier-arvel")


def test_static_files_served(client):
    assert client.get("/static/base.css").status_code == 200
    assert client.get("/static/runtime.js").status_code == 200


# --- Sécurité -------------------------------------------------------------

def test_cannot_leave_tenants_folder(client):
    assert client.get("/..%2Fcomponents/").status_code == 404
    assert client.get("/demo/..%2Ftenant").status_code == 404


def test_private_component_files_hidden(client):
    assert client.get("/components/action_card/component.yaml").status_code == 404
    assert client.get("/components/action_card/template.html").status_code == 404


def test_unknown_block_or_action(client):
    assert client.post("/api/demo/home/nope").status_code == 404


def test_client_table_renders_rows(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert "Garage François" in html and "Karim Benali" in html
    assert "Note de synthèse à préparer" in html
    assert "/components/client_table/script.js" in html


def test_table_rows_validated():
    from app import ConfigError, check_props
    spec = {"props": {"rows": "required list"},
            "fields": {"name": "required", "progress": "optional number"}}
    check_props({"id": "t", "props": {"rows": [{"name": "A", "progress": 50}]}}, spec)
    for bad in ([{"progress": 50}],                    # nom manquant
                [{"name": "A", "hack": "x"}],          # champ inconnu
                [{"name": "A", "progress": "50%"}],    # pas un nombre
                "pas une liste"):
        with pytest.raises(ConfigError):
            check_props({"id": "t", "props": {"rows": bad}}, spec)


def test_bad_props_rejected():
    from app import ConfigError, check_props
    spec = {"props": {"title": "required"}}
    with pytest.raises(ConfigError):
        check_props({"id": "x", "props": {}}, spec)  # obligatoire manquante
    with pytest.raises(ConfigError):
        check_props({"id": "x", "props": {"title": "t", "hack": "y"}}, spec)  # prop inconnue


def test_html_in_props_is_escaped():
    from app import render_block
    html = render_block({"id": "x", "component": "action_card",
                         "props": {"title": "<script>alert(1)</script>", "button_label": "ok", "action": "a"}})
    assert "<script>" not in html and "&lt;script&gt;" in html


# --- Données (providers.py) -----------------------------------------------

import re


def tiles(html):
    """Valeurs des 4 tuiles de l'accueil, dans l'ordre."""
    return re.findall(r'class="c-stat[^"]*"[^>]*>\s*<strong>(.*?)</strong>', html)


def test_home_reads_json(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert tiles(html) == ["2", "0", "0", "10"]                    # comptés dans dossiers.json
    assert html.count('<tr class=') == 12                          # 12 dossiers du JSON
    assert 'href="/demo/dossier-arvel"' in html                    # bouton de l'encart
    assert 'is-disabled' in html and "Atelier Morel" in html       # prêt mais sans page


def demo_copy(tmp_path, monkeypatch):
    """Copie du client demo, pour la modifier sans toucher au vrai."""
    import shutil, app as m
    shutil.copytree(m.TENANTS / "demo", tmp_path / "demo")
    monkeypatch.setattr(m, "TENANTS", tmp_path)
    return m, tmp_path / "demo"


def test_editing_json_updates_page(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    path = demo / "data" / "dossiers.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"waiting"', '"validated"', 3), encoding="utf-8")
    html = m.app.test_client().get("/demo/").get_data(as_text=True)
    assert tiles(html) == ["2", "0", "3", "7"]


def test_data_errors(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    tenant, page = demo / "tenant.yaml", demo / "pages" / "home.yaml"
    original_tenant, original_page = tenant.read_text(encoding="utf-8"), page.read_text(encoding="utf-8")

    def broken(tenant_text=None, page_text=None, json_text=None):
        tenant.write_text(tenant_text or original_tenant, encoding="utf-8")
        page.write_text(page_text or original_page, encoding="utf-8")
        if json_text:
            (demo / "data" / "dossiers.json").write_text(json_text, encoding="utf-8")
        with pytest.raises(m.ConfigError):
            m.load_page("demo", "home")

    broken(page_text=original_page.replace("{ from: dossiers }", "{ from: inconnue }"))         # source absente
    broken(page_text=original_page.replace("rows: { from: dossiers }",
                                           "rows: { from: dossiers, trier: name }"))           # mot-clé inconnu
    broken(tenant_text=original_tenant.replace("dossiers.json", "../tenant.json"))               # sortir de data/
    broken(tenant_text=original_tenant.replace("provider: json", "provider: ftp"))              # provider inconnu
    broken(page_text=original_page.replace("props: { label: Notes validées, tone: validated }",
                                           "props: { label: x, tone: validated, value: '9' }")) # props ET data
    broken(json_text='[{"name": "A", "hack": 1}]')                                              # champ non prévu
    broken(json_text='[{"name": "A", "progress": "beaucoup"}]')                                 # pas un nombre
    broken(json_text='[{"name": "A", "page": "https://evil.com"}]')                             # lien externe
    broken(json_text='[{"name": "A",}]')                                                        # JSON invalide
    broken(json_text='{"name": "A"}')                                                           # pas une liste
    broken(tenant_text=original_tenant.replace("dossiers.json", "dossiers.csv"))                # autre format


# --- Ajout depuis la page (record_form + add_row) ------------------------

import json, os, stat


def post_form(m, payload):
    return m.app.test_client().post("/api/demo/home/ajout-client", json=payload)


def test_add_client_from_page(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    r = post_form(m, {"name": "Cave des Aravis", "manager": "Sophie Garnier", "stage": "Saisie en cours",
                      "progress": "5", "pieces": "1", "status": "waiting"})
    assert r.status_code == 200 and r.get_json()["reload"] is True
    rows = json.loads((demo / "data" / "dossiers.json").read_text(encoding="utf-8"))
    assert rows[-1] == {"name": "Cave des Aravis", "manager": "Sophie Garnier", "stage": "Saisie en cours",
                        "progress": 5, "pieces": 1, "status": "waiting"}      # nombres convertis
    html = m.app.test_client().get("/demo/").get_data(as_text=True)
    assert "Cave des Aravis" in html and tiles(html)[3] == "11"


def test_add_client_refused(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    before = (demo / "data" / "dossiers.json").read_text(encoding="utf-8")
    ok = {"name": "X", "manager": "Julie Perrot", "stage": "Saisie en cours", "status": "waiting"}
    for payload, expected in (
        ({**ok, "name": ""}, "obligatoire"),
        ({**ok, "name": "Garage François"}, "existe déjà"),
        ({**ok, "progress": "beaucoup"}, "nombre"),
        ({**ok, "status": "hacked"}, "non proposée"),
        ({**ok, "manager": "Inconnu"}, "non proposée"),
        ("pas un objet", "invalide"),
    ):
        r = post_form(m, payload)
        assert r.status_code == 400 and expected in r.get_json()["error"], (payload, r.get_json())
    assert (demo / "data" / "dossiers.json").read_text(encoding="utf-8") == before   # rien écrit


def test_add_client_ignores_unknown_fields(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    post_form(m, {"name": "Y", "manager": "Julie Perrot", "stage": "Saisie en cours", "status": "waiting",
                  "page": "https://evil.com", "admin": "1", "activity": "<script>x</script>"})
    row = json.loads((demo / "data" / "dossiers.json").read_text(encoding="utf-8"))[-1]
    assert "page" not in row and "admin" not in row                       # pas dans le formulaire
    html = m.app.test_client().get("/demo/").get_data(as_text=True)
    assert "<script>x</script>" not in html                               # texte échappé à l'affichage


def test_read_only_disk_gives_clear_message(tmp_path, monkeypatch):
    """Sur Vercel, le disque est en lecture seule : on simule l'échec d'écriture."""
    m, demo = demo_copy(tmp_path, monkeypatch)
    from pathlib import Path

    def refuse(*args, **kwargs):
        raise OSError("Read-only file system")

    monkeypatch.setattr(Path, "write_text", refuse)
    r = post_form(m, {"name": "Z", "manager": "Julie Perrot", "stage": "Saisie en cours", "status": "waiting"})
    assert r.status_code == 400 and "base de données" in r.get_json()["error"]


# --- Style : app → client → bloc (theme.py) ------------------------------

def test_theme_layers(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert "--accent: #a16207;" in html                     # étage 1 : theme.yaml
    assert '--font: "Source Sans 3"' in html                # étage 2 : tenant.yaml (font: source-sans)
    assert "fonts.googleapis.com/css2?family=Source+Sans+3" in html
    page = client.get("/demo/dossier-arvel").get_data(as_text=True)
    assert 'style="--pad: 14px; --gap: 12px; --radius: 20px; --radius-sm: 12px;"' in page   # étage 3 : bloc


def test_client_theme_overrides_app(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    t = demo / "tenant.yaml"
    t.write_text(t.read_text(encoding="utf-8").replace('brand: "#0f5c45"', 'brand: "#1e3a8a"\n  radius: none'),
                 encoding="utf-8")
    html = m.app.test_client().get("/demo/").get_data(as_text=True)
    assert "--brand: #1e3a8a;" in html and "--brand: #0f5c45;" not in html
    assert "--radius: 0px;" in html and "--accent: #a16207;" in html   # le reste vient de l'app


def test_theme_values_are_closed_lists():
    from theme import ThemeError, check_theme
    for bad in ({"brand": "red"},                                  # pas un #hex
                {"brand": "#000000; } body { display: none"},       # injection CSS
                {"radius": "15px"},                                 # pas dans la liste
                {"shadow": "large"},                                # jeton inconnu
                "brand: #000"):                                     # pas un dict
        with pytest.raises(ThemeError):
            check_theme(bad, "test")
    with pytest.raises(ThemeError):
        check_theme({"font": "inter"}, "bloc", allow_font=False)    # pas de police par bloc


def test_block_style_errors(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    page = demo / "pages" / "dossier-arvel.yaml"
    original = page.read_text(encoding="utf-8")
    for bad in ("density: énorme", "font: inter", "brand: blue"):
        page.write_text(original.replace("density: compact", bad), encoding="utf-8")
        with pytest.raises(m.ConfigError):
            m.load_page("demo", "dossier-arvel")


def test_logo(tmp_path, monkeypatch):
    m, demo = demo_copy(tmp_path, monkeypatch)
    (demo / "assets").mkdir()
    (demo / "assets" / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (demo / "assets" / "logo.svg").write_text("<svg onload='alert(1)'/>")
    t = demo / "tenant.yaml"
    base = t.read_text(encoding="utf-8")
    t.write_text(base.replace("# logo: logo.png", "logo: logo.png"), encoding="utf-8")
    c = m.app.test_client()
    assert 'src="/assets/demo/logo.png"' in c.get("/demo/").get_data(as_text=True)
    assert c.get("/assets/demo/logo.png").status_code == 200
    assert c.get("/assets/demo/logo.svg").status_code == 404         # SVG jamais servi
    assert c.get("/assets/demo/..%2Ftenant.yaml").status_code == 404
    for bad in ("logo.svg", "absent.png", "../tenant.yaml"):
        t.write_text(base.replace("# logo: logo.png", f"logo: {bad}"), encoding="utf-8")
        with pytest.raises(m.ConfigError):
            m.load_page("demo", "home")


def test_components_use_tokens_only():
    """Règle du guide : pas de couleur en dur dans le CSS d'un bloc."""
    import pathlib
    for css in pathlib.Path("components").glob("*/style.css"):
        hard = re.findall(r"#[0-9a-fA-F]{3,6}\b", css.read_text(encoding="utf-8"))
        assert not hard, f"{css} : couleurs en dur {hard}, utiliser les jetons (var(--…))"


# --- Cache : jamais de mélange de versions -------------------------------

def test_page_never_cached_and_assets_versioned(client):
    r = client.get("/demo/")
    assert r.headers["Cache-Control"] == "no-store"
    html = r.get_data(as_text=True)
    assert re.search(r'/static/base\.css\?v=[0-9a-f]{8}"', html)
    assert re.search(r'/components/stat_tile/style\.css\?v=[0-9a-f]{8}"', html)
    assert client.get("/components/stat_tile/style.css?v=abc").status_code == 200


def test_version_changes_with_content(tmp_path):
    import app as m
    f = tmp_path / "x.css"
    f.write_text("a{}")
    v1 = m.asset_url("/x.css", f)
    f.write_text("b{}")
    os.utime(f, (f.stat().st_atime, f.stat().st_mtime + 5))
    assert m.asset_url("/x.css", f) != v1


def test_missing_file_uses_deploy_version(tmp_path):
    """Sur Vercel, public/ n'est pas lisible par le serveur : pas de plantage."""
    import app as m
    assert m.asset_url("/static/base.css", tmp_path / "absent.css") == f"/static/base.css?v={m.DEPLOY_VERSION}"
