# Weather Query MCP Server

A Model Context Protocol (MCP) server providing real-time weather data for global cities.

## Features

- Real-time weather information retrieval
- Support for Chinese and English city names
- Detailed weather data (temperature, humidity, wind speed, etc.)
- Built on wttr.in free weather API
- MCP protocol compliant

## Requirements

```bash
pip install -r requirements.txt
```

Dependencies:
- mcp
- requests

## Usage

### Running the Server

```bash
python main.py
```

### VS Code Integration

Add to `.vscode/settings.json`:

```json
{
  "languageModels.mcpServers": {
    "weather-server": {
      "command": "python",
      "args": ["main.py"],
      "cwd": "${workspaceFolder}/weather_mcp"
    }
  }
}
```

### Query Examples

```
Get weather for Beijing
What's the temperature in Shanghai?
Current weather in New York
```

## MCP Tool Interface

### get_weather

Retrieves current weather information for a specified city.

**Parameters:**
- `city` (string, required): City name in Chinese or English

**Returns:**
- City location information
- Current temperature and feels-like temperature
- Weather condition
- Humidity percentage
- Wind speed
- Data source information

## Data Source

This server uses wttr.in, a free weather service that provides accurate real-time weather data worldwide.

## Error Handling

- Network connection errors
- Invalid city names
- API timeout handling
- Response parsing errors

All errors return descriptive messages to help diagnose issues.

## Technical Implementation

- Built with Python 3.8+
- Asynchronous MCP server architecture
- RESTful API integration
- JSON data serialization
- UTF-8 encoding support for international city names
