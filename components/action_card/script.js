// Comportement du composant. Le runtime appelle cette fonction pour
// chaque bloc "action_card" présent dans la page.
Loom.register("action_card", (el, ctx) => {
  const button = el.querySelector("[data-action]");
  const result = el.querySelector(".c-action-card__result");

  button.addEventListener("click", async () => {
    button.disabled = true;
    result.classList.remove("is-error");
    result.textContent = "…";
    try {
      // Le serveur sait quelle action lancer (elle est dans le YAML du bloc).
      const data = await ctx.runAction();
      result.textContent = data.message;
    } catch (err) {
      result.classList.add("is-error");
      result.textContent = err.message;
    } finally {
      button.disabled = false;
    }
  });
});
