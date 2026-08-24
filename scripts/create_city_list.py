import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

stores_path = PROJECT_ROOT / "data" / "raw" / "stores.csv"
output_path = PROJECT_ROOT / "data" / "processed" / "city_locations.csv"

stores = pd.read_csv(stores_path)

cities = (
    stores[["city", "state"]]
    .drop_duplicates()
    .sort_values(["city", "state"])
)

cities["country"] = "Ecuador"

cities["latitude"] = None
cities["longitude"] = None
cities["verification_status"] = "pending"
cities["notes"] = ""

cities.to_csv(output_path, index=False)

print(f"Created: {output_path}")
print(f"Unique city/state combinations: {len(cities)}")
print()
print(cities.to_string(index=False))