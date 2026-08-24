import requests
import pandas as pd

url = "https://api.open-meteo.com/v1/forecast"

params = {
    "latitude": -2.1894,
    "longitude": -79.8891,
    "forecast_days": 14,
    "daily": ",".join([
        "temperature_2m_mean",
        "temperature_2m_min",
        "temperature_2m_max",
        "precipitation_sum",
        "relative_humidity_2m_mean",
        "wind_speed_10m_mean",
        "wind_gusts_10m_max",
        "pressure_msl_mean",
        "weather_code",
        "sunshine_duration"
    ]),
    "timezone": "America/Guayaquil"
}

response = requests.get(url, params=params)
response.raise_for_status()

data = response.json()

weather = pd.DataFrame(data["daily"])

print("SHAPE:")
print(weather.shape)

print("\nCOLUMNS:")
print(weather.columns.tolist())

print("\nSAMPLE:")
print(weather.head())

print("\nMISSING VALUES:")
print(weather.isna().sum())

print("\nDATE RANGE:")
print(weather["time"].min(), "→", weather["time"].max())