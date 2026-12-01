# Planejamento técnico — Integração SisPrinter

**Projeto:** Shopping das Impressoras  
**Tecnologias principais:** Python, Django, Django REST Framework e PostgreSQL  
**Versão:** 1.0 — 25/11/2026  
**Status:** Planejamento preliminar — integração real pendente de homologação

## 1. Contexto e objetivo

O Shopping das Impressoras está desenvolvendo uma loja virtual e um painel administrativo próprio em Python e Django. A empresa já utiliza o SisPrinter para operações comerciais, especialmente controle de estoque e registro de vendas.

O objetivo é desenvolver uma camada de integração que permita consultar e sincronizar os dados do ERP com a nova aplicação, sem substituir o sistema existente ou duplicar manualmente o cadastro dos produtos.

A loja virtual será responsável pela experiência de compra online. O painel administrativo reunirá pedidos, vendas, estoque, indicadores e relatórios, podendo disponibilizar essas informações a um agente de inteligência artificial.

### 1.1 Objetivos específicos

- Importar os produtos cadastrados no SisPrinter.
- Sincronizar preços, disponibilidade e quantidade em estoque.
- Importar vendas, itens vendidos e cancelamentos para o painel administrativo.
- Gerenciar pedidos online no Django e conciliá-los com o ERP.
- Evitar duplicidade de registros e reduzir o risco de venda sem estoque.
- Disponibilizar indicadores e relatórios comerciais consolidados.
- Preservar a integridade do ERP, com acesso mínimo e autorizado.
- Permitir a substituição do mecanismo de integração sem alterar a lógica comercial da aplicação.

### 1.2 Escopo inicial (MVP)

A primeira entrega será uma integração de leitura: **SisPrinter → Django/PostgreSQL**, abrangendo produtos, estoque, preços e vendas. A escrita no ERP será uma etapa posterior e dependerá de uma interface homologada. Locações, financeiro detalhado, emissão fiscal e manutenção de equipamentos ficam fora do MVP, embora possam ser incorporados posteriormente.

## 2. Levantamento preliminar do SisPrinter

O SisPrinter é um ERP comercial voltado, entre outros segmentos, a empresas de impressoras, suprimentos e serviços relacionados. A pesquisa anterior identificou as seguintes características na documentação pública do produto:

| Característica | Situação preliminar |
| --- | --- |
| Cadastro de produtos, controle de estoque e vendas | Documentados pelo fornecedor |
| Banco de dados Firebird | Identificado no manual de instalação/atualização |
| Instalação local em Windows | Documentada |
| Modalidade de banco em nuvem | Mencionada pelo fornecedor |
| Loja virtual integrada | Anunciada pelo fornecedor |
| API REST disponível para terceiros | Não confirmada |
| Webhooks, SDK e documentação de endpoints | Não localizados na pesquisa anterior |
| Dicionário de dados e esquema das tabelas | Não disponíveis para esta análise |
| Versão do Firebird usada pela empresa | A confirmar |
| Permissão para leitura ou escrita externa | A confirmar com empresa e fornecedor |

Em instalações locais, a documentação consultada anteriormente indica o caminho padrão `C:\SisPrinter\Banco\BANCO.GDB` e a porta Firebird 3050. Esses dados não garantem que a instalação do Shopping das Impressoras utilize o mesmo caminho, porta ou versão.

A existência de uma loja virtual do próprio fornecedor sugere que há um mecanismo de integração comercial, mas não comprova que sua interface seja acessível a aplicações de terceiros.

**Limitação:** este documento consolida o levantamento anterior. Não houve acesso à instalação real, ao código do ERP, às credenciais, à base de dados ou à documentação privada. As referências públicas estão ao final e deverão ser revalidadas na homologação.

## 3. Estratégia de integração

A decisão do mecanismo definitivo deverá seguir esta ordem de preferência:

| Alternativa | Uso pretendido | Condição necessária | Prioridade |
| --- | --- | --- | --- |
| API oficial | Consultar produtos, estoque, vendas e, se permitido, registrar pedidos | Documentação, credenciais e autorização | 1 |
| Firebird somente leitura | Extrair catálogo, estoque e vendas | Acesso autorizado, versão e esquema identificados | 2 |
| Exportação CSV/XML/Excel | Importar dados periodicamente | Exportações disponíveis e layout estável | 3 |
| Automação da interface (RPA) | Contingência excepcional | Autorização, estabilidade e ausência de alternativas | Último recurso |

### 3.1 API oficial

Caso exista uma API acessível, utilizar `httpx` para comunicação, com autenticação, paginação, limites de requisições, timeouts, retries controlados e documentação das operações autorizadas. Priorizar endpoints oficiais de produtos, estoque, vendas e pedidos. Webhooks, quando disponíveis, podem complementar a sincronização periódica.

### 3.2 Firebird

Caso não exista API oficial, desenvolver um conector de leitura em Python utilizando um driver compatível com a instalação:

| Versão | Driver candidato |
| --- | --- |
| Firebird 2.5 | `fdb` (legado; verificar compatibilidade e manutenção) |
| Firebird 3.0 ou superior | `firebird-driver` (verificar matriz de compatibilidade) |

O conector deverá utilizar um usuário com privilégios mínimos, consultas parametrizadas, transações somente leitura e acesso a tabelas/views autorizadas. A primeira investigação deve ocorrer em uma base de homologação, preferencialmente anonimizada, restaurada a partir de backup consistente.

Não copiar o arquivo GDB em uso como estratégia de sincronização. Não alterar tabelas, triggers, procedures, estoque, vendas ou documentos fiscais diretamente no ERP.

### 3.3 Importação por arquivos

Se o acesso ao banco e à API não for permitido, importar arquivos disponibilizados pelo fornecedor. Validar layout, codificação, tipos, integridade e data de geração; registrar hash e identificador do lote para evitar reprocessamento. Exibir a data da última atualização e tratar a disponibilidade como potencialmente desatualizada.

## 4. Arquitetura proposta

### 4.1 Decisão arquitetural

Adotar inicialmente um **monólito modular Django**, com um módulo independente `integrations.sisprinter`. O PostgreSQL será o banco operacional da loja e do painel. O ERP permanecerá como fonte oficial do estoque físico e das operações nele registradas.

Não é necessário introduzir FastAPI no MVP. Um serviço FastAPI pode ser considerado futuramente caso a integração precise atender múltiplos sistemas, ter ciclo de implantação independente ou oferecer uma API local dedicada. Se o ERP estiver na rede interna, um processo Python que envia lotes via HTTPS já atende ao cenário inicial.

```mermaid
flowchart TD
    ERP[SisPrinter ERP] --> SRC[API oficial ou Firebird ou arquivos]
    SRC --> ADP[Adapter Python]
    ADP --> SYNC[Validação e sincronização]
    SYNC --> PG[(PostgreSQL)]
    CEL[Celery e Redis] --> SYNC
    PG <--> DJ[Django e DRF]
    DJ <--> SHOP[Loja virtual]
    DJ <--> ADMIN[Painel administrativo]
    DJ --> AI[Agente IA e relatórios]
    DJ -. Pedidos via interface homologada .-> ERP
```

A seta pontilhada representa uma funcionalidade futura, condicionada à homologação da escrita no ERP.

### 4.2 Cenário local: ERP instalado na empresa e Django em VPS

```mermaid
flowchart LR
    subgraph LAN[Rede interna da empresa]
        ERP[SisPrinter e Firebird] --> CON[Conector Python local]
        CON --> Q[(Fila persistente local)]
    end
    subgraph CLOUD[VPS ou nuvem]
        API[Django API de ingestão] --> PG[(PostgreSQL)]
        PG --> ADMIN[Loja e painel]
    end
    Q -->|HTTPS autenticado de saída| API
```

O conector deverá operar como serviço local, com reinício automático, registro de saúde e fila persistente para falhas de internet. O envio deve usar HTTPS, autenticação por credencial exclusiva e confirmação de recebimento do lote. Não será necessário publicar a porta 3050 na internet. Se o ERP estiver em nuvem, consultar o fornecedor sobre o mecanismo autorizado de acesso remoto.

### 4.3 Stack recomendada

| Tecnologia | Responsabilidade |
| --- | --- |
| Python | Conector, adapters e lógica de integração |
| Django | Regras comerciais, autenticação e persistência |
| Django REST Framework | API do site, admin e ingestão |
| PostgreSQL | Catálogo, pedidos, vendas e dados sincronizados |
| Celery + Redis | Agendamento, filas e processamento assíncrono |
| Pydantic | Contratos e validação de dados externos |
| HTTPX | Comunicação HTTP e HTTPS |
| Firebird Driver | Acesso ao banco legado, caso autorizado |
| Pytest / pytest-django | Testes unitários e de integração |
| Docker | Infraestrutura do Django, PostgreSQL, Redis e workers |
| LangChain / LangGraph | Agente de consulta comercial (etapa posterior) |
| OpenPyXL / csv | Exportação de relatórios XLSX e CSV |

O conector local poderá ser instalado nativamente no Windows, se necessário. Não pressupor que o ERP existente seja executado em Docker.

## 5. Organização do projeto

Estrutura sugerida; adaptar ao repositório Django já existente, sem criar aplicações duplicadas.

```text
shopping-impressoras/
├── config/
├── apps/
│   ├── catalog/
│   ├── inventory/
│   ├── sales/
│   ├── orders/
│   ├── payments/
│   ├── dashboard/
│   ├── agents/
│   └── integrations/
│       ├── models.py
│       ├── tasks.py
│       ├── api/
│       ├── management/commands/
│       └── sisprinter/
│           ├── interface.py
│           ├── schemas.py
│           ├── mapper.py
│           ├── exceptions.py
│           ├── adapters/
│           │   ├── mock.py
│           │   ├── api.py
│           │   ├── firebird.py
│           │   └── csv.py
│           ├── queries/
│           └── services/
│               ├── sync_products.py
│               ├── sync_inventory.py
│               ├── sync_sales.py
│               └── reconciliation.py
├── connector/                 # Opcional: serviço local independente
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docs/
├── docker-compose.yml
├── .env.example
└── manage.py
```

### 5.1 Adapter Pattern

Criar um contrato que permita substituir o modo de acesso sem alterar a aplicação. Exemplo ilustrativo (os tipos e schemas abaixo deverão ser implementados):

```python
from datetime import datetime
from typing import Iterable, Protocol

from .schemas import ExternalProduct, ExternalInventory, ExternalSale


class ERPAdapter(Protocol):
    def get_products(self) -> Iterable[ExternalProduct]: ...

    def get_inventory(self) -> Iterable[ExternalInventory]: ...

    def get_sales(
        self, start: datetime, end: datetime
    ) -> Iterable[ExternalSale]: ...
```

- `MockAdapter`: dados fictícios e cenários de erro para desenvolver e testar o site.
- `SisPrinterAPIAdapter`: integração HTTP, caso a API seja confirmada.
- `SisPrinterFirebirdAdapter`: consultas autorizadas ao banco.
- `SisPrinterCSVAdapter`: importação de arquivos homologados.

O adaptador não deve conter regras de checkout, precificação comercial ou relatórios. A normalização pertence aos schemas/mappers e a persistência, aos serviços Django. A escrita no ERP deve ter contrato separado, habilitado somente após homologação.

## 6. Dados, propriedade e mapeamento

### 6.1 Fonte oficial de cada informação

| Informação | Fonte inicial | Destino / observação |
| --- | --- | --- |
| Código externo e SKU | SisPrinter | Identificador estável no catálogo Django |
| Nome, código de barras e unidade | SisPrinter | Catálogo |
| Preço padrão | SisPrinter | Catálogo; política de promoções a validar |
| Custo | SisPrinter, se autorizado | Admin restrito |
| Estoque físico e localização | SisPrinter | Inventário sincronizado |
| Fotos, descrições e SEO | Django | Loja virtual |
| Categorias comerciais e banners | Django | Loja virtual |
| Vendas e itens registrados no ERP | SisPrinter | Histórico e indicadores |
| Cancelamentos e devoluções | SisPrinter / Django, conforme origem | Conciliação |
| Pedidos online | Django | Admin e futura integração de escrita |
| Pagamentos online | Django + provedor de pagamento | Admin; conciliação posterior |

A política de preço online deverá ser aprovada pela empresa. Caso exista preço promocional no Django, ele deve ser armazenado separadamente do preço recebido do ERP, para que a sincronização não sobrescreva a campanha.

### 6.2 Modelos conceituais no Django

| Modelo | Campos essenciais sugeridos |
| --- | --- |
| Product | id, sku, name, barcode, unit, active, erp_price, web_price, updated_at |
| ExternalProductMapping | source, company_id, external_id, product_id |
| InventorySnapshot | product_id, location_id, quantity, source_as_of, received_at |
| Sale | source, company_id, external_id, sold_at, status, gross_total, net_total, channel |
| SaleItem | sale_id, external_item_id, product_id, quantity, unit_price, discount |
| Order | order_number, customer_id, status, payment_status, total, erp_reference |
| StockReservation | order_id, product_id, quantity, expires_at, status |
| IntegrationRun | entity, status, started_at, finished_at, counts, error_summary |
| SyncCheckpoint | source, entity, cursor, last_success_at |
| IntegrationBatch | source, batch_id, checksum, received_at, processed_at, status |

Valores monetários e quantidades fracionárias devem utilizar `Decimal`, evitando `float`. Datas devem ser timezone-aware. Identificadores externos devem ser únicos por origem, empresa e entidade, conforme o esquema real; SKU e código de barras não devem ser presumidos únicos sem validação.

### 6.3 Descoberta do esquema real

Com autorização e driver compatível, uma consulta inicial ao catálogo Firebird pode listar tabelas não sistêmicas:

```sql
SELECT TRIM(RDB$RELATION_NAME) AS TABLE_NAME
FROM RDB$RELATIONS
WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0
  AND RDB$VIEW_BLR IS NULL
ORDER BY RDB$RELATION_NAME;
```

Após isso, mapear colunas, chaves primárias, relacionamentos, unidades, depósitos, filiais, regras de disponibilidade, status de vendas, cancelamentos e campos de alteração. Validar as consultas comparando os resultados com os relatórios oficiais do ERP. Os nomes das tabelas comerciais ainda são desconhecidos; nenhuma consulta comercial real é apresentada como definitiva neste planejamento.

## 7. Sincronização

### 7.1 Fluxo de processamento

1. Carregar os dados do ERP com o adaptador escolhido.
2. Validar formato, tipos, origem e identificadores.
3. Normalizar registros para o modelo interno.
4. Persistir em transações curtas e idempotentes no PostgreSQL.
5. Atualizar checkpoint somente após o processamento confirmado.
6. Registrar métricas, rejeições e erros, sem incluir segredos ou dados pessoais desnecessários.
7. Atualizar os indicadores e a disponibilidade apresentados no site e no painel.

Para extração remota, utilizar paginação ou lotes limitados. Se houver campo de alteração confiável, combinar timestamp e identificador estável no cursor, com pequena janela de sobreposição e deduplicação. Caso contrário, utilizar snapshots completos ou consultas por período com reconciliação periódica. Não presumir que um registro ausente representa exclusão quando a leitura for parcial.

### 7.2 Frequências iniciais propostas

| Entidade | Frequência inicial |
| --- | --- |
| Estoque | 1–5 minutos |
| Produtos e preços | 5–15 minutos |
| Vendas e cancelamentos | 5 minutos |
| Conciliação completa | Diariamente, fora do pico |
| Saúde do conector | A cada minuto |

Esses valores são hipóteses para o piloto e dependem do volume, desempenho do ERP, capacidade da API e acordo com o fornecedor. Evitar consultas concorrentes desnecessárias. Aplicar retry com backoff exponencial e jitter, limites de tentativas e alerta para falhas persistentes.

### 7.3 Tratamento de falhas e inconsistências

- Bloquear execuções concorrentes da mesma sincronização quando necessário.
- Reprocessar lotes sem criar duplicidades.
- Manter a última versão válida dos dados durante indisponibilidade temporária.
- Exibir no admin a idade do último snapshot e a saúde da integração.
- Diferenciar estoque zero de estoque desconhecido ou desatualizado.
- Suspender ou condicionar a confirmação de compras se a disponibilidade ultrapassar o limite de atualização definido.
- Conciliar totais de vendas, itens, cancelamentos e estoque com relatórios do ERP.

## 8. Pedidos online e prevenção de venda sem estoque

O estoque físico deverá continuar sendo controlado pelo SisPrinter. Uma reserva criada no Django protege contra concorrência entre compras online, mas **não impede uma venda presencial simultânea no ERP**.

### 8.1 Cenário inicial: sem escrita homologada

```mermaid
sequenceDiagram
    participant C as Cliente
    participant D as Django
    participant A as Funcionário
    participant E as SisPrinter
    C->>D: Solicita compra
    D->>D: Valida snapshot e reserva local
    D-->>C: Pedido aguardando confirmação
    D->>A: Exibe pedido pendente
    A->>E: Confere estoque e registra venda
    A->>D: Confirma e informa referência ERP
    E-->>D: Próxima sincronização
    D->>D: Concilia pedido e libera reserva
    D-->>C: Confirmação conforme política comercial
```

A empresa deverá definir a operação de pagamento: preferir autorização de pagamento com captura posterior à confirmação de estoque quando o provedor oferecer essa opção, ou manter o pedido como solicitação até a confirmação. Se houver captura antecipada, implementar cancelamento/estorno e informar claramente o cliente sobre a política.

### 8.2 Cenário futuro: escrita homologada

Utilizar operação oficial para registrar/reservar o pedido no ERP. Adotar identificador idempotente, estado pendente, registro do identificador retornado e reconciliação de respostas ambíguas. Não repetir cegamente uma operação cujo resultado seja desconhecido.

### 8.3 Regras de concorrência

- Calcular disponibilidade online a partir do estoque recebido e das reservas locais ainda não refletidas no ERP, com eventual margem de segurança aprovada.
- Usar `transaction.atomic()` e bloqueio de linhas no PostgreSQL para reservas concorrentes, quando aplicável.
- Expirar ou liberar reservas canceladas.
- Não descontar duas vezes uma reserva após a baixa correspondente ser sincronizada.
- Confirmar estoque no ERP antes da confirmação definitiva quando possível.
- Não somar uma venda online já importada do ERP como se fosse uma nova venda independente.

## 9. API interna proposta

Os endpoints abaixo pertencem à aplicação Django que será desenvolvida. **Não são endpoints confirmados do SisPrinter.**

| Método | Endpoint | Finalidade |
| --- | --- | --- |
| GET | `/api/v1/catalog/products/` | Catálogo público com campos permitidos |
| GET | `/api/v1/admin/inventory/` | Estoque e data da atualização |
| GET | `/api/v1/admin/sales/` | Histórico filtrado de vendas |
| GET | `/api/v1/admin/orders/` | Pedidos online e situação |
| GET | `/api/v1/admin/dashboard/` | Indicadores consolidados |
| GET | `/api/v1/integrations/sisprinter/status/` | Saúde da integração |
| GET | `/api/v1/integrations/sisprinter/runs/` | Histórico de sincronizações |
| POST | `/api/v1/integrations/sisprinter/sync/` | Disparar sincronização autorizada |
| POST | `/api/v1/integrations/sisprinter/batches/` | Ingestão de lotes do conector local |
| POST | `/api/v1/admin/orders/{id}/reconcile/` | Conciliar pedido com referência do ERP |

Ingestão deve utilizar autenticação exclusiva do conector, validação estrita de schemas, tamanho máximo de lote, identificador idempotente, rate limiting e auditoria. Operações administrativas exigem permissões específicas.

## 10. Painel administrativo e agente de IA

O painel deverá disponibilizar:

- Faturamento por período e por canal, com critérios contábeis definidos pela empresa.
- Vendas presenciais e online, deduplicadas após conciliação.
- Produtos mais vendidos, ticket médio e histórico de vendas.
- Estoque disponível, estoque baixo, itens esgotados e atualização dos dados.
- Pedidos aguardando confirmação, pagamento ou conciliação.
- Status da integração, últimos lotes, registros rejeitados e alertas.
- Exportação de relatórios CSV e XLSX com filtros e permissões.

Em uma etapa posterior, o agente LangChain/LangGraph utilizará serviços internos do Django em vez de executar SQL arbitrário no Firebird. Exemplos de ferramentas: `get_sales_report`, `get_inventory`, `get_low_stock_products`, `get_order_status`, `get_integration_status`, `generate_csv` e `generate_excel`.

Os cálculos devem ser feitos pelo backend. O agente recebe apenas dados permitidos ao funcionário autenticado e informa a data de referência das consultas. Ações de escrita ou envio externo de relatórios ficam sujeitas a autorização e auditoria.

## 11. Segurança e operação

- Obter autorização formal da empresa e do fornecedor para o mecanismo escolhido.
- Não publicar o Firebird na internet; preferir conector local com HTTPS de saída.
- Utilizar usuário dedicado de leitura e permissões mínimas.
- Armazenar credenciais em variáveis de ambiente ou gerenciador de segredos, nunca no Git.
- Utilizar TLS, rotação de credenciais, segregação de ambientes e RBAC no Django.
- Usar cópia consistente de homologação, com dados pessoais minimizados ou anonimizados.
- Definir retenção, acesso e finalidade dos dados conforme LGPD.
- Não registrar senhas, tokens, dados de cartão ou informações pessoais desnecessárias em logs.
- Monitorar atrasos, falhas, volume de dados e divergências.
- Definir rollback, backup do PostgreSQL e procedimento para reprocessamento seguro.
- Manter a integração de escrita desativada até homologação formal.

Exemplo de `.env.example` (valores fictícios e sem credenciais):

```dotenv
SISPRINTER_ADAPTER=mock
SISPRINTER_API_BASE_URL=
SISPRINTER_API_TOKEN=
SISPRINTER_FIREBIRD_DSN=
SISPRINTER_FIREBIRD_USER=
SISPRINTER_FIREBIRD_PASSWORD=
SISPRINTER_CONNECTOR_TOKEN=
SISPRINTER_WRITE_ENABLED=false
SISPRINTER_STOCK_MAX_AGE_SECONDS=300
```

O limite de 300 segundos é apenas um valor inicial de configuração; deve ser validado com o negócio antes de liberar o checkout.

## 12. Plano de implementação

| Fase | Atividades | Critério de conclusão |
| --- | --- | --- |
| 0. Descoberta | Identificar fornecedor, versão, instalação, API, licenciamento e acesso | Mecanismo autorizado definido |
| 1. Contrato e mock | Criar módulo, schemas, modelos, adapter simulado e fixtures | Site e admin operam com dados fictícios identificados |
| 2. Homologação | Mapear dados reais, implementar adapter, conferir relatórios | Produtos, estoque e vendas reconciliados em testes |
| 3. Sincronização | Implementar tarefas, checkpoints, retries, logs e alertas | Reprocessamento sem duplicidade e recuperação de falhas |
| 4. Loja e admin | Exibir catálogo, estoque, indicadores e pedidos; reservar e conciliar | Fluxo de compra e atualização validado pelo negócio |
| 5. Piloto | Implantar conector, monitorar carga e divergências, treinar funcionários | Aprovação operacional para produção |
| 6. Evolução | Escrita oficial, webhooks, agente de IA, relatórios avançados | Aprovação específica de cada nova funcionalidade |

### 12.1 Backlog inicial

- [ ] Contatar suporte técnico do SisPrinter.
- [ ] Identificar versão, infraestrutura e responsável pelo ERP.
- [ ] Solicitar documentação oficial de integração e base de homologação.
- [ ] Confirmar a política de estoque, preço online e registro fiscal.
- [ ] Criar a aplicação Django `integrations` e o contrato `ERPAdapter`.
- [ ] Desenvolver o `MockAdapter` e fixtures de produtos, estoque e vendas.
- [ ] Criar modelos de mapeamento externo, snapshots e registros de sincronização.
- [ ] Implementar serviços de sincronização e tarefas Celery.
- [ ] Implementar endpoints administrativos e exibição da saúde da integração.
- [ ] Implementar o adaptador real após confirmação do mecanismo de acesso.
- [ ] Implementar reserva local e conciliação dos pedidos online.
- [ ] Validar vendas, cancelamentos, devoluções e totais com o ERP.
- [ ] Executar testes de concorrência, falhas e segurança.
- [ ] Implantar piloto e documentar suporte e recuperação.
- [ ] Avaliar integração de escrita e agente de IA após validação do MVP.

## 13. Estratégia de testes e critérios de aceitação

| Cenário | Resultado esperado |
| --- | --- |
| Importar duas vezes o mesmo produto | Um único registro; atualização dos campos sincronizáveis |
| Atualizar estoque no ERP | Novo snapshot refletido no Django dentro do SLA acordado |
| Reenviar o mesmo lote | Nenhuma duplicação de produtos, estoque ou vendas |
| Venda cancelada no ERP | Status e indicadores ajustados sem apagar trilha de auditoria |
| Pedido online importado como venda do ERP | Associação correta e ausência de dupla contagem |
| Dois pedidos online para a última unidade | Apenas uma reserva local bem-sucedida |
| Venda física concorrente | Pedido online não confirmado automaticamente sem validação adequada |
| ERP ou internet indisponível | Retentativa controlada, alerta e política de dados desatualizados |
| Lote parcialmente inválido | Rejeição ou isolamento explícito, sem avançar checkpoint indevidamente |
| Funcionário sem permissão | Acesso negado a custos, relatórios restritos e ações administrativas |
| Campo comercial editado no Django | Sincronização não sobrescreve fotos, SEO ou promoções próprias |

Antes de produção, comparar uma amostra representativa de produtos e períodos de vendas com os relatórios oficiais do ERP, incluindo cancelamentos e descontos. Documentar diferenças justificadas. A meta de latência e o SLA serão definidos após medições reais, e não assumidos previamente.

## 14. Perguntas para o fornecedor

1. Qual é a versão do SisPrinter instalada no Shopping das Impressoras?
2. O banco é local ou hospedado em nuvem? Qual versão do Firebird?
3. Existe API REST, SOAP, SDK ou outra interface oficial de terceiros?
4. A integração permite consultar produtos, preços, estoque e vendas?
5. Existe integração para cadastrar pedidos de e-commerce, reservar estoque e consultar seu status?
6. Existem webhooks, exportações automatizadas ou mecanismo de alterações incrementais?
7. Há documentação de autenticação, limites, paginação, códigos de erro e idempotência?
8. Se não houver API, é permitido acesso de leitura via usuário dedicado ou views homologadas?
9. Há dicionário de dados, base de homologação e suporte para desenvolvedores?
10. Existem custos, restrições contratuais ou requisitos específicos de segurança?

### 14.1 Mensagem sugerida ao suporte

> Olá! Somos responsáveis pelo desenvolvimento da nova loja virtual e do painel administrativo do Shopping das Impressoras, empresa que utiliza o SisPrinter para controle de estoque e vendas.
>
> Estamos desenvolvendo a aplicação em Python e Django e precisamos sincronizar produtos, preços, estoque e histórico de vendas com o SisPrinter. Gostaríamos de saber se existe uma API oficial para terceiros, documentação técnica e ambiente de homologação. Também precisamos verificar se há uma operação oficial para registrar pedidos online e reservar estoque.
>
> Caso não exista API, seria possível disponibilizar acesso autorizado exclusivamente de leitura ao banco de dados ou exportações automatizadas? Nosso objetivo é complementar o ERP existente, preservando as regras comerciais e a integridade das informações. Poderiam orientar sobre as possibilidades, requisitos e eventuais custos?

## 15. Riscos e dependências

| Risco / dependência | Mitigação |
| --- | --- |
| API privada ou inexistente | Avaliar Firebird ou exportação autorizada; manter contrato de adapter |
| Esquema desconhecido ou alterado por atualização do ERP | Homologação, testes de contrato e revisão de mapeamento |
| Banco indisponível ou acesso negado | Mock para desenvolvimento; não simular integração real em produção |
| Impacto de consultas no ERP | Lotes limitados, transações curtas e frequência medida |
| Estoque desatualizado e venda concorrente | Reserva local, validação ERP, limite de frescor e confirmação operacional |
| Duplicação de vendas físicas e online | Identificadores externos e conciliação explícita |
| Falha de rede da empresa | Fila persistente e reenvio idempotente |
| Vazamento de dados | Privilégio mínimo, segregação, TLS, auditoria e minimização |

## 16. Referências e contatos

Referências recuperadas no levantamento anterior; confirmar disponibilidade, contatos e conteúdo diretamente com o fornecedor antes da implementação.

- SisPrinter — site oficial: <https://sisprinter.com.br/>
- SisPrinter — manual: <https://sisprinter.com.br/manual.php>
- Contato informado no levantamento anterior: `contato@sisprinter.com.br` / WhatsApp `(18) 99125-2849`.
- Firebird Python Driver: <https://github.com/FirebirdSQL/python3-driver>
- Documentação do Firebird Driver: <https://firebird-driver.readthedocs.io/>
- Driver legado FDB: <https://github.com/FirebirdSQL/fdb>
- Django: <https://docs.djangoproject.com/>
- Django REST Framework: <https://www.django-rest-framework.org/>
- Celery: <https://docs.celeryq.dev/>

## 17. Conclusão e próxima decisão

O caminho recomendado é construir o Shopping das Impressoras como uma aplicação Django independente, com uma camada de integração modular e inicialmente somente leitura. Dessa forma, o desenvolvimento do catálogo, do painel e dos relatórios pode avançar usando dados simulados, enquanto o fornecedor esclarece as possibilidades de acesso real.

A decisão fundamental pendente é **como o SisPrinter disponibiliza os dados na instalação da empresa**. Priorizar a API oficial, considerar Firebird somente leitura se autorizado e recorrer a arquivos quando necessário. A integração de pedidos e a confirmação automática de estoque não deverão ser ativadas até que o processo comercial e a interface de escrita sejam homologados.

Este documento constitui um plano de arquitetura, não uma integração implementada ou testada contra o ERP real.
