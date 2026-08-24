import pandas as pd
import requests
import time
from pathlib import Path
from datetime import datetime


# ============================================================
# Configuration
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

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
    / "historical_weather_coverage.csv"
)


# ============================================================
# Historical period
# ============================================================

START_DATE = "2013-01-01"
END_DATE = "2017-08-15"


# ============================================================
# Open-Meteo Historical Weather API
# ============================================================

API_URL = (
    "https://archive-api.open-meteo.com/v1/archive"
)


# ============================================================
# Weather variables
# ============================================================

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

MAX_RETRIES = 6

# Normal delay after a successful request
REQUEST_DELAY_SECONDS = 3

# Initial delay after HTTP 429
INITIAL_BACKOFF_SECONDS = 15

# Maximum delay after HTTP 429
MAX_BACKOFF_SECONDS = 180

REQUEST_TIMEOUT_SECONDS = 120


# ============================================================
# User-Agent
# ============================================================

HEADERS = {
    "User-Agent": (
        "Weather-Aware-Retail-Demand-Forecasting/"
        "historical-coverage-validation"
    )
}


# ============================================================
# Validation
# ============================================================

if not COORDINATES_FILE.exists():
    raise FileNotFoundError(
        f"city_coordinates_verified.csv not found:\n"
        f"{COORDINATES_FILE}"
    )

if not GRID_ALIGNMENT_FILE.exists():
    raise FileNotFoundError(
        f"weather_grid_alignment.csv not found:\n"
        f"{GRID_ALIGNMENT_FILE}"
    )


# ============================================================
# Load city coordinates
# ============================================================

coordinates = pd.read_csv(
    COORDINATES_FILE
)


required_coordinate_columns = {
    "city",
    "state",
    "latitude",
    "longitude",
    "verification_status",
}


missing_columns = (
    required_coordinate_columns
    - set(coordinates.columns)
)

if missing_columns:
    raise ValueError(
        "Missing columns in city_coordinates_verified.csv:\n"
        + "\n".join(sorted(missing_columns))
    )


# ============================================================
# Load weather-grid alignment
# ============================================================

alignment = pd.read_csv(
    GRID_ALIGNMENT_FILE
)


required_alignment_columns = {
    "city",
    "state",
    "weather_latitude",
    "weather_longitude",
    "distance_km",
    "elevation_m",
    "status",
}


missing_alignment_columns = (
    required_alignment_columns
    - set(alignment.columns)
)

if missing_alignment_columns:
    raise ValueError(
        "Missing columns in weather_grid_alignment.csv:\n"
        + "\n".join(sorted(missing_alignment_columns))
    )


# ============================================================
# Merge city + weather-grid information
# ============================================================

cities = coordinates[
    [
        "city",
        "state",
        "latitude",
        "longitude",
        "verification_status",
    ]
].merge(
    alignment[
        [
            "city",
            "state",
            "weather_latitude",
            "weather_longitude",
            "distance_km",
            "elevation_m",
            "status",
        ]
    ],
    on=["city", "state"],
    how="left",
)


# ============================================================
# Validate city mapping
# ============================================================

if cities["weather_latitude"].isna().any():

    missing = cities[
        cities["weather_latitude"].isna()
    ][
        ["city", "state"]
    ]

    raise ValueError(
        "Some cities do not have weather-grid coordinates:\n"
        + missing.to_string(index=False)
    )


# ============================================================
# Expected date range
# ============================================================

start_dt = datetime.strptime(
    START_DATE,
    "%Y-%m-%d"
)

end_dt = datetime.strptime(
    END_DATE,
    "%Y-%m-%d"
)

expected_dates = pd.date_range(
    start=start_dt,
    end=end_dt,
    freq="D",
)

EXPECTED_DAYS = len(expected_dates)


# ============================================================
# Helper functions
# ============================================================

def percentage(part, whole):
    """
    Safely calculate a percentage.
    """

    if whole == 0:
        return 0.0

    return (
        float(part)
        / float(whole)
        * 100.0
    )


def validate_daily_values(df):
    """
    Detect obviously invalid physical/data values.

    These checks are deliberately conservative.
    They are intended to detect impossible/sentinel values,
    not legitimate Ecuadorian weather extremes.
    """

    invalid_counts = {}

    if "temperature_2m_mean" in df.columns:

        invalid_counts[
            "temperature_2m_mean"
        ] = int(
            (
                (df["temperature_2m_mean"] < -80)
                | (df["temperature_2m_mean"] > 60)
            ).sum()
        )

    if "temperature_2m_min" in df.columns:

        invalid_counts[
            "temperature_2m_min"
        ] = int(
            (
                (df["temperature_2m_min"] < -80)
                | (df["temperature_2m_min"] > 60)
            ).sum()
        )

    if "temperature_2m_max" in df.columns:

        invalid_counts[
            "temperature_2m_max"
        ] = int(
            (
                (df["temperature_2m_max"] < -80)
                | (df["temperature_2m_max"] > 60)
            ).sum()
        )

    if "precipitation_sum" in df.columns:

        invalid_counts[
            "precipitation_sum"
        ] = int(
            (
                df["precipitation_sum"] < 0
            ).sum()
        )

    if "rain_sum" in df.columns:

        invalid_counts[
            "rain_sum"
        ] = int(
            (
                df["rain_sum"] < 0
            ).sum()
        )

    if "relative_humidity_2m_mean" in df.columns:

        invalid_counts[
            "relative_humidity_2m_mean"
        ] = int(
            (
                (df["relative_humidity_2m_mean"] < 0)
                | (
                    df[
                        "relative_humidity_2m_mean"
                    ] > 100
                )
            ).sum()
        )

    if "wind_speed_10m_mean" in df.columns:

        invalid_counts[
            "wind_speed_10m_mean"
        ] = int(
            (
                df["wind_speed_10m_mean"] < 0
            ).sum()
        )

    if "wind_gusts_10m_max" in df.columns:

        invalid_counts[
            "wind_gusts_10m_max"
        ] = int(
            (
                df["wind_gusts_10m_max"] < 0
            ).sum()
        )

    if "sunshine_duration" in df.columns:

        invalid_counts[
            "sunshine_duration"
        ] = int(
            (
                df["sunshine_duration"] < 0
            ).sum()
        )

    return invalid_counts


# ============================================================
# API request with retry / rate-limit handling
# ============================================================

def request_weather(
    latitude,
    longitude,
):
    """
    Request historical weather data.

    Returns:
        {
            "status": "...",
            "data": {...} or None,
            "attempts": int,
            "last_error": str or None
        }
    """

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": ",".join(
            DAILY_VARIABLES
        ),
        "timezone": "auto",
    }


    last_error = None


    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):

        try:

            response = requests.get(
                API_URL,
                params=params,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )


            # ------------------------------------------------
            # SUCCESS
            # ------------------------------------------------

            if response.status_code == 200:

                return {
                    "status": "SUCCESS",
                    "data": response.json(),
                    "attempts": attempt,
                    "last_error": None,
                }


            # ------------------------------------------------
            # RATE LIMIT
            # ------------------------------------------------

            if response.status_code == 429:

                retry_after = (
                    response.headers.get(
                        "Retry-After"
                    )
                )


                if retry_after:

                    try:

                        wait_seconds = float(
                            retry_after
                        )

                    except ValueError:

                        wait_seconds = (
                            INITIAL_BACKOFF_SECONDS
                            * (
                                2 ** (attempt - 1)
                            )
                        )

                else:

                    wait_seconds = (
                        INITIAL_BACKOFF_SECONDS
                        * (
                            2 ** (attempt - 1)
                        )
                    )


                wait_seconds = min(
                    wait_seconds,
                    MAX_BACKOFF_SECONDS,
                )


                last_error = (
                    f"HTTP 429 Too Many Requests "
                    f"(attempt {attempt}/{MAX_RETRIES})"
                )


                print(
                    f"    Rate limited (HTTP 429). "
                    f"Waiting {wait_seconds:.0f} seconds..."
                )


                if attempt < MAX_RETRIES:

                    time.sleep(
                        wait_seconds
                    )

                    continue


                return {
                    "status": "RATE_LIMITED",
                    "data": None,
                    "attempts": attempt,
                    "last_error": last_error,
                }


            # ------------------------------------------------
            # SERVER ERRORS
            # ------------------------------------------------

            if response.status_code in {
                500,
                502,
                503,
                504,
            }:

                wait_seconds = min(
                    INITIAL_BACKOFF_SECONDS
                    * (
                        2 ** (attempt - 1)
                    ),
                    MAX_BACKOFF_SECONDS,
                )


                last_error = (
                    f"HTTP {response.status_code}"
                )


                print(
                    f"    Server error "
                    f"{response.status_code}. "
                    f"Waiting {wait_seconds:.0f} seconds..."
                )


                if attempt < MAX_RETRIES:

                    time.sleep(
                        wait_seconds
                    )

                    continue


                return {
                    "status": "SERVER_ERROR",
                    "data": None,
                    "attempts": attempt,
                    "last_error": last_error,
                }


            # ------------------------------------------------
            # OTHER HTTP ERRORS
            # ------------------------------------------------

            response.raise_for_status()


        except requests.exceptions.Timeout as exc:

            last_error = (
                f"Timeout: {exc}"
            )


            wait_seconds = min(
                INITIAL_BACKOFF_SECONDS
                * (
                    2 ** (attempt - 1)
                ),
                MAX_BACKOFF_SECONDS,
            )


            print(
                f"    Request timeout. "
                f"Waiting {wait_seconds:.0f} seconds..."
            )


            if attempt < MAX_RETRIES:

                time.sleep(
                    wait_seconds
                )

                continue


            return {
                "status": "TIMEOUT",
                "data": None,
                "attempts": attempt,
                "last_error": last_error,
            }


        except requests.exceptions.RequestException as exc:

            last_error = (
                f"{type(exc).__name__}: {exc}"
            )


            return {
                "status": "API_ERROR",
                "data": None,
                "attempts": attempt,
                "last_error": last_error,
            }


        except ValueError as exc:

            last_error = (
                f"Invalid JSON response: {exc}"
            )


            return {
                "status": "INVALID_RESPONSE",
                "data": None,
                "attempts": attempt,
                "last_error": last_error,
            }


    return {
        "status": "UNKNOWN_ERROR",
        "data": None,
        "attempts": MAX_RETRIES,
        "last_error": last_error,
    }


# ============================================================
# Load previous results
# ============================================================

existing_results = {}

if OUTPUT_FILE.exists():

    try:

        previous = pd.read_csv(
            OUTPUT_FILE
        )


        if (
            "city" in previous.columns
            and "state" in previous.columns
        ):

            for _, previous_row in previous.iterrows():

                key = (
                    previous_row["city"],
                    previous_row["state"],
                )

                existing_results[key] = (
                    previous_row.to_dict()
                )


        print(
            f"Existing progress found: "
            f"{len(existing_results)} cities"
        )

        print(
            "Previously successful cities will be skipped."
        )

        print()

    except Exception as exc:

        print(
            "WARNING: Could not load previous "
            f"progress file: {exc}"
        )

        print(
            "Starting fresh."
        )

        print()


# ============================================================
# Main test
# ============================================================

results = []


print("=" * 90)
print("OPEN-METEO HISTORICAL WEATHER COVERAGE TEST")
print("=" * 90)

print()

print(
    f"Cities to test: {len(cities)}"
)

print(
    f"Historical period: {START_DATE} → {END_DATE}"
)

print(
    f"Expected daily observations per city: {EXPECTED_DAYS}"
)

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

print(
    "Variables:"
)

for variable in DAILY_VARIABLES:

    print(
        f"  - {variable}"
    )

print()


# ============================================================
# Process cities
# ============================================================

for index, row in cities.iterrows():

    city = row["city"]
    state = row["state"]

    key = (
        city,
        state,
    )


    # --------------------------------------------------------
    # Resume previously successful cities
    # --------------------------------------------------------

    if key in existing_results:

        previous_status = str(
            existing_results[key].get(
                "coverage_status",
                ""
            )
        )


        if previous_status in {
            "PASS",
            "PASS_WITH_MINOR_MISSINGNESS",
        }:

            print(
                f"[{index + 1:02d}/{len(cities)}] "
                f"{city}, {state} → "
                f"already verified, skipping."
            )


            results.append(
                existing_results[key]
            )

            continue


    # --------------------------------------------------------
    # City information
    # --------------------------------------------------------

    latitude = row["weather_latitude"]
    longitude = row["weather_longitude"]

    distance_km = row["distance_km"]
    elevation_m = row["elevation_m"]


    print(
        f"[{index + 1:02d}/{len(cities)}] "
        f"Testing {city}, {state}..."
    )


    print(
        f"    Weather coordinate: "
        f"{latitude}, {longitude}"
    )


    # --------------------------------------------------------
    # Initialize result
    # --------------------------------------------------------

    result = {
        "city": city,
        "state": state,

        "weather_latitude": latitude,
        "weather_longitude": longitude,

        "distance_km": distance_km,
        "elevation_m": elevation_m,

        "expected_days": EXPECTED_DAYS,

        "actual_days": 0,

        "missing_dates": EXPECTED_DAYS,

        "missing_date_percentage": 100.0,

        "api_status": "NOT_TESTED",

        "api_attempts": 0,

        "weather_start": None,
        "weather_end": None,

        "total_missing_values": 0,
        "total_possible_values": 0,

        "overall_missing_percentage": 100.0,

        "invalid_value_count": 0,

        "max_variable_missing_percentage": 100.0,

        "worst_missing_variable": None,

        "coverage_status": "FAIL",

        "error_message": None,
    }


    # --------------------------------------------------------
    # Request weather
    # --------------------------------------------------------

    response = request_weather(
        latitude,
        longitude,
    )


    result["api_status"] = response[
        "status"
    ]

    result["api_attempts"] = response[
        "attempts"
    ]

    result["error_message"] = response[
        "last_error"
    ]


    # --------------------------------------------------------
    # Rate-limited
    # --------------------------------------------------------

    if response["status"] == "RATE_LIMITED":

        result["coverage_status"] = (
            "RATE_LIMITED"
        )


        print(
            "    Status: RATE_LIMITED"
        )

        print(
            "    This is NOT a weather-data failure."
        )


        results.append(result)


        # Save immediately
        pd.DataFrame(results).to_csv(
            OUTPUT_FILE,
            index=False,
        )


        print()

        continue


    # --------------------------------------------------------
    # Other API failure
    # --------------------------------------------------------

    if response["status"] != "SUCCESS":

        result["coverage_status"] = (
            "API_ERROR"
        )


        print(
            f"    API status: "
            f"{response['status']}"
        )


        if response["last_error"]:

            print(
                f"    Error: "
                f"{response['last_error']}"
            )


        results.append(result)


        pd.DataFrame(results).to_csv(
            OUTPUT_FILE,
            index=False,
        )


        print()

        continue


    # --------------------------------------------------------
    # Parse API response
    # --------------------------------------------------------

    data = response["data"]


    if "daily" not in data:

        result["api_status"] = (
            "SUCCESS_BUT_NO_DAILY_DATA"
        )

        result["coverage_status"] = (
            "DATA_ERROR"
        )

        print(
            "    No daily data returned."
        )


        results.append(result)


        pd.DataFrame(results).to_csv(
            OUTPUT_FILE,
            index=False,
        )


        print()

        continue


    daily = data["daily"]


    if "time" not in daily:

        result["api_status"] = (
            "SUCCESS_BUT_NO_TIME"
        )

        result["coverage_status"] = (
            "DATA_ERROR"
        )

        print(
            "    Daily response contains no time field."
        )


        results.append(result)


        pd.DataFrame(results).to_csv(
            OUTPUT_FILE,
            index=False,
        )


        print()

        continue


    # --------------------------------------------------------
    # Convert to DataFrame
    # --------------------------------------------------------

    weather = pd.DataFrame(
        daily
    )


    weather["time"] = pd.to_datetime(
        weather["time"]
    )


    # --------------------------------------------------------
    # Number of observations
    # --------------------------------------------------------

    actual_days = (
        weather["time"]
        .dt.normalize()
        .nunique()
    )


    result["actual_days"] = (
        actual_days
    )


    # --------------------------------------------------------
    # Actual weather date range
    # --------------------------------------------------------

    if len(weather) > 0:

        result["weather_start"] = (
            weather["time"]
            .min()
            .strftime("%Y-%m-%d")
        )

        result["weather_end"] = (
            weather["time"]
            .max()
            .strftime("%Y-%m-%d")
        )


    # --------------------------------------------------------
    # Explicit missing dates
    # --------------------------------------------------------

    returned_dates = pd.DatetimeIndex(
        weather["time"]
        .dt.normalize()
        .unique()
    )


    missing_date_index = (
        expected_dates
        .difference(returned_dates)
    )


    explicit_missing_dates = (
        len(missing_date_index)
    )


    result["missing_dates"] = (
        explicit_missing_dates
    )


    result["missing_date_percentage"] = (
        percentage(
            explicit_missing_dates,
            EXPECTED_DAYS,
        )
    )


    # --------------------------------------------------------
    # Missing weather variables
    # --------------------------------------------------------

    variable_missing_percentages = {}

    total_missing = 0
    total_possible = 0


    for variable in DAILY_VARIABLES:

        if variable not in weather.columns:

            variable_missing_percentages[
                variable
            ] = 100.0

            continue


        missing_count = int(
            weather[variable]
            .isna()
            .sum()
        )


        total_count = len(weather)


        total_missing += (
            missing_count
        )

        total_possible += (
            total_count
        )


        variable_missing_percentages[
            variable
        ] = percentage(
            missing_count,
            total_count,
        )


    result["total_missing_values"] = (
        total_missing
    )

    result["total_possible_values"] = (
        total_possible
    )


    if total_possible > 0:

        result[
            "overall_missing_percentage"
        ] = percentage(
            total_missing,
            total_possible,
        )

    else:

        result[
            "overall_missing_percentage"
        ] = 100.0


    # --------------------------------------------------------
    # Worst variable
    # --------------------------------------------------------

    if variable_missing_percentages:

        worst_variable = max(
            variable_missing_percentages,
            key=variable_missing_percentages.get,
        )


        result[
            "worst_missing_variable"
        ] = worst_variable


        result[
            "max_variable_missing_percentage"
        ] = variable_missing_percentages[
            worst_variable
        ]


    # --------------------------------------------------------
    # Invalid values
    # --------------------------------------------------------

    invalid_counts = (
        validate_daily_values(
            weather
        )
    )


    result["invalid_value_count"] = sum(
        invalid_counts.values()
    )


    # --------------------------------------------------------
    # Final city assessment
    # --------------------------------------------------------

    complete_date_coverage = (
        explicit_missing_dates == 0
    )


    no_missing_values = (
        total_missing == 0
    )


    no_invalid_values = (
        result[
            "invalid_value_count"
        ] == 0
    )


    if (
        complete_date_coverage
        and no_missing_values
        and no_invalid_values
    ):

        result["coverage_status"] = (
            "PASS"
        )


    elif (
        complete_date_coverage
        and result[
            "overall_missing_percentage"
        ] <= 1.0
        and no_invalid_values
    ):

        result["coverage_status"] = (
            "PASS_WITH_MINOR_MISSINGNESS"
        )


    else:

        result["coverage_status"] = (
            "REVIEW"
        )


    # --------------------------------------------------------
    # Display result
    # --------------------------------------------------------

    print(
        f"    Weather range: "
        f"{result['weather_start']} → "
        f"{result['weather_end']}"
    )


    print(
        f"    Observations: "
        f"{result['actual_days']}"
    )


    print(
        f"    Missing dates: "
        f"{result['missing_dates']} "
        f"({result['missing_date_percentage']:.3f}%)"
    )


    print(
        f"    Missing values: "
        f"{result['overall_missing_percentage']:.3f}%"
    )


    print(
        f"    Invalid values: "
        f"{result['invalid_value_count']}"
    )


    print(
        f"    Status: "
        f"{result['coverage_status']}"
    )


    # --------------------------------------------------------
    # Add result
    # --------------------------------------------------------

    results.append(result)


    # --------------------------------------------------------
    # Save progress after EVERY city
    # --------------------------------------------------------

    pd.DataFrame(results).to_csv(
        OUTPUT_FILE,
        index=False,
    )


    # --------------------------------------------------------
    # Normal pacing delay
    # --------------------------------------------------------

    time.sleep(
        REQUEST_DELAY_SECONDS
    )


    print()


# ============================================================
# Final DataFrame
# ============================================================

results_df = pd.DataFrame(
    results
)


# ============================================================
# Ensure all cities are represented
# ============================================================

expected_city_keys = {
    (
        row["city"],
        row["state"],
    )
    for _, row in cities.iterrows()
}


result_city_keys = {
    (
        row["city"],
        row["state"],
    )
    for _, row in results_df.iterrows()
}


missing_city_keys = (
    expected_city_keys
    - result_city_keys
)


if missing_city_keys:

    print()

    print(
        "WARNING: Some cities were not processed:"
    )

    for city, state in sorted(
        missing_city_keys
    ):

        print(
            f"  - {city}, {state}"
        )


# ============================================================
# Sort results
# ============================================================

status_order = {
    "PASS": 1,
    "PASS_WITH_MINOR_MISSINGNESS": 2,
    "REVIEW": 3,
    "RATE_LIMITED": 4,
    "API_ERROR": 5,
    "SERVER_ERROR": 6,
    "TIMEOUT": 7,
    "DATA_ERROR": 8,
    "FAIL": 9,
}


results_df[
    "_status_order"
] = results_df[
    "coverage_status"
].map(
    status_order
).fillna(99)


results_df = results_df.sort_values(
    [
        "_status_order",
        "city",
    ]
)


results_df = results_df.drop(
    columns=["_status_order"]
)


# ============================================================
# Save final result
# ============================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True,
)


results_df.to_csv(
    OUTPUT_FILE,
    index=False,
)


# ============================================================
# Overall assessment
# ============================================================

print()
print("=" * 90)
print("OVERALL HISTORICAL WEATHER COVERAGE ASSESSMENT")
print("=" * 90)

print()


total_cities = len(
    results_df
)


pass_count = (
    results_df[
        "coverage_status"
    ]
    == "PASS"
).sum()


minor_pass_count = (
    results_df[
        "coverage_status"
    ]
    == "PASS_WITH_MINOR_MISSINGNESS"
).sum()


review_count = (
    results_df[
        "coverage_status"
    ]
    == "REVIEW"
).sum()


rate_limited_count = (
    results_df[
        "coverage_status"
    ]
    == "RATE_LIMITED"
).sum()


api_error_count = (
    results_df[
        "coverage_status"
    ]
    .isin(
        [
            "API_ERROR",
            "SERVER_ERROR",
            "TIMEOUT",
        ]
    )
).sum()


data_error_count = (
    results_df[
        "coverage_status"
    ]
    == "DATA_ERROR"
).sum()


print(
    "Cities tested:",
    total_cities
)


print(
    "Cities PASS:",
    pass_count
)


print(
    "Cities PASS with minor missingness:",
    minor_pass_count
)


print(
    "Cities requiring data review:",
    review_count
)


print(
    "Cities rate-limited:",
    rate_limited_count
)


print(
    "Cities with API/server errors:",
    api_error_count
)


print(
    "Cities with data errors:",
    data_error_count
)


print()


print(
    "Expected days per city:",
    EXPECTED_DAYS
)


print(
    "Total expected city-days:",
    EXPECTED_DAYS
    * total_cities
)


print(
    "Total returned city-days:",
    results_df[
        "actual_days"
    ].sum()
)


print()


print(
    "Maximum missing-date percentage:",
    f"{results_df['missing_date_percentage'].max():.3f}%"
)


print(
    "Maximum overall missing-value percentage:",
    f"{results_df['overall_missing_percentage'].max():.3f}%"
)


print(
    "Total invalid values:",
    results_df[
        "invalid_value_count"
    ].sum()
)


# ============================================================
# Overall decision
# ============================================================

actual_data_failures = (
    review_count
    + api_error_count
    + data_error_count
)


if (
    total_cities == 22
    and pass_count
    + minor_pass_count
    == 22
):

    overall_status = "PASS"


elif (
    actual_data_failures == 0
    and rate_limited_count > 0
):

    overall_status = (
        "INCOMPLETE_RATE_LIMITED"
    )


elif (
    pass_count
    + minor_pass_count
    > 0
):

    overall_status = (
        "PASS_WITH_REVIEW"
    )


else:

    overall_status = "FAIL"


print()

print(
    "OVERALL STATUS:",
    overall_status
)


# ============================================================
# Cities still needing testing
# ============================================================

unfinished = results_df[
    results_df[
        "coverage_status"
    ].isin(
        [
            "RATE_LIMITED",
            "API_ERROR",
            "SERVER_ERROR",
            "TIMEOUT",
            "DATA_ERROR",
        ]
    )
]


print()

print(
    "Cities still requiring successful verification:"
)


if len(unfinished) == 0:

    print(
        "None."
    )

else:

    print(
        unfinished[
            [
                "city",
                "state",
                "coverage_status",
                "api_status",
                "api_attempts",
                "error_message",
            ]
        ].to_string(
            index=False
        )
    )


# ============================================================
# Data-quality review
# ============================================================

review = results_df[
    results_df[
        "coverage_status"
    ].isin(
        [
            "REVIEW",
        ]
    )
]


print()

print(
    "Cities requiring weather-data quality review:"
)


if len(review) == 0:

    print(
        "None."
    )

else:

    print(
        review[
            [
                "city",
                "state",
                "actual_days",
                "missing_dates",
                "missing_date_percentage",
                "overall_missing_percentage",
                "invalid_value_count",
                "coverage_status",
            ]
        ].to_string(
            index=False
        )
    )


# ============================================================
# Final output
# ============================================================

print()

print("=" * 90)

print(
    "Saved to:"
)

print(
    OUTPUT_FILE
)

print("=" * 90)