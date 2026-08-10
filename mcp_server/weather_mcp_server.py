import os
# Fix OpenSSL FIPS self-test failure inside Databricks sandbox
os.environ.pop("OPENSSL_FORCE_FIPS_MODE", None)

import json
from mcp.server.fastmcp import FastMCP
from weather_broker import WeatherBroker

# Initialize FastMCP server
mcp = FastMCP("Weather Prediction Service")

# Initialize weather adapter broker
broker = WeatherBroker()

@mcp.tool()
def get_current_weather(location: str) -> str:
    """
    Get current weather conditions for a given location.

    Args:
        location: City name, zip code, or comma-separated lat,lon coordinates.

    Returns:
        A JSON string containing the current temperature, feels-like temperature,
        humidity, wind speed, precipitation, and conditions.
    """
    print(f"MCP Tool 'get_current_weather' called with: {location}")
    try:
        res = broker.get_current_weather(location)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_forecast(location: str, days: int = 3) -> str:
    """
    Get weather forecast for a given location for the next N days.

    Args:
        location: City name, zip code, or comma-separated lat,lon coordinates.
        days: Number of days to forecast (between 1 and 7, defaults to 3).

    Returns:
        A JSON string containing the location's daily weather condition forecasts,
        maximum/minimum temperatures, and maximum precipitation probabilities.
    """
    print(f"MCP Tool 'get_forecast' called with: {location}, days: {days}")
    try:
        res = broker.get_forecast(location, days)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_weather_recommendation(location: str, date_str: str = None) -> str:
    """
    Get travel and packing recommendations for a location on a specific date based on weather criteria.

    Args:
        location: City name, zip code, or comma-separated lat,lon coordinates.
        date_str: Date string in 'YYYY-MM-DD' format. If omitted, defaults to today.

    Returns:
        A JSON string showing whether an umbrella or jacket is recommended,
        along with derived packing and travel safety recommendations.
    """
    print(f"MCP Tool 'get_weather_recommendation' called with: {location}, date: {date_str}")
    try:
        res = broker.get_weather_recommendation(location, date_str)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_weather_alerts(location: str) -> str:
    """
    Get active severe weather alerts for a location. (Only available for United States locations).

    Args:
        location: City name, zip code, or comma-separated lat,lon coordinates within the US.

    Returns:
        A JSON string containing active severe weather events, urgency, severity levels,
        and instructions for public safety.
    """
    print(f"MCP Tool 'get_weather_alerts' called with: {location}")
    try:
        res = broker.get_weather_alerts(location)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    # Start the FastMCP server (runs in SSE/stdio mode for Databricks Integration)
    mcp.run()
