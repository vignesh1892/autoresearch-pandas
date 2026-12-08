import pandas as pd


def run(input_path):
    df = pd.read_csv(input_path, engine="pyarrow")

    df = df[df["status"] == "ACTIVE"]

    result = (
        df.groupby("city")["amount"]
        .sum()
        .reset_index()
    )

    return result