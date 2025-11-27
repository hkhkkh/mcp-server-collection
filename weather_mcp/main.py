#!/usr/bin/env python3
import asyncio
import json
from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio
import requests

# 创建服务器实例
server = Server("weather-server")

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """
    列出可用的工具。
    每个工具都有名称、描述和参数架构。
    """
    return [
        types.Tool(
            name="get_weather",
            description="获取指定城市的实时天气信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称（中文或英文），例如：北京、上海、New York",
                    }
                },
                "required": ["city"],
            },
        )
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """
    处理工具调用请求。
    """
    if name != "get_weather":
        raise ValueError(f"Unknown tool: {name}")
    
    if not arguments or "city" not in arguments:
        raise ValueError("Missing required parameter: city")
    
    city = arguments["city"]
    
    try:
        # 使用免费的wttr.in天气服务
        url = f"http://wttr.in/{city}?format=j1"
        resp = requests.get(url, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            current = data['current_condition'][0]
            location = data['nearest_area'][0]
            
            # 天气描述映射
            weather_map = {
                'Sunny': '晴天',
                'Clear': '晴朗',
                'Partly cloudy': '多云',
                'Cloudy': '阴天',
                'Overcast': '阴',
                'Mist': '薄雾',
                'Patchy rain possible': '可能有雨',
                'Light rain': '小雨',
                'Moderate rain': '中雨',
                'Heavy rain': '大雨',
                'Snow': '雪',
                'Fog': '雾'
            }
            
            weather_desc = current['weatherDesc'][0]['value']
            weather_cn = weather_map.get(weather_desc, weather_desc)
            
            result = {
                "city": location['areaName'][0]['value'],
                "region": location['region'][0]['value'],
                "country": location['country'][0]['value'],
                "weather": weather_cn,
                "temperature": f"{current['temp_C']}°C",
                "feels_like": f"{current['FeelsLikeC']}°C",
                "humidity": f"{current['humidity']}%",
                "wind_speed": f"{current['windspeedKmph']} km/h",
                "source": "wttr.in实时数据"
            }
            
            # 格式化输出
            weather_text = f"""🌤️ {result['city']} 天气信息

📍 位置: {result['city']}, {result['region']}, {result['country']}
🌡️ 温度: {result['temperature']} (体感: {result['feels_like']})
☁️ 天气: {result['weather']}
💧 湿度: {result['humidity']}
💨 风速: {result['wind_speed']}

📊 数据来源: {result['source']}"""
            
            return [
                types.TextContent(
                    type="text",
                    text=weather_text
                )
            ]
        else:
            return [
                types.TextContent(
                    type="text",
                    text=f"❌ 无法获取{city}的天气信息，请检查城市名称"
                )
            ]
            
    except Exception as e:
        return [
            types.TextContent(
                type="text",
                text=f"❌ 获取天气信息失败: {str(e)}"
            )
        ]

async def main():
    # 通过 stdio 运行服务器
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="weather-server",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())
