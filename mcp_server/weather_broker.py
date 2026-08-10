import os
# Fix OpenSSL FIPS self-test failure inside Databricks sandbox
os.environ.pop("OPENSSL_FORCE_FIPS_MODE", None)

import requests
import datetime

class WeatherBroker:
    """
    Adapter/Broker class for fetching weather data from Open-Meteo's free keyless APIs
    (Geocoding and Forecast) and the National Weather Service (NWS) API for alerts.
    Exposes clean Python methods returning standardized dictionaries.
    """
    def __init__(self):
        self.session = requests.Session()
        # Custom headers (required by weather.gov)
        self.session.headers.update({
            "User-Agent": "(databricks-weather-mcp, contact@dataexpert.io)"
        })

    def geocode(self, location_query):
        """
        Geocodes a location query (e.g. 'Chicago', 'Austin, TX', 'London') into coordinates.
        Returns a dict with lat, lon, resolved name, and country code.
        """
        query_clean = location_query.strip()
        
        # Check if coordinates were passed directly
        try:
            parts = query_clean.split(",")
            if len(parts) == 2:
                lat = float(parts[0].strip())
                lon = float(parts[1].strip())
                return {
                    "latitude": lat,
                    "longitude": lon,
                    "name": f"{lat:.4f}, {lon:.4f}",
                    "country": "Coords"
                }
        except Exception:
            pass

        # Call Open-Meteo Geocoding API (free, no key required)
        url = "https://geocoding-api.open-meteo.com/v1/search"
        try:
            res = self.session.get(url, params={"name": query_clean, "count": 1, "language": "en"}, timeout=10)
            res.raise_for_status()
            data = res.json()
            results = data.get("results")
            if not results:
                raise ValueError(f"Could not resolve location '{location_query}'")
            
            best_match = results[0]
            return {
                "latitude": best_match["latitude"],
                "longitude": best_match["longitude"],
                "name": best_match["name"],
                "country": best_match.get("country", "Unknown")
            }
        except Exception as e:
            raise ValueError(f"Geocoding failed for '{location_query}': {str(e)}")

    def get_current_weather(self, location_query):
        """
        Fetches current weather conditions (temp, humidity, wind, description).
        """
        loc = self.geocode(location_query)
        lat, lon = loc["latitude"], loc["longitude"]

        # Call Open-Meteo Forecast API
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
            "timezone": "auto"
        }
        try:
            res = self.session.get(url, params=params, timeout=10)
            res.raise_for_status()
            data = res.json()
            current = data.get("current", {})
            
            weather_desc = self._interpret_wmo_code(current.get("weather_code", 0))

            return {
                "location": f"{loc['name']}, {loc['country']}",
                "coordinates": f"{lat:.4f}, {lon:.4f}",
                "temperature": f"{current.get('temperature_2m')}°C",
                "feels_like": f"{current.get('apparent_temperature')}°C",
                "humidity": f"{current.get('relative_humidity_2m')}%",
                "wind_speed": f"{current.get('wind_speed_10m')} km/h",
                "precipitation": f"{current.get('precipitation')} mm",
                "conditions": weather_desc,
                "timestamp": current.get("time")
            }
        except Exception as e:
            return {"error": f"Failed to retrieve current weather for '{location_query}': {str(e)}"}

    def get_forecast(self, location_query, days=3):
        """
        Fetches multi-day forecast (high/low temps, precipitation probability, conditions).
        """
        # Clamp days limit between 1 and 7
        days = max(1, min(7, days))
        loc = self.geocode(location_query)
        lat, lon = loc["latitude"], loc["longitude"]

        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": days
        }
        try:
            res = self.session.get(url, params=params, timeout=10)
            res.raise_for_status()
            data = res.json()
            daily = data.get("daily", {})
            
            forecast_list = []
            for i in range(len(daily.get("time", []))):
                weather_desc = self._interpret_wmo_code(daily["weather_code"][i])
                forecast_list.append({
                    "date": daily["time"][i],
                    "conditions": weather_desc,
                    "temp_max": f"{daily['temperature_2m_max'][i]}°C",
                    "temp_min": f"{daily['temperature_2m_min'][i]}°C",
                    "precip_probability": f"{daily['precipitation_probability_max'][i]}%"
                })

            return {
                "location": f"{loc['name']}, {loc['country']}",
                "coordinates": f"{lat:.4f}, {lon:.4f}",
                "forecast_days": days,
                "forecasts": forecast_list
            }
        except Exception as e:
            return {"error": f"Failed to retrieve forecast for '{location_query}': {str(e)}"}

    def get_weather_recommendation(self, location_query, date_str=None):
        """
        Applies logic to suggest travel and outdoor packing recommendations
        (e.g., umbrella, heavy jacket, sunscreen) based on forecast data.
        """
        # Get 7-day forecast to find the matching date
        fore = self.get_forecast(location_query, days=7)
        if "error" in fore:
            return fore

        # If date is not provided, default to today
        if not date_str:
            date_str = datetime.date.today().isoformat()
        
        # Look for matching forecast period
        target_forecast = None
        for f in fore["forecasts"]:
            if f["date"] == date_str:
                target_forecast = f
                break

        if not target_forecast:
            # Fallback to the first available period (today)
            target_forecast = fore["forecasts"][0]
            date_str = target_forecast["date"]

        # Parse metrics for reasoning
        temp_max = float(target_forecast["temp_max"].replace("°C", ""))
        temp_min = float(target_forecast["temp_min"].replace("°C", ""))
        precip_prob = float(target_forecast["precip_probability"].replace("%", ""))
        conditions = target_forecast["conditions"].lower()

        # Recommendation reasoning logic
        recommendations = []
        umbrella_needed = False
        jacket_needed = False

        if precip_prob >= 40 or "rain" in conditions or "drizzle" in conditions or "storm" in conditions:
            umbrella_needed = True
            recommendations.append("Bring an umbrella ☔ (high probability of precipitation).")
        
        if temp_min <= 10:
            jacket_needed = True
            recommendations.append("Wear a heavy winter coat 🧥 (chilly temperatures under 10°C).")
        elif temp_min <= 18:
            jacket_needed = True
            recommendations.append("Bring a light jacket or sweater 🧥 (cool temperatures).")
        
        if temp_max >= 28:
            recommendations.append("Wear sunscreen and stay hydrated ☀️ (hot day above 28°C).")

        if not recommendations:
            recommendations.append("Clear Skies! Standard outdoor clothing is fine. 👕")

        return {
            "location": fore["location"],
            "date": date_str,
            "conditions": target_forecast["conditions"],
            "temperature_range": f"{target_forecast['temp_min']} to {target_forecast['temp_max']}",
            "precip_probability": target_forecast["precip_probability"],
            "umbrella_recommended": umbrella_needed,
            "jacket_recommended": jacket_needed,
            "derived_recommendations": recommendations
        }

    def get_weather_alerts(self, location_query):
        """
        STRETCH GOAL: Fetch active weather alerts using the NWS API.
        Only resolves for US locations.
        """
        try:
            loc = self.geocode(location_query)
        except Exception as e:
            return {"error": str(e)}

        if loc["country"] != "United States" and loc["country"] != "Coords":
            return {
                "location": f"{loc['name']}, {loc['country']}",
                "message": "NWS weather alerts are only available for locations in the United States."
            }

        lat, lon = loc["latitude"], loc["longitude"]
        url = f"https://api.weather.gov/alerts/active?point={lat:.4f},{lon:.4f}"
        try:
            res = self.session.get(url, timeout=10)
            if res.status_code != 200:
                return {
                    "location": f"{loc['name']}, {loc['country']}",
                    "alerts": [],
                    "message": "No active NWS alerts found or NWS service unavailable."
                }
            
            data = res.json()
            features = data.get("features", [])
            
            alerts = []
            for feat in features:
                props = feat.get("properties", {})
                alerts.append({
                    "id": props.get("id"),
                    "event": props.get("event"),
                    "severity": props.get("severity"),
                    "urgency": props.get("urgency"),
                    "headline": props.get("headline"),
                    "description": props.get("description"),
                    "instruction": props.get("instruction")
                })
            
            return {
                "location": f"{loc['name']}, {loc['country']}",
                "alerts_count": len(alerts),
                "alerts": alerts
            }
        except Exception as e:
            return {"error": f"Failed to retrieve NWS alerts: {str(e)}"}

    def _interpret_wmo_code(self, code):
        """
        Maps WMO weather interpretation codes to clean string descriptions.
        """
        wmo_codes = {
            0: "Clear Sky",
            1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
            45: "Fog", 48: "Depositing Rime Fog",
            51: "Light Drizzle", 53: "Moderate Drizzle", 55: "Dense Drizzle",
            56: "Light Freezing Drizzle", 57: "Dense Freezing Drizzle",
            61: "Slight Rain", 63: "Moderate Rain", 65: "Heavy Rain",
            66: "Light Freezing Rain", 67: "Heavy Freezing Rain",
            71: "Slight Snowfall", 73: "Moderate Snowfall", 75: "Heavy Snowfall",
            77: "Snow Grains",
            80: "Slight Rain Showers", 81: "Moderate Rain Showers", 82: "Violent Rain Showers",
            85: "Slight Snow Showers", 86: "Heavy Snow Showers",
            95: "Thunderstorm", 96: "Thunderstorm with Slight Hail", 99: "Thunderstorm with Heavy Hail"
        }
        return wmo_codes.get(code, f"Unknown ({code})")
