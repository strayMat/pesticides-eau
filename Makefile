.PHONY: install
install: ## Install the virtual environment and install the pre-commit hooks
	@echo "🚀 Creating virtual environment using uv"
	@uv sync

.PHONY: install-pre-commit
install-pre-commit: ## Install the pre-commit hooks
	@echo "🚀 Installing pre-commit hooks"
	@uv run pre-commit install

.PHONY: check
check: ## Run code quality tools.
	@echo "🚀 Checking lock file consistency with 'pyproject.toml'"
	@uv lock --locked
	@echo "🚀 Linting code: Running pre-commit"
	@uv run pre-commit run -a
	@echo "🚀 Static type checking: Running mypy"
	@uv run mypy

.PHONY: test
test: ## Test the code with pytest
	@echo "🚀 Testing code: Running pytest"
	@uv run python -m pytest --doctest-modules

.PHONY: build
build: clean-build ## Build wheel file
	@echo "🚀 Creating wheel file"
	@uvx --from build pyproject-build --installer uv

.PHONY: clean-build
clean-build: ## Clean build artifacts
	@echo "🚀 Removing build artifacts"
	@uv run python -c "import shutil; import os; shutil.rmtree('dist') if os.path.exists('dist') else None"

.PHONY: docs
docs: ## Build the HTML documentation with Sphinx
	@uv run sphinx-build -W --keep-going -b html docs docs/_build/html

.PHONY: jupyter-notebook ## Launches the jupyter notebook server with the correct config
jupyter-notebook:
	cd notebooks
	@uv run jupyter notebook --config=config.py --notebook-dir=notebooks

.PHONY: help
help:
	@uv run python -c "import re; \
	[[print(f'\033[36m{m[0]:<20}\033[0m {m[1]}') for m in re.findall(r'^([a-zA-Z_-]+):.*?## (.*)$$', open(makefile).read(), re.M)] for makefile in ('$(MAKEFILE_LIST)').strip().split()]"

.DEFAULT_GOAL := help

.PHONY: pipeline-captage-substance
pipeline-captage-substance: ## Construit la table pesticides aux captages par commune × année × substance (2010-2025)
	@uv run pesticides-eau pipeline-captage-substance

.PHONY: pipeline-captage-familles
pipeline-captage-familles: ## Construit la table pesticides aux captages par commune × année × famille (2010-2025)
	@uv run pesticides-eau pipeline-captage-familles
