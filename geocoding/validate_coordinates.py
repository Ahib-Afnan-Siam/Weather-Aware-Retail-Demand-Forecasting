import pandas as pd

FILE = "../city_coordinates.csv"

df = pd.read_csv(FILE)

print("Number of locations:", len(df))
print()

print("Missing coordinates:")
print(
    df[
        df["latitude"].isna() |
        df["longitude"].isna()
    ][["city", "state"]]
)

print()
print("All locations:")
print(
    df[
        [
            "city",
            "state",
            "latitude",
            "longitude",
            "display_name"
        ]
    ].to_string(index=False)
)