library(testthat)
source("R/uof_cfs_functions.R")

test_that("normalize_block_address standardizes street suffixes and block phrasing", {
  res <- normalize_block_address(c("2100 Block of Shattuck", "2100 SHATTUCK AVE"))
  expect_equal(res, c("2100 SHATTUCK", "2100 SHATTUCK"))})
test_that("categorize_cfs_call_type maps core BPD CAD codes accurately", {
  res <- categorize_cfs_call_type(c("CFS 5150 - Mentally Ill", "CFS 415 - Disturbance", "CFS 242 - Battery"))
  expect_equal(res, c("Mental Health / Welfare", "Disturbance", "Violent / Weapons"))})
test_that("aggregate_uof_incidents collapses multi-officer rows to max force level", {
  df <- data.frame(`Incident.Number` = c(101, 101), OccurredDate = c("2025-01-01", "2025-01-01"), `Block.Address` = c("2000 Block of University", "2000 Block of University"),
  `Use.of.Force.Reason` = c("5150 Detention", "5150 Detention"), `Use.of.Force.Level` = c("Level 1 ", "Level 3 "), `Subject.Arrested` = c("No", "Yes"),
  check.names = FALSE)
  agg <- aggregate_uof_incidents(df)
  expect_equal(nrow(agg), 1)
  expect_equal(agg$max_force_level, "Level 3")
  expect_equal(agg$any_arrested, "Yes")
})

test_that("analyze_uof_cfs_rates is deterministic under a fixed seed", {
  uof_inc <- data.frame(
    `Incident.Number` = 1:4,
    date = rep("2025-02-01", 4),
    norm_addr = c("2000 SHATTUCK", "2100 SHATTUCK", "2200 SHATTUCK", "2300 SHATTUCK"),
    max_force_level = c("Level 1", "Level 2", "Level 1", "Level 3"),
    check.names = FALSE)
  cfs_df <- data.frame(
    Incident_Number = paste0("2025-", 1:4),
    CreateDatetime = rep("2025/02/01 18:00:00+00", 4),
    Call_Type = c("CFS 242 - Battery", "CFS 242 - Battery", "CFS 415 - Disturbance", "CFS 5150 - Mentally Ill"),
    Source = rep("911 Call", 4),
    Dispositions = rep("Primary Case", 4),
    Block_Address = c("2000 SHATTUCK AVE", "2100 SHATTUCK AVE", "2200 SHATTUCK AVE", "2300 SHATTUCK AVE"))
  r1 <- analyze_uof_cfs_rates(uof_inc, cfs_df, n_boot = 200, seed = 42)
  r2 <- analyze_uof_cfs_rates(uof_inc, cfs_df, n_boot = 200, seed = 42)
  expect_equal(r1$rates_table, r2$rates_table)})