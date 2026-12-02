"""Ce que font les boutons. Le YAML d'un bloc cite une action par son nom
(action: prepare_note) ; seules les fonctions listées ici peuvent tourner."""


def prepare_note(client, block_id):
    return {"message": f"Note lancée pour {client} (bloc « {block_id} »)."}


def send_reminders(client, block_id):
    return {"message": "3 relances préparées (simulation, rien n'a été envoyé)."}


ACTIONS = {
    "prepare_note": prepare_note,
    "send_reminders": send_reminders,
}
