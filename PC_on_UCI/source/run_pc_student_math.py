
import os
import time
import warnings
import pandas as pd
import numpy as np

from causallearn.search.ConstraintBased.PC import pc

# ============================================================
# UCI STUDENT PERFORMANCE - PC ALGORITHM WARM-UP
# Dataset: Mathematics (student-mat.csv)
# ============================================================

BASE_DIR = r"D:\Casual_AI\student+performance\student"
DATA_PATH = os.path.join(BASE_DIR, "student-mat.csv")

OUTPUT_DIR = os.path.join(BASE_DIR, "outputs", "pc_math")
os.makedirs(OUTPUT_DIR, exist_ok=True)

ALPHA = 0.05

# Selected variables for the initial experiment.
SELECTED_COLUMNS = [
    "school",
    "sex",
    "age",
    "address",
    "Medu",
    "Fedu",
    "studytime",
    "failures",
    "schoolsup",
    "famsup",
    "paid",
    "absences",
    "G1",
    "G2",
    "G3"
]


def log(message, report):
    print(message)
    report.write(str(message) + "\n")
    report.flush()


def prepare_data(df):
    """Encode the selected variables as discrete categorical states."""

    data = df[SELECTED_COLUMNS].copy()

    # Age: group into age bands.
    data["age"] = pd.cut(
        data["age"],
        bins=[14, 16, 18, 20, 23],
        labels=False,
        include_lowest=True
    )

    # Absences: group into interpretable bands.
    data["absences"] = pd.cut(
        data["absences"],
        bins=[-1, 0, 3, 6, 10, 100],
        labels=False,
        include_lowest=True
    )

    # Grades: group into five-point bands.
    for col in ["G1", "G2", "G3"]:
        data[col] = pd.cut(
            data[col],
            bins=[-1, 5, 10, 15, 20],
            labels=False,
            include_lowest=True
        )

    # Encode nominal categories as integer state labels.
    nominal_columns = [
        "school",
        "sex",
        "address",
        "schoolsup",
        "famsup",
        "paid"
    ]

    for col in nominal_columns:
        data[col] = data[col].astype("category").cat.codes

    # Ensure all variables are integer-coded.
    for col in data.columns:
        data[col] = data[col].astype("int64")

    return data


def endpoint_name(value):
    """Translate causal-learn graph endpoint codes."""
    endpoint_map = {
        -1: "TAIL",
        1: "ARROW",
        2: "CIRCLE",
        0: "NONE"
    }

    return endpoint_map.get(int(value), str(value))


def main():

    start_time = time.time()

    report_path = os.path.join(
        OUTPUT_DIR,
        "01_pc_experiment_report.txt"
    )

    print("=" * 70)
    print("UCI STUDENT PERFORMANCE - PC ALGORITHM")
    print("=" * 70)

    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    with open(report_path, "w", encoding="utf-8") as report:

        log("\n[1] LOADING DATASET", report)

        df = pd.read_csv(
            DATA_PATH,
            sep=";"
        )

        log(f"Original rows: {len(df)}", report)
        log(f"Original columns: {len(df.columns)}", report)

        # Check required variables.
        missing = [
            col for col in SELECTED_COLUMNS
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing required columns: {missing}"
            )

        log("\n[2] SELECTING VARIABLES", report)
        log(
            f"Selected variables: {len(SELECTED_COLUMNS)}",
            report
        )

        log(", ".join(SELECTED_COLUMNS), report)

        # ----------------------------------------------------
        # PREPROCESSING
        # ----------------------------------------------------

        log("\n[3] PREPROCESSING", report)

        processed = prepare_data(df)

        if processed.isnull().any().any():
            raise ValueError(
                "Missing values remain after preprocessing."
            )

        if not np.isfinite(processed.to_numpy()).all():
            raise ValueError(
                "Non-finite values found."
            )

        log(f"Processed shape: {processed.shape}", report)
        log("Missing values: 0", report)

        # Save the prepared data.
        processed_path = os.path.join(
            OUTPUT_DIR,
            "02_preprocessed_student_math.csv"
        )

        processed.to_csv(
            processed_path,
            index=False
        )

        log(f"Saved processed data: {processed_path}", report)

        # Save state counts for reproducibility.
        state_counts = pd.DataFrame({
            "variable": processed.columns,
            "number_of_states": [
                processed[col].nunique()
                for col in processed.columns
            ]
        })

        state_path = os.path.join(
            OUTPUT_DIR,
            "03_variable_state_counts.csv"
        )

        state_counts.to_csv(
            state_path,
            index=False
        )

        log("\nVariable state counts:", report)
        log(state_counts.to_string(index=False), report)

        # ----------------------------------------------------
        # PC ALGORITHM
        # ----------------------------------------------------

        log("\n[4] RUNNING PC ALGORITHM", report)
        log(f"Independence test: Chi-square", report)
        log(f"Alpha: {ALPHA}", report)
        log(f"Stable PC: True", report)

        data_array = processed.to_numpy(dtype=np.int64)

        cg = pc(
            data_array,
            alpha=ALPHA,
            indep_test="chisq",
            stable=True,
            uc_rule=0,
            uc_priority=0,
            show_progress=True,
            node_names=list(processed.columns)
        )

        log("\nPC algorithm completed.", report)

        # ----------------------------------------------------
        # GRAPH EXTRACTION
        # ----------------------------------------------------

        log("\n[5] EXTRACTING LEARNED GRAPH", report)

        graph_matrix = cg.G.graph

        graph_df = pd.DataFrame(
            graph_matrix,
            index=processed.columns,
            columns=processed.columns
        )

        matrix_path = os.path.join(
            OUTPUT_DIR,
            "04_pc_endpoint_matrix.csv"
        )

        graph_df.to_csv(matrix_path)

        edges = []

        for i in range(len(SELECTED_COLUMNS)):
            for j in range(i + 1, len(SELECTED_COLUMNS)):

                left = int(graph_matrix[i, j])
                right = int(graph_matrix[j, i])

                if left != 0 or right != 0:

                    edges.append({
                        "variable_1": SELECTED_COLUMNS[i],
                        "variable_2": SELECTED_COLUMNS[j],
                        "endpoint_at_variable_1": endpoint_name(left),
                        "endpoint_at_variable_2": endpoint_name(right)
                    })

        edge_df = pd.DataFrame(
            edges,
            columns=[
                "variable_1",
                "variable_2",
                "endpoint_at_variable_1",
                "endpoint_at_variable_2"
            ]
        )

        edge_path = os.path.join(
            OUTPUT_DIR,
            "05_pc_learned_edges.csv"
        )

        edge_df.to_csv(
            edge_path,
            index=False
        )

        log(f"Number of adjacencies: {len(edges)}", report)

        if len(edges):
            log("\nLearned graph edges:", report)
            log(edge_df.to_string(index=False), report)
        else:
            log("No edges were found.", report)

        log(f"Saved endpoint matrix: {matrix_path}", report)
        log(f"Saved edge list: {edge_path}", report)

        # ----------------------------------------------------
        # EXPERIMENT SUMMARY
        # ----------------------------------------------------

        log("\n[6] EXPERIMENT SUMMARY", report)

        log("Dataset: UCI Student Performance - Mathematics", report)
        log(f"Samples: {len(processed)}", report)
        log(f"Variables: {len(processed.columns)}", report)
        log("Algorithm: PC", report)
        log("Independence test: Chi-square", report)
        log(f"Significance level: {ALPHA}", report)
        log(f"Learned adjacencies: {len(edges)}", report)

        elapsed = time.time() - start_time

        log(
            f"Execution time: {elapsed:.2f} seconds",
            report
        )

        log("\nEXPERIMENT COMPLETED", report)
        log("=" * 70, report)

    print("\n" + "=" * 70)
    print("PC EXPERIMENT COMPLETED")
    print(f"Output folder: {OUTPUT_DIR}")
    print(f"Report: {report_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
