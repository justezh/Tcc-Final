/**
 * Módulo de comunicação com a API REST da Pombo Tech.
 * Gerencia identificador de sessão local e chamadas fetch() padronizadas.
 */
const PomboAPI = (() => {
  const BASE_URL = "/api";

  function obterSessionId() {
    let sid = localStorage.getItem("pombo_session_id");
    if (!sid) {
      sid = "sess_" + Math.random().toString(36).substring(2, 12) + "_" + Date.now();
      localStorage.setItem("pombo_session_id", sid);
    }
    return sid;
  }

  async function request(endpoint, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      "X-Session-ID": obterSessionId(),
      ...(options.headers || {}),
    };

    const response = await fetch(`${BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    const json = await response.json();
    if (!response.ok || !json.sucesso) {
      throw new Error(json.mensagem || "Erro ao comunicar com o servidor.");
    }
    return json;
  }

  return {
    getCategorias: () => request("/categorias"),
    getFiltrosCategoria: (slug) => request(`/filtros/${encodeURIComponent(slug)}`),
    getProdutos: (params = {}) => {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && String(v).trim() !== "") {
          qs.append(k, v);
        }
      });
      const queryStr = qs.toString();
      return request(`/produtos${queryStr ? "?" + queryStr : ""}`);
    },
    getProdutoById: (id) => request(`/produtos/${id}`),
    getCarrinho: () => request("/carrinho"),
    adicionarCarrinho: (produtoId, quantidade = 1, usuarioId = null) =>
      request("/carrinho", {
        method: "POST",
        body: JSON.stringify({ produto_id: produtoId, quantidade, usuario_id: usuarioId }),
      }),
    removerCarrinho: (itemId) =>
      request(`/carrinho/${itemId}`, { method: "DELETE" }),
    criarPedido: (payload) =>
      request("/pedidos", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    criarPreferenciaPagamento: (payload) =>
      request("/pagamento/preferencia", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    getPedidos: () => request("/pedidos"),
    criarTroca: (payload) =>
      request("/trocas", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    getTrocas: (modo = "") =>
      request(`/trocas${modo ? "?modo=" + encodeURIComponent(modo) : ""}`),
    atualizarStatusTroca: (trocaId, status, observacao_loja = "") =>
      request(`/trocas/${trocaId}`, {
        method: "PATCH",
        body: JSON.stringify({ status, observacao_loja }),
      }),
    registrar: (payload) =>
      request("/auth/registro", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    login: (payload) =>
      request("/auth/login", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  };
})();