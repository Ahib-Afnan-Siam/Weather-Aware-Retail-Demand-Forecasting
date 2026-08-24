import pandas as pd
from pathlib import Path

# ============================================================
# Paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

STORES_FILE = PROJECT_ROOT / "data" / "raw" / "stores.csv"
COORDINATES_FILE = PROJECT_ROOT / "city_coordinates_verified.csv"

OUTPUT_FILE = (
    PROJECT_ROOT
    / "spatial_analysis"
    / "multi_store_cities.csv"
)


# ============================================================
# Validate input files
# ============================================================

if not STORES_FILE.exists():
    raise FileNotFoundError(
        f"stores.csv not found:\n{STORES_FILE}"
    )

if not COORDINATES_FILE.exists():
    raise FileNotFoundError(
        f"city_coordinates_verified.csv not found:\n"
        f"{COORDINATES_FILE}"
    )


# ============================================================
# Load data
# ============================================================

stores = pd.read_csv(STORES_FILE)
coordinates = pd.read_csv(COORDINATES_FILE)


# ============================================================
# Count stores per city
# ============================================================

city_store_counts = (
    stores
    .groupby(["city", "state"])
    .agg(
        store_count=("store_nbr", "nunique"),
        store_numbers=(
            "store_nbr",
            lambda x: ",".join(
                map(str, sorted(x))
            )
        )
    )
    .reset_index()
)


# ============================================================
# Keep only cities with multiple stores
# ============================================================

multi_store = city_store_counts[
    city_store_counts["store_count"] > 1
].copy()


# ============================================================
# Add geographic coordinates
# ============================================================

multi_store = multi_store.merge(
    coordinates[
        [
            "city",
            "state",
            "latitude",
            "longitude",
            "resolved_city",
            "resolved_state",
            "verification_status",
        ]
    ],
    on=["city", "state"],
    how="left"
)


# ============================================================
# Check for missing coordinates
# ============================================================

missing_coordinates = multi_store[
    multi_store["latitude"].isna()
    | multi_store["longitude"].isna()
]

if len(missing_coordinates) > 0:

    print()
    print("WARNING: Missing coordinates:")
    print(
        missing_coordinates[
            ["city", "state"]
        ].to_string(index=False)
    )


# ============================================================
# Sort by number of stores
# ============================================================

multi_store = multi_store.sort_values(
    "store_count",
    ascending=False
)


# ============================================================
# Save
# ============================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

multi_store.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# Display
# ============================================================

print("=" * 70)
print("MULTI-STORE CITY ANALYSIS")
print("=" * 70)

print()

print(
    multi_store[
        [
            "city",
            "state",
            "store_count",
            "store_numbers",
            "latitude",
            "longitude",
            "resolved_city",
            "resolved_state",
            "verification_status",
        ]
    ].to_string(index=False)
)

print()
print("=" * 70)
print("SUMMARY")
print("=" * 70)

print(
    "Total stores:",
    stores["store_nbr"].nunique()
)

print(
    "Total cities:",
    stores["city"].nunique()
)

print(
    "Multi-store cities:",
    len(multi_store)
)

print(
    "Stores represented by multi-store cities:",
    multi_store["store_count"].sum()
)

print(
    "Single-store cities:",
    stores["city"].nunique() - len(multi_store)
)

print()
print("Saved to:")
print(OUTPUT_FILE)