
import os
import sys
import sqlite3
import pandas as pd
from datetime import datetime

# ============================================================
# OULAD STAGE 2.3
# Investigate repeated StudentVLE records using VLE metadata
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STUDENT_VLE_FILE = os.path.join(BASE_DIR, "studentVle.csv")
VLE_FILE = os.path.join(BASE_DIR, "vle.csv")

OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "stage_02")
os.makedirs(OUTPUT_DIR, exist_ok=True)

DB_FILE = os.path.join(OUTPUT_DIR, "stage_2_3_temp.db")
REPORT_FILE = os.path.join(
    OUTPUT_DIR, "19_stage_2_3_resource_investigation.txt"
)

CHUNK_SIZE = 100_000
SAMPLE_LIMIT = 100

COMPOSITE_KEYS = [
    "code_module",
    "code_presentation",
    "id_student",
    "id_site",
    "date"
]

EXACT_KEYS = COMPOSITE_KEYS + ["sum_click"]

VLE_JOIN_KEYS = [
    "code_module",
    "code_presentation",
    "id_site"
]


# ============================================================
# TERMINAL + FILE OUTPUT
# ============================================================

class Tee:
    def __init__(self, filename):
        self.terminal = open(filename, "w", encoding="utf-8")
        self.stdout = sys.stdout

    def write(self, message):
        self.stdout.write(message)
        self.terminal.write(message)

    def flush(self):
        self.stdout.flush()
        self.terminal.flush()

    def close(self):
        self.terminal.close()


log = Tee(REPORT_FILE)
sys.stdout = log


def heading(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def save_csv(df, filename):
    path = os.path.join(OUTPUT_DIR, filename)
    df.to_csv(path, index=False)
    print("Saved:", path)


def percent(numerator, denominator):
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 3)


try:

    print("OULAD - STAGE 2.3")
    print("StudentVLE Repetition and VLE Resource Investigation")
    print("Started:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    if not os.path.exists(STUDENT_VLE_FILE):
        raise FileNotFoundError(STUDENT_VLE_FILE)

    if not os.path.exists(VLE_FILE):
        raise FileNotFoundError(VLE_FILE)

    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    # ========================================================
    # PART 1: LOAD VLE METADATA
    # ========================================================

    heading("PART 1: VLE METADATA")

    vle = pd.read_csv(VLE_FILE, na_values=["?"])

    print("VLE rows:", f"{len(vle):,}")
    print("VLE columns:", list(vle.columns))

    print("\nActivity type distribution:")
    print(vle["activity_type"].value_counts(dropna=False).to_string())

    print("\nMissing values in VLE metadata:")
    print(vle.isna().sum().to_string())

    save_csv(
        vle["activity_type"].value_counts(dropna=False)
        .rename_axis("activity_type")
        .reset_index(name="number_of_resources"),
        "19_vle_activity_type_distribution.csv"
    )

    # Confirm that the VLE join key identifies one resource.
    duplicate_vle_keys = vle.duplicated(
        subset=VLE_JOIN_KEYS,
        keep=False
    ).sum()

    print("\nDuplicate VLE join-key rows:", f"{duplicate_vle_keys:,}")

    if duplicate_vle_keys > 0:
        raise ValueError(
            "VLE join keys are not unique. "
            "Inspect vle.csv before continuing."
        )

    # Keep the metadata needed for joining and interpretation.
    metadata_columns = VLE_JOIN_KEYS + [
        "activity_type",
        "week_from",
        "week_to"
    ]

    vle_metadata = vle[metadata_columns].copy()

    # ========================================================
    # PART 2: CREATE SQLITE DATABASE
    # ========================================================

    heading("PART 2: PREPARING DATABASE")

    connection = sqlite3.connect(DB_FILE)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE exact_rows (
            code_module TEXT,
            code_presentation TEXT,
            id_student INTEGER,
            id_site INTEGER,
            date INTEGER,
            sum_click INTEGER,
            activity_type TEXT,
            occurrences INTEGER NOT NULL,

            PRIMARY KEY (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date,
                sum_click,
                activity_type
            )
        )
    """)

    connection.commit()

    # ========================================================
    # PART 3: PROCESS STUDENTVLE IN CHUNKS
    # ========================================================

    heading("PART 3: PROCESSING STUDENTVLE WITH VLE METADATA")

    total_raw_rows = 0
    total_chunks = 0
    unmatched_rows = 0

    for chunk in pd.read_csv(
        STUDENT_VLE_FILE,
        chunksize=CHUNK_SIZE,
        na_values=["?"]
    ):

        total_chunks += 1
        total_raw_rows += len(chunk)

        # Attach resource metadata to every interaction record.
        merged = chunk.merge(
            vle_metadata,
            on=VLE_JOIN_KEYS,
            how="left",
            indicator=True,
            validate="many_to_one"
        )

        unmatched = (merged["_merge"] != "both").sum()
        unmatched_rows += int(unmatched)

        merged = merged.drop(columns=["_merge"])

        # Use an explicit label for missing resource types.
        merged["activity_type"] = (
            merged["activity_type"]
            .fillna("UNKNOWN")
        )

        grouped = (
            merged.groupby(
                EXACT_KEYS + ["activity_type"],
                dropna=False
            )
            .size()
            .reset_index(name="occurrences")
        )

        records = list(
            grouped.itertuples(index=False, name=None)
        )

        cursor.executemany("""
            INSERT INTO exact_rows (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date,
                sum_click,
                activity_type,
                occurrences
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date,
                sum_click,
                activity_type
            )
            DO UPDATE SET
                occurrences =
                    occurrences + excluded.occurrences
        """, records)

        connection.commit()

        print(
            f"Chunk {total_chunks} | "
            f"Processed {total_raw_rows:,} rows | "
            f"Unmatched so far: {unmatched_rows:,}"
        )

    print("\nTotal original records:", f"{total_raw_rows:,}")
    print("Total unmatched records:", f"{unmatched_rows:,}")

    # ========================================================
    # PART 4: CREATE COMPOSITE-KEY SUMMARY
    # ========================================================

    heading("PART 4: COMPOSITE-KEY ANALYSIS")

    cursor.execute("DROP TABLE IF EXISTS composite_summary")

    cursor.execute("""
        CREATE TABLE composite_summary AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            id_site,
            date,
            activity_type,

            SUM(occurrences) AS total_occurrences,

            COUNT(*) AS distinct_sum_click_values,

            SUM(occurrences - 1) AS exact_duplicate_excess,

            MIN(sum_click) AS minimum_sum_click,
            MAX(sum_click) AS maximum_sum_click

        FROM exact_rows

        GROUP BY
            code_module,
            code_presentation,
            id_student,
            id_site,
            date,
            activity_type
    """)

    connection.commit()

    overall = pd.read_sql_query("""
        SELECT
            COUNT(*) AS total_composite_keys,

            SUM(
                CASE WHEN total_occurrences > 1
                     THEN 1 ELSE 0 END
            ) AS repeated_composite_keys,

            SUM(
                CASE WHEN total_occurrences = 1
                     THEN 1 ELSE 0 END
            ) AS single_occurrence_keys,

            SUM(total_occurrences) AS total_raw_records,

            SUM(total_occurrences - 1)
                AS repeated_composite_excess,

            SUM(exact_duplicate_excess)
                AS exact_duplicate_excess,

            SUM(
                CASE WHEN distinct_sum_click_values > 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_multiple_click_values

        FROM composite_summary
    """, connection)

    print(overall.to_string(index=False))
    save_csv(overall, "20_stage_2_3_overall_summary.csv")

    # ========================================================
    # PART 5: ACTIVITY TYPE ANALYSIS
    # ========================================================

    heading("PART 5: RESOURCE / ACTIVITY TYPE ANALYSIS")

    resource_summary = pd.read_sql_query("""
        SELECT
            activity_type,

            COUNT(*) AS total_composite_keys,

            SUM(
                CASE WHEN total_occurrences > 1
                     THEN 1 ELSE 0 END
            ) AS repeated_composite_keys,

            SUM(
                CASE WHEN total_occurrences = 1
                     THEN 1 ELSE 0 END
            ) AS single_occurrence_keys,

            SUM(total_occurrences) AS total_raw_records,

            SUM(total_occurrences - 1)
                AS repeated_composite_excess,

            SUM(exact_duplicate_excess)
                AS exact_duplicate_excess,

            SUM(
                CASE WHEN distinct_sum_click_values > 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_multiple_click_values,

            MAX(distinct_sum_click_values)
                AS maximum_distinct_click_values

        FROM composite_summary

        GROUP BY activity_type

        ORDER BY total_raw_records DESC
    """, connection)

    resource_summary["repeated_key_percentage"] = (
        resource_summary.apply(
            lambda row: percent(
                row["repeated_composite_keys"],
                row["total_composite_keys"]
            ),
            axis=1
        )
    )

    resource_summary["multiple_click_value_percentage"] = (
        resource_summary.apply(
            lambda row: percent(
                row["keys_with_multiple_click_values"],
                row["total_composite_keys"]
            ),
            axis=1
        )
    )

    print(resource_summary.to_string(index=False))

    save_csv(
        resource_summary,
        "21_resource_type_duplicate_analysis.csv"
    )

    # ========================================================
    # PART 6: MODULE-WISE RESOURCE ANALYSIS
    # ========================================================

    heading("PART 6: MODULE-WISE RESOURCE ANALYSIS")

    module_summary = pd.read_sql_query("""
        SELECT
            code_module,
            code_presentation,
            activity_type,

            COUNT(*) AS total_composite_keys,

            SUM(
                CASE WHEN total_occurrences > 1
                     THEN 1 ELSE 0 END
            ) AS repeated_composite_keys,

            SUM(total_occurrences) AS total_raw_records,

            SUM(total_occurrences - 1)
                AS repeated_composite_excess,

            SUM(exact_duplicate_excess)
                AS exact_duplicate_excess,

            SUM(
                CASE WHEN distinct_sum_click_values > 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_multiple_click_values

        FROM composite_summary

        GROUP BY
            code_module,
            code_presentation,
            activity_type

        ORDER BY
            code_module,
            code_presentation,
            total_raw_records DESC
    """, connection)

    module_summary["repeated_key_percentage"] = (
        module_summary.apply(
            lambda row: percent(
                row["repeated_composite_keys"],
                row["total_composite_keys"]
            ),
            axis=1
        )
    )

    print(module_summary.to_string(index=False))

    save_csv(
        module_summary,
        "22_module_resource_duplicate_analysis.csv"
    )

    # ========================================================
    # PART 7: RESOURCE WEEK INFORMATION
    # ========================================================

    heading("PART 7: RESOURCE WEEK INFORMATION")

    resource_week_summary = pd.read_sql_query("""
        SELECT
            e.activity_type,
            e.code_module,
            e.code_presentation,

            COUNT(DISTINCT e.id_site) AS number_of_sites,

            COUNT(*) AS total_composite_keys,

            SUM(
                CASE WHEN e.total_occurrences > 1
                     THEN 1 ELSE 0 END
            ) AS repeated_composite_keys

        FROM composite_summary e

        GROUP BY
            e.activity_type,
            e.code_module,
            e.code_presentation

        ORDER BY
            e.activity_type,
            e.code_module,
            e.code_presentation
    """, connection)

    # Add week metadata for the distinct resources represented.
    site_week = vle_metadata.drop_duplicates(
        subset=VLE_JOIN_KEYS
    )

    resource_week_summary = resource_week_summary.merge(
        site_week.groupby(
            ["code_module", "code_presentation", "activity_type"],
            dropna=False
        ).agg(
            resources_with_week_information=(
                "week_from",
                lambda x: x.notna().sum()
            ),
            minimum_week=("week_from", "min"),
            maximum_week=("week_to", "max")
        ).reset_index(),
        on=["code_module", "code_presentation", "activity_type"],
        how="left"
    )

    print(resource_week_summary.to_string(index=False))

    save_csv(
        resource_week_summary,
        "23_resource_week_analysis.csv"
    )

    # ========================================================
    # PART 8: FIND REPEATED KEYS WITH DIFFERENT CLICK VALUES
    # ========================================================

    heading("PART 8: REPEATED KEYS WITH DIFFERENT CLICK VALUES")

    different_click_keys = pd.read_sql_query("""
        SELECT *
        FROM composite_summary

        WHERE distinct_sum_click_values > 1

        ORDER BY
            distinct_sum_click_values DESC,
            total_occurrences DESC

        LIMIT ?
    """, connection, params=(SAMPLE_LIMIT,))

    print(different_click_keys.to_string(index=False))

    save_csv(
        different_click_keys,
        "24_sample_keys_with_different_click_values.csv"
    )

    # ========================================================
    # PART 9: FIND EXACT DUPLICATE EXAMPLES
    # ========================================================

    heading("PART 9: EXACT DUPLICATE EXAMPLES")

    exact_duplicate_examples = pd.read_sql_query("""
        SELECT *
        FROM exact_rows

        WHERE occurrences > 1

        ORDER BY occurrences DESC

        LIMIT 100
    """, connection)

    print(exact_duplicate_examples.to_string(index=False))

    save_csv(
        exact_duplicate_examples,
        "25_sample_exact_duplicate_records.csv"
    )

    # ========================================================
    # PART 10: RETRIEVE ORIGINAL ROWS FOR SAMPLE KEYS
    # ========================================================

    heading("PART 10: ORIGINAL ROW-LEVEL EXAMPLES")

    selected_keys = set(
        tuple(row)
        for row in different_click_keys[COMPOSITE_KEYS]
        .itertuples(index=False, name=None)
    )

    original_samples = []

    if selected_keys:

        for chunk in pd.read_csv(
            STUDENT_VLE_FILE,
            chunksize=CHUNK_SIZE,
            na_values=["?"]
        ):

            chunk_keys = list(
                chunk[COMPOSITE_KEYS].itertuples(
                    index=False,
                    name=None
                )
            )

            mask = [
                key in selected_keys
                for key in chunk_keys
            ]

            matched = chunk.loc[mask].copy()

            if not matched.empty:
                original_samples.append(matched)

        if original_samples:
            original_samples = pd.concat(
                original_samples,
                ignore_index=True
            )

            original_samples = original_samples.merge(
                vle_metadata,
                on=VLE_JOIN_KEYS,
                how="left",
                validate="many_to_one"
            )

            original_samples = original_samples.sort_values(
                COMPOSITE_KEYS + ["sum_click"]
            )

            print(original_samples.to_string(index=False))

            save_csv(
                original_samples,
                "26_original_rows_for_different_click_keys.csv"
            )

    else:
        print("No keys with multiple click values were selected.")

    # ========================================================
    # PART 11: FINAL VALIDATION
    # ========================================================

    heading("PART 11: FINAL VALIDATION")

    reconstructed = pd.read_sql_query("""
        SELECT SUM(occurrences) AS total
        FROM exact_rows
    """, connection).iloc[0]["total"]

    print("Original records processed:", f"{total_raw_rows:,}")
    print("Records reconstructed:", f"{int(reconstructed):,}")
    print("Unmatched VLE references:", f"{unmatched_rows:,}")

    if int(reconstructed) == total_raw_rows and unmatched_rows == 0:
        print("\nVALIDATION PASSED.")
        print("All records accounted for and all VLE references matched.")
    else:
        print("\nVALIDATION WARNING.")
        print("Inspect the record counts and unmatched references.")

    print("\nStage 2.3 completed.")
    print("Output directory:", OUTPUT_DIR)

    connection.close()

    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

except Exception as error:
    print("\nERROR:")
    print(str(error))
    print("\nIf processing failed, the temporary database was retained.")

finally:
    sys.stdout = log.stdout
    log.close()
