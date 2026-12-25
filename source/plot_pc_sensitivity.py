
import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

RESULT_DIR = os.path.join(
    BASE_DIR,
    "outputs",
    "pc_math",
    "sensitivity_analysis"
)

SUMMARY_FILE = os.path.join(
    RESULT_DIR, "sensitivity_summary.csv"
)

COMPARISON_FILE = os.path.join(
    RESULT_DIR, "edge_presence_comparison.csv"
)

# Create output folder
PLOT_DIR = os.path.join(RESULT_DIR, "graphs")
os.makedirs(PLOT_DIR, exist_ok=True)

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

summary = pd.read_csv(SUMMARY_FILE)
comparison = pd.read_csv(COMPARISON_FILE)

# Ensure alpha values are sorted
summary = summary.sort_values("alpha")

alpha_columns = [
    "present_alpha_0_01",
    "present_alpha_0_05",
    "present_alpha_0_1"
]

alpha_labels = ["0.01", "0.05", "0.10"]

# --------------------------------------------------
# GRAPH 1: NUMBER OF ADJACENCIES
# --------------------------------------------------

plt.figure(figsize=(8, 5))

bars = plt.bar(
    summary["alpha"].astype(str),
    summary["number_of_adjacencies"]
)

plt.title("PC Graph: Number of Adjacencies Across Alpha Values")
plt.xlabel("Significance Level (Alpha)")
plt.ylabel("Number of Adjacencies")
plt.ylim(0, summary["number_of_adjacencies"].max() + 3)

for bar in bars:
    height = bar.get_height()
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        height + 0.1,
        str(int(height)),
        ha="center",
        va="bottom"
    )

plt.grid(axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()

plt.savefig(
    os.path.join(PLOT_DIR, "01_adjacency_count.png"),
    dpi=300
)
plt.show()

# --------------------------------------------------
# GRAPH 2: EDGE PRESENCE HEATMAP
# --------------------------------------------------

edge_labels = (
    comparison["variable_1"].astype(str)
    + " — "
    + comparison["variable_2"].astype(str)
)

heatmap_data = comparison[alpha_columns].astype(int).values

fig, ax = plt.subplots(figsize=(9, 7))

im = ax.imshow(
    heatmap_data,
    aspect="auto",
    vmin=0,
    vmax=1
)

ax.set_xticks(range(3))
ax.set_xticklabels(alpha_labels)

ax.set_yticks(range(len(edge_labels)))
ax.set_yticklabels(edge_labels)

ax.set_xlabel("Alpha")
ax.set_ylabel("Variable Relationship")
ax.set_title("Edge Presence Across Different Alpha Values")

# Add cell labels
for i in range(heatmap_data.shape[0]):
    for j in range(heatmap_data.shape[1]):
        label = "Present" if heatmap_data[i, j] == 1 else "Absent"
        ax.text(
            j, i, label,
            ha="center",
            va="center",
            fontsize=8
        )

cbar = plt.colorbar(im, ax=ax, ticks=[0, 1])
cbar.ax.set_yticklabels(["Absent", "Present"])

plt.tight_layout()

plt.savefig(
    os.path.join(PLOT_DIR, "02_edge_presence_heatmap.png"),
    dpi=300
)
plt.show()

# --------------------------------------------------
# GRAPH 3: STABLE VS SENSITIVE EDGES
# --------------------------------------------------

stable_edges = int(
    comparison["present_in_all_three"].astype(bool).sum()
)

total_edges = len(comparison)
sensitive_edges = total_edges - stable_edges

categories = ["Stable across all alpha values", "Threshold-sensitive"]
values = [stable_edges, sensitive_edges]

plt.figure(figsize=(8, 5))

bars = plt.bar(categories, values)

plt.title("Stability of PC-Learned Relationships")
plt.ylabel("Number of Relationships")
plt.ylim(0, total_edges + 2)

for bar in bars:
    height = bar.get_height()
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        height + 0.1,
        str(int(height)),
        ha="center",
        va="bottom"
    )

plt.grid(axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()

plt.savefig(
    os.path.join(PLOT_DIR, "03_stable_vs_sensitive_edges.png"),
    dpi=300
)
plt.show()

# --------------------------------------------------
# 4. PRINT SUMMARY
# --------------------------------------------------

print("\n========== PC SENSITIVITY VISUALIZATION ==========")

print("\nAdjacency counts:")
print(summary.to_string(index=False))

print("\nStable relationships:", stable_edges)
print("Threshold-sensitive relationships:", sensitive_edges)

print("\nGraphs saved in:")
print(PLOT_DIR)

print("\nVisualization completed successfully!")
