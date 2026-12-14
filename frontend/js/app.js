/**
 * Controlador Principal da Aplicação POMBO TECH.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const state = {
    categorias: [],
    todosProdutos: [],
    filtrosAtivos: {
      categoria: "",
      condicao: "",
      preco_min: "",
      preco_max: "",
      busca: "",
      atributos: {},
    },
    usuarioLogado: JSON.parse(localStorage.getItem("pombo_usuario") || "null"),
    modoTrocas: "cliente",
  };

  const formatarMoeda = (v) =>
    Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

  PomboAcessibilidade.inicializar();

  // Trata o retorno do Mercado Pago Checkout Pro (?pagamento=aprovado|pendente|recusado)
  const statusPagamento = new URLSearchParams(window.location.search).get("pagamento");
  if (statusPagamento) {
    const mensagensPagamento = {
      aprovado: "✅ Pagamento aprovado pelo Mercado Pago! Seu pedido está confirmado.",
      pendente: "⏳ Pagamento em processamento no Mercado Pago. Acompanhe em 'Meus Pedidos'.",
      recusado: "❌ O pagamento foi recusado pelo Mercado Pago. Tente novamente.",
    };
    const msg = mensagensPagamento[statusPagamento];
    if (msg) {
      PomboAcessibilidade.anunciar(msg);
      alert(msg);
    }
    window.history.replaceState({}, document.title, "/");
  }

  function abrirModal(id) {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.remove("hidden");
    const primeiroFocavel = el.querySelector("button, input, select, textarea, [tabindex]");
    if (primeiroFocavel) primeiroFocavel.focus();
  }

  function fecharModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  }

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => fecharModal(btn.getAttribute("data-close-modal")));
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".drawer-backdrop, .modal-backdrop").forEach((m) => {
        m.classList.add("hidden");
      });
    }
  });

  const btnHamburger = document.getElementById("btn-menu-mobile");
  const navPrincipal = document.getElementById("menu-navegacao-principal");
  btnHamburger?.addEventListener("click", () => {
    const aberto = navPrincipal.classList.toggle("open");
    btnHamburger.setAttribute("aria-expanded", String(aberto));
  });

  async function carregarDadosIniciais() {
    try {
      const [resCats, resProds] = await Promise.all([
        PomboAPI.getCategorias(),
        PomboAPI.getProdutos(),
      ]);

      state.categorias = resCats.dados;
      state.todosProdutos = resProds.dados;

      renderizarCategorias(state.categorias);
      renderizarProdutos(state.todosProdutos);
      preencherSelectProdutosTroca(state.todosProdutos);
      PomboCarousel.inicializar(state.todosProdutos);

      await Promise.all([atualizarCarrinhoUI(), carregarTrocasUI(), carregarPedidosUI()]);
      atualizarUsuarioUI();
    } catch (erro) {
      console.error("Erro ao carregar dados iniciais:", erro);
    }
  }

  function renderizarCategorias(categorias) {
    const grid = document.getElementById("grid-categorias");
    if (!grid) return;

    grid.innerHTML = categorias
      .map(
        (cat) => `
        <button type="button" class="category-card" data-abrir-categoria="${cat.slug}">
          <span class="category-card-icon" aria-hidden="true">${cat.icone}</span>
          <span class="category-card-name">${cat.nome}</span>
          <span class="category-card-count">${cat.total_produtos} item(ns) • Filtrar</span>
        </button>
      `
      )
      .join("");

    grid.querySelectorAll("[data-abrir-categoria]").forEach((card) => {
      card.addEventListener("click", () => {
        const slug = card.getAttribute("data-abrir-categoria");
        abrirFiltroProgressivoCategoria(slug);
      });
    });
  }

  function renderizarProdutos(lista) {
    const grid = document.getElementById("grid-produtos");
    const resumo = document.getElementById("resumo-filtro-ativo");
    const btnLimparRapido = document.getElementById("btn-limpar-filtros-rapido");
    if (!grid) return;

    const temFiltro =
      state.filtrosAtivos.categoria ||
      state.filtrosAtivos.condicao ||
      state.filtrosAtivos.preco_max ||
      state.filtrosAtivos.busca ||
      Object.keys(state.filtrosAtivos.atributos).length > 0;

    btnLimparRapido?.classList.toggle("hidden", !temFiltro);
    if (resumo) {
      resumo.textContent = `Exibindo ${lista.length} produto(s) encontrado(s).`;
    }

    if (!lista.length) {
      grid.innerHTML = `
        <div class="trade-item-card" style="grid-column: 1 / -1; text-align:center;">
          <h3>Nenhum produto corresponde aos filtros escolhidos</h3>
          <p>Tente remover algum critério ou explore outras categorias.</p>
          <div>
            <button type="button" class="btn btn-primary" id="btn-reset-empty">Limpar todos os filtros</button>
          </div>
        </div>
      `;
      document.getElementById("btn-reset-empty")?.addEventListener("click", limparTodosFiltros);
      return;
    }

    grid.innerHTML = lista
      .map((p) => {
        const isNovo = p.condicao === "novo";
        const emEstoque = p.estoque > 0;

        return `
        <article class="product-card">
          <div class="product-card-media">
            <div class="product-card-badges">
              <span class="status-pill ${isNovo ? "pill-novo" : "pill-usado"}">
                <span aria-hidden="true">${isNovo ? "★" : "♻"}</span>
                ${isNovo ? "Novo" : "Usado"}
              </span>
              <span class="status-pill ${emEstoque ? "pill-estoque-ok" : "pill-estoque-zero"}">
                <span aria-hidden="true">${emEstoque ? "✓" : "✕"}</span>
                ${emEstoque ? `${p.estoque} disp.` : "Esgotado"}
              </span>
            </div>
            <img src="${p.imagem_url}" alt="${p.nome}">
          </div>

          <div class="product-card-body">
            <span class="product-card-category">${p.categoria_icone} ${p.categoria_nome}</span>
            <h3 class="product-card-title">${p.nome}</h3>
            <p class="product-card-condition-note">${p.estado_detalhe}</p>

            <div class="product-card-pricing">
              <div class="price-main">${formatarMoeda(p.preco)}</div>
              <div class="price-pix-tag">✓ ${formatarMoeda(p.preco_pix)} no Pix (10% OFF)</div>
              <div class="price-installment">ou até 10x de ${formatarMoeda(p.valor_parcela)} sem juros</div>

              <div class="product-card-actions">
                <button type="button" class="btn btn-outline" data-ver-produto="${p.id}">
                  Detalhes
                </button>
                <button
                  type="button"
                  class="btn btn-primary"
                  data-add-carrinho="${p.id}"
                  ${!emEstoque ? "disabled" : ""}
                >
                  ${emEstoque ? "+ Carrinho" : "Indisponível"}
                </button>
              </div>
            </div>
          </div>
        </article>
      `;
      })
      .join("");
  }

  async function aplicarFiltrosAPI() {
    const params = {
      categoria: state.filtrosAtivos.categoria,
      condicao: state.filtrosAtivos.condicao,
      preco_min: state.filtrosAtivos.preco_min,
      preco_max: state.filtrosAtivos.preco_max,
      busca: state.filtrosAtivos.busca,
      atributos: JSON.stringify(state.filtrosAtivos.atributos),
    };
    const res = await PomboAPI.getProdutos(params);
    renderizarProdutos(res.dados);
    const contador = document.getElementById("contador-resultados-filtro");
    if (contador) contador.textContent = String(res.dados.length);
  }

  async function limparTodosFiltros() {
    state.filtrosAtivos = {
      categoria: "",
      condicao: "",
      preco_min: "",
      preco_max: "",
      busca: "",
      atributos: {},
    };
    const inputBusca = document.getElementById("input-busca-global");
    if (inputBusca) inputBusca.value = "";

    document.querySelectorAll(".chip-filter").forEach((c) => {
      c.classList.toggle("active", c.getAttribute("data-quick-condicao") === "");
    });

    await aplicarFiltrosAPI();
    PomboAcessibilidade.anunciar("Todos os filtros foram limpos.");
  }

  document.getElementById("form-busca-global")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    state.filtrosAtivos.busca = document.getElementById("input-busca-global").value.trim();
    await aplicarFiltrosAPI();
    document.getElementById("catalogo")?.scrollIntoView({ behavior: "smooth" });
  });

  document.querySelectorAll(".chip-filter").forEach((chip) => {
    chip.addEventListener("click", async () => {
      document.querySelectorAll(".chip-filter").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.filtrosAtivos.condicao = chip.getAttribute("data-quick-condicao");
      await aplicarFiltrosAPI();
    });
  });

  document.getElementById("btn-limpar-filtros-rapido")?.addEventListener("click", limparTodosFiltros);
  document.getElementById("btn-ver-todos-produtos")?.addEventListener("click", async () => {
    await limparTodosFiltros();
    document.getElementById("catalogo")?.scrollIntoView({ behavior: "smooth" });
  });

  function renderizarPasso1Categorias() {
    const passo1 = document.getElementById("filtro-passo-categorias");
    const passo2 = document.getElementById("filtro-passo-detalhes");
    if (!passo1 || !passo2) return;

    passo2.classList.add("hidden");
    passo1.innerHTML = state.categorias
      .map(
        (cat) => `
        <button
          type="button"
          class="btn-filter-choice ${state.filtrosAtivos.categoria === cat.slug ? "selected" : ""}"
          data-selecionar-cat-filtro="${cat.slug}"
        >
          <span aria-hidden="true">${cat.icone}</span>
          <span>${cat.nome}</span>
        </button>
      `
      )
      .join("");

    passo1.querySelectorAll("[data-selecionar-cat-filtro]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.getAttribute("data-selecionar-cat-filtro");
        abrirFiltroProgressivoCategoria(slug, false);
      });
    });
  }

  async function abrirFiltroProgressivoCategoria(slug, abrirGaveta = true) {
    state.filtrosAtivos.categoria = slug;
    state.filtrosAtivos.atributos = {};

    if (abrirGaveta) {
      renderizarPasso1Categorias();
      abrirModal("gaveta-filtro-simples");
    }

    const resFiltro = await PomboAPI.getFiltrosCategoria(slug);
    const dados = resFiltro.dados;
    const passo2 = document.getElementById("filtro-passo-detalhes");
    const container = document.getElementById("container-filtros-dinamicos");
    const labelPasso2 = document.getElementById("label-passo-2");

    labelPasso2.textContent = `Passo 2 de 2 — Filtrar ${dados.categoria.nome}:`;
    passo2.classList.remove("hidden");

    let html = `
      <div class="filter-group-box">
        <div class="filter-group-title"><span aria-hidden="true"></span> Condição do Produto</div>
        <div class="filter-big-buttons-grid">
          ${dados.condicoes
            .map(
              (c) => `
              <button
                type="button"
                class="btn-filter-choice ${state.filtrosAtivos.condicao === c.valor ? "selected" : ""}"
                data-filtro-cond="${c.valor}"
              >
                <span aria-hidden="true">${c.icone}</span>
                <span>${c.rotulo}</span>
              </button>
            `
            )
            .join("")}
        </div>
      </div>

      <div class="filter-group-box">
        <div class="filter-group-title"><span aria-hidden="true"></span> Faixa de Preço</div>
        <div class="filter-big-buttons-grid">
          ${dados.faixas_preco
            .map(
              (f) => `
              <button
                type="button"
                class="btn-filter-choice"
                data-filtro-preco-min="${f.min}"
                data-filtro-preco-max="${f.max}"
              >
                <span>${f.rotulo}</span>
              </button>
            `
            )
            .join("")}
        </div>
      </div>
    `;

    dados.atributos.forEach((grupo) => {
      html += `
        <div class="filter-group-box">
          <div class="filter-group-title"><span aria-hidden="true">${grupo.icone}</span> ${grupo.titulo}</div>
          <div class="filter-big-buttons-grid">
            ${grupo.opcoes
              .map(
                (op) => `
                <button
                  type="button"
                  class="btn-filter-choice"
                  data-filtro-attr-chave="${grupo.chave}"
                  data-filtro-attr-valor="${op}"
                >
                  <span>${op}</span>
                </button>
              `
              )
              .join("")}
          </div>
        </div>
      `;
    });

    container.innerHTML = html;

    container.querySelectorAll("[data-filtro-cond]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const val = btn.getAttribute("data-filtro-cond");
        state.filtrosAtivos.condicao = state.filtrosAtivos.condicao === val ? "" : val;
        container.querySelectorAll("[data-filtro-cond]").forEach((b) =>
          b.classList.toggle("selected", b.getAttribute("data-filtro-cond") === state.filtrosAtivos.condicao)
        );
        await aplicarFiltrosAPI();
      });
    });

    container.querySelectorAll("[data-filtro-preco-min]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const min = btn.getAttribute("data-filtro-preco-min");
        const max = btn.getAttribute("data-filtro-preco-max");
        const jaSelecionado = btn.classList.contains("selected");
        container.querySelectorAll("[data-filtro-preco-min]").forEach((b) => b.classList.remove("selected"));
        if (jaSelecionado) {
          state.filtrosAtivos.preco_min = "";
          state.filtrosAtivos.preco_max = "";
        } else {
          btn.classList.add("selected");
          state.filtrosAtivos.preco_min = min;
          state.filtrosAtivos.preco_max = max;
        }
        await aplicarFiltrosAPI();
      });
    });

    container.querySelectorAll("[data-filtro-attr-chave]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const chave = btn.getAttribute("data-filtro-attr-chave");
        const valor = btn.getAttribute("data-filtro-attr-valor");
        const jaSelecionado = btn.classList.contains("selected");

        container
          .querySelectorAll(`[data-filtro-attr-chave="${chave}"]`)
          .forEach((b) => b.classList.remove("selected"));

        if (jaSelecionado) {
          delete state.filtrosAtivos.atributos[chave];
        } else {
          btn.classList.add("selected");
          state.filtrosAtivos.atributos[chave] = valor;
        }
        await aplicarFiltrosAPI();
      });
    });

    await aplicarFiltrosAPI();
  }

  document.getElementById("btn-abrir-filtro-simples")?.addEventListener("click", () => {
    renderizarPasso1Categorias();
    abrirModal("gaveta-filtro-simples");
  });

  document.getElementById("btn-voltar-categorias-filtro")?.addEventListener("click", () => {
    document.getElementById("filtro-passo-detalhes")?.classList.add("hidden");
  });

  document.getElementById("btn-limpar-modal-filtro")?.addEventListener("click", async () => {
    await limparTodosFiltros();
    renderizarPasso1Categorias();
  });

  document.getElementById("btn-aplicar-modal-filtro")?.addEventListener("click", () => {
    fecharModal("gaveta-filtro-simples");
    document.getElementById("catalogo")?.scrollIntoView({ behavior: "smooth" });
  });

  async function abrirDetalhesProduto(produtoId) {
    const res = await PomboAPI.getProdutoById(produtoId);
    const p = res.dados;
    const isNovo = p.condicao === "novo";
    const emEstoque = p.estoque > 0;

    const specsHtml = Object.entries(p.especificacoes || {})
      .map(
        ([k, v]) => `
        <li>
          <span>${k.replace("_", " ").toUpperCase()}</span>
          <strong>${v}</strong>
        </li>
      `
      )
      .join("");

    document.getElementById("titulo-modal-produto").textContent = p.nome;
    document.getElementById("conteudo-modal-produto").innerHTML = `
      <div class="product-detail-layout">
        <div>
          <div class="product-detail-image-box">
            <img src="${p.imagem_url}" alt="${p.nome}" style="max-height:240px;">
          </div>
          <ul class="specs-list" aria-label="Especificações técnicas">
            ${specsHtml}
          </ul>
        </div>

        <div>
          <div style="display:flex;gap:8px;margin-bottom:10px;">
            <span class="status-pill ${isNovo ? "pill-novo" : "pill-usado"}">
              ${isNovo ? " Novo Lacrado" : " Usado Revisado"}
            </span>
            <span class="status-pill ${emEstoque ? "pill-estoque-ok" : "pill-estoque-zero"}">
              ${emEstoque ? `✓ Em estoque (${p.estoque} un.)` : "✕ Esgotado"}
            </span>
          </div>

          <p>${p.descricao}</p>
          <p class="section-desc"><strong>Garantia / Estado:</strong> ${p.estado_detalhe}</p>

          <div class="embedded-payment-box">
            <h4><span aria-hidden="true"></span> Formas de Pagamento Disponíveis</h4>
            <div class="payment-methods-list">
              <div class="payment-method-row">
                <span><strong>Pix à vista (10% de desconto)</strong></span>
                <strong style="color:var(--color-primary);">${formatarMoeda(p.preco_pix)}</strong>
              </div>
              <div class="payment-method-row">
                <span><strong>Cartão de Crédito</strong> (até 10x sem juros)</span>
                <strong>10x de ${formatarMoeda(p.valor_parcela)}</strong>
              </div>
              <div class="payment-method-row">
                <span><strong>Boleto Bancário</strong> (compensação 1 dia útil)</span>
                <strong>${formatarMoeda(p.preco)}</strong>
              </div>
            </div>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:16px;">
            <button
              type="button"
              class="btn btn-secondary"
              id="btn-comprar-agora-direto"
              ${!emEstoque ? "disabled" : ""}
            >
               Comprar Agora
            </button>
            <button
              type="button"
              class="btn btn-primary"
              id="btn-add-carrinho-modal"
              ${!emEstoque ? "disabled" : ""}
            >
               Adicionar ao Carrinho
            </button>
          </div>
        </div>
      </div>
    `;

    document.getElementById("btn-add-carrinho-modal")?.addEventListener("click", async () => {
      await adicionarItemCarrinho(p.id);
      fecharModal("modal-produto");
    });

    document.getElementById("btn-comprar-agora-direto")?.addEventListener("click", () => {
      fecharModal("modal-produto");
      abrirCheckoutSandbox(p);
    });

    abrirModal("modal-produto");
  }

  document.body.addEventListener("click", async (e) => {
    const btnVer = e.target.closest("[data-ver-produto]");
    if (btnVer) {
      await abrirDetalhesProduto(Number(btnVer.getAttribute("data-ver-produto")));
      return;
    }

    const btnAdd = e.target.closest("[data-add-carrinho]");
    if (btnAdd) {
      await adicionarItemCarrinho(Number(btnAdd.getAttribute("data-add-carrinho")));
    }
  });

  async function adicionarItemCarrinho(produtoId) {
    try {
      const uid = state.usuarioLogado ? state.usuarioLogado.id : null;
      const res = await PomboAPI.adicionarCarrinho(produtoId, 1, uid);
      await atualizarCarrinhoUI();
      PomboAcessibilidade.anunciar(res.mensagem);
      abrirModal("gaveta-carrinho");
    } catch (erro) {
      alert(erro.message);
    }
  }

  async function atualizarCarrinhoUI() {
    const res = await PomboAPI.getCarrinho();
    const dados = res.dados;

    document.getElementById("badge-carrinho").textContent = String(dados.total_itens);
    const corpo = document.getElementById("conteudo-carrinho");
    const rodape = document.getElementById("rodape-carrinho");

    if (!dados.itens.length) {
      corpo.innerHTML = `<p>Seu carrinho está vazio no momento.</p>`;
      rodape.classList.add("hidden");
      return;
    }

    rodape.classList.remove("hidden");
    document.getElementById("carrinho-subtotal").textContent = formatarMoeda(dados.subtotal);
    document.getElementById("carrinho-total-pix").textContent = formatarMoeda(dados.total_pix);

    corpo.innerHTML = dados.itens
      .map(
        (item) => `
        <div class="cart-row">
          <img src="${item.imagem_url}" alt="${item.nome}">
          <div class="cart-row-info">
            <strong>${item.nome}</strong>
            <div>Qtd: ${item.quantidade} × ${formatarMoeda(item.preco)}</div>
          </div>
          <button
            type="button"
            class="btn btn-outline"
            data-remover-carrinho="${item.id}"
            aria-label="Remover ${item.nome} do carrinho"
          >
            ✕
          </button>
        </div>
      `
      )
      .join("");

    corpo.querySelectorAll("[data-remover-carrinho]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await PomboAPI.removerCarrinho(Number(btn.getAttribute("data-remover-carrinho")));
        await atualizarCarrinhoUI();
      });
    });
  }

  document.getElementById("btn-abrir-carrinho")?.addEventListener("click", async () => {
    await atualizarCarrinhoUI();
    abrirModal("gaveta-carrinho");
  });

  document.getElementById("btn-ir-checkout")?.addEventListener("click", () => {
    fecharModal("gaveta-carrinho");
    abrirCheckoutSandbox(null);
  });

  async function abrirCheckoutSandbox(produtoDireto = null) {
    let subtotal = 0;
    let resumoHtml = "";

    if (produtoDireto) {
      subtotal = Number(produtoDireto.preco);
      resumoHtml = `<li>1× ${produtoDireto.nome} — <strong>${formatarMoeda(subtotal)}</strong></li>`;
    } else {
      const resCart = await PomboAPI.getCarrinho();
      subtotal = resCart.dados.subtotal;
      resumoHtml = resCart.dados.itens
        .map((i) => `<li>${i.quantidade}× ${i.nome} — <strong>${formatarMoeda(i.preco * i.quantidade)}</strong></li>`)
        .join("");
    }

    const totalPix = subtotal * 0.90;
    const nomePadrao = state.usuarioLogado ? state.usuarioLogado.nome : "";
    const emailPadrao = state.usuarioLogado ? state.usuarioLogado.email : "";

    document.getElementById("conteudo-checkout").innerHTML = `
      <div class="status-banner" style="background:var(--color-primary-soft);border-color:var(--color-primary);">
        <span aria-hidden="true"></span> <strong>Checkout Integrado (Mercado Pago Sandbox):</strong>
        Ao confirmar, o pedido será registrado e você será redirecionado ao ambiente oficial de pagamento.
      </div>

      <div class="embedded-payment-box">
        <h4>Resumo do Pedido</h4>
        <ul style="margin:0 0 10px;padding-left:20px;">${resumoHtml}</ul>
        <div>Total Cartão / Boleto: <strong>${formatarMoeda(subtotal)}</strong></div>
        <div style="color:var(--color-primary);">Total no Pix (10% OFF): <strong>${formatarMoeda(totalPix)}</strong></div>
      </div>

      <form id="form-checkout-sandbox" novalidate>
        <div class="form-grid-2">
          <div class="form-group">
            <label for="chk-nome">Nome completo *</label>
            <input type="text" id="chk-nome" required value="${nomePadrao}" placeholder="Nome do comprador">
          </div>
          <div class="form-group">
            <label for="chk-email">E-mail *</label>
            <input type="email" id="chk-email" required value="${emailPadrao}" placeholder="email@exemplo.com">
          </div>
          <div class="form-group">
            <label for="chk-cpf">CPF (11 dígitos) *</label>
            <input type="text" id="chk-cpf" required placeholder="000.000.000-00">
          </div>
          <div class="form-group">
            <label for="chk-pagamento">Forma de pagamento *</label>
            <select id="chk-pagamento">
              <option value="pix">Pix Instantâneo (10% de desconto)</option>
              <option value="cartao">Cartão de Crédito (até 10x sem juros)</option>
              <option value="boleto">Boleto Bancário</option>
            </select>
          </div>
        </div>

        <div class="form-group" id="grupo-parcelas" style="display:none;">
          <label for="chk-parcelas">Número de parcelas</label>
          <select id="chk-parcelas">
            <option value="1">1x de ${formatarMoeda(subtotal)} sem juros</option>
            <option value="3">3x de ${formatarMoeda(subtotal / 3)} sem juros</option>
            <option value="6">6x de ${formatarMoeda(subtotal / 6)} sem juros</option>
            <option value="10">10x de ${formatarMoeda(subtotal / 10)} sem juros</option>
          </select>
        </div>

        <div class="form-group">
          <label for="chk-endereco">Endereço de entrega *</label>
          <input type="text" id="chk-endereco" required placeholder="Rua, número, bairro, cidade - UF">
        </div>

        <div id="erro-checkout" class="status-banner hidden" role="alert"></div>

        <button type="submit" class="btn btn-primary btn-block btn-lg">
          <span aria-hidden="true">✓</span> Confirmar e Ir para Pagamento
        </button>
      </form>
    `;

    const selPag = document.getElementById("chk-pagamento");
    const grpParc = document.getElementById("grupo-parcelas");
    selPag?.addEventListener("change", () => {
      grpParc.style.display = selPag.value === "cartao" ? "flex" : "none";
    });

    document.getElementById("form-checkout-sandbox")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const boxErro = document.getElementById("erro-checkout");
      const btnSubmit = e.target.querySelector('button[type="submit"]');
      boxErro.classList.add("hidden");

      const textoOriginalBtn = btnSubmit.innerHTML;
      btnSubmit.disabled = true;
      btnSubmit.textContent = "Conectando ao Mercado Pago...";

      try {
        const clienteEmail = document.getElementById("chk-email").value;
        const resPedido = await PomboAPI.criarPedido({
          cliente_nome: document.getElementById("chk-nome").value,
          cliente_email: clienteEmail,
          cliente_cpf: document.getElementById("chk-cpf").value,
          endereco_entrega: document.getElementById("chk-endereco").value,
          forma_pagamento: selPag.value,
          parcelas: Number(document.getElementById("chk-parcelas").value || 1),
          usuario_id: state.usuarioLogado ? state.usuarioLogado.id : null,
          produto_direto_id: produtoDireto ? produtoDireto.id : null,
        });

        const ped = resPedido.dados;
        let avisoGateway = "";

        // Gera preferência no Mercado Pago Checkout Pro e redireciona
        try {
          const payloadPagamento = {
            codigo_pedido: ped.codigo_pedido,
            cliente_email: clienteEmail,
            total: ped.total,
          };

          const resPag = PomboAPI.criarPreferenciaPagamento
            ? await PomboAPI.criarPreferenciaPagamento(payloadPagamento)
            : await fetch("/api/pagamento/preferencia", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payloadPagamento),
              }).then((r) => r.json());

          if (resPag.sucesso && resPag.dados?.checkout_url) {
            window.location.href = resPag.dados.checkout_url;
            return;
          }
          avisoGateway = resPag.mensagem || "Não foi possível obter o link externo.";
        } catch (errGateway) {
          console.warn("Gateway externo indisponível, exibindo recibo local:", errGateway);
          avisoGateway = errGateway.message || "Falha de comunicação com o Mercado Pago.";
        }

        // Fallback seguro: exibe comprovante local caso o gateway externo não responda
        document.getElementById("conteudo-checkout").innerHTML = `
          <div style="text-align:center;padding:24px 12px;">
            <div style="font-size:3rem;" aria-hidden="true">✅</div>
            <h3>Pedido Confirmado com Sucesso!</h3>
            <p>Código do pedido: <strong>${ped.codigo_pedido}</strong></p>
            <p>Forma de pagamento: <strong>${ped.forma_pagamento.toUpperCase()}</strong> • Total: <strong>${formatarMoeda(ped.total)}</strong></p>
            ${avisoGateway ? `<p class="section-desc" style="margin-top:8px;">(Aviso do gateway: ${avisoGateway})</p>` : ""}
            <button type="button" class="btn btn-primary" data-close-modal="modal-checkout">
              Concluir e Voltar à Loja
            </button>
          </div>
        `;
        document
          .querySelector('#conteudo-checkout [data-close-modal="modal-checkout"]')
          ?.addEventListener("click", () => fecharModal("modal-checkout"));

        await Promise.all([atualizarCarrinhoUI(), carregarPedidosUI(), aplicarFiltrosAPI()]);
      } catch (err) {
        boxErro.textContent = `✕ ${err.message}`;
        boxErro.classList.remove("hidden");
        btnSubmit.disabled = false;
        btnSubmit.innerHTML = textoOriginalBtn;
      }
    });

    abrirModal("modal-checkout");
  }

  async function carregarPedidosUI() {
    const res = await PomboAPI.getPedidos();
    const lista = document.getElementById("lista-pedidos");
    if (!lista) return;

    if (!res.dados.length) {
      lista.innerHTML = `<p class="section-desc">Nenhum pedido realizado nesta sessão ainda.</p>`;
      return;
    }

    lista.innerHTML = res.dados
      .map(
        (ped) => `
        <article class="order-item-card">
          <div class="trade-item-header">
            <strong>Pedido ${ped.codigo_pedido}</strong>
            <span class="trade-status-badge status-aceita">✓ Confirmado (${ped.forma_pagamento.toUpperCase()})</span>
          </div>
          <div>Destinatário: ${ped.cliente_nome} • Entrega: ${ped.endereco_entrega}</div>
          <div>Total: <strong>${formatarMoeda(ped.total)}</strong></div>
        </article>
      `
      )
      .join("");
  }

  function preencherSelectProdutosTroca(produtos) {
    const select = document.getElementById("troca-produto-desejado");
    if (!select) return;
    select.innerHTML =
      `<option value="">Escolha o produto da loja desejado...</option>` +
      produtos
        .map(
          (p) =>
            `<option value="${p.id}">${p.nome} (${p.condicao.toUpperCase()} — ${formatarMoeda(p.preco)})</option>`
        )
        .join("");
  }

  document.getElementById("btn-focar-form-troca")?.addEventListener("click", () => {
    document.getElementById("troca-nome-solicitante")?.focus();
  });

  let fotoBase64Atual = "";
  document.getElementById("troca-foto")?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    const preview = document.getElementById("troca-foto-preview");
    if (!file || !preview) return;

    const reader = new FileReader();
    reader.onload = () => {
      fotoBase64Atual = String(reader.result || "");
      preview.innerHTML = `<img src="${fotoBase64Atual}" alt="Pré-visualização do equipamento enviado para troca">`;
      preview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  });

  document.getElementById("form-solicitar-troca")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const feedback = document.getElementById("feedback-form-troca");
    feedback.classList.add("hidden");

    try {
      const res = await PomboAPI.criarTroca({
        solicitante_nome: document.getElementById("troca-nome-solicitante").value,
        solicitante_contato: document.getElementById("troca-contato").value,
        item_ofertado_nome: document.getElementById("troca-item-nome").value,
        item_ofertado_categoria: document.getElementById("troca-item-categoria").value,
        item_ofertado_estado: document.getElementById("troca-item-estado").value,
        item_ofertado_descricao: document.getElementById("troca-descricao").value,
        item_ofertado_foto: fotoBase64Atual,
        produto_desejado_id: Number(document.getElementById("troca-produto-desejado").value),
        usuario_id: state.usuarioLogado ? state.usuarioLogado.id : null,
      });

      feedback.textContent = `✓ ${res.mensagem} (Protocolo: ${res.dados.codigo_troca})`;
      feedback.classList.remove("hidden");
      e.target.reset();
      fotoBase64Atual = "";
      document.getElementById("troca-foto-preview")?.classList.add("hidden");
      await carregarTrocasUI();
    } catch (err) {
      feedback.textContent = `✕ ${err.message}`;
      feedback.classList.remove("hidden");
    }
  });

  async function carregarTrocasUI() {
    const modoParam = state.modoTrocas === "admin" ? "admin" : "";
    const res = await PomboAPI.getTrocas(modoParam);
    const container = document.getElementById("lista-trocas");
    if (!container) return;

    const mapaStatus = {
      pendente: { icone: "", texto: "Pendente de Análise" },
      em_analise: { icone: "", texto: "Em Análise Técnica" },
      aceita: { icone: "", texto: "Troca Aceita" },
      recusada: { icone: "", texto: "Troca Recusada" },
    };

    container.innerHTML = res.dados
      .map((t) => {
        const st = mapaStatus[t.status] || mapaStatus.pendente;
        const controlesAdmin =
          state.modoTrocas === "admin"
            ? `
            <div class="admin-trade-actions">
              <button type="button" class="btn btn-outline" data-patch-troca="${t.id}" data-status="em_analise">
                 Colocar em Análise
              </button>
              <button type="button" class="btn btn-primary" data-patch-troca="${t.id}" data-status="aceita">
                 Aprovar Troca
              </button>
              <button type="button" class="btn btn-secondary" data-patch-troca="${t.id}" data-status="recusada">
                 Recusar Troca
              </button>
            </div>
          `
            : "";

        return `
          <article class="trade-item-card">
            <div class="trade-item-header">
              <strong>Protocolo ${t.codigo_troca} • Solicitante: ${t.solicitante_nome}</strong>
              <span class="trade-status-badge status-${t.status}">
                <span aria-hidden="true">${st.icone}</span> ${st.texto}
              </span>
            </div>
            <div>
              <strong>Item oferecido:</strong> ${t.item_ofertado_nome} (${t.item_ofertado_estado})
            </div>
            <div>
              <strong>Produto desejado na loja:</strong> ${t.produto_desejado_nome} (${formatarMoeda(t.produto_desejado_preco)})
            </div>
            <p class="section-desc">${t.item_ofertado_descricao}</p>
            <div class="status-banner" style="margin-bottom:0;">
              <strong>Parecer da Loja:</strong> ${t.observacao_loja}
            </div>
            ${controlesAdmin}
          </article>
        `;
      })
      .join("");

    container.querySelectorAll("[data-patch-troca]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-patch-troca"));
        const novoStatus = btn.getAttribute("data-status");
        await PomboAPI.atualizarStatusTroca(id, novoStatus);
        await carregarTrocasUI();
      });
    });
  }

  document.getElementById("btn-ver-minhas-trocas")?.addEventListener("click", async () => {
    state.modoTrocas = "cliente";
    await carregarTrocasUI();
  });

  document.getElementById("btn-ver-admin-trocas")?.addEventListener("click", async () => {
    state.modoTrocas = "admin";
    await carregarTrocasUI();
  });

  document.getElementById("btn-abrir-acessibilidade")?.addEventListener("click", () => {
    abrirModal("painel-acessibilidade");
  });

  function atualizarUsuarioUI() {
    const label = document.getElementById("label-usuario-header");
    if (label) {
      label.textContent = state.usuarioLogado ? state.usuarioLogado.nome.split(" ")[0] : "Entrar";
    }
  }

  document.getElementById("btn-abrir-conta")?.addEventListener("click", () => {
    const corpo = document.getElementById("conteudo-modal-conta");
    if (state.usuarioLogado) {
      corpo.innerHTML = `
        <p>Conectado como <strong>${state.usuarioLogado.nome}</strong> (${state.usuarioLogado.email}).</p>
        <button type="button" id="btn-logout" class="btn btn-outline btn-block">Sair da Conta</button>
      `;
      document.getElementById("btn-logout")?.addEventListener("click", () => {
        state.usuarioLogado = null;
        localStorage.removeItem("pombo_usuario");
        atualizarUsuarioUI();
        fecharModal("modal-conta");
      });
    } else {
      corpo.innerHTML = `
        <form id="form-login-conta" novalidate>
          <h3>Entrar na Conta</h3>
          <div class="form-group">
            <label for="login-email">E-mail</label>
            <input type="email" id="login-email" value="cliente@pombotech.com.br" required>
          </div>
          <div class="form-group">
            <label for="login-senha">Senha</label>
            <input type="password" id="login-senha" value="123456" required>
          </div>
          <div id="msg-auth" class="status-banner hidden" role="alert"></div>
          <button type="submit" class="btn btn-primary btn-block">Entrar</button>
        </form>
        <hr style="margin:20px 0;">
        <form id="form-registro-conta" novalidate>
          <h3>Criar Nova Conta</h3>
          <div class="form-group">
            <label for="reg-nome">Nome completo</label>
            <input type="text" id="reg-nome" required>
          </div>
          <div class="form-group">
            <label for="reg-email">E-mail</label>
            <input type="email" id="reg-email" required>
          </div>
          <div class="form-group">
            <label for="reg-senha">Senha (mín. 6 caracteres)</label>
            <input type="password" id="reg-senha" required>
          </div>
          <button type="submit" class="btn btn-secondary btn-block">Cadastrar</button>
        </form>
      `;

      document.getElementById("form-login-conta")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const msg = document.getElementById("msg-auth");
        try {
          const res = await PomboAPI.login({
            email: document.getElementById("login-email").value,
            senha: document.getElementById("login-senha").value,
          });
          state.usuarioLogado = res.dados;
          localStorage.setItem("pombo_usuario", JSON.stringify(res.dados));
          atualizarUsuarioUI();
          fecharModal("modal-conta");
        } catch (err) {
          msg.textContent = `✕ ${err.message}`;
          msg.classList.remove("hidden");
        }
      });

      document.getElementById("form-registro-conta")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const msg = document.getElementById("msg-auth");
        try {
          const res = await PomboAPI.registrar({
            nome: document.getElementById("reg-nome").value,
            email: document.getElementById("reg-email").value,
            senha: document.getElementById("reg-senha").value,
          });
          state.usuarioLogado = res.dados;
          localStorage.setItem("pombo_usuario", JSON.stringify(res.dados));
          atualizarUsuarioUI();
          fecharModal("modal-conta");
        } catch (err) {
          msg.textContent = `✕ ${err.message}`;
          msg.classList.remove("hidden");
        }
      });
    }

    abrirModal("modal-conta");
  });

  await carregarDadosIniciais();
});