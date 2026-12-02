# POC WebSaaS — pages décrites en YAML

Un espace utilisateur web où **la page se décrit en YAML** : on liste des blocs, chacun pointe vers un composant, et le moteur Python rend la page. Chaque client (tenant) a ses propres YAML et son thème : même code, contenu et identité différents (pseudo-personnalisation).

Ce POC n'a qu'un composant : `action_card`, un bloc avec un titre et un bouton.

![Démo](docs/demo.png)

## Lancer

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Puis <http://127.0.0.1:5000> : la racine redirige vers `/demo/` (modifiable avec la variable d'environnement `DEFAULT_TENANT`). Le second espace est sur `/orvanne/` : même composant, rendu différent.

Tests : `pip install pytest && pytest`

## Déployer sur Vercel

Le repo est prêt : importer le projet sur Vercel suffit.

- `pyproject.toml` indique l'app Flask à Vercel (`[tool.vercel] entrypoint = "run:app"`).
- Le CSS/JS partagé est dans `public/static/` : Vercel le sert depuis son CDN, Flask le sert à la même URL en local.
- Les fichiers `tenants/` et `components/` sont embarqués dans la fonction Python : modifier un YAML puis pousser redéploie la page.

## Comment ça marche

```
tenants/<client>/tenant.yaml        nom + thème (couleurs)
tenants/<client>/pages/<page>.yaml  liste des blocs de la page
        │
        ▼
app/loader.py     lit le YAML, valide chaque bloc contre le schéma du composant
app/registry.py   découvre les composants dans components/
app/__init__.py   rend la page (Flask + Jinja) et expose l'API d'actions
        │
        ▼
navigateur : public/static/js/runtime.js branche chaque [data-component] sur son JS
```

### Une page

```yaml
# tenants/demo/pages/home.yaml
title: Espace client
blocks:
  - id: note-synthese
    component: action_card
    props:
      title: Note de synthèse 2025
      text: Les comptes sont arrêtés, l'agent peut préparer la note.
      button_label: Préparer la note
      action: prepare_note
```

Ajouter un bloc = ajouter une entrée dans `blocks`. Aucune ligne de code.

### Un composant = un dossier

```
components/action_card/
  component.yaml   contrat : props acceptées, types, obligatoires, valeurs par défaut
  template.html    HTML (Jinja), reçoit `props` et `block`
  style.css        styles, uniquement via les variables CSS du thème
  script.js        comportement : Loom.register("action_card", (el, ctx) => …)
```

Seuls le CSS et le JS des composants présents sur la page sont chargés.

### Le bouton

Le clic appelle `POST /api/<tenant>/<page>/blocks/<id>/action`. Le serveur relit le YAML du bloc et lance l'action qui y est déclarée (`app/actions.py`) : le navigateur ne choisit pas quel code s'exécute.

```python
@action("prepare_note")
def prepare_note(ctx):
    return {"message": f"Note lancée pour {ctx['tenant_name']}"}
```

### Garde-fous déjà en place

- Une prop inconnue, manquante ou du mauvais type affiche une erreur claire (nom du bloc + prop), pas une page cassée en silence.
- Les couleurs du thème doivent être au format `#rrggbb` (elles finissent dans du CSS).
- Les noms de tenant et de page venant de l'URL sont filtrés (`a-z0-9_-`).
- Le HTML des props est échappé.

## Ajouter un composant

1. Créer `components/<nom>/` avec `component.yaml` et `template.html` (CSS et JS optionnels).
2. L'utiliser dans un YAML de page : `component: <nom>`.

En mode debug, les composants sont relus à chaque requête.

## Pistes suivantes

- Mise en page (colonnes, sections) déclarée elle aussi en YAML.
- Composants qui lisent des données (`source:` dans le YAML) plutôt que du texte fixe.
- Authentification et rattachement utilisateur → tenant.
- Schéma JSON des YAML pour avoir l'autocomplétion dans l'éditeur.
