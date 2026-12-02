# POC WebSaaS — pages décrites en YAML

Le socle d'un moteur d'applis web : chaque écran est décrit en YAML en assemblant des blocs prêts à l'emploi. `app.py` rend la page. Même code pour tous, contenu et couleurs propres à chaque client.

![Démo](docs/demo.png)

## Lancer

```bash
pip install -r requirements.txt
python app.py
```

<http://127.0.0.1:5000> redirige vers `/demo/`.
Tests : `pip install pytest && pytest`

## Les dossiers

```
theme.yaml            ← style de l'app (couleurs, police, arrondis, espacements)
tenants/              ← le contenu de chaque client (ce que tu modifies le plus)
  demo/
    tenant.yaml         nom, logo, style du client, sources de données
    data/dossiers.json  les données (une liste d'objets JSON)
    pages/home.yaml     la page /demo/ : zones → sections → blocs
    pages/dossier-arvel.yaml

components/           ← les types de blocs, un dossier chacun
  action_card/         (et les 20 autres blocs : même forme, catalogue dans docs/GUIDE.md)
    component.yaml      props acceptées (required / optional)
    template.html       HTML du bloc
    style.css           apparence
    script.js           comportement du bouton

app.py                ← tout le moteur (~200 lignes)
actions.py            ← ce que font les boutons : courts (return) ou longs en direct (yield)
providers.py          ← d'où viennent les données (fichier, plus tard Sheets, API…)
theme.py              ← vérifie les jetons de style et les transforme en CSS
templates/page.html   ← squelette commun : zones et sections
public/static/        ← base.css (mise en page, teintes dérivées) + runtime.js (appel serveur)
tests/                ← vérifications, dont la sécurité
```

L'URL désigne les fichiers : `/demo/factures` lit `tenants/demo/pages/factures.yaml`.

## Le modèle

Une page, c'est toujours 3 niveaux :

| Niveau | Rôle | Exemple |
|---|---|---|
| **Zone** | Où : `header`, `sidebar` (facultative), `main` | `main:` |
| **Section** | Comment c'est disposé : une rangée de 1 à 4 colonnes | `columns: 4` |
| **Bloc** | Ce qui est affiché : un composant et ses props | `stat_tile` |

```yaml
main:
  - section: compteurs
    columns: 4
    blocks:
      - id: a-preparer
        component: stat_tile
        props: { value: "2", label: Notes de synthèse à préparer, tone: ready }
      - …
```

Les données sont séparées des pages : une **source** est déclarée dans `tenant.yaml` (ici le fichier `data/dossiers.json`), et un bloc la lit avec `data:`. Modifier le JSON met à jour les tuiles, l'encart et le tableau, sans toucher au YAML de la page.

```yaml
  data:
    value: { from: dossiers, count: { status: ready } }
```

Un **bouton** fait l'une de deux choses : `page:` emmène sur une autre page, `action:` lance une fonction de `actions.py` **sans quitter la page**. Une action longue (l'agent « Préparer la note de synthèse ») envoie sa progression en direct : pièces lues, étapes cochées, note « Prête à relire », et la carte de la sidebar suit.

Le **style** se règle sur 3 étages, avec les mêmes jetons (couleurs, police, arrondis, espacements) : `theme.yaml` pour toute l'app, `tenant.yaml → theme:` (et `logo:`) pour un client, `style:` pour un bloc précis. Les blocs n'utilisent que ces jetons.

On peut aussi **ajouter un client depuis la page** (« + Ajouter un client ») : le bloc `record_form` envoie le formulaire, le serveur vérifie la ligne contre la forme déclarée dans `tenant.yaml`, l'écrit dans la source et la page se recharge.

> L'ajout fonctionne en local. **Sur Vercel, il ne peut pas enregistrer** : le disque y est en lecture seule, il faudra brancher une base de données. Il n'y a pas non plus de connexion : n'importe qui peut ajouter une ligne.

Deux pages de démo, faites avec les mêmes blocs mais disposées autrement :

- `/demo/` (`pages/home.yaml`) : sans sidebar, titre, 4 tuiles, encart, tableau.
- `/demo/dossier-arvel` et ses onglets `arvel-balance`, `arvel-pieces`, `arvel-note` : un dossier complet sur 4 pages (agent, chiffres clés, graphiques, balance, pièces, historique, note et panneau de revue). Les 3 onglets reprennent le header et la sidebar de la première page avec `base: dossier-arvel`.

![Dossier](docs/dossier.png)

**[docs/GUIDE.md](docs/GUIDE.md)** explique comment assembler une appli client, brancher ses données et fabriquer un nouveau bloc. Il contient aussi le catalogue des blocs existants.

## Sécurité

Simplifié, mais ces protections restent, chacune couverte par un test :

| Protection | Ce qu'elle empêche |
|---|---|
| Noms de client, page et composant limités à `a-z 0-9 _ -` | Lire un fichier hors de `tenants/` avec `../` |
| Liens entre pages déclarés par un nom de page, jamais une URL | Un lien vers un site externe ou du `javascript:` |
| Retour contextuel (`?from=`) gardé seulement si c'est une page existante du client | Un lien de retour détourné vers un autre site |
| Props et lignes de tableau vérifiées contre `component.yaml` (champs connus, texte ou nombre) | Une faute ou un champ en trop passe inaperçu |
| Nombres du tableau bornés (avancement 0-100, pièces 0-4), statut inconnu → « en attente » | Un chiffre faux casse l'affichage |
| Texte des props échappé | Injecter du HTML ou du JavaScript via le YAML |
| Style : couleurs `#rrggbb` ou mots d'une liste fermée, aux 3 étages | Injecter du CSS |
| Logo : png, jpg ou webp dans `assets/`, jamais de SVG | Exécuter du script via une image |
| Action choisie par le serveur d'après le YAML | Le navigateur lance une fonction non prévue |
| Seuls `style.css` et `script.js` d'un composant sont publics | Exposer les fichiers internes |
| Données des sources validées comme les props du YAML | Une donnée mal formée casse la page ou injecte un lien |
| Fichiers de données limités à `data/` | Lire un autre fichier du serveur |
| Formulaire : seuls les champs affichés sont gardés, choix vérifiés, textes limités à 200 caractères, 1 000 lignes max par source | Écrire un champ caché ou remplir le disque |
| `yaml.safe_load` | Exécuter du code caché dans un YAML |

Une erreur de YAML affiche un message précis (zone, section, bloc ou prop en cause) au lieu d'une page cassée.

## Vercel

Rien à configurer : Vercel trouve `app.py` et installe `requirements.txt`. Les fichiers de `public/` partent sur le CDN, ceux de `tenants/` et `components/` sont embarqués dans la fonction. Variable optionnelle : `DEFAULT_TENANT` pour changer la redirection de la racine.

Cache : les pages ne sont jamais gardées en cache (`no-store`), et chaque fichier CSS/JS est appelé avec une empreinte (`style.css?v=3f2a91c0`) qui change dès que le fichier change, ou à chaque déploiement sur Vercel. Un navigateur ne peut donc pas mélanger une ancienne page et de nouveaux styles.
