# POMBO TECH — E-commerce de Periféricos e Hardware com Escambo e Acessibilidade para Daltonismo

Projeto desenvolvido como **Trabalho de Conclusão de Curso (TCC)** demonstrando a construção de uma plataforma de comércio eletrônico moderna, minimalista e inclusiva, voltada à compra, venda e **troca (escambo)** de periféricos e peças de computador novos e usados.

---

## 1. Como Executar Localmente (Passo a Passo)

### Pré-requisitos
- **Python 3.10+** instalado no sistema.
- Navegador web moderno (Chrome, Firefox, Edge ou Safari).

### Passo 1: Acessar a pasta do projeto e criar o ambiente virtual (`venv`)
No terminal, dentro da pasta raiz `pombo-tech/`:

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Passo 2: Instalar as dependências
```bash
pip install -r requirements.txt
```

### Passo 3: Criar e popular o banco de dados SQLite
```bash
python database/seed.py
```
> Esse comando cria o arquivo `database/pombo_tech.db`, aplica o `schema.sql` e insere 10 produtos genéricos (novos e usados), categorias e usuários de teste.

### Passo 4: Iniciar o servidor back-end e front-end
```bash
python backend/app.py
```
Abra o navegador e acesse: **`http://127.0.0.1:5000`**

### Credenciais de Demonstração (já cadastradas no seed)
- **Cliente de teste:** `cliente@pombotech.com.br` / senha: `123456`
- **Administrador (painel de aprovação de trocas):** `admin@pombotech.com.br` / senha: `admin123`

---

## 2. Arquitetura e Decisões Técnicas

### Stack Utilizada
- **Back-end:** Python com **Flask** e **Flask-CORS**, estruturado como API RESTful retornando JSON padronizado e códigos HTTP semânticos (`200`, `201`, `400`, `401`, `404`, `409`).
- **Banco de Dados:** **SQLite3** nativo do Python, utilizando consultas 100% parametrizadas (`?`) para prevenir *SQL Injection* e integridade referencial ativada (`PRAGMA foreign_keys = ON`).
- **Front-end:** **HTML5 semântico**, **CSS3 puro** (com variáveis CSS em `:root`, Mobile-First, Grid e Flexbox) e **JavaScript Vanilla (ES6+)** comunicando-se com o back-end via `fetch()`.

### Troca Fácil da Logo
Os arquivos da marca estão em `static/img/logo.svg`, `static/img/logo-compact.svg` e `static/img/logo-gray.svg`. Caso deseje substituir pelo arquivo `.png` original, basta salvar em `static/img/logo.png` e atualizar o atributo `src` das tags `<img>` em `frontend/index.html` e `frontend/js/accessibility.js`.

---

## 3. Decisões de UX e Acessibilidade (Base Teórica para o TCC)

### 3.1. Acessibilidade Cromática (WCAG 2.1 AA/AAA)
1. **Redundância Semântica (Não dependência de cor):** Nenhuma informação crítica (disponibilidade em estoque, condição novo/usado, status de troca ou erro de formulário) depende apenas de cor. Todos os estados combinam **cor + ícone vetorial/simbólico + rótulo textual explícito + estilo de borda** (sólida, tracejada ou dupla).
2. **Contraste Verificado:**
   - Roxo da marca (`#6410C9`) com texto branco (`#FFFFFF`): razão de contraste **8.53:1** (nível **WCAG AAA**).
   - Amarelo de destaque (`#EBC800`) com texto escuro (`#111111`): razão de contraste **11.5:1** (nível **WCAG AAA**).
   - Cabeçalho escuro (`#111111`) garantindo leitura nítida da palavra *"Tech"* em branco na logotipo.
3. **Perfis para Daltonismo e Acromatopsia:**
   - **Padrão:** Identidade original roxo (`#6410C9`) e amarelo (`#EBC800`).
   - **Protanopia / Deuteranopia (cegueira ao vermelho/verde):** Substitui pares problemáticos por azul cobalto profundo (`#0052CC`) e âmbar dourado (`#C98A00`), altamente distinguíveis no espectro de cones M/L ausentes.
   - **Tritanopia (cegueira ao azul/amarelo):** Substitui conflitos azul-amarelo por magenta escuro (`#A80054`) e ciano petróleo (`#006678`).
   - **Escala de Cinza (Acromatopsia):** Converte toda a interface para luminâncias puras de alto contraste e troca automaticamente a logo pela versão monocromática (`logo-gray.svg`).
   - **Alto Contraste:** Fundo preto puro (`#000000`), texto branco (`#FFFFFF`) e focos em amarelo vivo (`#FFE600`).

### 3.2. Filtro Progressivo para Baixa Visão e Carga Cognitiva Reduzida
Em vez de exibir barras laterais congestionadas com dezenas de caixas de seleção minúsculas, o cliente escolhe primeiro a **categoria desejada** e abre uma gaveta limpa contendo **apenas os filtros pertinentes àquele componente** (ex.: headset exibe *Tipo de Conexão* e *Microfone*; Placa de Vídeo exibe *VRAM*), em botões grandes (`>= 48px` de altura) com contador de resultados em tempo real.
