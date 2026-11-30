# ==============================================================================
# MODULE: WEATHER SERVICE - OPEN-METEO INTEGRATION
# ==============================================================================
# Fetches real-time weather and 5-day forecast using Open-Meteo (free, no key).
# Geocoding is done via Open-Meteo Geocoding API for Indian cities/districts.
# Results are cached for 10 minutes to avoid redundant API calls.
# ==============================================================================

import time
import requests
from typing import Optional, Dict, Any

# ------------------------------------------------------------------------------
# Task 1: In-Memory Weather Response Cache (10-minute TTL)
# ------------------------------------------------------------------------------
_weather_cache: Dict[str, Dict[str, Any]] = {}
CACHE_TTL = 600


# ------------------------------------------------------------------------------
# Task 2: Geocoding - Resolve City/District Name to Latitude & Longitude
# ------------------------------------------------------------------------------
def _geocode(city: str, state: Optional[str] = None):
    """Queries Open-Meteo Geocoding API to get lat/lon for a given place name."""
    query = f"{city}, {state}, India" if state else f"{city}, India"
    url = "https://geocoding-api.open-meteo.com/v1/search"
    try:
        resp = requests.get(url, params={"name": query, "count": 1, "language": "en", "format": "json"}, timeout=5)
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            if results:
                loc = results[0]
                return loc["latitude"], loc["longitude"], loc.get("name", city)
    except Exception:
        pass

    # Retry with just city name if state+city failed
    try:
        resp = requests.get(url, params={"name": f"{city}, India", "count": 1, "language": "en", "format": "json"}, timeout=5)
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            if results:
                loc = results[0]
                return loc["latitude"], loc["longitude"], loc.get("name", city)
    except Exception:
        pass

    return None, None, city


# ------------------------------------------------------------------------------
# Task 3: WMO Weather Code to Description Mapping
# ------------------------------------------------------------------------------
_WMO_DESCRIPTIONS = {
    0: "Clear Sky", 1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy Fog",
    51: "Light Drizzle", 53: "Moderate Drizzle", 55: "Dense Drizzle",
    61: "Slight Rain", 63: "Moderate Rain", 65: "Heavy Rain",
    71: "Slight Snowfall", 73: "Moderate Snowfall", 75: "Heavy Snowfall",
    77: "Snow Grains",
    80: "Slight Showers", 81: "Moderate Showers", 82: "Violent Showers",
    85: "Slight Snow Showers", 86: "Heavy Snow Showers",
    95: "Thunderstorm", 96: "Thunderstorm with Hail", 99: "Thunderstorm with Heavy Hail"
}

def _wmo_to_desc(code: int) -> str:
    return _WMO_DESCRIPTIONS.get(code, f"Weather Code {code}")

def _wmo_to_icon(code: int) -> str:
    """Maps WMO code to a simple icon identifier matching the weather template."""
    if code == 0:
        return "01d"
    if code in (1, 2):
        return "02d"
    if code == 3:
        return "04d"
    if code in (45, 48):
        return "50d"
    if code in (51, 53, 55):
        return "09d"
    if code in (61, 63, 65, 80, 81, 82):
        return "10d"
    if code in (71, 73, 75, 77, 85, 86):
        return "13d"
    if code in (95, 96, 99):
        return "11d"
    return "03d"


# ------------------------------------------------------------------------------
# Task 4: Weather Retrieval Pipeline - Current + 5-Day Forecast
# ------------------------------------------------------------------------------
def get_weather_data(city_or_district: str, state: Optional[str] = None) -> Dict[str, Any]:
    """Fetches real-time temperature, humidity, wind, and 5-day forecast via Open-Meteo."""
    if not city_or_district:
        return {"error": "Please provide a valid city or district name."}

    cache_key = f"{city_or_district.strip().lower()}_{(state or '').strip().lower()}"
    now = time.time()

    # Return cached result if still fresh
    if cache_key in _weather_cache:
        entry = _weather_cache[cache_key]
        if now - entry["timestamp"] < CACHE_TTL:
            return entry["data"]

    # Step 1: Resolve place name to coordinates
    lat, lon, resolved_name = _geocode(city_or_district, state)
    if lat is None:
        return {"error": f"Could not locate '{city_or_district}'. Please check spelling."}

    # Step 2: Fetch current weather + hourly data from Open-Meteo
    current_url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code,apparent_temperature,surface_pressure",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum,relative_humidity_2m_max",
        "hourly": "soil_moisture_0_to_1cm",
        "forecast_days": 6,
        "timezone": "Asia/Kolkata"
    }

    try:
        resp = requests.get(current_url, params=params, timeout=8)
        if resp.status_code != 200:
            return {"error": f"Weather service returned status {resp.status_code}. Try again shortly."}

        data = resp.json()
        curr = data.get("current", {})
        daily = data.get("daily", {})
        hourly = data.get("hourly", {})

        # Extract current conditions
        temp = round(curr.get("temperature_2m", 0), 1)
        feels_like = round(curr.get("apparent_temperature", temp), 1)
        humidity = int(curr.get("relative_humidity_2m", 0))
        wind_speed = round(curr.get("wind_speed_10m", 0), 1)
        weather_code = int(curr.get("weather_code", 0))
        description = _wmo_to_desc(weather_code)
        icon = _wmo_to_icon(weather_code)

        # Estimate soil moisture from hourly data (average of first 6 hours)
        soil_vals = hourly.get("soil_moisture_0_to_1cm", [])
        valid_soil = [v for v in soil_vals[:6] if v is not None]
        if valid_soil:
            soil_pct = round(min(100, max(10, (sum(valid_soil) / len(valid_soil)) * 100)), 1)
        else:
            soil_pct = round(min(100, max(10, humidity * 0.75)), 1)

        # Build 5-day forecast from daily data (skip today = index 0)
        forecast_items = []
        dates = daily.get("time", [])
        max_temps = daily.get("temperature_2m_max", [])
        min_temps = daily.get("temperature_2m_min", [])
        daily_codes = daily.get("weather_code", [])
        daily_humidity = daily.get("relative_humidity_2m_max", [])

        for i in range(1, min(6, len(dates))):
            avg_temp = round(((max_temps[i] or 0) + (min_temps[i] or 0)) / 2, 1) if i < len(max_temps) else temp
            d_code = int(daily_codes[i]) if i < len(daily_codes) and daily_codes[i] is not None else weather_code
            forecast_items.append({
                "date": dates[i],
                "temp": avg_temp,
                "humidity": int(daily_humidity[i]) if i < len(daily_humidity) and daily_humidity[i] is not None else humidity,
                "desc": _wmo_to_desc(d_code),
                "icon": _wmo_to_icon(d_code)
            })

        final_payload = {
            "city": resolved_name,
            "state": state or "",
            "lat": lat,
            "lon": lon,
            "source": "Open-Meteo",
            "current": {
                "temp": temp,
                "feels_like": feels_like,
                "humidity": humidity,
                "wind_speed": wind_speed,
                "description": description,
                "icon": icon,
                "soil_moisture_estimate": soil_pct
            },
            "forecast": forecast_items
        }

        _weather_cache[cache_key] = {"timestamp": now, "data": final_payload}
        return final_payload

    except Exception as e:
        return {"error": f"Weather service temporarily unreachable: {e}"}
