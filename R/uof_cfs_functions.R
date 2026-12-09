library(dplyr)
library(stringr)
library(lubridate)

#' @param address Chr.vector of raw addresses.
#' @return Chr.vector of normalized address strings.
normalize_block_address <- function(address) {
  cleaned <- ifelse(is.na(address), "", toupper(trimws(as.character(address))))
  cleaned <- str_replace_all(cleaned, "\\bBLOCK OF\\b", "")
  cleaned <- str_replace_all(
    cleaned,
    "\\b(AVE|AVENUE|ST|STREET|WAY|RD|ROAD|BLVD|BOULEVARD|DR|DRIVE|PL|PLACE|CT|COURT|TER|TERRACE|LN|LANE|PKWY|PARKWAY)\\b",
    ""
  )
  cleaned <- str_replace_all(cleaned, "[^A-Z0-9\\s]", " ")
  trimws(str_replace_all(cleaned, "\\s+", " "))
}

#' @param call_type Chr.vector of raw CFS Call_Type values.
#' @return Chr.vector of standardized call categories.
categorize_cfs_call_type <- function(call_type) {
  ct <- ifelse(is.na(call_type), "", toupper(as.character(call_type)))
  case_when(
    str_detect(ct, "5150|1042|1067|1057AR|SUICID|MENTAL|WELFARE") ~ "Mental Health / Welfare",
    str_detect(ct, "415|602L|647F|DISTURB|TRESPASS") ~ "Disturbance",
    str_detect(ct, "242|243|245|211|215|261|273|417|GUN|1071|246|BATTERY|ASSAULT|ROBBERY|WEAPON") ~ "Violent / Weapons",
    str_detect(ct, "CFS T |1194|CFS SEC|SUSPER|SUSCIR|SUSVEH|1196|FLAG|STOP|SECURITY CHECK") ~ "Stops & Proactive",
    str_detect(ct, "484|487|459|10851|594|530|THEFT|BURGLARY|STOLEN|VANDALISM") ~ "Property / Theft",
    TRUE ~ "Other / Admin"
  )
}

#' @param uof_df Df of UOF records containing Incident.Number,
#' @return DF with one row per unique Incident.Number.
aggregate_uof_incidents <- function(uof_df) {
  level_map <- c("Not Appl" = 0L, "Level 1" = 1L, "Level 2" = 2L, "Level 3" = 3L, "Level 4" = 4L)
  inv_map <- c("0" = "Not Appl", "1" = "Level 1", "2" = "Level 2", "3" = "Level 3", "4" = "Level 4")

  uof_df |>
    mutate(
      clean_level = trimws(as.character(`Use.of.Force.Level`)),
      level_num = coalesce(unname(level_map[clean_level]), 0L),
      norm_addr = normalize_block_address(`Block.Address`)
    ) |>
    group_by(`Incident.Number`) |>
    summarise(
      date = first(OccurredDate),
      norm_addr = first(norm_addr),
      primary_reason = first(`Use.of.Force.Reason`),
      max_level_num = max(level_num, na.rm = TRUE),
      any_arrested = ifelse(any(`Subject.Arrested` == "Yes", na.rm = TRUE), "Yes", "No"),
      force_applications = n(),
      .groups = "drop"
    ) |>
    mutate(max_force_level = unname(inv_map[as.character(max_level_num)]))
}

#' @param uof_inc DF output from aggregate_uof_incidents().
#' @param cfs_df DF of CFS records.
#' @param n_boot Integer. Number of bootstrap resamples.
#' @param seed Integer. Random seed for reproducibility.
#' @return A list containing merged_incidents, rates_table, severity_table, chi2_test (htest), cramers_v (numeric), citywide_rate_per_1k (numeric),
#'   and match_rate (numeric).
analyze_uof_cfs_rates <- function(uof_inc, cfs_df, n_boot = 5000L, seed = 42L) {
  set.seed(seed)

  cfs_disp <- cfs_df |>
    filter(!Source %in% c("Officer Initiated", "On View", "Traffic Stop")) |>
    mutate(
      dt_utc = ymd_hms(CreateDatetime, tz = "UTC"),
      date_pac = format(with_tz(dt_utc, tzone = "America/Los_Angeles"), "%Y-%m-%d"),
      norm_addr = normalize_block_address(Block_Address),
      call_category = categorize_cfs_call_type(Call_Type)
    )

  merged <- inner_join(
    uof_inc,
    cfs_disp |> select(Incident_Number, date_pac, norm_addr, Call_Type, call_category, Dispositions),
    by = c("date" = "date_pac", "norm_addr" = "norm_addr")
  ) |>
    mutate(
      match_priority = as.integer(str_detect(coalesce(Dispositions, ""), "Primary Case|Arrest|Mental Health"))
    ) |>
    arrange(`Incident.Number`, desc(match_priority)) |>
    distinct(`Incident.Number`, .keep_all = TRUE)

  call_counts <- cfs_disp |> count(call_category, name = "total_calls")
  force_counts <- merged |> count(call_category, name = "force_incidents")

  summary_df <- left_join(call_counts, force_counts, by = "call_category") |>
    mutate(force_incidents = coalesce(force_incidents, 0L))

  tot_calls <- sum(summary_df$total_calls)
  tot_force <- sum(summary_df$force_incidents)
  city_rate <- (tot_force / tot_calls) * 1000
  p_all <- tot_force / tot_calls

  summary_df <- summary_df |>
    mutate(
      rate_per_1k = (force_incidents / total_calls) * 1000,
      rate_ratio = rate_per_1k / city_rate
    )

  ci_low <- numeric(nrow(summary_df))
  ci_high <- numeric(nrow(summary_df))

  for (i in seq_len(nrow(summary_df))) {
    ni <- summary_df$total_calls[i]
    ki <- summary_df$force_incidents[i]
    if (ni == 0 || ki == 0) {
      ci_low[i] <- 0
      ci_high[i] <- 0
    } else {
      bk_i <- rbinom(n_boot, size = ni, prob = ki / ni)
      bk_all <- rbinom(n_boot, size = tot_calls, prob = p_all)
      brr <- (bk_i / ni) / pmax(bk_all / tot_calls, 1e-9)
      ci_low[i] <- unname(quantile(brr, 0.025))
      ci_high[i] <- unname(quantile(brr, 0.975))
    }
  }

  summary_df$rr_ci_low <- ci_low
  summary_df$rr_ci_high <- ci_high
  summary_df <- summary_df |> arrange(desc(rate_ratio))

  sev_df <- merged |>
    filter(max_force_level != "Not Appl") |>
    mutate(severity_tier = ifelse(max_force_level == "Level 1", "Level 1 (Low)", "Level 2+ (Elevated)"))

  ct <- table(sev_df$call_category, sev_df$severity_tier)
  chi_res <- suppressWarnings(chisq.test(ct))
  if (any(chi_res$expected < 5)) {
    chi_res <- chisq.test(ct, simulate.p.value = TRUE, B = 5000)
  }
  cramers_v <- sqrt(unname(chi_res$statistic) / (sum(ct) * (min(dim(ct)) - 1)))

  list(
    merged_incidents = merged,
    rates_table = summary_df,
    severity_table = as.data.frame.matrix(ct),
    chi2_test = chi_res,
    cramers_v = cramers_v,
    citywide_rate_per_1k = city_rate,
    match_rate = nrow(merged) / nrow(uof_inc)
  )
}