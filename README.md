# Weather Prediction MCP Server & Databricks Agent (Day 3 Homework)

This repository contains a complete, self-contained Model Context Protocol (MCP) server that exposes advanced weather-prediction tools, alongside configuration prompts to deploy an intelligent Databricks Agent Bricks assistant.

---

## 1. Architecture Overview

```mermaid
graph TD
    User([User Prompt]) --> Agent[Databricks Agent Bricks]
    Agent -->|Invokes Tool via MCP| Server[Weather MCP Server]
    Server -->|Uses| Broker[WeatherBroker Adapter]
    Broker -->|GET Requests| Meteo[Open-Meteo Geocoding & Forecast APIs]
    Broker -->|GET Requests| NOAA[NWS Weather Alerts API]
```

*   **WeatherBroker**: Handles all HTTP interactions, error formatting, coordinate geocoding, and derived packing/safety recommendation heuristics.
*   **Weather MCP Server**: Exposes these tools to the client utilizing the `FastMCP` protocol.
*   **Databricks Agent Bricks**: Serves as the natural-language interface in the Databricks Playground, invoking the MCP tools to construct final grounded responses.

---

## 2. Exposed MCP Tools

The server exposes 4 tools (exceeding the homework minimum requirement):

1.  **`get_current_weather(location)`**
    *   *Description*: Retrieves current temperature, humidity, wind speeds, and visual conditions.
    *   *Source*: Open-Meteo.
2.  **`get_forecast(location, days)`**
    *   *Description*: Retrieves daily temperature ranges and maximum precipitation probability for the next N days (1 to 7).
    *   *Source*: Open-Meteo.
3.  **`get_weather_recommendation(location, date_str)`**
    *   *Description*: Evaluates forecast parameters to provide packing suggestions (e.g. umbrella, cold-weather clothing, sunscreen).
    *   *Source*: Heuristic engine on Open-Meteo forecast data.
4.  **`get_weather_alerts(location)` (STRETCH GOAL)**
    *   *Description*: Retrieves active severe weather hazards and public safety warnings.
    *   *Source*: NOAA / National Weather Service (NWS) API. Only active for US locations.

---

## 3. Deployment & Setup Guide

### Step 1: Deploy the Weather MCP Server on Databricks
1.  Go to **Apps** in your Databricks Workspace.
2.  Click **Create App**.
3.  Set the **Source Folder** path to the `mcp_server/` subdirectory in your cloned repository.
4.  Click **Deploy**.
5.  Once the build finishes, copy the HTTPS **App URL** (e.g., `https://my-weather-mcp.cloud.databricks.com`).

### Step 2: Register the Server in Agent Bricks
1.  Go to the **Model Serving** tab on the left sidebar in Databricks.
2.  Click **Create Endpoint** or register the MCP server as an external tool.
3.  Specify the endpoint type as **External MCP Server** and paste the App URL from Step 1.

### Step 3: Initialize the Agent
1.  Navigate to the **Agent Playground** in Databricks.
2.  Select your LLM (e.g. DBRX Instruct or Llama 3).
3.  Under **Tools**, enable the Weather MCP Server tools you registered in Step 2.
4.  Copy the instructions in `agent_prompt.txt` and paste them into the **System Prompt** textbox.
5.  Click **Save and Start Chat**.

---

## 4. Grounded Interaction Examples

### Example 1: Will it rain in Chicago tomorrow?
*   **User Question**: *"Will it rain in Chicago tomorrow?"*
*   **Agent Tool Call**: `get_forecast(location="Chicago", days=2)`
*   **Server Response**:
    ```json
    {
      "location": "Chicago, United States",
      "coordinates": "41.8500, -87.6500",
      "forecast_days": 2,
      "forecasts": [
        { "date": "2026-08-10", "conditions": "Clear Sky", "temp_max": "26.5°C", "temp_min": "15.0°C", "precip_probability": "0%" },
        { "date": "2026-08-11", "conditions": "Moderate Rain", "temp_max": "22.0°C", "temp_min": "14.5°C", "precip_probability": "75%" }
      ]
    }
    ```
*   **Agent Answer**: *"Yes, it is forecast to rain tomorrow (2026-08-11) in Chicago. The forecast shows Moderate Rain with a high temperature of 22°C, a low of 14.5°C, and a 75% maximum precipitation probability. I suggest keeping an umbrella ready."*

---

### Example 2: Do I need a jacket in Seattle this Friday?
*   **User Question**: *"Should I bring a jacket to Seattle this Friday?"*
*   **Agent Tool Call**: `get_weather_recommendation(location="Seattle", date_str="2026-08-14")`
*   **Server Response**:
    ```json
    {
      "location": "Seattle, United States",
      "date": "2026-08-14",
      "conditions": "Mainly Clear",
      "temperature_range": "11.0°C to 19.5°C",
      "precip_probability": "10%",
      "umbrella_recommended": false,
      "jacket_recommended": true,
      "derived_recommendations": [
        "Bring a light jacket or sweater 🧥 (cool temperatures)."
      ]
    }
    ```
*   **Agent Answer**: *"Yes, you should bring a jacket to Seattle this Friday. Although the skies are forecast to be mainly clear with a low chance of precipitation (10%), temperatures will drop to a cool 11°C (maximum 19.5°C), making a light jacket or sweater highly recommended."*

---

### Example 3: Are there flood alerts in Boston?
*   **User Question**: *"Check if there are any active storm or flood alerts in Boston right now."*
*   **Agent Tool Call**: `get_weather_alerts(location="Boston")`
*   **Server Response**:
    ```json
    {
      "location": "Boston, United States",
      "alerts_count": 1,
      "alerts": [
        {
          "event": "Coastal Flood Advisory",
          "severity": "Minor",
          "urgency": "Expected",
          "headline": "Coastal Flood Advisory issued August 10 at 4:32AM EDT",
          "description": "Minor tidal flooding is expected in low-lying shoreline areas during tonight's high tide cycle.",
          "instruction": "Do not park vehicles in known flood-prone streets near the harbor. Avoid driving through standing water."
        }
      ]
    }
    ```
*   **Agent Answer**: *"Yes, there is currently 1 active weather alert for Boston: a Coastal Flood Advisory. Minor tidal flooding is expected during tonight's high tide cycle. Residents are advised to avoid parking in low-lying flood-prone streets near the harbor and to never drive through standing water."*
