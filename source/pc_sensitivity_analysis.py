
import os
import time
import pandas as pd
import numpy as np

from causallearn.search.ConstraintBased.PC import pc

# ============================================================
# PC SENSITIVITY ANALYSIS
# UCI STUDENT PERFORMANCE - MATHEMATICS
# ============================================================

BASE_DIR = r"D:\Casual_AI\student+performance\student"

INPUT_PATH = os.path.join(
    BASE_DIR,
    "outputs",
    "pc_math",
    "02_preprocessed_student_math.csv"
)

BASELINE_PATH = os.path.join(
    BASE_DIR,
    "outputs",
    "pc_math",
    "05_pc_learned_edges.csv"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "outputs",
    "pc_math",
    "sensitivity_analysis"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

ALPHAS = [0.01, 0.10]


def endpoint_name(value):
    mapping = {
        -1: "TAIL",
        1: "ARROW",
        2: "CIRCLE",
        0: "NONE"
    }
    return mapping.get(int(value), str(value))


def extract_edges(graph_matrix, columns):
    edges = []

    for i in range(len(columns)):
        for j in range(i + 1, len(columns)):
            left = int(graph_matrix[i, j])
            right = int(graph_matrix[j, i])

            if left != 0 or right != 0:
                edges.append({
                    "variable_1": columns[i],
                    "variable_2": columns[j],
                    "endpoint_at_variable_1": endpoint_name(left),
                    "endpoint_at_variable_2": endpoint_name(right)
                })

    return pd.DataFrame(
        edges,
        columns=[
            "variable_1",
            "variable_2",
            "endpoint_at_variable_1",
            "endpoint_at_variable_2"
        ]
    )


def edge_key(row):
    return tuple(sorted([
        row["variable_1"],
        row["variable_2"]
    ]))


def main():

    start = time.time()

    print("=" * 70)
    print("PC SENSITIVITY ANALYSIS")
    print("=" * 70)

    if not os.path.exists(INPUT_PATH):
        raise FileNotFoundError(
            f"Preprocessed data not found: {INPUT_PATH}"
        )

    if not os.path.exists(BASELINE_PATH):
        raise FileNotFoundError(
            f"Baseline edge file not found: {BASELINE_PATH}"
        )

    data = pd.read_csv(INPUT_PATH)

    if data.isnull().any().any():
        raise ValueError("Missing values found in preprocessed data.")

    if not all(
        pd.api.types.is_integer_dtype(data[col])
        for col in data.columns
    ):
        raise ValueError(
            "Expected integer-coded discrete variables."
        )

    columns = list(data.columns)
    array = data.to_numpy(dtype=np.int64)

    print(f"\nObservations: {len(data)}")
    print(f"Variables: {len(columns)}")
    print(f"Independence test: Chi-square")
    print(f"Stable PC: True")
    print(f"Additional alpha values: {ALPHAS}")

    # --------------------------------------------------------
    # Load original baseline alpha = 0.05
    # --------------------------------------------------------

    baseline = pd.read_csv(BASELINE_PATH)

    baseline_keys = {
        edge_key(row)
        for _, row in baseline.iterrows()
    }

    all_results = {
        0.05: baseline
    }

    # --------------------------------------------------------
    # Run sensitivity configurations
    # --------------------------------------------------------

    for alpha in ALPHAS:

        print("\n" + "-" * 60)
        print(f"Running PC with alpha = {alpha}")
        print("-" * 60)

        cg = pc(
            array,
            alpha=alpha,
            indep_test="chisq",
            stable=True,
            uc_rule=0,
            uc_priority=0,
            show_progress=True,
            node_names=columns
        )

        matrix = cg.G.graph

        edge_df = extract_edges(matrix, columns)

        alpha_label = str(alpha).replace(".", "_")

        edge_path = os.path.join(
            OUTPUT_DIR,
            f"edges_alpha_{alpha_label}.csv"
        )

        matrix_path = os.path.join(
            OUTPUT_DIR,
            f"matrix_alpha_{alpha_label}.csv"
        )

        edge_df.to_csv(edge_path, index=False)

        pd.DataFrame(
            matrix,
            index=columns,
            columns=columns
        ).to_csv(matrix_path)

        all_results[alpha] = edge_df

        print(f"Adjacencies found: {len(edge_df)}")
        print(f"Saved: {edge_path}")
        print(f"Saved: {matrix_path}")

    # --------------------------------------------------------
    # Compare edge presence across all alpha values
    # --------------------------------------------------------

    print("\n[COMPARISON] Comparing learned adjacencies...")

    all_edge_keys = set()

    for edge_df in all_results.values():
        for _, row in edge_df.iterrows():
            all_edge_keys.add(edge_key(row))

    comparison_rows = []

    for key in sorted(all_edge_keys):

        row = {
            "variable_1": key[0],
            "variable_2": key[1]
        }

        for alpha, edge_df in all_results.items():

            matching = edge_df[
                edge_df.apply(
                    lambda r: edge_key(r) == key,
                    axis=1
                )
            ]

            label = str(alpha).replace(".", "_")

            row[f"present_alpha_{label}"] = (
                not matching.empty
            )

            if not matching.empty:
                edge = matching.iloc[0]
                row[f"orientation_alpha_{label}"] = (
                    edge["endpoint_at_variable_1"]
                    + "-"
                    + edge["endpoint_at_variable_2"]
                )
            else:
                row[f"orientation_alpha_{label}"] = "ABSENT"

        row["present_in_all_three"] = all(
            row[f"present_alpha_{str(a).replace('.', '_')}"]
            for a in [0.01, 0.05, 0.10]
        )

        comparison_rows.append(row)

    comparison = pd.DataFrame(comparison_rows)

    comparison_path = os.path.join(
        OUTPUT_DIR,
        "edge_presence_comparison.csv"
    )

    comparison.to_csv(comparison_path, index=False)

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    summary_rows = []

    for alpha, edge_df in all_results.items():

        summary_rows.append({
            "alpha": alpha,
            "number_of_adjacencies": len(edge_df)
        })

    summary = pd.DataFrame(summary_rows).sort_values("alpha")

    summary_path = os.path.join(
        OUTPUT_DIR,
        "sensitivity_summary.csv"
    )

    summary.to_csv(summary_path, index=False)

    common = comparison[
        comparison["present_in_all_three"]
    ]

    print("\n" + "=" * 70)
    print("SENSITIVITY ANALYSIS SUMMARY")
    print("=" * 70)

    print(summary.to_string(index=False))

    print(
        f"\nAdjacencies present at all three alpha values: "
        f"{len(common)}"
    )

    if len(common):
        print("\nCommon adjacencies:")
        print(
            common[
                ["variable_1", "variable_2"]
            ].to_string(index=False)
        )

    print("\nSaved files:")
    print(summary_path)
    print(comparison_path)

    elapsed = time.time() - start

    print(f"\nExecution time: {elapsed:.2f} seconds")
    print("Sensitivity analysis completed.")


if __name__ == "__main__":
    main()
