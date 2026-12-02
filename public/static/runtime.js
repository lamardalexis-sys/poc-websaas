// Outil commun à tous les composants : lance l'action d'un bloc côté serveur.
// Le serveur choisit l'action d'après le YAML du bloc, jamais d'après le navigateur ;
// `payload` (ex. les champs d'un formulaire) est vérifié par le serveur.
async function runAction(block, payload = {}) {
  const { tenant, page } = document.querySelector("main").dataset;
  const res = await fetch(`/api/${tenant}/${page}/${encodeURIComponent(block.dataset.blockId)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Erreur ${res.status}`);
  return data;
}
