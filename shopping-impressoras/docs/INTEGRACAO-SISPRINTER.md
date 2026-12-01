# Integração SisPrinter

> Estado atual: **modo demonstração** (`SISPRINTER_ADAPTER=mock`). Leitura apenas. A escrita fica desligada até a homologação. O planejamento completo está em [PLANEJAMENTO-INTEGRACAO-SISPRINTER.md](PLANEJAMENTO-INTEGRACAO-SISPRINTER.md).

## Pacote `apps/integrations/sisprinter/`

| Arquivo | Papel |
| --- | --- |
| `interface.py` | `ERPAdapter` (leitura) e `ERPWriter` (futuro) |
| `schemas.py` | `ExternalProduct`, `ExternalInventory`, `ExternalSale(Item)`: validação estrita, `Decimal`, datas com fuso |
| `mapper.py` | Schema → campos que o ERP é dono (`Product.ERP_OWNED_FIELDS`) |
| `exceptions.py` | `AdapterUnavailable` (gera retry), `AdapterNotConfigured`, `WriteDisabled` |
| `adapters/mock.py` | 22 produtos fictícios, 2 locais, cerca de 90 dias de vendas, cenários de "última unidade" e "esgotado" |
| `adapters/api.py` | HTTPX com Bearer, paginação e retries. **Os endpoints são placeholders a confirmar** |
| `adapters/firebird.py` | `firebird-driver`, transação **READ ONLY**, consultas em `queries/*.sql` e descoberta de tabelas |
| `adapters/csv.py` | `produtos.csv` / `estoque.csv` (UTF-8, `;`) |
| `services/runner.py` | Lock por entidade, `IntegrationRun`, contagens e rejeições |
| `services/sync_*.py` | *Upserts* idempotentes de produtos, estoque e vendas |
| `services/reconciliation.py` | Liga venda ↔ pedido online e baixa as reservas |

## Garantias
- **Idempotência:** o produto é identificado por `(origem, empresa, id_externo)`, a venda por `(origem, empresa, id_externo)` e o lote por `batch_id` + `checksum`. Reenviar o mesmo lote devolve `duplicate: true`; reusar o `batch_id` com outro conteúdo dá `409`.
- **Campos da loja nunca são sobrescritos** pela sincronização.
- **Estoque:** um dado mais antigo que o snapshot atual é ignorado. Produto ausente numa leitura **não** é zerado.
- **Vendas:** janela de sobreposição de 2h. Uma venda cancelada no ERP atualiza o status sem apagar o histórico. O checkpoint só avança se nada foi rejeitado.
- **Falhas:** o `IntegrationRun` fica `failed` com o erro resumido. As tarefas Celery usam backoff exponencial com jitter (5 tentativas).

## Frequências (Celery beat — `config/celery.py`)
| Tarefa | Intervalo |
| --- | --- |
| `integrations.sync_inventory` | 2 min |
| `integrations.sync_sales` | 5 min |
| `integrations.sync_products` | 10 min |
| `orders.expire_reservations` | 1 min |

## Conector local (ERP dentro da empresa, Django na nuvem)
```
POST /api/v1/integrations/sisprinter/batches/
Authorization: Connector <SISPRINTER_CONNECTOR_TOKEN>
{"batch_id": "inv-2026-12-01T10:00", "entity": "inventory", "items": [ ... ExternalInventory ... ]}
```

Regras do endpoint:
- Limite de `SISPRINTER_MAX_BATCH_ITEMS` itens e taxa de 120 req/min.
- O token do conector **só** acessa este endpoint.
- Não exponha a porta 3050 do Firebird na internet: o conector faz HTTPS de saída.

## Passo a passo para ligar o ERP real
1. Contatar o fornecedor com as perguntas da seção 14 do planejamento.
2. **Se houver API:** ajuste `SisPrinterAPIAdapter.ENDPOINTS` e o mapeamento dos campos e defina `SISPRINTER_ADAPTER=api`.
3. **Se for Firebird autorizado:**
   1. Restaure um backup em homologação.
   2. Rode `python manage.py sync_sisprinter --adapter firebird --discover` para listar as tabelas.
   3. Escreva `queries/products.sql`, `inventory.sql` e `sales.sql`, devolvendo colunas com os nomes dos schemas.
   4. Compare os resultados com os relatórios do ERP.
4. **Se só houver exportação:** coloque os arquivos em `SISPRINTER_CSV_DIR` e defina `SISPRINTER_ADAPTER=csv`.
5. Rode `python manage.py sync_sisprinter` e confira `/painel/integracao/`.
6. Remova os dados de demonstração antes de ir para produção.
