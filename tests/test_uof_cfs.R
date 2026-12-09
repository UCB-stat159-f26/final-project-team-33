library(testthat)
source("../R/uof_cfs_functions.R")

test_that("normalize_block_address strips suffixes, BLOCK OF, and punctuation", {
  raw <- c("2100 Block of Shattuck Ave.", "1400 UNIVERSITY AVENUE", NA)
  out <- normalize_block_address(raw)
  expect_equal(out, c("2100 SHATTUCK", "1400 UNIVERSITY", ""))
})

test_that("categorize_cfs_call_type maps codes to expected categories", {
  raw <- c("5150 MENTAL HEALTH", "415 DISTURBANCE", "245 ASSAULT", "CFS T STOP", "459 BURGLARY", "999 MISC")
  out <- categorize_cfs_call_type(raw)
  expect_equal(out, c(
    "Mental Health / Welfare", "Disturbance", "Violent / Weapons",
    "Stops & Proactive", "Property / Theft", "Other / Admin"
  ))
})

test_that("aggregate_uof_incidents collapses rows and takes max force level", {
  mock_uof <- data.frame(
    Incident.Number = c("INC1", "INC1", "INC2"),
    OccurredDate = c("2025-03-10", "2025-03-10", "2025-03-11"),
    Block.Address = c("2100 Block of Shattuck Ave", "2100 Block of Shattuck Ave", "1000 Ashby Ave"),
    Use.of.Force.Level = c("Level 1", "Level 3", "Level 1"),
    Use.of.Force.Reason = c("Active Resistance", "Active Resistance", "Non-Compliance"),
    Subject.Arrested = c("No", "Yes", "No"),
    stringsAsFactors = FALSE
  )
  out <- aggregate_uof_incidents(mock_uof)
  expect_equal(nrow(out), 2)
  expect_equal(out$max_force_level[out$Incident.Number == "INC1"], "Level 3")
  expect_equal(out$any_arrested[out$Incident.Number == "INC1"], "Yes")
  expect_equal(out$force_applications[out$Incident.Number == "INC1"], 2)
})

test_that("analyze_uof_cfs_rates joins, computes rate ratios, and runs chi-square", {
  mock_uof <- data.frame(
    Incident.Number = c("U1", "U2", "U3", "U4"),
    OccurredDate = c("2025-05-01", "2025-05-02", "2025-05-03", "2025-05-04"),
    Block.Address = c("100 MAIN ST", "200 OAK AVE", "300 PINE RD", "400 ELM WAY"),
    Use.of.Force.Level = c("Level 2", "Level 1", "Level 1", "Level 2"),
    Use.of.Force.Reason = c("Resistance", "Resistance", "Resistance", "Resistance"),
    Subject.Arrested = c("Yes", "No", "No", "Yes"),
    stringsAsFactors = FALSE
  )
  uof_inc <- aggregate_uof_incidents(mock_uof)

  mock_cfs <- data.frame(
    Incident_Number = paste0("C", 1:8),
    Source = c(rep("911", 7), "Officer Initiated"),
    CreateDatetime = c(
      "2025-05-01 18:00:00", "2025-05-02 18:00:00", "2025-05-03 18:00:00",
      "2025-05-04 18:00:00", "2025-05-05 18:00:00", "2025-05-06 18:00:00",
      "2025-05-07 18:00:00", "2025-05-08 18:00:00"
    ),
    Block_Address = c("100 MAIN ST", "200 OAK AVE", "300 PINE RD", "400 ELM WAY",
                      "500 ASH ST", "600 CEDAR ST", "700 MAPLE ST", "800 BIRCH ST"),
    Call_Type = c("5150", "415", "415", "245", "5150", "415", "245", "5150"),
    Dispositions = rep("Primary Case", 8),
    stringsAsFactors = FALSE
  )

  res <- analyze_uof_cfs_rates(uof_inc, mock_cfs, n_boot = 200L, seed = 42L)
  expect_equal(nrow(res$merged_incidents), 4)
  expect_equal(res$match_rate, 1)
  expect_s3_class(res$chi2_test, "htest")
  expect_true(all(res$rates_table$rr_ci_low <= res$rates_table$rr_ci_high))
})