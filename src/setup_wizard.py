"""
CLI交互式配置向导模块
引导用户完成首次配置：法规路径、数据路径、配置保存
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List


class SetupWizardError(Exception):
    """配置向导错误异常"""
    pass


class SetupWizard:
    """
    交互式CLI配置向导
    通过命令行提问引导用户完成配置生成
    """

    # 可用的向量模型选项
    VECTOR_MODEL_OPTIONS = [
        ("all-MiniLM-L6-v2", "轻量快速（默认，推荐本地使用）"),
        ("all-mpnet-base-v2", "更高精度（需要更多计算资源）"),
        ("paraphrase-multilingual-MiniLM-L12-v2", "多语言支持（适合中英文混合法规）"),
    ]

    # 日志级别选项
    LOG_LEVEL_OPTIONS = [
        ("DEBUG", "详细日志（开发调试用）"),
        ("INFO", "普通信息（默认，推荐日常使用）"),
        ("WARNING", "仅警告"),
        ("ERROR", "仅错误"),
    ]

    def __init__(self, project_root: Optional[str] = None):
        """
        初始化配置向导

        Args:
            project_root: 项目根目录路径，默认使用当前工作目录
        """
        self.project_root = project_root or os.getcwd()
        self.answers: Dict[str, Any] = {}

    def _print_header(self, title: str) -> None:
        """打印分隔标题"""
        print("\n" + "=" * 60)
        print(f"  {title}")
        print("=" * 60)

    def _print_step(self, step_num: int, total: int, message: str) -> None:
        """打印步骤信息"""
        print(f"\n[步骤 {step_num}/{total}] {message}")

    def _ask_question(
        self,
        question: str,
        default: Optional[str] = None,
        validator: Optional[callable] = None,
    ) -> str:
        """
        交互式提问

        Args:
            question: 问题文本
            default: 默认答案
            validator: 验证函数，验证失败返回错误信息字符串

        Returns:
            用户输入的答案
        """
        prompt = question
        if default:
            prompt += f" [{default}]"
        prompt += ": "

        while True:
            try:
                answer = input(prompt).strip()
            except (KeyboardInterrupt, EOFError):
                print("\n\n操作已取消。")
                sys.exit(0)

            # 如果用户直接回车且有默认值，使用默认值
            if not answer and default:
                answer = default

            # 如果答案为空且没有默认值，提示重新输入
            if not answer:
                print("  ⚠️  请输入有效答案，不能为空。")
                continue

            # 验证答案
            if validator:
                error_msg = validator(answer)
                if error_msg:
                    print(f"  ⚠️  {error_msg}")
                    continue

            return answer

    def _ask_yes_no(self, question: str, default: Optional[bool] = None) -> bool:
        """
        是/否提问

        Args:
            question: 问题文本
            default: 默认答案

        Returns:
            用户选择的布尔值
        """
        default_str = ""
        if default is True:
            default_str = "Y/n"
        elif default is False:
            default_str = "y/N"
        else:
            default_str = "y/n"

        prompt = f"{question} ({default_str}): "

        while True:
            try:
                answer = input(prompt).strip().lower()
            except (KeyboardInterrupt, EOFError):
                print("\n\n操作已取消。")
                sys.exit(0)

            if not answer:
                if default is True:
                    return True
                elif default is False:
                    return False
                else:
                    print("  ⚠️  请输入 y 或 n。")
                    continue

            if answer in ("y", "yes", "是", "1"):
                return True
            elif answer in ("n", "no", "否", "0"):
                return False
            else:
                print("  ⚠️  请输入 y 或 n。")

    def _ask_choice(
        self,
        question: str,
        options: List[tuple],
        default_index: int = 0,
    ) -> tuple:
        """
        选择题提问

        Args:
            question: 问题文本
            options: 选项列表，每个元素为 (value, description) 元组
            default_index: 默认选项索引

        Returns:
            选中的 (value, description) 元组
        """
        print(f"\n{question}")
        for i, (value, desc) in enumerate(options):
            marker = ">>>" if i == default_index else "   "
            print(f"  {marker} {i + 1}. {value} - {desc}")

        prompt = f"请选择 [1-{len(options)}]"
        default_str = str(default_index + 1)
        prompt_full = f"{prompt} [{default_str}]: "

        while True:
            try:
                answer = input(prompt_full).strip()
            except (KeyboardInterrupt, EOFError):
                print("\n\n操作已取消。")
                sys.exit(0)

            if not answer:
                answer = default_str

            try:
                index = int(answer) - 1
                if 0 <= index < len(options):
                    return options[index]
                else:
                    print(f"  ⚠️  请输入 1-{len(options)} 之间的数字。")
            except ValueError:
                print("  ⚠️  请输入有效数字。")

    def validate_path_exists(self, path: str) -> Optional[str]:
        """验证路径是否存在（返回错误信息或None）"""
        if not path:
            return "路径不能为空"
        return None

    def validate_directory(self, path: str) -> Optional[str]:
        """验证目录是否存在或可以创建"""
        if not path:
            return "目录路径不能为空"

        # 如果路径已存在，检查是否是目录
        if os.path.exists(path) and not os.path.isdir(path):
            return f"该路径已存在但不是目录: {path}"
        return None

    def validate_file(self, path: str) -> Optional[str]:
        """验证文件是否存在或可以创建"""
        if not path:
            return "文件路径不能为空"

        # 如果路径已存在，检查是否是文件
        if os.path.exists(path) and not os.path.isfile(path):
            return f"该路径已存在但不是文件: {path}"
        return None

    def validate_output_dir(self, path: str) -> Optional[str]:
        """验证输出目录（可以不存在但父目录应可创建）"""
        if not path:
            return "输出目录不能为空"

        parent = os.path.dirname(path) or "."
        if not os.path.exists(parent):
            return f"输出目录的父目录不存在: {parent}"
        return None

    def validate_api_key(self, key: str) -> Optional[str]:
        """验证API key格式（sk-...）"""
        if not key:
            return "API key不能为空"
        if not key.startswith("sk-"):
            return "OpenAI API key应以 sk- 开头"
        return None

    def _get_suggested_path(self, relative_path: str) -> str:
        """获取建议路径（相对于项目根目录）"""
        return os.path.join(self.project_root, relative_path)

    def run_wizard(self) -> Dict[str, Any]:
        """
        运行完整的配置向导流程

        Returns:
            包含所有配置的字典
        """
        self._print_header("合规差距扫描台账 - 配置向导")
        print("""
本向导将帮助您完成项目配置。
您可以通过交互式问答设置法规目录、院内数据路径、
向量模型等参数，配置将保存为 config.yaml 文件。
        """)

        total_steps = 7

        # ========== 步骤 1: 法规目录 ==========
        self._print_step(1, total_steps, "设置法规文件目录")
        suggested_regulation_dir = self._get_suggested_path("data/regulations/")
        self.answers["regulation_dir"] = self._ask_question(
            "请输入法规文件目录路径",
            default=suggested_regulation_dir,
            validator=self.validate_directory,
        )

        # ========== 步骤 2: 院内数据文件 ==========
        self._print_step(2, total_steps, "设置院内运行数据文件")
        suggested_data_file = self._get_suggested_path("data/sample_hospital_metrics.json")
        self.answers["data_source"] = self._ask_question(
            "请输入院内运行数据文件路径 (JSON/CSV)",
            default=suggested_data_file,
            validator=self.validate_file,
        )

        # ========== 步骤 3: 输出目录 ==========
        self._print_step(3, total_steps, "设置输出目录")
        suggested_output_dir = self._get_suggested_path("output/")
        self.answers["output_dir"] = self._ask_question(
            "请输入输出目录路径",
            default=suggested_output_dir,
            validator=self.validate_output_dir,
        )

        # ========== 步骤 4: 是否使用 OpenAI API ==========
        self._print_step(4, total_steps, "OpenAI API 配置")
        use_openai = self._ask_yes_no(
            "是否使用 OpenAI API（用于增强 RAG 检索效果）？",
            default=False,
        )
        self.answers["use_openai"] = use_openai

        if use_openai:
            self.answers["openai_api_key"] = self._ask_question(
                "请输入 OpenAI API Key",
                default="",
                validator=self.validate_api_key,
            )
        else:
            self.answers["openai_api_key"] = None

        # ========== 步骤 5: 向量模型选择 ==========
        self._print_step(5, total_steps, "选择向量模型")
        print("向量模型用于将法规条款转换为向量，支持语义相似度检索。")
        selected_model = self._ask_choice(
            "请选择 Sentence Transformers 模型：",
            self.VECTOR_MODEL_OPTIONS,
            default_index=0,
        )
        self.answers["sentence_transformers_model"] = selected_model[0]

        # ========== 步骤 6: 日志级别 ==========
        self._print_step(6, total_steps, "设置日志级别")
        selected_log_level = self._ask_choice(
            "请选择日志级别：",
            self.LOG_LEVEL_OPTIONS,
            default_index=1,
        )
        self.answers["log_level"] = selected_log_level[0]

        # ========== 步骤 7: Chroma 向量数据库路径 ==========
        self._print_step(7, total_steps, "设置向量数据库路径")
        suggested_chroma_dir = self._get_suggested_path("config/chroma_db")
        self.answers["chroma_persist_directory"] = self._ask_question(
            "请输入 Chroma 向量数据库持久化目录",
            default=suggested_chroma_dir,
            validator=self.validate_directory,
        )

        return self.answers

    def generate_config(self, output_path: Optional[str] = None) -> str:
        """
        根据用户回答生成 config.yaml 文件

        Args:
            output_path: 输出文件路径，默认保存到项目根目录的 config.yaml

        Returns:
            生成的配置文件路径
        """
        if not self.answers:
            raise SetupWizardError("请先运行 run_wizard() 方法")

        if output_path is None:
            output_path = os.path.join(self.project_root, "config.yaml")

        # 确保输出目录存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        # 生成配置内容
        config_content = self._build_config_content()

        # 写入文件
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(config_content)

        print(f"\n✅ 配置文件已生成: {output_path}")
        return output_path

    def _build_config_content(self) -> str:
        """构建配置内容"""
        answers = self.answers

        # 基本配置
        regulation_dir = answers.get("regulation_dir", "data/regulations/")
        data_source = answers.get("data_source", "data/sample_hospital_metrics.json")
        output_dir = answers.get("output_dir", "output/")

        # API 配置
        openai_api_key = answers.get("openai_api_key")
        use_openai = answers.get("use_openai", False)

        # 向量模型配置
        sentence_transformers_model = answers.get(
            "sentence_transformers_model", "all-MiniLM-L6-v2"
        )

        # 日志配置
        log_level = answers.get("log_level", "INFO")

        # Chroma 配置
        chroma_persist_directory = answers.get(
            "chroma_persist_directory", "config/chroma_db"
        )

        # 构建 YAML 内容
        lines = [
            "# 合规差距扫描台账配置文件",
            "# 由 setup_wizard.py 自动生成",
            "# " + "=" * 50,
            "",
            "# ============ 业务配置 ============",
            f"regulation_dir: {regulation_dir}",
            f"data_source: {data_source}",
            f"output_dir: {output_dir}",
            "",
            "# ============ 向量数据库配置 ============",
            "vector_db:",
            f"  persist_directory: {chroma_persist_directory}",
            "  collection_name: regulation_clauses",
            "",
            "# ============ RAG 检索配置 ============",
            "rag:",
            f"  model_name: {sentence_transformers_model}",
            "  top_k: 5",
            "  use_bm25_fallback: true",
            "",
            "# ============ 日志配置 ============",
            "logging:",
            f"  level: {log_level}",
            '  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"',
            "  file_path: null",
        ]

        # 如果用户提供了 OpenAI API key，添加到配置
        if use_openai and openai_api_key:
            lines.extend([
                "",
                "# ============ OpenAI API 配置 ============",
                "# 请在 .env 文件中设置 OPENAI_API_KEY",
                "# export OPENAI_API_KEY=your-key-here",
            ])

        lines.extend([
            "",
            "# ============ 阈值覆盖规则（可选） ============",
            "# 以下配置会覆盖从法规中提取的默认阈值",
            "# threshold_overrides:",
            "#   - metric_name: \"床位使用率\"",
            "#     threshold: 85.0",
            "#     operator: \">=\"",
            "#     department: null",
        ])

        return "\n".join(lines) + "\n"

    def validate_paths(self) -> tuple[bool, List[str]]:
        """
        验证配置的路径是否有效

        Returns:
            (is_valid, error_messages) 元组
        """
        errors = []

        # 检查法规目录
        regulation_dir = self.answers.get("regulation_dir")
        if regulation_dir:
            if not os.path.exists(regulation_dir):
                errors.append(f"法规目录不存在: {regulation_dir}")
            elif not os.path.isdir(regulation_dir):
                errors.append(f"法规路径不是目录: {regulation_dir}")
        else:
            errors.append("法规目录未设置")

        # 检查数据文件
        data_source = self.answers.get("data_source")
        if data_source:
            if not os.path.exists(data_source):
                # 数据文件可以不存在（用户可能之后提供）
                pass  # 不作为错误
            elif not os.path.isfile(data_source):
                errors.append(f"数据文件路径不是文件: {data_source}")
        else:
            errors.append("院内数据文件未设置")

        # 检查输出目录父目录
        output_dir = self.answers.get("output_dir")
        if output_dir:
            parent = os.path.dirname(output_dir) or "."
            if not os.path.exists(parent):
                errors.append(f"输出目录的父目录不存在: {parent}")

        # 检查 Chroma 目录父目录
        chroma_dir = self.answers.get("chroma_persist_directory")
        if chroma_dir:
            parent = os.path.dirname(chroma_dir) or "."
            if not os.path.exists(parent):
                errors.append(f"Chroma目录的父目录不存在: {parent}")

        return (len(errors) == 0, errors)

    def run(self) -> int:
        """
        运行完整流程：提问 → 验证 → 生成配置

        Returns:
            0 表示成功，1 表示失败
        """
        try:
            # 运行向导
            self.run_wizard()

            # 验证路径
            print("\n" + "-" * 60)
            print("验证配置路径...")
            is_valid, errors = self.validate_paths()

            if not is_valid:
                print("\n⚠️  警告：以下路径存在问题：")
                for error in errors:
                    print(f"  - {error}")
                print("\n配置文件仍会生成，但建议您稍后检查这些路径。")

            # 生成配置文件
            config_path = self.generate_config()

            # 打印摘要
            print("\n" + "-" * 60)
            print("配置摘要：")
            print(f"  法规目录: {self.answers.get('regulation_dir')}")
            print(f"  数据文件: {self.answers.get('data_source')}")
            print(f"  输出目录: {self.answers.get('output_dir')}")
            print(f"  向量模型: {self.answers.get('sentence_transformers_model')}")
            print(f"  日志级别: {self.answers.get('log_level')}")
            print(f"  OpenAI API: {'已配置' if self.answers.get('use_openai') else '未使用'}")

            print("\n" + "-" * 60)
            print("下一步：")
            print(f"  1. 如需使用 OpenAI API，请在项目根目录创建 .env 文件：")
            print(f"     echo OPENAI_API_KEY=your-key >> .env")
            print(f"  2. 运行扫描：")
            print(f"     python -m src scan -c {config_path} -r {self.answers.get('regulation_dir')} -d {self.answers.get('data_source')}")

            return 0

        except SetupWizardError as e:
            print(f"\n❌ 配置向导错误: {e}")
            return 1
        except Exception as e:
            print(f"\n❌ 未知错误: {e}")
            import traceback
            traceback.print_exc()
            return 1


def main():
    """命令行入口"""
    import argparse

    parser = argparse.ArgumentParser(
        description="合规差距扫描台账 - 交互式配置向导"
    )
    parser.add_argument(
        "--output", "-o",
        help="配置文件输出路径（默认保存为 config.yaml）",
        dest="output_path",
    )
    parser.add_argument(
        "--project-root", "-p",
        help="项目根目录路径",
        dest="project_root",
    )

    args = parser.parse_args()

    wizard = SetupWizard(project_root=args.project_root)
    exit_code = wizard.run()

    sys.exit(exit_code)


if __name__ == "__main__":
    main()