
import os
import sqlite3
import pandas as pd
from datetime import datetime

# ============================================================
# STAGE 2.2: STUDENTVLE DUPLICATE INVESTIGATION
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "studentVle.csv")

OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "stage_02")
os.makedirs(OUTPUT_DIR, exist_ok=True)

CHUNK_SIZE = 100_000

DB_FILE = os.path.join(OUTPUT_DIR, "temporary_duplicate_analysis.db")
REPORT_FILE = os.path.join(
    OUTPUT_DIR, "12_studentVle_duplicate_investigation.txt"
)

# Composite key: one student, one VLE site, one date,
# within a particular module and presentation.
COMPOSITE_KEYS = [
    "code_module",
    "code_presentation",
    "id_student",
    "id_site",
    "date"
]

# Full row key includes sum_click.
EXACT_KEYS = COMPOSITE_KEYS + ["sum_click"]


# ============================================================
# TERMINAL + FILE OUTPUT
# ============================================================

class Tee:
    def __init__(self, filename):
        self.terminal = open(filename, "w", encoding="utf-8")
        self.stdout = os.sys.stdout

    def write(self, message):
        self.stdout.write(message)
        self.terminal.write(message)

    def flush(self):
        self.stdout.flush()
        self.terminal.flush()

    def close(self):
        self.terminal.close()


log = Tee(REPORT_FILE)
os.sys.stdout = log


def heading(text):
    print("\n" + "=" * 75)
    print(text)
    print("=" * 75)


def save_csv(dataframe, filename):
    path = os.path.join(OUTPUT_DIR, filename)
    dataframe.to_csv(path, index=False)
    print(f"Saved: {path}")


try:

    print("OULAD - STAGE 2.2")
    print("StudentVLE Duplicate Investigation")
    print("Started:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    if not os.path.exists(DATA_FILE):
        raise FileNotFoundError(f"Dataset not found: {DATA_FILE}")

    # Remove an old temporary database, if present.
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    connection = sqlite3.connect(DB_FILE)
    cursor = connection.cursor()

    # One database row per unique six-column record.
    # occurrences stores how many times that exact row appeared.
    cursor.execute("""
        CREATE TABLE exact_rows (
            code_module TEXT,
            code_presentation TEXT,
            id_student INTEGER,
            id_site INTEGER,
            date INTEGER,
            sum_click INTEGER,
            occurrences INTEGER NOT NULL,
            PRIMARY KEY (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date,
                sum_click
            )
        )
    """)

    connection.commit()

    # ========================================================
    # PART 1: READ STUDENTVLE IN CHUNKS
    # ========================================================

    heading("PART 1: PROCESSING STUDENTVLE")

    total_raw_rows = 0
    total_chunks = 0

    for chunk in pd.read_csv(
        DATA_FILE,
        chunksize=CHUNK_SIZE,
        na_values=["?"]
    ):

        total_chunks += 1
        total_raw_rows += len(chunk)

        # Check that the required columns exist.
        chunk = chunk[EXACT_KEYS]

        # Count identical rows inside this chunk first.
        grouped = (
            chunk.groupby(EXACT_KEYS, dropna=False)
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
                occurrences
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date,
                sum_click
            )
            DO UPDATE SET
                occurrences =
                    occurrences + excluded.occurrences
        """, records)

        connection.commit()

        print(
            f"Processed chunk {total_chunks} | "
            f"Rows processed: {total_raw_rows:,}"
        )

    print("\nTotal raw records processed:", f"{total_raw_rows:,}")

    # ========================================================
    # PART 2: EXACT DUPLICATE ANALYSIS
    # ========================================================

    heading("PART 2: EXACT DUPLICATE ANALYSIS")

    exact_summary = pd.read_sql_query("""
        SELECT
            COUNT(*) AS unique_exact_rows,
            SUM(occurrences) AS total_raw_records,
            SUM(occurrences - 1) AS exact_duplicate_excess,
            SUM(CASE WHEN occurrences = 1 THEN 1 ELSE 0 END)
                AS exact_rows_seen_once,
            SUM(CASE WHEN occurrences > 1 THEN 1 ELSE 0 END)
                AS exact_rows_repeated
        FROM exact_rows
    """, connection)

    print(exact_summary.to_string(index=False))
    save_csv(exact_summary, "12_exact_duplicate_summary.csv")

    # How many distinct exact rows appeared 1, 2, 3, ... times?
    exact_frequency = pd.read_sql_query("""
        SELECT
            occurrences AS times_seen,
            COUNT(*) AS number_of_unique_exact_rows,
            SUM(occurrences) AS total_raw_records,
            SUM(occurrences - 1) AS duplicate_excess
        FROM exact_rows
        GROUP BY occurrences
        ORDER BY occurrences
    """, connection)

    print("\nExact-row frequency distribution:")
    print(exact_frequency.to_string(index=False))

    save_csv(
        exact_frequency,
        "13_exact_row_frequency_distribution.csv"
    )

    # ========================================================
    # PART 3: COMPOSITE-KEY ANALYSIS
    # ========================================================

    heading("PART 3: COMPOSITE-KEY ANALYSIS")

    # exact_rows contains one row per distinct sum_click value.
    # Therefore COUNT(*) gives the true number of distinct
    # sum_click values for each composite key.

    cursor.execute("DROP TABLE IF EXISTS composite_summary")

    cursor.execute("""
        CREATE TABLE composite_summary AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            id_site,
            date,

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
            date
    """)

    connection.commit()

    composite_summary = pd.read_sql_query("""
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

            SUM(total_occurrences - 1)
                AS repeated_composite_excess,

            SUM(
                CASE WHEN distinct_sum_click_values > 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_multiple_click_values

        FROM composite_summary
    """, connection)

    print(composite_summary.to_string(index=False))

    save_csv(
        composite_summary,
        "14_composite_key_summary.csv"
    )

    # ========================================================
    # PART 4: COMPOSITE-KEY FREQUENCY DISTRIBUTION
    # ========================================================

    heading("PART 4: COMPOSITE-KEY FREQUENCY DISTRIBUTION")

    composite_frequency = pd.read_sql_query("""
        SELECT
            total_occurrences AS times_seen,
            COUNT(*) AS number_of_composite_keys,
            SUM(total_occurrences) AS total_raw_records,
            SUM(total_occurrences - 1) AS repeated_excess

        FROM composite_summary

        GROUP BY total_occurrences

        ORDER BY total_occurrences
    """, connection)

    print(composite_frequency.to_string(index=False))

    save_csv(
        composite_frequency,
        "15_composite_key_frequency_distribution.csv"
    )

    # ========================================================
    # PART 5: DISTINCT SUM_CLICK VALUE ANALYSIS
    # ========================================================

    heading("PART 5: DISTINCT SUM_CLICK VALUE ANALYSIS")

    click_value_summary = pd.read_sql_query("""
        SELECT
            COUNT(*) AS total_composite_keys,

            SUM(
                CASE WHEN distinct_sum_click_values = 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_one_click_value,

            SUM(
                CASE WHEN distinct_sum_click_values > 1
                     THEN 1 ELSE 0 END
            ) AS keys_with_multiple_click_values,

            MAX(distinct_sum_click_values)
                AS maximum_distinct_click_values

        FROM composite_summary
    """, connection)

    print(click_value_summary.to_string(index=False))

    save_csv(
        click_value_summary,
        "16_distinct_sum_click_analysis.csv"
    )

    # ========================================================
    # PART 6: MODULE-WISE ANALYSIS
    # ========================================================

    heading("PART 6: MODULE-WISE DUPLICATE ANALYSIS")

    module_summary = pd.read_sql_query("""
        SELECT
            code_module,
            code_presentation,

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

        GROUP BY code_module, code_presentation

        ORDER BY code_module, code_presentation
    """, connection)

    print(module_summary.to_string(index=False))

    save_csv(
        module_summary,
        "17_module_wise_duplicate_analysis.csv"
    )

    # ========================================================
    # PART 7: MOST FREQUENTLY REPEATED COMPOSITE KEYS
    # ========================================================

    heading("PART 7: TOP 50 REPEATED COMPOSITE KEYS")

    sample_repeated = pd.read_sql_query("""
        SELECT *
        FROM composite_summary

        WHERE total_occurrences > 1

        ORDER BY
            total_occurrences DESC,
            distinct_sum_click_values DESC

        LIMIT 50
    """, connection)

    print(sample_repeated.to_string(index=False))

    save_csv(
        sample_repeated,
        "18_top_50_repeated_composite_keys.csv"
    )

    # ========================================================
    # PART 8: FINAL VALIDATION
    # ========================================================

    heading("PART 8: FINAL VALIDATION")

    validation = pd.read_sql_query("""
        SELECT
            SUM(occurrences) AS reconstructed_raw_rows,
            COUNT(*) AS unique_exact_rows,
            SUM(occurrences - 1) AS exact_duplicate_excess
        FROM exact_rows
    """, connection)

    reconstructed = int(
        validation.iloc[0]["reconstructed_raw_rows"]
    )

    print("Original records processed:", f"{total_raw_rows:,}")
    print("Records reconstructed:", f"{reconstructed:,}")

    if reconstructed == total_raw_rows:
        print("VALIDATION PASSED: All records accounted for.")
    else:
        print("WARNING: Record counts do not match.")

    print("\nStage 2.2 completed successfully.")
    print("Output directory:", OUTPUT_DIR)

    connection.close()

    # Remove the temporary SQLite database.
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

except Exception as error:
    print("\nERROR OCCURRED:")
    print(str(error))
    print("\nTemporary database retained for investigation.")

finally:
    os.sys.stdout = log.stdout
    log.close()
