# Policing and Traffic Safety in Berkeley, 2025

[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/UCB-stat159-f26/final-project-team-33/main)

STAT 159 (Fall 2026) final project, Team 33.

> **TODO (team):** add the link to the project website once it is deployed.

## Overview

The Berkeley Police Department publishes data on traffic stops, calls for service, use of force and traffic collisions through its [Transparency Hub](https://bpd-transparency-initiative-berkeleypd.hub.arcgis.com/search). We use the 2025 records to ask four questions about how police activity relates to public safety in Berkeley:

1. **Stop duration.** How does the duration of a police stop differ depending on whether it began with a call for service, and does that hold for both pedestrian and vehicle stops?
2. **Timing of injuries.** Do injury-related traffic calls and reported injury collisions peak at the same times of day, and does the pattern change on weekends?
3. **Use of force by call type.** Do use-of-force incidents come disproportionately from certain call types once you adjust for how often each call type happens?
4. **Traffic enforcement and crashes.** Is traffic enforcement aimed at where crashes happen? Do the areas with the most injury collisions also get the most traffic stops?

> **TODO (team):** a few sentences on why these questions matter.

## Key findings

**Q1.** In 2025, stops that began with a call for service lasted longer than stops that did not, for both vehicles and pedestrians. The median vehicle stop was 20 minutes with a call and 8 minutes without (difference 12 minutes, 95% CI 7 to 12); the median pedestrian stop was 20 minutes with a call and 10 minutes without (difference 10 minutes, 95% CI 5 to 10). Both gaps exceed every one of 5,000 random shuffles of the call label (permutation p-value about 0.0002). See the Q1 section of [`main.ipynb`](main.ipynb).

**Q2.** Injury-related traffic calls and reported injury collisions both peaked from 5 to 6 p.m. on weekdays. On weekends each series had two tied peak hours, sharing noon to 1 p.m. With four-hour intervals starting at midnight, 31% of weekend calls and 33% of weekend injury collision reports fell between noon and 4 p.m. [Q2 analysis notebook](notebooks/q2_injury_timing.ipynb) · [Data definitions and results](outputs/q2/README.md)

**Q3.** When analyzing 2025 data, use of force incidents do come disproportionally for specific call types. Compared to the citywide baseline of 2.93 use of force incidents per 1000 calls, the 'Violent/Weapons' calls have a rate ratio nearly 6 times higher than the citywide average (95% bootstrap CI ~3.6–8.5, higher than 1.0) Other categories such as 'Disturbance' and 'Stops and Proactive' are not very statistically distinguishable from the citywide average. Once adjusted for call volume, welfare and mental health calls don't appear to generate disproportionate force. 

**Q4.** Across Berkeley's 33 census tracts, traffic stops rise roughly in proportion to injury collisions: a tract with twice as many injury collisions gets about twice as many stops (Spearman rho 0.61, 95% CI 0.31 to 0.80; negative binomial elasticity 1.01, 95% CI 0.62 to 1.40). The result holds under every robustness check. At the level of BPD's 14 police beats, the relationship is too weak and noisy to detect with one year of data. See the Q4 section of [`main.ipynb`](main.ipynb).

## Data

| Source | Location in this repository |
| --- | --- |
| BPD Stop Data, Calls for Service, Collision Data (raw exports, retrieved 2026-11-26) | [`data/bpd/raw/`](data/bpd/raw/), described in [`data/bpd/README.md`](data/bpd/README.md) |
| Calendar-year 2025 extracts used in the analysis | [`data/bpd/2025/`](data/bpd/2025/) |
| BPD Use of Force (Q3) | [Raw records](data/raw_use_of_force.csv), [2025 extract](data/use_of_force_2025.csv) |
| Census tract and police beat boundaries (used by Q4) | [`data/boundaries/`](data/boundaries/), described in [`data/boundaries/README.md`](data/boundaries/README.md) |

Every raw file has a recorded source link and SHA-256 checksum in a `sources.csv` file next to it. A mirror of the BPD data is on [Hugging Face](https://huggingface.co/datasets/stat159-f26-team33/stat159-team33-bpd).

## Repository structure

```
.
├── main.ipynb                 # main narrative: summarises all results, no heavy computation
├── notebooks/                 # analysis notebooks, run in order by `make all`
│   ├── q1_01_stop_duration.ipynb          # Q1: stop duration with and without a call
│   ├── q2_injury_timing.ipynb             # Q2 hourly injury calls and collisions
│   ├── 02_uof_cfs_rates.ipynb             # Q3 use-of-force rates by call type
│   ├── q4_01_clean.ipynb                  # Q4: clean 2025 stops and collisions, assign areas, count
│   ├── q4_02_enforcement_vs_crashes.ipynb # Q4: maps, rank correlation, regression
│   └── q4_03_robustness.ipynb             # Q4: robustness checks and key numbers for the report
├── R/uof_cfs_functions.R       # Q3 call classification and use-of-force rates
├── scripts/
│   ├── bpd_data.py            # verify or re-download the raw BPD files
│   ├── prepare_bpd_2025.py    # build the 2025 extracts from the raw files
│   ├── q2_injury_timing.py    # Q2 local times, peak intervals and sensitivity checks
│   ├── q2_figure.py           # Q2 hourly and four-hour timing plots
│   ├── stop_duration.py       # Q1 helper functions (documented and tested)
│   └── enforcement.py         # Q4 helper functions (documented and tested)
├── tests/                     # unit tests for the scripts
├── data/
│   ├── bpd/                   # raw and 2025 BPD data, with sources and checksums
│   ├── boundaries/            # census tracts and police beats
│   └── processed/             # intermediate tables written by the notebooks
├── outputs/q2/                # Q2 figure, result tables and data definitions
├── results/                   # result tables read by main.ipynb
├── figures/                   # figures read by main.ipynb
├── environment.yml            # conda environment
└── Makefile                   # env, all, test, verify, data, clean
```

## Running the analysis

You need [conda](https://docs.conda.io/) (Miniforge, Mambaforge, Miniconda or Anaconda). From the repository root:

```bash
make env        # create the conda environment "bpd-team33" (or update it) and register its Python and R Jupyter kernels
make verify     # optional: check the raw data files against their recorded checksums
make test       # run the Python and R tests
make all        # run every notebook in order, then main.ipynb
```

The Makefile runs commands inside the environment, so you do not need to activate it first. To work interactively, activate it and open Jupyter, choosing **R (bpd-team33)** for the use-of-force notebook and **Python (bpd-team33)** for the other notebooks:

```bash
conda activate bpd-team33
jupyter lab
```

Other targets:

| Command | What it does |
| --- | --- |
| `make data` | Rebuild the 2025 extracts in `data/bpd/2025/` from the raw files |
| `make clean` | Delete generated tables and figures (`make all` recreates them) |

The Binder badge at the top of this page opens the repository in a browser.

### Reproducibility

* Notebooks run in a fixed order (listed in the `Makefile`), each reading the files the previous ones saved, so no step is recomputed downstream.
* Everything random uses a fixed seed (for example, the bootstrap in `scripts/enforcement.py` uses seed 159), so `make all` gives identical tables and figures on every run.
* `main.ipynb` only reads saved figures and tables; it does no analysis of its own.

## Testing

```bash
make test
```

runs the Python tests in [`tests/`](tests/) with `unittest` and the [Q3 R tests](tests/test_uof_cfs.R) with `testthat`. The Q2 tests cover local dates, midnight boundaries, injury definitions and tied peak hours. The Q4 tests in [`tests/test_enforcement.py`](tests/test_enforcement.py) cover coordinate conversion, matching points to areas, parsing and categorizing Vehicle Code sections, the bootstrap correlation, and the count regression (checked against simulated data with known answers).

## Authors and contributions

> **TODO (team):** team member names, and a link to the contributions and reflections notebook.

## Use of AI tools

See [`ai-documentation.txt`](ai-documentation.txt).

> **TODO (team):** create this file.

## License

> **TODO (team):** choose licenses for code, data and text (the course suggests Victoria Stodden's Reproducible Research Standard) and add a `LICENSE` file.
