from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT_FILE = Path("data/input.csv")
ROWS = 5_000_000


def create_dataset():
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(42)

    cities = np.array([
        "Chennai",
        "Bangalore",
        "Mumbai",
        "Delhi",
        "Hyderabad",
    ])

    statuses = np.array([
        "ACTIVE",
        "INACTIVE",
    ])

    df = pd.DataFrame({
        "id": np.arange(1, ROWS + 1),
        "city": rng.choice(cities, ROWS),
        "status": rng.choice(
            statuses,
            ROWS,
            p=[0.7, 0.3],
        ),
        "amount": rng.uniform(
            10,
            1000,
            ROWS,
        ).round(2),
    })

    df.to_csv(
        OUTPUT_FILE,
        index=False,
    )

    print(f"Created: {OUTPUT_FILE}")
    print(f"Rows: {len(df):,}")
    print(f"Size: {OUTPUT_FILE.stat().st_size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    create_dataset()