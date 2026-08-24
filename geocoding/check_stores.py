import pandas as pd

stores = pd.read_csv(r".\data\raw\stores.csv")

print("Number of stores:", stores["store_nbr"].nunique())

print("Number of unique cities:", stores["city"].nunique())

print("\nStores per city:")

print(
    stores.groupby("city")["store_nbr"]
    .count()
    .sort_values(ascending=False)
)

print("\nUnique cities:")

print(sorted(stores["city"].unique()))

print("\nStores by city and state:")

city_state = (
    stores.groupby(["city", "state"])
    .size()
    .reset_index(name="store_count")
    .sort_values("store_count", ascending=False)
)

print(city_state.to_string(index=False))