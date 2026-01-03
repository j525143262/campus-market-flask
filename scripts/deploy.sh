#!/usr/bin/env sh
set -eu

if [ ! -f ".env" ]; then
  if [ ! -f ".env.docker.example" ]; then
    echo "Missing .env.docker.example" >&2
    exit 1
  fi
  cp .env.docker.example .env
  echo "Created .env from .env.docker.example"
fi

gen_hex() {
  python -c "import secrets; print(secrets.token_hex(32))"
}

gen_fernet() {
  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
}

if grep -q '^SECRET_KEY=' .env; then
  cur="$(grep '^SECRET_KEY=' .env | head -n1 | cut -d= -f2-)"
  if [ -z "$cur" ] || echo "$cur" | grep -Eqi 'change-me|dev-secret|your-secret|change-this-in-production'; then
    key="$(gen_hex)"
    sed -i.bak "s/^SECRET_KEY=.*/SECRET_KEY=$key/" .env && rm -f .env.bak
    echo "Generated SECRET_KEY"
  fi
else
  echo "SECRET_KEY=$(gen_hex)" >> .env
  echo "Added SECRET_KEY"
fi

encryption_enabled="$(grep '^ENCRYPTION_ENABLED=' .env 2>/dev/null | head -n1 | cut -d= -f2- || true)"
if [ "$(echo "${encryption_enabled:-false}" | tr '[:upper:]' '[:lower:]')" = "true" ]; then
  if grep -q '^DATA_ENCRYPTION_KEY=' .env; then
    cur="$(grep '^DATA_ENCRYPTION_KEY=' .env | head -n1 | cut -d= -f2-)"
    if [ -z "$cur" ]; then
      key="$(gen_fernet)"
      sed -i.bak "s/^DATA_ENCRYPTION_KEY=.*/DATA_ENCRYPTION_KEY=$key/" .env && rm -f .env.bak
      echo "Generated DATA_ENCRYPTION_KEY"
    fi
  else
    echo "DATA_ENCRYPTION_KEY=$(gen_fernet)" >> .env
    echo "Added DATA_ENCRYPTION_KEY"
  fi
fi

if docker compose version >/dev/null 2>&1; then
  docker compose up -d --build
elif command -v docker-compose >/dev/null 2>&1; then
  docker-compose up -d --build
else
  echo "Docker Compose not found (docker compose / docker-compose). Please upgrade Docker Desktop." >&2
  exit 1
fi
echo "Done. Open: http://localhost:8084/ (via Nginx)"
echo "Direct app (bypass Nginx): http://localhost:3004/"
