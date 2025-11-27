# MCP Server Collection

Model Context Protocol (MCP) servers for AI assistants integration. This repository provides two production-ready MCP servers: weather query and Stable Diffusion image generation.

## Features

### Weather Query Server
- Location: `weather_mcp/`
- Real-time weather data retrieval for global cities
- API endpoint: `get_weather`
- Data source: wttr.in

### Stable Diffusion Server
- Location: `sd_mcp/`
- Local Stable Diffusion WebUI integration
- Text-to-image and image-to-image generation
- Model and LoRA management
- Smart prompt optimization
- API endpoints: `generate_image`, `img2img`, `list_models`, `switch_model`, etc.

## Prerequisites

- Python 3.8+
- VS Code with GitHub Copilot extension
- For SD server: Stable Diffusion WebUI running locally

## Installation

1. Clone the repository
```bash
git clone <repository-url>
cd MCP
```

2. Install dependencies for each server
```bash
cd weather_mcp
pip install -r requirements.txt

cd ../sd_mcp
pip install -r requirements.txt
```

## Configuration

### VS Code Integration

Add to your VS Code settings (`.vscode/settings.json`):

```json
{
  "languageModels.mcpServers": {
    "weather-server": {
      "command": "python",
      "args": ["main.py"],
      "cwd": "${workspaceFolder}/weather_mcp"
    },
    "sd-painter": {
      "command": "python",
      "args": ["sd_mcp_server.py"],
      "cwd": "${workspaceFolder}/sd_mcp"
    }
  }
}
```

### Stable Diffusion Configuration

Edit `sd_mcp/sd_mcp_server.py` to configure:
- `SD_API_URL`: Stable Diffusion API endpoint (default: http://127.0.0.1:7860)
- `SD_LAUNCHER_PATH`: Path to your SD launcher executable
- `OUTPUT_DIR`: Generated images output directory

## Usage

### Weather Query
```
Get current weather for Beijing
What's the temperature in London?
```

### Image Generation
```
Generate an image: beautiful landscape at sunset
Create a portrait using realistic model
```

## Project Structure

```
MCP/
├── weather_mcp/
│   ├── main.py
│   ├── requirements.txt
│   └── README.md
├── sd_mcp/
│   ├── sd_mcp_server.py
│   ├── requirements.txt
│   ├── README.md
│   ├── SD_MCP_GUIDE.md
│   └── generated_images/
└── README.md
```

## API Documentation

### Weather Server Tools
- `get_weather(city: str)`: Retrieve weather information

### SD Server Tools
- `generate_image(prompt: str, ...)`: Text-to-image generation
- `img2img(image_path: str, prompt: str, ...)`: Image-to-image transformation
- `list_models()`: List available SD models
- `switch_model(model_name: str)`: Switch active model
- `smart_generate(description: str, ...)`: AI-powered automatic generation
- And more (see SD_MCP_GUIDE.md for complete list)

## Technical Details

### Weather Server
- Built on MCP protocol
- Uses wttr.in free weather API
- Supports Chinese and English city names
- Returns structured JSON data

### SD Server
- Interfaces with Stable Diffusion WebUI API
- Supports multiple models and LoRA
- Automatic model switching
- Smart prompt translation and optimization
- Configurable generation parameters

## License

MIT

## Contributing

Contributions are welcome. Please submit pull requests or open issues for bugs and feature requests.
