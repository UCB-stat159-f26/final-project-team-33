# Injury-related traffic calls and collisions in Berkeley, 2025

Do injury-related traffic calls and reported injury collisions peak at the same time of day? In the 2025 records, both peak from **5 to 6 p.m. on weekdays**. On weekends they share a **noon to 1 p.m.** peak, with another hour tied for first in each source. The analysis compares the timing of dispatch and crash reports. [Analysis notebook](q2_01_injury_timing.ipynb)

## Inputs and definitions

The analysis uses 625 injury-related calls and 499 collision reports. Dispatch codes 1180, 1181 and 20001 identify calls involving injuries. The primary collision definition includes minor, serious, possible and unspecified injury. Five additional collision reports are classified as fatal. Q4 includes those reports in its total of 504 injury collisions. Q2 includes them in a sensitivity check alongside checks for unknown-injury calls and cold reports.

Dispatch timestamps are converted to Berkeley local time before selecting the hour and day group. The reported local date and time identify when a collision occurred. Saturday and Sunday count as weekends. Each percentage uses the total for that source and day group. Traffic volume by hour would be needed to estimate risk per trip.

The notebook reads `calls_for_service.csv` and `collisions.csv` from `data/bpd/2025/` when present. Otherwise it reads the same files from the team's archived dataset. Each file is checked against its SHA-256 digest. [Hugging Face data revision](https://huggingface.co/datasets/stat159-f26-team33/stat159-team33-bpd/tree/aba8e17e49b02413255e513ad01fba41a8b206ad/2025)

## Reproduce Q2

Use the repository’s Conda environment from the project root. This command creates or updates the environment and registers its Python and R Jupyter kernels.

```bash
make env
```

To rerun just the Q2 tests and notebook, activate the environment and run the commands below. The notebook regenerates the four outputs: the figure in `figures/` and the three tables in `results/`.

```bash
conda activate bpd-team33
python -B -m unittest discover -s tests -p 'test_q2_injury_timing.py'
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=bpd-team33 \
  --ExecutePreprocessor.record_timing=False notebooks/q2_01_injury_timing.ipynb
```

The project’s `make all` target also runs Q2 before the main narrative.

## Read the outputs

| File | Contents |
| --- | --- |
| [q2_timing.csv](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/results/q2_timing.csv) | Counts and percentages in all 24 hourly and six four-hour intervals, including empty intervals. |
| [q2_peak_intervals.csv](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/results/q2_peak_intervals.csv) | Highest-count intervals for each source, day group and width. `tied` flags every row sharing first place. |
| [q2_window_alignment.csv](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/results/q2_window_alignment.csv) | Busiest four-hour intervals after shifting the boundary by zero, one, two or three hours. |
| [q2_injury_timing.png](https://github.com/UCB-stat159-f26/final-project-team-33/blob/main/figures/q2_injury_timing.png) | Weekday and weekend distributions, with distinct fills and peak markers for each source. |

Intervals include their start and exclude their end. In the boundary comparison, a clock interval ending at an earlier hour crosses midnight. Each event keeps its own day group. On weekends, three of four alignments yield a shared busiest interval. With boundaries one hour past the primary alignment, calls peak from 9 a.m. to 1 p.m. and collision reports from 1 to 5 p.m.

![Distributions of weekday and weekend injuries. Injury-related traffic calls use solid blue bars and circles. Reported injury collisions use hatched red bars and diamonds.](../figures/q2_injury_timing.png)
