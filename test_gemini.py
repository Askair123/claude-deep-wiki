#!/usr/bin/env python3
"""测试 Gemini API 配置"""

import google.generativeai as genai

# 配置 API Key
genai.configure(api_key="AIzaSyBhmxeJ1eEvs5HlcBGoG07kkdeJbVZ2I7Q")

# 测试基本调用
model = genai.GenerativeModel("gemini-3-pro-preview-11-2025")

print("🧪 测试 Gemini API...")
response = model.generate_content("请用一句话介绍你自己")
print(f"✅ Gemini 响应: {response.text}")

# 测试函数调用
print("\n🧪 测试函数调用...")

test_func = genai.protos.FunctionDeclaration(
    name="get_weather",
    description="获取天气信息",
    parameters=genai.protos.Schema(
        type=genai.protos.Type.OBJECT,
        properties={
            "location": genai.protos.Schema(
                type=genai.protos.Type.STRING,
                description="城市名称"
            ),
        },
        required=["location"]
    )
)

model_with_tools = genai.GenerativeModel(
    "gemini-3-pro-preview-11-2025",
    tools=[test_func]
)

print("✅ 函数调用模型创建成功！")
print("\n🎉 所有测试通过！Gemini API 配置正确。")
