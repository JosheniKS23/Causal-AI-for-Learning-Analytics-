
import os
import sys
import sqlite3
import pandas as pd
from datetime import datetime

# ============================================================
# OULAD STAGE 2.1
# COMPOSITE RELATIONSHIP AND DUPLICATE VALIDATION
# ============================================================

BASE_DIR = os.getcwd()

OUTPUT_DIR = os.path.join(
    BASE_DIR, "outputs", "stage_02"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

CHUNK_SIZE = 100000

REPORT_PATH = os.path.join(
    OUTPUT_DIR,
    "08_composite_validation_report.txt"
)

FK_PATH = os.path.join(
    OUTPUT_DIR,
    "09_composite_fk_validation.csv"
)

DUPLICATE_PATH = os.path.join(
    OUTPUT_DIR,
    "10_studentVle_duplicate_analysis.csv"
)

SAMPLE_PATH = os.path.join(
    OUTPUT_DIR,
    "11_validation_issue_samples.csv"
)

DB_PATH = os.path.join(
    OUTPUT_DIR,
    "temporary_duplicate_analysis.db"
)


# ============================================================
# TERMINAL + FILE OUTPUT
# ============================================================

class Tee:

    def __init__(self, *streams):
        self.streams = streams

    def write(self, message):
        for stream in self.streams:
            stream.write(message)
            stream.flush()

    def flush(self):
        for stream in self.streams:
            stream.flush()


# ============================================================
# LOAD DATA
# ============================================================

def load_csv(filename, columns=None):

    path = os.path.join(BASE_DIR, filename)

    return pd.read_csv(
        path,
        usecols=columns,
        na_values=["?"]
    )


# ============================================================
# FOREIGN KEY VALIDATION
# ============================================================

def validate_composite_fk(
    relationship,
    source,
    target,
    key_columns
):

    source_keys = source[key_columns].drop_duplicates()

    target_keys = target[key_columns].drop_duplicates()

    result = source_keys.merge(
        target_keys,
        on=key_columns,
        how="left",
        indicator=True
    )

    matched = result["_merge"].eq("both").sum()

    unmatched = result["_merge"].eq("left_only").sum()

    total = len(result)

    percentage = (
        matched / total * 100 if total else 0
    )

    status = "PASS" if unmatched == 0 else "FAIL"

    print("\nRelationship:", relationship)
    print("Key columns:", key_columns)
    print("Unique source keys:", f"{total:,}")
    print("Matched:", f"{matched:,}")
    print("Unmatched:", f"{unmatched:,}")
    print("Match percentage:", f"{percentage:.2f}%")
    print("Status:", status)

    unmatched_sample = result[
        result["_merge"] == "left_only"
    ].head(20)

    return {
        "relationship": relationship,
        "key_columns": ", ".join(key_columns),
        "unique_source_keys": total,
        "matched_keys": int(matched),
        "unmatched_keys": int(unmatched),
        "match_percentage": round(percentage, 2),
        "status": status
    }, unmatched_sample[key_columns]


# ============================================================
# STUDENT ASSESSMENT COMPOSITE VALIDATION
# ============================================================

def validate_student_assessment():

    print("\n" + "=" * 75)
    print("1. STUDENT-ASSESSMENT COMPOSITE VALIDATION")
    print("=" * 75)

    student_assessment = load_csv(
        "studentAssessment.csv"
    )

    assessments = load_csv(
        "assessments.csv",
        [
            "id_assessment",
            "code_module",
            "code_presentation"
        ]
    )

    student_info = load_csv(
        "studentInfo.csv",
        [
            "id_student",
            "code_module",
            "code_presentation"
        ]
    )

    # Attach module and presentation to each assessment record.
    combined = student_assessment.merge(
        assessments,
        on="id_assessment",
        how="left",
        validate="many_to_one",
        indicator="assessment_match"
    )

    print(
        "\nAssessment ID unmatched records:",
        int(
            combined["assessment_match"]
            .eq("left_only").sum()
        )
    )

    # Validate student within the assessment's module
    # and presentation, rather than using student ID alone.

    valid_student_keys = student_info[
        [
            "id_student",
            "code_module",
            "code_presentation"
        ]
    ].drop_duplicates()

    checked = combined.merge(
        valid_student_keys,
        on=[
            "id_student",
            "code_module",
            "code_presentation"
        ],
        how="left",
        indicator="student_match"
    )

    matched = checked["student_match"].eq("both").sum()

    unmatched = checked["student_match"].eq("left_only").sum()

    total = len(checked)

    percentage = matched / total * 100 if total else 0

    print("\nComposite student-assessment validation")
    print("Total assessment records:", f"{total:,}")
    print("Matched:", f"{matched:,}")
    print("Unmatched:", f"{unmatched:,}")
    print("Match percentage:", f"{percentage:.2f}%")

    issues = checked[
        checked["student_match"] == "left_only"
    ][
        [
            "id_assessment",
            "id_student",
            "code_module",
            "code_presentation"
        ]
    ].head(20).copy()

    result = {
        "relationship": "studentAssessment -> studentInfo (composite)",
        "key_columns": (
            "id_student, code_module, code_presentation"
        ),
        "unique_source_keys": total,
        "matched_keys": int(matched),
        "unmatched_keys": int(unmatched),
        "match_percentage": round(percentage, 2),
        "status": "PASS" if unmatched == 0 else "FAIL"
    }

    return result, issues


# ============================================================
# STUDENT VLE COMPOSITE FOREIGN KEY VALIDATION
# ============================================================

def validate_student_vle_relationships():

    print("\n" + "=" * 75)
    print("2. STUDENT VLE COMPOSITE RELATIONSHIP VALIDATION")
    print("=" * 75)

    student_info = load_csv(
        "studentInfo.csv",
        [
            "code_module",
            "code_presentation",
            "id_student"
        ]
    ).drop_duplicates()

    vle = load_csv(
        "vle.csv",
        [
            "code_module",
            "code_presentation",
            "id_site"
        ]
    ).drop_duplicates()

    student_keys = set(
        map(
            tuple,
            student_info[
                [
                    "code_module",
                    "code_presentation",
                    "id_student"
                ]
            ].itertuples(index=False, name=None)
        )
    )

    vle_keys = set(
        map(
            tuple,
            vle[
                [
                    "code_module",
                    "code_presentation",
                    "id_site"
                ]
            ].itertuples(index=False, name=None)
        )
    )

    student_unmatched = 0
    site_unmatched = 0
    total_rows = 0

    student_unmatched_samples = []
    site_unmatched_samples = []

    path = os.path.join(BASE_DIR, "studentVle.csv")

    columns = [
        "code_module",
        "code_presentation",
        "id_student",
        "id_site"
    ]

    for chunk_number, chunk in enumerate(
        pd.read_csv(
            path,
            usecols=columns,
            chunksize=CHUNK_SIZE,
            na_values=["?"]
        ),
        start=1
    ):

        total_rows += len(chunk)

        student_tuples = list(
            chunk[
                [
                    "code_module",
                    "code_presentation",
                    "id_student"
                ]
            ].itertuples(index=False, name=None)
        )

        site_tuples = list(
            chunk[
                [
                    "code_module",
                    "code_presentation",
                    "id_site"
                ]
            ].itertuples(index=False, name=None)
        )

        student_mask = [
            key not in student_keys
            for key in student_tuples
        ]

        site_mask = [
            key not in vle_keys
            for key in site_tuples
        ]

        student_unmatched += sum(student_mask)
        site_unmatched += sum(site_mask)

        if any(student_mask) and len(student_unmatched_samples) < 20:

            samples = chunk.loc[
                student_mask,
                [
                    "code_module",
                    "code_presentation",
                    "id_student"
                ]
            ].drop_duplicates()

            student_unmatched_samples.extend(
                samples.head(
                    20 - len(student_unmatched_samples)
                ).to_dict("records")
            )

        if any(site_mask) and len(site_unmatched_samples) < 20:

            samples = chunk.loc[
                site_mask,
                [
                    "code_module",
                    "code_presentation",
                    "id_site"
                ]
            ].drop_duplicates()

            site_unmatched_samples.extend(
                samples.head(
                    20 - len(site_unmatched_samples)
                ).to_dict("records")
            )

        if chunk_number % 20 == 0:
            print(
                "Processed:",
                f"{total_rows:,}",
                "studentVle records"
            )

    student_matched = total_rows - student_unmatched
    site_matched = total_rows - site_unmatched

    student_percentage = (
        student_matched / total_rows * 100
        if total_rows else 0
    )

    site_percentage = (
        site_matched / total_rows * 100
        if total_rows else 0
    )

    print("\nStudent reference validation:")
    print("Total rows:", f"{total_rows:,}")
    print("Matched:", f"{student_matched:,}")
    print("Unmatched:", f"{student_unmatched:,}")
    print("Match percentage:", f"{student_percentage:.2f}%")

    print("\nVLE site reference validation:")
    print("Matched:", f"{site_matched:,}")
    print("Unmatched:", f"{site_unmatched:,}")
    print("Match percentage:", f"{site_percentage:.2f}%")

    results = [
        {
            "relationship": "studentVle -> studentInfo",
            "key_columns": (
                "code_module, code_presentation, id_student"
            ),
            "unique_source_keys": "Row-level validation",
            "matched_keys": student_matched,
            "unmatched_keys": student_unmatched,
            "match_percentage": round(
                student_percentage, 2
            ),
            "status": (
                "PASS" if student_unmatched == 0 else "FAIL"
            )
        },
        {
            "relationship": "studentVle -> vle",
            "key_columns": (
                "code_module, code_presentation, id_site"
            ),
            "unique_source_keys": "Row-level validation",
            "matched_keys": site_matched,
            "unmatched_keys": site_unmatched,
            "match_percentage": round(site_percentage, 2),
            "status": (
                "PASS" if site_unmatched == 0 else "FAIL"
            )
        }
    ]

    issues = []

    for item in student_unmatched_samples:
        issues.append({
            "issue_type": "Unmatched studentVle student key",
            "details": str(item)
        })

    for item in site_unmatched_samples:
        issues.append({
            "issue_type": "Unmatched studentVle site key",
            "details": str(item)
        })

    return results, issues


# ============================================================
# STUDENT VLE DUPLICATE ANALYSIS USING SQLITE
# ============================================================

def analyze_student_vle_duplicates():

    print("\n" + "=" * 75)
    print("3. STUDENT VLE DUPLICATE ANALYSIS")
    print("=" * 75)

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    connection = sqlite3.connect(DB_PATH)

    cursor = connection.cursor()

    # Performance settings for temporary analysis database.
    cursor.execute("PRAGMA journal_mode = OFF")
    cursor.execute("PRAGMA synchronous = OFF")
    cursor.execute("PRAGMA temp_store = MEMORY")

    # Exact duplicate detection:
    # all six original columns must be identical.

    cursor.execute("""
        CREATE TABLE exact_rows (
            code_module TEXT,
            code_presentation TEXT,
            id_student INTEGER,
            id_site INTEGER,
            date INTEGER,
            sum_click INTEGER,
            occurrences INTEGER DEFAULT 1,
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

    # Composite duplicate detection:
    # same student, site, module, presentation and date,
    # regardless of sum_click.

    cursor.execute("""
        CREATE TABLE composite_rows (
            code_module TEXT,
            code_presentation TEXT,
            id_student INTEGER,
            id_site INTEGER,
            date INTEGER,
            occurrences INTEGER DEFAULT 1,
            distinct_click_values INTEGER DEFAULT 1,
            first_sum_click INTEGER,
            PRIMARY KEY (
                code_module,
                code_presentation,
                id_student,
                id_site,
                date
            )
        )
    """)

    insert_exact = """
        INSERT INTO exact_rows VALUES (?, ?, ?, ?, ?, ?, 1)
        ON CONFLICT (
            code_module, code_presentation,
            id_student, id_site, date, sum_click
        )
        DO UPDATE SET occurrences = occurrences + 1
    """

    insert_composite = """
        INSERT INTO composite_rows (
            code_module,
            code_presentation,
            id_student,
            id_site,
            date,
            occurrences,
            distinct_click_values,
            first_sum_click
        )
        VALUES (?, ?, ?, ?, ?, 1, 1, ?)

        ON CONFLICT (
            code_module,
            code_presentation,
            id_student,
            id_site,
            date
        )
        DO UPDATE SET
            occurrences = occurrences + 1,
            distinct_click_values =
                distinct_click_values +
                CASE
                    WHEN first_sum_click != excluded.first_sum_click
                    THEN 1 ELSE 0
                END
    """

    path = os.path.join(BASE_DIR, "studentVle.csv")

    total_rows = 0

    print("\nReading studentVle.csv in chunks...")

    for chunk_number, chunk in enumerate(
        pd.read_csv(
            path,
            chunksize=CHUNK_SIZE
        ),
        start=1
    ):

        records = chunk[
            [
                "code_module",
                "code_presentation",
                "id_student",
                "id_site",
                "date",
                "sum_click"
            ]
        ].itertuples(index=False, name=None)

        cursor.executemany(
            insert_exact,
            records
        )

        # Reiterate over the chunk for composite keys.
        composite_records = (
            (
                module,
                presentation,
                student,
                site,
                date,
                clicks
            )
            for module, presentation, student,
            site, date, clicks in chunk[
                [
                    "code_module",
                    "code_presentation",
                    "id_student",
                    "id_site",
                    "date",
                    "sum_click"
                ]
            ].itertuples(index=False, name=None)
        )

        cursor.executemany(
            insert_composite,
            composite_records
        )

        total_rows += len(chunk)

        if chunk_number % 20 == 0:
            print(
                "Processed:",
                f"{total_rows:,}",
                "records"
            )

    connection.commit()

    cursor.execute("""
        SELECT
            COALESCE(SUM(occurrences - 1), 0)
        FROM exact_rows
    """)

    exact_duplicate_rows = cursor.fetchone()[0]

    cursor.execute("""
        SELECT
            COALESCE(SUM(occurrences - 1), 0),
            COUNT(*),
            COALESCE(SUM(
                CASE WHEN distinct_click_values > 1
                     THEN occurrences - 1
                     ELSE 0
                END
            ), 0)
        FROM composite_rows
    """)

    composite_stats = cursor.fetchone()

    composite_duplicate_rows = composite_stats[0]
    unique_composite_keys = composite_stats[1]
    repeated_keys_with_different_clicks = composite_stats[2]

    print("\nSTUDENT VLE DUPLICATE RESULTS")

    print("Total records:", f"{total_rows:,}")

    print(
        "Unique exact rows:",
        f"{total_rows - exact_duplicate_rows:,}"
    )

    print(
        "Exact duplicate rows:",
        f"{exact_duplicate_rows:,}"
    )

    print(
        "Unique composite keys:",
        f"{unique_composite_keys:,}"
    )

    print(
        "Repeated composite-key rows:",
        f"{composite_duplicate_rows:,}"
    )

    print(
        "Repeated keys with differing sum_click:",
        f"{repeated_keys_with_different_clicks:,}"
    )

    # Save a sample of repeated composite keys.

    cursor.execute("""
        SELECT
            code_module,
            code_presentation,
            id_student,
            id_site,
            date,
            occurrences,
            distinct_click_values,
            first_sum_click
        FROM composite_rows
        WHERE occurrences > 1
        ORDER BY occurrences DESC
        LIMIT 20
    """)

    duplicate_samples = cursor.fetchall()

    sample_df = pd.DataFrame(
        duplicate_samples,
        columns=[
            "code_module",
            "code_presentation",
            "id_student",
            "id_site",
            "date",
            "occurrences",
            "distinct_click_values",
            "first_sum_click"
        ]
    )

    sample_df.to_csv(
        DUPLICATE_PATH,
        index=False
    )

    print("\nTop repeated composite-key samples:")
    print(
        sample_df.to_string(index=False)
        if not sample_df.empty
        else "No repeated composite keys found."
    )

    result = {
        "table": "studentVle",
        "total_records": total_rows,
        "unique_exact_rows": (
            total_rows - exact_duplicate_rows
        ),
        "exact_duplicate_rows": exact_duplicate_rows,
        "unique_composite_keys": unique_composite_keys,
        "repeated_composite_key_rows": (
            composite_duplicate_rows
        ),
        "repeated_keys_with_different_clicks": (
            repeated_keys_with_different_clicks
        )
    }

    connection.close()

    # Remove temporary database after analysis.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    return result


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 75)
    print(" OULAD COMPOSITE RELATIONSHIP VALIDATION")
    print("=" * 75)

    print("\nStarted:", datetime.now())

    fk_results = []
    issue_samples = []

    # 1. StudentAssessment composite validation
    result, issues = validate_student_assessment()

    fk_results.append(result)

    if not issues.empty:
        for _, row in issues.iterrows():
            issue_samples.append({
                "issue_type": (
                    "Unmatched studentAssessment composite key"
                ),
                "details": str(row.to_dict())
            })

    # 2. StudentVle composite validation
    results, issues = validate_student_vle_relationships()

    fk_results.extend(results)
    issue_samples.extend(issues)

    # 3. StudentVle duplicate analysis
    duplicate_result = analyze_student_vle_duplicates()

    # 4. Save reports
    print("\n" + "=" * 75)
    print("4. SAVING VALIDATION REPORTS")
    print("=" * 75)

    fk_df = pd.DataFrame(fk_results)

    duplicate_df = pd.DataFrame(
        [duplicate_result]
    )

    issue_df = pd.DataFrame(
        issue_samples,
        columns=["issue_type", "details"]
    )

    fk_df.to_csv(FK_PATH, index=False)

    duplicate_df.to_csv(
        os.path.join(
            OUTPUT_DIR,
            "10_studentVle_duplicate_summary.csv"
        ),
        index=False
    )

    issue_df.to_csv(
        SAMPLE_PATH,
        index=False
    )

    print("\nComposite FK report:", FK_PATH)

    print(
        "Duplicate summary:",
        os.path.join(
            OUTPUT_DIR,
            "10_studentVle_duplicate_summary.csv"
        )
    )

    print("Duplicate samples:", DUPLICATE_PATH)
    print("Validation issue samples:", SAMPLE_PATH)

    print("\n" + "=" * 75)
    print("5. FINAL COMPOSITE VALIDATION SUMMARY")
    print("=" * 75)

    print("\nFOREIGN KEY RESULTS")
    print(fk_df.to_string(index=False))

    print("\nDUPLICATE RESULTS")
    print(duplicate_df.to_string(index=False))

    print("\nTotal unmatched issue samples:", len(issue_df))

    print("\nCompleted:", datetime.now())

    print("\n" + "=" * 75)
    print("STAGE 2.1 COMPLETED")
    print("=" * 75)


if __name__ == "__main__":

    with open(
        REPORT_PATH,
        "w",
        encoding="utf-8"
    ) as report:

        original_stdout = sys.stdout

        sys.stdout = Tee(
            original_stdout,
            report
        )

        try:
            main()

        except Exception as error:
            print("\nERROR:", repr(error))
            raise

        finally:
            sys.stdout = original_stdout
