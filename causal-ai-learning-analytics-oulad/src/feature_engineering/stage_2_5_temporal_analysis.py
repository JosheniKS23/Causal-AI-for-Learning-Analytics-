
import os
import sqlite3
import time
import pandas as pd

# ============================================================
# OULAD STAGE 2.5
# TEMPORAL ENGAGEMENT ANALYSIS AND FEATURE VALIDATION
# ============================================================

BASE_DIR = r"D:\Casual_AI\open+university+learning+analytics+dataset"

STAGE_2_4_DIR = os.path.join(
    BASE_DIR, "outputs", "stage_02_4"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR, "outputs", "stage_02_5"
)

DB_PATH = os.path.join(
    STAGE_2_4_DIR, "stage_2_4_working.db"
)

STUDENT_INFO_PATH = os.path.join(
    BASE_DIR, "studentInfo.csv"
)

SUMMARY_PATH = os.path.join(
    STAGE_2_4_DIR, "30_student_engagement_summary.csv"
)

REPORT_PATH = os.path.join(
    OUTPUT_DIR, "37_temporal_analysis_report.txt"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

KEYS = [
    "code_module",
    "code_presentation",
    "id_student"
]


def log(message, report):
    print(message)
    report.write(str(message) + "\n")
    report.flush()


def week_expression(date_column="date"):
    return f"""
        CASE
            WHEN {date_column} >= 0
                THEN CAST({date_column} / 7 AS INTEGER)
            ELSE -CAST(((-{date_column}) + 6) / 7 AS INTEGER)
        END
    """


def main():

    start_time = time.time()

    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(
            "Stage 2.4 SQLite database not found: " + DB_PATH
        )

    if not os.path.exists(STUDENT_INFO_PATH):
        raise FileNotFoundError(
            "studentInfo.csv not found."
        )

    with open(REPORT_PATH, "w", encoding="utf-8") as report:

        log("=" * 70, report)
        log("OULAD STAGE 2.5 - TEMPORAL ENGAGEMENT ANALYSIS", report)
        log("=" * 70, report)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        # ----------------------------------------------------
        # 1. Check database tables
        # ----------------------------------------------------

        log("\n[1] CHECKING INPUT DATABASE", report)

        tables = {
            row[0] for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if "daily_panel" not in tables:
            raise RuntimeError(
                "daily_panel table is missing from Stage 2.4 database."
            )

        daily_records, daily_clicks, daily_rows = cur.execute("""
            SELECT
                SUM(record_count),
                SUM(total_clicks),
                COUNT(*)
            FROM daily_panel
        """).fetchone()

        daily_records = int(daily_records or 0)
        daily_clicks = float(daily_clicks or 0)
        daily_rows = int(daily_rows or 0)

        log(f"Daily panel rows: {daily_rows:,}", report)
        log(f"Records represented: {daily_records:,}", report)
        log(f"Total clicks: {daily_clicks:,.2f}", report)

        # ----------------------------------------------------
        # 2. Load student information
        # ----------------------------------------------------

        log("\n[2] LOADING STUDENT INFORMATION", report)

        student_info = pd.read_csv(
            STUDENT_INFO_PATH,
            na_values=["?"]
        )

        if student_info.duplicated(KEYS).any():
            raise ValueError(
                "Duplicate composite student keys in studentInfo."
            )

        student_info["id_student"] = (
            student_info["id_student"].astype("int64")
        )

        log(
            f"Total studentInfo records: {len(student_info):,}",
            report
        )

        # Store student metadata in SQLite for efficient SQL joins.
        cur.execute("DROP TABLE IF EXISTS stage25_student_info")

        student_info.to_sql(
            "stage25_student_info",
            conn,
            index=False,
            if_exists="replace"
        )

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_stage25_student_info
            ON stage25_student_info (
                code_module, code_presentation, id_student
            )
        """)

        conn.commit()

        # ----------------------------------------------------
        # 3. Create student-level temporal features
        # ----------------------------------------------------

        log("\n[3] BUILDING TEMPORAL ENGAGEMENT FEATURES", report)

        # First 4 weeks: days 0-27
        # First 8 weeks: days 0-55
        # First 12 weeks: days 0-83
        #
        # Negative days are excluded from early-course windows.

        cur.execute("DROP TABLE IF EXISTS stage25_temporal_base")

        cur.execute("""
            CREATE TABLE stage25_temporal_base AS
            SELECT
                code_module,
                code_presentation,
                id_student,

                SUM(total_clicks) AS full_course_clicks,
                SUM(record_count) AS full_course_records,
                COUNT(*) AS full_course_active_days,

                MIN(date) AS first_activity_day,
                MAX(date) AS last_activity_day,

                AVG(total_clicks) AS full_course_avg_daily_clicks,
                MAX(total_clicks) AS full_course_max_daily_clicks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 27
                         THEN total_clicks ELSE 0 END
                ) AS clicks_first_4_weeks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 55
                         THEN total_clicks ELSE 0 END
                ) AS clicks_first_8_weeks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 83
                         THEN total_clicks ELSE 0 END
                ) AS clicks_first_12_weeks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 27
                         THEN 1 ELSE 0 END
                ) AS active_days_first_4_weeks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 55
                         THEN 1 ELSE 0 END
                ) AS active_days_first_8_weeks,

                SUM(
                    CASE WHEN date BETWEEN 0 AND 83
                         THEN 1 ELSE 0 END
                ) AS active_days_first_12_weeks,

                SUM(
                    CASE WHEN date < 0
                         THEN total_clicks ELSE 0 END
                ) AS clicks_before_day_0,

                SUM(
                    CASE WHEN date >= 0
                         THEN total_clicks ELSE 0 END
                ) AS clicks_from_day_0

            FROM daily_panel
            GROUP BY
                code_module, code_presentation, id_student
        """)

        conn.commit()

        # Calculate maximum gap between recorded active days.
        # This is a gap between activity dates, not proof of
        # disengagement or absence from the course.

        cur.execute("DROP TABLE IF EXISTS stage25_activity_gaps")

        cur.execute("""
            CREATE TABLE stage25_activity_gaps AS
            SELECT
                code_module,
                code_presentation,
                id_student,
                MAX(gap_days) AS max_gap_between_active_days
            FROM (
                SELECT
                    code_module,
                    code_presentation,
                    id_student,
                    date - LAG(date) OVER (
                        PARTITION BY
                            code_module,
                            code_presentation,
                            id_student
                        ORDER BY date
                    ) - 1 AS gap_days
                FROM daily_panel
            )
            GROUP BY code_module, code_presentation, id_student
        """)

        conn.commit()

        temporal_query = """
            SELECT
                b.*,
                COALESCE(g.max_gap_between_active_days, 0)
                    AS max_gap_between_active_days
            FROM stage25_temporal_base b
            LEFT JOIN stage25_activity_gaps g
            ON b.code_module = g.code_module
            AND b.code_presentation = g.code_presentation
            AND b.id_student = g.id_student
        """

        active_temporal = pd.read_sql_query(
            temporal_query, conn
        )

        # Include students with zero recorded VLE activity.
        temporal = student_info.merge(
            active_temporal,
            on=KEYS,
            how="left",
            validate="one_to_one",
            indicator=True
        )

        no_activity = temporal["_merge"] == "left_only"
        zero_students = int(no_activity.sum())

        temporal.drop(columns=["_merge"], inplace=True)

        zero_features = [
            "full_course_clicks",
            "full_course_records",
            "full_course_active_days",
            "full_course_avg_daily_clicks",
            "full_course_max_daily_clicks",
            "clicks_first_4_weeks",
            "clicks_first_8_weeks",
            "clicks_first_12_weeks",
            "active_days_first_4_weeks",
            "active_days_first_8_weeks",
            "active_days_first_12_weeks",
            "clicks_before_day_0",
            "clicks_from_day_0",
            "max_gap_between_active_days"
        ]

        for col in zero_features:
            temporal[col] = temporal[col].fillna(0)

        # First/last activity days remain missing for students
        # with no recorded VLE activity.

        temporal_path = os.path.join(
            OUTPUT_DIR, "34_temporal_engagement_features.csv"
        )

        temporal.to_csv(temporal_path, index=False)

        log(
            f"Student temporal feature rows: {len(temporal):,}",
            report
        )
        log(
            f"Students without recorded VLE activity: {zero_students:,}",
            report
        )
        log(f"Saved: {temporal_path}", report)

        # ----------------------------------------------------
        # 4. Weekly engagement trends by final result
        # ----------------------------------------------------

        log("\n[4] ANALYSING WEEKLY ENGAGEMENT TRENDS", report)

        week_expr = week_expression("date")

        cur.execute("DROP TABLE IF EXISTS stage25_student_week")

        cur.execute(f"""
            CREATE TABLE stage25_student_week AS
            SELECT
                code_module,
                code_presentation,
                id_student,
                {week_expr} AS week_index,
                SUM(total_clicks) AS weekly_clicks,
                COUNT(*) AS active_days,
                SUM(record_count) AS weekly_records
            FROM daily_panel
            GROUP BY
                code_module, code_presentation,
                id_student, week_index
        """)

        conn.commit()

        weekly_query = """
            SELECT
                w.code_module,
                w.code_presentation,
                w.week_index,
                i.final_result,

                COUNT(DISTINCT w.id_student) AS active_students,
                SUM(w.weekly_clicks) AS total_weekly_clicks,
                AVG(w.weekly_clicks) AS mean_clicks_active_students,
                AVG(w.active_days) AS mean_active_days_active_students,
                AVG(w.weekly_records) AS mean_records_active_students

            FROM stage25_student_week w

            INNER JOIN stage25_student_info i
            ON w.code_module = i.code_module
            AND w.code_presentation = i.code_presentation
            AND w.id_student = i.id_student

            GROUP BY
                w.code_module,
                w.code_presentation,
                w.week_index,
                i.final_result

            ORDER BY
                w.code_module,
                w.code_presentation,
                w.week_index,
                i.final_result
        """

        weekly = pd.read_sql_query(weekly_query, conn)

        # Cohort sizes for each module, presentation and outcome.
        cohort = (
            student_info.groupby(
                ["code_module", "code_presentation", "final_result"],
                dropna=False
            )
            .size()
            .reset_index(name="cohort_size")
        )

        weekly = weekly.merge(
            cohort,
            on=["code_module", "code_presentation", "final_result"],
            how="left",
            validate="many_to_one"
        )

        weekly["mean_clicks_per_cohort_student"] = (
            weekly["total_weekly_clicks"] / weekly["cohort_size"]
        )

        weekly_path = os.path.join(
            OUTPUT_DIR, "33_weekly_engagement_by_result.csv"
        )

        weekly.to_csv(weekly_path, index=False)

        log(f"Weekly trend rows: {len(weekly):,}", report)
        log(f"Saved: {weekly_path}", report)

        # ----------------------------------------------------
        # 5. Early engagement versus full-course engagement
        # ----------------------------------------------------

        log("\n[5] COMPARING EARLY AND FULL-COURSE ENGAGEMENT", report)

        comparison_features = [
            "clicks_first_4_weeks",
            "clicks_first_8_weeks",
            "clicks_first_12_weeks",
            "full_course_clicks",
            "active_days_first_4_weeks",
            "active_days_first_8_weeks",
            "active_days_first_12_weeks",
            "full_course_active_days"
        ]

        comparison = (
            temporal.groupby("final_result", dropna=False)
            .agg(
                student_count=("id_student", "count"),
                **{
                    f"{feature}_mean": (feature, "mean")
                    for feature in comparison_features
                },
                **{
                    f"{feature}_median": (feature, "median")
                    for feature in comparison_features
                }
            )
            .reset_index()
        )

        comparison_path = os.path.join(
            OUTPUT_DIR, "35_early_vs_full_engagement.csv"
        )

        comparison.to_csv(comparison_path, index=False)

        log(
            comparison.to_string(index=False),
            report
        )
        log(f"Saved: {comparison_path}", report)

        # ----------------------------------------------------
        # 6. Correlation and feature redundancy analysis
        # ----------------------------------------------------

        log("\n[6] CORRELATION ANALYSIS", report)

        correlation_features = [
            "full_course_clicks",
            "full_course_records",
            "full_course_active_days",
            "full_course_avg_daily_clicks",
            "full_course_max_daily_clicks",
            "clicks_first_4_weeks",
            "clicks_first_8_weeks",
            "clicks_first_12_weeks",
            "active_days_first_4_weeks",
            "active_days_first_8_weeks",
            "active_days_first_12_weeks",
            "max_gap_between_active_days"
        ]

        correlation_data = temporal[
            correlation_features
        ].copy()

        correlation = correlation_data.corr(
            method="spearman"
        )

        correlation_matrix_path = os.path.join(
            OUTPUT_DIR, "38_engagement_correlation_matrix.csv"
        )

        correlation.to_csv(correlation_matrix_path)

        pairs = []

        for i, col1 in enumerate(correlation.columns):
            for j in range(i + 1, len(correlation.columns)):
                col2 = correlation.columns[j]
                value = correlation.iloc[i, j]

                pairs.append({
                    "feature_1": col1,
                    "feature_2": col2,
                    "spearman_correlation": value,
                    "absolute_correlation": abs(value)
                })

        correlation_pairs = pd.DataFrame(pairs).sort_values(
            "absolute_correlation",
            ascending=False
        )

        correlation_pairs_path = os.path.join(
            OUTPUT_DIR, "36_engagement_feature_correlations.csv"
        )

        correlation_pairs.to_csv(
            correlation_pairs_path,
            index=False
        )

        high_pairs = correlation_pairs[
            correlation_pairs["absolute_correlation"] >= 0.85
        ]

        log(
            f"Number of feature pairs examined: {len(pairs):,}",
            report
        )
        log(
            f"Pairs with absolute correlation >= 0.85: {len(high_pairs):,}",
            report
        )

        log("\nTop 15 correlated feature pairs:", report)

        log(
            correlation_pairs.head(15).to_string(index=False),
            report
        )

        log(f"Saved: {correlation_pairs_path}", report)
        log(f"Saved: {correlation_matrix_path}", report)

        # ----------------------------------------------------
        # 7. Validation
        # ----------------------------------------------------

        log("\n[7] VALIDATION", report)

        temporal_students = len(temporal)

        unique_keys = temporal[KEYS].drop_duplicates().shape[0]

        temporal_clicks = float(
            temporal["full_course_clicks"].sum()
        )

        temporal_records = int(
            temporal["full_course_records"].sum()
        )

        click_match = abs(
            temporal_clicks - daily_clicks
        ) < 0.001

        record_match = temporal_records == daily_records

        student_count_match = (
            temporal_students == len(student_info)
        )

        unique_key_match = (
            unique_keys == len(student_info)
        )

        validation_passed = all([
            click_match,
            record_match,
            student_count_match,
            unique_key_match
        ])

        log(f"StudentInfo rows: {len(student_info):,}", report)
        log(f"Temporal feature rows: {temporal_students:,}", report)
        log(f"Unique composite keys: {unique_keys:,}", report)
        log(f"Students without activity: {zero_students:,}", report)

        log(
            f"Daily panel clicks: {daily_clicks:,.2f}",
            report
        )
        log(
            f"Temporal feature clicks: {temporal_clicks:,.2f}",
            report
        )

        log(f"Click totals match: {click_match}", report)
        log(f"Record totals match: {record_match}", report)
        log(
            f"Student counts match: {student_count_match}",
            report
        )
        log(
            f"Unique keys match: {unique_key_match}",
            report
        )

        log(
            "\nOVERALL VALIDATION: "
            + ("PASSED" if validation_passed else "FAILED"),
            report
        )

        # ----------------------------------------------------
        # 8. Save output inventory and finish
        # ----------------------------------------------------

        log("\n[8] OUTPUT FILES", report)

        output_files = [
            "33_weekly_engagement_by_result.csv",
            "34_temporal_engagement_features.csv",
            "35_early_vs_full_engagement.csv",
            "36_engagement_feature_correlations.csv",
            "37_temporal_analysis_report.txt",
            "38_engagement_correlation_matrix.csv"
        ]

        for filename in output_files:
            path = os.path.join(OUTPUT_DIR, filename)

            if os.path.exists(path):
                size_mb = os.path.getsize(path) / (1024 ** 2)
                log(
                    f"{filename} | {size_mb:.2f} MB",
                    report
                )

        elapsed = (time.time() - start_time) / 60

        log(
            f"\nTotal execution time: {elapsed:.2f} minutes",
            report
        )

        log("=" * 70, report)

        conn.close()

    print("\nStage 2.5 processing completed.")
    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
