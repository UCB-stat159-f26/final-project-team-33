library(ggplot2)
library(tidyr)
source("R/uof_cfs_functions.R")

dir.create("results", showWarnings = FALSE)

uof <- read.csv("data/use_of_force_2025.csv", check.names = FALSE)
cfs <- read.csv("data/calls_for_service_2025.csv", check.names = FALSE)

uof_inc <- aggregate_uof_incidents(uof)
res <- analyze_uof_cfs_rates(uof_inc, cfs, n_boot = 5000L, seed = 42L)

write.csv(res$rates_table, "results/uof_rate_ratios.csv", row.names = FALSE)
write.csv(res$severity_table, "results/uof_severity_contingency.csv", row.names = TRUE)

p1 <- ggplot(res$rates_table, aes(x = rate_ratio, y = reorder(call_category, rate_ratio))) +
  geom_vline(xintercept = 1.0, linetype = "dashed", color = "firebrick", linewidth = 0.8) +
  geom_errorbarh(aes(xmin = rr_ci_low, xmax = rr_ci_high), height = 0.2, color = "#1f77b4", linewidth = 0.9) +
  geom_point(size = 3, color = "#1f77b4") +
  labs(title = "Dispatched Use-of-Force Rate Ratio by Call Category (2025)", subtitle = sprintf("Citywide baseline = %.2f incidents per 1,000 dispatched calls (95%% Bootstrap CI, B = 5,000)", res$citywide_rate_per_1k),
x = "Relative Rate Ratio (vs. Citywide Dispatched Average)", y = NULL) +
  theme_minimal(base_size = 12)
ggsave("results/fig_uof_rate_ratios.png", p1, width = 8, height = 4.5, dpi = 300)

sev_long <- res$severity_table |>
  tibble::rownames_to_column("call_category") |>
  pivot_longer(-call_category, names_to = "severity_tier", values_to = "count") |>
  group_by(call_category) |>
  mutate(pct = count / sum(count))

p2 <- ggplot(sev_long, aes(x = pct, y = factor(call_category, levels = rev(res$rates_table$call_category)), fill = severity_tier)) +
  geom_col(width = 0.65) +
  scale_x_continuous(labels = scales::percent_format()) +
  scale_fill_manual(values = c("Level 1 (Low)" = "#4c78a8", "Level 2+ (Elevated)" = "#e45756")) +
  labs(title = "Force Severity Distribution Across Call Categories (2025)", subtitle = sprintf("Chi-Square = %.2f (df = %d, p = %.3f, Cramer's V = %.2f)", res$chi2_test$statistic, res$chi2_test$parameter, res$chi2_test$p.value, res$cramers_v), x = "Share of Matched Use-of-Force Incidents",
y = NULL, fill = "Max Force Level") +
  theme_minimal(base_size = 12)
ggsave("results/fig_uof_severity_by_call.png", p2, width = 8, height = 4.5, dpi = 300)