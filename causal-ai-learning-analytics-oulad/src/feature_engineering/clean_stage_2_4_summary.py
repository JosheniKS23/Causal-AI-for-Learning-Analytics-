
import os
import pandas as pd

BASE_DIR = r"D:\Casual_AI\open+university+learning+analytics+dataset"
OUT = os.path.join(BASE_DIR, "outputs", "stage_02_4")

path = os.path.join(OUT, "30_student_engagement_summary.csv")

df = pd.read_csv(path)

duplicate_columns = [
    c for c in df.columns if c.endswith("_engagement")
]

df.drop(columns=duplicate_columns, inplace=True)

df.to_csv(path, index=False)

print("Duplicate columns removed:")
print(duplicate_columns)

print("\nFinal shape:", df.shape)
print("Total students:", len(df))
print("Unique student-course keys:",
      df[["code_module", "code_presentation", "id_student"]]
      .drop_duplicates().shape[0])

print("\nFinal-result distribution:")
print(df["final_result"].value_counts())

print("\nCleanup completed.")
