"""Actions déclenchées par les boutons.

Le YAML référence une action par son nom (`action: prepare_note`). Le front
n'exécute jamais de code arbitraire : il demande au serveur de lancer une
action déclarée ici. Pour en ajouter une, décorer une fonction.
"""
from __future__ import annotations

from typing import Callable

ACTIONS: dict[str, Callable[[dict], dict]] = {}


def action(name: str):
    def decorator(fn: Callable[[dict], dict]):
        ACTIONS[name] = fn
        return fn
    return decorator


@action("prepare_note")
def prepare_note(ctx: dict) -> dict:
    return {"message": f"Note lancée pour {ctx['tenant_name']} (bloc « {ctx['block_id']} »)."}


@action("send_reminders")
def send_reminders(ctx: dict) -> dict:
    return {"message": "3 relances préparées (simulation, rien n'a été envoyé)."}
