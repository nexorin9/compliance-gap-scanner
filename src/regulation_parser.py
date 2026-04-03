"""
法规解析引擎模块
支持 TXT/MD/DOCX/PDF 格式法规文件解析，自动提取条款编号、内容和关键指标
"""

import json
import re
import os
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any
from pathlib import Path

from .logger import get_logger, log_error_with_traceback
from .exceptions import RegulationParseError

# 获取模块日志记录器
logger = get_logger(__name__)


@dataclass
class Clause:
    """条款数据类"""
    clause_number: str  # 条款编号，如 "第12条"
    title: str  # 条款标题
    content: str  # 条款内容
    keywords: List[str] = field(default_factory=list)  # 关键词列表

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Regulation:
    """法规数据类"""
    name: str  # 法规名称
    source: str  # 来源/发布机构
    published_date: Optional[str] = None  # 发布日期
    file_path: str = ""  # 文件路径
    clauses: List[Clause] = field(default_factory=list)  # 条款列表

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "source": self.source,
            "published_date": self.published_date,
            "file_path": self.file_path,
            "clauses": [c.to_dict() for c in self.clauses]
        }


class RegulationParser:
    """法规文本解析器"""

    def __init__(self):
        self.current_regulation: Optional[Regulation] = None
        self.logger = get_logger(__name__)

    def parse_file(self, file_path: str) -> Regulation:
        """
        根据文件扩展名选择合适的解析方法

        Args:
            file_path: 法规文件路径

        Returns:
            Regulation 对象
        """
        self.logger.info(f"开始解析法规文件: {file_path}")

        if not os.path.exists(file_path):
            self.logger.error(f"文件不存在: {file_path}")
            raise RegulationParseError(
                message=f"法规文件不存在: {file_path}",
                file_path=file_path
            )

        ext = os.path.splitext(file_path)[1].lower()

        try:
            if ext in ['.txt', '.md']:
                result = self._parse_text_file(file_path)
            elif ext == '.pdf':
                result = self._parse_pdf_file(file_path)
            elif ext == '.docx':
                result = self._parse_docx_file(file_path)
            elif ext == '.json':
                result = self._parse_json_file(file_path)
            else:
                raise RegulationParseError(
                    message=f"不支持的文件格式: {ext}",
                    file_path=file_path,
                    file_format=ext
                )

            # 检查解析结果是否为空
            if not result.clauses:
                self.logger.warning(f"法规文件解析完成但未提取到条款: {file_path}")
                raise RegulationParseError(
                    message=f"法规文件解析完成但未提取到条款，内容可能不符合预期格式",
                    file_path=file_path,
                    file_format=ext,
                    details={"warning": "未提取到条款，请检查文件内容是否包含「第X条」格式的条款"}
                )

            self.logger.info(
                f"法规文件解析完成: {result.name}, "
                f"提取到 {len(result.clauses)} 条条款"
            )
            return result

        except RegulationParseError:
            raise
        except Exception as e:
            self.logger.error(f"解析法规文件时发生未知错误: {file_path}")
            log_error_with_traceback(self.logger, e, f"解析文件: {file_path}")
            raise RegulationParseError(
                message=f"解析法规文件失败: {e}",
                file_path=file_path,
                file_format=ext
            )

    def _parse_text_file(self, file_path: str) -> Regulation:
        """解析纯文本文件 (TXT/MD)"""
        self.logger.debug(f"解析文本文件: {file_path}")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError as e:
            raise RegulationParseError(
                message=f"文件编码错误，无法以UTF-8编码读取: {file_path}",
                file_path=file_path,
                file_format='.txt',
                details={"encoding_error": str(e)}
            )

        if not content or not content.strip():
            raise RegulationParseError(
                message=f"法规文件内容为空",
                file_path=file_path,
                file_format='.txt'
            )

        # 从文件名提取法规名称（不含扩展名）
        name = os.path.splitext(os.path.basename(file_path))[0]

        # 解析条款
        clauses = self._extract_clauses(content)

        regulation = Regulation(
            name=name,
            source="",
            file_path=file_path,
            clauses=clauses
        )
        self.current_regulation = regulation
        self.logger.debug(f"文本文件解析完成: {name}, 条款数: {len(clauses)}")
        return regulation

    def _parse_pdf_file(self, file_path: str) -> Regulation:
        """解析 PDF 文件"""
        self.logger.debug(f"解析PDF文件: {file_path}")
        try:
            import pdfplumber
        except ImportError:
            self.logger.error("pdfplumber 未安装")
            raise RegulationParseError(
                message="PDF解析库未安装",
                file_path=file_path,
                file_format='.pdf',
                details={"required_package": "pdfplumber", "install_command": "pip install pdfplumber"}
            )

        try:
            text_content = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
        except Exception as e:
            self.logger.error(f"PDF文件读取失败: {file_path}")
            raise RegulationParseError(
                message=f"PDF文件读取或解析失败，文件可能已损坏: {e}",
                file_path=file_path,
                file_format='.pdf',
                details={"pdf_error": str(e)}
            )

        content = "\n".join(text_content)

        if not content or not content.strip():
            raise RegulationParseError(
                message="PDF文件中未提取到文本内容，文件可能已加密或为扫描件图片",
                file_path=file_path,
                file_format='.pdf'
            )

        name = os.path.splitext(os.path.basename(file_path))[0]
        clauses = self._extract_clauses(content)

        regulation = Regulation(
            name=name,
            source="",
            file_path=file_path,
            clauses=clauses
        )
        self.current_regulation = regulation
        self.logger.debug(f"PDF文件解析完成: {name}, 条款数: {len(clauses)}")
        return regulation

    def _parse_docx_file(self, file_path: str) -> Regulation:
        """解析 DOCX 文件"""
        self.logger.debug(f"解析DOCX文件: {file_path}")
        try:
            from docx import Document
        except ImportError:
            self.logger.error("python-docx 未安装")
            raise RegulationParseError(
                message="DOCX解析库未安装",
                file_path=file_path,
                file_format='.docx',
                details={"required_package": "python-docx", "install_command": "pip install python-docx"}
            )

        try:
            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            content = "\n".join(paragraphs)
        except Exception as e:
            self.logger.error(f"DOCX文件读取失败: {file_path}")
            raise RegulationParseError(
                message=f"DOCX文件读取或解析失败，文件可能已损坏: {e}",
                file_path=file_path,
                file_format='.docx',
                details={"docx_error": str(e)}
            )

        if not content or not content.strip():
            raise RegulationParseError(
                message="DOCX文件中未提取到文本内容",
                file_path=file_path,
                file_format='.docx'
            )

        name = os.path.splitext(os.path.basename(file_path))[0]
        clauses = self._extract_clauses(content)

        regulation = Regulation(
            name=name,
            source="",
            file_path=file_path,
            clauses=clauses
        )
        self.current_regulation = regulation
        self.logger.debug(f"DOCX文件解析完成: {name}, 条款数: {len(clauses)}")
        return regulation

    def _parse_json_file(self, file_path: str) -> Regulation:
        """解析 JSON 格式的法规文件"""
        self.logger.debug(f"解析JSON文件: {file_path}")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON文件解析失败: {file_path}")
            raise RegulationParseError(
                message=f"JSON文件格式错误，无法解析: {e}",
                file_path=file_path,
                file_format='.json',
                details={"json_error": str(e)}
            )
        except UnicodeDecodeError as e:
            self.logger.error(f"文件编码错误: {file_path}")
            raise RegulationParseError(
                message=f"文件编码错误，无法以UTF-8编码读取: {file_path}",
                file_path=file_path,
                file_format='.json',
                details={"encoding_error": str(e)}
            )

        # 提取法规元数据
        name = data.get('regulation_name', os.path.splitext(os.path.basename(file_path))[0])
        source = data.get('issuing_organization', '')
        published_date = data.get('published_date')

        # 提取条款列表
        clauses_data = data.get('clauses', [])
        clauses = []

        for clause_data in clauses_data:
            clause = Clause(
                clause_number=clause_data.get('clause_number', ''),
                title=clause_data.get('title', ''),
                content=clause_data.get('content', ''),
                keywords=clause_data.get('keywords', [])
            )
            clauses.append(clause)

        if not clauses:
            raise RegulationParseError(
                message="JSON文件中未找到条款数据",
                file_path=file_path,
                file_format='.json',
                details={"clauses_count": 0}
            )

        regulation = Regulation(
            name=name,
            source=source,
            published_date=published_date,
            file_path=file_path,
            clauses=clauses
        )
        self.current_regulation = regulation
        self.logger.debug(f"JSON文件解析完成: {name}, 条款数: {len(clauses)}")
        return regulation

    def _extract_clauses(self, content: str) -> List[Clause]:
        """
        从文本内容中提取条款

        Args:
            content: 原始文本内容

        Returns:
            条款列表
        """
        clauses = []
        content = self._clean_content(content)

        # 条款匹配模式
        # 匹配 "第X条" 或 "第X章" 等条款编号
        clause_pattern = re.compile(r'^[\s]*?(第[一二三四五六七八九十百千零\d]+[条章节款项])[\s　]*(.*)$', re.MULTILINE)

        current_clause: Optional[Clause] = None
        lines = content.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            match = clause_pattern.match(line)
            if match:
                # 保存之前的条款
                if current_clause:
                    clauses.append(current_clause)

                clause_number = match.group(1)
                clause_content = match.group(2) if match.group(2) else ""

                # 提取标题（如果有的话，用冒号或顿号分隔）
                title = ""
                rest_content = clause_content
                if '：' in clause_content:
                    parts = clause_content.split('：', 1)
                    title = parts[0].strip()
                    rest_content = parts[1].strip() if len(parts) > 1 else ""
                elif '、' in clause_content and len(clause_content) < 50:
                    parts = clause_content.split('、', 1)
                    title = parts[0].strip()
                    rest_content = parts[1].strip() if len(parts) > 1 else ""

                current_clause = Clause(
                    clause_number=clause_number,
                    title=title,
                    content=rest_content,
                    keywords=self._extract_keywords(rest_content)
                )
            elif current_clause:
                # 追加到当前条款内容
                current_clause.content += " " + line
                # 更新关键词
                current_clause.keywords = list(set(current_clause.keywords + self._extract_keywords(line)))

        # 保存最后一个条款
        if current_clause:
            clauses.append(current_clause)

        return clauses

    def _clean_content(self, content: str) -> str:
        """
        清洗条款内容，去除多余空格、修复编码问题

        Args:
            content: 原始内容

        Returns:
            清洗后的内容
        """
        # 替换全角空格为半角空格
        content = content.replace('\u3000', ' ')
        # 替换多个空格为单个空格
        content = re.sub(r'[ \t]+', ' ', content)
        # 替换多个换行为单个换行
        content = re.sub(r'\n+', '\n', content)
        # 去除行首行尾空格
        lines = [line.strip() for line in content.split('\n')]
        content = '\n'.join(line for line in lines if line)
        return content

    def _extract_keywords(self, text: str) -> List[str]:
        """
        从文本中提取关键词

        Args:
            text: 文本内容

        Returns:
            关键词列表
        """
        if not text:
            return []

        # 提取括号内的内容作为关键词
        bracket_keywords = re.findall(r'【([^】]+)】', text)

        # 提取引号内的内容
        quote_keywords = re.findall(r'["""\'\'\']([^"""\']+)["""\'\'\']', text)

        # 提取常见的合规指标相关词汇
        metric_words = re.findall(
            r'(?:床位|住院|门诊|手术|检验|检查|处方|医嘱|病历|处方|感染|质量|安全|'
            r'率|比|量|数|天|人|次|元|平方米|平方米|%)[^\s，,。.!！]{0,10}',
            text
        )

        keywords = bracket_keywords + quote_keywords + metric_words
        # 去重并限制数量
        seen = set()
        unique_keywords = []
        for kw in keywords:
            if kw not in seen and len(kw) >= 2:
                seen.add(kw)
                unique_keywords.append(kw)

        return unique_keywords[:20]  # 限制关键词数量

    def extract_clauses(self, file_path: str) -> List[Dict[str, Any]]:
        """
        提取条款的便捷方法

        Args:
            file_path: 法规文件路径

        Returns:
            结构化条款列表
        """
        regulation = self.parse_file(file_path)
        return [c.to_dict() for c in regulation.clauses]

    def save_regulation(self, regulation: Regulation, output_path: str):
        """
        保存法规到 JSON 文件

        Args:
            regulation: Regulation 对象
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(regulation.to_dict(), f, ensure_ascii=False, indent=2)

    def load_regulation(self, json_path: str) -> Regulation:
        """
        从 JSON 文件加载法规

        Args:
            json_path: JSON 文件路径

        Returns:
            Regulation 对象
        """
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        clauses = [Clause(**c) for c in data.get('clauses', [])]
        return Regulation(
            name=data.get('name', ''),
            source=data.get('source', ''),
            published_date=data.get('published_date'),
            file_path=data.get('file_path', ''),
            clauses=clauses
        )


# 便捷函数
def parse_regulation(file_path: str) -> Regulation:
    """解析法规文件的便捷函数"""
    parser = RegulationParser()
    return parser.parse_file(file_path)


def extract_clauses_from_file(file_path: str) -> List[Dict[str, Any]]:
    """从文件中提取条款的便捷函数"""
    parser = RegulationParser()
    return parser.extract_clauses(file_path)