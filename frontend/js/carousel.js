/**
 * Carrossel de Produtos em Destaque (estilo editorial Zara).
 */
const PomboCarousel = (() => {
  let todosProdutos = [];
  let slidesAtivos = [];
  let indiceAtual = 0;
  let condicaoAtiva = "novo";
  let touchStartX = 0;

  function formatarMoeda(valor) {
    return Number(valor).toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
    });
  }

  function renderizar() {
    const viewport = document.getElementById("carousel-viewport");
    const dotsContainer = document.getElementById("carousel-dots");
    if (!viewport || !dotsContainer) return;

    if (!slidesAtivos.length) {
      viewport.innerHTML = `<div style="padding:32px;text-align:center;">Nenhum destaque encontrado nesta condição.</div>`;
      dotsContainer.innerHTML = "";
      return;
    }

    const item = slidesAtivos[indiceAtual];
    const isNovo = item.condicao === "novo";

    viewport.innerHTML = `
      <article class="carousel-slide" aria-label="Slide ${indiceAtual + 1} de ${slidesAtivos.length}: ${item.nome}">
        <div class="carousel-slide-media">
          <img src="${item.imagem_url}" alt="${item.nome}">
        </div>
        <div class="carousel-slide-info">
          <span class="status-pill ${isNovo ? "pill-novo" : "pill-usado"}">
            <span aria-hidden="true">${isNovo ? "★" : "♻"}</span>
            ${isNovo ? "Novo Lacrado" : "Usado Revisado"}
          </span>
          <h3 class="carousel-slide-title">${item.nome}</h3>
          <p class="section-desc">${item.estado_detalhe}</p>
          <div class="carousel-slide-price">${formatarMoeda(item.preco)}</div>
          <div class="carousel-slide-pix">
            ou <strong>${formatarMoeda(item.preco_pix)}</strong> à vista no Pix (10% OFF)
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn btn-primary" data-ver-produto="${item.id}">
              Ver Detalhes &amp; Pagar
            </button>
            <button type="button" class="btn btn-outline" data-add-carrinho="${item.id}">
              + Carrinho
            </button>
          </div>
        </div>
      </article>
    `;

    dotsContainer.innerHTML = slidesAtivos
      .map(
        (prod, idx) => `
        <button
          type="button"
          class="carousel-dot ${idx === indiceAtual ? "active" : ""}"
          aria-label="Ir para o destaque ${idx + 1}: ${prod.nome}"
          aria-selected="${idx === indiceAtual}"
          data-slide-idx="${idx}"
        ></button>
      `
      )
      .join("");

    dotsContainer.querySelectorAll("[data-slide-idx]").forEach((dot) => {
      dot.addEventListener("click", () => {
        indiceAtual = Number(dot.getAttribute("data-slide-idx"));
        renderizar();
      });
    });
  }

  function filtrarPorCondicao(novaCondicao) {
    condicaoAtiva = novaCondicao;
    slidesAtivos = todosProdutos.filter((p) => p.condicao === condicaoAtiva);
    indiceAtual = 0;

    document.querySelectorAll(".btn-toggle-condition").forEach((btn) => {
      const ativo = btn.getAttribute("data-condicao") === condicaoAtiva;
      btn.classList.toggle("active", ativo);
      btn.setAttribute("aria-pressed", String(ativo));
    });

    renderizar();
    PomboAcessibilidade.anunciar(
      `Carrossel atualizado para produtos ${condicaoAtiva === "novo" ? "novos" : "usados"}.`
    );
  }

  function proximo() {
    if (!slidesAtivos.length) return;
    indiceAtual = (indiceAtual + 1) % slidesAtivos.length;
    renderizar();
  }

  function anterior() {
    if (!slidesAtivos.length) return;
    indiceAtual = (indiceAtual - 1 + slidesAtivos.length) % slidesAtivos.length;
    renderizar();
  }

  function inicializar(produtos) {
    todosProdutos = produtos;

    document.getElementById("toggle-destaque-novo")?.addEventListener("click", () => {
      filtrarPorCondicao("novo");
    });

    document.getElementById("toggle-destaque-usado")?.addEventListener("click", () => {
      filtrarPorCondicao("usado");
    });

    document.getElementById("carousel-next")?.addEventListener("click", proximo);
    document.getElementById("carousel-prev")?.addEventListener("click", anterior);

    const viewport = document.getElementById("carousel-viewport");
    if (viewport) {
      viewport.addEventListener("keydown", (e) => {
        if (e.key === "ArrowRight") {
          e.preventDefault();
          proximo();
        } else if (e.key === "ArrowLeft") {
          e.preventDefault();
          anterior();
        }
      });

      viewport.addEventListener(
        "touchstart",
        (e) => {
          touchStartX = e.changedTouches[0].screenX;
        },
        { passive: true }
      );

      viewport.addEventListener(
        "touchend",
        (e) => {
          const diff = e.changedTouches[0].screenX - touchStartX;
          if (Math.abs(diff) > 45) {
            if (diff < 0) proximo();
            else anterior();
          }
        },
        { passive: true }
      );
    }

    filtrarPorCondicao("novo");
  }

  return { inicializar };
})();
