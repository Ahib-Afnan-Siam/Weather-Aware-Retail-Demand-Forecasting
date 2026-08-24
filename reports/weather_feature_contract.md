# Weather Feature Contract

## Purpose

Defines the standardized weather features used by both
historical weather data and future weather forecasts.

## Temporal Resolution

Daily

## Historical Period

2013-01-01 to 2017-08-15

## Core Features

| Feature | Unit | Source |
|---|---|---|
| temperature_mean | °C | Open-Meteo |
| temperature_min | °C | Open-Meteo |
| temperature_max | °C | Open-Meteo |
| precipitation | mm | Open-Meteo |
| humidity_mean | % | Open-Meteo |
| wind_speed_mean | km/h | Open-Meteo |
| wind_gust_max | km/h | Open-Meteo |
| weather_code | WMO code | Open-Meteo |
| sunshine_duration | seconds | Open-Meteo |

## Optional Features

| Feature | Unit |
|---|---|
| pressure_msl_mean | hPa |

## Excluded from initial model

rain_sum

Reason:
Highly correlated with precipitation.

## Derived Features

Created later during feature engineering.