// Interações progressivas: tudo funciona sem JS; isto só melhora a experiência.
(() => {
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const drop = (el) => el && el.parentNode && el.parentNode.removeChild(el);

  // Quantidade +/- (com auto-envio no carrinho)
  $$("[data-qty]").forEach((box) => {
    const input = $("input", box);
    box.addEventListener("click", (e) => {
      const b = e.target.closest("[data-step]"); if (!b) return;
      const min = +input.min || 0, max = +input.max || 99;
      input.value = Math.max(min, Math.min(max, (+input.value || 0) + +b.dataset.step));
      if (box.hasAttribute("data-autosubmit")) box.closest("form").submit();
    });
    if (box.hasAttribute("data-autosubmit")) input.addEventListener("change", () => box.closest("form").submit());
  });

  // Checkout: endereço só para entrega
  const addr = $("[data-address]");
  if (addr) {
    const sync = () => { const v = ($("input[name=fulfillment]:checked") || {}).value; addr.hidden = v !== "delivery"; };
    $$("input[name=fulfillment]").forEach((r) => r.addEventListener("change", sync)); sync();
  }

  // Menu lateral no celular
  $$("[data-nav-toggle]").forEach((b) => b.addEventListener("click", () => document.body.classList.toggle("nav-open")));
  document.addEventListener("click", (e) => {
    if (document.body.classList.contains("nav-open") && !e.target.closest(".side, [data-nav-toggle]")) document.body.classList.remove("nav-open");
  });

  // Toasts somem sozinhos
  setTimeout(() => $$(".messages .alert").forEach((a) => { a.style.transition = "opacity .4s"; a.style.opacity = 0; setTimeout(() => drop(a), 400); }), 4500);

  // Revelar ao rolar
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const els = $$("[data-reveal]");
  if (!reduce && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((ents) => ents.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { threshold: 0.12 });
    els.forEach((el) => { el.style.transitionDelay = `${(+el.dataset.reveal || 0) * 80}ms`; io.observe(el); });
  } else els.forEach((el) => el.classList.add("in"));

  // Inclinação suave nos cartões da apresentação
  if (!reduce) $$("[data-tilt]").forEach((c) => {
    c.addEventListener("pointermove", (e) => {
      const r = c.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
      c.style.transform = `perspective(900px) rotateY(${x * 6}deg) rotateX(${-y * 6}deg) translateY(-4px)`;
    });
    c.addEventListener("pointerleave", () => (c.style.transform = ""));
  });

  // Markdown mínimo e seguro (escapa HTML antes)
  const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const md = (s) => {
    const h = esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*])_(.+?)_/g, "$1<em>$2</em>")
      .replace(/`(.+?)`/g, "<code>$1</code>").replace(/\[(.+?)\]\((\/[^)\s]*)\)/g, '<a href="$2">$1</a>');
    const out = []; let list = null;
    h.split("\n").forEach((ln) => {
      const m = ln.match(/^\s*(?:-|(\d+)\.)\s+(.*)/);
      if (m) { const t = m[1] ? "ol" : "ul"; if (list !== t) { if (list) out.push(`</${list}>`); out.push(`<${t}>`); list = t; } out.push(`<li>${m[2]}</li>`); }
      else { if (list) { out.push(`</${list}>`); list = null; } if (ln.trim()) out.push(`<p>${ln}</p>`); }
    });
    if (list) out.push(`</${list}>`);
    return out.join("");
  };
  $$("[data-md]").forEach((el) => (el.innerHTML = md(el.textContent)));

  // Chat do assistente
  const agent = $("[data-agent]");
  if (agent) {
    const log = $("[data-log]", agent), form = $("[data-form]", agent), input = $("input[name=message]", form);
    const csrf = $("input[name=csrfmiddlewaretoken]", form).value;
    const avatar = $(".bot-avatar", agent).outerHTML;
    const card = (p) => `<div class="proposal ${p.status}" data-proposal="${p.id}"><div class="row spread"><strong>${esc(p.resumo)}</strong><span class="badge b-pending" data-pstatus>${esc(p.status_label)}</span></div>`
      + (p.motivos && p.motivos.length ? `<div class="tiny muted">${p.motivos.map(esc).join(" · ")}</div>` : "")
      + `<div class="row" data-pactions><button class="btn btn-sm btn-primary" data-decide="confirmar">Confirmar</button><button class="btn btn-sm btn-ghost" data-decide="rejeitar">Descartar</button></div></div>`;
    const add = (role, html, tools, props) => {
      const d = document.createElement("div"); d.className = `msg ${role}`;
      d.innerHTML = (role === "assistant" ? avatar : "") + `<div><div class="bubble">${html}</div>${(props || []).map(card).join("")}${tools && tools.length ? `<div class="tools">${tools.map((t) => `<span>${esc(t)}</span>`).join("")}</div>` : ""}</div>`;
      log.appendChild(d); log.scrollTop = log.scrollHeight; return d;
    };
    // Confirmar/descartar propostas sem recarregar (formulários continuam funcionando sem JS)
    log.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-pactions] button"); if (!btn) return;
      e.preventDefault();
      const box = btn.closest("[data-proposal]");
      const action = btn.dataset.decide || (btn.closest("form").action.includes("confirmar") ? "confirmar" : "rejeitar");
      const url = agent.dataset.decide.replace("/0/", `/${box.dataset.proposal}/`).replace("ACAO", action);
      const r = await fetch(url, { method: "POST", headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" } });
      const data = await r.json();
      if (!r.ok) { alert(data.error || "Não foi possível."); return; }
      box.className = `proposal ${data.status}`; const st = $("[data-pstatus]", box); st.textContent = data.status_label; st.className = `badge ${data.status === "confirmada" ? "b-success" : "b-unknown"}`;
      drop($("[data-pactions]", box));
      if (data.resultado) box.insertAdjacentHTML("beforeend", `<div class="tiny">${esc(data.resultado)}</div>`);
    });
    log.scrollTop = log.scrollHeight;
    const send = async (text) => {
      if (!text.trim()) return;
      add("user", esc(text)); input.value = ""; input.disabled = true;
      const wait = add("assistant", '<span class="typing"><span></span><span></span><span></span></span>');
      try {
        const body = new FormData(); body.append("message", text); body.append("conversation", agent.dataset.conversation || "");
        const r = await fetch(agent.dataset.url, { method: "POST", body, headers: { "X-CSRFToken": csrf } });
        const data = await r.json(); drop(wait);
        if (!r.ok) throw new Error(data.error || "Erro");
        agent.dataset.conversation = data.conversation; add("assistant", md(data.answer), data.steps, data.proposals);
      } catch (err) { drop(wait); add("assistant", "Não consegui responder agora. Tente novamente."); }
      input.disabled = false; input.focus();
    };
    form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
    $$("[data-suggest]", agent).forEach((b) => b.addEventListener("click", () => send(b.textContent)));
  }
})();
