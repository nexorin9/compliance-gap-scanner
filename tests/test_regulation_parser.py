"""
法规解析引擎测试
"""

import os
import json
import tempfile
import pytest
from src.regulation_parser import (
    RegulationParser,
    Regulation,
    Clause,
    parse_regulation,
    extract_clauses_from_file,
    RegulationParseError
)


class TestRegulationParser:
    """RegulationParser 测试类"""

    def setup_method(self):
        """每个测试方法前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.parser = RegulationParser()

    def teardown_method(self):
        """清理临时文件"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_parse_simple_text_file(self):
        """测试解析简单文本文件"""
        content = """医院管理条例

第1条　为加强医院管理，提高医疗服务质量，制定本条例。

第2条　医院应当坚持以患者为中心，提供安全、有效、便捷的医疗服务。

第3条　医院应当加强医疗质量管理，建立健全医疗质量管理制度。"""

        file_path = os.path.join(self.temp_dir, "test_regulation.txt")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        regulation = self.parser.parse_file(file_path)

        assert regulation.name == "test_regulation"
        assert len(regulation.clauses) == 3
        assert regulation.clauses[0].clause_number == "第1条"
        assert "医院管理" in regulation.clauses[0].content
        assert regulation.clauses[1].clause_number == "第2条"
        assert regulation.clauses[2].clause_number == "第3条"

    def test_parse_markdown_file(self):
        """测试解析 Markdown 文件"""
        content = """# 三级医院评审标准

## 第一章  总则

第1条　为加强医院评审工作，制定本标准。

第2条　三级医院应当符合下列条件：
- 床位设置不低于500张
- 卫技人员比例不低于1:1.2
- 年门诊量不低于50万人次

第3条　医院感染管理应符合国家相关标准。"""

        file_path = os.path.join(self.temp_dir, "grade_review.md")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        regulation = self.parser.parse_file(file_path)

        assert regulation.name == "grade_review"
        assert len(regulation.clauses) == 3

    def test_clean_content(self):
        """测试内容清洗"""
        content = """第1条　测试条款　　内容

第2条　第二条款"""

        clauses = self.parser._extract_clauses(content)
        assert len(clauses) == 2
        # 验证多余空格已被去除
        assert "　　" not in clauses[0].content

    def test_extract_keywords(self):
        """测试关键词提取"""
        text = "医院应当配备不少于50张病床，床位使用率不低于90%，平均住院日不超过10天"
        keywords = self.parser._extract_keywords(text)

        assert len(keywords) > 0
        # 验证关键词包含相关词汇
        keyword_str = " ".join(keywords)
        assert "床位" in keyword_str or "病床" in keyword_str or "住院" in keyword_str

    def test_clause_to_dict(self):
        """测试 Clause to_dict 方法"""
        clause = Clause(
            clause_number="第1条",
            title="测试标题",
            content="测试内容",
            keywords=["关键词1", "关键词2"]
        )
        d = clause.to_dict()

        assert d["clause_number"] == "第1条"
        assert d["title"] == "测试标题"
        assert d["content"] == "测试内容"
        assert d["keywords"] == ["关键词1", "关键词2"]

    def test_save_and_load_regulation(self):
        """测试法规保存和加载"""
        regulation = Regulation(
            name="测试法规",
            source="测试机构",
            published_date="2024-01-01",
            file_path="/test/path",
            clauses=[
                Clause(clause_number="第1条", title="总则", content="测试内容", keywords=["测试"])
            ]
        )

        json_path = os.path.join(self.temp_dir, "regulation.json")
        self.parser.save_regulation(regulation, json_path)

        loaded = self.parser.load_regulation(json_path)

        assert loaded.name == "测试法规"
        assert loaded.source == "测试机构"
        assert loaded.published_date == "2024-01-01"
        assert len(loaded.clauses) == 1
        assert loaded.clauses[0].clause_number == "第1条"

    def test_file_not_found_error(self):
        """测试文件不存在错误"""
        with pytest.raises(RegulationParseError) as exc_info:
            self.parser.parse_file("/nonexistent/file.txt")

        assert "文件不存在" in str(exc_info.value)

    def test_unsupported_format_error(self):
        """测试不支持的格式错误"""
        file_path = os.path.join(self.temp_dir, "test.xls")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("test")

        with pytest.raises(RegulationParseError) as exc_info:
            self.parser.parse_file(file_path)

        assert "不支持的文件格式" in str(exc_info.value)

    def test_parse_chinese_clause_numbers(self):
        """测试中文数字条款编号"""
        content = """第1条　第一条内容
第12条　第十二条内容
第123条　第一百二十三条内容
第一章　第一章内容"""

        clauses = self.parser._extract_clauses(content)
        assert len(clauses) == 4
        assert clauses[0].clause_number == "第1条"
        assert clauses[2].clause_number == "第123条"

    def test_convenience_functions(self):
        """测试便捷函数"""
        content = "第1条　测试内容"

        file_path = os.path.join(self.temp_dir, "test.txt")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        # 测试 parse_regulation
        regulation = parse_regulation(file_path)
        assert regulation.name == "test"
        assert len(regulation.clauses) == 1

        # 测试 extract_clauses_from_file
        clauses = extract_clauses_from_file(file_path)
        assert len(clauses) == 1
        assert clauses[0]["clause_number"] == "第1条"


class TestClauseExtraction:
    """条款提取专项测试"""

    def setup_method(self):
        self.parser = RegulationParser()

    def test_clause_with_title_separated_by_colon(self):
        """测试以冒号分隔标题的条款"""
        content = "第1条　床位设置：医院应当设置不少于100张病床"
        clauses = self.parser._extract_clauses(content)

        assert len(clauses) == 1
        assert clauses[0].title == "床位设置"
        assert "医院应当设置不少于100张病床" in clauses[0].content

    def test_clause_with_long_content(self):
        """测试长条款内容"""
        content = "第1条　" + "这是很长的条款内容。" * 50
        clauses = self.parser._extract_clauses(content)

        assert len(clauses) == 1
        assert len(clauses[0].content) > 100

    def test_clause_multiline_content(self):
        """测试多行条款内容"""
        content = """第1条　这是第一行内容

这是第二行内容

这是第三行内容"""

        clauses = self.parser._extract_clauses(content)

        assert len(clauses) == 1
        # 多行内容应该被合并
        assert "第一行" in clauses[0].content
        assert "第二行" in clauses[0].content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])