# Operação

## Desenvolvimento
O jeito mais rápido é `./run.sh` (Linux/macOS) ou `run.bat` (Windows). Veja o README. Passo a passo manual:
```bash
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo      # dados SIMULADOS + usuários admin/admin123 e atendente/atendente123
python manage.py runserver
pytest                          # 62 testes
python manage.py avaliar_agente # acurácia do agente
```

## Docker
```bash
cp .env.example .env   # ajuste segredos
docker compose up --build   # db (Postgres 16), redis, web (gunicorn), worker e beat (Celery)
docker compose exec web python manage.py createsuperuser
```

## Variáveis de ambiente
| Variável | Padrão | Uso |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev | **Obrigatória em produção** |
| `DJANGO_DEBUG` | `true` | `false` em produção (liga cookies seguros e HSTS) |
| `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS` | localhost | Domínios |
| `POSTGRES_*` | — | Sem `POSTGRES_DB`, usa SQLite |
| `CELERY_BROKER_URL`, `CELERY_TASK_ALWAYS_EAGER` | redis / `true` | Filas |
| `SISPRINTER_ADAPTER` | `mock` | `mock`, `api`, `firebird` ou `csv` |
| `SISPRINTER_API_BASE_URL`, `SISPRINTER_API_TOKEN` | — | Adapter API |
| `SISPRINTER_FIREBIRD_DSN/USER/PASSWORD` | — | Adapter Firebird (usuário só de leitura) |
| `SISPRINTER_CSV_DIR` | `fixtures/csv` | Adapter CSV |
| `SISPRINTER_CONNECTOR_TOKEN` | — | Token do conector local |
| `SISPRINTER_WRITE_ENABLED` | `false` | Manter `false` até a homologação |
| `SISPRINTER_STOCK_MAX_AGE_SECONDS` | `300` | Acima disso, o estoque é "desatualizado" e a compra fica bloqueada |
| `SISPRINTER_COMPANY_ID`, `SISPRINTER_MAX_BATCH_ITEMS` | `1` / `5000` | — |
| `STORE_RESERVATION_MINUTES`, `STORE_SAFETY_MARGIN`, `STORE_LOW_STOCK_THRESHOLD`, `STORE_WHATSAPP` | 60 / 0 / 3 / — | Regras da loja |
| `AGENT_PROVIDER` | `offline` | `offline` ou `claude` |
| `ANTHROPIC_API_KEY`, `AGENT_MODEL` | — / `claude-haiku-5-5` | Provedor Claude |
| `AGENT_TIMEOUT`, `AGENT_MAX_STEPS`, `AGENT_MAX_TOKENS` | 20 / 6 / 1024 | Limites do agente |
| `AGENT_HISTORY`, `AGENT_HISTORY_STORED`, `AGENT_RETENTION_DAYS` | 6 / 60 / 90 | Memória e retenção |

## Comandos
| Comando | Função |
| --- | --- |
| `seed_demo` | Categorias, planos de aluguel, grupos, usuários DEV e sincronização com o mock |
| `sync_sisprinter [--entity] [--adapter] [--discover]` | Sincroniza ou lista as tabelas do Firebird |
| `avaliar_agente [--provedor]` | Acurácia do agente |
| `limpar_agente` | Retenção LGPD das conversas (agendar diariamente) |

## Testes
- `tests/test_integration.py`: idempotência, campos protegidos, falha do adapter, cancelamento, checkpoint, lotes.
- `tests/test_orders.py`: última unidade, cancelamento, conciliação sem dupla contagem, estoque desatualizado.
- `tests/test_web.py`: páginas da loja e do painel, fluxo de compra, login, API pública sem custo.
- `apps/agents/tests/test_agente.py`: frases, papéis, schema, mascaramento, propostas, fallback, painel.

## Checklist de produção
- [ ] `DJANGO_DEBUG=false`, `SECRET_KEY` forte, HTTPS e domínio em `ALLOWED_HOSTS`.
- [ ] Remover usuários e dados de demonstração e criar usuários reais nos grupos certos.
- [ ] `SISPRINTER_ADAPTER` real homologado e banner de mock ausente.
- [ ] Backup diário do PostgreSQL, testado com restauração.
- [ ] `limpar_agente` e `expire_reservations` agendados.
- [ ] Política de privacidade (LGPD) publicada e prazo de retenção definido.
- [ ] Fotos reais dos produtos e política de preço online aprovada.

## Segurança
- Segredos só em variáveis de ambiente, nunca no Git (`.env` está no `.gitignore`).
- O Firebird nunca fica exposto; o acesso é só de leitura e com usuário dedicado.
- O token do conector é comparado em tempo constante e só acessa a ingestão.
- O agente:
  - não executa ações;
  - mascara dados pessoais;
  - respeita papel e permissão;
  - audita cada chamada.
- A API pública não expõe custo nem quantidade exata.
