"""
数据模型与数据库Schema模块
定义项目完整的数据模型，包括法规、条款、指标规则、院内数据、差距结果等实体
"""

import json
import sqlite3
import os
from dataclasses import dataclass, asdict, field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


# ============ 枚举类型 ============

class ComplianceStatus(Enum):
    """合规状态枚举"""
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    UNKNOWN = "unknown"


class GapAttributionType(Enum):
    """差距归因类型"""
    DATA_MISSING = "data_missing"  # 数据缺失
    DATA_NOT_COMPLIANT = "data_not_compliant"  # 数据不达标
    CALIBER_MISMATCH = "caliber_mismatch"  # 口径不一致


# ============ 数据类定义 ============

@dataclass
class Clause:
    """条款数据类"""
    id: str
    regulation_id: str
    clause_number: str  # 条款编号，如 "第12条"
    title: str  # 条款标题
    content: str  # 条款内容
    keywords: List[str] = field(default_factory=list)  # 关键词列表

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Clause":
        # 处理 keywords 可能是字符串的情况
        if isinstance(data.get("keywords"), str):
            data["keywords"] = json.loads(data["keywords"])
        # 过滤掉数据库特有的额外字段
        valid_fields = {'id', 'regulation_id', 'clause_number', 'title', 'content', 'keywords'}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered_data)


@dataclass
class Regulation:
    """法规数据类"""
    id: str
    name: str  # 法规名称
    source: str  # 来源/发布机构
    published_date: Optional[str] = None  # 发布日期
    file_path: str = ""  # 文件路径
    clauses: List[Clause] = field(default_factory=list)  # 条款列表
    upload_time: Optional[str] = None  # 上传时间

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "source": self.source,
            "published_date": self.published_date,
            "file_path": self.file_path,
            "upload_time": self.upload_time,
            "clauses": [c.to_dict() for c in self.clauses]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Regulation":
        clauses = []
        for c in data.get("clauses", []):
            if isinstance(c, dict):
                clauses.append(Clause.from_dict(c))
            else:
                clauses.append(c)
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            source=data.get("source", ""),
            published_date=data.get("published_date"),
            file_path=data.get("file_path", ""),
            clauses=clauses,
            upload_time=data.get("upload_time")
        )


@dataclass
class IndicatorRule:
    """指标规则数据类"""
    id: str
    clause_id: str
    metric_name: str
    threshold: float
    operator: str  # ">=", "<=", ">", "<", "==", "!="
    unit: str
    description: str
    regulation_name: str = ""
    clause_number: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IndicatorRule":
        return cls(**data)

    def is_compliant(self, actual_value: float) -> bool:
        """判断实际值是否满足合规条件"""
        if self.operator == ">=":
            return actual_value >= self.threshold
        elif self.operator == "<=":
            return actual_value <= self.threshold
        elif self.operator == ">":
            return actual_value > self.threshold
        elif self.operator == "<":
            return actual_value < self.threshold
        elif self.operator == "==":
            return actual_value == self.threshold
        elif self.operator == "!=":
            return actual_value != self.threshold
        return False

    def get_gap_description(self, actual_value: float) -> str:
        """获取差距描述"""
        status = "合规" if self.is_compliant(actual_value) else "不合规"
        return f"{self.metric_name}实际值{actual_value}{self.unit}，要求{self.operator}{self.threshold}{self.unit}，{status}"


@dataclass
class HospitalMetric:
    """院内指标数据类"""
    department: str  # 科室名称
    metric_name: str  # 指标名称
    value: float  # 指标值
    period: str  # 统计周期，如 "2024Q1", "2024-01", "2024年"
    period_start: Optional[str] = None  # 周期开始日期
    period_end: Optional[str] = None  # 周期结束日期
    source: str = "hospital_data"  # 数据来源
    unit: str = ""  # 单位

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HospitalMetric":
        return cls(**data)


@dataclass
class GapResult:
    """差距结果数据类"""
    id: str
    rule_id: str
    department: str
    metric_name: str
    actual_value: Optional[float]
    threshold: float
    operator: str
    unit: str
    severity_score: float  # 0-100，严重度评分
    compliance_status: str  # "compliant" 或 "non_compliant"
    gap_description: str
    attribution: str  # 归因类型
    clause_id: str = ""
    clause_number: str = ""
    regulation_name: str = ""
    period: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GapResult":
        # 过滤掉数据库特有的额外字段
        valid_fields = {'id', 'rule_id', 'department', 'metric_name', 'actual_value',
                       'threshold', 'operator', 'unit', 'severity_score', 'compliance_status',
                       'gap_description', 'attribution', 'clause_id', 'clause_number',
                       'regulation_name', 'period'}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered_data)

    def is_compliant(self) -> bool:
        """判断是否合规"""
        return self.compliance_status == "compliant"


# ============ SQLite适配器 ============

class SQLiteAdapter:
    """SQLite数据库适配器（可选功能）"""

    def __init__(self, db_path: str = "data/compliance_gap_scanner.db"):
        """
        初始化SQLite适配器

        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        self._ensure_db_dir()
        self._init_tables()

    def _ensure_db_dir(self):
        """确保数据库目录存在"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        return sqlite3.connect(self.db_path)

    def _init_tables(self):
        """初始化数据库表"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 法规表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS regulations (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                source TEXT,
                published_date TEXT,
                file_path TEXT,
                upload_time TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 条款表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clauses (
                id TEXT PRIMARY KEY,
                regulation_id TEXT NOT NULL,
                clause_number TEXT,
                title TEXT,
                content TEXT,
                keywords TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (regulation_id) REFERENCES regulations(id)
            )
        """)

        # 指标规则表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS indicator_rules (
                id TEXT PRIMARY KEY,
                clause_id TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                threshold REAL,
                operator TEXT,
                unit TEXT,
                description TEXT,
                regulation_name TEXT,
                clause_number TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (clause_id) REFERENCES clauses(id)
            )
        """)

        # 院内指标数据表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS hospital_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                department TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                value REAL,
                period TEXT,
                period_start TEXT,
                period_end TEXT,
                source TEXT,
                unit TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 差距结果表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS gap_results (
                id TEXT PRIMARY KEY,
                rule_id TEXT NOT NULL,
                department TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                actual_value REAL,
                threshold REAL,
                operator TEXT,
                unit TEXT,
                severity_score REAL,
                compliance_status TEXT,
                gap_description TEXT,
                attribution TEXT,
                clause_id TEXT,
                clause_number TEXT,
                regulation_name TEXT,
                period TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_clauses_regulation ON clauses(regulation_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_rules_clause ON indicator_rules(clause_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_department ON hospital_metrics(department)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_gaps_department ON gap_results(department)")

        conn.commit()
        conn.close()

    def save_regulation(self, regulation: Regulation) -> str:
        """
        保存法规到数据库

        Args:
            regulation: Regulation对象

        Returns:
            法规ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO regulations (id, name, source, published_date, file_path, upload_time)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            regulation.id,
            regulation.name,
            regulation.source,
            regulation.published_date,
            regulation.file_path,
            regulation.upload_time or datetime.now().isoformat()
        ))

        # 保存条款
        for clause in regulation.clauses:
            cursor.execute("""
                INSERT OR REPLACE INTO clauses (id, regulation_id, clause_number, title, content, keywords)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                clause.id,
                clause.regulation_id,
                clause.clause_number,
                clause.title,
                clause.content,
                json.dumps(clause.keywords, ensure_ascii=False)
            ))

        conn.commit()
        conn.close()
        return regulation.id

    def load_regulation(self, regulation_id: str) -> Optional[Regulation]:
        """
        从数据库加载法规

        Args:
            regulation_id: 法规ID

        Returns:
            Regulation对象或None
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM regulations WHERE id = ?", (regulation_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return None

        columns = [desc[0] for desc in cursor.description]
        reg_data = dict(zip(columns, row))

        # 加载条款
        cursor.execute("SELECT * FROM clauses WHERE regulation_id = ?", (regulation_id,))
        clause_rows = cursor.fetchall()
        clause_columns = [desc[0] for desc in cursor.description]
        clauses = []
        for row in clause_rows:
            clause_data = dict(zip(clause_columns, row))
            clause_data["keywords"] = json.loads(clause_data["keywords"]) if clause_data["keywords"] else []
            clauses.append(Clause.from_dict(clause_data))

        conn.close()

        return Regulation(
            id=reg_data["id"],
            name=reg_data["name"],
            source=reg_data["source"],
            published_date=reg_data["published_date"],
            file_path=reg_data["file_path"],
            clauses=clauses,
            upload_time=reg_data.get("upload_time")
        )

    def save_gap_results(self, gaps: List[GapResult]) -> int:
        """
        保存差距结果到数据库

        Args:
            gaps: GapResult列表

        Returns:
            保存的记录数
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        for gap in gaps:
            cursor.execute("""
                INSERT OR REPLACE INTO gap_results
                (id, rule_id, department, metric_name, actual_value, threshold, operator, unit,
                 severity_score, compliance_status, gap_description, attribution, clause_id,
                 clause_number, regulation_name, period)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                gap.id,
                gap.rule_id,
                gap.department,
                gap.metric_name,
                gap.actual_value,
                gap.threshold,
                gap.operator,
                gap.unit,
                gap.severity_score,
                gap.compliance_status,
                gap.gap_description,
                gap.attribution,
                gap.clause_id,
                gap.clause_number,
                gap.regulation_name,
                gap.period
            ))

        conn.commit()
        conn.close()
        return len(gaps)

    def load_gap_results(
        self,
        department: Optional[str] = None,
        min_severity: Optional[float] = None,
        compliance_status: Optional[str] = None
    ) -> List[GapResult]:
        """
        从数据库加载差距结果

        Args:
            department: 科室过滤
            min_severity: 最低严重度过滤
            compliance_status: 合规状态过滤

        Returns:
            GapResult列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM gap_results WHERE 1=1"
        params = []

        if department:
            query += " AND department = ?"
            params.append(department)

        if min_severity is not None:
            query += " AND severity_score >= ?"
            params.append(min_severity)

        if compliance_status:
            query += " AND compliance_status = ?"
            params.append(compliance_status)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]

        gaps = []
        for row in rows:
            gap_data = dict(zip(columns, row))
            gaps.append(GapResult.from_dict(gap_data))

        conn.close()
        return gaps

    def delete_regulation(self, regulation_id: str) -> bool:
        """
        删除法规及其条款

        Args:
            regulation_id: 法规ID

        Returns:
            是否成功删除
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        # 先删除条款
        cursor.execute("DELETE FROM clauses WHERE regulation_id = ?", (regulation_id,))
        # 再删除法规
        cursor.execute("DELETE FROM regulations WHERE id = ?", (regulation_id,))

        conn.commit()
        deleted = cursor.rowcount > 0
        conn.close()
        return deleted


# ============ 便捷函数 ============

def regulation_to_dict(reg: Regulation) -> Dict[str, Any]:
    """Regulation转字典"""
    return reg.to_dict()


def dict_to_regulation(data: Dict[str, Any]) -> Regulation:
    """字典转Regulation"""
    return Regulation.from_dict(data)


def clause_to_dict(clause: Clause) -> Dict[str, Any]:
    """Clause转字典"""
    return clause.to_dict()


def dict_to_clause(data: Dict[str, Any]) -> Clause:
    """字典转Clause"""
    return Clause.from_dict(data)


def gap_result_to_dict(gap: GapResult) -> Dict[str, Any]:
    """GapResult转字典"""
    return gap.to_dict()


def dict_to_gap_result(data: Dict[str, Any]) -> GapResult:
    """字典转GapResult"""
    return GapResult.from_dict(data)
