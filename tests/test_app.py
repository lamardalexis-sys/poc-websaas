import pytest
from app import create_app


@pytest.fixture
def client():
    return create_app().test_client()


def test_page_renders_block_from_yaml(client):
    html = client.get("/demo/").get_data(as_text=True)
    assert "Note de synthèse 2025" in html
    assert "Préparer la note" in html
    assert "--brand: #0f5c45" in html
    assert "/components/action_card/script.js" in html


def test_same_component_other_tenant(client):
    html = client.get("/orvanne/").get_data(as_text=True)
    assert "Envoyer les relances" in html
    assert "c-action-card__button--secondary" in html
    assert "--brand: #1d4ed8" in html


def test_action_uses_yaml_action(client):
    r = client.post("/api/demo/home/blocks/note-synthese/action", json={})
    assert r.status_code == 200
    assert "Cabinet Démo" in r.get_json()["message"]


def test_unknown_block_and_traversal(client):
    assert client.post("/api/demo/home/blocks/nope/action").status_code == 404
    assert client.get("/..%2Fapp/").status_code == 404
    assert client.get("/components/action_card/component.yaml").status_code == 404


def test_invalid_prop_is_reported(tmp_path):
    from app.registry import Registry, ConfigError
    from pathlib import Path
    reg = Registry(Path("components"))
    with pytest.raises(ConfigError):
        reg.get("action_card").validate("x", {"title": "t"})


def test_root_redirects_to_demo(client):
    r = client.get("/")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/demo/")
