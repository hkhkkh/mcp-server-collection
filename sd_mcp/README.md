# Stable Diffusion MCP Server

A comprehensive Model Context Protocol (MCP) server for Stable Diffusion image generation, providing text-to-image, image-to-image, model management, and AI-powered generation capabilities.

## Features

### Core Generation
- Text-to-image (txt2img) generation
- Image-to-image (img2img) transformation
- Prompt interrogation (reverse engineering)

### Advanced Capabilities
- Model management and switching
- LoRA model support
- Automatic SD WebUI launcher
- Smart prompt optimization
- AI-driven model selection

## Requirements

```bash
pip install -r requirements.txt
```

Dependencies:
- mcp
- requests
- Pillow

### External Requirements
- Stable Diffusion WebUI installed and running
- Local SD models and LoRA (optional)

## Configuration

Edit `sd_mcp_server.py` to configure:

```python
SD_API_URL = "http://127.0.0.1:7860"  # SD WebUI API endpoint
OUTPUT_DIR = "generated_images"       # Output directory
SD_LAUNCHER_PATH = r"path/to/launcher.exe"  # SD launcher path
```

## MCP Tools

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `generate_image` | Text-to-image generation | prompt, model, lora, dimensions |
| `img2img` | Image-to-image transformation | image_path, prompt, denoising_strength |
| `interrogate_image` | Reverse prompt generation | image_path, model |
| `list_models` | List available SD models | none |
| `list_loras` | List available LoRA models | none |
| `switch_model` | Switch active model | model_name |
| `check_sd_status` | Check SD WebUI status | none |
| `start_sd_webui` | Launch SD WebUI | none |
| `smart_generate` | AI-powered generation | description, style_preference |
| `get_current_model` | Get active model info | none |

For complete tool documentation, see [SD_MCP_GUIDE.md](SD_MCP_GUIDE.md).

## Usage

### Basic Generation
```
Generate a landscape at sunset
Create a portrait with realistic style
```

### Model Management
```
List all available models
Switch to anime model
Show current model information
```

### Advanced Features
```
Generate using model:realistic and lora:detail:0.8
Transform this image: C:\path\to\image.jpg to anime style
Analyze prompt from image: C:\path\to\image.jpg
```

### AI Smart Generation
```
Smart generate: beautiful Chinese woman in traditional dress
AI-powered: cyberpunk cityscape at night
```

## VS Code Integration

Add to `.vscode/settings.json`:

```json
{
  "languageModels.mcpServers": {
    "sd-painter": {
      "command": "python",
      "args": ["sd_mcp_server.py"],
      "cwd": "${workspaceFolder}/sd_mcp"
    }
  }
}
```

## Technical Architecture

### Model Knowledge Base

The server includes built-in model profiles:
- `anything`: Anime and cartoon styles
- `majicmix`: Realistic Asian portraits (v2, v7)
- `uber`: Hyper-realistic Western portraits

### LoRA Database

Pre-configured LoRA profiles with:
- Purpose and specialty
- Best model compatibility
- Recommended weight ranges
- Required keywords

### AI Features

- Semantic prompt translation
- Automatic model selection
- Smart parameter optimization
- Intent analysis

## API Integration

Communicates with Stable Diffusion WebUI via REST API:
- `/sdapi/v1/txt2img`: Text-to-image generation
- `/sdapi/v1/img2img`: Image transformation
- `/sdapi/v1/interrogate`: Prompt analysis
- `/sdapi/v1/sd-models`: Model management
- `/sdapi/v1/options`: Configuration

## Output

Generated images are saved to `generated_images/` with timestamp filenames:
- Format: `sd_generated_YYYYMMDD_HHMMSS.png`
- Base64 encoded for MCP response
- Local file path returned

## Error Handling

- SD WebUI connection verification
- Automatic launcher invocation
- Model switch validation
- Image file existence checks
- API timeout management

## Performance Considerations

- Default: 512x512, 20 steps, CFG 7
- Quality mode: 30 steps, CFG 8
- Fast mode: 15 steps, CFG 6

Adjust based on hardware capabilities.

## Security Notes

- Local execution only
- No external API calls
- File system access limited to configured paths
- Model paths validated

## Troubleshooting

### SD WebUI Not Responding
- Verify SD WebUI is running
- Check `SD_API_URL` configuration
- Use `start_sd_webui` tool

### Model Not Found
- Use `list_models` to verify available models
- Check model name spelling
- Ensure model files exist in SD models directory

### Generation Timeout
- Reduce image dimensions
- Decrease step count
- Check GPU availability

For detailed guidance, refer to [SD_MCP_GUIDE.md](SD_MCP_GUIDE.md).
