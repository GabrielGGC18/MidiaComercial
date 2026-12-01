# Design system

**Conceito: "tinta sobre papel".** Base clara e limpa (papel), tipografia forte (tinta) e as cores **CMYK** como acentos de identidade. Tudo está em `static/css/app.css`, organizado em tokens e componentes, sem framework.

## Tokens
| Grupo | Tokens |
| --- | --- |
| Tinta (texto e fundos escuros) | `--ink-950` `#0a1024` … `--ink-300` |
| Superfícies | `--paper` `#f5f6fa`, `--surface` `#fff`, `--line`, `--line-strong` |
| Marca | `--brand` `#2457f5` (ação primária), `--brand-50` |
| CMYK | `--cyan` `#00b3d6`, `--magenta` `#e5157a`, `--yellow` `#ffc61a`, `--key` `#111a35` |
| Estados | `--ok`, `--warn`, `--bad` (+ fundos `-50`) |
| Forma | raios `8 / 14 / 22px`; sombras `--shadow-s / --shadow / --shadow-l` |
| Tipografia | Inter (texto) e Manrope 700/800 (títulos), via Google Fonts com *fallback* do sistema |

## Componentes
- **Botões:** `.btn`, `-primary`, `-dark`, `-ghost`, `-danger` e `-sm`/`-lg`/`-block`.
- **Superfícies:** `.card`, `.card-head`, `.card-pad`.
- **Selos:** `.badge` com variantes de estado (`b-in`, `b-low`, `b-out`, `b-stale`, `b-pending`, `b-success`…).
- **Navegação e listas:** `.chip` (filtros), `.table`, `.pager`, `.empty`, `.alert`, toasts.
- **Loja:** `.pcard` (produto), `.cat`, `.perk`, `.promo`, `.plan`, `.steps`, `.qty`.
- **Apresentação:** `.intro-title`, `.path` (cartões Linha de produtos / Aluguel), `.path-thumbs`, `.path-plans`.
- **Painel:** `.side`, `.kpi`, `.chart` (SVG gerado no servidor), `.list-item`, `.health` / `.pulse`, `.mock-banner`.
- **Agente:** `.agent`, `.msg`, `.bubble`, `.proposal`, `.suggest`, `.typing`, `.agent-fab`.
- **Ícones:** SVG inline via `{% icon "nome" tamanho %}` (`templatetags/shop.py`).

## Movimento
- `[data-reveal]`: entra ao rolar (IntersectionObserver, com *stagger* por índice).
- `[data-tilt]`: inclinação 3D suave nos cartões da apresentação.
- Gradiente animado no título, folhas flutuantes no herói, `pulse` de saúde da integração e indicador de digitação do agente.
- Tudo respeita `prefers-reduced-motion`.

## Responsividade
- Breakpoints em 1080px, 860px e 520px.
- Abaixo de 860px:
  - o menu lateral do painel vira gaveta (botão ☰);
  - os grids viram uma coluna;
  - a busca ocupa a linha inteira.

## Acessibilidade
- Link "pular para o conteúdo" e foco visível (`:focus-visible`).
- `aria-label` nos botões só com ícone e `aria-live` no chat.
- O contraste dos estados segue a combinação texto escuro sobre fundo `-50`.
- Tudo funciona sem JavaScript: carrinho, filtros e propostas são formulários comuns.

## Referência visual pendente
O template de referência enviado (`wp.alithemes.com/react/sarsa/landing`) **não pôde ser aberto**, porque o domínio está bloqueado na rede deste ambiente. Quando houver prints ou a lista de seções desejadas, os padrões de layout serão adaptados aos tokens acima. A ideia é se inspirar na estrutura, não copiar código, imagens ou marca de um tema comercial.
