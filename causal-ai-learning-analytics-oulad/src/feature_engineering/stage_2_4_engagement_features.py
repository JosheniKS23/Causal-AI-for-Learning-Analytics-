
import os
import sqlite3
import csv
import time
import pandas as pd

# ============================================================
# STAGE 2.4: OULAD ENGAGEMENT FEATURE CONSTRUCTION
# ============================================================

BASE_DIR = r"D:\Casual_AI\open+university+learning+analytics+dataset"
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "stage_02_4")
DB_PATH = os.path.join(OUTPUT_DIR, "stage_2_4_working.db")

CHUNK_SIZE = 100_000

STUDENT_VLE = os.path.join(BASE_DIR, "studentVle.csv")
VLE = os.path.join(BASE_DIR, "vle.csv")
STUDENT_INFO = os.path.join(BASE_DIR, "studentInfo.csv")

os.makedirs(OUTPUT_DIR, exist_ok=True)

REPORT_PATH = os.path.join(OUTPUT_DIR, "27_stage_2_4_report.txt")


def log(message, report_file):
    print(message)
    report_file.write(message + "\n")
    report_file.flush()


def write_query_csv(connection, query, output_path, chunksize=100_000):
    """Write a SQL query to CSV without loading the full result into RAM."""
    first_chunk = True

    for chunk in pd.read_sql_query(query, connection, chunksize=chunksize):
        chunk.to_csv(
            output_path,
            index=False,
            mode="w" if first_chunk else "a",
            header=first_chunk
        )
        first_chunk = False

    if first_chunk:
        pd.DataFrame().to_csv(output_path, index=False)


def main():
    start_time = time.time()

    with open(REPORT_PATH, "w", encoding="utf-8") as report:

        log("=" * 70, report)
        log("OULAD STAGE 2.4 - ENGAGEMENT FEATURE CONSTRUCTION", report)
        log("=" * 70, report)

        # ----------------------------------------------------
        # 1. Check input files
        # ----------------------------------------------------

        for path in [STUDENT_VLE, VLE, STUDENT_INFO]:
            if not os.path.exists(path):
                raise FileNotFoundError(f"Required file not found: {path}")

        log("\n[1] INPUT FILES", report)
        log("studentVle.csv, vle.csv and studentInfo.csv found.", report)

        # ----------------------------------------------------
        # 2. Load the relatively small VLE metadata table
        # ----------------------------------------------------

        log("\n[2] LOADING VLE METADATA", report)

        vle = pd.read_csv(VLE, na_values=["?"])

        required_vle = [
            "code_module", "code_presentation",
            "id_site", "activity_type"
        ]

        missing = [c for c in required_vle if c not in vle.columns]
        if missing:
            raise ValueError(f"Missing columns in vle.csv: {missing}")

        vle = vle[required_vle].copy()

        duplicate_vle_keys = vle.duplicated(
            ["code_module", "code_presentation", "id_site"]
        ).sum()

        if duplicate_vle_keys:
            raise ValueError(
                f"VLE metadata has {duplicate_vle_keys} duplicate join keys."
            )

        vle["activity_type"] = (
            vle["activity_type"].fillna("Unknown").astype(str)
        )

        log(f"VLE metadata rows: {len(vle):,}", report)
        log(f"Duplicate VLE join keys: {duplicate_vle_keys:,}", report)

        # ----------------------------------------------------
        # 3. Create SQLite working database
        # ----------------------------------------------------

        log("\n[3] INITIALISING SQLITE DATABASE", report)

        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE daily_activity (
                code_module TEXT,
                code_presentation TEXT,
                id_student INTEGER,
                date INTEGER,
                activity_type TEXT,
                total_clicks REAL,
                record_count INTEGER,
                PRIMARY KEY (
                    code_module, code_presentation,
                    id_student, date, activity_type
                )
            )
        """)

        cur.execute("""
            CREATE TABLE daily_sites (
                code_module TEXT,
                code_presentation TEXT,
                id_student INTEGER,
                date INTEGER,
                id_site INTEGER,
                PRIMARY KEY (
                    code_module, code_presentation,
                    id_student, date, id_site
                )
            )
        """)

        conn.commit()

        # ----------------------------------------------------
        # 4. Process studentVle in chunks
        # ----------------------------------------------------

        log("\n[4] PROCESSING STUDENT VLE DATA", report)
        log(f"Chunk size: {CHUNK_SIZE:,}", report)

        total_raw_records = 0
        total_raw_clicks = 0.0
        total_unmatched_vle = 0
        total_missing_clicks = 0

        student_vle_columns = [
            "code_module", "code_presentation",
            "id_student", "id_site", "date", "sum_click"
        ]

        for chunk_number, chunk in enumerate(
            pd.read_csv(
                STUDENT_VLE,
                usecols=student_vle_columns,
                chunksize=CHUNK_SIZE,
                na_values=["?"]
            ),
            start=1
        ):

            raw_count = len(chunk)
            total_raw_records += raw_count

            chunk["sum_click"] = pd.to_numeric(
                chunk["sum_click"], errors="coerce"
            )

            total_missing_clicks += int(chunk["sum_click"].isna().sum())
            chunk["sum_click"] = chunk["sum_click"].fillna(0)

            total_raw_clicks += float(chunk["sum_click"].sum())

            # Attach activity type using the validated VLE key.
            merged = chunk.merge(
                vle,
                on=["code_module", "code_presentation", "id_site"],
                how="left",
                indicator=True,
                validate="many_to_one"
            )

            unmatched = int((merged["_merge"] != "both").sum())
            total_unmatched_vle += unmatched

            merged.drop(columns=["_merge"], inplace=True)
            merged["activity_type"] = (
                merged["activity_type"].fillna("Unknown").astype(str)
            )

            # Aggregate click records by student, day and activity type.
            daily = (
                merged.groupby(
                    [
                        "code_module", "code_presentation",
                        "id_student", "date", "activity_type"
                    ],
                    dropna=False
                )
                .agg(
                    total_clicks=("sum_click", "sum"),
                    record_count=("sum_click", "size")
                )
                .reset_index()
            )

            activity_rows = list(
                daily[
                    [
                        "code_module", "code_presentation",
                        "id_student", "date", "activity_type",
                        "total_clicks", "record_count"
                    ]
                ].itertuples(index=False, name=None)
            )

            cur.executemany("""
                INSERT INTO daily_activity VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (
                    code_module, code_presentation,
                    id_student, date, activity_type
                )
                DO UPDATE SET
                    total_clicks =
                        daily_activity.total_clicks + excluded.total_clicks,
                    record_count =
                        daily_activity.record_count + excluded.record_count
            """, activity_rows)

            # Track distinct sites accessed by a student on a particular day.
            sites = merged[
                [
                    "code_module", "code_presentation",
                    "id_student", "date", "id_site"
                ]
            ].drop_duplicates()

            site_rows = list(
                sites.itertuples(index=False, name=None)
            )

            cur.executemany("""
                INSERT OR IGNORE INTO daily_sites
                VALUES (?, ?, ?, ?, ?)
            """, site_rows)

            conn.commit()

            if chunk_number % 10 == 0:
                log(
                    f"Processed {total_raw_records:,} raw studentVle records...",
                    report
                )

        log(f"Total raw records processed: {total_raw_records:,}", report)
        log(f"Total raw clicks: {total_raw_clicks:,.2f}", report)
        log(f"Missing sum_click values: {total_missing_clicks:,}", report)
        log(f"Unmatched VLE records: {total_unmatched_vle:,}", report)

        # ----------------------------------------------------
        # 5. Build daily engagement panel
        # ----------------------------------------------------

        log("\n[5] BUILDING DAILY ENGAGEMENT PANEL", report)

        cur.execute("DROP TABLE IF EXISTS daily_panel")

        cur.execute("""
            CREATE TABLE daily_panel AS
            SELECT
                a.code_module,
                a.code_presentation,
                a.id_student,
                a.date,
                SUM(a.total_clicks) AS total_clicks,
                SUM(a.record_count) AS record_count,
                COUNT(DISTINCT a.activity_type) AS active_activity_types,
                COALESCE(s.active_sites, 0) AS active_sites
            FROM daily_activity a
            LEFT JOIN (
                SELECT
                    code_module,
                    code_presentation,
                    id_student,
                    date,
                    COUNT(DISTINCT id_site) AS active_sites
                FROM daily_sites
                GROUP BY
                    code_module, code_presentation,
                    id_student, date
            ) s
            ON a.code_module = s.code_module
            AND a.code_presentation = s.code_presentation
            AND a.id_student = s.id_student
            AND a.date = s.date
            GROUP BY
                a.code_module, a.code_presentation,
                a.id_student, a.date
        """)

        conn.commit()

        daily_path = os.path.join(
            OUTPUT_DIR, "28_daily_engagement_panel.csv"
        )

        write_query_csv(
            conn,
            "SELECT * FROM daily_panel "
            "ORDER BY code_module, code_presentation, id_student, date",
            daily_path
        )

        log(f"Saved: {daily_path}", report)

        # ----------------------------------------------------
        # 6. Build weekly engagement panel
        # ----------------------------------------------------

        log("\n[6] BUILDING WEEKLY ENGAGEMENT PANEL", report)

        # Week 0 = days 0 to 6.
        # Negative days are assigned to preceding relative weeks.
        week_expression = """
            CASE
                WHEN date >= 0 THEN CAST(date / 7 AS INTEGER)
                ELSE -CAST(((-date) + 6) / 7 AS INTEGER)
            END
        """

        weekly_query = f"""
            SELECT
                code_module,
                code_presentation,
                id_student,
                {week_expression} AS week_index,
                SUM(total_clicks) AS total_clicks,
                COUNT(*) AS active_days,
                SUM(record_count) AS record_count,
                SUM(active_sites) AS active_site_days,
                SUM(active_activity_types) AS active_activity_type_days,
                AVG(total_clicks) AS avg_clicks_per_active_day,
                MAX(total_clicks) AS max_daily_clicks
            FROM daily_panel
            GROUP BY
                code_module, code_presentation,
                id_student, week_index
            ORDER BY
                code_module, code_presentation, id_student, week_index
        """

        weekly_path = os.path.join(
            OUTPUT_DIR, "29_weekly_engagement_panel.csv"
        )

        write_query_csv(conn, weekly_query, weekly_path)
        log(f"Saved: {weekly_path}", report)

        # ----------------------------------------------------
        # 7. Build student-level engagement summary
        # ----------------------------------------------------

        log("\n[7] BUILDING STUDENT-LEVEL ENGAGEMENT SUMMARY", report)

        cur.execute("DROP TABLE IF EXISTS student_summary")

        cur.execute(f"""
            CREATE TABLE student_summary AS
            SELECT
                d.code_module,
                d.code_presentation,
                d.id_student,

                SUM(d.total_clicks) AS total_clicks,
                SUM(d.record_count) AS total_records,

                COUNT(*) AS active_days,
                MIN(d.date) AS first_activity_day,
                MAX(d.date) AS last_activity_day,

                AVG(d.total_clicks) AS avg_clicks_per_active_day,
                MAX(d.total_clicks) AS max_daily_clicks,
                MIN(d.total_clicks) AS min_daily_clicks,

                SUM(d.active_sites) AS active_site_days,
                SUM(d.active_activity_types) AS active_activity_type_days,

                (
                    SELECT COUNT(DISTINCT s.id_site)
                    FROM daily_sites s
                    WHERE s.code_module = d.code_module
                      AND s.code_presentation = d.code_presentation
                      AND s.id_student = d.id_student
                ) AS distinct_sites,

                (
                    SELECT COUNT(DISTINCT a.activity_type)
                    FROM daily_activity a
                    WHERE a.code_module = d.code_module
                      AND a.code_presentation = d.code_presentation
                      AND a.id_student = d.id_student
                ) AS distinct_activity_types,

                (
                    SELECT COUNT(*)
                    FROM (
                        SELECT DISTINCT {week_expression} AS week_index
                        FROM daily_panel x
                        WHERE x.code_module = d.code_module
                          AND x.code_presentation = d.code_presentation
                          AND x.id_student = d.id_student
                    )
                ) AS active_weeks

            FROM daily_panel d
            GROUP BY
                d.code_module, d.code_presentation, d.id_student
        """)

        conn.commit()

        # ----------------------------------------------------
        # 8. Attach student information using composite key
        # ----------------------------------------------------

        log("\n[8] JOINING STUDENT INFORMATION", report)

        student_info = pd.read_csv(
            STUDENT_INFO,
            na_values=["?"]
        )

        join_keys = [
            "code_module", "code_presentation", "id_student"
        ]

        if student_info.duplicated(join_keys).any():
            raise ValueError(
                "studentInfo contains duplicate composite student keys."
            )

        summary = pd.read_sql_query(
            "SELECT * FROM student_summary", conn
        )

        summary["id_student"] = summary["id_student"].astype("int64")
        student_info["id_student"] = student_info["id_student"].astype("int64")

        enriched = summary.merge(
            student_info,
            on=join_keys,
            how="left",
            indicator=True,
            validate="one_to_one"
        )

        unmatched_students = int(
            (enriched["_merge"] != "both").sum()
        )

        enriched.drop(columns=["_merge"], inplace=True)

        student_summary_path = os.path.join(
            OUTPUT_DIR, "30_student_engagement_summary.csv"
        )

        enriched.to_csv(student_summary_path, index=False)

        log(f"Student summary rows: {len(enriched):,}", report)
        log(f"Unmatched student summary rows: {unmatched_students:,}", report)
        log(f"Saved: {student_summary_path}", report)

        # ----------------------------------------------------
        # 9. Activity-type engagement summary
        # ----------------------------------------------------

        log("\n[9] BUILDING ACTIVITY-TYPE ENGAGEMENT SUMMARY", report)

        activity_type_query = """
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
                code_module, code_presentation,
                id_student, activity_type
        """

        activity_path = os.path.join(
            OUTPUT_DIR, "31_student_activity_type_engagement.csv"
        )

        write_query_csv(conn, activity_type_query, activity_path)
        log(f"Saved: {activity_path}", report)

        # ----------------------------------------------------
        # 10. Descriptive comparison by final result
        # ----------------------------------------------------

        log("\n[10] ENGAGEMENT BY FINAL RESULT", report)

        if "final_result" not in enriched.columns:
            log(
                "WARNING: final_result column not found. "
                "Outcome comparison skipped.",
                report
            )
        else:
            numeric_features = [
                "total_clicks",
                "active_days",
                "active_weeks",
                "distinct_sites",
                "distinct_activity_types",
                "avg_clicks_per_active_day",
                "max_daily_clicks"
            ]

            numeric_features = [
                c for c in numeric_features if c in enriched.columns
            ]

            result_summary = (
                enriched.groupby("final_result", dropna=False)
                .agg(
                    student_count=("id_student", "count"),
                    **{
                        f"{feature}_mean": (feature, "mean")
                        for feature in numeric_features
                    },
                    **{
                        f"{feature}_median": (feature, "median")
                        for feature in numeric_features
                    }
                )
                .reset_index()
            )

            result_path = os.path.join(
                OUTPUT_DIR, "32_engagement_by_final_result.csv"
            )

            result_summary.to_csv(result_path, index=False)
            log(f"Saved: {result_path}", report)
            log("\nDescriptive outcome comparison:", report)
            log(result_summary.to_string(index=False), report)

        # ----------------------------------------------------
        # 11. Validation
        # ----------------------------------------------------

        log("\n[11] VALIDATION", report)

        daily_check = cur.execute("""
            SELECT
                SUM(record_count),
                SUM(total_clicks),
                COUNT(*)
            FROM daily_panel
        """).fetchone()

        daily_records = int(daily_check[0] or 0)
        daily_clicks = float(daily_check[1] or 0)
        daily_rows = int(daily_check[2] or 0)

        exact_record_match = daily_records == total_raw_records
        click_total_match = abs(daily_clicks - total_raw_clicks) < 0.001

        log(f"Raw studentVle records: {total_raw_records:,}", report)
        log(f"Records represented in daily panel: {daily_records:,}", report)
        log(f"Daily panel rows: {daily_rows:,}", report)
        log(f"Raw click total: {total_raw_clicks:,.2f}", report)
        log(f"Daily panel click total: {daily_clicks:,.2f}", report)
        log(f"Record totals match: {exact_record_match}", report)
        log(f"Click totals match: {click_total_match}", report)
        log(f"VLE unmatched records: {total_unmatched_vle:,}", report)
        log(f"Student join unmatched rows: {unmatched_students:,}", report)

        validation_passed = (
            exact_record_match
            and click_total_match
            and total_unmatched_vle == 0
            and unmatched_students == 0
        )

        log(
            f"\nOVERALL VALIDATION: "
            f"{'PASSED' if validation_passed else 'FAILED'}",
            report
        )

        # ----------------------------------------------------
        # 12. Finish
        # ----------------------------------------------------

        elapsed = time.time() - start_time

        log("\n[12] OUTPUT FILES", report)

        for filename in [
            "28_daily_engagement_panel.csv",
            "29_weekly_engagement_panel.csv",
            "30_student_engagement_summary.csv",
            "31_student_activity_type_engagement.csv",
            "32_engagement_by_final_result.csv",
            "27_stage_2_4_report.txt"
        ]:
            path = os.path.join(OUTPUT_DIR, filename)
            if os.path.exists(path):
                log(
                    f"{filename} | {os.path.getsize(path) / (1024**2):.2f} MB",
                    report
                )

        log(f"\nElapsed time: {elapsed / 60:.2f} minutes", report)
        log(f"Working database: {DB_PATH}", report)
        log("=" * 70, report)

        conn.close()

        print("\nStage 2.4 processing completed.")
        print(f"Check the output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
