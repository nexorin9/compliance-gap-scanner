"""
配置管理模块测试
"""

import os
import sys
import tempfile
import json

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import (
    ConfigManager,
    ComplianceGapScannerSettings,
    ConfigValidationError,
    load_config,
    get_config_manager,
    VectorDBConfig,
    RAGConfig,
    LoggingConfig,
    ThresholdOverride
)


class TestComplianceGapScannerSettings:
    """测试配置类"""

    def test_default_values(self):
        """测试默认值"""
        config = ComplianceGapScannerSettings()
        assert config.regulation_dir == "data/regulations/"
        assert config.data_source == "data/sample_hospital_metrics.json"
        assert config.output_dir == "output/"
        assert config.sentence_transformers_model == "all-MiniLM-L6-v2"
        assert config.log_level == "INFO"

    def test_threshold_override_validation(self):
        """测试阈值覆盖规则验证"""
        config = ComplianceGapScannerSettings()

        # 有效的阈值覆盖
        override = ThresholdOverride(
            metric_name="床位使用率",
            threshold=85.0,
            operator=">=",
            department=None
        )
        config.threshold_overrides = [override]

        # 无效的操作符应该抛出异常
        invalid_override = ThresholdOverride(
            metric_name="测试指标",
            threshold=10.0,
            operator="invalid",
            department=None
        )
        config.threshold_overrides = [invalid_override]

        try:
            config.validate_config()
            assert False, "应该抛出异常"
        except ConfigValidationError as e:
            assert "无效的操作符" in str(e)


class TestConfigManager:
    """测试配置管理器"""

    def test_load_without_yaml(self):
        """测试仅从环境变量加载配置"""
        manager = ConfigManager()
        config = manager.load()

        assert config.regulation_dir == "data/regulations/"
        assert isinstance(config, ComplianceGapScannerSettings)

    def test_load_with_yaml(self):
        """测试从 YAML 文件加载配置"""
        yaml_content = """
regulation_dir: test_regulations/
data_source: test_data.json
output_dir: test_output/
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            manager = ConfigManager(config_path=yaml_path)
            config = manager.load()

            assert config.regulation_dir == "test_regulations/"
            assert config.data_source == "test_data.json"
            assert config.output_dir == "test_output/"
        finally:
            os.unlink(yaml_path)

    def test_save_yaml_example(self):
        """测试生成 YAML 配置示例"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            example_path = f.name

        try:
            manager = ConfigManager()
            manager.save_yaml_example(example_path)

            # 验证文件存在且非空
            assert os.path.exists(example_path)
            assert os.path.getsize(example_path) > 0

            # 验证内容
            with open(example_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "regulation_dir" in content
                assert "vector_db" in content
                assert "rag" in content
        finally:
            if os.path.exists(example_path):
                os.unlink(example_path)

    def test_to_dict(self):
        """测试配置转字典"""
        manager = ConfigManager()
        config = manager.load()
        config_dict = manager.to_dict()

        assert isinstance(config_dict, dict)
        assert "regulation_dir" in config_dict
        assert "data_source" in config_dict
        assert "output_dir" in config_dict


class TestLoadConfig:
    """测试便捷函数"""

    def test_load_config(self):
        """测试 load_config 函数"""
        config = load_config()
        assert isinstance(config, ComplianceGapScannerSettings)

    def test_get_config_manager(self):
        """测试 get_config_manager 函数"""
        manager1 = get_config_manager()
        manager2 = get_config_manager()
        assert manager1 is manager2  # 应该返回同一个实例


class TestVectorDBConfig:
    """测试向量数据库配置"""

    def test_default_values(self):
        """测试默认值"""
        config = VectorDBConfig()
        assert config.persist_directory == "config/chroma_db"
        assert config.collection_name == "regulation_clauses"


class TestRAGConfig:
    """测试 RAG 配置"""

    def test_default_values(self):
        """测试默认值"""
        config = RAGConfig()
        assert config.model_name == "all-MiniLM-L6-v2"
        assert config.top_k == 5
        assert config.use_bm25_fallback is True


class TestLoggingConfig:
    """测试日志配置"""

    def test_default_values(self):
        """测试默认值"""
        config = LoggingConfig()
        assert config.level == "INFO"
        assert config.file_path is None


def run_tests():
    """运行所有测试"""
    import traceback

    test_classes = [
        TestComplianceGapScannerSettings,
        TestConfigManager,
        TestLoadConfig,
        TestVectorDBConfig,
        TestRAGConfig,
        TestLoggingConfig
    ]

    total = 0
    passed = 0
    failed = 0

    for test_class in test_classes:
        print(f"\n{'='*60}")
        print(f"测试类: {test_class.__name__}")
        print('='*60)

        instance = test_class()
        for method_name in dir(instance):
            if method_name.startswith("test_"):
                total += 1
                method = getattr(instance, method_name)
                try:
                    method()
                    print(f"  ✓ {method_name}")
                    passed += 1
                except Exception as e:
                    print(f"  ✗ {method_name}: {e}")
                    traceback.print_exc()
                    failed += 1

    print(f"\n{'='*60}")
    print(f"测试结果: {passed}/{total} 通过")
    if failed > 0:
        print(f"失败: {failed}")
    print('='*60)

    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)