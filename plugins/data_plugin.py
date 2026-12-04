"""DataPlugin - loading, validating and cleaning student records."""
import os
from typing import Annotated

import pandas as pd
from semantic_kernel.functions import kernel_function

from .common import (REQUIRED_COLUMNS, SUBJECT_COLUMNS, DataValidationError,
                     df_to_json, json_to_df)


class DataPlugin:
    """Native functions for the first stage of the pipeline."""

    def __init__(self) -> None:
        # Human-readable log of every cleaning action (read by the service wrapper).
        self.cleaning_log: list[str] = []

    @kernel_function(name="load_data", description="Load a student marks CSV file and return it as JSON records.")
    def load_data(self, path: Annotated[str, "Path to a CSV file with student marks"]) -> Annotated[str, "JSON records"]:
        if not path or not isinstance(path, str):
            raise DataValidationError("A file path must be provided.")
        if not path.lower().endswith(".csv"):
            raise DataValidationError(f"Only .csv files are supported (got '{path}').")
        if not os.path.isfile(path):
            raise DataValidationError(f"File not found: {path}")

        df = pd.read_csv(path)
        if df.empty:
            raise DataValidationError("The CSV file contains no rows.")
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise DataValidationError(f"Missing required column(s): {', '.join(missing)}")
        return df_to_json(df)

    @kernel_function(
        name="validate_and_clean",
        description="Fix types, remove duplicates, null out impossible marks and impute missing marks with the subject median.",
    )
    def validate_and_clean(self, data: Annotated[str, "JSON records from load_data"]) -> Annotated[str, "Cleaned JSON records"]:
        df = json_to_df(data)
        log: list[str] = [f"Rows received: {len(df)}"]

        # 1. Coerce marks / attendance to numbers ("absent", "N/A" -> NaN)
        numeric_cols = SUBJECT_COLUMNS + ["attendance"]
        for col in numeric_cols:
            before_nan = df[col].isna().sum()
            df[col] = pd.to_numeric(df[col], errors="coerce")
            converted = df[col].isna().sum() - before_nan
            if converted:
                log.append(f"Non-numeric values in '{col}' converted to missing: {converted}")

        # 2. Impossible values (marks / attendance must be 0-100)
        for col in numeric_cols:
            mask = (df[col] < 0) | (df[col] > 100)
            if mask.any():
                df.loc[mask, col] = float("nan")
                log.append(f"Out-of-range values in '{col}' set to missing: {int(mask.sum())}")

        # 3. Duplicates and rows without identity
        dups = int(df.duplicated(subset="student_id", keep="first").sum())
        if dups:
            df = df.drop_duplicates(subset="student_id", keep="first")
            log.append(f"Duplicate student_id rows removed: {dups}")
        no_name = df["name"].isna() | (df["name"].astype(str).str.strip() == "")
        if no_name.any():
            df = df[~no_name]
            log.append(f"Rows without a name removed: {int(no_name.sum())}")

        # 4. Rows with no marks at all cannot be analysed
        empty_marks = df[SUBJECT_COLUMNS].isna().all(axis=1)
        if empty_marks.any():
            df = df[~empty_marks]
            log.append(f"Rows with no marks at all removed: {int(empty_marks.sum())}")

        # 5. Impute remaining gaps with the subject median
        for col in numeric_cols:
            n = int(df[col].isna().sum())
            if n:
                df[col] = df[col].fillna(df[col].median())
                log.append(f"Missing '{col}' filled with median: {n}")

        if df.empty:
            raise DataValidationError("No valid records left after cleaning.")

        df = df.reset_index(drop=True)
        df["student_id"] = df["student_id"].astype(int)
        log.append(f"Rows after cleaning: {len(df)}")
        self.cleaning_log = log
        return df_to_json(df)
