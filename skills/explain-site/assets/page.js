(() => {
  document.documentElement.classList.add("js");
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Syntax highlighting: a small tokenizer that is good enough for explanations.
  const KEYWORDS = new Set(("fn let mut pub use mod struct enum impl trait type where match if else for while loop in return break continue " +
    "async await move const static self Self super crate dyn ref as true false None Some Ok Err " +
    "function var class extends new this import export from default interface implements typeof instanceof null undefined try catch finally throw yield " +
    "def lambda pass with is not and or elif None True False nonlocal global raise except " +
    "func package go defer chan select range struct map interface " +
    "public private protected void int bool string char long double float auto virtual override namespace template typename").split(" "));
  const HASH_COMMENTS = new Set(["python", "py", "sh", "bash", "shell", "toml", "yaml", "yml", "ruby", "rb", "make"]);
  const TOKEN = /(\/\/[^\n]*|\/\*[\s\S]*?\*\/|#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|\b\d[\d_]*(?:\.\d+)?(?:px|ms|s|f32|f64|u\d+|i\d+|usize)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
  const escapeHtml = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  function highlight(source, language) {
    const hashComments = HASH_COMMENTS.has(language);
    let output = "";
    let last = 0;
    let match;
    TOKEN.lastIndex = 0;
    while ((match = TOKEN.exec(source))) {
      const token = match[0];
      const start = match.index;
      output += escapeHtml(source.slice(last, start));
      last = start + token.length;
      let kind = null;
      if (token.startsWith("//") || token.startsWith("/*")) kind = "c";
      else if (token.startsWith("#") && !hashComments) {
        // Not a comment in this language (for example a Rust attribute): keep lexing after the #.
        output += "#"; last = TOKEN.lastIndex = start + 1; continue;
      }
      else if (token.startsWith("#")) kind = "c";
      else if (token.startsWith("'") && language === "rust" && !/^'(?:\\.|[^'\\])'$/.test(token)) {
        // A Rust lifetime such as 'a, not a string: emit the quote and keep lexing after it.
        output += "'"; last = TOKEN.lastIndex = start + 1; continue;
      }
      else if (/^["'`]/.test(token)) kind = "s";
      else if (/^\d/.test(token)) kind = "n";
      else if (KEYWORDS.has(token)) kind = "k";
      else if (source[last] === "(" || source[last] === "!") kind = "f";
      else if (/^[A-Z][a-z]/.test(token)) kind = "t";
      output += kind ? `<span class="tk-${kind}">${escapeHtml(token)}</span>` : escapeHtml(token);
    }
    output += escapeHtml(source.slice(last));
    return output;
  }

  function parseLineList(text) {
    const lines = new Set();
    for (const part of (text || "").split(",")) {
      const [from, to] = part.split("-").map(Number);
      if (!from) continue;
      for (let line = from; line <= (to || from); line++) lines.add(line);
    }
    return lines;
  }

  document.querySelectorAll("figure.code pre").forEach((pre) => {
    const code = pre.querySelector("code") || pre;
    const language = (pre.dataset.lang || "").toLowerCase();
    const highlighted = parseLineList(pre.dataset.highlight);
    const source = code.textContent.replace(/^\n+|\s+$/g, "");
    code.innerHTML = source.split("\n").map((line, index) => {
      const classes = ["ln"];
      if (highlighted.has(index + 1)) classes.push("hl");
      if (language === "diff") {
        if (line.startsWith("+")) classes.push("add");
        else if (line.startsWith("-")) classes.push("del");
        return `<span class="${classes.join(" ")}">${escapeHtml(line) || " "}</span>`;
      }
      return `<span class="${classes.join(" ")}">${highlight(line, language) || " "}</span>`;
    }).join("");
  });

  // Before / after switcher.
  document.querySelectorAll(".compare").forEach((compare) => {
    const panes = [...compare.querySelectorAll(":scope > .compare-pane")];
    const tabs = document.createElement("div");
    tabs.className = "compare-tabs";
    tabs.setAttribute("role", "tablist");
    const show = (index) => panes.forEach((pane, paneIndex) => {
      pane.classList.toggle("shown", paneIndex === index);
      tabs.children[paneIndex].setAttribute("aria-selected", String(paneIndex === index));
    });
    panes.forEach((pane, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "tab");
      button.textContent = pane.dataset.label || `View ${index + 1}`;
      button.addEventListener("click", () => show(index));
      tabs.appendChild(button);
    });
    compare.prepend(tabs);
    show(0);
  });

  // Step-by-step diagrams.
  document.querySelectorAll(".stepper").forEach((stepper) => {
    const captions = [...stepper.querySelectorAll(".step-captions > li")];
    const total = captions.length;
    if (!total) return;
    captions.forEach((caption, index) => caption.insertAdjacentHTML("afterbegin", `<b class="step-n">Step ${index + 1}.</b>`));
    const controls = document.createElement("div");
    controls.className = "step-controls";
    controls.innerHTML = `<button type="button" data-act="back">← Back</button><button type="button" data-act="next">Next →</button><button type="button" data-act="play">▶ Play</button><span class="count"></span>`;
    stepper.appendChild(controls);
    const [back, next, play] = controls.querySelectorAll("button");
    const count = controls.querySelector(".count");
    let step = 1;
    let timer = null;
    const render = () => {
      stepper.querySelectorAll("[data-show]").forEach((element) => element.classList.toggle("shown", Number(element.dataset.show) <= step));
      stepper.querySelectorAll("[data-active]").forEach((element) => element.classList.toggle("active", element.dataset.active.split(",").map(Number).includes(step)));
      captions.forEach((caption, index) => caption.classList.toggle("shown", index + 1 === step));
      back.disabled = step === 1;
      next.disabled = step === total;
      count.textContent = `${step} of ${total}`;
    };
    const stop = () => { clearInterval(timer); timer = null; play.textContent = "▶ Play"; };
    back.addEventListener("click", () => { stop(); step = Math.max(1, step - 1); render(); });
    next.addEventListener("click", () => { stop(); step = Math.min(total, step + 1); render(); });
    play.addEventListener("click", () => {
      if (timer) return stop();
      if (step === total) step = 0;
      play.textContent = "❚❚ Pause";
      const advance = () => { step += 1; render(); if (step >= total) stop(); };
      advance();
      timer = setInterval(advance, reduceMotion ? 3500 : 2400);
    });
    render();
  });

  // Highlight the current section in the sidebar, and show reading progress.
  const links = new Map([...document.querySelectorAll("nav.sidebar a[href^='#']")].map((link) => [link.getAttribute("href").slice(1), link]));
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      links.forEach((link) => link.classList.remove("current"));
      links.get(entry.target.id)?.classList.add("current");
    }
  }, { rootMargin: "-20% 0px -70% 0px" });
  links.forEach((_, id) => { const target = document.getElementById(id); if (target) observer.observe(target); });
  const progress = document.getElementById("progress");
  const updateProgress = () => {
    const height = document.documentElement.scrollHeight - innerHeight;
    progress.style.width = `${height > 0 ? (scrollY / height) * 100 : 0}%`;
  };
  addEventListener("scroll", updateProgress, { passive: true });
  updateProgress();
})();
