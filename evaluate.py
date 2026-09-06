import time

import pandas as pd

from program import run


INPUT_FILE = "data/input.csv"


def reference_result(input_path):
    df = pd.read_csv(input_path)

    df = df[df["status"] == "ACTIVE"]

    result = (
        df.groupby("city")["amount"]
        .sum()
        .reset_index()
    )

    return result.sort_values("city").reset_index(drop=True)


def evaluate():

    expected = reference_result(INPUT_FILE)

    start = time.perf_counter()

    actual = run(INPUT_FILE)

    elapsed = time.perf_counter() - start

    actual = actual.sort_values("city").reset_index(drop=True)

    correct = (
        list(actual.columns) == list(expected.columns)
        and len(actual) == len(expected)
        and actual.equals(expected)
    )

    return {
        "runtime": elapsed,
        "correct": correct,
        "rows": len(actual),
    }


if __name__ == "__main__":

    result = evaluate()

    print(f"Runtime : {result['runtime']:.4f} seconds")
    print(f"Correct : {result['correct']}")
    print(f"Rows    : {result['rows']}")