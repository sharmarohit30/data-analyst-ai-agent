import io
import json
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd
from fastapi import HTTPException, UploadFile

from app.settings import DATASETS_DIR, MAX_UPLOAD_BYTES


MAX_ROWS = 250_000
MAX_COLUMNS = 100
DATASET_ID_PATTERN = re.compile(r"^[a-f0-9]{32}$")


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    names: List[str] = []
    seen: Dict[str, int] = {}
    for position, original in enumerate(frame.columns, start=1):
        name = str(original).strip()
        if not name or name.lower().startswith("unnamed:"):
            name = "column_{}".format(position)
        base = name
        suffix = 2
        while name.casefold() in seen:
            name = "{}_{}".format(base, suffix)
            suffix += 1
        seen[name.casefold()] = 1
        names.append(name)
    frame.columns = names
    return frame


def _infer_date_columns(frame: pd.DataFrame) -> pd.DataFrame:
    for name in frame.columns:
        if not any(token in str(name).casefold() for token in ("date", "time")):
            continue
        series = frame[name]
        if not (pd.api.types.is_object_dtype(series.dtype) or pd.api.types.is_string_dtype(series.dtype)):
            continue
        non_null = int(series.notna().sum())
        if not non_null:
            continue
        parsed = pd.to_datetime(series, errors="coerce")
        parsed_count = int(parsed.notna().sum())
        # Preserve mixed columns rather than silently replacing values like "pending" with NaT.
        if parsed_count == non_null:
            frame[name] = parsed
    return frame


def _profile_frame(frame: pd.DataFrame) -> Dict[str, Any]:
    columns = []
    for name in frame.columns:
        series = frame[name]
        null_count = int(series.isna().sum())
        samples = []
        for value in series.dropna().head(3).tolist():
            samples.append(_json_safe(value))
        try:
            distinct_count = int(series.nunique(dropna=True))
        except TypeError:
            distinct_count = None
        columns.append({
            "name": str(name),
            "type": str(series.dtype),
            "null_count": null_count,
            "null_percent": round((null_count / max(len(frame), 1)) * 100, 1),
            "distinct_count": distinct_count,
            "samples": samples,
        })

    preview = []
    for row in frame.head(8).to_dict(orient="records"):
        preview.append({key: _json_safe(value) for key, value in row.items()})

    duplicate_rows = int(frame.duplicated().sum()) if len(frame) else 0
    return {
        "row_count": int(len(frame)),
        "column_count": int(len(frame.columns)),
        "duplicate_rows": duplicate_rows,
        "columns": columns,
        "preview": preview,
    }


def _persist_frame(frame: pd.DataFrame, dataset_id: str) -> None:
    database_path = DATASETS_DIR / (dataset_id + ".duckdb")
    connection = duckdb.connect(str(database_path))
    try:
        connection.register("uploaded_frame", frame)
        connection.execute("CREATE TABLE data AS SELECT * FROM uploaded_frame")
        connection.unregister("uploaded_frame")
    finally:
        connection.close()


def _save_dataset(frame: pd.DataFrame, filename: str, source_format: str, sheet_name: Optional[str] = None) -> Dict[str, Any]:
    if frame.empty:
        raise HTTPException(status_code=400, detail="The selected file has no data rows.")
    if len(frame) > MAX_ROWS:
        raise HTTPException(status_code=413, detail="This file exceeds the {} row limit.".format(MAX_ROWS))
    if len(frame.columns) > MAX_COLUMNS:
        raise HTTPException(status_code=413, detail="This file exceeds the {} column limit.".format(MAX_COLUMNS))

    frame = _infer_date_columns(_normalize_columns(frame))
    dataset_id = uuid.uuid4().hex
    profile = _profile_frame(frame)
    _persist_frame(frame, dataset_id)

    label = Path(filename or "dataset").name[:120]
    metadata = {
        "id": dataset_id,
        "name": label,
        "format": source_format,
        "sheet_name": sheet_name,
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "duplicate_rows": profile["duplicate_rows"],
        "columns": profile["columns"],
        "preview": profile["preview"],
    }
    metadata_path = DATASETS_DIR / (dataset_id + ".json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def create_from_upload(upload: UploadFile) -> Dict[str, Any]:
    original_name = Path(upload.filename or "").name
    extension = Path(original_name).suffix.lower()
    if extension not in (".csv", ".xlsx"):
        raise HTTPException(status_code=415, detail="Upload a CSV or XLSX file.")

    content = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The upload is larger than the {} MB limit.".format(MAX_UPLOAD_BYTES // (1024 * 1024)))
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        if extension == ".csv":
            frame = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig", nrows=MAX_ROWS + 1)
            source_format = "CSV"
            sheet_name = None
        else:
            if not content.startswith(b"PK"):
                raise HTTPException(status_code=400, detail="The XLSX file does not have a valid workbook signature.")
            workbook = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
            if not workbook.sheet_names:
                raise HTTPException(status_code=400, detail="The workbook has no sheets.")
            sheet_name = workbook.sheet_names[0]
            frame = pd.read_excel(workbook, sheet_name=sheet_name, engine="openpyxl", nrows=MAX_ROWS + 1)
            source_format = "XLSX"
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=400, detail="Could not read this file: {}".format(str(error)[:240]))

    if frame.shape[1] == 0:
        raise HTTPException(status_code=400, detail="The file has no usable columns.")
    return _save_dataset(frame, original_name, source_format, sheet_name)


def create_demo_dataset() -> Dict[str, Any]:
    records = []
    months = pd.date_range("2025-01-01", periods=12, freq="MS")
    categories = ["Accessories", "Home", "Outdoor", "Electronics"]
    regions = ["North", "South", "East", "West"]
    base = {"Accessories": 125, "Home": 190, "Outdoor": 160, "Electronics": 270}
    for month_index, month in enumerate(months):
        for category_index, category in enumerate(categories):
            for region_index, region in enumerate(regions):
                growth = 1 + month_index * (0.012 + category_index * 0.004)
                seasonal = 1.18 if month.month in (11, 12) else 1.0
                units = int((base[category] + region_index * 17 + (month_index % 3) * 11) * growth * seasonal)
                unit_price = [18.5, 42.0, 34.0, 119.0][category_index]
                records.append({
                    "order_date": month.date(),
                    "category": category,
                    "region": region,
                    "units_sold": units,
                    "unit_price": unit_price,
                    "revenue": round(units * unit_price, 2),
                })
    frame = pd.DataFrame.from_records(records)
    return _save_dataset(frame, "sample-retail-sales.csv", "SAMPLE")


def _metadata_path(dataset_id: str) -> Path:
    if not DATASET_ID_PATTERN.fullmatch(dataset_id):
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return DATASETS_DIR / (dataset_id + ".json")


def get_dataset(dataset_id: str) -> Dict[str, Any]:
    path = _metadata_path(dataset_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def list_datasets() -> List[Dict[str, Any]]:
    datasets = []
    for path in DATASETS_DIR.glob("*.json"):
        try:
            datasets.append(json.loads(path.read_text(encoding="utf-8")))
        except (ValueError, OSError):
            continue
    return sorted(datasets, key=lambda item: item.get("created_at", ""), reverse=True)


def delete_dataset(dataset_id: str) -> None:
    path = _metadata_path(dataset_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found.")
    path.unlink()
    database_path = DATASETS_DIR / (dataset_id + ".duckdb")
    if database_path.exists():
        database_path.unlink()
    wal_path = DATASETS_DIR / (dataset_id + ".duckdb.wal")
    if wal_path.exists():
        wal_path.unlink()


def get_database_path(dataset_id: str) -> Path:
    get_dataset(dataset_id)
    path = DATASETS_DIR / (dataset_id + ".duckdb")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset storage is missing.")
    return path
