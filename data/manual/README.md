# Manual Draft Upgrade Templates

These CSVs are production inputs. The Spotrac PDF import populates signing status, slot values, and signing bonuses. Bio and career-status files remain source-specific manual upgrades. Do not paste example rows into production files.

Preferred join key: `draft_year + overall_pick`.

Secondary reconciliation key: normalized `player_name + draft_team + school_or_team`, used only when `overall_pick` is blank.

Example signing-status row:

```csv
draft_year,overall_pick,player_name,draft_team,school_or_team,signed_flag,source_name,source_url_or_file,source_local_file,source_canonical_url,source_year,confidence_label,limitation_note
2025,1,Eli Willits,WSH,Fort Cobb-Broxton HS (OK),Signed,Example public signing tracker,data/raw/source_artifacts/example.pdf | https://example.com,data/raw/source_artifacts/example.pdf,https://example.com,2025,High,Example only; do not use this row.
```

Example bonus row:

```csv
draft_year,overall_pick,player_name,draft_team,school_or_team,signing_bonus,currency,reference_year,source_name,source_url_or_file,source_local_file,source_canonical_url,source_year,confidence_label,limitation_note
2025,1,Eli Willits,WSH,Fort Cobb-Broxton HS (OK),0,USD,2025,Example public signing tracker,data/raw/source_artifacts/example.pdf | https://example.com,data/raw/source_artifacts/example.pdf,https://example.com,2025,High,Example only; do not use this row.
```

Validation fails on duplicate primary keys, duplicate secondary keys, missing source metadata, and conflicting non-null values.

## Residual Research Source Files

The normal build also recognizes these optional source extracts:

| Source file | Purpose |
| --- | --- |
| `data/raw/manual_extracts/tbc_amateur_draft_register_2012_2025.csv` | Licensed fallback source for historical/current 2012-2025 signed/unsigned status. |
| `data/raw/source_artifacts/baseball_reference_draft_2012_2025/baseball_reference_draft_2012_2025.csv` | Public-first Baseball-Reference cache for historical/current signed status. |
| `data/raw/source_artifacts/tbc_public_draft_round_2012_2025/tbc_public_draft_signing_status_2012_2025.csv` | Targeted public TBC fallback for BRef rows with unknown signed status. |
| `data/raw/manual_extracts/perfect_game_draft_signings_2012_2025.csv` | Perfect Game public fallback extract for historical/current signed status. |
| `data/raw/manual_extracts/tbc_minor_league_stats_history_2012_2016.csv` | Preferred licensed source for MiLB player-season level progression. |
| `data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016.csv` | Opt-in MLB Stats API fallback cache for MiLB level progression. |
| `data/raw/manual_extracts/baseball_nil_player_level_contracts.csv` | Licensed/FOIA/explicit-public de-identified NIL actuals. |
| `data/raw/manual_extracts/tbc_draft_register_2025.csv` | Preferred source for 2025 draftee bio and current-status enrichment. |

Run `python -m baseball_upside.acquire --build-all` after adding any of these files.
