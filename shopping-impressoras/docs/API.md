# API REST (`/api/v1/`)

Autenticação:
- **Sessão Django** (painel), com permissões por endpoint.
- **`Authorization: Connector <token>`**, que vale só para a ingestão de lotes.

| Método | Endpoint | Acesso | Descrição |
| --- | --- | --- | --- |
| GET | `catalog/products/?q=&category=` | público | Catálogo sem custo e sem quantidade exata (só `availability.state/label`) |
| GET | `admin/inventory/` | staff + `view_inventorysnapshot` | Físico, reservado, disponível, estado e `as_of` |
| GET | `admin/sales/?start=&end=&status=` | staff + `view_sale` | Vendas paginadas |
| GET | `admin/orders/` | staff + `view_order` | Pedidos online |
| POST | `admin/orders/{id}/reconcile/` | `change_order` | `{"erp_reference": "V000123"}` confirma o pedido |
| GET | `admin/dashboard/?days=30` | `view_sale` | Resumo, série diária, mais vendidos e pedidos |
| POST | `agent/ask/` | staff | `{"message", "conversation?"}` → resposta do agente |
| GET | `integrations/sisprinter/status/` | staff | Saúde, adapter e idade por entidade |
| GET | `integrations/sisprinter/runs/?entity=` | staff | Histórico de execuções |
| POST | `integrations/sisprinter/sync/` | `add_integrationrun` | `{"entity": "all|products|inventory|sales"}` |
| POST | `integrations/sisprinter/batches/` | conector | Ingestão idempotente de lotes |

Exemplo de lote:
```bash
curl -X POST https://SEU-DOMINIO/api/v1/integrations/sisprinter/batches/ \
  -H "Authorization: Connector $SISPRINTER_CONNECTOR_TOKEN" -H "Content-Type: application/json" \
  -d '{"batch_id":"inv-20261201-1000","entity":"inventory","items":[{"product_external_id":"1001","location_external_id":"1","quantity":"7","as_of":"2026-12-01T10:00:00-03:00"}]}'
```

Respostas do endpoint de lotes:
- `201` com contagens quando o lote é processado;
- `200 {"duplicate": true}` em reenvio;
- `409` quando o `batch_id` é reutilizado com outro conteúdo;
- `413` quando o lote é grande demais;
- `503` quando já há sincronização em andamento (reenvie).
