"""Local source anchors and deterministic seed inputs.

This module intentionally avoids network calls. Values come from the saved
requirements plan and local seed package, with weak areas marked as proxy or
assumption in generated outputs.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

NCAA_URL = "https://www.ncaa.org/sports/2015/3/6/estimated-probability-of-competing-in-professional-athletics.aspx"
NFHS_URL = "https://nfhs.org/stories/participation-in-high-school-sports-hits-record-high-with-sizable-increase-in-2024-25"
TBC_URL = "https://www.thebaseballcube.com/content/draft_year/2025/"
SABR_URL = "https://sabr.org/journal/article/the-chances-of-a-drafted-baseball-player-making-the-major-leagues-a-quantitative-study/"
MLB_MILB_CBA_URL = "https://www.mlb.com/amp/news/minor-leagues-new-collective-bargaining-agreement.html"
LAHMAN_URL = "https://cdalzell.github.io/Lahman/reference/Salaries.html"
AP_SALARY_URL = "https://www.washingtonpost.com/business/2026/04/09/mlb-payrolls-salaries-2026/56e708e2-3414-11f1-b85b-2cd751275c1d_story.html"
NIL_URL = "https://www.nilnewsstand.com/updates/college-sports-commission-nil-deal-report-march-2026"
NCAA_NIL_ASSIST_URL = "https://nilassist.ncaa.org/data-dashboard/"
OPENDORSE_NIL_AT_3_URL = "https://biz.opendorse.com/wp-content/uploads/2024/07/NIL-AT-3-The-Annual-Opendorse-Report-1.pdf"
RETROSHEET_HOME_URL = "https://www.retrosheet.org/"
RETROSHEET_CSV_DOWNLOADS_URL = "https://www.retrosheet.org/downloads/csvdownloads.html"
RETROSHEET_NOTICE_URL = "https://www.retrosheet.org/notice.txt"
RETROSHEET_BIODATA_URL = "https://www.retrosheet.org/downloads/biodata.zip"
RETROSHEET_ALLPLAYERS_URL = "https://retrosheet.org/downloads/allplayers.zip"
RETROSHEET_ATTRIBUTION = "Retrosheet attribution: The information used here was obtained free of charge from and is copyrighted by Retrosheet."
PLAN_FILE = "data-acquisition-plan-pro-baseball-upside-model.md"
RAW_PACKAGE_DIR = Path("data/raw/baseball_upside_raw_datasets")
MLB_DRAFT_JSON_URL = "https://raw.githubusercontent.com/CodeMateo15/CollegeBaseballStatsPackage/main/src/data/mlb_draft_cache/2025.json"

MANUAL_UPGRADE_TEMPLATES = {
    "draft_pick_signing_status_2025.csv": [
        "draft_year",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_or_team",
        "signed_flag",
        "source_name",
        "source_url_or_file",
        "source_local_file",
        "source_canonical_url",
        "source_year",
        "confidence_label",
        "limitation_note",
    ],
    "draft_slot_values_2025.csv": [
        "draft_year",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_or_team",
        "slot_value",
        "currency",
        "reference_year",
        "source_name",
        "source_url_or_file",
        "source_local_file",
        "source_canonical_url",
        "source_year",
        "confidence_label",
        "limitation_note",
    ],
    "signing_bonuses_2025.csv": [
        "draft_year",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_or_team",
        "signing_bonus",
        "currency",
        "reference_year",
        "source_name",
        "source_url_or_file",
        "source_local_file",
        "source_canonical_url",
        "source_year",
        "confidence_label",
        "limitation_note",
    ],
    "draft_pick_player_bio_2025.csv": [
        "draft_year",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_or_team",
        "birth_date",
        "hometown",
        "source_name",
        "source_url_or_file",
        "source_local_file",
        "source_canonical_url",
        "source_year",
        "confidence_label",
        "limitation_note",
    ],
    "draft_pick_career_status_2025.csv": [
        "draft_year",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_or_team",
        "highest_level_reached",
        "mlb_appearance_flag",
        "status_as_of",
        "source_name",
        "source_url_or_file",
        "source_local_file",
        "source_canonical_url",
        "source_year",
        "confidence_label",
        "limitation_note",
    ],
}

MANUAL_ANCHOR_COLUMNS = [
    "anchor_id",
    "value",
    "unit",
    "source_name",
    "source_url_or_file",
    "source_year",
    "quality_tier",
    "confidence_label",
    "input_type",
    "needs_upgrade",
    "limitation_note",
]

MANUAL_ANCHORS = [
    ["HS_BASEBALL_PARTICIPANTS_2024_25", 472598, "players", "NCAA probability table / NFHS participation survey", NCAA_URL, "2024-25", "Tier 1", "High", "empirical", False, "Annual participant stock, not a longitudinal cohort."],
    ["NCAA_BASEBALL_PARTICIPANTS_2024_25", 41580, "players", "NCAA probability table", NCAA_URL, "2024-25", "Tier 1", "High", "empirical", False, "Annual NCAA roster stock."],
    ["HS_TO_NCAA_BASEBALL_RATE", 0.088, "probability", "NCAA probability table", NCAA_URL, "2024-25", "Tier 1", "High", "empirical", False, "NCAA describes this as an approximation based on participation and turnover."],
    ["NCAA_DRAFT_ELIGIBLE_BASEBALL_2025", 9240, "players", "NCAA probability table", NCAA_URL, "2025", "Tier 1", "High", "derived", False, "NCAA draft-eligible approximation."],
    ["MLB_DRAFT_PICKS_2025", 615, "players", "NCAA probability table / Baseball Cube draft summary", TBC_URL, "2025", "Tier 1", "High", "empirical", False, "Annual draft count."],
    ["NCAA_DRAFTEES_2025", 452, "players", "NCAA probability table", NCAA_URL, "2025", "Tier 1", "High", "empirical", False, "NCAA players selected in MLB draft."],
    ["NCAA_TO_MAJOR_PRO_DRAFT_RATE", 0.049, "probability", "NCAA probability table", NCAA_URL, "2025", "Tier 1", "High", "empirical", False, "Approximate NCAA-to-pro draft rate."],
    ["TBC_TOTAL_PICKS_2025", 615, "players", "The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "High", "empirical", False, "Summary used because pick-level export may be premium-locked."],
    ["TBC_HIGH_SCHOOL_PLAYERS_2025", 123, "players", "The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "High", "empirical", False, "High-school source count."],
    ["TBC_COLLEGE_PLAYERS_2025", 491, "players", "The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "High", "empirical", False, "College source count; one pick remains outside HS/college in summary arithmetic."],
    ["TBC_SIGNED_2025", 576, "players", "The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "Medium-high", "empirical", False, "Current-year signing count."],
    ["TBC_UNSIGNED_2025", 39, "players", "The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "Medium-high", "empirical", False, "Current-year unsigned count."],
    ["NIL_GO_CLEARED_DEALS_MAR_2026", 21025, "deals", "College Sports Commission / NIL Go via NIL Newsstand", NIL_URL, "2026", "Tier 3", "Low-medium", "proxy", True, "All-sport Division I deal flow, not baseball-specific."],
    ["NIL_GO_CLEARED_VALUE_MAR_2026", 166500000, "USD", "College Sports Commission / NIL Go via NIL Newsstand", NIL_URL, "2026", "Tier 3", "Low-medium", "proxy", True, "All-sport Division I deal value, not baseball-specific."],
]

KARCHER_ROUNDS = [
    ("1", 1, 1, 0.972, 0.667, 0.468),
    ("2", 2, 2, 0.948, 0.494, 0.315),
    ("3", 3, 3, 0.935, 0.397, 0.216),
    ("4", 4, 4, 0.929, 0.350, 0.186),
    ("5", 5, 5, 0.921, 0.333, 0.186),
    ("6", 6, 6, 0.923, 0.244, 0.106),
    ("7", 7, 7, 0.927, 0.204, 0.090),
    ("8", 8, 8, 0.923, 0.244, 0.106),
    ("9", 9, 9, 0.910, 0.178, 0.078),
    ("10", 10, 10, 0.879, 0.175, 0.083),
    ("11_to_15", 11, 15, 0.861, 0.127, 0.052),
    ("16_to_20", 16, 20, 0.816, 0.099, 0.044),
]

MILB_SALARIES = [
    ("Rookie", 20000, 24500, 29000),
    ("Single-A", 26000, 29500, 33000),
    ("High-A", 27000, 30500, 34000),
    ("Double-A", 30000, 33500, 37000),
    ("Triple-A", 36000, 39000, 42000),
]


def ensure_manual_sources(project_root: Path) -> Path:
    path = project_root / "data" / "manual" / "source_anchors.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        pd.DataFrame(MANUAL_ANCHORS, columns=MANUAL_ANCHOR_COLUMNS).to_csv(path, index=False)
    ensure_manual_upgrade_templates(project_root)
    return path


def ensure_manual_upgrade_templates(project_root: Path) -> None:
    manual_dir = project_root / "data" / "manual"
    manual_dir.mkdir(parents=True, exist_ok=True)
    for filename, columns in MANUAL_UPGRADE_TEMPLATES.items():
        path = manual_dir / filename
        if not path.exists():
            pd.DataFrame(columns=columns).to_csv(path, index=False)
        else:
            df = pd.read_csv(path, dtype="string")
            changed = False
            for column in columns:
                if column not in df.columns:
                    df[column] = ""
                    changed = True
            if changed:
                df[columns].to_csv(path, index=False)


def load_anchors(project_root: Path) -> pd.DataFrame:
    path = ensure_manual_sources(project_root)
    return pd.read_csv(path, dtype={"source_year": "string"})


def anchor_values(anchors: pd.DataFrame) -> dict[str, float]:
    return dict(zip(anchors["anchor_id"], anchors["value"].astype(float)))


def meta(source_name: str, source_url: str, source_year: str, tier: str, confidence: str, input_type: str, needs_upgrade: bool, note: str) -> dict:
    return {
        "source_name": source_name,
        "source_url_or_file": source_url,
        "source_year": source_year,
        "quality_tier": tier,
        "confidence_label": confidence,
        "input_type": input_type,
        "needs_upgrade": needs_upgrade,
        "limitation_note": note,
    }
