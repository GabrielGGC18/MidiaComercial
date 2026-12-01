#!/usr/bin/env bash
# Sobe o Shopping das Impressoras localmente (Linux/macOS). Uso: ./run.sh [porta]
set -e
cd "$(dirname "$0")"
PORT="${1:-8000}"
PY="$(command -v python3 || command -v python)"
[ -z "$PY" ] && { echo "Instale o Python 3.11+ (https://www.python.org/downloads/)"; exit 1; }
if [ ! -d .venv ]; then
  echo ">> Criando ambiente virtual (.venv)"
  "$PY" -m venv .venv
fi
. .venv/bin/activate
echo ">> Instalando dependências"
pip install -q --upgrade pip
pip install -q -r requirements-local.txt
if [ ! -f .env ]; then
  if [ -f .env.example.local ]; then cp .env.example.local .env; else
    cat > .env <<'ENV'
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=*
DJANGO_CSRF_TRUSTED_ORIGINS=https://*.app.github.dev,http://localhost:8000
SISPRINTER_ADAPTER=mock
CELERY_TASK_ALWAYS_EAGER=true
AGENT_PROVIDER=offline
ENV
  fi
fi
set -a; . ./.env; set +a
python manage.py migrate -v0
if [ ! -f .seeded ]; then
  echo ">> Criando dados de demonstração"
  python manage.py seed_demo && touch .seeded
fi
echo ""
echo "  Loja:   http://localhost:$PORT"
echo "  Painel: http://localhost:$PORT/painel  (admin / admin123)"
echo ""
python manage.py runserver "0.0.0.0:$PORT"
