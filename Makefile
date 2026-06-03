# Deploy the tgoyemek discovery dashboard to archer.
# Served at http://tgo.lan via archer's lan-caddy (dotty infra/core/lan), which
# Host-routes tgo.lan → this container over the shared `lan-net` docker network.
# The lan-caddy + the tgo.lan DNS record are provisioned from dotty:
#   make -C ~/dotty/common/infra lan dns
REMOTE ?= archer
ROOT   ?= srv/tgoyemek

.PHONY: deploy logs restart down

deploy:          ## build + ship to archer and bring up behind lan-caddy
	ssh $(REMOTE) "mkdir -p $(ROOT) && docker network inspect lan-net >/dev/null 2>&1 || docker network create lan-net"
	rsync -avz --delete \
	  --exclude '.git' --exclude '.venv' --exclude '__pycache__' \
	  --exclude '*.egg-info' --exclude '.ruff_cache' --exclude '.pytest_cache' \
	  --exclude '.playwright-mcp' --exclude '.env' \
	  ./ "$(REMOTE):$(ROOT)/"
	ssh $(REMOTE) "cd $(ROOT) && docker compose up -d --build"
	@echo "✓ deployed → http://tgo.lan"

logs:            ## tail the container
	ssh $(REMOTE) "cd $(ROOT) && docker compose logs -f --tail=50"

restart:         ## restart the container
	ssh $(REMOTE) "cd $(ROOT) && docker compose restart"

down:            ## stop + remove the container
	ssh $(REMOTE) "cd $(ROOT) && docker compose down"
