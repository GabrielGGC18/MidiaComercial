# Agente de IA

O agente é o **assistente comercial do painel**. Ele segue a mesma estrutura do agente do MidiaComercial (`apps/agente`), adaptada à loja:
- orquestrador escrito à mão
- registro de ferramentas com papel mínimo e JSON Schema
- provedores intercambiáveis com *fallback* offline
- mascaramento de dados pessoais
- propostas que uma pessoa confirma
- auditoria de cada chamada
- conjunto de avaliação

## Estrutura

```
apps/agents/
├── orquestrador.py        # processar(): papel → provedor → ferramentas → auditoria → memória
├── papeis.py              # HIERARQUIA e papel_do_usuario()
├── privacidade.py         # mascarar() / restaurar() / ocultar()
├── services.py            # confirmar() / rejeitar() — ÚNICA porta de escrita
├── models.py              # SessaoAgente, PropostaAgente, ChamadaFerramenta
├── avaliacao.py           # mede acurácia por campo sem gravar nada
├── ferramentas/
│   ├── __init__.py        # Contexto, @ferramenta, validar_args, obter, disponiveis
│   ├── _util.py           # brl(), agora(), propor()
│   ├── vendas.py          # relatorio_vendas, mais_vendidos, link_relatorio
│   ├── estoque.py         # buscar_estoque, estoque_baixo
│   ├── pedidos.py         # situacao_pedidos, propor_confirmar_pedido, propor_cancelar_pedido
│   ├── aluguel.py         # planos_aluguel, propostas_aluguel, propor_status_aluguel
│   └── integracao.py      # status_integracao, propor_sincronizacao
├── provedores/
│   ├── __init__.py        # contrato Provedor + Uso (tokens)
│   ├── prompts.py         # SISTEMA (fixo, cacheável) + contexto() (sem dado pessoal)
│   ├── offline.py         # intérprete determinístico em PT-BR: intencao(), planejar(), redigir()
│   └── claude.py          # tool use com o SDK oficial da Anthropic
├── management/commands/
│   ├── avaliar_agente.py  # python manage.py avaliar_agente [--provedor claude]
│   └── limpar_agente.py   # retenção (LGPD)
└── tests/
    ├── frases_loja.json   # frases reais esperadas → ferramenta + argumentos
    └── test_agente.py
```

## Fluxo de uma mensagem

```mermaid
flowchart LR
    U[Funcionário] -->|texto| O[orquestrador.processar]
    O --> P{papel_do_usuario}
    O --> M[mascarar dados pessoais]
    M --> PR[Provedor: offline ou Claude]
    PR -->|chamar nome,args| V[obter: papel mínimo + validar_args: JSON Schema]
    V --> F[Ferramenta → serviços Django]
    F --> A[(ChamadaFerramenta)]
    F -->|escrita?| PP[(PropostaAgente pendente)]
    PR -->|resposta| O --> R[restaurar + salvar sessão] --> U
    PP --> H[Pessoa confirma no painel] --> S[services.confirmar → mesmos serviços das telas]
```

1. **Papel:** superusuário → `admin`; grupo "Gerência" → `gerente`; grupo "Atendimento" → `atendente`; qualquer outro → sem papel, e nenhuma ferramenta fica disponível.
2. **Mascaramento:** e-mail, CPF e telefone viram `[EMAIL_1]`, `[CPF_1]` e `[TELEFONE_1]` antes de chegar a qualquer LLM. A restauração acontece só na hora de executar a ferramenta e de responder.
3. **Provedor:** recebe um `chamar(nome, args)` controlado pelo orquestrador e **nunca** acessa o banco direto.
4. **Cada chamada:**
   - respeita o limite `AGENT_MAX_STEPS`;
   - verifica o papel (`FerramentaNegada`);
   - valida o schema (`ArgumentoInvalido`, que volta ao LLM para ele corrigir);
   - é auditada em `ChamadaFerramenta`, com entrada mascarada e resumo da saída.
5. **Fallback:** se o LLM falhar (timeout, recusa, resposta vazia), as propostas que ele deixou pela metade são apagadas e a mensagem é refeita no **offline**. O erro fica em `SessaoAgente.fallback`.
6. **Memória:** a sessão guarda até `AGENT_HISTORY_STORED` falas, mascaradas, para a tela. Ao LLM vão só as últimas `AGENT_HISTORY` falas.

## Ferramentas

| Ferramenta | Papel mínimo | Tipo | O que faz |
| --- | --- | --- | --- |
| `buscar_estoque` | atendente | leitura | Disponibilidade e preço por nome, SKU ou marca |
| `estoque_baixo` | atendente | leitura | Itens baixos ou esgotados |
| `situacao_pedidos` | atendente | leitura | Um pedido pelo número ou os pendentes |
| `planos_aluguel` | atendente | leitura | Planos ativos |
| `status_integracao` | atendente | leitura | Saúde e idade dos dados do SisPrinter |
| `propor_confirmar_pedido` | atendente | **proposta** | Confirmar pedido com o nº da venda no ERP |
| `propor_cancelar_pedido` | atendente | **proposta** | Cancelar pedido e liberar a reserva |
| `relatorio_vendas` | gerente | leitura | Faturamento, vendas, ticket e variação |
| `mais_vendidos` | gerente | leitura | Ranking por faturamento |
| `link_relatorio` | gerente | leitura | Link CSV/XLSX |
| `propostas_aluguel` | gerente | leitura | Interessados em aluguel (sem contato pessoal) |
| `propor_status_aluguel` | gerente | **proposta** | Mudar a situação de um interessado |
| `propor_sincronizacao` | gerente | **proposta** | Rodar a sincronização agora |

Toda leitura devolve `as_of` (data de referência), que o agente sempre cita.

### Criar uma ferramenta nova
```python
# apps/agents/ferramentas/vendas.py
@ferramenta("vendas_por_canal", "Faturamento separado por canal.", "gerente",
            {"type": "object", "properties": {"dias": DIAS}})
def vendas_por_canal(ctx, dias: int = 30):
    ...  # chame um serviço do Django; nunca SQL livre nem o Firebird direto
    return {"as_of": agora(), ...}
```

Checklist para uma ferramenta nova:
1. Escolha o papel mínimo.
2. Escreva o JSON Schema completo.
3. Se a ferramenta grava algo, ela só pode chamar `propor()`. A execução vai em `services.confirmar` (com a regra em `REGRAS`).
4. Adicione uma intenção em `offline.planejar()` e o texto em `redigir()`.
5. Adicione o rótulo em `ROTULO_PASSO`.
6. Acrescente frases em `frases_loja.json`.
7. Escreva os testes.

## Propostas ("propõe, não grava")

`PropostaAgente` tem `tipo`, `status` (pendente/confirmada/rejeitada), `dados`, `motivos`, `campos_incertos`, quem criou, quem decidiu e o resultado.

A confirmação passa por `services.confirmar()`, que:
- trava a linha (`select_for_update`), para não confirmar duas vezes;
- exige o papel mínimo **e** a permissão Django;
- usa os **mesmos serviços** das telas (`confirm_order`, `cancel_order`, `run_sync`).

| Tipo | Papel | Permissão |
| --- | --- | --- |
| `conf_pedido`, `canc_pedido` | atendente | `orders.change_order` |
| `lead_aluguel` | gerente | `catalog.change_rentallead` |
| `sincronizar` | gerente | `integrations.add_integrationrun` |

No painel (`/painel/assistente/`), cada proposta aparece como um cartão com **Confirmar** e **Descartar**. Os botões funcionam via `fetch` ou como formulário comum, sem JS.

## Provedores

| `AGENT_PROVIDER` | Quando usar | Observações |
| --- | --- | --- |
| `offline` (padrão) | Demo, testes, sem internet ou sem custo | Determinístico; entende as frases de `frases_loja.json` |
| `claude` | Produção com linguagem livre | Requer `ANTHROPIC_API_KEY`. Modelo em `AGENT_MODEL`. *Prompt caching* no sistema e nas ferramentas. `max_retries=1` e timeout de `AGENT_TIMEOUT`s |

**Novo provedor** (por exemplo, um gateway Hermes/GPT como no MidiaComercial):
1. Crie uma classe em `provedores/` com `nome`, `modelo`, `uso` e `executar(ctx, texto, chamar, historico)`.
2. Registre uma linha em `orquestrador.FABRICAS`.
3. Use o prompt de `prompts.py` e aplique `ocultar()` em toda saída de ferramenta enviada ao LLM.

## Avaliação

```bash
python manage.py avaliar_agente                 # offline (hoje: 21/21)
python manage.py avaliar_agente --provedor claude
```

O comando roda as frases de `tests/frases_loja.json` e compara a ferramenta e os argumentos esperados, campo a campo. As ferramentas de escrita **não** são executadas. O teste `test_frases_offline` trava regressões.

## Privacidade e retenção
- Nenhum dado pessoal vai ao LLM: a frase é mascarada e a saída das ferramentas passa por `ocultar()`.
- `propostas_aluguel` não devolve telefone nem e-mail.
- `python manage.py limpar_agente` apaga sessões e auditoria mais antigas que `AGENT_RETENTION_DAYS` (padrão 90). Agende o comando diariamente.

## API
- `POST /painel/assistente/perguntar/` — usado pela tela (sessão e CSRF).
- `POST /painel/assistente/proposta/<id>/<confirmar|rejeitar>/`
- `POST /api/v1/agent/ask/` — `{"message": "...", "conversation": <id?>}` → `{answer, conversation, provider, steps, proposals}`.
