# Arquitetura

## Visão geral

Monólito modular em **Django 5 + Django REST Framework**, usando PostgreSQL em produção e SQLite em desenvolvimento. O ERP **SisPrinter** continua sendo a fonte oficial de produtos, preço padrão, estoque físico e vendas. O Django é dono de tudo o que é da loja virtual: fotos, descrições, categorias, promoções, pedidos online, aluguel e o agente de IA.

```mermaid
flowchart TD
    ERP[SisPrinter ERP] --> SRC[API oficial / Firebird / CSV / Mock]
    SRC --> ADP[Adapter Python]
    ADP --> SYNC[Schemas Pydantic + serviços de sincronização]
    CON[Conector local] -- lotes HTTPS --> ING[API de ingestão]
    ING --> SYNC
    SYNC --> PG[(PostgreSQL)]
    CEL[Celery beat/worker] --> SYNC
    PG <--> DJ[Django]
    DJ --> SHOP[Loja virtual]
    DJ --> PANEL[Painel administrativo]
    DJ --> AG[Agente IA]
    AG -- só propostas --> PANEL
```

## Módulos (`apps/`)

| App | Responsabilidade | Principais arquivos |
| --- | --- | --- |
| `core` | Base abstrata (`TimeStamped`) e campos de dinheiro e quantidade em `Decimal` | `models.py` |
| `catalog` | `Product`, `Category`, `RentalPlan`, `RentalLead` | `models.py`, `admin.py` |
| `inventory` | `Location`, `InventorySnapshot`, `StockReservation` e cálculo de disponibilidade | `services.py` |
| `sales` | `Sale`, `SaleItem` importados do ERP | `models.py` |
| `orders` | `Order`, `OrderItem`, checkout com reserva, confirmação, cancelamento e expiração | `services.py`, `tasks.py` |
| `integrations` | Execuções, checkpoints, lotes, mapeamento externo e o pacote `sisprinter/` | `sisprinter/*`, `api/*`, `health.py`, `tasks.py` |
| `dashboard` | Painel (views e templates), indicadores e API administrativa | `views.py`, `services.py`, `api.py` |
| `agents` | Agente de IA (ver [AGENTE.md](AGENTE.md)) | `orquestrador.py`, `ferramentas/`, `provedores/` |
| `storefront` | Loja virtual, carrinho em sessão, filtros de template e ícones | `views.py`, `cart.py`, `templatetags/shop.py` |

## Quem é dono de cada dado

| Dado | Dono | Observação |
| --- | --- | --- |
| SKU, nome, EAN, unidade, marca, preço ERP, custo, ativo | SisPrinter | `Product.ERP_OWNED_FIELDS`; somente leitura no admin |
| Categoria, fotos, descrições, SEO, destaque, publicado, `web_price` | Django | A sincronização nunca altera |
| Estoque físico por local | SisPrinter | `InventorySnapshot` com `source_as_of` |
| Reservas de pedidos online | Django | `StockReservation` |
| Vendas e cancelamentos | SisPrinter | `Sale` (único por origem + empresa + ID externo) |
| Pedidos online, aluguel, agente | Django | — |

## Modelos

```mermaid
erDiagram
    Category ||--o{ Product : agrupa
    Product ||--|| ExternalProductMapping : "id externo"
    Product ||--o{ InventorySnapshot : "estoque por local"
    Location ||--o{ InventorySnapshot : ""
    Order ||--o{ OrderItem : ""
    Order ||--o{ StockReservation : reserva
    Order |o--o| Sale : "conciliação"
    Sale ||--o{ SaleItem : ""
    RentalPlan ||--o{ RentalLead : interessados
    IntegrationRun ||--o{ IntegrationBatch : ""
    SessaoAgente ||--o{ PropostaAgente : ""
    SessaoAgente ||--o{ ChamadaFerramenta : auditoria
```

Regras gerais:
- Valores e quantidades usam sempre `Decimal`, nunca `float`.
- Datas sempre com fuso horário (`America/Sao_Paulo`).
- SKU e EAN **não** são considerados únicos. A identidade de um produto é o ID externo, por origem e empresa.

## Fluxos principais

### Sincronização (leitura)
1. O adapter lê os dados (`get_products`, `get_inventory` ou `get_sales`).
2. Cada registro é validado por um schema Pydantic. Registros inválidos são rejeitados e anotados no `IntegrationRun`, sem expor dados pessoais.
3. A gravação é feita por *upsert* idempotente, em transações curtas.
4. O checkpoint só avança se nada foi rejeitado.
5. Um lock impede que a mesma entidade sincronize duas vezes ao mesmo tempo (status `skipped`).

### Pedido online (sem escrita no ERP)
```mermaid
sequenceDiagram
    Cliente->>Loja: Finaliza o carrinho
    Loja->>Loja: Valida disponibilidade (snapshot fresco − reservas) e reserva
    Loja-->>Cliente: Pedido "Aguardando confirmação" + link de acompanhamento
    Funcionário->>SisPrinter: Confere estoque e registra a venda
    Funcionário->>Painel: Confirma informando o nº da venda (ou aceita a proposta do agente)
    SisPrinter-->>Django: Próxima sincronização traz a venda
    Django->>Django: Liga venda↔pedido, baixa a reserva, status "Conciliado"
```

### Disponibilidade online
`disponível = Σ físico (locais que vendem online) − reservas ativas − margem de segurança`

Cada produto fica em um destes estados:
- `in` (em estoque)
- `low` (últimas unidades)
- `out` (esgotado)
- `stale` (snapshot mais velho que `SISPRINTER_STOCK_MAX_AGE_SECONDS`)
- `unknown` (sem snapshot)

A compra só é permitida em `in` e `low`.

## Decisões

| Decisão | Motivo |
| --- | --- |
| Monólito modular (sem FastAPI no MVP) | Uma equipe, um deploy. A integração é um pacote isolado que pode virar serviço depois |
| Templates Django + CSS próprio (sem SPA) | Menos peças, SEO bom na loja, funciona sem JS. Interações vêm por melhoria progressiva |
| Adapter Pattern | Trocar mock, API, Firebird ou CSV sem tocar loja, painel ou agente |
| Agente "propõe, não grava" | Ações sensíveis (confirmar pedido, sincronizar) sempre passam por uma pessoa |
| SDK da Anthropic direto, sem LangChain | O laço de *tool use* tem cerca de 40 linhas e o estado já vive no Django (mesma decisão do MidiaComercial) |
| Escrita no ERP desligada | Depende de interface homologada pelo fornecedor |
