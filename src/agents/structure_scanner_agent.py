"""
Structure Scanner Agent - 结构扫描 Agent (Gemini 版本)

专注于代码仓库结构梳理，不做深度语义理解。

职责:
1. 扫描仓库完整结构
2. 识别模块层次（一级/二级/三级）
3. 分析模块依赖关系（基于导入导出）
4. 智能判断模块分层（core/business/utils）
5. 生成文件到模块的映射
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
import google.generativeai as genai

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import GOOGLE_API_KEY, DEFAULT_MODEL, MAX_TURNS
from utils.structure_prompt_builder import StructurePromptBuilder
from utils.json_extractor import JSONExtractor
from utils.gemini_query_helper import GeminiQueryHelper
from utils.gemini_tool_manager import GeminiToolManager

logger = None  # 简化日志


class StructureScannerAgent:
    """结构扫描 Agent - 专注于模块结构梳理 (使用 Gemini)"""

    def __init__(self, debug_helper):
        """
        初始化结构扫描 Agent

        Args:
            debug_helper: DebugHelper 实例
        """
        self.debug_helper = debug_helper
        self.last_response = ""  # 记录最后一次响应，用于调试保存

        # 配置 Gemini
        genai.configure(api_key=GOOGLE_API_KEY)

        # 创建工具管理器
        self.tool_manager = GeminiToolManager()

        # 创建模型（不带工具，稍后按需添加）
        self.model = genai.GenerativeModel(
            model_name=DEFAULT_MODEL,
            system_instruction="你是代码仓库结构分析专家，擅长识别项目模块划分和依赖关系。"
        )

        self._connected = False  # 连接状态（保持兼容性）

    async def scan_repository(self, repo_path: str) -> Dict[str, Any]:
        """
        完整扫描仓库结构（3阶段设计）

        阶段1: 结构扫描与模块识别
        阶段2: 依赖分析
        阶段3: 综合分析

        Args:
            repo_path: 仓库根目录路径

        Returns:
            {
                "project_info": {...},
                "module_hierarchy": {...},
                "dependency_graph": {...},
                "file_module_mapping": {...}
            }
        """
        # 标记为已连接（兼容性）
        self._connected = True

        # 尝试加载完整缓存
        cached_final = self.debug_helper.load_cached_data("01_structure_scan_final")
        if cached_final:
            return cached_final

        # === 阶段1: 结构扫描与模块识别 ===
        print("  → 阶段 1/3: 扫描项目结构...")
        cached_overview = self.debug_helper.load_cached_data("01_structure_overview")
        if cached_overview:
            structure_overview = cached_overview
        else:
            structure_overview = await self._scan_and_identify_modules(repo_path)
            self.debug_helper.save_stage_data(
                "01_structure_overview",
                self.last_response,
                structure_overview
            )

        modules_count = len(structure_overview.get('modules', []))
        print(f"     识别到 {modules_count} 个模块")

        # === 阶段2: 依赖分析 ===
        print("  → 阶段 2/3: 分析文件依赖...")
        cached_deps = self.debug_helper.load_cached_data("01_structure_dependencies")
        if cached_deps:
            dependencies = cached_deps
        else:
            dependencies = await self._analyze_file_dependencies(
                structure_overview, repo_path
            )
            self.debug_helper.save_stage_data(
                "01_structure_dependencies",
                self.last_response,
                dependencies
            )

        deps_count = len(dependencies.get('file_dependencies', []))
        print(f"     分析了 {deps_count} 个关键文件")

        # === 阶段3: 综合分析 ===
        print("  → 阶段 3/3: 整合结构与分层...")
        final_structure = await self._finalize_structure(
            structure_overview, dependencies
        )

        # 保存最终结果
        self.debug_helper.save_stage_data(
            "01_structure_scan_final",
            self.last_response,
            final_structure
        )

        return final_structure

    async def _scan_and_identify_modules(self, repo_path: str) -> Dict[str, Any]:
        """
        阶段1: 结构扫描与模块识别

        Returns:
            {
                "project_info": {...},
                "modules": [...]
            }
        """
        # 使用 PromptBuilder 构建提示词
        prompt = StructurePromptBuilder.build_scan_and_identify_prompt(repo_path)

        # 调用 Gemini with function calling
        response_text, overview = await self._call_with_tools(
            prompt=prompt,
            validator=lambda r: r and r.get('modules')
        )

        self.last_response = response_text
        return overview

    async def _analyze_file_dependencies(
        self, structure_overview: Dict[str, Any], repo_path: str
    ) -> Dict[str, Any]:
        """
        阶段2: 依赖分析

        Returns:
            {
                "file_dependencies": [...]
            }
        """
        modules = structure_overview.get('modules', [])

        # 收集所有关键文件
        all_key_files = []
        for module in modules:
            key_paths = module.get('key_files_paths', [])
            for path in key_paths:
                all_key_files.append({
                    'path': path,
                    'module': module.get('name', 'Unknown')
                })

        # 使用 PromptBuilder 构建提示词
        prompt = StructurePromptBuilder.build_file_dependencies_prompt(
            repo_path, all_key_files
        )

        # 调用 Gemini
        response_text, dependencies = await self._call_with_tools(
            prompt=prompt,
            validator=lambda r: r and r.get('file_dependencies')
        )

        self.last_response = response_text
        return dependencies

    async def _finalize_structure(
        self, structure_overview: Dict[str, Any], dependencies: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        阶段3: 综合分析

        Returns:
            最终结构数据
        """
        # 使用 PromptBuilder 构建提示词
        prompt = StructurePromptBuilder.build_finalize_structure_prompt(
            structure_overview, dependencies
        )

        # 调用 Gemini（不需要工具）
        response_text, final_structure = await self._call_with_tools(
            prompt=prompt,
            validator=lambda r: r and r.get('module_hierarchy'),
            use_tools=False  # 最后阶段不需要工具
        )

        self.last_response = response_text
        return final_structure

    async def _call_with_tools(
        self,
        prompt: str,
        validator=None,
        use_tools: bool = True,
        max_attempts: int = 3
    ):
        """
        使用工具调用 Gemini，支持多轮对话

        Args:
            prompt: 提示词
            validator: 验证函数
            use_tools: 是否启用工具
            max_attempts: 最大重试次数

        Returns:
            (response_text, parsed_json)
        """
        last_error = None

        for attempt in range(1, max_attempts + 1):
            try:
                # 创建带工具的模型
                if use_tools:
                    model = genai.GenerativeModel(
                        model_name=DEFAULT_MODEL,
                        system_instruction="你是代码仓库结构分析专家。请使用提供的工具来分析代码结构。",
                        tools=self.tool_manager.get_function_declarations()
                    )
                else:
                    model = self.model

                # 开始聊天
                chat = model.start_chat(enable_automatic_function_calling=False)

                # 发送初始消息
                response = chat.send_message(prompt)

                # 处理多轮工具调用
                max_turns = MAX_TURNS
                turn_count = 0

                while turn_count < max_turns:
                    turn_count += 1

                    # 检查是否有函数调用
                    if response.candidates and response.candidates[0].content.parts:
                        parts = response.candidates[0].content.parts

                        # 检查是否有文本响应
                        text_parts = [p.text for p in parts if hasattr(p, 'text') and p.text]

                        if text_parts:
                            # 有文本响应，尝试提取 JSON
                            response_text = ''.join(text_parts)
                            parsed_json = JSONExtractor.extract(response_text)

                            if parsed_json and (not validator or validator(parsed_json)):
                                return response_text, parsed_json
                            elif parsed_json:
                                # JSON 验证失败
                                last_error = "JSON验证失败"
                                if attempt < max_attempts:
                                    print(f"          ⚠️  JSON验证失败，重试 {attempt}/{max_attempts-1}...")
                                    break
                                else:
                                    raise ValueError(f"JSON验证失败（尝试{max_attempts}次）")
                            else:
                                # 没有提取到 JSON，继续
                                pass

                        # 检查是否有函数调用
                        function_calls = [p for p in parts if hasattr(p, 'function_call')]

                        if function_calls:
                            # 执行函数调用
                            function_responses = []

                            for fc in function_calls:
                                func_name = fc.function_call.name
                                func_args = dict(fc.function_call.args)

                                print(f"          🔧 调用工具: {func_name}")

                                # 执行函数
                                result = self.tool_manager.execute_function(func_name, func_args)

                                # 构建响应
                                function_responses.append(
                                    genai.protos.Part(
                                        function_response=genai.protos.FunctionResponse(
                                            name=func_name,
                                            response={"result": json.dumps(result, ensure_ascii=False)}
                                        )
                                    )
                                )

                            # 发送函数响应
                            response = chat.send_message(function_responses)
                        else:
                            # 没有更多工具调用，但也没有有效 JSON
                            last_error = "未提取到有效JSON"
                            if attempt < max_attempts:
                                print(f"          ⚠️  未提取到有效JSON，重试 {attempt}/{max_attempts-1}...")
                                break
                            else:
                                raise ValueError(f"未提取到有效JSON（尝试{max_attempts}次）")

                # 达到最大轮次
                last_error = "达到最大对话轮次"
                if attempt < max_attempts:
                    print(f"          ⚠️  达到最大对话轮次，重试 {attempt}/{max_attempts-1}...")
                    continue
                else:
                    raise ValueError(f"达到最大对话轮次（{max_turns}轮）")

            except Exception as e:
                last_error = str(e)
                if attempt < max_attempts:
                    print(f"          ⚠️  查询异常：{e}，重试 {attempt}/{max_attempts-1}...")
                    continue
                else:
                    print(f"          ❌ 查询异常：{e}，已达最大重试次数")
                    raise

        raise ValueError(f"查询失败（尝试{max_attempts}次）：{last_error}")

    async def disconnect(self):
        """断开连接并清理资源（兼容性方法）"""
        self._connected = False


# ============================================================================
# 独立测试接口
# ============================================================================

async def test_scanner():
    """独立测试结构扫描 Agent"""
    import asyncio

    # 添加路径以导入其他模块
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from utils.debug_helper import DebugHelper

    # 测试参数
    repo_path = "/home/user/claude-deep-wiki"  # 当前项目路径

    print("=" * 60)
    print("🧪 结构扫描 Agent 独立测试 (Gemini)")
    print("=" * 60)

    # 创建 Debug Helper
    debug_helper = DebugHelper(enabled=True, verbose=True)

    # 创建扫描 Agent
    scanner = StructureScannerAgent(debug_helper)

    try:
        # 执行扫描
        structure = await scanner.scan_repository(repo_path)

        # 输出结果摘要
        print("\n" + "=" * 60)
        print("📊 扫描结果摘要")
        print("=" * 60)

        project_info = structure.get('project_info', {})
        print(f"\n项目名称: {project_info.get('name')}")
        print(f"主要语言: {project_info.get('primary_language')}")
        print(f"文件总数: {project_info.get('total_files')}")

        modules = structure.get('module_hierarchy', {}).get('modules', [])
        print(f"\n识别模块数: {len(modules)}")

        for i, module in enumerate(modules[:5], 1):  # 只显示前5个
            print(f"\n{i}. {module.get('name')}")
            print(f"   层次: {module.get('layer')}")
            print(f"   职责: {module.get('responsibility')}")
            print(f"   文件数: {len(module.get('all_files', []))}")
            print(f"   关键文件: {len(module.get('key_files', []))}")

        if len(modules) > 5:
            print(f"\n   ... 还有 {len(modules) - 5} 个模块")

        dependency_graph = structure.get('dependency_graph', {})
        edges = dependency_graph.get('edges', [])
        print(f"\n依赖关系: {len(edges)} 条")

        print("\n✅ 测试完成！详细结果已保存到 output/debug/ 目录")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await scanner.disconnect()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_scanner())
