// Runtime minimal : les composants s'enregistrent, puis mount() branche
// chaque bloc [data-component] du DOM sur son comportement.
window.Loom = (() => {
  const registry = {};
  const pageEl = () => document.querySelector("main[data-tenant]");

  function register(name, init) {
    registry[name] = init;
  }

  async function runAction(blockId, payload = {}) {
    const { tenant, page } = pageEl().dataset;
    const res = await fetch(`/api/${tenant}/${page}/blocks/${encodeURIComponent(blockId)}/action`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Erreur ${res.status}`);
    return data;
  }

  function mount(root = document) {
    root.querySelectorAll("[data-component]").forEach((el) => {
      if (el.dataset.mounted) return;
      const init = registry[el.dataset.component];
      if (!init) return; // composant purement statique : pas de JS
      const blockId = el.dataset.blockId;
      init(el, { blockId, runAction: (payload) => runAction(blockId, payload) });
      el.dataset.mounted = "1";
    });
  }

  return { register, mount };
})();
