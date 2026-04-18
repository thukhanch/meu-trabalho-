.PHONY: start stop restart logs logs-all status setup qrcode

start:
	docker compose up -d

stop:
	docker compose down

restart:
	docker compose restart agent

logs:
	docker compose logs -f agent

logs-all:
	docker compose logs -f

status:
	docker compose ps

setup:
	python3 setup_instance.py

qrcode:
	@python3 -c "\
import os, urllib.request, json; \
key=open('.env').read(); \
apikey=[l.split('=',1)[1].strip() for l in key.splitlines() if l.startswith('EVOLUTION_API_KEY')][0]; \
inst=[l.split('=',1)[1].strip() for l in key.splitlines() if l.startswith('EVOLUTION_INSTANCE')][0]; \
req=urllib.request.Request(f'http://localhost:8080/instance/connect/{inst}', headers={'apikey': apikey}); \
print(json.dumps(json.loads(urllib.request.urlopen(req).read()), indent=2)) \
"
