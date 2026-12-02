"""Ce que font les boutons et les formulaires.

Le YAML d'un bloc cite une action par son nom (action: prepare_note) ;
seules les fonctions listées dans ACTIONS peuvent tourner.

Deux sortes d'actions :
  - courte  : `return {...}`  → une réponse, ex. {"message": "…"}
  - longue  : `yield {...}`   → plusieurs événements envoyés au fil de l'eau
              (streaming) ; le bloc se met à jour à chacun, sans changer de page.

Événements d'une action longue (champ "type") :
  {"type": "input", "index": 0, "state": "reading" | "done"}   une pièce lue
  {"type": "step",  "index": 0, "state": "running" | "done",
   "progress": 25, "label": "…"}                                une étape
  {"type": "done",  "status": "…", "message": "…"}              terminé
  {"type": "error", "message": "…"}                             échec

Chaque action reçoit `ctx` :
  ctx["client"]    nom du client (tenant.yaml)
  ctx["block"]     le bloc qui a déclenché l'action (id, props…)
  ctx["payload"]   ce que le navigateur a envoyé (à ne jamais croire tel quel)
  ctx["data"]      les sources du client (lecture, ajout)
  ctx["validate"]  vérifie un dict contre des règles du type `name: required`
"""
import re
import time

MAX_TEXT = 200  # longueur maximale d'un champ texte envoyé par un formulaire


class ActionError(Exception):
    """Erreur à afficher telle quelle à l'utilisateur."""


def prepare_note(ctx):
    """Agent « note de synthèse » : action longue, l'avancement part en direct.

    POC : chaque étape est simulée par une pause. Le vrai agent remplacera
    le contenu de la boucle (lire le FEC, calculer les écarts, appeler le
    modèle…) ; les événements envoyés restent les mêmes, donc la page aussi.
    """
    props = ctx["block"]["props"]
    inputs = props.get("inputs") or []
    steps = props.get("steps") or [{"label": "Traitement"}]

    # Vérifié AVANT de démarrer : le bouton grisé ne suffit pas, l'API peut être
    # appelée à la main. Une erreur ici renvoie une réponse 400 classique.
    missing = [i["label"] for i in inputs if i.get("state") == "missing"]
    if missing:
        raise ActionError(f"Pièces manquantes : {', '.join(missing)}.")
    return _prepare_note_steps(ctx, inputs, steps)


def _prepare_note_steps(ctx, inputs, steps):
    for i, _ in enumerate(inputs):
        yield {"type": "input", "index": i, "state": "reading"}
        time.sleep(0.25)
        yield {"type": "input", "index": i, "state": "done"}

    for i, step in enumerate(steps):
        yield {"type": "step", "index": i, "state": "running", "label": step["label"],
               "progress": round(100 * i / len(steps))}
        time.sleep(0.6)  # ← ici, le vrai travail de l'étape
        yield {"type": "step", "index": i, "state": "done", "label": step["label"],
               "progress": round(100 * (i + 1) / len(steps))}

    yield {"type": "done", "status": "Prête à relire",
           "message": "Note de synthèse préparée. Il reste la relecture : environ 30 minutes."}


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
