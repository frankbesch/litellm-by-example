# ROIC AI gateway workshop. `make up`, then `make seed`, then `make test`.
# Docker engine: if DOCKER_HOST is unset and the Colima socket exists, use it; otherwise keep the user's Docker context.
COLIMA_SOCK := $(HOME)/.colima/default/docker.sock
ifeq ($(origin DOCKER_HOST),undefined)
ifneq ($(wildcard $(COLIMA_SOCK)),)
export DOCKER_HOST := unix://$(COLIMA_SOCK)
endif
endif
# Compose: the v2 plugin (`docker compose`) when it works, else standalone `docker-compose`. Override with COMPOSE=...
ifndef COMPOSE
COMPOSE := $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo docker-compose)
endif
# Compose project name: set once in project.env. A copy with another name gets its own containers and data. The models volume roic_ollama (4.3 GB) and the images are shared, so a copy does not download
# or delete them unless SHARED_MODELS_OK=1 is set.
include project.env
ifeq ($(strip $(ROIC_PROJECT)),)
$(error ROIC_PROJECT is empty: set a name in project.env, or unset it in your shell)
endif
export ROIC_PROJECT
DC = $(COMPOSE) -p $(ROIC_PROJECT) -f langfuse.yml -f compose.yaml
SHARED_GUARD = @[ "$(ROIC_PROJECT)" = roic ] || [ "$(SHARED_MODELS_OK)" = 1 ] || { echo "Refused: roic_ollama and the ollama image are shared with the main lab (project roic); this is project $(ROIC_PROJECT). Set SHARED_MODELS_OK=1 to $(1) anyway."; exit 1; }

.PHONY: start check env models up seed test doctor reinstall logins down reset uninstall ps logs traces-off traces-on warm webui preflight demo practice steps console facilitator keepalive run-card switchyard garak
check:    ## host check before the model download: tools, Docker size, disk, free ports (LITE=1 for the light stack)
	@COMPOSE="$(COMPOSE)" LITE=$(LITE) bash scripts/check-host.sh
env:      ## create .env with random secrets
	bash scripts/gen-env.sh
models:   ## load local models into the roic_ollama volume (needs internet once)
	$(call SHARED_GUARD,pull models into it)
	bash scripts/pull-models.sh
LITE_SERVICES = litellm litellm-db ollama mcp-docs mcp-tickets mcp-status client
LANGFUSE_SERVICES = langfuse-web langfuse-worker clickhouse minio redis postgres
up: env   ## start the stack and wait until healthy; LITE=1 skips Langfuse (about 3 GB less memory; no traces)
ifeq ($(LITE),1)
	-$(DC) stop $(LANGFUSE_SERVICES) 2>/dev/null
	$(DC) up -d --build $(LITE_SERVICES)
	touch .lite
else
	rm -f .lite
	$(DC) up -d --build
endif
	bash scripts/wait-healthy.sh
seed:     ## create teams and keys (R2, R3)
	python3 scripts/seed.py
test:     ## run gates G1-G5 and save results
	bash scripts/gates.sh
doctor:   ## after setup: what is wrong and the one command that fixes it; changes no setup; sends one test request; saves a masked report
	python3 scripts/doctor.py
logins:   ## where to sign in to the admin UIs; SHOW=1 also prints the passwords (not while sharing your screen)
	@SHOW=$(SHOW) bash scripts/logins.sh
reinstall: ## start clean, keep the models: deletes gateway, Langfuse and Open WebUI data and the team keys, then up, seed, test (LITE=1 works)
	@[ "$(YES)" = 1 ] || { printf 'This deletes the gateway, Langfuse and Open WebUI data and the team keys (the 4.3 GB models are kept). Type yes: '; read a; [ "$$a" = yes ] || { echo "cancelled"; exit 1; }; }
	@L="$(LITE)"; [ -n "$$L" ] || { [ -f .lite ] && L=1; }; \
	  $(MAKE) reset && $(MAKE) up LITE=$$L && $(MAKE) seed && $(MAKE) test
ps:
	$(DC) ps --format '{{.Service}}\t{{.Status}}'
logs:
	$(DC) logs --tail 50 litellm
down: env  ## stop, keep data
	$(DC) --profile webui down
reset: env ## stop and delete gateway, Langfuse and Open WebUI data (models are kept)
	$(DC) --profile webui down -v
	rm -f clients/keys.env .lite
uninstall: env ## remove everything this workshop put on the machine: containers, data, the 4.3 GB models volume, its images
	@[ "$(YES)" = 1 ] || { printf 'This deletes all workshop data of project $(ROIC_PROJECT) and its images (the shared models volume only when the project is roic or SHARED_MODELS_OK=1). Type yes: '; read a; [ "$$a" = yes ] || { echo "cancelled"; exit 1; }; }
ifeq ($(ROIC_PROJECT),roic)
	$(DC) --profile webui down -v --rmi all --remove-orphans
	-docker volume rm roic_ollama
	-docker rmi $$(sed -n 's/^ *image: *\(ollama\/ollama:[^ ]*\).*/\1/p' compose.yaml)
else
	$(DC) --profile webui down -v --rmi $(if $(filter 1,$(SHARED_MODELS_OK)),all,local) --remove-orphans
	@if [ "$(SHARED_MODELS_OK)" = 1 ]; then docker volume rm roic_ollama || true; else echo "Kept roic_ollama and the images: shared with the main lab (set SHARED_MODELS_OK=1 to delete them)."; fi
endif
	rm -f .env .lite clients/keys.env clients/run-keys.env clients/demo-keys.env
	rm -rf results/console
	@echo "Uninstalled. The repo folder itself is left in place; delete it when you are done."
traces-off: ## full stack only: stop Langfuse to save ~3 GB (LiteLLM keeps working; no traces). For light mode use make up LITE=1
	$(DC) stop langfuse-web langfuse-worker clickhouse minio redis postgres
traces-on:  ## full stack only: start Langfuse again after traces-off. To leave light mode, run make up
	$(DC) start postgres redis minio clickhouse langfuse-worker langfuse-web
warm:       ## load both chat models before a demo, so the first call is fast
	docker exec -w /work $(ROIC_PROJECT)-client-1 python -c "from common import *; from openai import OpenAI; c=OpenAI(base_url=GW+'/v1',api_key=KEYS['DATA_SCIENCE_KEY']); [c.chat.completions.create(model=m,max_tokens=1,messages=[{'role':'user','content':'hi'}]) for m in ('roic-reasoning','roic-fast','roic-fast-openai')]; print('warm')"
switchyard: ## optional: NVIDIA Switchyard as a model router behind the same team rules; a second gateway on port 4500, removed at the end
	python3 scripts/switchyard_check.py
garak:      ## optional, experimental: attack the injection filter with NVIDIA garak, filter off and on; PROMPTS=25 by default; the lab is not changed
	PROMPTS=$(PROMPTS) python3 scripts/garak_check.py
webui:      ## app-dev chat UI on http://127.0.0.1:3001 (run after make seed; login in .env)
	@test -s clients/keys.env || { echo "run make seed first"; exit 1; }
	bash scripts/gen-env.sh
	set -a; . clients/keys.env; set +a; $(DC) --profile webui up -d open-webui
	@for i in $$(seq 1 40); do curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:3001/health | grep -q 200 && { echo "Open WebUI ready: http://127.0.0.1:3001 (dev@roic.example, password OPENWEBUI_ADMIN_PASSWORD in .env)"; exit 0; }; sleep 5; done; echo "Open WebUI not ready"; exit 1

# ---------- Workshop driver: every beat is a make target; the console and `make demo` call the same code ----------
keepalive:  ## keep models loaded for KEEP_ALIVE (default 2h); recreates the model server only
	OLLAMA_KEEP_ALIVE=$(or $(KEEP_ALIVE),2h) $(DC) up -d --no-deps ollama
preflight:  ## before a session: every beat twice, break-and-catch, GO/NO-GO (QUICK=1 for a 2-minute check)
	python3 scripts/preflight.py
steps:      ## list the workshop's steps and beats
	python3 scripts/step.py --list
demo:       ## walk the workshop in the terminal: Enter runs the next beat, r shows the recorded run (NOTES=1 adds facilitator notes)
	python3 scripts/step.py --demo
practice:   ## demo in practice mode: predict each beat before it runs
	PRACTICE=1 python3 scripts/step.py --demo
step-%:     ## run one beat live, e.g. make step-2b
	@python3 scripts/step.py $*
replay-%:   ## show a beat's last good recorded run, labeled RECORDED, e.g. make replay-2b
	@python3 scripts/step.py $* --replay
start:      ## open the start page in your browser: roadmap, architecture, every command, what is in the repo (needs only python3)
	OPEN=/start python3 scripts/console.py
console:    ## the workshop in a browser at http://127.0.0.1:4100 (same beats as make demo)
	python3 scripts/console.py
facilitator: ## regenerate docs/facilitator.md from scripts/steps.py
	python3 scripts/step.py --facilitator
run-card:   ## one-page facilitator card: value line per step, beats (docs/run-card.md, .html)
	python3 scripts/step.py --run-card
