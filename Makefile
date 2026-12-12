# Makefile for the Team 33 BPD project.
#
#   make env     create the conda environment, or update it if it already exists
#   make all     run every analysis notebook in order, then the main narrative
#   make test    run the unit tests
#   make verify  check the raw BPD files against their recorded checksums
#   make data    rebuild the 2025 extracts in data/bpd/2025/ from the raw files
#   make clean   delete generated Q1 through Q4 outputs (rebuild them with `make all`)
#   make html    build the MyST website into _build/html (needs `myst` on PATH)
#
# Commands run inside the environment through `conda run`, so `make all` and
# `make test` work without activating it first.

ENV_NAME := bpd-team33
RUN := conda run --no-capture-output -n $(ENV_NAME)

# Notebooks run in this order: each one reads files the previous ones saved.
# Add each question's notebooks here, before main.ipynb, which only displays
# results and must run last.
R_NOTEBOOKS := \
	notebooks/q3_01_filter_use_of_force.ipynb \
	notebooks/q3_02_uof_cfs_rates.ipynb

NOTEBOOKS := \
	notebooks/q1_01_stop_duration.ipynb \
	notebooks/q2_01_injury_timing.ipynb \
	notebooks/q4_01_clean.ipynb \
	notebooks/q4_02_enforcement_vs_crashes.ipynb \
	notebooks/q4_03_robustness.ipynb \
	contributions_and_reflections.ipynb \
	main.ipynb

.PHONY: env all test verify data clean html

# Create the environment the first time; afterwards update it so it matches
# environment.yml exactly (--prune removes packages that were taken out).
# Also registers Python and R Jupyter kernels for this environment.
env:
	@if conda env list | grep -q "^$(ENV_NAME) "; then \
		echo "Updating environment $(ENV_NAME)"; \
		conda env update -n $(ENV_NAME) -f environment.yml --prune; \
	else \
		echo "Creating environment $(ENV_NAME)"; \
		conda env create -f environment.yml; \
	fi
	$(RUN) python -m ipykernel install --user --name $(ENV_NAME) \
		--display-name "Python ($(ENV_NAME))"
	$(RUN) Rscript -e "IRkernel::installspec(name = 'ir-$(ENV_NAME)', displayname = 'R ($(ENV_NAME))')"

# Execute each notebook in place, so the saved copies show fresh outputs.
all:
	@for nb in $(R_NOTEBOOKS); do \
		echo "Running $$nb"; \
		$(RUN) jupyter nbconvert --to notebook --execute --inplace \
			--ExecutePreprocessor.kernel_name=ir-$(ENV_NAME) \
			--ExecutePreprocessor.record_timing=False $$nb || exit 1; \
	done
	@for nb in $(NOTEBOOKS); do \
		echo "Running $$nb"; \
		$(RUN) jupyter nbconvert --to notebook --execute --inplace \
			--ExecutePreprocessor.kernel_name=$(ENV_NAME) \
			--ExecutePreprocessor.record_timing=False $$nb || exit 1; \
		$(RUN) jupyter nbconvert --to notebook --inplace \
			--CoalesceStreamsPreprocessor.enabled=True $$nb || exit 1; \
	done

# unittest discovery also runs any pytest-style test classes written as unittest.
test:
	$(RUN) python -B -m unittest discover -s tests -v
	$(RUN) Rscript -e "testthat::test_file('tests/test_uof_cfs.R')"

verify:
	$(RUN) python scripts/bpd_data.py

data:
	$(RUN) python scripts/prepare_bpd_2025.py

# Build the website locally, the same way .github/workflows/deploy.yml does on
# GitHub. MyST is a Node.js tool and is not in environment.yml, so install it
# once with `npm install -g mystmd` (or `pip install mystmd`). Open the result
# with `myst start`, or look at _build/html/index.html.
html:
	myst build --html

# Only removes files that `make all` recreates. Raw data, boundaries and the
# 2025 extracts are never touched.
clean:
	rm -f results/q1_*.csv figures/q1_*.png
	rm -f results/q2_*.csv figures/q2_*.png
	rm -f results/q3_*.csv figures/q3_*.png
	rm -f data/processed/q4_*.csv results/q4_*.csv figures/q4_*.png