import time
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime


# ============================================================
# Project paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

COORDINATES_FILE = PROJECT_ROOT / "city_coordinates_verified.csv"

OUTPUT_DIR = PROJECT_ROOT / "data" / "weather"
OUTPUT_FILE = OUTPUT_DIR / "historical_weather_daily.csv"


# ============================================================
# Historical period
# ============================================================

START_DATE = "2013-01-01"
END_DATE = "2017-08-15"


# ============================================================
# Open-Meteo configuration
# ============================================================

API_URL = "https://archive-api.open-meteo.com/v1/archive"

# Use ERA5 explicitly for temporal consistency.
MODEL = "era5"

TIMEZONE = "auto"

# Variables selected for the research.
DAILY_VARIABLES = [
    "temperature_2m_mean",
    "temperature_2m_min",
    "temperature_2m_max",
    "precipitation_sum",
    "rain_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
    "wind_gusts_10m_max",
    "pressure_msl_mean",
    "weather_code",
    "sunshine_duration",
]


# ============================================================
# Request / retry configuration
# ============================================================

MAX_RETRIES = 8

INITIAL_BACKOFF_SECONDS = 15

MAX_BACKOFF_SECONDS = 300

REQUEST_DELAY_SECONDS = 3

REQUEST_TIMEOUT_SECONDS = 120


# ============================================================
# Validate input
# ============================================================

if not COORDINATES_FILE.exists():
    raise FileNotFoundError(
        f"city_coordinates_verified.csv not found:\n"
        f"{COORDINATES_FILE}"
    )


# ============================================================
# Load verified coordinates
# ============================================================

coordinates = pd.read_csv(COORDINATES_FILE)


required_columns = [
    "city",
    "state",
    "latitude",
    "longitude",
    "verification_status",
]


missing_columns = [
    column
    for column in required_columns
    if column not in coordinates.columns
]


if missing_columns:
    raise ValueError(
        "Missing required columns in city_coordinates_verified.csv:\n"
        + "\n".join(missing_columns)
    )


# ============================================================
# Only use verified city coordinates
# ============================================================

coordinates = coordinates[
    coordinates["verification_status"].isin(
        [
            "verified",
            "verified_with_location_correction",
        ]
    )
].copy()


if len(coordinates) != 22:
    print()
    print(
        "WARNING: Expected 22 verified cities, "
        f"but found {len(coordinates)}."
    )
    print()


# ============================================================
# Prepare output directory
# ============================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# Calculate expected number of days
# ============================================================

expected_days = (
    pd.Timestamp(END_DATE)
    - pd.Timestamp(START_DATE)
).days + 1


# ============================================================
# Helper: request historical weather
# ============================================================

def request_weather(latitude, longitude):

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": TIMEZONE,
        "models": MODEL,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = requests.get(
                API_URL,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )


            # ------------------------------------------------
            # Rate limit
            # ------------------------------------------------

            if response.status_code == 429:

                if attempt == MAX_RETRIES:
                    raise RuntimeError(
                        "Open-Meteo rate limit persisted after "
                        f"{MAX_RETRIES} attempts."
                    )

                retry_after = response.headers.get(
                    "Retry-After"
                )

                if retry_after is not None:

                    try:
                        wait_seconds = float(retry_after)
                    except ValueError:
                        wait_seconds = (
                            INITIAL_BACKOFF_SECONDS
                            * (2 ** (attempt - 1))
                        )

                else:

                    wait_seconds = (
                        INITIAL_BACKOFF_SECONDS
                        * (2 ** (attempt - 1))
                    )

                wait_seconds = min(
                    wait_seconds,
                    MAX_BACKOFF_SECONDS
                )

                print(
                    f"    Rate limited (HTTP 429). "
                    f"Waiting {wait_seconds:.0f} seconds..."
                )

                time.sleep(wait_seconds)

                continue


            # ------------------------------------------------
            # Other HTTP errors
            # ------------------------------------------------

            response.raise_for_status()

            return response.json()


        except requests.exceptions.Timeout:

            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    "Open-Meteo request timed out after "
                    f"{MAX_RETRIES} attempts."
                )

            wait_seconds = min(
                INITIAL_BACKOFF_SECONDS
                * (2 ** (attempt - 1)),
                MAX_BACKOFF_SECONDS
            )

            print(
                f"    Request timeout. "
                f"Retrying in {wait_seconds:.0f} seconds..."
            )

            time.sleep(wait_seconds)


        except requests.exceptions.ConnectionError:

            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    "Connection failed after "
                    f"{MAX_RETRIES} attempts."
                )

            wait_seconds = min(
                INITIAL_BACKOFF_SECONDS
                * (2 ** (attempt - 1)),
                MAX_BACKOFF_SECONDS
            )

            print(
                f"    Connection error. "
                f"Retrying in {wait_seconds:.0f} seconds..."
            )

            time.sleep(wait_seconds)


    raise RuntimeError(
        "Unable to retrieve weather data."
    )


# ============================================================
# Main download
# ============================================================

print("=" * 90)
print("HISTORICAL WEATHER DOWNLOAD")
print("=" * 90)

print()

print(
    f"Cities: {len(coordinates)}"
)

print(
    f"Historical period: {START_DATE} → {END_DATE}"
)

print(
    f"Expected observations per city: {expected_days}"
)

print()

print(
    "Weather model:",
    MODEL.upper()
)

print(
    "Timezone:",
    TIMEZONE
)

print()

print("Daily variables:")

for variable in DAILY_VARIABLES:
    print(f"  - {variable}")

print()

print(
    "Rate-limit protection:"
)

print(
    f"  Maximum retries: {MAX_RETRIES}"
)

print(
    f"  Initial 429 backoff: "
    f"{INITIAL_BACKOFF_SECONDS} seconds"
)

print(
    f"  Maximum backoff: "
    f"{MAX_BACKOFF_SECONDS} seconds"
)

print(
    f"  Delay between successful requests: "
    f"{REQUEST_DELAY_SECONDS} seconds"
)

print()


# ============================================================
# Download each city
# ============================================================

all_city_data = []

failed_cities = []


for index, row in coordinates.reset_index(drop=True).iterrows():

    city = row["city"]
    state = row["state"]

    latitude = float(row["latitude"])
    longitude = float(row["longitude"])


    print(
        f"[{index + 1:02d}/{len(coordinates):02d}] "
        f"Downloading {city}, {state}..."
    )

    print(
        f"    Coordinate: "
        f"{latitude:.6f}, {longitude:.6f}"
    )


    try:

        data = request_weather(
            latitude,
            longitude
        )


        # ----------------------------------------------------
        # Validate API response
        # ----------------------------------------------------

        if "daily" not in data:

            raise ValueError(
                "API response does not contain 'daily' data."
            )


        daily = data["daily"]


        if "time" not in daily:

            raise ValueError(
                "API response does not contain daily dates."
            )


        returned_days = len(
            daily["time"]
        )


        # ----------------------------------------------------
        # Convert to DataFrame
        # ----------------------------------------------------

        city_df = pd.DataFrame(daily)


        # ----------------------------------------------------
        # Add geographic metadata
        # ----------------------------------------------------

        city_df.insert(
            0,
            "city",
            city
        )

        city_df.insert(
            1,
            "state",
            state
        )

        city_df.insert(
            2,
            "latitude",
            latitude
        )

        city_df.insert(
            3,
            "longitude",
            longitude
        )


        # ----------------------------------------------------
        # Add weather grid metadata
        # ----------------------------------------------------

        weather_latitude = data.get(
            "latitude"
        )

        weather_longitude = data.get(
            "longitude"
        )

        elevation = data.get(
            "elevation"
        )

        timezone = data.get(
            "timezone"
        )


        city_df["weather_latitude"] = (
            weather_latitude
        )

        city_df["weather_longitude"] = (
            weather_longitude
        )

        city_df["elevation_m"] = (
            elevation
        )

        city_df["timezone"] = (
            timezone
        )


        # ----------------------------------------------------
        # Date conversion
        # ----------------------------------------------------

        city_df["date"] = pd.to_datetime(
            city_df["time"]
        )

        city_df.drop(
            columns=["time"],
            inplace=True
        )


        # Put date immediately after location metadata.

        metadata_columns = [
            "city",
            "state",
            "latitude",
            "longitude",
            "weather_latitude",
            "weather_longitude",
            "elevation_m",
            "timezone",
            "date",
        ]


        remaining_columns = [
            column
            for column in city_df.columns
            if column not in metadata_columns
        ]


        city_df = city_df[
            metadata_columns
            + remaining_columns
        ]


        # ----------------------------------------------------
        # Validate date coverage
        # ----------------------------------------------------

        actual_start = city_df["date"].min()

        actual_end = city_df["date"].max()


        expected_dates = pd.date_range(
            start=START_DATE,
            end=END_DATE,
            freq="D"
        )


        actual_dates = pd.DatetimeIndex(
            city_df["date"]
        )


        missing_dates = expected_dates.difference(
            actual_dates
        )


        duplicate_dates = (
            city_df["date"]
            .duplicated()
            .sum()
        )


        # ----------------------------------------------------
        # Validate weather values
        # ----------------------------------------------------

        weather_value_columns = [
            column
            for column in DAILY_VARIABLES
            if column in city_df.columns
        ]


        missing_value_count = (
            city_df[
                weather_value_columns
            ]
            .isna()
            .sum()
            .sum()
        )


        # ----------------------------------------------------
        # Basic invalid-value checks
        # ----------------------------------------------------

        invalid_values = 0


        if "relative_humidity_2m_mean" in city_df:

            invalid_values += (
                (
                    (city_df["relative_humidity_2m_mean"] < 0)
                    |
                    (city_df["relative_humidity_2m_mean"] > 100)
                )
                .fillna(False)
                .sum()
            )


        if "precipitation_sum" in city_df:

            invalid_values += (
                (
                    city_df["precipitation_sum"] < 0
                )
                .fillna(False)
                .sum()
            )


        if "rain_sum" in city_df:

            invalid_values += (
                (
                    city_df["rain_sum"] < 0
                )
                .fillna(False)
                .sum()
            )


        if "sunshine_duration" in city_df:

            invalid_values += (
                (
                    city_df["sunshine_duration"] < 0
                )
                .fillna(False)
                .sum()
            )


        # ----------------------------------------------------
        # Store result
        # ----------------------------------------------------

        all_city_data.append(
            city_df
        )


        missing_percentage = (
            len(missing_dates)
            / expected_days
            * 100
        )


        total_values = (
            len(city_df)
            * len(weather_value_columns)
        )


        missing_value_percentage = (
            missing_value_count
            / total_values
            * 100
            if total_values > 0
            else 100
        )


        print(
            f"    Weather range: "
            f"{actual_start.date()} → "
            f"{actual_end.date()}"
        )

        print(
            f"    Observations: "
            f"{returned_days}"
        )

        print(
            f"    Missing dates: "
            f"{len(missing_dates)} "
            f"({missing_percentage:.3f}%)"
        )

        print(
            f"    Missing values: "
            f"{missing_value_percentage:.3f}%"
        )

        print(
            f"    Duplicate dates: "
            f"{duplicate_dates}"
        )

        print(
            f"    Invalid values: "
            f"{invalid_values}"
        )


        if (
            returned_days == expected_days
            and len(missing_dates) == 0
            and duplicate_dates == 0
            and invalid_values == 0
        ):

            print(
                "    Status: PASS"
            )

        else:

            print(
                "    Status: REVIEW"
            )


        print()


        # ----------------------------------------------------
        # Delay after successful request
        # ----------------------------------------------------

        time.sleep(
            REQUEST_DELAY_SECONDS
        )


    except Exception as exc:

        print(
            f"    ERROR: {exc}"
        )

        print(
            "    Status: FAILED"
        )

        print()

        failed_cities.append(
            {
                "city": city,
                "state": state,
                "latitude": latitude,
                "longitude": longitude,
                "error": str(exc),
            }
        )


# ============================================================
# Combine data
# ============================================================

if all_city_data:

    final_weather = pd.concat(
        all_city_data,
        ignore_index=True
    )


    # --------------------------------------------------------
    # Sort
    # --------------------------------------------------------

    final_weather = final_weather.sort_values(
        [
            "city",
            "state",
            "date",
        ]
    ).reset_index(
        drop=True
    )


    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    final_weather.to_csv(
        OUTPUT_FILE,
        index=False
    )


else:

    raise RuntimeError(
        "No weather data was successfully downloaded."
    )


# ============================================================
# Overall validation
# ============================================================

print("=" * 90)
print("DOWNLOAD SUMMARY")
print("=" * 90)

print()

print(
    "Cities requested:",
    len(coordinates)
)

print(
    "Cities successfully downloaded:",
    len(all_city_data)
)

print(
    "Cities failed:",
    len(failed_cities)
)

print()

print(
    "Total weather observations:",
    len(final_weather)
)

print(
    "Expected weather observations:",
    len(coordinates) * expected_days
)

print()


# ============================================================
# Per-city observation check
# ============================================================

city_counts = (
    final_weather
    .groupby(
        [
            "city",
            "state",
        ]
    )
    .size()
    .reset_index(
        name="observation_count"
    )
)


city_counts["expected_count"] = expected_days


city_counts["status"] = (
    city_counts["observation_count"]
    == city_counts["expected_count"]
).map(
    {
        True: "PASS",
        False: "REVIEW",
    }
)


print(
    city_counts.to_string(
        index=False
    )
)

print()


# ============================================================
# Failed cities
# ============================================================

if failed_cities:

    print("=" * 90)
    print("FAILED CITIES")
    print("=" * 90)

    print()

    for failure in failed_cities:

        print(
            f"{failure['city']}, "
            f"{failure['state']}: "
            f"{failure['error']}"
        )

    print()


# ============================================================
# Final status
# ============================================================

expected_total = (
    len(coordinates)
    * expected_days
)

actual_total = len(
    final_weather
)


if (
    len(failed_cities) == 0
    and actual_total == expected_total
    and city_counts["status"].eq("PASS").all()
):

    overall_status = "PASS"

else:

    overall_status = "REVIEW"


print("=" * 90)
print("OVERALL STATUS")
print("=" * 90)

print()

print(
    overall_status
)

print()

print(
    "Saved to:"
)

print(
    OUTPUT_FILE
)

print()

print("=" * 90)