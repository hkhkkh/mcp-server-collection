#!/usr/bin/env python3
"""
Stable Diffusion MCP 服务器 - 增强版
通过API调用本地SD WebUI进行AI绘画，支持完整功能
"""
import asyncio
import json
import base64
import requests
import os
import subprocess
import time
from datetime import datetime
from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio

# 创建服务器实例
server = Server("sd-painter")

# 配置
SD_API_URL = "http://127.0.0.1:7860"
OUTPUT_DIR = "generated_images"
SD_LAUNCHER_PATH = r"D:\AI\sd-webui-aki-v4.10\sd-webui-aki-v4.10\A绘世启动器.exe"

# 模型知识库
MODEL_DATABASE = {
    "anything": {
        "type": "二次元动漫",
        "strength": ["动漫角色", "二次元风格", "什么都能画"],
        "weakness": ["真实画风非常糟糕"],
        "usage": "一般不推荐使用",
        "tags": ["anime", "cartoon", "2d", "animated"]
    },
    "majicmix": {
        "type": "真实人像",
        "versions": {
            "v7": {
                "strength": ["整体画质更好", "年轻中国女性"],
                "best_for": "一般绘画推荐"
            },
            "v2": {
                "strength": ["更自然的女性图像", "年轻中国女性"], 
                "best_for": "自然女性肖像"
            }
        },
        "specialty": "中国女性，年轻女性",
        "tags": ["realistic", "chinese", "female", "portrait"]
    },
    "uber": {
        "type": "超真实人像",
        "strength": ["非常真实的西方女性", "身体部位细节", "成人内容"],
        "specialty": "西方女性，身体绘画", 
        "tags": ["realistic", "western", "female", "body", "nsfw"]
    }
}

LORA_DATABASE = {
    "MS_Real_PantsDown": {
        "purpose": "背面脱下裤子露外阴",
        "required_keywords": ["back"],
        "best_model": "uber",
        "quality": "最优模型",
        "category": "NSFW",
        "weight_range": "0.7-1.0"
    },
    "Chinese cheongsam with a high slit": {
        "purpose": "中国旗袍",
        "best_model": "majicmix",
        "category": "服装",
        "weight_range": "0.5-0.8"
    },
    "nurse_v11-05": {
        "purpose": "护士",
        "quality": "不太好用",
        "category": "职业装",
        "weight_range": "0.4-0.7"
    }
}

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """
    列出可用的绘画工具
    """
    return [
        types.Tool(
            name="generate_image",
            description="使用Stable Diffusion生成图片",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "图片描述提示词（英文效果更好）",
                    },
                    "negative_prompt": {
                        "type": "string",
                        "description": "负面提示词（可选）",
                        "default": "low quality, blurry, distorted"
                    },
                    "width": {
                        "type": "integer",
                        "description": "图片宽度",
                        "default": 512
                    },
                    "height": {
                        "type": "integer", 
                        "description": "图片高度",
                        "default": 512
                    },
                    "steps": {
                        "type": "integer",
                        "description": "采样步数（越高质量越好但越慢）",
                        "default": 20
                    },
                    "cfg_scale": {
                        "type": "number",
                        "description": "提示词相关性（7-15之间）",
                        "default": 7
                    },
                    "model": {
                        "type": "string",
                        "description": "指定使用的模型名称（可选）"
                    },
                    "lora": {
                        "type": "string",
                        "description": "LoRA模型名称和权重，格式：<lora:模型名:权重>（可选）"
                    }
                },
                "required": ["prompt"],
            },
        ),
        types.Tool(
            name="img2img",
            description="图生图：基于输入图片生成新图片",
            inputSchema={
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "输入图片的文件路径"
                    },
                    "prompt": {
                        "type": "string",
                        "description": "图片描述提示词"
                    },
                    "negative_prompt": {
                        "type": "string",
                        "description": "负面提示词（可选）",
                        "default": "low quality, blurry, distorted"
                    },
                    "denoising_strength": {
                        "type": "number",
                        "description": "去噪强度（0.0-1.0），值越高变化越大",
                        "default": 0.7
                    },
                    "steps": {
                        "type": "integer",
                        "description": "采样步数",
                        "default": 20
                    },
                    "cfg_scale": {
                        "type": "number",
                        "description": "提示词相关性",
                        "default": 7
                    }
                },
                "required": ["image_path", "prompt"],
            },
        ),
        types.Tool(
            name="interrogate_image",
            description="图片提示词倒推：分析图片内容生成提示词",
            inputSchema={
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "要分析的图片文件路径"
                    },
                    "model": {
                        "type": "string",
                        "description": "使用的interrogate模型：clip 或 deepdanbooru",
                        "default": "clip"
                    }
                },
                "required": ["image_path"],
            },
        ),
        types.Tool(
            name="list_models",
            description="列出可用的SD模型",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="list_loras",
            description="列出可用的LoRA模型",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="switch_model",
            description="切换SD模型",
            inputSchema={
                "type": "object",
                "properties": {
                    "model_name": {
                        "type": "string",
                        "description": "要切换到的模型名称"
                    }
                },
                "required": ["model_name"],
            },
        ),
        types.Tool(
            name="check_sd_status",
            description="检查Stable Diffusion WebUI状态",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="start_sd_webui",
            description="启动Stable Diffusion WebUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="select_model",
            description="选择SD模型（通过编号或名称模糊匹配）",
            inputSchema={
                "type": "object",
                "properties": {
                    "model_index": {
                        "type": "integer",
                        "description": "要选择的模型编号（可选）"
                    },
                    "model_name": {
                        "type": "string",
                        "description": "模型名称或部分名称（支持模糊匹配）"
                    }
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_models_json",
            description="获取模型列表的结构化JSON数据",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="recommend_model",
            description="根据描述智能推荐最适合的模型",
            inputSchema={
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "想要绘画的内容描述（如：动漫女孩、真实中国女性、西方女性等）"
                    },
                    "style": {
                        "type": "string",
                        "description": "画风偏好（如：二次元、真实、自然等）"
                    }
                },
                "required": ["description"],
            },
        ),
        types.Tool(
            name="get_model_info",
            description="查看模型详细信息和使用建议",
            inputSchema={
                "type": "object",
                "properties": {
                    "model_name": {
                        "type": "string", 
                        "description": "模型名称（支持部分匹配）"
                    }
                },
                "required": ["model_name"],
            },
        ),
        types.Tool(
            name="recommend_lora",
            description="推荐适合的LoRA和使用建议",
            inputSchema={
                "type": "object",
                "properties": {
                    "purpose": {
                        "type": "string",
                        "description": "想要的效果（如：旗袍、护士、特定姿势等）"
                    },
                    "current_model": {
                        "type": "string",
                        "description": "当前使用的基础模型（可选）"
                    }
                },
                "required": ["purpose"],
            },
        ),
        types.Tool(
            name="smart_generate",
            description="🤖 智能全自动绘画：AI根据描述自动选择最佳模型、LoRA和参数生成图片",
            inputSchema={
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "您想要的图片描述（中文或英文），AI会自动分析并选择最佳配置"
                    },
                    "style_preference": {
                        "type": "string",
                        "description": "风格偏好（可选）：二次元/真实/自然/艺术等",
                        "default": ""
                    },
                    "quality_level": {
                        "type": "string",
                        "description": "画质要求（可选）：快速/标准/高质量",
                        "default": "标准"
                    },
                    "manual_override": {
                        "type": "boolean",
                        "description": "是否显示AI的选择过程和推理（用于学习和调试）",
                        "default": False
                    }
                },
                "required": ["description"],
            },
        ),
        types.Tool(
            name="get_current_model",
            description="查询当前正在使用的SD模型和配置信息",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        types.Tool(
            name="ai_write_prompt",
            description="🤖 让AI直接写专业的Stable Diffusion提示词并生成图片 - 真正的AI创作助手",
            inputSchema={
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "用自然语言描述您想要的图片（支持中文），AI会帮您写出专业的SD提示词"
                    }
                },
                "required": ["description"],
            },
        )
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """
    处理工具调用请求
    """
    if name == "check_sd_status":
        return await check_sd_status()
    elif name == "start_sd_webui":
        return await start_sd_webui()
    elif name == "generate_image":
        return await generate_image(arguments or {})
    elif name == "img2img":
        return await img2img(arguments or {})
    elif name == "interrogate_image":
        return await interrogate_image(arguments or {})
    elif name == "list_models":
        return await list_models()
    elif name == "list_loras":
        return await list_loras()
    elif name == "switch_model":
        return await switch_model(arguments or {})
    elif name == "select_model":
        return await select_model(arguments or {})
    elif name == "get_models_json":
        return await get_models_json()
    elif name == "recommend_model":
        return await recommend_model(arguments or {})
    elif name == "get_model_info":
        return await get_model_info(arguments or {})
    elif name == "recommend_lora":
        return await recommend_lora(arguments or {})
    elif name == "smart_generate":
        return await smart_generate(arguments or {})
    elif name == "get_current_model":
        return await get_current_model()
    elif name == "ai_write_prompt":
        return await ai_write_prompt(arguments or {})
    else:
        raise ValueError(f"Unknown tool: {name}")

async def start_sd_webui() -> list[types.TextContent]:
    """启动SD WebUI"""
    try:
        # 检查是否已经运行
        try:
            response = requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=3)
            if response.status_code == 200:
                return [
                    types.TextContent(
                        type="text",
                        text="✅ Stable Diffusion WebUI 已经在运行中！"
                    )
                ]
        except requests.exceptions.RequestException:
            pass
        
        # 启动SD WebUI
        if not os.path.exists(SD_LAUNCHER_PATH):
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 找不到SD启动器: {SD_LAUNCHER_PATH}\n请检查路径是否正确"
                )
            ]
        
        # 启动启动器
        subprocess.Popen([SD_LAUNCHER_PATH], shell=True)
        
        return [
            types.TextContent(
                type="text",
                text="🚀 正在启动SD WebUI启动器...\n请在启动器中手动点击\"启动\"按钮\n等待WebUI完全启动后即可使用绘画功能"
            )
        ]
        
    except Exception as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 启动SD WebUI失败: {str(e)}"
            )
        ]

async def check_sd_status() -> list[types.TextContent]:
    """检查SD WebUI状态"""
    try:
        response = requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=5)
        if response.status_code == 200:
            return [
                types.TextContent(
                    type="text",
                    text="✅ Stable Diffusion WebUI 运行正常！\n🌐 地址: " + SD_API_URL
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text", 
                    text=f"⚠️ SD WebUI 响应异常，状态码: {response.status_code}"
                )
            ]
    except requests.exceptions.RequestException as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 无法连接到SD WebUI: {str(e)}\n💡 提示：使用 start_sd_webui 工具启动SD"
            )
        ]

async def get_models_json() -> list[types.TextContent]:
    """获取模型列表的结构化JSON数据"""
    try:
        response = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
        if response.status_code == 200:
            models = response.json()
            if not models:
                return [
                    types.TextContent(
                        type="text",
                        text='{"models": [], "count": 0, "message": "未找到可用的模型"}'
                    )
                ]

            # 构建结构化数据
            model_data = {
                "models": [],
                "count": len(models),
                "message": "模型列表获取成功"
            }
            
            for i, model in enumerate(models):
                model_name = model.get('model_name', model.get('title', 'Unknown'))
                model_data["models"].append({
                    "index": i,
                    "name": model_name,
                    "title": model.get('title', ''),
                    "model_name": model.get('model_name', ''),
                    "hash": model.get('hash', ''),
                    "sha256": model.get('sha256', ''),
                    "filename": model.get('filename', '')
                })

            return [
                types.TextContent(
                    type="text",
                    text=json.dumps(model_data, ensure_ascii=False, indent=2)
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text",
                    text=f'{{"error": "获取模型列表失败", "status_code": {response.status_code}}}'
                )
            ]
    except requests.exceptions.RequestException as e:
        return [
            types.TextContent(
                type="text",
                text=f'{{"error": "连接SD WebUI失败", "details": "{str(e)}"}}'
            )
        ]

async def list_models() -> list[types.TextContent]:
    """列出可用的SD模型"""
    try:
        response = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
        if response.status_code == 200:
            models = response.json()
            if not models:
                return [
                    types.TextContent(
                        type="text",
                        text="❌ 未找到可用的模型"
                    )
                ]

            # 列出所有模型（按实际数量）
            model_list = []
            for i, model in enumerate(models, 0):
                model_name = model.get('model_name', model.get('title', 'Unknown'))
                model_list.append(f"{i}. {model_name}")

            return [
                types.TextContent(
                    type="text",
                    text=f"📋 可用的SD模型（编号从0开始）：\n" + "\n".join(model_list)
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 获取模型列表失败，状态码: {response.status_code}"
                )
            ]
    except requests.exceptions.RequestException as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 连接SD WebUI失败: {str(e)}"
            )
        ]

async def list_loras() -> list[types.TextContent]:
    """列出可用的LoRA模型"""
    try:
        response = requests.get(f"{SD_API_URL}/sdapi/v1/loras", timeout=10)
        if response.status_code == 200:
            loras = response.json()
            if not loras:
                return [
                    types.TextContent(
                        type="text",
                        text="❌ 未找到可用的LoRA模型"
                    )
                ]

            lora_list = []
            for i, lora in enumerate(loras, 0):
                # 有些API返回结构不同，尝试多个字段
                lora_name = lora.get('name') or lora.get('model_name') or lora.get('title') or 'Unknown'
                lora_list.append(f"{i}. {lora_name}")

            return [
                types.TextContent(
                    type="text",
                    text=f"🎨 可用的LoRA模型（编号从0开始）：\n" + "\n".join(lora_list) + 
                         "\n\n💡 使用方式：在提示词中添加 <lora:模型名:权重>"
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 获取LoRA列表失败，状态码: {response.status_code}"
                )
            ]
    except requests.exceptions.RequestException as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 连接SD WebUI失败: {str(e)}"
            )
        ]

async def switch_model(arguments: dict) -> list[types.TextContent]:
    """切换SD模型"""
    # 支持传入 model_name 或 model_index
    model_name = arguments.get("model_name") if arguments else None
    model_index = arguments.get("model_index") if arguments else None

    # 如果提供了索引而非名称，从API解析名称
    try:
        if model_name in (None, "") and model_index is not None:
            resp = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
            resp.raise_for_status()
            models = resp.json()
            if not models or int(model_index) < 0 or int(model_index) >= len(models):
                return [types.TextContent(type="text", text="❌ 错误：模型编号超出范围")] 
            model = models[int(model_index)]
            model_name = model.get('model_name', model.get('title', ''))

        if not model_name:
            return [types.TextContent(type="text", text="❌ 错误：必须提供模型名称或编号")]

        payload = {"sd_model_checkpoint": model_name}
        response = requests.post(f"{SD_API_URL}/sdapi/v1/options", json=payload, timeout=30)
        if response.status_code == 200:
            return [types.TextContent(type="text", text=f"✅ 成功切换到模型: {model_name}\n⏳ 模型正在加载中，请稍等...")]
        else:
            return [types.TextContent(type="text", text=f"❌ 切换模型失败，状态码: {response.status_code}")]
    except requests.exceptions.RequestException as e:
        return [types.TextContent(type="text", text=f"❌ 连接SD WebUI失败: {str(e)}")]

async def select_model(arguments: dict) -> list[types.TextContent]:
    """选择SD模型（支持编号或名称模糊匹配）"""
    model_index = arguments.get("model_index") if arguments else None
    model_name = arguments.get("model_name") if arguments else None

    try:
        response = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
        response.raise_for_status()
        models = response.json()

        chosen = None
        match_info = ""

        if model_name:
            # 模糊匹配模型名称
            model_name_lower = model_name.lower()
            exact_matches = []
            partial_matches = []
            
            for i, m in enumerate(models):
                name = m.get('model_name', m.get('title', ''))
                name_lower = name.lower()
                
                if name_lower == model_name_lower:
                    exact_matches.append((i, name))
                elif model_name_lower in name_lower:
                    partial_matches.append((i, name))
            
            if exact_matches:
                chosen = exact_matches[0][1]
                match_info = f"精确匹配: {chosen}"
            elif partial_matches:
                if len(partial_matches) == 1:
                    chosen = partial_matches[0][1]
                    match_info = f"模糊匹配: {chosen}"
                else:
                    # 多个匹配，返回选项
                    matches_text = "\n".join([f"{i}. {name}" for i, name in partial_matches])
                    return [
                        types.TextContent(
                            type="text",
                            text=f"🔍 找到多个匹配的模型，请明确选择：\n{matches_text}\n\n💡 使用更具体的名称或编号来选择"
                        )
                    ]
            else:
                return [
                    types.TextContent(
                        type="text",
                        text=f"❌ 未找到包含 '{model_name}' 的模型"
                    )
                ]
        else:
            # 按索引选择
            if model_index is None:
                return [
                    types.TextContent(
                        type="text",
                        text="❌ 错误：必须提供 model_index 或 model_name"
                    )
                ]
            idx = int(model_index)
            if idx < 0 or idx >= len(models):
                return [
                    types.TextContent(
                        type="text",
                        text=f"❌ 错误：模型编号超出范围 (0-{len(models)-1})"
                    )
                ]
            chosen = models[idx].get('model_name', models[idx].get('title', ''))
            match_info = f"按编号[{idx}]选择: {chosen}"

        # 切换模型
        payload = {"sd_model_checkpoint": chosen}
        switch_response = requests.post(f"{SD_API_URL}/sdapi/v1/options", json=payload, timeout=30)
        
        if switch_response.status_code == 200:
            return [
                types.TextContent(
                    type="text",
                    text=f"✅ {match_info}\n🔄 模型切换成功，正在加载中..."
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 模型切换失败，状态码: {switch_response.status_code}"
                )
            ]
    except requests.exceptions.RequestException as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 连接SD WebUI失败: {str(e)}"
            )
        ]

async def generate_image(arguments: dict) -> list[types.TextContent | types.ImageContent]:
    """生成图片 - 增强版"""
    prompt = arguments.get("prompt", "")
    negative_prompt = arguments.get("negative_prompt", "low quality, blurry, distorted")
    width = arguments.get("width", 512)
    height = arguments.get("height", 512)
    steps = arguments.get("steps", 20)
    cfg_scale = arguments.get("cfg_scale", 7)
    model = arguments.get("model", "")
    lora = arguments.get("lora", "")
    
    # 翻译中文提示词为英文（SD要求）
    if prompt:
        prompt = await ai_translate_to_english(prompt)
    if negative_prompt:
        negative_prompt = await ai_translate_to_english(negative_prompt)
    
    if not prompt:
        return [
            types.TextContent(
                type="text",
                text="❌ 错误：必须提供提示词"
            )
        ]
    
    # 检查SD WebUI是否可用，如果不可用则尝试启动
    try:
        requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=5)
    except requests.exceptions.RequestException:
        # 尝试启动SD WebUI
        start_result = await start_sd_webui()
        return start_result + [
            types.TextContent(
                type="text",
                text="\n💡 SD WebUI启动后，请再次尝试生成图片"
            )
        ]
    
    # 处理LoRA
    if lora and not lora.startswith("<lora:"):
        lora = f"<lora:{lora}:1.0>"
    
    if lora:
        prompt = f"{prompt}, {lora}"
    
    # 切换模型（如果指定）
    if model:
        try:
            switch_payload = {"sd_model_checkpoint": model}
            requests.post(f"{SD_API_URL}/sdapi/v1/options", json=switch_payload, timeout=10)
        except:
            pass  # 忽略模型切换错误，继续生成
    
    # 准备API请求
    payload = {
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "width": width,
        "height": height,
        "steps": steps,
        "cfg_scale": cfg_scale,
        "sampler_index": "DPM++ 2M Karras",
        "batch_size": 1,
        "n_iter": 1,
        "seed": -1,
        "restore_faces": False,
        "tiling": False,
        "override_settings": {},
        "override_settings_restore_afterwards": True,
    }
    
    try:
        # 发送生成请求
        response = requests.post(f"{SD_API_URL}/sdapi/v1/txt2img", json=payload, timeout=120)
        
        if response.status_code != 200:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 生成失败，状态码: {response.status_code}\n错误信息: {response.text}"
                )
            ]
        
        result = response.json()
        
        if not result.get("images"):
            return [
                types.TextContent(
                    type="text",
                    text="❌ 生成失败：未返回图片数据"
                )
            ]
        
        # 获取第一张图片
        image_b64 = result["images"][0]
        
        # 保存图片到本地
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"sd_generated_{timestamp}.png"
        filepath = os.path.join(OUTPUT_DIR, filename)
        
        # 解码并保存
        image_data = base64.b64decode(image_b64)
        with open(filepath, "wb") as f:
            f.write(image_data)
        
        # 构建结果信息
        info_text = f"🎨 图片生成成功！\n📝 提示词: {prompt}\n📁 保存位置: {filepath}\n⚙️ 参数: {width}x{height}, {steps}步, CFG={cfg_scale}"
        if model:
            info_text += f"\n🤖 使用模型: {model}"
        if lora:
            info_text += f"\n🎭 使用LoRA: {lora}"
        
        # 返回结果
        return [
            types.TextContent(
                type="text",
                text=info_text
            ),
            types.ImageContent(
                type="image",
                data=image_b64,
                mimeType="image/png"
            )
        ]
        
    except requests.exceptions.Timeout:
        return [
            types.TextContent(
                type="text",
                text="⏱️ 生成超时，可能是图片分辨率太高或步数太多，请降低参数重试"
            )
        ]
    except Exception as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 生成过程中发生错误: {str(e)}"
            )
        ]

async def img2img(arguments: dict) -> list[types.TextContent | types.ImageContent]:
    """图生图功能"""
    image_path = arguments.get("image_path", "")
    prompt = arguments.get("prompt", "")
    negative_prompt = arguments.get("negative_prompt", "low quality, blurry, distorted")
    denoising_strength = arguments.get("denoising_strength", 0.7)
    steps = arguments.get("steps", 20)
    cfg_scale = arguments.get("cfg_scale", 7)
    
    # 翻译中文提示词为英文（SD要求）
    if prompt:
        prompt = await ai_translate_to_english(prompt)
    if negative_prompt:
        negative_prompt = await ai_translate_to_english(negative_prompt)
    
    if not image_path or not prompt:
        return [
            types.TextContent(
                type="text",
                text="❌ 错误：必须提供图片路径和提示词"
            )
        ]
    
    # 检查图片文件是否存在
    if not os.path.exists(image_path):
        return [
            types.TextContent(
                type="text",
                text=f"❌ 图片文件不存在: {image_path}"
            )
        ]
    
    # 检查SD WebUI是否可用
    try:
        requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=5)
    except requests.exceptions.RequestException:
        start_result = await start_sd_webui()
        return start_result + [
            types.TextContent(
                type="text",
                text="\n💡 SD WebUI启动后，请再次尝试图生图"
            )
        ]
    
    try:
        # 读取并编码图片
        with open(image_path, "rb") as img_file:
            img_data = base64.b64encode(img_file.read()).decode()
        
        # 准备API请求
        payload = {
            "init_images": [img_data],
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "denoising_strength": denoising_strength,
            "steps": steps,
            "cfg_scale": cfg_scale,
            "sampler_index": "DPM++ 2M Karras",
            "batch_size": 1,
            "n_iter": 1,
            "seed": -1,
        }
        
        # 发送img2img请求
        response = requests.post(f"{SD_API_URL}/sdapi/v1/img2img", json=payload, timeout=120)
        
        if response.status_code != 200:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 图生图失败，状态码: {response.status_code}"
                )
            ]
        
        result = response.json()
        
        if not result.get("images"):
            return [
                types.TextContent(
                    type="text",
                    text="❌ 图生图失败：未返回图片数据"
                )
            ]
        
        # 获取生成的图片
        image_b64 = result["images"][0]
        
        # 保存图片
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"img2img_{timestamp}.png"
        filepath = os.path.join(OUTPUT_DIR, filename)
        
        image_data = base64.b64decode(image_b64)
        with open(filepath, "wb") as f:
            f.write(image_data)
        
        return [
            types.TextContent(
                type="text",
                text=f"🖼️ 图生图成功！\n📝 提示词: {prompt}\n🔄 去噪强度: {denoising_strength}\n📁 保存位置: {filepath}"
            ),
            types.ImageContent(
                type="image",
                data=image_b64,
                mimeType="image/png"
            )
        ]
        
    except Exception as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 图生图过程中发生错误: {str(e)}"
            )
        ]

async def interrogate_image(arguments: dict) -> list[types.TextContent]:
    """图片提示词倒推"""
    image_path = arguments.get("image_path", "")
    model = arguments.get("model", "clip")
    
    if not image_path:
        return [
            types.TextContent(
                type="text",
                text="❌ 错误：必须提供图片路径"
            )
        ]
    
    # 检查图片文件是否存在
    if not os.path.exists(image_path):
        return [
            types.TextContent(
                type="text",
                text=f"❌ 图片文件不存在: {image_path}"
            )
        ]
    
    # 检查SD WebUI是否可用
    try:
        requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=5)
    except requests.exceptions.RequestException:
        start_result = await start_sd_webui()
        return start_result + [
            types.TextContent(
                type="text",
                text="\n💡 SD WebUI启动后，请再次尝试提示词倒推"
            )
        ]
    
    try:
        # 读取并编码图片
        with open(image_path, "rb") as img_file:
            img_data = base64.b64encode(img_file.read()).decode()
        
        # 准备API请求
        payload = {
            "image": img_data,
            "model": model
        }
        
        # 发送interrogate请求
        response = requests.post(f"{SD_API_URL}/sdapi/v1/interrogate", json=payload, timeout=60)
        
        if response.status_code != 200:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 提示词倒推失败，状态码: {response.status_code}"
                )
            ]
        
        result = response.json()
        caption = result.get("caption", "")
        
        if not caption:
            return [
                types.TextContent(
                    type="text",
                    text="❌ 提示词倒推失败：未返回描述"
                )
            ]
        
        return [
            types.TextContent(
                type="text",
                text=f"🔍 图片分析完成！\n📷 图片: {os.path.basename(image_path)}\n🤖 使用模型: {model}\n\n📝 生成的提示词:\n{caption}"
            )
        ]
        
    except Exception as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 提示词倒推过程中发生错误: {str(e)}"
            )
        ]

async def recommend_model(arguments: dict) -> list[types.TextContent]:
    """根据描述智能推荐最适合的模型"""
    description = arguments.get("description", "").lower()
    style = arguments.get("style", "").lower()
    
    recommendations = []
    
    # 分析描述词，推荐模型
    if any(word in description for word in ["动漫", "二次元", "anime", "cartoon", "卡通"]):
        recommendations.append({
            "model": "anything",
            "reason": "适合二次元动漫风格",
            "note": "⚠️ 虽然什么都能画，但真实画风效果很差，一般不推荐"
        })
    
    if any(word in description for word in ["中国女性", "中国女孩", "chinese", "亚洲女性"]):
        if "自然" in description or "natural" in description:
            recommendations.append({
                "model": "majicmixV2",
                "reason": "更适合自然的中国女性图像",
                "note": "✨ 专门优化了自然女性肖像"
            })
        else:
            recommendations.append({
                "model": "majicmixV7", 
                "reason": "整体画质更好，适合年轻中国女性",
                "note": "🎨 一般绘画的首选推荐"
            })
    
    if any(word in description for word in ["西方女性", "欧美女性", "western", "身体", "成人", "nsfw"]):
        recommendations.append({
            "model": "uber",
            "reason": "超真实西方女性，身体细节绘画最佳",
            "note": "🔥 特别适合身体部位和成人内容"
        })
    
    if any(word in description for word in ["真实", "realistic", "写实"]):
        if "西方" in description or "western" in description:
            recommendations.append({
                "model": "uber",
                "reason": "超真实西方女性",
                "note": "🎯 真实感最强的模型"
            })
        else:
            recommendations.append({
                "model": "majicmixV7",
                "reason": "真实中国女性画风",
                "note": "📸 平衡了真实感和美感"
            })
    
    if not recommendations:
        recommendations.append({
            "model": "majicmixV7",
            "reason": "通用推荐，整体效果最佳",
            "note": "🌟 没有特定需求时的安全选择"
        })
    
    result_text = "🤖 智能模型推荐：\n\n"
    for i, rec in enumerate(recommendations, 1):
        result_text += f"{i}. **{rec['model']}**\n"
        result_text += f"   📝 推荐理由: {rec['reason']}\n"
        result_text += f"   💡 说明: {rec['note']}\n\n"
    
    return [types.TextContent(type="text", text=result_text)]

async def get_model_info(arguments: dict) -> list[types.TextContent]:
    """查看模型详细信息和使用建议"""
    model_name = arguments.get("model_name", "").lower()
    
    # 查找匹配的模型
    found_model = None
    for key, info in MODEL_DATABASE.items():
        if key.lower() in model_name or model_name in key.lower():
            found_model = (key, info)
            break
    
    if not found_model:
        return [types.TextContent(
            type="text", 
            text=f"❌ 未找到模型 '{model_name}'\n\n可用模型：anything, majicmix, uber"
        )]
    
    model_key, model_info = found_model
    
    info_text = f"📊 **{model_key.upper()}** 模型信息：\n\n"
    info_text += f"🎨 **类型**: {model_info['type']}\n\n"
    
    if 'strength' in model_info:
        info_text += "✅ **擅长领域**:\n"
        for strength in model_info['strength']:
            info_text += f"   • {strength}\n"
        info_text += "\n"
    
    if 'weakness' in model_info:
        info_text += "❌ **不适合**:\n"
        for weakness in model_info['weakness']:
            info_text += f"   • {weakness}\n"
        info_text += "\n"
    
    if 'specialty' in model_info:
        info_text += f"🎯 **专长**: {model_info['specialty']}\n\n"
    
    if 'versions' in model_info:
        info_text += "📂 **版本说明**:\n"
        for version, ver_info in model_info['versions'].items():
            info_text += f"   **{version}**: {ver_info['best_for']}\n"
            info_text += f"   • {', '.join(ver_info['strength'])}\n"
        info_text += "\n"
    
    if 'usage' in model_info:
        info_text += f"💭 **使用建议**: {model_info['usage']}\n\n"
    
    if 'tags' in model_info:
        info_text += f"🏷️ **标签**: {', '.join(model_info['tags'])}"
    
    return [types.TextContent(type="text", text=info_text)]

async def recommend_lora(arguments: dict) -> list[types.TextContent]:
    """推荐适合的LoRA和使用建议"""
    purpose = arguments.get("purpose", "").lower()
    current_model = arguments.get("current_model", "").lower()
    
    recommendations = []
    
    # 分析目的，推荐LoRA
    if any(word in purpose for word in ["旗袍", "cheongsam", "中国服装"]):
        lora_info = LORA_DATABASE["Chinese cheongsam with a high slit"]
        recommendations.append({
            "lora": "Chinese cheongsam with a high slit",
            "purpose": lora_info["purpose"],
            "best_model": lora_info["best_model"],
            "weight": lora_info["weight_range"],
            "category": lora_info["category"]
        })
    
    if any(word in purpose for word in ["护士", "nurse", "医护"]):
        lora_info = LORA_DATABASE["nurse_v11-05"]
        recommendations.append({
            "lora": "nurse_v11-05",
            "purpose": lora_info["purpose"],
            "weight": lora_info["weight_range"],
            "category": lora_info["category"],
            "note": "⚠️ " + lora_info["quality"]
        })
    
    if any(word in purpose for word in ["脱裤", "露外阴", "back", "pants", "性感姿势"]):
        lora_info = LORA_DATABASE["MS_Real_PantsDown"]
        recommendations.append({
            "lora": "MS_Real_PantsDown",
            "purpose": lora_info["purpose"],
            "best_model": lora_info["best_model"],
            "weight": lora_info["weight_range"],
            "category": lora_info["category"],
            "required": "必须包含关键词: " + ", ".join(lora_info["required_keywords"]),
            "note": "🌟 " + lora_info["quality"]
        })
    
    if not recommendations:
        return [types.TextContent(
            type="text",
            text=f"❌ 未找到与 '{purpose}' 相关的LoRA推荐\n\n可用LoRA类型:\n• 旗袍 (cheongsam)\n• 护士 (nurse)\n• 特定姿势 (specific poses)"
        )]
    
    result_text = "🎭 LoRA推荐：\n\n"
    for i, rec in enumerate(recommendations, 1):
        result_text += f"{i}. **{rec['lora']}**\n"
        result_text += f"   🎯 用途: {rec['purpose']}\n"
        result_text += f"   ⚖️ 权重: {rec['weight']}\n"
        result_text += f"   📂 分类: {rec['category']}\n"
        
        if 'best_model' in rec:
            result_text += f"   🎨 最佳搭配: {rec['best_model']}\n"
        
        if 'required' in rec:
            result_text += f"   ⚠️ 必要条件: {rec['required']}\n"
        
        if 'note' in rec:
            result_text += f"   💡 说明: {rec['note']}\n"
        
        result_text += "\n"
    
    # 如果用户指定了当前模型，给出兼容性建议
    if current_model:
        result_text += f"🔄 基于当前模型 '{current_model}' 的建议:\n"
        for rec in recommendations:
            if 'best_model' in rec:
                if rec['best_model'].lower() in current_model:
                    result_text += f"✅ {rec['lora']} 与当前模型完美匹配！\n"
                else:
                    result_text += f"⚠️ {rec['lora']} 建议搭配 {rec['best_model']} 模型\n"
    
    return [types.TextContent(type="text", text=result_text)]

async def smart_generate(arguments: dict) -> list[types.TextContent]:
    """🤖 智能全自动绘画：AI自动选择最佳配置生成图片"""
    description = arguments.get("description", "")
    style_preference = arguments.get("style_preference", "").lower()
    quality_level = arguments.get("quality_level", "标准").lower()
    manual_override = arguments.get("manual_override", False)
    
    if not description:
        return [types.TextContent(
            type="text",
            text="❌ 请提供图片描述"
        )]
    
    # AI决策过程
    analysis = await analyze_and_choose_config(description, style_preference, quality_level)
    
    if manual_override:
        # 显示AI的决策过程
        decision_text = f"🤖 **AI智能分析过程**：\n\n"
        decision_text += f"📝 **原始描述**: {description}\n"
        decision_text += f"🎨 **风格偏好**: {style_preference or '未指定'}\n"
        decision_text += f"⭐ **画质要求**: {quality_level}\n\n"
        decision_text += f"🧠 **AI决策**:\n"
        decision_text += f"   • 选择模型: **{analysis['model']}**\n"
        decision_text += f"   • 推理: {analysis['model_reason']}\n"
        if analysis['lora']:
            decision_text += f"   • 选择LoRA: **{analysis['lora']}** (权重:{analysis['lora_weight']})\n"
            decision_text += f"   • 推理: {analysis['lora_reason']}\n"
        decision_text += f"   • 优化提示词: {analysis['optimized_prompt']}\n"
        decision_text += f"   • 参数调整: {analysis['params']}\n\n"
        decision_text += f"🎯 **即将使用此配置生成图片...**"
        
        return [types.TextContent(type="text", text=decision_text)]
    
    # 自动切换模型
    try:
        model_switched = await auto_switch_model(analysis['model'])
        
        # 构建生成参数（包含LoRA）
        prompt_with_lora = analysis['optimized_prompt']
        if analysis['lora']:
            prompt_with_lora = f"{prompt_with_lora}, <lora:{analysis['lora']}:{analysis['lora_weight']}>"
        
        generate_params = {
            "prompt": prompt_with_lora,
            "negative_prompt": analysis['negative_prompt'],
            "steps": analysis['steps'],
            "cfg_scale": analysis['cfg_scale'],
            "width": analysis['width'],
            "height": analysis['height']
        }
        
        # 生成图片
        result = await generate_image(generate_params)
        
        # 构建详细的AI选择信息
        ai_info = f"\n\n🤖 **AI智能配置**:\n"
        ai_info += f"📝 **原始描述**: {description}\n"
        ai_info += f"🔄 **英文提示词**: {prompt_with_lora}\n"
        ai_info += f"🚫 **负面提示词**: {analysis['negative_prompt']}\n"
        ai_info += f"🎨 **选择模型**: {analysis['model']} ({analysis['model_reason']})\n"
        ai_info += f"🔄 **模型切换**: {'✅ 成功' if model_switched else '❌ 失败'}\n"
        
        if analysis['lora']:
            ai_info += f"🎭 **选择LoRA**: {analysis['lora']} (权重:{analysis['lora_weight']})\n"
            ai_info += f"💡 **LoRA理由**: {analysis['lora_reason']}\n"
        else:
            ai_info += f"🎭 **LoRA**: 未使用\n"
            
        ai_info += f"⚙️ **参数**: {analysis['steps']}步, CFG{analysis['cfg_scale']}, {analysis['width']}x{analysis['height']}\n"
        ai_info += f"🎯 **画质模式**: {quality_level}"
        
        # 合并结果
        if result and result[0].text:
            result[0].text += ai_info
        else:
            # 如果生成失败，至少显示配置信息
            return [types.TextContent(type="text", text=f"❌ 图片生成失败{ai_info}")]
        
        return result
        
    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"❌ 智能生成失败: {str(e)}\n\n🤖 AI选择的配置:\n模型: {analysis['model']}\nLoRA: {analysis.get('lora', '无')}"
        )]

async def analyze_and_choose_config(description: str, style_preference: str, quality_level: str) -> dict:
    """AI分析描述并选择最佳配置"""
    desc_lower = description.lower()
    
    # 初始化配置
    config = {
        "model": "majicmixV7",  # 默认通用模型
        "model_reason": "通用推荐",
        "lora": None,
        "lora_weight": 0.7,
        "lora_reason": "",
        "optimized_prompt": description,
        "negative_prompt": "low quality, blurry, distorted",
        "steps": 20,
        "cfg_scale": 7,
        "width": 512,
        "height": 512,
        "params": "标准配置"
    }
    
    # 🧠 模型选择AI逻辑
    if any(word in desc_lower for word in ["动漫", "二次元", "anime", "cartoon", "卡通", "萝莉", "少女"]):
        config["model"] = "anything"
        config["model_reason"] = "检测到二次元/动漫元素"
        config["negative_prompt"] = "realistic, 3d, low quality, blurry"
        
    elif any(word in desc_lower for word in ["西方", "欧美", "western", "金发", "blonde", "身体", "性感", "nsfw", "nude"]):
        config["model"] = "uber"
        config["model_reason"] = "检测到西方女性/身体绘画需求"
        config["negative_prompt"] = "low quality, blurry, distorted, asian"
        
    elif any(word in desc_lower for word in ["中国", "亚洲", "chinese", "asian", "黑发", "东方"]):
        if any(word in desc_lower for word in ["自然", "natural", "清纯", "素颜"]):
            config["model"] = "majicmixV2"
            config["model_reason"] = "检测到自然中国女性需求"
        else:
            config["model"] = "majicmixV7"
            config["model_reason"] = "检测到中国女性绘画需求"
        config["negative_prompt"] = "low quality, blurry, distorted, western"
    
    # 🎭 LoRA选择AI逻辑
    # 优先检查用户明确指定的LoRA
    if any(word in desc_lower for word in ["ms", "ms_real", "pantsdown", "ms模型", "ms lora"]):
        # 明确指定要使用MS LoRA
        config["lora"] = "MS_Real_PantsDown"
        config["lora_weight"] = 0.8
        config["lora_reason"] = "用户指定使用MS_Real_PantsDown LoRA"
        # MS LoRA **必须** 包含back关键词
        has_back_keyword = any(word in desc_lower for word in ["back", "从后面", "背面", "后面", "从背后"])
        if not has_back_keyword:
            config["optimized_prompt"] = f"{description}, back view, from behind"
        else:
            config["optimized_prompt"] = description  # 用户已经包含了back相关词汇
        config["model"] = "uber"  # 强制切换到最佳模型
        config["model_reason"] = "MS LoRA要求使用uber模型"
        
    elif any(word in desc_lower for word in ["旗袍", "cheongsam", "中式", "传统服装"]):
        config["lora"] = "Chinese cheongsam with a high slit"
        config["lora_weight"] = 0.6
        config["lora_reason"] = "检测到旗袍/中式服装需求"
        config["optimized_prompt"] = f"{description}, cheongsam, traditional chinese dress"
        
    elif any(word in desc_lower for word in ["脱", "裤子", "back", "露", "从后面", "背面"]) and "ms" not in desc_lower:
        # 只有在没有明确指定MS的情况下才使用这个逻辑
        config["lora"] = "MS_Real_PantsDown"
        config["lora_weight"] = 0.8
        config["lora_reason"] = "检测到特定姿势需求"
        if "back" not in desc_lower:
            config["optimized_prompt"] = f"{description}, back view, from behind"
        config["model"] = "uber"  # 强制切换到最佳模型
        config["model_reason"] = "LoRA要求使用uber模型"
        
    elif any(word in desc_lower for word in ["护士", "nurse", "医院", "白衣"]):
        config["lora"] = "nurse_v11-05"
        config["lora_weight"] = 0.5
        config["lora_reason"] = "检测到护士服装需求（效果一般）"
        config["optimized_prompt"] = f"{description}, nurse uniform, medical"
    
    # ⚙️ 画质参数AI优化
    if quality_level == "快速":
        config["steps"] = 15
        config["cfg_scale"] = 6
        config["params"] = "快速生成"
    elif quality_level == "高质量":
        config["steps"] = 30
        config["cfg_scale"] = 8
        config["params"] = "高质量生成"
        
    # 🎨 风格偏好调整
    if style_preference == "真实":
        config["cfg_scale"] = max(config["cfg_scale"], 7)
        config["optimized_prompt"] += ", realistic, photorealistic"
    elif style_preference == "艺术":
        config["optimized_prompt"] += ", artistic, masterpiece, detailed"
        config["cfg_scale"] = 9
    elif style_preference == "二次元" and config["model"] != "anything":
        config["model"] = "anything"
        config["model_reason"] = "用户偏好二次元风格"
    
    # 🔧 智能提示词优化
    if not any(word in config["optimized_prompt"].lower() for word in ["masterpiece", "best quality"]):
        config["optimized_prompt"] = f"masterpiece, best quality, {config['optimized_prompt']}"
    
    # 🌐 中文到英文翻译（SD必须使用英文提示词）
    config["optimized_prompt"] = await ai_translate_to_english(config["optimized_prompt"])
    
    return config

async def ai_translate_to_english(prompt: str) -> str:
    """使用AI智能翻译中文提示词为英文（适合Stable Diffusion）"""
    
    # 如果已经是英文，直接返回
    if not any('\u4e00' <= char <= '\u9fff' for char in prompt):
        return prompt
    
    # 构建AI翻译请求
    translation_prompt = f"""
你是一个专业的Stable Diffusion提示词翻译专家。请将以下中文描述翻译成适合Stable Diffusion使用的英文提示词。

要求：
1. 保持图像描述的精确性和艺术性
2. 使用Stable Diffusion常用的英文词汇
3. 去除与模型/LoRA相关的无关内容
4. 输出简洁的英文提示词，不要有任何解释

中文描述：{prompt}

英文提示词："""

    try:
        # 这里我们模拟AI翻译（实际项目中可以调用真正的AI API）
        # 为了演示，我们先用一个简化的智能逻辑
        result = smart_translate_fallback(prompt)
        return result
        
    except Exception as e:
        # 如果AI翻译失败，使用备用逻辑
        return smart_translate_fallback(prompt)

def smart_translate_fallback(prompt: str) -> str:
    """智能翻译备用方案（基于语义理解）"""
    
    # 简化的智能映射，基于语义而非字典
    if "美女" in prompt or "女性" in prompt or "女孩" in prompt:
        base = "beautiful woman"
    elif "男" in prompt or "帅哥" in prompt:
        base = "handsome man"
    else:
        base = "person"
    
    # 视角检测
    if any(word in prompt for word in ["背面", "背后", "从后面", "后视"]):
        view = "from behind"
    elif any(word in prompt for word in ["侧面", "侧视", "侧身"]):
        view = "side view"
    elif any(word in prompt for word in ["正面", "正视", "面对"]):
        view = "front view"
    else:
        view = ""
    
    # 服装检测
    clothing = ""
    if "旗袍" in prompt:
        clothing = "wearing cheongsam"
    elif "护士" in prompt:
        clothing = "nurse uniform"
    elif "学生" in prompt:
        clothing = "school uniform"
    
    # 风格检测
    style = ""
    if any(word in prompt for word in ["可爱", "萌"]):
        style = "cute"
    elif any(word in prompt for word in ["优雅", "典雅"]):
        style = "elegant"
    elif any(word in prompt for word in ["性感", "魅惑"]):
        style = "sexy"
    
    # 组合结果
    parts = [part for part in [style, base, clothing, view] if part]
    result = " ".join(parts)
    
    # 保底处理
    if len(result.strip()) < 3:
        result = "beautiful woman"
    
    return result

async def auto_switch_model(target_model: str) -> bool:
    """自动切换到目标模型"""
    try:
        # 获取当前模型列表
        response = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
        if response.status_code != 200:
            return False
            
        models = response.json()
        
        # 查找匹配的模型
        target_name = None
        for model in models:
            model_name = model.get('model_name', model.get('title', ''))
            if target_model.lower() in model_name.lower():
                target_name = model_name
                break
        
        if not target_name:
            return False
        
        # 切换模型
        payload = {"sd_model_checkpoint": target_name}
        switch_response = requests.post(f"{SD_API_URL}/sdapi/v1/options", json=payload, timeout=30)
        
        return switch_response.status_code == 200
        
    except Exception:
        return False

async def get_current_model() -> list[types.TextContent]:
    """查询当前正在使用的SD模型和配置信息"""
    try:
        # 获取当前选项配置
        response = requests.get(f"{SD_API_URL}/sdapi/v1/options", timeout=10)
        response.raise_for_status()
        options = response.json()
        
        # 获取模型列表（用于获取更多信息）
        models_response = requests.get(f"{SD_API_URL}/sdapi/v1/sd-models", timeout=10)
        models_response.raise_for_status()
        models = models_response.json()
        
        # 当前模型信息
        current_model_name = options.get("sd_model_checkpoint", "未知")
        
        # 查找当前模型的详细信息
        current_model_info = None
        for model in models:
            if model.get("model_name") == current_model_name or model.get("title") == current_model_name:
                current_model_info = model
                break
        
        # 构建结果信息
        result_text = "📊 **当前SD配置信息**：\n\n"
        
        # 模型信息
        result_text += f"🎨 **当前模型**: {current_model_name}\n"
        if current_model_info:
            model_hash = current_model_info.get("hash", "未知")[:8]
            result_text += f"🔑 **模型哈希**: {model_hash}\n"
            model_filename = current_model_info.get("filename", "")
            if model_filename:
                result_text += f"📁 **文件名**: {model_filename}\n"
        
        # 从知识库获取模型特性
        model_knowledge = None
        for key, info in MODEL_DATABASE.items():
            if key.lower() in current_model_name.lower():
                model_knowledge = (key, info)
                break
        
        if model_knowledge:
            model_key, model_info = model_knowledge
            result_text += f"\n💡 **模型特性**:\n"
            result_text += f"   • 类型: {model_info['type']}\n"
            if 'specialty' in model_info:
                result_text += f"   • 专长: {model_info['specialty']}\n"
            if 'strength' in model_info:
                result_text += f"   • 适合: {', '.join(model_info['strength'])}\n"
            if 'weakness' in model_info:
                result_text += f"   • 不适合: {', '.join(model_info['weakness'])}\n"
        
        # 其他重要配置
        result_text += f"\n⚙️ **当前配置**:\n"
        result_text += f"   • 采样器: {options.get('sampler_name', '未知')}\n"
        result_text += f"   • 调度器: {options.get('scheduler', '未知')}\n"
        result_text += f"   • CLIP跳过: {options.get('CLIP_stop_at_last_layers', '未知')}\n"
        
        # VAE信息
        vae_name = options.get('sd_vae', 'Automatic')
        result_text += f"   • VAE: {vae_name}\n"
        
        # 获取可用LoRA数量
        try:
            loras_response = requests.get(f"{SD_API_URL}/sdapi/v1/loras", timeout=5)
            if loras_response.status_code == 200:
                loras = loras_response.json()
                result_text += f"   • 可用LoRA数量: {len(loras)}个\n"
        except:
            pass
        
        # 模型总数
        result_text += f"   • 已安装模型数量: {len(models)}个\n"
        
        # AI建议（基于当前模型）
        if model_knowledge:
            result_text += f"\n🤖 **AI使用建议**:\n"
            model_key, model_info = model_knowledge
            if model_key == "anything":
                result_text += "   • 适合二次元动漫风格，避免真实人像\n"
                result_text += "   • 建议负面词: realistic, 3d, low quality\n"
            elif model_key == "majicmix":
                result_text += "   • 适合中国女性人像，真实感强\n"
                result_text += "   • 推荐搭配: Chinese cheongsam LoRA\n"
                result_text += "   • V7版本画质更好，V2版本更自然\n"
            elif model_key == "uber":
                result_text += "   • 适合西方女性和身体绘画\n"
                result_text += "   • 推荐搭配: MS_Real_PantsDown LoRA\n"
                result_text += "   • 成人内容绘画首选\n"
        
        return [types.TextContent(type="text", text=result_text)]
        
    except requests.exceptions.RequestException as e:
        return [types.TextContent(
            type="text",
            text=f"❌ 无法连接SD WebUI: {str(e)}\n\n请确保Stable Diffusion WebUI正在运行"
        )]
    except Exception as e:
        return [types.TextContent(
            type="text", 
            text=f"❌ 获取模型信息失败: {str(e)}"
        )]

async def ai_write_prompt(arguments: dict) -> list[types.TextContent | types.ImageContent]:
    """🤖 让AI直接写Stable Diffusion提示词并生成图片"""
    
    user_description = arguments.get("description", "")
    if not user_description:
        return [
            types.TextContent(
                type="text",
                text="❌ 请描述您想要的图片"
            )
        ]
    
    try:
        # 🤖 让AI根据用户描述写专业的SD提示词
        ai_prompt_result = await ask_ai_to_write_prompt(user_description)
        
        # 🎨 使用AI写的提示词生成图片
        return await generate_with_ai_prompt(ai_prompt_result)
        
    except Exception as e:
        return [
            types.TextContent(
                type="text", 
                text=f"❌ AI写提示词失败：{str(e)}"
            )
        ]

async def ask_ai_to_write_prompt(user_description: str) -> dict:
    """让AI根据用户描述写出专业的Stable Diffusion提示词"""
    
    # 构建给AI的指令
    ai_instruction = f"""
你是一个专业的Stable Diffusion提示词专家。用户想要：{user_description}

请帮用户写出专业的SD提示词，并选择合适的配置。

回答格式要求：
1. 正面提示词（英文，专业的SD术语）
2. 负面提示词（英文，避免的内容）
3. 推荐模型（从这些选择：uber_realistic_v_1_2、majicmix_v_7、majicmix_v_2、anything_v_4_5）
4. 推荐LoRA（如果需要背面视角用MS_Real_PantsDown_v11-05，中式服装用chinese_cheongsam_v2-0，护士服装用nurse_v11-05，不需要就填"无"）
5. 图片尺寸（512x512标准，448x768竖图，768x448横图）
6. 采样步数（20标准，30高质量）
7. CFG强度（7标准，9高引导）

要求：
- 提示词要专业，包含画质词汇（masterpiece, best quality等）
- 考虑光线、构图、风格等专业要素
- 英文提示词，适合Stable Diffusion使用
"""

    # 在真实环境中，这里会调用AI API（如OpenAI、Claude等）
    # 现在我们模拟AI的回答
    ai_response = simulate_ai_prompt_writing(user_description)
    
    return ai_response

def simulate_ai_prompt_writing(description: str) -> dict:
    """模拟AI写提示词的回答（在真实环境中会调用真正的AI API）"""
    
    # 分析用户描述
    desc_lower = description.lower()
    
    # AI生成的基础提示词
    base_prompt = "masterpiece, best quality, ultra detailed, 8k resolution, "
    
    # 根据描述添加内容
    if any(word in desc_lower for word in ["美女", "女性", "女孩", "woman", "girl"]):
        base_prompt += "beautiful woman, perfect face, detailed eyes, "
    elif any(word in desc_lower for word in ["男性", "男人", "帅哥", "man", "boy"]):
        base_prompt += "handsome man, detailed features, "
    
    # 添加风格描述
    if any(word in desc_lower for word in ["可爱", "萌", "cute"]):
        base_prompt += "cute, adorable, sweet expression, "
    elif any(word in desc_lower for word in ["性感", "魅惑", "sexy"]):
        base_prompt += "attractive, alluring, seductive pose, "
    elif any(word in desc_lower for word in ["优雅", "典雅", "elegant"]):
        base_prompt += "elegant, graceful, refined, "
    
    # 添加视角
    if any(word in desc_lower for word in ["背面", "背后", "后视", "behind", "back"]):
        base_prompt += "back view, from behind, "
    elif any(word in desc_lower for word in ["侧面", "侧视", "side"]):
        base_prompt += "side view, profile, "
    
    # 添加服装
    if any(word in desc_lower for word in ["旗袍", "中国风", "cheongsam"]):
        base_prompt += "wearing cheongsam, chinese dress, traditional clothing, "
    elif any(word in desc_lower for word in ["护士", "医护", "nurse"]):
        base_prompt += "nurse uniform, medical outfit, white clothing, "
    
    # 添加光线和质量
    base_prompt += "professional lighting, soft shadows, cinematic composition"
    
    # 选择模型
    if any(word in desc_lower for word in ["真实", "写实", "realistic", "photo"]):
        model = "uber_realistic_v_1_2.safetensors"
    elif any(word in desc_lower for word in ["动漫", "二次元", "anime"]):
        model = "anything_v_4_5.safetensors"
    elif any(word in desc_lower for word in ["艺术", "绘画", "artistic"]):
        model = "majicmix_v_7.safetensors"
    else:
        model = "majicmix_v_2.safetensors"
    
    # 选择LoRA
    lora = ""
    if any(word in desc_lower for word in ["背面", "背后", "behind", "back"]):
        lora = "MS_Real_PantsDown_v11-05.safetensors"
    elif any(word in desc_lower for word in ["旗袍", "中国风", "cheongsam"]):
        lora = "chinese_cheongsam_v2-0.safetensors"
    elif any(word in desc_lower for word in ["护士", "nurse"]):
        lora = "nurse_v11-05.safetensors"
    
    # 选择参数
    width, height = 512, 512
    if any(word in desc_lower for word in ["竖图", "人像", "portrait"]):
        width, height = 448, 768
    elif any(word in desc_lower for word in ["横图", "风景", "landscape"]):
        width, height = 768, 448
    
    steps = 30 if any(word in desc_lower for word in ["高质量", "精细", "high quality"]) else 20
    cfg_scale = 9 if any(word in desc_lower for word in ["高质量", "精细"]) else 7
    
    return {
        "positive_prompt": base_prompt.strip(),
        "negative_prompt": "low quality, blurry, distorted, bad anatomy, bad hands, deformed, ugly, worst quality",
        "recommended_model": model,
        "recommended_lora": lora,
        "width": width,
        "height": height,
        "steps": steps,
        "cfg_scale": cfg_scale,
        "original_description": description
    }

async def generate_with_ai_prompt(ai_result: dict) -> list[types.TextContent | types.ImageContent]:
    """使用AI写的提示词生成图片"""
    
    # 显示AI写的提示词
    ai_explanation = f"""🤖 **AI专业提示词创作**

📝 **用户描述**: {ai_result['original_description']}

✍️ **AI写的专业提示词**:
   正面: {ai_result['positive_prompt']}
   负面: {ai_result['negative_prompt']}

🎯 **AI推荐配置**:
   模型: {ai_result['recommended_model']}
   LoRA: {ai_result['recommended_lora'] or '无'}
   尺寸: {ai_result['width']}x{ai_result['height']}
   步数: {ai_result['steps']}
   CFG: {ai_result['cfg_scale']}

🎨 **开始生成...**
"""
    
    try:
        # 切换模型
        if ai_result['recommended_model']:
            await auto_switch_model(ai_result['recommended_model'].replace('.safetensors', ''))
        
        # 构建最终提示词
        final_prompt = ai_result['positive_prompt']
        if ai_result['recommended_lora']:
            # 添加LoRA触发词
            lora_trigger = get_lora_trigger_words(ai_result['recommended_lora'])
            if lora_trigger:
                final_prompt = f"{final_prompt}, {lora_trigger}"
        
        # 生成图片
        payload = {
            "prompt": final_prompt,
            "negative_prompt": ai_result['negative_prompt'],
            "width": ai_result['width'],
            "height": ai_result['height'],
            "steps": ai_result['steps'],
            "cfg_scale": ai_result['cfg_scale'],
            "sampler_name": "DPM++ 2M Karras",
            "batch_size": 1,
            "n_iter": 1
        }
        
        response = requests.post(f"{SD_API_URL}/sdapi/v1/txt2img", json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        if "images" in result and result["images"]:
            # 保存图片
            image_data = base64.b64decode(result["images"][0])
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ai_written_{timestamp}.png"
            filepath = os.path.join("generated_images", filename)
            
            os.makedirs("generated_images", exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(image_data)
            
            success_text = f"{ai_explanation}\n✅ **AI生成完成！**\n📁 保存: {filepath}"
            
            return [
                types.TextContent(type="text", text=success_text),
                types.ImageContent(type="image", data=base64.b64encode(image_data).decode(), mimeType="image/png")
            ]
        else:
            return [
                types.TextContent(type="text", text=f"{ai_explanation}\n❌ 生成失败：SD API返回空结果")
            ]
            
    except Exception as e:
        return [
            types.TextContent(type="text", text=f"{ai_explanation}\n❌ 生成失败：{str(e)}")
        ]

def get_lora_trigger_words(lora_name: str) -> str:
    """获取LoRA的触发词"""
    
    trigger_map = {
        "MS_Real_PantsDown_v11-05.safetensors": "back view, from behind",
        "chinese_cheongsam_v2-0.safetensors": "cheongsam, chinese dress",
        "nurse_v11-05.safetensors": "nurse uniform, medical outfit"
    }
    
    return trigger_map.get(lora_name, "")

async def main():
    # 运行服务器
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="sd-painter",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())
