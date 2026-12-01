#!/usr/bin/env bash
# Sobe o Shopping das Impressoras localmente (Linux/macOS). Uso: ./run.sh [porta]
set -e
# Codespaces/devcontainers definem PIP_USER=1, o que impede instalar dentro do .venv
unset PIP_USER
export PIP_USER=0
cd "$(dirname "$0")"
PORT="${1:-8000}"
PY="$(command -v python3 || command -v python)"
[ -z "$PY" ] && { echo "Instale o Python 3.11+ (https://www.python.org/downloads/)"; exit 1; }
if [ ! -d .venv ]; then
  echo ">> Criando ambiente virtual (.venv)"
  "$PY" -m venv .venv
fi
# Usa SEMPRE o python do .venv (no Codespaces o "pip" do PATH pode ser outro)
VPY="$PWD/.venv/bin/python"
if ! "$VPY" -m pip --version >/dev/null 2>&1; then
  echo ">> Recriando .venv (estava incompleto)"
  rm -rf .venv && "$PY" -m venv .venv
fi
export PATH="$PWD/.venv/bin:$PATH"
echo ">> Instalando dependências"
"$VPY" -m pip install -q --disable-pip-version-check -r requirements-local.txt
"$VPY" -c "import django" || { echo "Falha ao instalar o Django; veja o erro acima."; exit 1; }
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
"$VPY" manage.py migrate -v0
if [ ! -f .seeded ]; then
  echo ">> Criando dados de demonstração"
  "$VPY" manage.py seed_demo && touch .seeded
fi
echo ""
echo "  Loja:   http://localhost:$PORT"
echo "  Painel: http://localhost:$PORT/painel  (admin / admin123)"
echo ""
"$VPY" manage.py runserver "0.0.0.0:$PORT"
