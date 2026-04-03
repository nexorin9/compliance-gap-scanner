"""
配置管理模块
支持 .env 文件和环境变量，以及 config.yaml 配置文件
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

# 尝试导入依赖
try:
    from pydantic import BaseModel, Field, field_validator
    from pydantic_settings import BaseSettings
    PYDANTIC_AVAILABLE = True
except ImportError:
    try:
        from pydantic import BaseModel, Field, field_validator
        from pydantic_settings import BaseSettings
        PYDANTIC_AVAILABLE = True
    except ImportError:
        PYDANTIC_AVAILABLE = False

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False


# ============ 异常定义 ============

class ConfigError(Exception):
    """配置错误异常"""
    pass


class ConfigValidationError(ConfigError):
    """配置验证错误"""
    pass


# ============ Pydantic 模型定义 ============

if PYDANTIC_AVAILABLE:
    class VectorDBConfig(BaseModel):
        """向量数据库配置"""
        persist_directory: str = "config/chroma_db"
        collection_name: str = "regulation_clauses"

    class RAGConfig(BaseModel):
        """RAG检索配置"""
        model_name: str = "all-MiniLM-L6-v2"
        top_k: int = 5
        use_bm25_fallback: bool = True

    class LoggingConfig(BaseModel):
        """日志配置"""
        level: str = "INFO"
        format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        file_path: Optional[str] = None

    class ThresholdOverride(BaseModel):
        """阈值覆盖规则"""
        metric_name: str
        threshold: float
        operator: str = ">="
        department: Optional[str] = None

    class ComplianceGapScannerSettings(BaseSettings):
        """合规差距扫描台账配置（Pydantic Settings）"""

        # OpenAI API配置
        openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")

        # Sentence Transformers配置
        sentence_transformers_model: str = Field(default="all-MiniLM-L6-v2", alias="SENTENCE_TRANSFORMERS_MODEL")

        # 向量数据库配置
        chroma_persist_directory: str = Field(default="config/chroma_db", alias="CHROMA_PERSIST_DIRECTORY")

        # 日志级别
        log_level: str = Field(default="INFO", alias="LOG_LEVEL")

        # RAG配置（从config.yaml读取时不通过环境变量）
        rag_config: Optional[RAGConfig] = None
        vector_db_config: Optional[VectorDBConfig] = None
        logging_config: Optional[LoggingConfig] = None

        # 业务配置（从config.yaml读取）
        regulation_dir: str = "data/regulations/"
        data_source: str = "data/sample_hospital_metrics.json"
        output_dir: str = "output/"

        # 阈值规则覆盖
        threshold_overrides: List[ThresholdOverride] = field(default_factory=list)

        class Config:
            env_file = ".env"
            env_file_encoding = "utf-8"
            extra = "ignore"

        @field_validator("log_level")
        @classmethod
        def validate_log_level(cls, v: str) -> str:
            valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
            if v.upper() not in valid_levels:
                raise ValueError(f"log_level must be one of {valid_levels}")
            return v.upper()

        def validate_config(self) -> bool:
            """验证配置完整性"""
            errors = []

            # 检查关键路径是否存在或可以创建
            if not self.regulation_dir:
                errors.append("regulation_dir 不能为空")

            if not self.data_source:
                errors.append("data_source 不能为空")

            # 验证阈值覆盖规则
            for override in self.threshold_overrides:
                if override.operator not in [">=", "<=", ">", "<", "==", "!="]:
                    errors.append(f"无效的操作符: {override.operator} (指标: {override.metric_name})")

            if errors:
                raise ConfigValidationError("\n".join(errors))

            return True

else:
    # 降级方案：使用简单dataclass
    @dataclass
    class VectorDBConfig:
        persist_directory: str = "config/chroma_db"
        collection_name: str = "regulation_clauses"

    @dataclass
    class RAGConfig:
        model_name: str = "all-MiniLM-L6-v2"
        top_k: int = 5
        use_bm25_fallback: bool = True

    @dataclass
    class LoggingConfig:
        level: str = "INFO"
        format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        file_path: Optional[str] = None

    @dataclass
    class ThresholdOverride:
        metric_name: str
        threshold: float
        operator: str = ">="
        department: Optional[str] = None

    @dataclass
    class ComplianceGapScannerSettings:
        """降级配置类（无Pydantic支持时）"""
        openai_api_key: Optional[str] = None
        sentence_transformers_model: str = "all-MiniLM-L6-v2"
        chroma_persist_directory: str = "config/chroma_db"
        log_level: str = "INFO"
        rag_config: Optional[RAGConfig] = None
        vector_db_config: Optional[VectorDBConfig] = None
        logging_config: Optional[LoggingConfig] = None
        regulation_dir: str = "data/regulations/"
        data_source: str = "data/sample_hospital_metrics.json"
        output_dir: str = "output/"
        threshold_overrides: List[ThresholdOverride] = field(default_factory=list)

        def validate_config(self) -> bool:
            """验证配置完整性"""
            errors = []

            if not self.regulation_dir:
                errors.append("regulation_dir 不能为空")

            if not self.data_source:
                errors.append("data_source 不能为空")

            for override in self.threshold_overrides:
                if override.operator not in [">=", "<=", ">", "<", "==", "!="]:
                    errors.append(f"无效的操作符: {override.operator} (指标: {override.metric_name})")

            if errors:
                raise ConfigValidationError("\n".join(errors))

            return True


# ============ 配置管理器 ============

class ConfigManager:
    """
    配置管理器
    支持从 .env 文件和环境变量读取配置，也支持从 config.yaml 读取
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器

        Args:
            config_path: config.yaml 文件路径（可选）
        """
        self.config_path = config_path
        self._config: Optional[ComplianceGapScannerSettings] = None
        self._yaml_config: Dict[str, Any] = {}

        # 尝试加载 YAML 配置
        if config_path and os.path.exists(config_path):
            self._load_yaml_config(config_path)

    def _load_yaml_config(self, config_path: str) -> None:
        """从 YAML 文件加载配置"""
        if not YAML_AVAILABLE:
            print("WARNING: pyyaml 未安装，无法读取 config.yaml，将仅使用环境变量配置")
            return

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                self._yaml_config = yaml.safe_load(f) or {}
        except Exception as e:
            print(f"WARNING: 读取 config.yaml 失败: {e}")
            self._yaml_config = {}

    def _merge_configs(self) -> ComplianceGapScannerSettings:
        """
        合并环境变量配置和 YAML 配置
        YAML 配置优先级高于默认值，但环境变量优先级最高
        """
        # 从环境变量创建配置
        if PYDANTIC_AVAILABLE:
            config = ComplianceGapScannerSettings()

            # 用 YAML 配置覆盖默认值
            if self._yaml_config:
                # 业务配置
                if "regulation_dir" in self._yaml_config:
                    config.regulation_dir = self._yaml_config["regulation_dir"]
                if "data_source" in self._yaml_config:
                    config.data_source = self._yaml_config["data_source"]
                if "output_dir" in self._yaml_config:
                    config.output_dir = self._yaml_config["output_dir"]

                # 向量数据库配置
                if "vector_db" in self._yaml_config:
                    vd = self._yaml_config["vector_db"]
                    config.vector_db_config = VectorDBConfig(
                        persist_directory=vd.get("persist_directory", "config/chroma_db"),
                        collection_name=vd.get("collection_name", "regulation_clauses")
                    )

                # RAG 配置
                if "rag" in self._yaml_config:
                    rg = self._yaml_config["rag"]
                    config.rag_config = RAGConfig(
                        model_name=rg.get("model_name", "all-MiniLM-L6-v2"),
                        top_k=rg.get("top_k", 5),
                        use_bm25_fallback=rg.get("use_bm25_fallback", True)
                    )

                # 日志配置
                if "logging" in self._yaml_config:
                    lg = self._yaml_config["logging"]
                    config.logging_config = LoggingConfig(
                        level=lg.get("level", "INFO"),
                        format=lg.get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
                        file_path=lg.get("file_path")
                    )

                # 阈值覆盖规则
                if "threshold_overrides" in self._yaml_config:
                    overrides = []
                    for ov in self._yaml_config["threshold_overrides"]:
                        overrides.append(ThresholdOverride(
                            metric_name=ov.get("metric_name", ""),
                            threshold=ov.get("threshold", 0.0),
                            operator=ov.get("operator", ">="),
                            department=ov.get("department")
                        ))
                    config.threshold_overrides = overrides

            return config

        else:
            # 降级方案
            env_vals = {
                "openai_api_key": os.getenv("OPENAI_API_KEY"),
                "sentence_transformers_model": os.getenv("SENTENCE_TRANSFORMERS_MODEL", "all-MiniLM-L6-v2"),
                "chroma_persist_directory": os.getenv("CHROMA_PERSIST_DIRECTORY", "config/chroma_db"),
                "log_level": os.getenv("LOG_LEVEL", "INFO"),
            }

            config = ComplianceGapScannerSettings(**env_vals)

            if self._yaml_config:
                if "regulation_dir" in self._yaml_config:
                    config.regulation_dir = self._yaml_config["regulation_dir"]
                if "data_source" in self._yaml_config:
                    config.data_source = self._yaml_config["data_source"]
                if "output_dir" in self._yaml_config:
                    config.output_dir = self._yaml_config["output_dir"]

            return config

    def load(self) -> ComplianceGapScannerSettings:
        """
        加载配置

        Returns:
            配置对象
        """
        self._config = self._merge_configs()
        return self._config

    def get_config(self) -> ComplianceGapScannerSettings:
        """
        获取配置（如果未加载则先加载）

        Returns:
            配置对象
        """
        if self._config is None:
            self._config = self._merge_configs()
        return self._config

    def validate(self) -> bool:
        """
        验证配置

        Returns:
            是否通过验证
        """
        config = self.get_config()
        return config.validate_config()

    def save_yaml_example(self, output_path: str) -> None:
        """
        保存示例 YAML 配置文件

        Args:
            output_path: 输出路径
        """
        example_config = {
            "# 合规差距扫描台账配置文件示例": None,
            "# 完整配置说明请参考 README.md": None,

            "# 业务配置" : None,
            "regulation_dir": "data/regulations/",
            "data_source": "data/sample_hospital_metrics.json",
            "output_dir": "output/",

            "# 向量数据库配置": None,
            "vector_db": {
                "persist_directory": "config/chroma_db",
                "collection_name": "regulation_clauses"
            },

            "# RAG 检索配置": None,
            "rag": {
                "model_name": "all-MiniLM-L6-v2",
                "top_k": 5,
                "use_bm25_fallback": True
            },

            "# 日志配置": None,
            "logging": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                "file_path": None  # 如需写入文件，设置为 "logs/scanner.log"
            },

            "# 阈值覆盖规则（可选）": None,
            "# 以下配置会覆盖从法规中提取的默认阈值": None,
            "threshold_overrides": [
                {
                    "metric_name": "床位使用率",
                    "threshold": 85.0,
                    "operator": ">=",
                    "department": None  # None 表示全局覆盖，指定科室名则只覆盖该科室
                }
            ]
        }

        with open(output_path, "w", encoding="utf-8") as f:
            if YAML_AVAILABLE:
                yaml.dump(example_config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
            else:
                # 降级：直接写入 JSON 格式
                json.dump(example_config, f, ensure_ascii=False, indent=2)

    def to_dict(self) -> Dict[str, Any]:
        """
        将配置转换为字典

        Returns:
            配置字典
        """
        config = self.get_config()

        if PYDANTIC_AVAILABLE:
            return config.model_dump(by_alias=True, exclude_none=True)
        else:
            result = {
                "openai_api_key": config.openai_api_key,
                "sentence_transformers_model": config.sentence_transformers_model,
                "chroma_persist_directory": config.chroma_persist_directory,
                "log_level": config.log_level,
                "regulation_dir": config.regulation_dir,
                "data_source": config.data_source,
                "output_dir": config.output_dir,
            }

            if config.rag_config:
                result["rag"] = {
                    "model_name": config.rag_config.model_name,
                    "top_k": config.rag_config.top_k,
                    "use_bm25_fallback": config.rag_config.use_bm25_fallback
                }

            if config.vector_db_config:
                result["vector_db"] = {
                    "persist_directory": config.vector_db_config.persist_directory,
                    "collection_name": config.vector_db_config.collection_name
                }

            if config.logging_config:
                result["logging"] = {
                    "level": config.logging_config.level,
                    "format": config.logging_config.format,
                    "file_path": config.logging_config.file_path
                }

            if config.threshold_overrides:
                result["threshold_overrides"] = [
                    {
                        "metric_name": ov.metric_name,
                        "threshold": ov.threshold,
                        "operator": ov.operator,
                        "department": ov.department
                    }
                    for ov in config.threshold_overrides
                ]

            return result


# ============ 便捷函数 ============

_default_config_manager: Optional[ConfigManager] = None


def get_config_manager(config_path: Optional[str] = None) -> ConfigManager:
    """
    获取全局配置管理器实例

    Args:
        config_path: config.yaml 文件路径

    Returns:
        ConfigManager 实例
    """
    global _default_config_manager

    if _default_config_manager is None or config_path is not None:
        _default_config_manager = ConfigManager(config_path)

    return _default_config_manager


def load_config(config_path: Optional[str] = None) -> ComplianceGapScannerSettings:
    """
    加载配置的统一入口

    Args:
        config_path: config.yaml 文件路径

    Returns:
        配置对象
    """
    manager = get_config_manager(config_path)
    return manager.load()


def get_rag_config() -> Dict[str, Any]:
    """
    获取 RAG 相关配置（用于兼容旧接口）

    Returns:
        RAG 配置字典
    """
    config = load_config()

    if PYDANTIC_AVAILABLE and config.rag_config:
        return {
            "model_name": config.rag_config.model_name,
            "top_k": config.rag_config.top_k,
            "use_bm25_fallback": config.rag_config.use_bm25_fallback
        }
    else:
        return {
            "model_name": config.sentence_transformers_model,
            "top_k": 5,
            "use_bm25_fallback": True
        }


def get_vector_db_config() -> Dict[str, Any]:
    """
    获取向量数据库配置（用于兼容旧接口）

    Returns:
        向量数据库配置字典
    """
    config = load_config()

    if PYDANTIC_AVAILABLE and config.vector_db_config:
        return {
            "persist_directory": config.vector_db_config.persist_directory,
            "collection_name": config.vector_db_config.collection_name
        }
    else:
        return {
            "persist_directory": config.chroma_persist_directory,
            "collection_name": "regulation_clauses"
        }


# ============ CLI 支持 ============

def create_config_parser():
    """创建配置相关的命令行参数解析器"""
    import argparse

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--config", "-c",
        help="配置文件路径 (config.yaml)",
        dest="config_path"
    )
    parser.add_argument(
        "--validate-config",
        action="store_true",
        help="仅验证配置是否正确"
    )
    parser.add_argument(
        "--generate-config-example",
        help="生成配置示例文件到指定路径",
        dest="generate_example"
    )

    return parser


if __name__ == "__main__":
    import sys

    parser = create_config_parser()
    args, _ = parser.parse_known_args()

    if args.generate_example:
        # 生成配置示例
        manager = ConfigManager()
        manager.save_yaml_example(args.generate_example)
        print(f"配置示例已生成: {args.generate_example}")
        sys.exit(0)

    # 加载并验证配置
    try:
        config = load_config(args.config_path)
        print("配置加载成功:")
        print(f"  法规目录: {config.regulation_dir}")
        print(f"  数据源: {config.data_source}")
        print(f"  输出目录: {config.output_dir}")
        print(f"  向量模型: {config.sentence_transformers_model}")
        print(f"  日志级别: {config.log_level}")

        if args.validate_config:
            config.validate_config()
            print("\n配置验证通过!")

    except ConfigValidationError as e:
        print(f"配置验证失败:\n{e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"配置加载失败: {e}", file=sys.stderr)
        sys.exit(1)