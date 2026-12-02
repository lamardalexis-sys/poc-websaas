"""Providers de données : ils vont chercher les données d'un client.

1. Les sources sont déclarées une fois, dans tenant.yaml :

       sources:
         dossiers:
           provider: file
           file: dossiers.csv        # dans tenants/<client>/data/

2. Un bloc lit une source avec la clé `data:` (voir resolve) :

       data:
         rows:  { from: dossiers }                              # toutes les lignes
         value: { from: dossiers, count: { status: ready } }    # un nombre

Le résultat devient une prop comme une autre : il passe par la même
validation que le YAML (component.yaml), donc une donnée mal formée est
refusée de la même façon.

Ajouter un provider (Google Sheets, API, base…) = écrire une fonction
(tenant_dir, config) -> list[dict] et l'ajouter à PROVIDERS.
"""
import csv
import json
import re
from pathlib import Path

import yaml


class DataError(Exception):
    pass


SAFE_FILE = re.compile(r"^[a-z0-9_-]+\.(csv|json|yaml|yml)$")
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


# ── Providers ──────────────────────────────────────────────────────────

def file_provider(tenant_dir: Path, config: dict) -> list[dict]:
    """Lit un fichier de tenants/<client>/data/ : CSV (séparateur ;), JSON ou YAML."""
    name = config.get("file", "")
    if not SAFE_FILE.match(name):  # pas de "../", seulement un nom de fichier
        raise DataError(f"fichier '{name}' : nom invalide (a-z 0-9 _ - et .csv/.json/.yaml)")
    path = tenant_dir / "data" / name
    if not path.exists():
        raise DataError(f"fichier '{name}' introuvable dans data/")
    text = path.read_text(encoding="utf-8-sig")  # -sig : accepte les CSV exportés d'Excel

    if name.endswith(".csv"):
        rows = []
        for raw in csv.DictReader(text.splitlines(), delimiter=config.get("separator", ";")):
            row = {}
            for key, value in raw.items():
                value = (value or "").strip()
                if value == "":
                    continue  # cellule vide = champ absent
                row[key.strip()] = (float(value) if "." in value else int(value)) if NUMBER.match(value) else value
            rows.append(row)
        return rows

    data = json.loads(text) if name.endswith(".json") else yaml.safe_load(text)
    if not isinstance(data, list):
        raise DataError(f"fichier '{name}' : doit contenir une liste de lignes")
    return data


PROVIDERS = {
    "file": file_provider,
}


# ── Lecture depuis un bloc ─────────────────────────────────────────────

class DataContext:
    """Sources d'un client pour une requête, chacune chargée une seule fois."""

    def __init__(self, tenant_dir: Path, sources: dict):
        self.tenant_dir = tenant_dir
        self.sources = sources or {}
        self.cache = {}

    def rows(self, name: str) -> list[dict]:
        if name not in self.cache:
            config = self.sources.get(name)
            if not isinstance(config, dict):
                raise DataError(f"source '{name}' non déclarée dans tenant.yaml (sources:)")
            provider = PROVIDERS.get(config.get("provider"))
            if provider is None:
                raise DataError(f"source '{name}' : provider inconnu '{config.get('provider')}', "
                                f"possibles : {sorted(PROVIDERS)}")
            rows = provider(self.tenant_dir, config)
            if not all(isinstance(r, dict) for r in rows):
                raise DataError(f"source '{name}' : chaque ligne doit être un ensemble champ: valeur")
            self.cache[name] = rows
        return self.cache[name]

    def resolve(self, query: dict):
        """Une requête de bloc. Mots-clés possibles :
        from   la source à lire (obligatoire)
        where  ne garder que les lignes où les champs ont ces valeurs
        count  renvoie le nombre de lignes qui correspondent (texte)
        pick   renomme les champs : { champ_du_bloc: colonne_de_la_source }
        """
        if not isinstance(query, dict) or "from" not in query:
            raise DataError("chaque entrée de data: doit avoir la forme { from: <source>, … }")
        unknown = set(query) - {"from", "where", "count", "pick"}
        if unknown:
            raise DataError(f"mot-clé inconnu {sorted(unknown)} (possibles : from, where, count, pick)")

        rows = [r for r in self.rows(query["from"]) if matches(r, query.get("where"))]

        if "count" in query:
            return str(sum(1 for r in rows if matches(r, query["count"])))

        pick = query.get("pick")
        if pick is not None:
            if not isinstance(pick, dict):
                raise DataError("'pick' doit être de la forme { champ: colonne }")
            rows = [{field: r[col] for field, col in pick.items() if col in r} for r in rows]
        return [dict(r) for r in rows]  # copies : la validation ne modifie pas le cache


def matches(row: dict, condition) -> bool:
    if condition in (None, {}):
        return True
    if not isinstance(condition, dict):
        raise DataError("'where' et 'count' doivent être de la forme { champ: valeur }")
    return all(str(row.get(k, "")) == str(v) for k, v in condition.items())
