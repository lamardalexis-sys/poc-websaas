"""Ce que font les boutons et les formulaires.

Le YAML d'un bloc cite une action par son nom (action: prepare_note) ;
seules les fonctions listées dans ACTIONS peuvent tourner.

Chaque action reçoit `ctx` :
  ctx["client"]    nom du client (tenant.yaml)
  ctx["block"]     le bloc qui a déclenché l'action (id, props…)
  ctx["payload"]   ce que le navigateur a envoyé (à ne jamais croire tel quel)
  ctx["data"]      les sources du client (lecture, ajout)
  ctx["validate"]  vérifie un dict contre des règles du type `name: required`
"""
import re

MAX_TEXT = 200  # longueur maximale d'un champ texte envoyé par un formulaire


class ActionError(Exception):
    """Erreur à afficher telle quelle à l'utilisateur."""


def prepare_note(ctx):
    return {"message": f"Note lancée pour {ctx['client']} (bloc « {ctx['block']['id']} »)."}


def add_row(ctx):
    """Ajoute une ligne à la source du formulaire (props.source)."""
    props, payload, data = ctx["block"]["props"], ctx["payload"], ctx["data"]
    source = props["source"]
    rules = data.fields(source)  # forme d'une ligne, déclarée dans tenant.yaml

    if not isinstance(payload, dict):
        raise ActionError("Formulaire invalide.")

    # On ne garde que les champs affichés par le formulaire, jamais les autres.
    row = {}
    for field in props["fields"]:
        key = field["field"]
        value = payload.get(key)
        if value is None or str(value).strip() == "":
            continue
        value = str(value).strip()[:MAX_TEXT]
        if field.get("type") == "select":
            allowed = [c.split("=", 1)[0].strip() for c in (field.get("choices") or "").split(",") if c.strip()]
            if value not in allowed:
                raise ActionError(f"« {field['label']} » : valeur non proposée.")
        if rules.get(key, "").endswith("number"):
            if not re.fullmatch(r"-?\d+", value):
                raise ActionError(f"« {field['label']} » doit être un nombre entier.")
            value = int(value)
        row[key] = value

    labels = {f["field"]: f["label"] for f in props["fields"]}
    for key, rule in rules.items():
        if rule.startswith("required") and key not in row:
            raise ActionError(f"« {labels.get(key, key)} » est obligatoire.")

    ctx["validate"](row, rules, "Nouvelle ligne")  # mêmes règles que pour la lecture

    if "name" in row and any(r.get("name") == row["name"] for r in data.rows(source)):
        raise ActionError(f"« {row['name']} » existe déjà.")

    data.append(source, row)
    return {"message": f"« {row.get('name', 'Ligne')} » ajouté.", "reload": True}


ACTIONS = {
    "prepare_note": prepare_note,
    "add_row": add_row,
}
