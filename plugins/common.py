"""Shared constants and (de)serialisation helpers used by all plugins.

Semantic Kernel functions exchange plain strings, so DataFrames travel
between chain steps as JSON (records orientation).
"""
from io import StringIO

import pandas as pd

SUBJECT_COLUMNS = ["math", "science", "english", "history", "computer_science"]
REQUIRED_COLUMNS = ["student_id", "name", *SUBJECT_COLUMNS, "attendance"]


class DataValidationError(ValueError):
    """Raised when the input data is missing, malformed or unusable."""


def df_to_json(df: pd.DataFrame) -> str:
    return df.to_json(orient="records")


def json_to_df(payload: str) -> pd.DataFrame:
    if not isinstance(payload, str) or not payload.strip():
        raise DataValidationError("Expected a non-empty JSON string from the previous step.")
    try:
        df = pd.read_json(StringIO(payload), orient="records")
    except ValueError as exc:
        raise DataValidationError(f"Input is not valid JSON records: {exc}") from exc
    if df.empty:
        raise DataValidationError("The dataset is empty.")
    return df
