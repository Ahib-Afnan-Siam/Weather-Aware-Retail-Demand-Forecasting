import pandas as pd
from pathlib import Path
import shutil

# ============================================================
# Configuration
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = PROJECT_ROOT / "city_coordinates_verified.csv"
BACKUP_FILE = PROJECT_ROOT / "city_coordinates_verified_before_libertad_update.csv"
OUTPUT_FILE = PROJECT_ROOT / "city_coordinates_verified.csv"


# ============================================================
# Load dataset
# ============================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found:\n{INPUT_FILE}"
    )

df = pd.read_csv(INPUT_FILE)


# ============================================================
# Validate expected columns
# ============================================================

required_columns = {
    "city",
    "state",
    "latitude",
    "longitude",
    "display_name",
    "verification_status",
}

missing_columns = required_columns - set(df.columns)

if missing_columns:
    raise ValueError(
        f"Missing required columns: {sorted(missing_columns)}"
    )


# ============================================================
# Create backup before modifying the file
# ============================================================

shutil.copy2(INPUT_FILE, BACKUP_FILE)

print("Backup created:")
print(BACKUP_FILE)


# ============================================================
# Add resolved geographic columns
# ============================================================

df["resolved_city"] = df["city"]
df["resolved_state"] = df["state"]

df["verification_note"] = ""


# ============================================================
# Correct Libertad
# ============================================================

libertad_mask = (
    df["city"]
    .astype(str)
    .str.strip()
    .str.lower()
    == "libertad"
)

if libertad_mask.sum() != 1:
    raise ValueError(
        f"Expected exactly one Libertad row, "
        f"but found {libertad_mask.sum()}."
    )


df.loc[libertad_mask, "resolved_city"] = "La Libertad"
df.loc[libertad_mask, "resolved_state"] = "Santa Elena"

df.loc[libertad_mask, "latitude"] = -2.233
df.loc[libertad_mask, "longitude"] = -80.91039

df.loc[
    libertad_mask,
    "verification_status"
] = "verified_with_location_correction"

df.loc[
    libertad_mask,
    "verification_note"
] = (
    "Kaggle dataset records the city as 'Libertad' and "
    "state as 'Guayas'. Geographic and Corporacion Favorita "
    "evidence indicates this store corresponds to La Libertad, "
    "Santa Elena. The Nominatim result for Libertad in Salitre "
    "was therefore rejected."
)


# ============================================================
# Add notes for the other verified locations
# ============================================================

other_mask = ~libertad_mask

df.loc[
    other_mask & df["verification_note"].eq(""),
    "verification_note"
] = (
    "City/state location provisionally verified using "
    "geographic consistency of the geocoding result."
)


# ============================================================
# Save updated dataset
# ============================================================

df.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# Validation
# ============================================================

print()
print("=" * 60)
print("Geographic mapping update completed")
print("=" * 60)

print(f"Input/output : {OUTPUT_FILE}")
print(f"Backup       : {BACKUP_FILE}")

print()
print("Number of locations:", len(df))

print()
print("Verification status:")
print(
    df["verification_status"]
    .value_counts()
)


# ============================================================
# Display Libertad
# ============================================================

print()
print("=" * 60)
print("Updated Libertad record")
print("=" * 60)

print(
    df.loc[
        libertad_mask,
        [
            "city",
            "state",
            "resolved_city",
            "resolved_state",
            "latitude",
            "longitude",
            "verification_status",
            "verification_note",
        ],
    ].to_string(index=False)
)


# ============================================================
# Final checks
# ============================================================

print()
print("=" * 60)
print("Final checks")
print("=" * 60)

print("Total locations:", len(df))

print(
    "Missing latitude:",
    df["latitude"].isna().sum()
)

print(
    "Missing longitude:",
    df["longitude"].isna().sum()
)

print(
    "Missing resolved city:",
    df["resolved_city"].isna().sum()
)

print(
    "Missing resolved state:",
    df["resolved_state"].isna().sum()
)

print()
print("Updated columns:")
print(df.columns.tolist())

print()
print("Done.")