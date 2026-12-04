"""AnalysisPlugin - marks calculation, grading and outlier detection."""
from typing import Annotated

import numpy as np
from semantic_kernel.functions import kernel_function

from .common import SUBJECT_COLUMNS, DataValidationError, df_to_json, json_to_df


def _category(avg: float) -> str:
    if avg >= 85:
        return "Distinction"
    if avg >= 70:
        return "First Class"
    if avg >= 55:
        return "Second Class"
    if avg >= 40:
        return "Pass"
    return "Fail"


class AnalysisPlugin:
    """Native functions for the analytical stage of the pipeline."""

    @kernel_function(name="calculate_marks", description="Add total marks, average marks and class rank for each student.")
    def calculate_marks(self, data: Annotated[str, "Cleaned JSON records"]) -> Annotated[str, "JSON records with total/average/rank"]:
        df = json_to_df(data)
        missing = [c for c in SUBJECT_COLUMNS if c not in df.columns]
        if missing:
            raise DataValidationError(f"Cannot calculate marks, missing column(s): {', '.join(missing)}")
        df["total"] = df[SUBJECT_COLUMNS].sum(axis=1)
        df["average"] = df[SUBJECT_COLUMNS].mean(axis=1).round(2)
        df["rank"] = df["average"].rank(ascending=False, method="min").astype(int)
        return df_to_json(df)

    @kernel_function(name="assign_grades", description="Assign a performance category and flag attendance risk.")
    def assign_grades(self, data: Annotated[str, "JSON records with an 'average' column"]) -> Annotated[str, "JSON records with category"]:
        df = json_to_df(data)
        if "average" not in df.columns:
            raise DataValidationError("'average' column missing - run calculate_marks first.")
        df["category"] = df["average"].apply(_category)
        df["attendance_risk"] = df["attendance"] < 75
        return df_to_json(df)

    @kernel_function(name="detect_outliers", description="Flag students whose average is an outlier using the IQR rule.")
    def detect_outliers(self, data: Annotated[str, "JSON records with an 'average' column"]) -> Annotated[str, "JSON records with is_outlier flag"]:
        df = json_to_df(data)
        if "average" not in df.columns:
            raise DataValidationError("'average' column missing - run calculate_marks first.")
        q1, q3 = np.percentile(df["average"], [25, 75])
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        df["is_outlier"] = (df["average"] < low) | (df["average"] > high)
        df["category"] = df["average"].apply(_category)
        df["attendance_risk"] = df["attendance"] < 75
        return df_to_json(df)
