"""ReportPlugin - turns the analysed records into a readable summary."""
from typing import Annotated

from semantic_kernel.functions import kernel_function

from .common import SUBJECT_COLUMNS, DataValidationError, json_to_df


class ReportPlugin:
    """Native function for the final stage of the pipeline."""

    @kernel_function(name="generate_summary", description="Generate a structured text performance report.")
    def generate_summary(self, data: Annotated[str, "Analysed JSON records"]) -> Annotated[str, "Plain-text report"]:
        df = json_to_df(data)
        for col in ("average", "category"):
            if col not in df.columns:
                raise DataValidationError(f"'{col}' column missing - the chain is incomplete.")

        lines = ["STUDENT PERFORMANCE REPORT", "=" * 40]
        lines.append(f"Students analysed : {len(df)}")
        lines.append(f"Class average     : {df['average'].mean():.2f}")
        lines.append(f"Highest average   : {df['average'].max():.2f}")
        lines.append(f"Lowest average    : {df['average'].min():.2f}")
        pass_rate = (df["category"] != "Fail").mean() * 100
        lines.append(f"Pass rate         : {pass_rate:.1f}%")

        lines += ["", "Subject averages", "-" * 40]
        for col in SUBJECT_COLUMNS:
            lines.append(f"  {col:<17}: {df[col].mean():.2f}")
        means = df[SUBJECT_COLUMNS].mean()
        lines.append(f"  Strongest subject: {means.idxmax()} | Weakest subject: {means.idxmin()}")

        lines += ["", "Performance categories", "-" * 40]
        counts = df["category"].value_counts()
        for cat in ["Distinction", "First Class", "Second Class", "Pass", "Fail"]:
            lines.append(f"  {cat:<13}: {int(counts.get(cat, 0))}")

        lines += ["", "Top 3 students", "-" * 40]
        for _, r in df.nsmallest(3, "rank").iterrows():
            lines.append(f"  #{int(r['rank'])} {r['name']} - {r['average']:.2f} ({r['category']})")

        if "attendance_risk" in df.columns:
            risky = df[df["attendance_risk"]]
            lines += ["", f"Attendance risk (<75%): {len(risky)} student(s)"]
            for _, r in risky.iterrows():
                lines.append(f"  {r['name']} - {r['attendance']:.0f}%")

        if "is_outlier" in df.columns:
            out = df[df["is_outlier"]]
            lines += ["", f"Outliers (IQR rule): {len(out)} student(s)"]
            for _, r in out.iterrows():
                lines.append(f"  {r['name']} - average {r['average']:.2f}")

        return "\n".join(lines)
