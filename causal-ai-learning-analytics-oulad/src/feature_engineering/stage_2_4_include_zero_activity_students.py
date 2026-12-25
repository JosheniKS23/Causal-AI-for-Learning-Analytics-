
import os
import pandas as pd

BASE_DIR = r"D:\Casual_AI\open+university+learning+analytics+dataset"
OUT = os.path.join(BASE_DIR, "outputs", "stage_02_4")

INFO_PATH = os.path.join(BASE_DIR, "studentInfo.csv")
SUMMARY_PATH = os.path.join(OUT, "30_student_engagement_summary.csv")
RESULT_PATH = os.path.join(OUT, "32_engagement_by_final_result.csv")
REPORT_PATH = os.path.join(OUT, "27_stage_2_4_report.txt")

KEYS = ["code_module", "code_presentation", "id_student"]

def main():
    print("=" * 65)
    print("STAGE 2.4 - INCLUDE STUDENTS WITH ZERO VLE ACTIVITY")
    print("=" * 65)

    info = pd.read_csv(INFO_PATH, na_values=["?"])
    summary = pd.read_csv(SUMMARY_PATH, na_values=["?"])

    if info.duplicated(KEYS).any():
        raise ValueError("Duplicate composite keys in studentInfo.")

    if summary.duplicated(KEYS).any():
        raise ValueError("Duplicate composite keys in student summary.")

    # Start from all registered students, not only active students.
    complete = info.merge(
        summary,
        on=KEYS,
        how="left",
        validate="one_to_one",
        indicator=True,
        suffixes=("", "_engagement")
    )

    zero_activity = complete["_merge"] == "left_only"

    # Fill zero only for features that genuinely represent
    # counts or click totals.
    zero_columns = [
        "total_clicks",
        "total_records",
        "active_days",
        "avg_clicks_per_active_day",
        "max_daily_clicks",
        "min_daily_clicks",
        "active_site_days",
        "active_activity_type_days",
        "distinct_sites",
        "distinct_activity_types",
        "active_weeks"
    ]

    for col in zero_columns:
        if col in complete.columns:
            complete.loc[zero_activity, col] = 0

    # Keep first_activity_day and last_activity_day as missing
    # for students who have no recorded VLE activity.

    complete.drop(columns=["_merge"], inplace=True)

    complete.to_csv(SUMMARY_PATH, index=False)

    print(f"Total student records: {len(complete):,}")
    print(f"Students with VLE activity: {(~zero_activity).sum():,}")
    print(f"Students without VLE activity: {zero_activity.sum():,}")

    # Recalculate descriptive outcome comparisons using
    # the complete student population.
    features = [
        "total_clicks",
        "active_days",
        "active_weeks",
        "distinct_sites",
        "distinct_activity_types",
        "avg_clicks_per_active_day",
        "max_daily_clicks"
    ]

    aggregation = {
        "student_count": ("id_student", "count")
    }

    for feature in features:
        aggregation[feature + "_mean"] = (feature, "mean")
        aggregation[feature + "_median"] = (feature, "median")

    result = (
        complete.groupby("final_result", dropna=False)
        .agg(**aggregation)
        .reset_index()
    )

    result.to_csv(RESULT_PATH, index=False)

    print("\nUpdated engagement by final result:")
    print(result.to_string(index=False))

    with open(REPORT_PATH, "a", encoding="utf-8") as f:
        f.write("\n\nZERO-ACTIVITY STUDENT CORRECTION\n")
        f.write("=" * 55 + "\n")
        f.write(f"Total student records: {len(complete):,}\n")
        f.write(
            f"Students with VLE activity: {(~zero_activity).sum():,}\n"
        )
        f.write(
            f"Students without VLE activity: {zero_activity.sum():,}\n"
        )
        f.write(
            "Updated summary includes all studentInfo records.\n"
        )

    print("\nUpdated files:")
    print(SUMMARY_PATH)
    print(RESULT_PATH)
    print(REPORT_PATH)
    print("\nCorrection completed.")

if __name__ == "__main__":
    main()
