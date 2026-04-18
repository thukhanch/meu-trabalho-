.PHONY: start stop restart logs status setup schema seed paused pause resume

# ── Containers ────────────────────────────────────────────────────────────────

start:
	docker compose up -d

stop:
	docker compose down

restart:
	docker compose restart app

logs:
	docker compose logs -f app

logs-all:
	docker compose logs -f

status:
	docker compose ps

# ── Setup inicial (roda 1x após 'make start') ─────────────────────────────────

setup:
	python3 setup_instance.py

# ── Banco de dados ────────────────────────────────────────────────────────────

schema:
	@PGPASSWORD=$$(grep POSTGRES_PASSWORD .env | cut -d= -f2) \
	docker compose exec postgres psql -U postgres -d salgaderia \
	  -f /docker-entrypoint-initdb.d/../../../database/schema.sql 2>/dev/null || \
	docker compose exec -T postgres psql -U postgres -d salgaderia < database/schema.sql

seed:
	@PGPASSWORD=$$(grep POSTGRES_PASSWORD .env | cut -d= -f2) \
	docker compose exec -T postgres psql -U postgres -d salgaderia < database/seed.sql

# ── Controle do bot ───────────────────────────────────────────────────────────

paused:
	@curl -s http://localhost:3000/paused | python3 -m json.tool

# Exemplo: make pause PHONE=5511999999999
pause:
	@curl -s -X POST http://localhost:3000/pause/$(PHONE) | python3 -m json.tool

# Exemplo: make resume PHONE=5511999999999
resume:
	@curl -s -X POST http://localhost:3000/resume/$(PHONE) | python3 -m json.tool

health:
	@curl -s http://localhost:3000/health | python3 -m json.tool
