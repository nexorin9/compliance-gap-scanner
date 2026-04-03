"""
指标口径配置工具测试
"""

import json
import os
import sys
import pytest
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from metric_mapper import MetricMapper, MetricMapping, normalize_metric_name, batch_normalize


class TestMetricMapper:
    """测试 MetricMapper 类"""

    @pytest.fixture
    def mapper(self):
        """创建 MetricMapper 实例"""
        return MetricMapper()

    def test_get_canonical_name_exact_match(self, mapper):
        """测试精确匹配"""
        # 标准名称直接返回
        assert mapper.get_canonical_name("床位使用率") == "床位使用率"
        assert mapper.get_canonical_name("平均住院日") == "平均住院日"

    def test_get_canonical_name_alias_match(self, mapper):
        """测试别名匹配"""
        # 别名应映射到标准名称
        assert mapper.get_canonical_name("床位利用率") == "床位使用率"
        assert mapper.get_canonical_name("平均住院天数") == "平均住院日"
        assert mapper.get_canonical_name("手术例数") == "手术量"
        assert mapper.get_canonical_name("门诊人次") == "门诊量"

    def test_get_canonical_name_no_match(self, mapper):
        """测试未匹配情况"""
        # 完全未知的名称应返回原值
        result = mapper.get_canonical_name("完全不存在的指标名")
        assert result == "完全不存在的指标名"

    def test_get_canonical_name_fuzzy_match(self, mapper):
        """测试模糊匹配"""
        # 模糊匹配相似的名称
        result = mapper.get_canonical_name("床位使用率XYZ")
        # 应该能匹配到床位使用率（如果相似度够高）
        assert result in ["床位使用率", "床位使用率XYZ"]

    def test_add_mapping(self, mapper):
        """测试添加自定义映射"""
        initial_count = len(mapper._alias_to_canonical)
        mapper.add_mapping("新指标名", "标准指标", "测试说明")
        assert len(mapper._alias_to_canonical) == initial_count + 1
        assert mapper.get_canonical_name("新指标名") == "标准指标"

    def test_add_mapping_duplicate(self, mapper):
        """测试添加重复映射"""
        mapper.add_mapping("测试指标", "标准指标")
        # 添加相同别名应该更新映射
        mapper.add_mapping("测试指标", "另一个标准")
        assert mapper.get_canonical_name("测试指标") == "另一个标准"

    def test_remove_mapping(self, mapper):
        """测试移除映射"""
        mapper.add_mapping("待移除指标", "标准指标")
        assert mapper.get_canonical_name("待移除指标") == "标准指标"

        # 移除映射
        result = mapper.remove_mapping("待移除指标")
        assert result is True
        # 移除后应返回原值
        assert mapper.get_canonical_name("待移除指标") == "待移除指标"

    def test_remove_predefined_mapping_fails(self, mapper):
        """测试无法移除预置映射"""
        # 床位利用率是预置映射
        result = mapper.remove_mapping("床位利用率")
        assert result is False
        # 映射仍然存在
        assert mapper.get_canonical_name("床位利用率") == "床位使用率"

    def test_fuzzy_match(self, mapper):
        """测试模糊匹配"""
        matches = mapper.fuzzy_match("床位使用率", threshold=0.6)
        assert len(matches) > 0
        # 应该能匹配到床位使用率本身
        metric_name, canonical, score = matches[0]
        assert canonical == "床位使用率"
        assert score > 0.6

    def test_fuzzy_match_with_threshold(self, mapper):
        """测试模糊匹配阈值"""
        # 高阈值下应该只返回精确或非常接近的匹配
        matches = mapper.fuzzy_match("床位使用率", threshold=0.99)
        # 至少应该找到精确匹配本身
        assert len(matches) > 0
        # 第一匹配应该是精确匹配（1.0）
        assert matches[0][2] == 1.0

    def test_get_all_canonical_names(self, mapper):
        """测试获取所有标准名称"""
        canonical_names = mapper.get_all_canonical_names()
        assert len(canonical_names) > 0
        assert "床位使用率" in canonical_names
        assert "平均住院日" in canonical_names
        assert "手术量" in canonical_names

    def test_get_aliases(self, mapper):
        """测试获取别名列表"""
        aliases = mapper.get_aliases("床位使用率")
        assert len(aliases) > 0
        assert "床位利用率" in aliases or "床位使用率" in aliases

    def test_get_mapping_stats(self, mapper):
        """测试映射统计"""
        stats = mapper.get_mapping_stats()
        assert stats["total_mappings"] > 0
        assert stats["predefined_mappings"] > 0
        assert stats["unique_canonical_names"] > 0
        assert len(stats["canonical_names"]) == stats["unique_canonical_names"]

    def test_get_all_mappings(self, mapper):
        """测试获取所有映射"""
        mappings = mapper.get_all_mappings()
        assert len(mappings) > 0
        assert all(isinstance(m, MetricMapping) for m in mappings)

    def test_clear_manual_mappings(self, mapper):
        """测试清除手动映射"""
        mapper.add_mapping("临时指标1", "标准1")
        mapper.add_mapping("临时指标2", "标准2")

        initial_manual_count = sum(
            1 for m in mapper.get_all_mappings() if m.source == "manual"
        )
        assert initial_manual_count >= 2

        mapper.clear_manual_mappings()

        after_manual_count = sum(
            1 for m in mapper.get_all_mappings() if m.source == "manual"
        )
        assert after_manual_count == 0


class TestMetricMappingSaveLoad:
    """测试映射保存和加载"""

    @pytest.fixture
    def mapper(self):
        """创建 MetricMapper 实例"""
        return MetricMapper()

    @pytest.fixture
    def temp_mapping_file(self, tmp_path):
        """创建临时映射文件"""
        filepath = tmp_path / "test_mappings.json"
        return str(filepath)

    def test_save_and_load_mappings(self, mapper, temp_mapping_file):
        """测试保存和加载映射"""
        # 添加自定义映射
        mapper.add_mapping("测试别名1", "标准名称1", "测试说明1")
        mapper.add_mapping("测试别名2", "标准名称2", "测试说明2")

        # 保存
        manual_mappings = [m for m in mapper.get_all_mappings() if m.source == "manual"]
        mapper.save_mappings(temp_mapping_file, manual_mappings)

        # 文件应存在
        assert os.path.exists(temp_mapping_file)

        # 新建 mapper 并加载
        new_mapper = MetricMapper()
        loaded = new_mapper.load_mappings(temp_mapping_file)

        assert len(loaded) >= 2

        # 验证映射已加载
        assert new_mapper.get_canonical_name("测试别名1") == "标准名称1"
        assert new_mapper.get_canonical_name("测试别名2") == "标准名称2"

    def test_load_mappings_file_not_exists(self, mapper):
        """测试加载不存在的文件"""
        result = mapper.load_mappings("不存在的文件路径.json")
        assert result == []

    def test_load_mappings_from_json_file(self, mapper, tmp_path):
        """测试从项目内置 JSON 文件加载"""
        # 尝试加载 data/metric_mappings.json
        data_file = Path(__file__).parent.parent / "data" / "metric_mappings.json"
        if data_file.exists():
            mapper.load_mappings(str(data_file))
            # 应该能匹配到映射文件中的别名
            assert mapper.get_canonical_name("床位利用率") == "床位使用率"


class TestConvenienceFunctions:
    """测试便捷函数"""

    def test_normalize_metric_name(self):
        """测试便捷标准化函数"""
        # 精确匹配
        assert normalize_metric_name("床位使用率") == "床位使用率"
        # 别名匹配
        assert normalize_metric_name("床位利用率") == "床位使用率"

    def test_batch_normalize(self):
        """测试批量标准化"""
        names = ["床位利用率", "平均住院天数", "手术例数", "未知指标"]
        results = batch_normalize(names)

        assert results[0] == "床位使用率"
        assert results[1] == "平均住院日"
        assert results[2] == "手术量"
        assert results[3] == "未知指标"


class TestMetricMappingClass:
    """测试 MetricMapping 数据类"""

    def test_to_dict(self):
        """测试转为字典"""
        mapping = MetricMapping(
            alias="测试别名",
            canonical_name="标准名称",
            source="manual",
            description="测试说明"
        )

        d = mapping.to_dict()
        assert d["alias"] == "测试别名"
        assert d["canonical_name"] == "标准名称"
        assert d["source"] == "manual"
        assert d["description"] == "测试说明"

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "alias": "别名",
            "canonical_name": "标准",
            "source": "predefined",
            "description": "说明"
        }

        mapping = MetricMapping.from_dict(data)
        assert mapping.alias == "别名"
        assert mapping.canonical_name == "标准"
        assert mapping.source == "predefined"
        assert mapping.description == "说明"


class TestEdgeCases:
    """测试边缘情况"""

    @pytest.fixture
    def mapper(self):
        return MetricMapper()

    def test_empty_string(self, mapper):
        """测试空字符串"""
        result = mapper.get_canonical_name("")
        assert result == ""

    def test_special_characters(self, mapper):
        """测试特殊字符"""
        # 应该能正常处理，不会抛出异常
        result = mapper.get_canonical_name("指标@#$%")
        assert isinstance(result, str)

    def test_very_long_name(self, mapper):
        """测试很长的名称"""
        long_name = "a" * 1000
        result = mapper.get_canonical_name(long_name)
        assert isinstance(result, str)

    def test_unicode_characters(self, mapper):
        """测试Unicode字符"""
        result = mapper.get_canonical_name("床位使用率≥90%")
        assert isinstance(result, str)

    def test_fuzzy_match_empty_string(self, mapper):
        """测试空字符串模糊匹配"""
        matches = mapper.fuzzy_match("", threshold=0.6)
        assert isinstance(matches, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])