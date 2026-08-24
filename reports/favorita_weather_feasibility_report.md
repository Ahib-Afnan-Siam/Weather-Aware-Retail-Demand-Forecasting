# Favorita Weather Feasibility Report

## 1. Objective

Evaluate whether the Corporación Favorita Grocery Sales Forecasting
dataset can be combined with historical and future weather data for
weather-aware retail demand forecasting.

## 2. Favorita Store Coverage

- Total stores: 54
- Unique cities: 22
- Country: Ecuador
- Store-to-city mapping: validated

## 3. Weather Location Mapping

Weather data is mapped at the city level.

Each Favorita store is associated with its corresponding city,
and each unique city is assigned a representative latitude/longitude.

This avoids unnecessary duplication of weather data for stores
located within the same city.

## 4. Historical Weather Source

Source: Open-Meteo Historical Weather API

Historical weather/reanalysis data is used for model training.

Required sales/weather period:

- Start: 2013-01-01
- End: 2017-08-15

Historical weather coverage was verified for all 22 Favorita cities.

## 5. Historical Weather Data Quality

The project dataset:

`data/weather/historical_weather_daily.csv`

was verified for:

- date coverage
- required weather variables
- missing values
- city coverage

Required raw variables:

- temperature_2m_mean
- temperature_2m_min
- temperature_2m_max
- precipitation_sum
- relative_humidity_2m_mean
- wind_speed_10m_mean
- wind_gusts_10m_max
- pressure_msl_mean
- weather_code
- sunshine_duration

## 6. Weather Feature Contract

The historical and future weather sources will be transformed
into a common Weather Feature Contract.

Historical weather:

Historical Weather API
        ↓
Weather Feature Contract

Future weather:

Forecast API
        ↓
Weather Feature Contract

This ensures that training and inference use compatible
weather feature definitions.

## 7. Future Forecast API Verification

Source: Open-Meteo Forecast API

The forecast API was tested using two representative Favorita cities:

### Quito

Coordinates tested:

- Latitude: -0.1807
- Longitude: -78.4678

Result:

- Forecast horizon: 14 days
- Weather variables: 10
- Missing values: 0
- API request: successful

### Guayaquil

Coordinates tested:

- Latitude: -2.1894
- Longitude: -79.8891

Result:

- Forecast horizon: 14 days
- Weather variables: 10
- Missing values: 0
- API request: successful

## 8. Historical-to-Future Architecture

Training:

Historical Sales
+
Historical Weather/Reanalysis
+
Calendar/Business Features
        ↓
ML Model

Inference:

Future Dates
+
Weather Forecast
+
Calendar/Business Features
        ↓
ML Model
        ↓
Predicted Sales

## 9. Important Data Consideration

Historical weather/reanalysis represents historical atmospheric
conditions, while future weather comes from a weather forecast.

These are not identical data-generating processes.

For the initial research system, historical reanalysis will be used
for model development and future forecast data will be used for
inference.

This limitation will be acknowledged in the research.

## 10. Conclusion

The weather-data feasibility assessment indicates that the Favorita
dataset is suitable for the proposed weather-aware demand
forecasting research.

Historical weather data is available for the required period and
the future forecast API provides compatible daily weather variables.

Therefore, the project can proceed to the next phase:

**Favorita sales-data preparation and modeling dataset construction.**

## 11. Next Phase

The next phase will:

1. Obtain and inspect Favorita sales data.
2. Determine the forecasting target and granularity.
3. Clean and prepare the sales data.
4. Join sales with historical weather.
5. Add calendar, promotion, store and product features.
6. Construct the final modeling dataset.