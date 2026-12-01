# Loja virtual e painel

## Loja (`apps/storefront`)
| Rota | Tela | Destaques |
| --- | --- | --- |
| `/` | **Apresentação** (esboço do cliente) | Título "Shopping das Impressoras" animado e dois cartões interativos, **Linha de produtos** e **Aluguel**, alimentados pelo backend (contagem, miniaturas, planos, "a partir de"). Depois: categorias, destaques, chamada de assistência, ofertas e benefícios |
| `/produtos/`, `/categoria/<slug>/` | Catálogo | Busca, filtro por categoria, marca e disponibilidade, ordenação e paginação |
| `/produto/<slug>/` | Produto | Preço ERP × oferta do site, selo de estoque com "conferido há X", quantidade e relacionados |
| `/aluguel/`, `/aluguel/<plano>/` | Aluguel | Planos (`RentalPlan`) e formulário de proposta (`RentalLead`) com consentimento LGPD |
| `/carrinho/` | Carrinho | Carrinho em sessão; o preço é sempre recalculado no servidor |
| `/finalizar/` | Checkout | Dados do cliente, retirada ou entrega e aceite de que a loja confirma o pedido |
| `/pedido/<token>/` | Acompanhamento | Linha do tempo Recebido → Confirmado → Separado → Entregue (link com token secreto) |

## Painel (`/painel/`, apenas equipe)
| Tela | Permissão | Conteúdo |
| --- | --- | --- |
| Visão geral | staff | KPIs com variação, gráfico diário, mais vendidos, pendentes, estoque baixo e integração |
| Assistente IA | papel ≥ atendente | Chat, passos executados e cartões de proposta (ver [AGENTE.md](AGENTE.md)) |
| Pedidos online | `orders.view_order` / `change_order` | Filtros, detalhe com disponibilidade atual, confirmar com nº do ERP, cancelar, marcar enviado |
| Aluguel · propostas | `catalog.view_rentallead` | Interessados e mudança de situação |
| Estoque | `inventory.view_inventorysnapshot` | Físico, reservado e disponível, com filtro por estado |
| Vendas | `sales.view_sale` | KPIs, filtros por status e canal, exportação CSV/XLSX |
| Produtos da loja | `catalog.view_product` / `change_product` | Edita só os campos da loja; os dados do ERP aparecem como leitura (custo só para quem edita) |
| Integração SisPrinter | `integrations.view_integrationrun` / `add_…` | Saúde, idade por entidade, sincronização manual e histórico |
| Admin avançado | superusuário | `/django-admin/` (planos de aluguel, categorias, auditoria do agente) |

### Grupos criados pelo `seed_demo`
- **Atendimento:** pedidos, estoque, produtos (ver), integração (ver) e aluguel. No agente, papel `atendente`.
- **Gerência:** tudo de catálogo, estoque, vendas, pedidos, integração e agente. No agente, papel `gerente`.

## Regras de negócio
- O pedido nasce **pendente** e reserva o estoque por `STORE_RESERVATION_MINUTES`. A reserva expira sozinha se o pedido não for confirmado.
- Ao confirmar, a reserva é estendida por 24h, até a sincronização trazer a venda do ERP.
- Pedido conciliado ou enviado só pode ser cancelado no ERP.
- Produtos com estoque `stale` ou `unknown` mostram "Consultar disponibilidade" e não podem ser comprados.
- Serviços (unidade `SV`) não controlam estoque.
