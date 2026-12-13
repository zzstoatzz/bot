# run phi
dev:
    uv run uvicorn src.bot.main:app --reload

run:
    uv run uvicorn src.bot.main:app

# testing
test:
    uv run pytest tests/ -v

evals:
    uv run pytest evals/ -v

# deployment — builds and restarts phi on heavypad from origin/main; push first
deploy:
    ssh heavypad tangled.org/zzstoatzz.io/bot/deploy/heavypad/deploy.sh

# code quality
fmt:
    uv run ruff format src/ evals/ tests/

lint:
    uv run ruff check .

typecheck:
    uv run ty check src/ evals/ tests/

check: lint typecheck test

# setup reference projects
setup:
    @mkdir -p .eggs
    @[ -d .eggs/void ] || git clone https://tangled.sh/@cameron.pfiffer.org/void.git .eggs/void
    @[ -d .eggs/penelope ] || git clone https://github.com/haileyok/penelope.git .eggs/penelope
    @[ -d .eggs/marvin ] || git clone https://github.com/PrefectHQ/marvin.git .eggs/marvin

# Open the operator dashboard on macOS using your existing HeavyPad SSH login
cockpit:
    uv run --no-project python scripts/open_context.py
