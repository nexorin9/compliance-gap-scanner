"""
测试配置向导模块
"""

import os
import json
import tempfile
import pytest
from pathlib import Path

# 确保可以导入项目模块
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.setup_wizard import SetupWizard, SetupWizardError


class TestSetupWizard:
    """测试 SetupWizard 类"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录用于测试"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def wizard(self, temp_dir):
        """创建 SetupWizard 实例"""
        return SetupWizard(project_root=temp_dir)

    def test_init(self, temp_dir):
        """测试初始化"""
        wizard = SetupWizard(project_root=temp_dir)
        assert wizard.project_root == temp_dir
        assert wizard.answers == {}

    def test_init_default(self):
        """测试默认初始化（使用当前工作目录）"""
        wizard = SetupWizard()
        assert wizard.project_root == os.getcwd()

    def test_validate_path_exists(self, wizard):
        """测试路径验证（存在性）"""
        # 空路径应该返回错误
        assert wizard.validate_path_exists("") == "路径不能为空"

        # 非空路径应该返回 None（不做额外验证）
        assert wizard.validate_path_exists("/some/path") is None

    def test_validate_directory(self, wizard, temp_dir):
        """测试目录验证"""
        # 不存在的路径应该返回 None（向导中不强制要求目录已存在）
        new_dir = os.path.join(temp_dir, "new_dir")
        assert wizard.validate_directory(new_dir) is None

        # 存在且是目录应该返回 None
        assert wizard.validate_directory(temp_dir) is None

        # 存在但不是目录应该返回错误
        file_path = os.path.join(temp_dir, "test_file.txt")
        with open(file_path, "w") as f:
            f.write("test")
        error = wizard.validate_directory(file_path)
        assert error is not None and "不是目录" in error

    def test_validate_file(self, wizard, temp_dir):
        """测试文件验证"""
        # 不存在的路径返回 None
        new_file = os.path.join(temp_dir, "new_file.txt")
        assert wizard.validate_file(new_file) is None

        # 存在且是文件应该返回 None
        file_path = os.path.join(temp_dir, "test_file.txt")
        with open(file_path, "w") as f:
            f.write("test")
        assert wizard.validate_file(file_path) is None

    def test_validate_output_dir(self, wizard, temp_dir):
        """测试输出目录验证"""
        # 有效路径：父目录存在
        valid_path = os.path.join(temp_dir, "output")
        os.makedirs(valid_path, exist_ok=True)
        assert wizard.validate_output_dir(valid_path) is None

        # 有效路径：temp_dir 本身存在，output 目录不存在但父目录(temp_dir)存在
        valid_path2 = os.path.join(temp_dir, "new_output_dir")
        assert wizard.validate_output_dir(valid_path2) is None

        # 无效路径（父目录不存在）
        invalid_path = os.path.join(temp_dir, "nonexistent_parent", "output")
        error = wizard.validate_output_dir(invalid_path)
        assert error is not None and "父目录不存在" in error

    def test_validate_api_key(self, wizard):
        """测试 API key 验证"""
        # 空值返回错误
        assert wizard.validate_api_key("") == "API key不能为空"

        # 非 sk- 开头返回错误
        assert wizard.validate_api_key("invalid-key") == "OpenAI API key应以 sk- 开头"

        # 有效的 sk- 开头返回 None
        assert wizard.validate_api_key("sk-1234567890") is None

    def test_get_suggested_path(self, wizard, temp_dir):
        """测试建议路径生成"""
        result = wizard._get_suggested_path("data/regulations/")
        assert result == os.path.join(temp_dir, "data/regulations/")

    def test_build_config_content(self, wizard):
        """测试配置内容生成"""
        wizard.answers = {
            "regulation_dir": "/path/to/regulations",
            "data_source": "/path/to/data.json",
            "output_dir": "/path/to/output",
            "use_openai": True,
            "openai_api_key": "sk-1234567890",
            "sentence_transformers_model": "all-MiniLM-L6-v2",
            "log_level": "INFO",
            "chroma_persist_directory": "/path/to/chroma",
        }

        content = wizard._build_config_content()

        # 验证基本配置项
        assert "regulation_dir: /path/to/regulations" in content
        assert "data_source: /path/to/data.json" in content
        assert "output_dir: /path/to/output" in content
        assert "model_name: all-MiniLM-L6-v2" in content
        assert "level: INFO" in content

    def test_generate_config(self, wizard, temp_dir):
        """测试配置文件生成"""
        wizard.answers = {
            "regulation_dir": "/path/to/regulations",
            "data_source": "/path/to/data.json",
            "output_dir": "/path/to/output",
            "use_openai": False,
            "openai_api_key": None,
            "sentence_transformers_model": "all-MiniLM-L6-v2",
            "log_level": "INFO",
            "chroma_persist_directory": "/path/to/chroma",
        }

        config_path = os.path.join(temp_dir, "config.yaml")
        result = wizard.generate_config(config_path)

        assert result == config_path
        assert os.path.exists(config_path)

        with open(config_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "regulation_dir:" in content
            assert "data_source:" in content

    def test_generate_config_without_run_wizard(self, wizard):
        """测试未运行向导时生成配置应抛出异常"""
        with pytest.raises(SetupWizardError):
            wizard.generate_config()

    def test_validate_paths(self, wizard, temp_dir):
        """测试路径验证"""
        # 设置有效路径
        regulations_dir = temp_dir
        os.makedirs(os.path.join(temp_dir, "output"), exist_ok=True)

        wizard.answers = {
            "regulation_dir": regulations_dir,
            "data_source": os.path.join(temp_dir, "data.json"),
            "output_dir": os.path.join(temp_dir, "output"),
            "chroma_persist_directory": os.path.join(temp_dir, "chroma"),
        }

        is_valid, errors = wizard.validate_paths()
        # regulations_dir 存在，所以应该没有 regulation_dir 错误
        assert "法规目录不存在" not in " ".join(errors)

    def test_validate_paths_missing_regulation_dir(self, wizard):
        """测试缺少法规目录时的验证"""
        wizard.answers = {
            "regulation_dir": "",
            "data_source": "/path/to/data.json",
            "output_dir": "/path/to/output",
            "chroma_persist_directory": "/path/to/chroma",
        }

        is_valid, errors = wizard.validate_paths()
        assert not is_valid
        assert any("法规目录未设置" in e for e in errors)

    def test_vector_model_options(self, wizard):
        """测试向量模型选项"""
        assert len(wizard.VECTOR_MODEL_OPTIONS) == 3
        model_names = [opt[0] for opt in wizard.VECTOR_MODEL_OPTIONS]
        assert "all-MiniLM-L6-v2" in model_names
        assert "all-mpnet-base-v2" in model_names

    def test_log_level_options(self, wizard):
        """测试日志级别选项"""
        assert len(wizard.LOG_LEVEL_OPTIONS) == 4
        level_names = [opt[0] for opt in wizard.LOG_LEVEL_OPTIONS]
        assert "DEBUG" in level_names
        assert "INFO" in level_names
        assert "WARNING" in level_names
        assert "ERROR" in level_names


class TestSetupWizardIntegration:
    """测试 SetupWizard 集成功能"""

    @pytest.fixture
    def temp_project(self):
        """创建临时项目结构用于集成测试"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建法规目录
            regulations_dir = os.path.join(tmpdir, "data", "regulations")
            os.makedirs(regulations_dir)

            # 创建配置目录
            config_dir = os.path.join(tmpdir, "config")
            os.makedirs(config_dir)

            yield tmpdir, regulations_dir

    def test_full_workflow_simulation(self, temp_project):
        """模拟完整工作流程"""
        tmpdir, regulations_dir = temp_project

        wizard = SetupWizard(project_root=tmpdir)

        # 模拟用户回答
        wizard.answers = {
            "regulation_dir": regulations_dir,
            "data_source": os.path.join(tmpdir, "data", "metrics.json"),
            "output_dir": os.path.join(tmpdir, "output"),
            "use_openai": False,
            "openai_api_key": None,
            "sentence_transformers_model": "all-MiniLM-L6-v2",
            "log_level": "INFO",
            "chroma_persist_directory": os.path.join(tmpdir, "config", "chroma"),
        }

        # 生成配置
        config_path = os.path.join(tmpdir, "config.yaml")
        wizard.generate_config(config_path)

        # 验证配置已生成
        assert os.path.exists(config_path)

        with open(config_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert regulations_dir in content
            assert "all-MiniLM-L6-v2" in content
            assert "INFO" in content

        # 验证路径
        is_valid, errors = wizard.validate_paths()
        assert is_valid or len(errors) == 0  # 路径应该有效或只有非致命警告


if __name__ == "__main__":
    pytest.main([__file__, "-v"])