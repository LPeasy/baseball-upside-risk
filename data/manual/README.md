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
