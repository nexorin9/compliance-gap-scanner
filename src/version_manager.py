"""
法规版本管理模块
实现法规版本管理，跟踪每次扫描使用的法规版本，支持法规更新后的增量差距检测
"""

import json
import os
import hashlib
from dataclasses import dataclass, asdict, field
from typing import List, Optional, Dict, Any, Set
from datetime import datetime
from enum import Enum

from src.models import Regulation, Clause, IndicatorRule


class ChangeType(Enum):
    """变更类型枚举"""
    ADDED = "added"          # 新增条款
    DELETED = "deleted"     # 删除条款
    MODIFIED = "modified"   # 修改条款


@dataclass
class ClauseChange:
    """条款变更记录"""
    change_type: ChangeType
    clause_number: str
    clause_title: str
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    change_detail: str = ""


@dataclass
class RegulationVersion:
    """法规版本数据类"""
    version_id: str
    regulation_id: str
    regulation_name: str
    upload_time: str
    file_hash: str  # 法规文件的MD5哈希值
    clause_count: int
    clause_numbers: List[str] = field(default_factory=list)  # 所有条款编号列表
    indicator_count: int = 0
    source_file: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RegulationVersion":
        return cls(**data)

    @property
    def uploaded_at(self) -> str:
        """获取上传时间"""
        return self.upload_time

    def get_summary(self) -> str:
        """获取版本摘要"""
        return f"{self.regulation_name} v{self.version_id} ({self.clause_count}条款)"


@dataclass
class VersionDiff:
    """版本差异结果"""
    old_version: RegulationVersion
    new_version: RegulationVersion
    changes: List[ClauseChange]
    added_count: int = 0
    deleted_count: int = 0
    modified_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "old_version": self.old_version.to_dict(),
            "new_version": self.new_version.to_dict(),
            "changes": [
                {
                    "change_type": c.change_type.value,
                    "clause_number": c.clause_number,
                    "clause_title": c.clause_title,
                    "old_content": c.old_content,
                    "new_content": c.new_content,
                    "change_detail": c.change_detail
                }
                for c in self.changes
            ],
            "summary": {
                "added": self.added_count,
                "deleted": self.deleted_count,
                "modified": self.modified_count
            }
        }


class VersionManager:
    """版本管理器"""

    def __init__(self, versions_dir: str = "data/versions"):
        """
        初始化版本管理器

        Args:
            versions_dir: 版本元数据存储目录
        """
        self.versions_dir = versions_dir
        self._ensure_versions_dir()

    def _ensure_versions_dir(self):
        """确保版本目录存在"""
        os.makedirs(self.versions_dir, exist_ok=True)

    def _get_version_file_path(self, regulation_id: str) -> str:
        """获取版本历史文件路径"""
        return os.path.join(self.versions_dir, f"{regulation_id}_versions.json")

    def _compute_file_hash(self, file_path: str) -> str:
        """
        计算文件的MD5哈希值

        Args:
            file_path: 文件路径

        Returns:
            MD5哈希值（32位十六进制字符串）
        """
        if not os.path.exists(file_path):
            # 如果文件不存在，使用内容哈希
            return hashlib.md5(str(datetime.now()).encode()).hexdigest()

        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def _compute_content_hash(self, content: str) -> str:
        """计算内容的MD5哈希值"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def create_version(
        self,
        regulation: Regulation,
        indicator_rules: List[IndicatorRule],
        source_file: str = ""
    ) -> RegulationVersion:
        """
        为法规创建新版本记录

        Args:
            regulation: 法规对象
            indicator_rules: 指标规则列表
            source_file: 源文件路径

        Returns:
            RegulationVersion对象
        """
        # 计算文件哈希
        file_hash = self._compute_file_hash(source_file) if source_file else self._compute_content_hash(
            json.dumps(regulation.to_dict(), ensure_ascii=False)
        )

        # 提取条款编号
        clause_numbers = [c.clause_number for c in regulation.clauses]

        # 统计指标数量
        indicator_count = len(indicator_rules)

        # 生成版本ID（时间戳）
        version_id = datetime.now().strftime("%Y%m%d%H%M%S")

        version = RegulationVersion(
            version_id=version_id,
            regulation_id=regulation.id,
            regulation_name=regulation.name,
            upload_time=datetime.now().isoformat(),
            file_hash=file_hash,
            clause_count=len(regulation.clauses),
            clause_numbers=clause_numbers,
            indicator_count=indicator_count,
            source_file=source_file
        )

        # 保存版本记录
        self._save_version(version)

        return version

    def _save_version(self, version: RegulationVersion):
        """保存版本记录到文件"""
        file_path = self._get_version_file_path(version.regulation_id)

        # 读取现有版本列表
        versions = []
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                versions = json.load(f)

        # 添加新版本
        versions.append(version.to_dict())

        # 保存回文件
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(versions, f, ensure_ascii=False, indent=2)

    def load_versions(self, regulation_id: str) -> List[RegulationVersion]:
        """
        加载法规的所有版本

        Args:
            regulation_id: 法规ID

        Returns:
            RegulationVersion列表（按时间排序）
        """
        file_path = self._get_version_file_path(regulation_id)

        if not os.path.exists(file_path):
            return []

        with open(file_path, 'r', encoding='utf-8') as f:
            versions_data = json.load(f)

        return [RegulationVersion.from_dict(v) for v in versions_data]

    def get_latest_version(self, regulation_id: str) -> Optional[RegulationVersion]:
        """
        获取法规的最新版本

        Args:
            regulation_id: 法规ID

        Returns:
            最新版本或None
        """
        versions = self.load_versions(regulation_id)
        return versions[-1] if versions else None

    def get_version_by_id(self, regulation_id: str, version_id: str) -> Optional[RegulationVersion]:
        """
        根据版本ID获取特定版本

        Args:
            regulation_id: 法规ID
            version_id: 版本ID

        Returns:
            RegulationVersion或None
        """
        versions = self.load_versions(regulation_id)
        for v in versions:
            if v.version_id == version_id:
                return v
        return None

    def detect_changes(
        self,
        old_version: RegulationVersion,
        new_clauses: List[Clause]
    ) -> VersionDiff:
        """
        比较新旧版本的法规差异

        Args:
            old_version: 旧版本
            new_clauses: 新版本条款列表

        Returns:
            VersionDiff差异结果
        """
        changes: List[ClauseChange] = []

        # 转换为字典便于比较
        old_clauses_map: Dict[str, Clause] = {}
        for clause in self._load_clauses_from_version(old_version):
            old_clauses_map[clause.clause_number] = clause

        new_clauses_map: Dict[str, Clause] = {c.clause_number: c for c in new_clauses}

        old_clause_numbers: Set[str] = set(old_clauses_map.keys())
        new_clause_numbers: Set[str] = set(new_clauses_map.keys())

        # 新增的条款
        added_numbers = new_clause_numbers - old_clause_numbers
        for clause_number in added_numbers:
            clause = new_clauses_map[clause_number]
            changes.append(ClauseChange(
                change_type=ChangeType.ADDED,
                clause_number=clause_number,
                clause_title=clause.title,
                new_content=clause.content,
                change_detail=f"新增条款：{clause_number} {clause.title}"
            ))

        # 删除的条款
        deleted_numbers = old_clause_numbers - new_clause_numbers
        for clause_number in deleted_numbers:
            clause = old_clauses_map[clause_number]
            changes.append(ClauseChange(
                change_type=ChangeType.DELETED,
                clause_number=clause_number,
                clause_title=clause.title,
                old_content=clause.content,
                change_detail=f"删除条款：{clause_number} {clause.title}"
            ))

        # 修改的条款（仅当旧版本有实际内容时才能检测到修改）
        common_numbers = old_clause_numbers & new_clause_numbers
        for clause_number in common_numbers:
            old_clause = old_clauses_map[clause_number]
            new_clause = new_clauses_map[clause_number]

            # 只有当旧内容非空时才能检测到真实修改
            # 如果旧内容为空（版本元数据只存储了条款编号），则无法比较内容变化
            if old_clause.content and (old_clause.content != new_clause.content or old_clause.title != new_clause.title):
                changes.append(ClauseChange(
                    change_type=ChangeType.MODIFIED,
                    clause_number=clause_number,
                    clause_title=new_clause.title,
                    old_content=old_clause.content,
                    new_content=new_clause.content,
                    change_detail=f"修改条款：{clause_number} {old_clause.title} -> {new_clause.title}"
                ))

        # 统计各类变更数量
        added_count = sum(1 for c in changes if c.change_type == ChangeType.ADDED)
        deleted_count = sum(1 for c in changes if c.change_type == ChangeType.DELETED)
        modified_count = sum(1 for c in changes if c.change_type == ChangeType.MODIFIED)

        # 创建新版本对象用于返回
        new_version = RegulationVersion(
            version_id=datetime.now().strftime("%Y%m%d%H%M%S"),
            regulation_id=old_version.regulation_id,
            regulation_name=old_version.regulation_name,
            upload_time=datetime.now().isoformat(),
            file_hash=self._compute_content_hash(json.dumps([c.to_dict() for c in new_clauses], ensure_ascii=False)),
            clause_count=len(new_clauses),
            clause_numbers=[c.clause_number for c in new_clauses],
            source_file=old_version.source_file
        )

        return VersionDiff(
            old_version=old_version,
            new_version=new_version,
            changes=changes,
            added_count=added_count,
            deleted_count=deleted_count,
            modified_count=modified_count
        )

    def _load_clauses_from_version(self, version: RegulationVersion) -> List[Clause]:
        """从版本元数据重建条款列表（简化版，仅包含条款编号和标题）"""
        # 由于版本记录中只保存了条款编号列表，
        # 这里返回一个简化版的Clause列表
        clauses = []
        for clause_number in version.clause_numbers:
            clauses.append(Clause(
                id=f"{version.regulation_id}_{clause_number}",
                regulation_id=version.regulation_id,
                clause_number=clause_number,
                title=f"条款{clause_number}",  # 简化版，实际应从完整数据加载
                content=""  # 简化版，实际应从完整数据加载
            ))
        return clauses

    def incremental_scan(
        self,
        old_version: RegulationVersion,
        new_clauses: List[Clause],
        existing_gap_indicator_ids: List[str]
    ) -> Dict[str, Any]:
        """
        增量扫描：仅对变化的条款重新检测

        Args:
            old_version: 旧版本
            new_clauses: 新版本条款列表
            existing_gap_indicator_ids: 已有差距的指标ID列表（用于标记哪些指标需要重新检测）

        Returns:
            增量扫描结果，包含：
            - changed_clause_numbers: 变更的条款编号列表
            - needs_rescan_indicators: 需要重新扫描的指标ID列表
            - scan_type: "full" 或 "incremental"
        """
        diff = self.detect_changes(old_version, new_clauses)

        if diff.added_count == 0 and diff.deleted_count == 0 and diff.modified_count == 0:
            # 没有变化，返回空结果
            return {
                "changed_clause_numbers": [],
                "needs_rescan_indicators": [],
                "scan_type": "none",
                "message": "法规版本无变化，无需重新扫描"
            }

        # 收集变更的条款编号
        changed_clause_numbers = [c.clause_number for c in diff.changes]

        # 如果是删除或新增条款，所有相关指标都需要重新扫描
        needs_rescan = set()

        if diff.deleted_count > 0:
            # 删除的条款对应的指标全部需要重新评估（可能原本的差距已不存在）
            for indicator_id in existing_gap_indicator_ids:
                needs_rescan.add(indicator_id)

        if diff.added_count > 0:
            # 新增条款带来的新指标需要扫描
            for clause in new_clauses:
                if clause.clause_number in changed_clause_numbers:
                    # 标记需要创建新指标规则
                    needs_rescan.add(f"new_{clause.clause_number}")

        if diff.modified_count > 0:
            # 修改的条款需要重新检测
            for clause in new_clauses:
                if clause.clause_number in changed_clause_numbers:
                    # 标记需要更新指标规则
                    needs_rescan.add(f"modified_{clause.clause_number}")

        return {
            "changed_clause_numbers": changed_clause_numbers,
            "needs_rescan_indicators": list(needs_rescan),
            "scan_type": "incremental" if diff.added_count + diff.deleted_count == 0 else "full",
            "diff_summary": {
                "added": diff.added_count,
                "deleted": diff.deleted_count,
                "modified": diff.modified_count
            },
            "changes": [c.change_detail for c in diff.changes]
        }

    def export_diff_report(self, diff: VersionDiff, output_path: str):
        """
        导出版本差异报告

        Args:
            diff: 版本差异对象
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(diff.to_dict(), f, ensure_ascii=False, indent=2)

    def get_version_history(self, regulation_id: str) -> List[Dict[str, Any]]:
        """
        获取法规版本历史摘要

        Args:
            regulation_id: 法规ID

        Returns:
            版本历史摘要列表
        """
        versions = self.load_versions(regulation_id)
        return [
            {
                "version_id": v.version_id,
                "regulation_name": v.regulation_name,
                "upload_time": v.upload_time,
                "clause_count": v.clause_count,
                "indicator_count": v.indicator_count,
                "file_hash": v.file_hash[:8] + "...",  # 只显示前8位
                "summary": v.get_summary()
            }
            for v in versions
        ]

    def is_version_changed(
        self,
        regulation_id: str,
        current_file_path: str
    ) -> bool:
        """
        检查法规版本是否有变化

        Args:
            regulation_id: 法规ID
            current_file_path: 当前文件路径

        Returns:
            是否有变化
        """
        latest = self.get_latest_version(regulation_id)
        if not latest:
            return True  # 没有历史版本，视为有变化

        current_hash = self._compute_file_hash(current_file_path)
        return current_hash != latest.file_hash
