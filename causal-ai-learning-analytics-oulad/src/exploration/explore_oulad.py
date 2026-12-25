
import os
import sys
import pandas as pd
from datetime import datetime

# =====================================================
# OULAD DATASET EXPLORATION - STAGE 1
# =====================================================

DATA_DIR = os.getcwd()
OUTPUT_DIR = os.path.join(DATA_DIR, "outputs")

os.makedirs(OUTPUT_DIR, exist_ok=True)

REPORT_FILE = os.path.join(
    OUTPUT_DIR, "01_oulad_exploration_report.txt"
)
SUMMARY_FILE = os.path.join(
    OUTPUT_DIR, "01_table_summary.csv"
)
SCHEMA_FILE = os.path.join(
    OUTPUT_DIR, "02_column_schema.csv"
)
MISSING_FILE = os.path.join(
    OUTPUT_DIR, "03_missing_values.csv"
)

CSV_FILES = [
    "courses.csv",
    "assessments.csv",
    "studentAssessment.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentVle.csv",
    "vle.csv"
]

CHUNK_SIZE = 100000


# Print simultaneously to terminal and report file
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


def explore_dataset():

    summary_data = []
    schema_data = []
    missing_data = []

    print("=" * 75)
    print("       OPEN UNIVERSITY LEARNING ANALYTICS DATASET")
    print("                 DATASET EXPLORATION")
    print("=" * 75)

    print("\nExploration started:", datetime.now())
    print("Dataset directory:", DATA_DIR)
    print("Output directory:", OUTPUT_DIR)

    print("\n" + "=" * 75)
    print("1. DATASET FILE VERIFICATION")
    print("=" * 75)

    for filename in CSV_FILES:

        filepath = os.path.join(DATA_DIR, filename)

        if os.path.exists(filepath):
            size_mb = os.path.getsize(filepath) / (1024 * 1024)

            print(
                f"[FOUND] {filename} | "
                f"Size: {size_mb:.2f} MB"
            )
        else:
            print(f"[MISSING] {filename}")

    print("\n" + "=" * 75)
    print("2. TABLE-WISE EXPLORATION")
    print("=" * 75)

    for filename in CSV_FILES:

        filepath = os.path.join(DATA_DIR, filename)

        if not os.path.exists(filepath):
            continue

        print("\n" + "-" * 75)
        print("TABLE:", filename)
        print("-" * 75)

        total_rows = 0
        total_missing = {}
        column_names = []
        column_types = {}

        # Read data in chunks to control memory usage
        for chunk_number, chunk in enumerate(
            pd.read_csv(
    		filepath,
    		chunksize=CHUNK_SIZE,
    		na_values=["?"]
	    )
        ):

            total_rows += len(chunk)

            if chunk_number == 0:

                column_names = list(chunk.columns)

                column_types = {
                    col: str(dtype)
                    for col, dtype in chunk.dtypes.items()
                }

                print("\nColumns:")
                for col in column_names:
                    print(f"  - {col}")

                print("\nFirst 5 records:")
                print(chunk.head(5).to_string(index=False))

            # Count missing values across all chunks
            chunk_missing = chunk.isnull().sum()

            for col, count in chunk_missing.items():
                total_missing[col] = (
                    total_missing.get(col, 0) + int(count)
                )

        total_columns = len(column_names)

        print("\nTotal rows:", f"{total_rows:,}")
        print("Total columns:", total_columns)
        print("Total cells:", f"{total_rows * total_columns:,}")

        # Table summary
        summary_data.append({
            "table_name": filename,
            "rows": total_rows,
            "columns": total_columns,
            "total_cells": total_rows * total_columns,
            "missing_values": sum(total_missing.values())
        })

        print("\nColumn data types:")

        for col, dtype in column_types.items():
            print(f"  {col}: {dtype}")

            schema_data.append({
                "table_name": filename,
                "column_name": col,
                "data_type": dtype
            })

        print("\nMissing value analysis:")

        for col in column_names:

            count = total_missing.get(col, 0)
            percentage = (
                count / total_rows * 100
                if total_rows else 0
            )

            print(
                f"  {col}: {count:,} "
                f"({percentage:.2f}%)"
            )

            missing_data.append({
                "table_name": filename,
                "column_name": col,
                "missing_count": count,
                "missing_percentage": round(percentage, 2)
            })

    # Save results as CSV files
    summary_df = pd.DataFrame(summary_data)
    schema_df = pd.DataFrame(schema_data)
    missing_df = pd.DataFrame(missing_data)

    summary_df.to_csv(SUMMARY_FILE, index=False)
    schema_df.to_csv(SCHEMA_FILE, index=False)
    missing_df.to_csv(MISSING_FILE, index=False)

    print("\n" + "=" * 75)
    print("3. OVERALL DATASET SUMMARY")
    print("=" * 75)

    print(summary_df.to_string(index=False))

    print("\nTotal records across all tables:",
          f"{summary_df['rows'].sum():,}")

    print("Total number of tables:", len(summary_df))

    print("\n" + "=" * 75)
    print("4. OUTPUT FILES GENERATED")
    print("=" * 75)

    print("1.", REPORT_FILE)
    print("2.", SUMMARY_FILE)
    print("3.", SCHEMA_FILE)
    print("4.", MISSING_FILE)

    print("\nExploration completed:", datetime.now())

    print("\n" + "=" * 75)
    print("             STAGE 1 COMPLETED SUCCESSFULLY")
    print("=" * 75)


if __name__ == "__main__":

    with open(REPORT_FILE, "w", encoding="utf-8") as report:

        original_stdout = sys.stdout
        sys.stdout = Tee(original_stdout, report)

        try:
            explore_dataset()

        except Exception as error:
            print("\nERROR OCCURRED:", str(error))
            raise

        finally:
            sys.stdout = original_stdout
