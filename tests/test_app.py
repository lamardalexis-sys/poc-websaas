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


def test_other_tenant_same_component(client):
    html = client.get("/orvanne/").get_data(as_text=True)
    assert "Envoyer les relances" in html
    assert "c-action-card__button--secondary" in html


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
