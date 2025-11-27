# Stable Diffusion MCP Server Guide

This document provides detailed technical documentation for the Stable Diffusion Model Context Protocol (MCP) server.

## System Overview

The SD MCP server acts as a bridge between the MCP protocol and a local Stable Diffusion WebUI instance via its REST API. It enables AI assistants to programmatically control image generation workflows.

## Prerequisites

1. **Stable Diffusion WebUI**
   - Must be running locally (default: `http://127.0.0.1:7860`)
   - API access must be enabled (`--api` command line argument)

2. **Python Environment**
   - Python 3.8+
   - Required packages: `mcp`, `requests`, `Pillow`

## Configuration

The server configuration is hardcoded in `sd_mcp_server.py` and can be modified as needed:

```python
SD_API_URL = "http://127.0.0.1:7860"
OUTPUT_DIR = "generated_images"
SD_LAUNCHER_PATH = r"D:\AI\sd-webui-aki-v4.10\sd-webui-aki-v4.10\A绘世启动器.exe"
```

## Tool Reference

### Core Generation Tools

#### `generate_image`
Generates an image from a text prompt.

**Parameters:**
- `prompt` (string, required): Positive prompt describing the desired image.
- `negative_prompt` (string, optional): Content to avoid. Default: "low quality, blurry, distorted".
- `width` (integer, optional): Image width. Default: 512.
- `height` (integer, optional): Image height. Default: 512.
- `steps` (integer, optional): Sampling steps. Default: 20.
- `cfg_scale` (number, optional): Classifier Free Guidance scale. Default: 7.
- `model` (string, optional): Specific model to use.
- `lora` (string, optional): LoRA definition in `<lora:name:weight>` format.

#### `img2img`
Generates an image based on an input image and text prompt.

**Parameters:**
- `image_path` (string, required): Absolute path to the source image.
- `prompt` (string, required): Description of the desired output.
- `denoising_strength` (number, optional): 0.0 to 1.0. Higher values mean more deviation from the original. Default: 0.7.

### Management Tools

#### `list_models`
Retrieves a list of all installed Stable Diffusion checkpoints.

#### `switch_model`
Changes the active checkpoint on the SD WebUI.

**Parameters:**
- `model_name` (string, required): Name of the model to switch to.

#### `check_sd_status`
Verifies connectivity to the SD WebUI API.

#### `start_sd_webui`
Attempts to launch the SD WebUI using the configured launcher path.

### AI & Utility Tools

#### `smart_generate`
Uses internal logic to optimize parameters, select models, and apply LoRAs based on a natural language description.

**Parameters:**
- `description` (string, required): Natural language description of the image.
- `style_preference` (string, optional): Desired style (e.g., "realistic", "anime").
- `quality_level` (string, optional): "fast", "standard", or "high".

#### `interrogate_image`
Uses CLIP or DeepDanbooru to analyze an image and generate a text prompt.

**Parameters:**
- `image_path` (string, required): Path to the image.
- `model` (string, optional): "clip" or "deepdanbooru". Default: "clip".

## Output Handling

Generated images are stored in the `generated_images/` directory relative to the server script.
Filenames use the timestamp format: `sd_generated_YYYYMMDD_HHMMSS.png`.

## Troubleshooting

### Connection Refused
- Verify SD WebUI is running.
- Check if `--api` argument is enabled in SD WebUI.
- Verify `SD_API_URL` matches the running instance.

### API Errors
- Check server logs for detailed error messages.
- Ensure model names match exactly when switching.
- Verify image paths are absolute and accessible.

### Performance
- High resolution (1024+) or high step counts (30+) will increase generation time.
- Ensure sufficient GPU VRAM is available.
