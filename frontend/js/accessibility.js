/**
 * Módulo de Acessibilidade Visual e Motora da Pombo Tech.
 */
const PomboAcessibilidade = (() => {
  const STORAGE_KEY = "pombo_tech_a11y_prefs";

  const estadoPadrao = {
    theme: "padrao",
    fontScale: "normal",
    reduceMotion: false,
  };

  let estadoAtual = { ...estadoPadrao };

  function anunciar(mensagem) {
    const live = document.getElementById("aria-announcer");
    if (live) {
      live.textContent = "";
      setTimeout(() => {
        live.textContent = mensagem;
      }, 40);
    }
  }

  function aplicarPreferencias(prefs) {
    estadoAtual = { ...estadoPadrao, ...prefs };
    const html = document.documentElement;

    html.setAttribute("data-theme", estadoAtual.theme);
    html.setAttribute("data-font-scale", estadoAtual.fontScale);

    if (estadoAtual.reduceMotion) {
      html.classList.add("reduce-motion");
    } else {
      html.classList.remove("reduce-motion");
    }

    const logoHeader = document.getElementById("brand-logo-img");
    const logoFooter = document.getElementById("footer-logo-img");
    const srcLogo =
      estadoAtual.theme === "escala-cinza"
        ? "/static/img/logo-gray.png"
        : "/static/img/logo.png";

    if (logoHeader) logoHeader.src = srcLogo;
    if (logoFooter) logoFooter.src = srcLogo;

    document.querySelectorAll("[data-set-theme]").forEach((btn) => {
      const ativo = btn.getAttribute("data-set-theme") === estadoAtual.theme;
      btn.classList.toggle("active", ativo);
      btn.setAttribute("aria-pressed", String(ativo));
    });

    document.querySelectorAll("[data-set-font]").forEach((btn) => {
      const ativo = btn.getAttribute("data-set-font") === estadoAtual.fontScale;
      btn.classList.toggle("btn-primary", ativo);
      btn.classList.toggle("btn-outline", !ativo);
    });

    const chkAnim = document.getElementById("chk-reduzir-animacoes");
    if (chkAnim) chkAnim.checked = Boolean(estadoAtual.reduceMotion);

    localStorage.setItem(STORAGE_KEY, JSON.stringify(estadoAtual));
  }

  function inicializar() {
    try {
      const salvo = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (salvo) {
        estadoAtual = { ...estadoPadrao, ...salvo };
      } else if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        estadoAtual.reduceMotion = true;
      }
    } catch (e) {
      estadoAtual = { ...estadoPadrao };
    }

    aplicarPreferencias(estadoAtual);

    document.querySelectorAll("[data-set-theme]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const novoTema = btn.getAttribute("data-set-theme");
        aplicarPreferencias({ ...estadoAtual, theme: novoTema });
        anunciar(`Modo de visão alterado para ${novoTema}.`);
      });
    });

    document.querySelectorAll("[data-set-font]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const escala = btn.getAttribute("data-set-font");
        aplicarPreferencias({ ...estadoAtual, fontScale: escala });
        anunciar(`Tamanho da fonte ajustado para ${escala}.`);
      });
    });

    const chkAnim = document.getElementById("chk-reduzir-animacoes");
    if (chkAnim) {
      chkAnim.addEventListener("change", (e) => {
        aplicarPreferencias({ ...estadoAtual, reduceMotion: e.target.checked });
        anunciar(e.target.checked ? "Animações reduzidas ativadas." : "Animações padrão ativadas.");
      });
    }

    const btnReset = document.getElementById("btn-resetar-a11y");
    if (btnReset) {
      btnReset.addEventListener("click", () => {
        aplicarPreferencias(estadoPadrao);
        anunciar("Configurações de acessibilidade restauradas para o padrão.");
      });
    }
  }

  return { inicializar, anunciar };
})();
