# POC WebSaaS — pages décrites en YAML

Chaque client a son espace web, décrit en YAML : on liste des blocs, chacun utilise un composant, et `app.py` rend la page. Même code pour tous, contenu et couleurs propres à chaque client.

![Démo](docs/demo.png)

## Lancer

```bash
pip install -r requirements.txt
python app.py
```

<http://127.0.0.1:5000> redirige vers `/demo/`. Le second client est sur `/orvanne/`.
Tests : `pip install pytest && pytest`

## Les dossiers

```
tenants/              ← le contenu de chaque client (ce que tu modifies le plus)
  demo/
    tenant.yaml         nom + couleurs
    pages/home.yaml     la page /demo/ : liste des blocs

components/           ← les types de blocs, un dossier chacun
  action_card/
    component.yaml      props acceptées (required / optional)
    template.html       HTML du bloc
    style.css           apparence
    script.js           comportement du bouton

app.py                ← tout le moteur (~120 lignes)
actions.py            ← ce que font les boutons
templates/page.html   ← squelette commun des pages
public/static/        ← base.css (couleurs, mise en page) + runtime.js (appel serveur)
tests/                ← vérifications, dont la sécurité
```

L'URL désigne les fichiers : `/demo/factures` lit `tenants/demo/pages/factures.yaml`.

## Une page

```yaml
title: Espace client
blocks:
  - id: note-synthese
    component: action_card
    props:
      title: Note de synthèse 2025
      button_label: Préparer la note
      action: prepare_note
```

- Ajouter un bloc : une entrée de plus dans `blocks`.
- Ajouter une page : un fichier `.yaml` de plus dans `pages/`.
- Ajouter un client : un dossier de plus dans `tenants/`.
- Ajouter un type de bloc : un dossier de plus dans `components/`.
- Un bloc qui affiche des données (tableau) : une prop de type `list`, dont les champs de chaque ligne sont décrits sous `fields:` dans `component.yaml` (voir `components/client_table/`).
- Donner un comportement à un bouton : une fonction dans `actions.py`, ajoutée au dictionnaire `ACTIONS`.

## Composants disponibles

| Composant | Contenu |
|---|---|
| `action_card` | Titre, texte, bouton qui lance une action serveur |
| `client_table` | Tableau des dossiers clients avec recherche, avancement, pièces et statut de la note. Passe en cartes sur mobile. |

![Tableau](docs/table.png)

## Sécurité

Simplifié, mais ces protections restent, chacune couverte par un test :

| Protection | Ce qu'elle empêche |
|---|---|
| Noms de client, page et composant limités à `a-z 0-9 _ -` | Lire un fichier hors de `tenants/` avec `../` |
| Props et lignes de tableau vérifiées contre `component.yaml` (champs connus, texte ou nombre) | Une faute ou un champ en trop passe inaperçu |
| Nombres du tableau bornés (avancement 0-100, pièces 0-4), statut inconnu → « en attente » | Un chiffre faux casse l'affichage |
| Texte des props échappé | Injecter du HTML ou du JavaScript via le YAML |
| Couleurs du thème au format `#rrggbb` | Injecter du CSS |
| Action choisie par le serveur d'après le YAML | Le navigateur lance une fonction non prévue |
| Seuls `style.css` et `script.js` d'un composant sont publics | Exposer les fichiers internes |
| `yaml.safe_load` | Exécuter du code caché dans un YAML |

Une erreur de YAML affiche un message précis (bloc + prop en cause) au lieu d'une page cassée.

## Vercel

Rien à configurer : Vercel trouve `app.py` et installe `requirements.txt`. Les fichiers de `public/` partent sur le CDN, ceux de `tenants/` et `components/` sont embarqués dans la fonction. Variable optionnelle : `DEFAULT_TENANT` pour changer la redirection de la racine.
