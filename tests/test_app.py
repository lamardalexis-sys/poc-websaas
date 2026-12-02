import pytest

from app import app


@pytest.fixture
def client():
    return app.test_client()


def test_page_from_yaml(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert "Note de synthèse 2025" in html
    assert "--brand: #0f5c45" in html
    assert "/components/action_card/script.js" in html


def test_three_zones(client):
    html = client.get("/demo/").get_data(as_text=True)
    header = html.index('class="zone-header"')
    sidebar = html.index('class="zone-sidebar"')
    main = html.index('class="zone-main"')
    assert header < html.index("c-topbar") < sidebar             # topbar dans le header
    assert sidebar < html.index("c-status") < main               # agent dans la sidebar
    assert sidebar < html.index("c-info") < main
    assert main < html.index("c-action-card") < html.index("c-table")
    assert "Cabinet Démo" in html                                # nom repris de tenant.yaml


def test_orvanne_removed(client):
    assert client.get("/orvanne/").status_code == 404
    assert "Orvanne" not in client.get("/demo/").get_data(as_text=True)


def test_zone_errors(tmp_path, monkeypatch):
    import app as m
    (tmp_path / "t" / "pages").mkdir(parents=True)
    (tmp_path / "t" / "tenant.yaml").write_text("name: T")
    monkeypatch.setattr(m, "TENANTS", tmp_path)
    page = tmp_path / "t" / "pages" / "home.yaml"
    for bad in ("footer: []",                                           # zone inconnue
                "main:\n  - {component: info_list, props: {items: []}}",  # id manquant
                "main:\n  - {id: a, component: info_list, props: {items: []}}\n"
                "sidebar:\n  - {id: a, component: info_list, props: {items: []}}"):  # id en double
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
    r = client.post("/api/demo/home/note-synthese")
    assert "Cabinet Démo" in r.get_json()["message"]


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
