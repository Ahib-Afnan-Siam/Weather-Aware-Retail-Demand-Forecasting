import pandas as pd
from pathlib import Path


# ============================================================
# Paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

STORES_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "stores.csv"
)

COORDINATES_FILE = (
    PROJECT_ROOT
    / "city_coordinates_verified.csv"
)

GRID_ALIGNMENT_FILE = (
    PROJECT_ROOT
    / "spatial_analysis"
    / "weather_grid_alignment.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "spatial_analysis"
    / "spatial_representativeness_assessment.csv"
)


# ============================================================
# Validation
# ============================================================

required_files = {
    "stores.csv": STORES_FILE,
    "city_coordinates_verified.csv": COORDINATES_FILE,
    "weather_grid_alignment.csv": GRID_ALIGNMENT_FILE,
}

for name, path in required_files.items():

    if not path.exists():
        raise FileNotFoundError(
            f"{name} not found:\n{path}"
        )


# ============================================================
# Load data
# ============================================================

stores = pd.read_csv(STORES_FILE)

coordinates = pd.read_csv(
    COORDINATES_FILE
)

alignment = pd.read_csv(
    GRID_ALIGNMENT_FILE
)


# ============================================================
# Validate required columns
# ============================================================

required_store_columns = {
    "city",
    "state",
    "store_nbr",
}

required_coordinate_columns = {
    "city",
    "state",
    "latitude",
    "longitude",
    "verification_status",
}

required_alignment_columns = {
    "city",
    "state",
    "requested_latitude",
    "requested_longitude",
    "weather_latitude",
    "weather_longitude",
    "distance_km",
    "elevation_m",
    "timezone",
    "observation_count",
    "status",
}

missing_store_columns = (
    required_store_columns
    - set(stores.columns)
)

missing_coordinate_columns = (
    required_coordinate_columns
    - set(coordinates.columns)
)

missing_alignment_columns = (
    required_alignment_columns
    - set(alignment.columns)
)

if missing_store_columns:
    raise ValueError(
        "Missing columns in stores.csv:\n"
        + "\n".join(sorted(missing_store_columns))
    )

if missing_coordinate_columns:
    raise ValueError(
        "Missing columns in city_coordinates_verified.csv:\n"
        + "\n".join(sorted(missing_coordinate_columns))
    )

if missing_alignment_columns:
    raise ValueError(
        "Missing columns in weather_grid_alignment.csv:\n"
        + "\n".join(sorted(missing_alignment_columns))
    )


# ============================================================
# 1. Calculate store distribution by city
# ============================================================

city_store_summary = (
    stores
    .groupby(["city", "state"])
    .agg(
        store_count=("store_nbr", "nunique"),
        store_numbers=(
            "store_nbr",
            lambda x: ",".join(
                map(
                    str,
                    sorted(
                        x.unique()
                    )
                )
            )
        ),
    )
    .reset_index()
)


# ============================================================
# 2. Select relevant coordinate information
# ============================================================

coordinate_info = coordinates[
    [
        "city",
        "state",
        "latitude",
        "longitude",
        "display_name",
        "verification_status",
        "resolved_city",
        "resolved_state",
    ]
].copy()


# ============================================================
# 3. Select weather-grid information
# ============================================================

grid_info = alignment[
    [
        "city",
        "state",
        "requested_latitude",
        "requested_longitude",
        "weather_latitude",
        "weather_longitude",
        "distance_km",
        "elevation_m",
        "timezone",
        "observation_count",
        "status",
    ]
].copy()


# ============================================================
# 4. Merge all information
# ============================================================

assessment = (
    city_store_summary
    .merge(
        coordinate_info,
        on=["city", "state"],
        how="left",
    )
    .merge(
        grid_info,
        on=["city", "state"],
        how="left",
    )
)


# ============================================================
# 5. Validate merge completeness
# ============================================================

if assessment["latitude"].isna().any():

    missing = assessment[
        assessment["latitude"].isna()
    ][
        ["city", "state"]
    ]

    raise ValueError(
        "Some cities are missing verified coordinates:\n"
        + missing.to_string(index=False)
    )


if assessment["distance_km"].isna().any():

    missing = assessment[
        assessment["distance_km"].isna()
    ][
        ["city", "state"]
    ]

    raise ValueError(
        "Some cities are missing weather-grid alignment data:\n"
        + missing.to_string(index=False)
    )


# ============================================================
# 6. Store concentration classification
# ============================================================

def classify_store_concentration(store_count):
    """
    Describes how many Favorita stores share the
    city-level weather location.

    This is descriptive, not a weather-risk measure.
    """

    if store_count == 1:
        return "single_store"

    if store_count <= 3:
        return "small_multi_store"

    if store_count <= 10:
        return "medium_multi_store"

    return "large_multi_store"


assessment["store_concentration"] = (
    assessment["store_count"]
    .apply(classify_store_concentration)
)


assessment["is_multi_store_city"] = (
    assessment["store_count"] > 1
)


# ============================================================
# 7. Grid displacement classification
# ============================================================

def classify_grid_displacement(distance_km):
    """
    Descriptive classification of the distance between
    the verified city coordinate and the Open-Meteo
    weather-grid coordinate.

    IMPORTANT:
    These are diagnostic bins, NOT claims of weather accuracy.
    """

    if distance_km < 3:
        return "low_displacement"

    if distance_km <= 5:
        return "moderate_displacement"

    return "higher_displacement"


assessment["grid_displacement_class"] = (
    assessment["distance_km"]
    .apply(classify_grid_displacement)
)


# ============================================================
# 8. Elevation classification
# ============================================================

def classify_elevation(elevation_m):
    """
    Broad descriptive elevation categories.

    These are used to identify locations where
    topographic effects may deserve additional attention.
    """

    if pd.isna(elevation_m):
        return "unknown"

    if elevation_m < 500:
        return "low_elevation"

    if elevation_m < 1500:
        return "mid_elevation"

    if elevation_m < 2500:
        return "high_elevation"

    return "very_high_elevation"


assessment["elevation_class"] = (
    assessment["elevation_m"]
    .apply(classify_elevation)
)


# ============================================================
# 9. Topographic review flag
# ============================================================

def determine_topographic_review(row):
    """
    Flags cities where elevation or grid displacement
    warrants additional methodological review.

    This is a REVIEW PRIORITY, not a statement that
    the weather data is unsuitable.
    """

    elevation = row["elevation_m"]
    distance = row["distance_km"]

    if pd.isna(elevation) or pd.isna(distance):
        return "review_required"

    # Very high elevation
    if elevation >= 2500:
        return "topographic_review"

    # Higher grid displacement
    if distance > 5:
        return "grid_displacement_review"

    # Combination of moderately high elevation
    # and moderate displacement
    if elevation >= 1500 and distance > 3:
        return "topographic_review"

    return "no_special_review"


assessment["topographic_review"] = (
    assessment.apply(
        determine_topographic_review,
        axis=1,
    )
)


# ============================================================
# 10. Overall spatial review priority
# ============================================================

def determine_review_priority(row):
    """
    Conservative screening classification.

    LOW:
        No immediate spatial concern.

    MODERATE:
        One characteristic deserves documentation/review.

    HIGH:
        Multiple characteristics indicate that the
        city-level weather representation deserves
        explicit investigation.

    IMPORTANT:
        This does NOT mean the city should be rejected.
        It identifies where we should inspect more carefully.
    """

    distance = row["distance_km"]
    elevation = row["elevation_m"]

    if pd.isna(distance) or pd.isna(elevation):
        return "HIGH"

    high_displacement = distance > 5
    very_high_elevation = elevation >= 2500

    moderate_displacement = distance > 3
    high_elevation = elevation >= 1500

    # Multiple stronger indicators
    if high_displacement and high_elevation:
        return "HIGH"

    if high_displacement and very_high_elevation:
        return "HIGH"

    # One strong indicator
    if high_displacement:
        return "MODERATE"

    if very_high_elevation:
        return "MODERATE"

    # Moderate elevation + moderate displacement
    if moderate_displacement and high_elevation:
        return "MODERATE"

    return "LOW"


assessment["spatial_review_priority"] = (
    assessment.apply(
        determine_review_priority,
        axis=1,
    )
)


# ============================================================
# 11. Generate explanation
# ============================================================

def generate_reason(row):

    reasons = []

    distance = row["distance_km"]
    elevation = row["elevation_m"]

    if distance > 5:
        reasons.append(
            "weather-grid displacement exceeds 5 km"
        )

    elif distance > 3:
        reasons.append(
            "moderate weather-grid displacement"
        )

    if elevation >= 2500:
        reasons.append(
            "very high elevation"
        )

    elif elevation >= 1500:
        reasons.append(
            "high elevation"
        )

    if row["store_count"] > 1:
        reasons.append(
            f"{row['store_count']} stores share this city-level weather location"
        )

    else:
        reasons.append(
            "single Favorita store"
        )

    if not reasons:
        return "No immediate spatial concern identified."

    return "; ".join(reasons) + "."


assessment["assessment_reason"] = (
    assessment.apply(
        generate_reason,
        axis=1,
    )
)


# ============================================================
# 12. API/data status
# ============================================================

assessment["weather_api_status"] = (
    assessment["status"]
)


assessment["weather_test_observations"] = (
    assessment["observation_count"]
)


# ============================================================
# 13. Coordinate displacement
# ============================================================

assessment["coordinate_displacement_km"] = (
    assessment["distance_km"]
)


# ============================================================
# 14. Select final columns
# ============================================================

final_columns = [
    "city",
    "state",

    "store_count",
    "store_numbers",
    "is_multi_store_city",
    "store_concentration",

    "latitude",
    "longitude",
    "verification_status",

    "weather_latitude",
    "weather_longitude",

    "coordinate_displacement_km",
    "grid_displacement_class",

    "elevation_m",
    "elevation_class",

    "timezone",

    "weather_api_status",
    "weather_test_observations",

    "topographic_review",

    "spatial_review_priority",

    "assessment_reason",
]


assessment = assessment[
    final_columns
]


# ============================================================
# 15. Sort by review priority and displacement
# ============================================================

priority_order = {
    "HIGH": 0,
    "MODERATE": 1,
    "LOW": 2,
}

assessment["_priority_order"] = (
    assessment["spatial_review_priority"]
    .map(priority_order)
)

assessment = assessment.sort_values(
    [
        "_priority_order",
        "coordinate_displacement_km",
    ],
    ascending=[
        True,
        False,
    ],
)

assessment = assessment.drop(
    columns=["_priority_order"]
)


# ============================================================
# 16. Round numerical values
# ============================================================

assessment[
    "coordinate_displacement_km"
] = assessment[
    "coordinate_displacement_km"
].round(3)

assessment[
    "elevation_m"
] = assessment[
    "elevation_m"
].round(1)

assessment[
    "latitude"
] = assessment[
    "latitude"
].round(6)

assessment[
    "longitude"
] = assessment[
    "longitude"
].round(6)

assessment[
    "weather_latitude"
] = assessment[
    "weather_latitude"
].round(6)

assessment[
    "weather_longitude"
] = assessment[
    "weather_longitude"
].round(6)


# ============================================================
# 17. Save assessment
# ============================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True,
)

assessment.to_csv(
    OUTPUT_FILE,
    index=False,
)


# ============================================================
# 18. Display complete assessment
# ============================================================

print("=" * 90)
print("SPATIAL REPRESENTATIVENESS ASSESSMENT")
print("=" * 90)

print()

print(
    assessment[
        [
            "city",
            "state",
            "store_count",
            "coordinate_displacement_km",
            "grid_displacement_class",
            "elevation_m",
            "elevation_class",
            "topographic_review",
            "spatial_review_priority",
        ]
    ].to_string(index=False)
)


# ============================================================
# 19. Summary
# ============================================================

print()
print("=" * 90)
print("SUMMARY")
print("=" * 90)

print()

print(
    "Total cities:",
    len(assessment)
)

print(
    "Total stores:",
    assessment["store_count"].sum()
)

print(
    "Multi-store cities:",
    assessment["is_multi_store_city"].sum()
)

print(
    "Single-store cities:",
    (
        ~assessment["is_multi_store_city"]
    ).sum()
)

print()

print("Spatial review priority:")
print(
    assessment[
        "spatial_review_priority"
    ]
    .value_counts()
    .reindex(
        [
            "LOW",
            "MODERATE",
            "HIGH",
        ],
        fill_value=0,
    )
    .to_string()
)

print()

print("Grid displacement:")
print(
    "Mean:",
    f"{assessment['coordinate_displacement_km'].mean():.3f} km"
)

print(
    "Median:",
    f"{assessment['coordinate_displacement_km'].median():.3f} km"
)

print(
    "Maximum:",
    f"{assessment['coordinate_displacement_km'].max():.3f} km"
)

print(
    "Minimum:",
    f"{assessment['coordinate_displacement_km'].min():.3f} km"
)

print()

print("Elevation:")
print(
    "Minimum:",
    f"{assessment['elevation_m'].min():.1f} m"
)

print(
    "Maximum:",
    f"{assessment['elevation_m'].max():.1f} m"
)

print(
    "Mean:",
    f"{assessment['elevation_m'].mean():.1f} m"
)

print()

print("Cities requiring additional review:")

review_cities = assessment[
    assessment[
        "spatial_review_priority"
    ].isin(
        [
            "MODERATE",
            "HIGH",
        ]
    )
]

if len(review_cities) > 0:

    print(
        review_cities[
            [
                "city",
                "state",
                "coordinate_displacement_km",
                "elevation_m",
                "spatial_review_priority",
                "assessment_reason",
            ]
        ].to_string(index=False)
    )

else:

    print("None.")

print()

print("=" * 90)

print("Saved to:")
print(OUTPUT_FILE)

print("=" * 90)