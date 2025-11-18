# Gemini API 迁移指南

本文档记录了从 Claude Agent SDK 迁移到 Google Gemini API 的过程。

## 变更概述

### 1. 依赖变更

**之前**:
```
claude-agent-sdk>=0.1.3
```

**之后**:
```
google-generativeai>=0.8.5
```

### 2. 配置变更

**文件**: `src/config.py`

新增配置项：
```python
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "your-key-here")
DEFAULT_MODEL = "gemini-3-pro-preview-11-2025"
AI_BACKEND = "gemini"
```

### 3. 新增文件

- `src/utils/gemini_query_helper.py` - Gemini 查询助手（替代 Claude Query Helper）
- `src/utils/gemini_tool_manager.py` - Gemini 工具管理器（将 MCP 工具转换为 Gemini Function Calling）

### 4. 重构的 Agent

- `src/agents/structure_scanner_agent.py` - 已完全重构使用 Gemini API
- `src/agents/semantic_analyzer_agent.py` - 保留原 Claude 版本（待重构）
- `src/agents/doc_generator_agent.py` - 保留原 Claude 版本（待重构）

## 架构说明

### Gemini Function Calling

Gemini 3 Pro Preview 支持 function calling（函数调用），类似于 Claude 的 tool use。主要区别：

1. **工具定义格式**:
   - 使用 `genai.protos.FunctionDeclaration`
   - 参数定义使用 `genai.protos.Schema`
   - 类型使用 `genai.protos.Type`（如 STRING, INTEGER, OBJECT）

2. **工具调用流程**:
   ```python
   # 创建带工具的模型
   model = genai.GenerativeModel(
       model_name="gemini-3-pro-preview-11-2025",
       tools=[function_declarations]
   )

   # 开始对话
   chat = model.start_chat(enable_automatic_function_calling=False)
   response = chat.send_message(prompt)

   # 检查并执行函数调用
   if response.candidates[0].content.parts:
       for part in response.candidates[0].content.parts:
           if hasattr(part, 'function_call'):
               # 执行函数
               result = execute_function(part.function_call.name, part.function_call.args)
               # 返回结果给模型
               response = chat.send_message([function_response])
   ```

## 使用方法

### 1. 配置 API Key

```bash
# 方式1: 环境变量
export GOOGLE_API_KEY="your-gemini-api-key"

# 方式2: 修改 src/config.py
GOOGLE_API_KEY = "your-gemini-api-key"
```

### 2. 运行分析

```bash
# 激活虚拟环境
source venv/bin/activate

# 运行分析
python src/main.py /path/to/your/repo
```

## 已知问题

1. **SSL 证书问题**: 某些环境可能遇到 SSL 证书验证问题，需要配置网络环境
2. **未完成的 Agent**: semantic_analyzer_agent 和 doc_generator_agent 尚未迁移到 Gemini
3. **工具定义简化**: 当前只迁移了 2 个核心工具（scan_repository_structure 和 extract_imports_and_exports）

## 下一步工作

1. 完成 Semantic Analyzer Agent 的 Gemini 迁移
2. 完成 Doc Generator Agent 的 Gemini 迁移
3. 添加更多工具定义
4. 优化错误处理和重试逻辑
5. 添加单元测试

## 技术细节

### Gemini 3 Pro Preview 特点

- **模型**: gemini-3-pro-preview-11-2025
- **定价**: $2/百万输入 tokens，$12/百万输出 tokens
- **上下文**: 支持大规模上下文窗口
- **功能**: 支持 function calling, 多模态输入, 思维链推理

### MCP 工具适配

原 MCP (Model Context Protocol) 工具已通过 `GeminiToolManager` 适配为 Gemini function calling 格式：

- MCP `@tool` 装饰器 → Gemini `FunctionDeclaration`
- MCP `input_schema` → Gemini `parameters: Schema`
- MCP 工具调用 → Gemini function calling

## 参考文档

- [Gemini API 文档](https://ai.google.dev/gemini-api/docs)
- [Gemini 3 发布公告](https://blog.google/products/gemini/gemini-3/)
- [Function Calling 指南](https://ai.google.dev/gemini-api/docs/function-calling)
