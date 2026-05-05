"""Parse a repo-local Spotrac MLB Draft PDF into source-faithful CSVs."""

from __future__ import annotations

import re
import json
import shutil
from pathlib import Path

import pandas as pd

SPOTRAC_CANONICAL_URL = "https://www.spotrac.com/mlb/draft/_/year/2025/sort/pick"
SPOTRAC_SOURCE_NAME = "Spotrac 2025 MLB Draft Tracker"
SPOTRAC_SOURCE_LOCAL_FILE = "data/raw/source_artifacts/spotrac_2025_mlb_draft_picker.pdf"
PICKS_CSV = "data/raw/manual_extracts/spotrac_2025_mlb_draft_picks.csv"
BONUS_POOL_CSV = "data/raw/manual_extracts/spotrac_2025_mlb_bonus_pool.csv"
RECONCILIATION_CSV = "data/raw/manual_extracts/spotrac_2025_mlb_draft_reconciliation_report.csv"
EXTERNAL_DRAFT_JSON = "data/raw/baseball_upside_raw_datasets/raw/external_downloads/mlb_draft_2025_github_raw.json"

TEAM_CODES = {
    "ARI", "ATH", "ATL", "BAL", "BOS", "CHC", "CHW", "CIN", "CLE", "COL",
    "DET", "HOU", "KC", "LAA", "LAD", "MIA", "MIL", "MIN", "NYM", "NYY",
    "PHI", "PIT", "SD", "SEA", "SF", "STL", "TB", "TEX", "TOR", "WSH",
}
POSITIONS = {"P", "C", "1B", "2B", "3B", "SS", "OF", "TWP"}
SOURCE_TYPES = {"HS", "CO", "JC"}
NOISE = {"PPI", "Comp.", "Comp. Bal.", "Bal.", ">", "", "", "\ue1d8", "\uf00b", "", ""}
TEAM_NAME_TO_CODE = {
    "Arizona Diamondbacks": "ARI",
    "Athletics": "ATH",
    "Sacramento Athletics": "ATH",
    "Atlanta Braves": "ATL",
    "Baltimore Orioles": "BAL",
    "Boston Red Sox": "BOS",
    "Chicago Cubs": "CHC",
    "Chicago White Sox": "CHW",
    "Cincinnati Reds": "CIN",
    "Cleveland Guardians": "CLE",
    "Colorado Rockies": "COL",
    "Detroit Tigers": "DET",
    "Houston Astros": "HOU",
    "Kansas City Royals": "KC",
    "Los Angeles Angels": "LAA",
    "Los Angeles Dodgers": "LAD",
    "Miami Marlins": "MIA",
    "Milwaukee Brewers": "MIL",
    "Minnesota Twins": "MIN",
    "New York Mets": "NYM",
    "New York Yankees": "NYY",
    "Philadelphia Phillies": "PHI",
    "Pittsburgh Pirates": "PIT",
    "San Diego Padres": "SD",
    "Seattle Mariners": "SEA",
    "San Francisco Giants": "SF",
    "St. Louis Cardinals": "STL",
    "Tampa Bay Rays": "TB",
    "Texas Rangers": "TEX",
    "Toronto Blue Jays": "TOR",
    "Washington Nationals": "WSH",
}


def clean_line(line: str) -> str:
    for token in ["\uf00b", "\ue1d8", "", "", "", ""]:
        line = line.replace(token, "")
    return re.sub(r"\s+", " ", line.strip())


def norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def team_to_code(value: object) -> str:
    text = str(value or "").strip()
    return TEAM_NAME_TO_CODE.get(text, text)


def parse_money(value: str) -> int | None:
    value = value.strip()
    if not value.startswith("$"):
        return None
    return int(value.replace("$", "").replace(",", ""))


def join_wrapped(lines: list[str]) -> str:
    out = ""
    for line in lines:
        if not out:
            out = line
        elif out.endswith("-"):
            out += line
        elif line.startswith("("):
            out += " " + line
        else:
            out += " " + line
    return out.strip()


def clean_player_name(value: str) -> str:
    text = value.strip()
    text = re.sub(r"^Draft-compensation\s+", "", text)
    text = re.sub(r"^Comp\.\s*Bal\.\s+", "", text)
    text = re.sub(r"^Comp\.\s+", "", text)
    text = re.sub(r"^(?:[A-Z]{2,3}\s*>\s*)+[A-Z]{2,3}\s+", "", text)
    text = re.sub(r"^>\s*[A-Z]{2,3}\s+", "", text)
    return text.strip()


def extract_pdf_text(pdf_path: Path) -> str:
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required only for importing the Spotrac PDF.") from exc
    doc = fitz.open(pdf_path)
    return "\n".join(page.get_text("text") or "" for page in doc)


def _main_table_lines(text: str) -> list[str]:
    lines = [clean_line(line) for line in text.splitlines()]
    lines = [line for line in lines if line]
    start = next(i for i, line in enumerate(lines) if line == "1" and i + 1 < len(lines) and lines[i + 1] in TEAM_CODES)
    end = next(i for i, line in enumerate(lines[start:], start=start) if line == "BONUS POOL")
    return lines[start:end]


def _chunks(lines: list[str]) -> list[list[str]]:
    chunks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if re.fullmatch(r"\d{1,3}", line) and 1 <= int(line) <= 615:
            if current:
                chunks.append(current)
            current = [line]
        elif current:
            current.append(line)
    if current:
        chunks.append(current)
    return chunks


def parse_pick_chunk(chunk: list[str]) -> dict:
    pick = int(chunk[0])
    team = chunk[1]
    body = [line for line in chunk[2:] if line not in {"Pick", "Team", "Player", "Pos", "Age", "Arm", "Bat/Throw", "Pre-Draft Team", "Slotted", "Bonus", "Signed", "+/- Diff"}]
    if "Forfeit" in body and not any(line.startswith("$") for line in body):
        return {"forfeit": True, "overall_pick": pick, "team": team}
    money_idx = next(i for i, line in enumerate(body) if line.startswith("$"))
    details = body[:money_idx]
    slot_value = parse_money(body[money_idx])
    signed_token = body[money_idx + 1] if money_idx + 1 < len(body) else ""
    if signed_token == "Unsigned":
        signed_flag, signing_bonus, bonus_diff = "Unsigned", None, None
    else:
        signed_flag = "Signed"
        signing_bonus = parse_money(signed_token)
        bonus_diff = parse_money(body[money_idx + 2]) if money_idx + 2 < len(body) else None

    source_i = max(i for i, line in enumerate(details) if line in SOURCE_TYPES)
    source_type = details[source_i]
    pre_draft_team = join_wrapped(details[source_i + 1 :])
    arm = details[source_i - 1]
    age = float(details[source_i - 2])
    position = details[source_i - 3]
    player_parts = details[: source_i - 3]
    while player_parts:
        first = player_parts[0]
        if first in NOISE or first in TEAM_CODES or first == "Forfeit":
            player_parts.pop(0)
        elif first.startswith("Comp. Bal."):
            player_parts.pop(0)
        elif first.startswith("Comp. "):
            player_parts[0] = first.replace("Comp. ", "", 1)
            break
        else:
            break
    player_name = clean_player_name(join_wrapped(player_parts))
    return {
        "forfeit": False,
        "draft_year": 2025,
        "overall_pick": pick,
        "team": team,
        "player_name": player_name,
        "position": position,
        "age": age,
        "arm_bat_throw": arm,
        "source_type": source_type,
        "pre_draft_team": pre_draft_team,
        "slot_value": slot_value,
        "signing_bonus": signing_bonus,
        "bonus_diff": bonus_diff,
        "signed_flag": signed_flag,
    }


def parse_spotrac_text(text: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    picks = [parse_pick_chunk(chunk) for chunk in _chunks(_main_table_lines(text))]
    pick_df = pd.DataFrame([row for row in picks if not row.get("forfeit")])
    pool_df = parse_bonus_pool(text)
    return pick_df, pool_df


def parse_bonus_pool(text: str) -> pd.DataFrame:
    after = text.split("BONUS POOL", 1)[1].split("RECENT NEWS", 1)[0]
    entries = []
    group = -1
    last_rank = 0
    for match in re.finditer(r"(?m)^(\d{1,2})\s+([A-Z]{2,3})\s+(\$-?[\d,]+)\s*$", after):
        rank = int(match.group(1))
        if rank == 1 or rank <= last_rank:
            group += 1
        last_rank = rank
        entries.append({
            "rank": rank,
            "team": match.group(2),
            "metric": "draft_pool" if group % 2 == 0 else "pool_remaining",
            "amount": parse_money(match.group(3)),
        })
    df = pd.DataFrame(entries)
    if df.empty:
        return df
    return df.drop_duplicates(["team", "metric"], keep="first").sort_values(["metric", "rank"]).reset_index(drop=True)


def _source_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["source_name"] = SPOTRAC_SOURCE_NAME
    df["source_local_file"] = SPOTRAC_SOURCE_LOCAL_FILE
    df["source_canonical_url"] = SPOTRAC_CANONICAL_URL
    df["source_url_or_file"] = f"{SPOTRAC_SOURCE_LOCAL_FILE} | {SPOTRAC_CANONICAL_URL}"
    df["source_year"] = "2025"
    df["confidence_label"] = "High"
    df["limitation_note"] = "Parsed from repo-local PDF export of the public Spotrac draft tracker."
    return df


def import_spotrac_pdf(source_pdf: Path, project_root: Path) -> dict[str, Path]:
    local_pdf = project_root / SPOTRAC_SOURCE_LOCAL_FILE
    local_pdf.parent.mkdir(parents=True, exist_ok=True)
    if source_pdf.resolve() != local_pdf.resolve():
        shutil.copy2(source_pdf, local_pdf)

    pick_df, pool_df = parse_spotrac_text(extract_pdf_text(local_pdf))
    validate_spotrac_tables(pick_df, pool_df)
    raw_dir = project_root / "data" / "raw" / "manual_extracts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    _source_cols(pick_df).to_csv(project_root / PICKS_CSV, index=False)
    _source_cols(pool_df).to_csv(project_root / BONUS_POOL_CSV, index=False)
    write_manual_upgrade_files(pick_df, project_root)
    write_reconciliation_report(pick_df, project_root)
    return {"pdf": local_pdf, "picks": project_root / PICKS_CSV, "bonus_pool": project_root / BONUS_POOL_CSV, "reconciliation": project_root / RECONCILIATION_CSV}


def validate_spotrac_tables(pick_df: pd.DataFrame, pool_df: pd.DataFrame) -> None:
    if len(pick_df) != 615:
        raise ValueError(f"Expected 615 Spotrac draft pick rows, got {len(pick_df)}")
    picks = set(pick_df["overall_pick"].astype(int))
    if picks != set(range(1, 616)):
        raise ValueError("Spotrac picks must be unique integers from 1 through 615")
    unsigned = int((pick_df["signed_flag"] == "Unsigned").sum())
    signed = int((pick_df["signed_flag"] == "Signed").sum())
    if unsigned != 39 or signed + unsigned != 615:
        raise ValueError(f"Expected 576 signed and 39 unsigned; got signed={signed}, unsigned={unsigned}")
    if (pick_df["slot_value"].dropna() < 0).any() or (pick_df["signing_bonus"].dropna() < 0).any():
        raise ValueError("Slot values and signing bonuses must be nonnegative")
    if not pool_df.empty and pool_df.duplicated(["team", "metric"]).any():
        raise ValueError("Bonus pool table contains duplicate team/metric rows")


def write_manual_upgrade_files(pick_df: pd.DataFrame, project_root: Path) -> None:
    manual_dir = project_root / "data" / "manual"
    manual_dir.mkdir(parents=True, exist_ok=True)
    src = {
        "source_name": SPOTRAC_SOURCE_NAME,
        "source_url_or_file": f"{SPOTRAC_SOURCE_LOCAL_FILE} | {SPOTRAC_CANONICAL_URL}",
        "source_local_file": SPOTRAC_SOURCE_LOCAL_FILE,
        "source_canonical_url": SPOTRAC_CANONICAL_URL,
        "source_year": "2025",
        "confidence_label": "High",
        "limitation_note": "Parsed from repo-local PDF export of the public Spotrac draft tracker.",
    }
    base = pick_df.rename(columns={"team": "draft_team", "pre_draft_team": "school_or_team"})
    base["player_name"] = base["player_name"].astype(str)
    key_cols = ["draft_year", "overall_pick", "player_name", "draft_team", "school_or_team"]
    pd.DataFrame([{**row[key_cols].to_dict(), "signed_flag": row["signed_flag"], **src} for _, row in base.iterrows()]).to_csv(manual_dir / "draft_pick_signing_status_2025.csv", index=False)
    pd.DataFrame([{**row[key_cols].to_dict(), "slot_value": row["slot_value"], "currency": "USD", "reference_year": "2025", **src} for _, row in base.iterrows()]).to_csv(manual_dir / "draft_slot_values_2025.csv", index=False)
    signed = base[base["signed_flag"] == "Signed"]
    pd.DataFrame([{**row[key_cols].to_dict(), "signing_bonus": row["signing_bonus"], "currency": "USD", "reference_year": "2025", **src} for _, row in signed.iterrows()]).to_csv(manual_dir / "signing_bonuses_2025.csv", index=False)


def write_reconciliation_report(pick_df: pd.DataFrame, project_root: Path) -> Path:
    json_path = project_root / EXTERNAL_DRAFT_JSON
    report_path = project_root / RECONCILIATION_CSV
    report_path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["issue_type", "overall_pick", "spotrac_player", "spotrac_team", "external_player", "external_team", "detail"]
    if not json_path.exists():
        pd.DataFrame(columns=columns).to_csv(report_path, index=False)
        return report_path

    external = pd.DataFrame(json.loads(json_path.read_text(encoding="utf-8")))
    if external.empty:
        pd.DataFrame(columns=columns).to_csv(report_path, index=False)
        return report_path
    external = external.rename(columns={"Pick": "overall_pick", "Player Name": "player_name", "Drafted By": "draft_team"})
    external["overall_pick"] = pd.to_numeric(external["overall_pick"], errors="coerce").astype("Int64")
    issues = []
    for _, row in pick_df.iterrows():
        pick = int(row["overall_pick"])
        ext = external[external["overall_pick"] == pick]
        if ext.empty:
            issues.append({"issue_type": "missing_external_pick", "overall_pick": pick, "spotrac_player": row["player_name"], "spotrac_team": row["team"], "external_player": "", "external_team": "", "detail": "External identity JSON has no row for this Spotrac pick."})
            continue
        if len(ext) > 1:
            names = "; ".join(ext["player_name"].astype(str))
            teams = "; ".join(ext["draft_team"].astype(str))
            issues.append({"issue_type": "duplicate_external_pick", "overall_pick": pick, "spotrac_player": row["player_name"], "spotrac_team": row["team"], "external_player": names, "external_team": teams, "detail": "External identity JSON has multiple rows for this pick; Spotrac pick table is used as preferred identity."})
            continue
        ext_row = ext.iloc[0]
        ext_team_code = team_to_code(ext_row["draft_team"])
        if norm(row["player_name"]) != norm(ext_row["player_name"]) or row["team"] != ext_team_code:
            issues.append({"issue_type": "identity_mismatch", "overall_pick": pick, "spotrac_player": row["player_name"], "spotrac_team": row["team"], "external_player": ext_row["player_name"], "external_team": ext_row["draft_team"], "detail": "Spotrac and external identity JSON disagree on player name or team."})
    pd.DataFrame(issues, columns=columns).to_csv(report_path, index=False)
    return report_path
