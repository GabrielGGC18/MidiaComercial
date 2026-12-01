# Shopping das Impressoras

Loja virtual, painel administrativo e assistente de IA para o Shopping das Impressoras. Construído em Django, com integração **somente leitura** com o ERP SisPrinter, conforme `docs/PLANEJAMENTO-INTEGRACAO-SISPRINTER.md`.

> ⚠️ Enquanto o fornecedor não homologar uma interface, o projeto roda com o `MockAdapter`, que usa **dados simulados**. O painel mostra um aviso permanente enquanto estiver nesse modo.

## Rodar localmente (SQLite, sem Docker)

```bash
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo        # categorias, planos de aluguel, usuários DEV e dados simulados
python manage.py runserver
```

- Loja: http://localhost:8000 — tela de apresentação → **Linha de produtos** / **Aluguel**
- Painel: http://localhost:8000/painel — `admin/admin123` (tudo) ou `atendente/atendente123` (perfil restrito). **Só para desenvolvimento.**
- Testes: `pytest` (62) · Avaliação do agente: `python manage.py avaliar_agente`

Com Docker (PostgreSQL + Redis + Celery): `cp .env.example .env && docker compose up --build`.

📚 **Documentação completa: [docs/README.md](docs/README.md)**

## O que já existe

| Área | Entregue |
| --- | --- |
| Loja | Apresentação animada, catálogo com busca e filtros, página do produto, carrinho, checkout com reserva de estoque, acompanhamento do pedido e página de aluguel com captação de propostas |
| Painel | Indicadores e gráfico, pedidos (confirmar, cancelar e conciliar com o ERP), estoque (físico, reservado e disponível), vendas com exportação CSV/XLSX, produtos (somente campos da loja), propostas de aluguel e saúde da integração |
| Integração | Contrato `ERPAdapter`, adapters `mock`, `api`, `firebird` e `csv`, schemas Pydantic, sincronização idempotente, checkpoints, lock contra execução concorrente, ingestão de lotes do conector local (token, idempotência, limite de tamanho, rate limit) |
| Agente IA | Mesma estrutura do agente do MidiaComercial: orquestrador, ferramentas por papel com JSON Schema, provedores `offline` e `claude` com fallback, mascaramento de dados pessoais, propostas que uma pessoa confirma, auditoria e avaliação (21/21). Ver [docs/AGENTE.md](docs/AGENTE.md) |

## Arquitetura

```
apps/
  catalog/       Product (campos do ERP × campos da loja), Category, RentalPlan, RentalLead
  inventory/     Location, InventorySnapshot, StockReservation, serviço de disponibilidade
  sales/         Sale, SaleItem (importados do ERP)
  orders/        Order, OrderItem, checkout/confirmação/cancelamento
  integrations/  modelos de execução + sisprinter/{interface,schemas,mapper,adapters,services}
  dashboard/     painel + API admin + indicadores
  agents/        orquestrador, ferramentas, provedores, propostas e auditoria do agente
  storefront/    loja virtual
```

Regras que o código garante e os testes cobrem:

- Reimportar produtos, vendas ou o mesmo lote não cria duplicatas.
- A sincronização nunca sobrescreve foto, descrição, SEO, categoria ou preço promocional.
- Dois pedidos para a última unidade → só um consegue reservar.
- Estoque mais velho que `SISPRINTER_STOCK_MAX_AGE_SECONDS` bloqueia a compra ("consultar disponibilidade").
- Um pedido online conciliado com a venda do ERP não é contado duas vezes, e a reserva é baixada.
- Um lote parcialmente inválido não avança o checkpoint.
- A escrita no ERP fica desligada (`SISPRINTER_WRITE_ENABLED=false`).

## Próximos passos

1. Contatar o suporte do SisPrinter (seção 14 do planejamento) e definir o adapter real.
2. Com autorização, rodar `python manage.py sync_sisprinter --adapter firebird --discover` em uma base de homologação e escrever `queries/*.sql`.
3. Integrar um provedor de pagamento (autorização com captura posterior).
4. Fazer o upload das fotos reais dos produtos e definir a política de preço online.
