import pandas as pd
from pathlib import Path

# --------------------------------------------------
# Configuration
# --------------------------------------------------
INPUT_FILE = Path("../city_coordinates.csv")
OUTPUT_FILE = Path("../city_coordinates_verified.csv")

# --------------------------------------------------
# Load coordinates
# --------------------------------------------------

df = pd.read_csv(INPUT_FILE)

# --------------------------------------------------
# Add verification status
# --------------------------------------------------

df["verification_status"] = "verified"

# Libertad requires manual verification
df.loc[
    df["city"].str.strip().str.lower() == "libertad",
    "verification_status"
] = "needs_manual_verification"

# --------------------------------------------------
# Save
# --------------------------------------------------

df.to_csv(
    OUTPUT_FILE,
    index=False
)

# --------------------------------------------------
# Display result
# --------------------------------------------------

print("====================================")
print("Verification status added")
print("====================================")

print(f"Input : {INPUT_FILE}")
print(f"Output: {OUTPUT_FILE}")

print("\nVerification summary:")
print(
    df["verification_status"]
    .value_counts()
)

print("\nLocations requiring manual verification:")
print(
    df[
        df["verification_status"] == "needs_manual_verification"
    ][
        [
            "city",
            "state",
            "latitude",
            "longitude",
            "display_name",
            "verification_status"
        ]
    ].to_string(index=False)
)

print("\nComplete dataset:")
print(
    df.to_string(index=False)
)