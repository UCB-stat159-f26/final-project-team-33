# Policing and Traffic Safety in Berkeley, 2025

[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/UCB-stat159-f26/final-project-team-33/main)

STAT 159 (Fall 2026) final project, Team 33.

[Read the main report](main.ipynb) · [Author contributions and reflections](contributions_and_reflections.ipynb) · [Project website on GitHub Pages](https://ucb-stat159-f26.github.io/final-project-team-33/)

## Overview

A citywide total can hide differences that matter to residents. Two areas can have the same number of traffic stops even if one has many more injury crashes. A common type of call can appear often in force reports even when its force rate is low. We compare stop duration, call volume, crash timing and geography using four 2025 datasets from the [Berkeley Police Transparency Hub](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search).

1. **Stop duration.** How does the duration of a police stop differ depending on whether it began with a call for service, and does that hold for both pedestrian and vehicle stops?
2. **Timing of injuries.** Do injury-related traffic calls and reported injury collisions peak at the same times of day, and does the pattern change on weekends?
3. **Use of force by call type.** Do use-of-force incidents come disproportionately from certain call types once you adjust for how often each call type happens?
4. **Traffic enforcement and crashes.** Is traffic enforcement aimed at where crashes happen? Do the areas with the most injury collisions also get the most traffic stops?

## Key findings

**Q1.** In 2025, stops that began with a call for service lasted longer than stops that did not, for both vehicles and pedestrians. The median vehicle stop was 20 minutes with a call and 8 minutes without (difference 12 minutes, 95% CI 7 to 12); the median pedestrian stop was 20 minutes with a call and 10 minutes without (difference 10 minutes, 95% CI 5 to 10). Both gaps exceed every one of 5,000 random shuffles of the call label (permutation p-value about 0.0002). See the Q1 section of [`main.ipynb`](main.ipynb).

**Q2.** Injury-related traffic calls and reported injury collisions both peaked from 5 to 6 p.m. on weekdays. On weekends each series had two tied peak hours, sharing noon to 1 p.m. With four-hour intervals starting at midnight, 31% of weekend calls and 33% of weekend injury collision reports fell between noon and 4 p.m. [Q2 analysis notebook](notebooks/q2_01_injury_timing.ipynb) · [Data definitions and results](notebooks/q2_README.md)

**Q3.** We matched 130 of 277 recorded force incidents by date and block address across 44,403 eligible dispatched calls. Violent/weapons calls had the highest matched rate, 17.05 per 1,000 calls, versus 2.93 per 1,000 citywide (rate ratio 5.82, 95% interval 3.59–8.49). [Q3 analysis](notebooks/q3_02_uof_cfs_rates.ipynb) · [Rate table](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/results/q3_uof_rate_ratios.csv)

**Q4.** Across 33 census tracts, a tract with twice as many injury collisions had about twice as many expected traffic stops in the fitted model (slope 1.01, 95% interval 0.62–1.40). The rank correlation was 0.61. Estimates across the 14 police beats were too imprecise to draw the same conclusion. [Q4 analysis](notebooks/q4_02_enforcement_vs_crashes.ipynb) · [Sensitivity checks](notebooks/q4_03_robustness.ipynb)

## Data

| Source | Location in this repository |
| --- | --- |
| BPD Stop Data, Calls for Service, Collision Data, Use of Force (raw exports) | [`data/bpd/raw/`](https://github.com/UCB-stat159-f26/final-project-team-33/tree/main/data/bpd/raw), described in [`data/bpd/README.md`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/data/bpd/README.md) |
| Calendar-year 2025 extracts used in the analysis | [`data/bpd/2025/`](https://github.com/UCB-stat159-f26/final-project-team-33/tree/main/data/bpd/2025), described in [`data/bpd/2025/README.md`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/data/bpd/2025/README.md) |
| Census tract and police beat boundaries (used by Q4) | [`data/boundaries/`](https://github.com/UCB-stat159-f26/final-project-team-33/tree/main/data/boundaries), described in [`data/boundaries/README.md`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/data/boundaries/README.md) |

The [BPD source manifest](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/data/bpd/sources.csv) records checksums for the stop, calls and collision exports checked by `make verify`. The [boundary manifest](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/data/boundaries/sources.csv) identifies the map files. The team also maintains a [Hugging Face data archive](https://huggingface.co/datasets/stat159-f26-team33/stat159-team33-bpd).

## Repository structure

Files for each question start with its number (`q1_` to `q4_`). Analysis notebooks are numbered in the order they run.

```
.
├── main.ipynb                 # main narrative: summarizes all results, no heavy computation
├── contributions_and_reflections.ipynb   # individual contributions and reflections
├── notebooks/                 # analysis notebooks, run in order by `make all`
│   ├── q1_01_stop_duration.ipynb          # Q1: stop duration with and without a call
│   ├── q2_01_injury_timing.ipynb          # Q2: hourly injury calls and collisions
│   ├── q2_README.md                       # Q2: data definitions and outputs
│   ├── q3_01_filter_use_of_force.ipynb    # Q3: extract 2025 use-of-force records (R)
│   ├── q3_02_uof_cfs_rates.ipynb          # Q3: use-of-force rates by call type (R)
│   ├── q4_01_clean.ipynb                  # Q4: clean 2025 stops and collisions, assign areas, count
│   ├── q4_02_enforcement_vs_crashes.ipynb # Q4: maps, rank correlation, regression
│   └── q4_03_robustness.ipynb             # Q4: robustness checks and key numbers for the report
├── scripts/                   # Python helper functions (documented and tested)
│   ├── bpd_data.py            # verify or re-download the raw BPD files
│   ├── prepare_bpd_2025.py    # build the 2025 extracts from the raw files
│   ├── stop_duration.py       # Q1
│   ├── q2_injury_timing.py    # Q2: local times, peak intervals and sensitivity checks
│   ├── q2_figure.py           # Q2: hourly and four-hour timing plots
│   └── enforcement.py         # Q4
├── R/uof_cfs_functions.R      # Q3 R helper functions: call classification and use-of-force rates
├── tests/                     # unit tests for scripts/ and R/
├── data/
│   ├── bpd/raw/               # BPD exports as downloaded, with sources and checksums
│   ├── bpd/2025/              # 2025 records used in the analysis
│   ├── boundaries/            # census tracts and police beats
│   └── processed/             # intermediate tables written by the notebooks
├── figures/                   # every figure, read by main.ipynb
├── results/                   # every result table, read by main.ipynb
├── environment.yml            # conda environment (Python and R)
├── postBuild                  # Binder: registers the notebooks' Python and R kernels
├── Makefile                   # env, all, test, verify, data, clean, html
├── myst.yml                   # website pages and their order
├── .github/workflows/deploy.yml   # publishes the website to GitHub Pages
└── LICENSE
```

## Running the analysis

You need [conda](https://docs.conda.io/) (Miniforge, Mambaforge, Miniconda or Anaconda). From the repository root:

```bash
make env        # create the conda environment "bpd-team33" (or update it) and register its Python and R Jupyter kernels
make verify     # optional: check the raw data files against their recorded checksums
make test       # run the Python and R tests
make all        # run every notebook in order, then main.ipynb
```

The Makefile runs commands inside the environment, so you do not need to activate it first. To work interactively, activate it and open Jupyter, choosing **R (bpd-team33)** for the two Q3 use-of-force notebooks and **Python (bpd-team33)** for the other notebooks:

```bash
conda activate bpd-team33
jupyter lab
```

Other targets:

| Command | What it does |
| --- | --- |
| `make data` | Rebuild the 2025 extracts in `data/bpd/2025/` from the raw files |
| `make clean` | Delete generated tables and figures (`make all` recreates them) |
| `make html` | Build the website into `_build/html` (needs [MyST](https://mystmd.org), installed with `npm install -g mystmd`) |

The Binder badge at the top of this page opens the repository in JupyterLab in the browser, with nothing to install. Binder builds the environment from `environment.yml`, then runs `postBuild` to register the **Python (bpd-team33)** and **R (bpd-team33)** kernels, so every notebook opens with the right kernel. The first launch after a change to `main` can take several minutes while Binder builds the environment.

### Reproducibility

* Notebooks run in a fixed order (listed in the `Makefile`), each reading the files the previous ones saved, so no step is recomputed downstream.
* Everything random uses a fixed seed (for example, the bootstrap in `scripts/enforcement.py` uses seed 159), so `make all` gives identical tables and figures on every run.
* `main.ipynb` only reads saved figures and tables; it does no analysis of its own.

## Testing

```bash
make test
```

runs the Python tests in [`tests/`](https://github.com/UCB-stat159-f26/final-project-team-33/tree/main/tests) with `unittest` and the [Q3 R tests](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/tests/test_uof_cfs.R) with `testthat`. The Q1 tests in [`tests/test_stop_duration.py`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/tests/test_stop_duration.py) use a small made-up stop file to check that each stop is counted once even when several people were stopped, that bicycle stops are dropped, and that durations and the call-for-service flag are converted correctly. They also check the medians, the bootstrap interval (exact when neither group varies, contains the estimate, repeatable with the same seed) and the permutation test (p = 1 for identical groups, small for clearly different groups, never exactly 0). The Q2 tests cover local dates, midnight boundaries, injury definitions and tied peak hours. The Q4 tests in [`tests/test_enforcement.py`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/tests/test_enforcement.py) cover coordinate conversion, matching points to areas, parsing and categorizing Vehicle Code sections, the bootstrap correlation, and the count regression (checked against simulated data with known answers).

## Authors and contributions

Rosa Jahankhah, David H. Collin, Esteban Lopez and Reema Rafifar.

The [contributions and reflections notebook](contributions_and_reflections.ipynb) contains individual accounts of the project work.

## License

The code, data and text are released under the Reproducible Research Standard; see [`LICENSE`](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/LICENSE).
