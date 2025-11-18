"""
Gemini 工具管理器

将 MCP 工具转换为 Gemini Function Calling 格式
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any, List, Callable
import google.generativeai as genai

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

# 导入 MCP 工具的核心函数
from mcp_servers.code_analysis_server import (
    scan_repository_structure,
    extract_imports_and_exports,
    analyze_code_block,
    build_dependency_graph,
    search_code_patterns,
    validate_analysis_result
)


class GeminiToolManager:
    """管理 Gemini 可调用的工具"""

    def __init__(self):
        """初始化工具管理器"""
        # 注册所有工具
        self.tools = {
            "scan_repository_structure": scan_repository_structure,
            "extract_imports_and_exports": extract_imports_and_exports,
            "analyze_code_block": analyze_code_block,
            "build_dependency_graph": build_dependency_graph,
            "search_code_patterns": search_code_patterns,
            "validate_analysis_result": validate_analysis_result
        }

    def get_function_declarations(self) -> List:
        """
        获取所有工具的 Gemini Function Declarations

        Returns:
            函数声明列表,供 Gemini API 使用
        """
        return [
            genai.protos.FunctionDeclaration(
                name="scan_repository_structure",
                description="扫描代码仓库结构,返回目录树、文件统计和语言分布信息",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "repo_path": genai.protos.Schema(
                            type=genai.protos.Type.STRING,
                            description="仓库根目录的绝对路径"
                        ),
                        "max_depth": genai.protos.Schema(
                            type=genai.protos.Type.INTEGER,
                            description="最大扫描深度,默认5层"
                        ),
                    },
                    required=["repo_path"]
                )
            ),
            genai.protos.FunctionDeclaration(
                name="extract_imports_and_exports",
                description="提取指定文件的导入导出关系、函数和类定义",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "file_path": genai.protos.Schema(
                            type=genai.protos.Type.STRING,
                            description="要分析的文件路径"
                        ),
                        "repo_root": genai.protos.Schema(
                            type=genai.protos.Type.STRING,
                            description="仓库根目录路径"
                        ),
                    },
                    required=["file_path"]
                )
            ),
        ]

    def execute_function(self, function_name: str, arguments: Dict[str, Any]) -> Any:
        """
        执行指定的函数调用

        Args:
            function_name: 函数名称
            arguments: 函数参数

        Returns:
            函数执行结果

        Raises:
            ValueError: 如果函数不存在
        """
        if function_name not in self.tools:
            raise ValueError(f"Unknown function: {function_name}")

        func = self.tools[function_name]
        return func(**arguments)
