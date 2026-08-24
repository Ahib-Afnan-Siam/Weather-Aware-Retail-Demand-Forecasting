import pandas as pd
import time
from geopy.geocoders import Nominatim

# --------------------------------------------------
# Configuration
# --------------------------------------------------
INPUT_FILE = "data/raw/stores.csv"
OUTPUT_FILE = "city_coordinates.csv"

# Nominatim requires a meaningful user agent
geolocator = Nominatim(
    user_agent="weather-aware-retail-demand-research"
)

# --------------------------------------------------
# Load stores
# --------------------------------------------------

stores = pd.read_csv(INPUT_FILE)

# Get unique city/state combinations
locations = (
    stores[["city", "state"]]
    .drop_duplicates()
    .sort_values(["city", "state"])
    .reset_index(drop=True)
)

print(f"Unique city/state combinations: {len(locations)}")
print()

results = []

# --------------------------------------------------
# Geocode
# --------------------------------------------------

for _, row in locations.iterrows():

    city = row["city"]
    state = row["state"]

    query = f"{city}, {state}, Ecuador"

    print(f"Searching: {query}")

    try:
        location = geolocator.geocode(
            query,
            country_codes="ec",
            exactly_one=True,
            addressdetails=True
        )

        if location:

            results.append({
                "city": city,
                "state": state,
                "latitude": location.latitude,
                "longitude": location.longitude,
                "display_name": location.address
            })

            print(
                f"  → {location.latitude}, "
                f"{location.longitude}"
            )

        else:

            results.append({
                "city": city,
                "state": state,
                "latitude": None,
                "longitude": None,
                "display_name": None
            })

            print("  → NOT FOUND")

    except Exception as e:

        print(f"  → ERROR: {e}")

        results.append({
            "city": city,
            "state": state,
            "latitude": None,
            "longitude": None,
            "display_name": None
        })

    # Respect Nominatim usage policy
    time.sleep(1)


# --------------------------------------------------
# Save results
# --------------------------------------------------

coordinates = pd.DataFrame(results)

coordinates.to_csv(
    OUTPUT_FILE,
    index=False
)

print()
print("====================================")
print("Geocoding completed")
print("====================================")
print(f"Saved to: {OUTPUT_FILE}")

print()
print(coordinates.to_string(index=False))