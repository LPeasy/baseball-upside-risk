# Data Import Log

| source_group | file | rows_imported | columns_imported | table_name | workbook_range | source_path |
|---|---|---:|---:|---|---|---|
| seed | seed_inputs.csv | 17 | 9 | tbl_seed_seed_inputs | Data!A49:I66 | pro_baseball_upside_model_codex_package/data/seed_inputs.csv |
| seed | transition_probabilities_seed.csv | 6 | 8 | tbl_seed_transition_probabilities_seed | Data!A71:H77 | pro_baseball_upside_model_codex_package/data/transition_probabilities_seed.csv |
| seed | draft_source_summary_2025.csv | 13 | 4 | tbl_seed_draft_source_summary_2025 | Data!A82:D95 | pro_baseball_upside_model_codex_package/data/draft_source_summary_2025.csv |
| seed | draft_to_mlb_by_round_karcher.csv | 12 | 7 | tbl_seed_draft_to_mlb_by_round_karcher | Data!A100:G112 | pro_baseball_upside_model_codex_package/data/draft_to_mlb_by_round_karcher.csv |
| seed | draft_slot_value_ranges_2025.csv | 11 | 6 | tbl_seed_draft_slot_value_ranges_2025 | Data!A117:F128 | pro_baseball_upside_model_codex_package/data/draft_slot_value_ranges_2025.csv |
| seed | minor_league_salary_ranges.csv | 5 | 5 | tbl_seed_minor_league_salary_ranges | Data!A133:E138 | pro_baseball_upside_model_codex_package/data/minor_league_salary_ranges.csv |
| seed | mlb_salary_anchors_2026.csv | 9 | 4 | tbl_seed_mlb_salary_anchors_2026 | Data!A143:D152 | pro_baseball_upside_model_codex_package/data/mlb_salary_anchors_2026.csv |
| seed | terminal_states.csv | 8 | 4 | tbl_seed_terminal_states | Data!A157:D165 | pro_baseball_upside_model_codex_package/data/terminal_states.csv |
| seed | outputs_spec.csv | 13 | 2 | tbl_seed_outputs_spec | Data!A170:B183 | pro_baseball_upside_model_codex_package/data/outputs_spec.csv |
| seed | source_register.csv | 11 | 4 | tbl_seed_source_register | Data!A188:D199 | pro_baseball_upside_model_codex_package/data/source_register.csv |
| seed | workbook_tabs.csv | 16 | 2 | tbl_seed_workbook_tabs | Data!A204:B220 | pro_baseball_upside_model_codex_package/data/workbook_tabs.csv |
| model_ready | transition_probabilities.csv | 8 | 14 | tbl_model_ready_transition_probabilities | Data!A225:N233 | outputs/model_ready/transition_probabilities.csv |
| model_ready | direct_hs_draft_rate_inputs.csv | 5 | 19 | tbl_model_ready_direct_hs_draft_rate_inputs | Data!A238:S243 | outputs/model_ready/direct_hs_draft_rate_inputs.csv |
| model_ready | draft_pick_level_2025.csv | 615 | 37 | external_source_table | External only | outputs/model_ready/draft_pick_level_2025.csv |
| model_ready | draft_source_distribution.csv | 3 | 13 | external_source_table | External only | outputs/model_ready/draft_source_distribution.csv |
| model_ready | signing_probability_by_source_round.csv | 12 | 18 | external_source_table | External only | outputs/model_ready/signing_probability_by_source_round.csv |
| model_ready | signing_probability_sabr_karcher_prior.csv | 56 | 14 | external_source_table | External only | outputs/model_ready/signing_probability_sabr_karcher_prior.csv |
| model_ready | signing_bonus_distribution.csv | 6 | 33 | tbl_model_ready_signing_bonus_distribution | Data!A248:AG254 | outputs/model_ready/signing_bonus_distribution.csv |
| model_ready | drafted_to_mlb_probability.csv | 60 | 20 | tbl_model_ready_drafted_to_mlb_probability | Data!A259:T319 | outputs/model_ready/drafted_to_mlb_probability.csv |
| model_ready | drafted_to_mlb_probability_sabr_karcher_prior.csv | 160 | 15 | external_source_table | External only | outputs/model_ready/drafted_to_mlb_probability_sabr_karcher_prior.csv |
| model_ready | drafted_to_mlb_probability_modern_vs_karcher.csv | 12 | 20 | external_source_table | External only | outputs/model_ready/drafted_to_mlb_probability_modern_vs_karcher.csv |
| model_ready | drafted_to_mlb_modern_validation.csv | 36 | 26 | external_source_table | External only | outputs/model_ready/drafted_to_mlb_modern_validation.csv |
| model_ready | historical_draft_signing_status_2012_2025.csv | 12978 | 36 | external_source_table | External only | outputs/model_ready/historical_draft_signing_status_2012_2025.csv |
| model_ready | signing_probability_modern_by_source_round.csv | 141 | 23 | external_source_table | External only | outputs/model_ready/signing_probability_modern_by_source_round.csv |
| model_ready | drafted_to_mlb_signed_modern_validation.csv | 41 | 25 | external_source_table | External only | outputs/model_ready/drafted_to_mlb_signed_modern_validation.csv |
| model_ready | retrosheet_mlb_career_role_validation_2012_2016.csv | 3100 | 52 | external_source_table | External only | outputs/model_ready/retrosheet_mlb_career_role_validation_2012_2016.csv |
| model_ready | milb_payoff_inputs.csv | 10 | 32 | tbl_model_ready_milb_payoff_inputs | Data!A324:AF334 | outputs/model_ready/milb_payoff_inputs.csv |
| model_ready | milb_level_progression_2012_2016.csv | 16382 | 24 | external_source_table | External only | outputs/model_ready/milb_level_progression_2012_2016.csv |
| model_ready | mlb_salary_distribution_inputs.csv | 13 | 28 | tbl_model_ready_mlb_salary_distribution_inputs | Data!A339:AB352 | outputs/model_ready/mlb_salary_distribution_inputs.csv |
| model_ready | salary_escalation_inputs.csv | 1 | 18 | tbl_model_ready_salary_escalation_inputs | Data!A357:R358 | outputs/model_ready/salary_escalation_inputs.csv |
| model_ready | career_length_distribution.csv | 5 | 26 | tbl_model_ready_career_length_distribution | Data!A363:Z368 | outputs/model_ready/career_length_distribution.csv |
| model_ready | superstar_tail_inputs.csv | 2 | 30 | tbl_model_ready_superstar_tail_inputs | Data!A373:AD375 | outputs/model_ready/superstar_tail_inputs.csv |
| model_ready | nil_scenario_inputs.csv | 4 | 20 | tbl_model_ready_nil_scenario_inputs | Data!A380:T384 | outputs/model_ready/nil_scenario_inputs.csv |
| model_ready | nil_baseball_player_level_research_register.csv | 6 | 25 | external_source_table | External only | outputs/model_ready/nil_baseball_player_level_research_register.csv |
| model_ready | draft_pick_bio_status_2025.csv | 615 | 27 | external_source_table | External only | outputs/model_ready/draft_pick_bio_status_2025.csv |
| model_ready | data_quality_register.csv | 24 | 12 | tbl_model_ready_data_quality_register | Data!A389:L413 | outputs/model_ready/data_quality_register.csv |
| model_ready | model_card_inputs.csv | 17 | 13 | tbl_model_ready_model_card_inputs | Data!A418:M435 | outputs/model_ready/model_card_inputs.csv |
