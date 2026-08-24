import pandas as pd
import requests
import math
import time
from pathlib import Path


# ============================================================
# Paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

COORDINATES_FILE = PROJECT_ROOT / "city_coordinates_verified.csv"

OUTPUT_FILE = (
    PROJECT_ROOT
    / "spatial_analysis"
    / "weather_grid_alignment.csv"
)


# ============================================================
# Open-Meteo configuration
# ============================================================

API_URL = "https://archive-api.open-meteo.com/v1/archive"

# We only need a tiny historical period for the alignment test.
# This is NOT the final weather download.
TEST_START_DATE = "2015-01-01"
TEST_END_DATE = "2015-01-02"

# One simple variable is enough to force the API to resolve
# the requested location to an actual weather grid.
HOURLY_VARIABLES = "temperature_2m"


# ============================================================
# Utility
# ============================================================

def haversine_km(lat1, lon1, lat2, lon2):
    """
    Calculate great-circle distance between two coordinates.
    Returns distance in kilometers.
    """

    R = 6371.0

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        +
        math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return R * c


# ============================================================
# Validate input
# ============================================================

if not COORDINATES_FILE.exists():
    raise FileNotFoundError(
        f"Coordinates file not found:\n{COORDINATES_FILE}"
    )


# ============================================================
# Load coordinates
# ============================================================

coordinates = pd.read_csv(COORDINATES_FILE)


required_columns = {
    "city",
    "state",
    "latitude",
    "longitude",
    "verification_status",
}

missing_columns = required_columns - set(coordinates.columns)

if missing_columns:
    raise ValueError(
        "Missing required columns:\n"
        + "\n".join(sorted(missing_columns))
    )


# ============================================================
# Validate coordinates
# ============================================================

if coordinates["latitude"].isna().any():
    raise ValueError("One or more cities have missing latitude.")

if coordinates["longitude"].isna().any():
    raise ValueError("One or more cities have missing longitude.")


# ============================================================
# Query Open-Meteo
# ============================================================

results = []


print("=" * 80)
print("OPEN-METEO WEATHER GRID ALIGNMENT TEST")
print("=" * 80)

print()
print(f"Cities to test: {len(coordinates)}")
print(f"Test period: {TEST_START_DATE} → {TEST_END_DATE}")
print()


for index, row in coordinates.iterrows():

    city = row["city"]
    state = row["state"]

    requested_latitude = float(row["latitude"])
    requested_longitude = float(row["longitude"])

    print(
        f"[{index + 1:02d}/{len(coordinates):02d}] "
        f"Testing {city}, {state}..."
    )

    params = {
        "latitude": requested_latitude,
        "longitude": requested_longitude,
        "start_date": TEST_START_DATE,
        "end_date": TEST_END_DATE,
        "hourly": HOURLY_VARIABLES,
        "timezone": "auto",
        "cell_selection": "land",
    }

    try:

        response = requests.get(
            API_URL,
            params=params,
            timeout=30,
        )

        response.raise_for_status()

        data = response.json()

        # ----------------------------------------------------
        # Actual weather location returned by Open-Meteo
        # ----------------------------------------------------

        weather_latitude = data.get("latitude")
        weather_longitude = data.get("longitude")

        elevation = data.get("elevation")
        timezone = data.get("timezone")

        # ----------------------------------------------------
        # Calculate geographic difference
        # ----------------------------------------------------

        if (
            weather_latitude is not None
            and weather_longitude is not None
        ):

            distance_km = haversine_km(
                requested_latitude,
                requested_longitude,
                weather_latitude,
                weather_longitude,
            )

        else:

            distance_km = None

        # ----------------------------------------------------
        # Check whether weather data was returned
        # ----------------------------------------------------

        hourly = data.get("hourly", {})

        timestamps = hourly.get("time", [])

        observation_count = len(timestamps)

        status = (
            "PASS"
            if observation_count > 0
            else "NO_WEATHER_DATA"
        )

        results.append(
            {
                "city": city,
                "state": state,

                "requested_latitude":
                    requested_latitude,

                "requested_longitude":
                    requested_longitude,

                "weather_latitude":
                    weather_latitude,

                "weather_longitude":
                    weather_longitude,

                "distance_km":
                    distance_km,

                "elevation_m":
                    elevation,

                "timezone":
                    timezone,

                "observation_count":
                    observation_count,

                "status":
                    status,

                "error":
                    None,
            }
        )

        print(
            f"    Weather coordinate: "
            f"{weather_latitude}, {weather_longitude}"
        )

        print(
            f"    Distance: "
            f"{distance_km:.3f} km"
            if distance_km is not None
            else
            "    Distance: unavailable"
        )

        print(
            f"    Elevation: "
            f"{elevation} m"
        )

        print(
            f"    Timezone: "
            f"{timezone}"
        )

        print(
            f"    Observations: "
            f"{observation_count}"
        )

        print(
            f"    Status: "
            f"{status}"
        )

    except Exception as exc:

        print(
            f"    ERROR: {exc}"
        )

        results.append(
            {
                "city": city,
                "state": state,

                "requested_latitude":
                    requested_latitude,

                "requested_longitude":
                    requested_longitude,

                "weather_latitude":
                    None,

                "weather_longitude":
                    None,

                "distance_km":
                    None,

                "elevation_m":
                    None,

                "timezone":
                    None,

                "observation_count":
                    0,

                "status":
                    "ERROR",

                "error":
                    str(exc),
            }
        )

    print()

    # Be polite to the API.
    time.sleep(0.5)


# ============================================================
# Create result dataframe
# ============================================================

alignment = pd.DataFrame(results)


# ============================================================
# Round numerical values
# ============================================================

if not alignment.empty:

    alignment["distance_km"] = alignment[
        "distance_km"
    ].round(3)

    alignment["requested_latitude"] = alignment[
        "requested_latitude"
    ].round(6)

    alignment["requested_longitude"] = alignment[
        "requested_longitude"
    ].round(6)

    alignment["weather_latitude"] = alignment[
        "weather_latitude"
    ].round(6)

    alignment["weather_longitude"] = alignment[
        "weather_longitude"
    ].round(6)


# ============================================================
# Save
# ============================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

alignment.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# Summary
# ============================================================

print("=" * 80)
print("SUMMARY")
print("=" * 80)

print()

print(
    "Total cities:",
    len(alignment)
)

print(
    "Successful:",
    (alignment["status"] == "PASS").sum()
)

print(
    "Failed:",
    (alignment["status"] == "ERROR").sum()
)

print(
    "No weather data:",
    (alignment["status"] == "NO_WEATHER_DATA").sum()
)

successful = alignment[
    alignment["status"] == "PASS"
]

if len(successful) > 0:

    print()

    print(
        "Maximum coordinate difference:",
        f"{successful['distance_km'].max():.3f} km"
    )

    print(
        "Mean coordinate difference:",
        f"{successful['distance_km'].mean():.3f} km"
    )

    print(
        "Minimum coordinate difference:",
        f"{successful['distance_km'].min():.3f} km"
    )

print()

print("Alignment table:")
print()

print(
    alignment[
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
    ].to_string(index=False)
)

print()

print("=" * 80)

print("Saved to:")
print(OUTPUT_FILE)