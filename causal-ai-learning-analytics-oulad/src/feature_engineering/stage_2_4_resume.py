
import os
import sqlite3
import time
import pandas as pd

BASE_DIR = r"D:\Casual_AI\open+university+learning+analytics+dataset"
OUT = os.path.join(BASE_DIR, "outputs", "stage_02_4")
DB = os.path.join(OUT, "stage_2_4_working.db")

os.makedirs(OUT, exist_ok=True)

def export_query(conn, query, path):
    first = True
    for chunk in pd.read_sql_query(query, conn, chunksize=100_000):
        chunk.to_csv(
            path, index=False,
            mode="w" if first else "a",
            header=first
        )
        first = False
    if first:
        pd.DataFrame().to_csv(path, index=False)

def main():
    start = time.time()

    if not os.path.exists(DB):
        raise FileNotFoundError(
            "Working database not found. Do not rerun blindly; "
            "check the output folder first."
        )

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    print("=" * 65)
    print("STAGE 2.4 - OPTIMISED RESUME")
    print("=" * 65)

    # Confirm that the original processing tables exist.
    existing = {
        row[0] for row in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    required = {"daily_activity", "daily_sites", "daily_panel"}
    missing = required - existing

    if missing:
        raise RuntimeError(
            f"Required database tables are missing: {sorted(missing)}. "
            "Stop here and send me this error."
        )

    # --------------------------------------------------------
    # 1. Add indexes to speed up student-level aggregation.
    # --------------------------------------------------------

    print("\n[1/6] Creating indexes (this may take a little while)...")

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_sites_student
        ON daily_sites (
            code_module, code_presentation, id_student, id_site
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_activity_student
        ON daily_activity (
            code_module, code_presentation, id_student, activity_type
        )
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_daily_student
        ON daily_panel (
            code_module, code_presentation, id_student, date
        )
    """)

    conn.commit()
    print("Indexes created.")

    # --------------------------------------------------------
    # 2. Student-level base features.
    # --------------------------------------------------------

    print("\n[2/6] Creating student-level base features...")

    cur.execute("DROP TABLE IF EXISTS student_base")

    cur.execute("""
        CREATE TABLE student_base AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            SUM(total_clicks) AS total_clicks,
            SUM(record_count) AS total_records,
            COUNT(*) AS active_days,
            MIN(date) AS first_activity_day,
            MAX(date) AS last_activity_day,
            AVG(total_clicks) AS avg_clicks_per_active_day,
            MAX(total_clicks) AS max_daily_clicks,
            MIN(total_clicks) AS min_daily_clicks,
            SUM(active_sites) AS active_site_days,
            SUM(active_activity_types) AS active_activity_type_days
        FROM daily_panel
        GROUP BY code_module, code_presentation, id_student
    """)

    conn.commit()
    print("Base features completed.")

    # --------------------------------------------------------
    # 3. Distinct site and activity counts.
    # --------------------------------------------------------

    print("\n[3/6] Counting distinct resources per student...")

    cur.execute("DROP TABLE IF EXISTS student_site_counts")

    cur.execute("""
        CREATE TABLE student_site_counts AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            COUNT(*) AS distinct_sites
        FROM (
            SELECT
                code_module,
                code_presentation,
                id_student,
                id_site
            FROM daily_sites
            GROUP BY
                code_module, code_presentation, id_student, id_site
        )
        GROUP BY code_module, code_presentation, id_student
    """)

    conn.commit()
    print("Distinct resource counts completed.")

    cur.execute("DROP TABLE IF EXISTS student_type_counts")

    cur.execute("""
        CREATE TABLE student_type_counts AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            COUNT(*) AS distinct_activity_types
        FROM (
            SELECT
                code_module,
                code_presentation,
                id_student,
                activity_type
            FROM daily_activity
            GROUP BY
                code_module, code_presentation, id_student, activity_type
        )
        GROUP BY code_module, code_presentation, id_student
    """)

    conn.commit()
    print("Distinct activity-type counts completed.")

    # --------------------------------------------------------
    # 4. Active weeks and final student summary.
    # --------------------------------------------------------

    print("\n[4/6] Calculating active weeks and joining features...")

    cur.execute("DROP TABLE IF EXISTS student_week_counts")

    cur.execute("""
        CREATE TABLE student_week_counts AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            COUNT(*) AS active_weeks
        FROM (
            SELECT DISTINCT
                code_module,
                code_presentation,
                id_student,
                CASE
                    WHEN date >= 0 THEN CAST(date / 7 AS INTEGER)
                    ELSE -CAST(((-date) + 6) / 7 AS INTEGER)
                END AS week_index
            FROM daily_panel
        )
        GROUP BY code_module, code_presentation, id_student
    """)

    conn.commit()
    print("Active-week counts completed.")

    cur.execute("DROP TABLE IF EXISTS student_summary")

    cur.execute("""
        CREATE TABLE student_summary AS
        SELECT
            b.*,
            COALESCE(s.distinct_sites, 0) AS distinct_sites,
            COALESCE(t.distinct_activity_types, 0)
                AS distinct_activity_types,
            COALESCE(w.active_weeks, 0) AS active_weeks
        FROM student_base b
        LEFT JOIN student_site_counts s
          ON b.code_module = s.code_module
         AND b.code_presentation = s.code_presentation
         AND b.id_student = s.id_student
        LEFT JOIN student_type_counts t
          ON b.code_module = t.code_module
         AND b.code_presentation = t.code_presentation
         AND b.id_student = t.id_student
        LEFT JOIN student_week_counts w
          ON b.code_module = w.code_module
         AND b.code_presentation = w.code_presentation
         AND b.id_student = w.id_student
    """)

    conn.commit()

    # --------------------------------------------------------
    # 5. Join studentInfo and export student summary.
    # --------------------------------------------------------

    print("\n[5/6] Joining student information...")

    info_path = os.path.join(BASE_DIR, "studentInfo.csv")
    info = pd.read_csv(info_path, na_values=["?"])

    keys = ["code_module", "code_presentation", "id_student"]

    if info.duplicated(keys).any():
        raise ValueError("Duplicate studentInfo composite keys found.")

    summary = pd.read_sql_query(
        "SELECT * FROM student_summary", conn
    )

    summary["id_student"] = summary["id_student"].astype("int64")
    info["id_student"] = info["id_student"].astype("int64")

    enriched = summary.merge(
        info,
        on=keys,
        how="left",
        indicator=True,
        validate="one_to_one"
    )

    unmatched_students = int((enriched["_merge"] != "both").sum())
    enriched.drop(columns=["_merge"], inplace=True)

    summary_path = os.path.join(
        OUT, "30_student_engagement_summary.csv"
    )
    enriched.to_csv(summary_path, index=False)

    print(f"Student summary rows: {len(enriched):,}")
    print(f"Unmatched student rows: {unmatched_students:,}")
    print(f"Saved: {summary_path}")

    # --------------------------------------------------------
    # 6. Activity type output and outcome comparison.
    # --------------------------------------------------------

    print("\n[6/6] Exporting activity-type and outcome summaries...")

    activity_query = """
        SELECT
            code_module,
            code_presentation,
            id_student,
            activity_type,
            SUM(total_clicks) AS total_clicks,
            SUM(record_count) AS record_count,
            COUNT(*) AS active_student_days
        FROM daily_activity
        GROUP BY
            code_module, code_presentation,
            id_student, activity_type
        ORDER BY
            code_module, code_presentation, id_student, activity_type
    """

    activity_path = os.path.join(
        OUT, "31_student_activity_type_engagement.csv"
    )
    export_query(conn, activity_query, activity_path)
    print(f"Saved: {activity_path}")

    if "final_result" in enriched.columns:
        features = [
            "total_clicks",
            "active_days",
            "active_weeks",
            "distinct_sites",
            "distinct_activity_types",
            "avg_clicks_per_active_day",
            "max_daily_clicks"
        ]

        agg = {"student_count": ("id_student", "count")}

        for feature in features:
            agg[feature + "_mean"] = (feature, "mean")
            agg[feature + "_median"] = (feature, "median")

        result = (
            enriched.groupby("final_result", dropna=False)
            .agg(**agg)
            .reset_index()
        )

        result_path = os.path.join(
            OUT, "32_engagement_by_final_result.csv"
        )
        result.to_csv(result_path, index=False)
        print(result.to_string(index=False))
        print(f"Saved: {result_path}")

    # --------------------------------------------------------
    # Validation report.
    # --------------------------------------------------------

    daily_records, daily_clicks, daily_rows = cur.execute("""
        SELECT SUM(record_count), SUM(total_clicks), COUNT(*)
        FROM daily_panel
    """).fetchone()

    report_path = os.path.join(
        OUT, "27_stage_2_4_report.txt"
    )

    passed = (
        int(daily_records or 0) == 10_655_280
        and abs(float(daily_clicks or 0) - 39_605_099) < 0.001
        and unmatched_students == 0
    )

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("OULAD STAGE 2.4 - FINAL REPORT\n")
        f.write("=" * 60 + "\n")
        f.write(f"Daily panel rows: {int(daily_rows or 0):,}\n")
        f.write(f"Records represented: {int(daily_records or 0):,}\n")
        f.write(f"Click total: {float(daily_clicks or 0):,.2f}\n")
        f.write(f"Unmatched student rows: {unmatched_students:,}\n")
        f.write(f"Record total matches: {int(daily_records or 0) == 10_655_280}\n")
        f.write(
            "Click total matches: "
            f"{abs(float(daily_clicks or 0) - 39_605_099) < 0.001}\n"
        )
        f.write(
            "OVERALL VALIDATION: "
            + ("PASSED" if passed else "FAILED")
            + "\n"
        )

    conn.close()

    print("\n" + "=" * 65)
    print("STAGE 2.4 RESUME FINISHED")
    print(f"Validation: {'PASSED' if passed else 'FAILED'}")
    print(f"Elapsed: {(time.time() - start) / 60:.2f} minutes")
    print(f"Report: {report_path}")
    print("=" * 65)


if __name__ == "__main__":
    main()
