// Une carte d'état peut suivre l'action d'un autre bloc (prop `follow`) :
// elle écoute les événements diffusés par runAction et se met à jour.
document.querySelectorAll('[data-component="status_card"][data-follow]').forEach((card) => {
  const title = card.querySelector(".c-status__title");
  const text = card.querySelector(".c-status__text");
  const setState = (state) => {
    card.className = card.className.replace(/c-status--\w+/, `c-status--${state}`);
  };

  document.addEventListener("loom:action", ({ detail }) => {
    if (detail.blockId !== card.dataset.follow) return;
    const event = detail.event;
    if (event.type === "step") {
      setState("running");
      title.textContent = `Étape ${event.index + 1} · ${event.progress} %`;
      text.textContent = event.label;
    } else if (event.type === "done") {
      setState("done");
      title.textContent = event.status;
      text.textContent = event.message;
    } else if (event.type === "error") {
      setState("waiting");
      title.textContent = "Interrompu";
      text.textContent = event.message;
    }
  });
});
