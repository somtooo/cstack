(() => {
  const segments = Array.from(document.querySelectorAll(".seg"));
  let current = -1;

  function focus(index) {
    if (index < 0 || index >= segments.length) return;
    segments[current]?.classList.remove("focus");
    current = index;
    segments[current].classList.add("focus");
    segments[current].scrollIntoView({ block: "start", behavior: "smooth" });
  }

  function firstVisible() {
    const top = 60;
    return segments.findIndex((segment) => segment.getBoundingClientRect().bottom > top);
  }

  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.target.closest("input, textarea")) return;
    if (event.key === "j") {
      const start = current >= 0 ? current : firstVisible() - 1;
      focus(start + 1);
    } else if (event.key === "k") {
      const start = current >= 0 ? current : firstVisible();
      focus(start - 1);
    } else if (event.key === "[" || event.key === "]") {
      const link = document.querySelector(event.key === "[" ? ".pager .prev" : ".pager .next");
      if (link) window.location.href = link.href;
    }
  });

  // Scrolling by hand resets the j/k position to what's on screen.
  let scrollTimer;
  window.addEventListener("wheel", () => {
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(() => {
      segments[current]?.classList.remove("focus");
      current = -1;
    }, 150);
  }, { passive: true });
})();
