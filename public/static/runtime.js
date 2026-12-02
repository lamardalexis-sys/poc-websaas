// Outil commun à tous les composants : lance l'action d'un bloc côté serveur.
// Le serveur choisit l'action d'après le YAML du bloc, jamais d'après le navigateur.
async function runAction(block) {
  const { tenant, page } = document.querySelector("main").dataset;
  const res = await fetch(`/api/${tenant}/${page}/${encodeURIComponent(block.dataset.blockId)}`, {
    method: "POST",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Erreur ${res.status}`);
  return data;
}
