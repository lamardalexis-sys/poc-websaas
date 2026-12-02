// Bouton de l'agent : lance l'action longue et met le bloc à jour en direct,
// sans quitter la page. Chaque événement envoyé par le serveur modifie une
// partie du bloc (voir actions.py pour la liste des événements).
document.querySelectorAll('[data-component="agent_flow"]').forEach((block) => {
  const button = block.querySelector(".c-agent__button");
  const phase = block.querySelector(".c-agent__phase");
  const bar = block.querySelector(".c-agent__bar span");
  const message = block.querySelector(".c-agent__message");
  const status = block.querySelector(".c-agent__status");
  const inputs = block.querySelectorAll("[data-input]");
  const steps = block.querySelectorAll("[data-step]");
  const states = block.querySelectorAll(".c-agent__state");

  function reset() {
    block.classList.remove("is-done");
    steps.forEach((s) => s.classList.remove("is-running", "is-done"));
    inputs.forEach((i) => i.classList.remove("is-reading"));
    bar.style.width = "0";
    message.className = "c-agent__message";
    message.textContent = "";
  }

  function onEvent(event) {
    if (event.type === "input") {
      const input = inputs[event.index];
      if (!input) return;
      input.classList.toggle("is-reading", event.state === "reading");
      states[event.index].textContent = event.state === "reading" ? "Lecture…" : "Lu ✓";
    }
    if (event.type === "step") {
      const step = steps[event.index];
      if (!step) return;
      step.classList.toggle("is-running", event.state === "running");
      step.classList.toggle("is-done", event.state === "done");
      phase.textContent = `Étape ${event.index + 1} sur ${steps.length} · ${event.label}`;
      bar.style.width = `${event.progress}%`;
    }
    if (event.type === "done") {
      block.classList.add("is-done");
      phase.textContent = "Terminé";
      bar.style.width = "100%";
      status.textContent = event.status;
      message.textContent = event.message;
    }
  }

  button.addEventListener("click", async () => {
    reset();
    block.classList.add("is-running");
    button.disabled = true;
    status.textContent = "En préparation";
    try {
      await runAction(block, {}, onEvent);
      button.textContent = "↻ Relancer l'agent";
    } catch (err) {
      message.classList.add("is-error");
      message.textContent = err.message;
      phase.textContent = "Interrompu";
    } finally {
      block.classList.remove("is-running");
      button.disabled = false;
    }
  });
});
