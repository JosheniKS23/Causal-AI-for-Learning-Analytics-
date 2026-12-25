
import os
import sys
import pandas as pd
from datetime import datetime

# ============================================================
# OULAD - STAGE 2: RELATIONSHIP AND DATA INTEGRITY ANALYSIS
# ============================================================

BASE_DIR = os.getcwd()
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "stage_02")

os.makedirs(OUTPUT_DIR, exist_ok=True)

CHUNK_SIZE = 100000

REPORT_PATH = os.path.join(
    OUTPUT_DIR, "04_oulad_relationship_analysis.txt"
)

KEY_REPORT_PATH = os.path.join(
    OUTPUT_DIR, "05_primary_key_analysis.csv"
)

FK_REPORT_PATH = os.path.join(
    OUTPUT_DIR, "06_foreign_key_analysis.csv"
)

DUPLICATE_PATH = os.path.join(
    OUTPUT_DIR, "07_duplicate_analysis.csv"
)


class Tee:
    """Print output to terminal and report simultaneously."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, message):
        for stream in self.streams:
            stream.write(message)
            stream.flush()

    def flush(self):
        for stream in self.streams:
            stream.flush()


def load_csv(filename, columns=None):
    path = os.path.join(BASE_DIR, filename)

    return pd.read_csv(
        path,
        usecols=columns,
        na_values=["?"]
    )


def check_primary_key(name, dataframe, key_columns):

    duplicate_count = dataframe.duplicated(
        subset=key_columns
    ).sum()

    unique_count = dataframe.drop_duplicates(
        subset=key_columns
    ).shape[0]

    total_rows = len(dataframe)

    status = (
        "UNIQUE"
        if duplicate_count == 0
        else "DUPLICATES FOUND"
    )

    print(f"\nTable: {name}")
    print("Key columns:", key_columns)
    print("Total records:", f"{total_rows:,}")
    print("Unique key combinations:", f"{unique_count:,}")
    print("Duplicate key records:", f"{duplicate_count:,}")
    print("Status:", status)

    return {
        "table": name,
        "key_columns": ", ".join(key_columns),
        "total_records": total_rows,
        "unique_keys": unique_count,
        "duplicate_records": int(duplicate_count),
        "status": status
    }


def check_foreign_key(
    relationship_name,
    source_df,
    source_columns,
    target_df,
    target_columns
):

    source = source_df[source_columns].drop_duplicates()
    target = target_df[target_columns].drop_duplicates()

    source = source.rename(
        columns=dict(zip(source_columns, target_columns))
    )

    comparison = source.merge(
        target,
        on=target_columns,
        how="left",
        indicator=True
    )

    matched = (comparison["_merge"] == "both").sum()
    unmatched = (comparison["_merge"] == "left_only").sum()

    total = len(comparison)

    match_percentage = (
        matched / total * 100 if total else 0
    )

    status = "PASS" if unmatched == 0 else "UNMATCHED RECORDS"

    print(f"\nRelationship: {relationship_name}")
    print("Source key:", source_columns)
    print("Target key:", target_columns)
    print("Unique source keys:", f"{total:,}")
    print("Matched keys:", f"{matched:,}")
    print("Unmatched keys:", f"{unmatched:,}")
    print("Match percentage:", f"{match_percentage:.2f}%")
    print("Status:", status)

    return {
        "relationship": relationship_name,
        "source_key": ", ".join(source_columns),
        "target_key": ", ".join(target_columns),
        "unique_source_keys": total,
        "matched_keys": int(matched),
        "unmatched_keys": int(unmatched),
        "match_percentage": round(match_percentage, 2),
        "status": status
    }


def main():

    print("=" * 75)
    print("       OULAD RELATIONSHIP AND INTEGRITY ANALYSIS")
    print("=" * 75)

    print("\nStarted:", datetime.now())
    print("Dataset:", BASE_DIR)
    print("Output:", OUTPUT_DIR)

    # --------------------------------------------------------
    # 1. LOAD TABLES
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("1. LOADING TABLES")
    print("=" * 75)

    courses = load_csv("courses.csv")
    assessments = load_csv("assessments.csv")
    student_assessment = load_csv("studentAssessment.csv")
    student_info = load_csv("studentInfo.csv")
    student_registration = load_csv("studentRegistration.csv")
    vle = load_csv("vle.csv")

    # Load only necessary columns from the large VLE log.
    student_vle_columns = [
        "code_module",
        "code_presentation",
        "id_student",
        "id_site"
    ]

    print("\nLoaded smaller tables successfully.")

    print("Loading studentVle.csv in chunks for FK analysis.")

    print("\nTable dimensions:")

    tables = {
        "courses": courses,
        "assessments": assessments,
        "studentAssessment": student_assessment,
        "studentInfo": student_info,
        "studentRegistration": student_registration,
        "vle": vle
    }

    for name, df in tables.items():
        print(f"{name}: {df.shape}")

    # --------------------------------------------------------
    # 2. PRIMARY KEY ANALYSIS
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("2. PRIMARY KEY UNIQUENESS ANALYSIS")
    print("=" * 75)

    primary_results = []

    primary_results.append(
        check_primary_key(
            "courses",
            courses,
            ["code_module", "code_presentation"]
        )
    )

    primary_results.append(
        check_primary_key(
            "assessments",
            assessments,
            ["id_assessment"]
        )
    )

    primary_results.append(
        check_primary_key(
            "studentAssessment",
            student_assessment,
            ["id_assessment", "id_student"]
        )
    )

    primary_results.append(
        check_primary_key(
            "studentInfo",
            student_info,
            ["code_module", "code_presentation", "id_student"]
        )
    )

    primary_results.append(
        check_primary_key(
            "studentRegistration",
            student_registration,
            ["code_module", "code_presentation", "id_student"]
        )
    )

    primary_results.append(
        check_primary_key(
            "vle",
            vle,
            ["id_site", "code_module", "code_presentation"]
        )
    )

    primary_df = pd.DataFrame(primary_results)

    # --------------------------------------------------------
    # 3. DUPLICATE RECORD ANALYSIS
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("3. DUPLICATE RECORD ANALYSIS")
    print("=" * 75)

    duplicate_results = []

    for name, df in tables.items():

        duplicates = int(df.duplicated().sum())

        print(f"\n{name}")
        print("Exact duplicate rows:", f"{duplicates:,}")

        duplicate_results.append({
            "table": name,
            "exact_duplicate_rows": duplicates
        })

    # --------------------------------------------------------
    # 4. FOREIGN KEY ANALYSIS
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("4. FOREIGN KEY RELATIONSHIP ANALYSIS")
    print("=" * 75)

    fk_results = []

    # Assessment -> Course
    fk_results.append(
        check_foreign_key(
            "assessments -> courses",
            assessments,
            ["code_module", "code_presentation"],
            courses,
            ["code_module", "code_presentation"]
        )
    )

    # Student information -> Course
    fk_results.append(
        check_foreign_key(
            "studentInfo -> courses",
            student_info,
            ["code_module", "code_presentation"],
            courses,
            ["code_module", "code_presentation"]
        )
    )

    # Registration -> Course
    fk_results.append(
        check_foreign_key(
            "studentRegistration -> courses",
            student_registration,
            ["code_module", "code_presentation"],
            courses,
            ["code_module", "code_presentation"]
        )
    )

    # Student assessment -> Assessment
    fk_results.append(
        check_foreign_key(
            "studentAssessment -> assessments",
            student_assessment,
            ["id_assessment"],
            assessments,
            ["id_assessment"]
        )
    )

    # Student assessment -> Student information
    fk_results.append(
        check_foreign_key(
            "studentAssessment -> studentInfo",
            student_assessment,
            ["id_student"],
            student_info,
            ["id_student"]
        )
    )

    # --------------------------------------------------------
    # 5. LARGE STUDENT VLE FOREIGN KEY ANALYSIS
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("5. STUDENT VLE RELATIONSHIP ANALYSIS")
    print("=" * 75)

    # Build lookup tables.
    # Student ID alone is insufficient: a student can appear
    # in multiple module presentations.

    student_lookup = student_info[
        ["code_module", "code_presentation", "id_student"]
    ].drop_duplicates()

    vle_lookup = vle[
        ["code_module", "code_presentation", "id_site"]
    ].drop_duplicates()

    total_vle_rows = 0

    unmatched_student_rows = 0
    unmatched_site_rows = 0

    unmatched_student_keys = set()
    unmatched_site_keys = set()

    student_vle_path = os.path.join(
        BASE_DIR, "studentVle.csv"
    )

    for chunk_number, chunk in enumerate(
        pd.read_csv(
            student_vle_path,
            usecols=student_vle_columns,
            chunksize=CHUNK_SIZE,
            na_values=["?"]
        ),
        start=1
    ):

        total_vle_rows += len(chunk)

        # Check student-module-presentation relationship.
        student_check = chunk.merge(
            student_lookup,
            on=[
                "code_module",
                "code_presentation",
                "id_student"
            ],
            how="left",
            indicator=True
        )

        unmatched_student = student_check[
            student_check["_merge"] == "left_only"
        ]

        unmatched_student_rows += len(unmatched_student)

        if not unmatched_student.empty:
            unmatched_student_keys.update(
                map(
                    tuple,
                    unmatched_student[
                        [
                            "code_module",
                            "code_presentation",
                            "id_student"
                        ]
                    ].drop_duplicates().values
                )
            )

        # Check site-module-presentation relationship.
        site_check = chunk.merge(
            vle_lookup,
            on=[
                "code_module",
                "code_presentation",
                "id_site"
            ],
            how="left",
            indicator=True
        )

        unmatched_site = site_check[
            site_check["_merge"] == "left_only"
        ]

        unmatched_site_rows += len(unmatched_site)

        if not unmatched_site.empty:
            unmatched_site_keys.update(
                map(
                    tuple,
                    unmatched_site[
                        [
                            "code_module",
                            "code_presentation",
                            "id_site"
                        ]
                    ].drop_duplicates().values
                )
            )

        if chunk_number % 20 == 0:
            print(
                f"Processed {total_vle_rows:,} "
                "studentVle records..."
            )

    student_match = (
        total_vle_rows - unmatched_student_rows
    )

    site_match = total_vle_rows - unmatched_site_rows

    print("\nTotal studentVle records:", f"{total_vle_rows:,}")

    print("\nStudent reference validation:")
    print("Matched rows:", f"{student_match:,}")
    print("Unmatched rows:", f"{unmatched_student_rows:,}")
    print("Distinct unmatched student keys:",
          f"{len(unmatched_student_keys):,}")

    print("\nVLE site reference validation:")
    print("Matched rows:", f"{site_match:,}")
    print("Unmatched rows:", f"{unmatched_site_rows:,}")
    print("Distinct unmatched site keys:",
          f"{len(unmatched_site_keys):,}")

    fk_results.append({
        "relationship": "studentVle -> studentInfo",
        "source_key": "code_module, code_presentation, id_student",
        "target_key": "code_module, code_presentation, id_student",
        "unique_source_keys": "Not calculated",
        "matched_keys": student_match,
        "unmatched_keys": unmatched_student_rows,
        "match_percentage": round(
            student_match / total_vle_rows * 100, 2
        ),
        "status": (
            "PASS" if unmatched_student_rows == 0
            else "UNMATCHED RECORDS"
        )
    })

    fk_results.append({
        "relationship": "studentVle -> vle",
        "source_key": "code_module, code_presentation, id_site",
        "target_key": "code_module, code_presentation, id_site",
        "unique_source_keys": "Not calculated",
        "matched_keys": site_match,
        "unmatched_keys": unmatched_site_rows,
        "match_percentage": round(
            site_match / total_vle_rows * 100, 2
        ),
        "status": (
            "PASS" if unmatched_site_rows == 0
            else "UNMATCHED RECORDS"
        )
    })

    # --------------------------------------------------------
    # 6. SAVE RESULTS
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("6. SAVING ANALYSIS RESULTS")
    print("=" * 75)

    fk_df = pd.DataFrame(fk_results)
    duplicate_df = pd.DataFrame(duplicate_results)

    primary_df.to_csv(KEY_REPORT_PATH, index=False)
    fk_df.to_csv(FK_REPORT_PATH, index=False)
    duplicate_df.to_csv(DUPLICATE_PATH, index=False)

    print("\nPrimary key report:", KEY_REPORT_PATH)
    print("Foreign key report:", FK_REPORT_PATH)
    print("Duplicate report:", DUPLICATE_PATH)

    print("\n" + "=" * 75)
    print("7. FINAL SUMMARY")
    print("=" * 75)

    print("\nPRIMARY KEY RESULTS")
    print(primary_df.to_string(index=False))

    print("\nFOREIGN KEY RESULTS")
    print(fk_df.to_string(index=False))

    print("\nDUPLICATE RESULTS")
    print(duplicate_df.to_string(index=False))

    print("\nCompleted:", datetime.now())

    print("\n" + "=" * 75)
    print("STAGE 2 ANALYSIS COMPLETED")
    print("=" * 75)


if __name__ == "__main__":

    with open(
        REPORT_PATH,
        "w",
        encoding="utf-8"
    ) as report:

        original_stdout = sys.stdout
        sys.stdout = Tee(original_stdout, report)

        try:
            main()

        except Exception as error:
            print("\nERROR:", repr(error))
            raise

        finally:
            sys.stdout = original_stdout
