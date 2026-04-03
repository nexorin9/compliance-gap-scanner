"""
项目专用异常定义
定义合规差距扫描系统中使用的所有专用异常类
"""

from typing import Optional, Dict, Any


class ComplianceScannerError(Exception):
    """合规差距扫描系统基础异常类"""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, suggestion: Optional[str] = None):
        """
        初始化异常

        Args:
            message: 错误信息（中文，说明原因）
            details: 详细的错误信息字典
            suggestion: 解决建议（中文）
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.suggestion = suggestion

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，便于API响应"""
        result = {
            "error_type": self.__class__.__name__,
            "message": self.message
        }
        if self.details:
            result["details"] = self.details
        if self.suggestion:
            result["suggestion"] = self.suggestion
        return result

    def __str__(self) -> str:
        """友好的错误字符串"""
        msg = self.message
        if self.suggestion:
            msg += f"\n解决建议: {self.suggestion}"
        return msg


class RegulationParseError(ComplianceScannerError):
    """
    法规解析错误

    可能的原因：
    - 文件不存在
    - 文件格式不支持
    - 文件内容为空
    - 文件编码错误
    - PDF/DOCX解析失败
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        file_format: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if file_path:
            details["file_path"] = file_path
        if file_format:
            details["file_format"] = file_format

        suggestion = self._generate_suggestion(file_format)

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )

    def _generate_suggestion(self, file_format: Optional[str]) -> str:
        """生成解决建议"""
        if file_format == ".pdf":
            return "请确保PDF文件未损坏，可尝试用Adobe Reader打开后另存为。安装pdfplumber: pip install pdfplumber"
        elif file_format == ".docx":
            return "请确保DOCX文件未损坏，可尝试用Word打开后另存为。安装python-docx: pip install python-docx"
        elif file_format in (".txt", ".md"):
            return "请确保文件编码为UTF-8，可使用记事本或VS Code转换编码"
        return "请检查文件是否存在且格式正确"


class DataNotFoundError(ComplianceScannerError):
    """
    数据未找到错误

    可能的原因：
    - 指定的文件路径不存在
    - 数据文件中没有数据
    - 指定的科室/指标在数据中不存在
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        data_type: Optional[str] = None,
        missing_item: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if file_path:
            details["file_path"] = file_path
        if data_type:
            details["data_type"] = data_type
        if missing_item:
            details["missing_item"] = missing_item

        suggestion = self._generate_suggestion(file_path, data_type, missing_item)

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )

    def _generate_suggestion(
        self,
        file_path: Optional[str],
        data_type: Optional[str],
        missing_item: Optional[str]
    ) -> str:
        """生成解决建议"""
        if file_path and not file_path.endswith(('.json', '.csv')):
            return f"不支持的数据文件格式。当前支持: .json, .csv。请使用支持格式的数据文件。"

        if missing_item:
            if data_type == "department":
                return f"科室「{missing_item}」在数据中未找到。请检查科室名称是否正确，或确认数据中包含该科室。"
            elif data_type == "metric":
                return f"指标「{missing_item}」在数据中未找到。请检查指标名称是否正确，或确认数据中包含该指标。"

        return "请检查文件路径是否正确，文件是否存在且包含有效数据。"


class GapDetectionError(ComplianceScannerError):
    """
    差距检测错误

    可能的原因：
    - 没有可用的指标规则
    - 院内数据为空
    - 规则与数据口径不匹配
    """

    def __init__(
        self,
        message: str,
        rule_count: Optional[int] = None,
        data_count: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if rule_count is not None:
            details["rule_count"] = rule_count
        if data_count is not None:
            details["data_count"] = data_count

        suggestion = self._generate_suggestion(rule_count, data_count)

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )

    def _generate_suggestion(
        self,
        rule_count: Optional[int],
        data_count: Optional[int]
    ) -> str:
        """生成解决建议"""
        if rule_count == 0:
            return "未能从法规文件中抽取到指标规则。请检查法规文件内容是否包含可量化的指标（如床位使用率≥90%）。"
        if data_count == 0:
            return "院内数据为空。请检查数据文件是否包含有效的指标数据。"
        return "请检查法规文件和院内数据是否正确加载，以及数据口径是否匹配。"


class ExportError(ComplianceScannerError):
    """
    导出错误

    可能的原因：
    - 磁盘空间不足
    - 输出目录不存在或无写权限
    - PDF生成失败
    - 文件名包含非法字符
    """

    def __init__(
        self,
        message: str,
        export_format: Optional[str] = None,
        output_path: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if export_format:
            details["export_format"] = export_format
        if output_path:
            details["output_path"] = output_path

        suggestion = self._generate_suggestion(output_path)

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )

    def _generate_suggestion(self, output_path: Optional[str]) -> str:
        """生成解决建议"""
        if output_path:
            import os
            dir_path = os.path.dirname(output_path)
            if dir_path and not os.path.exists(dir_path):
                return f"输出目录「{dir_path}」不存在。请创建目录后重试。"
            if not os.access(dir_path or ".", os.W_OK):
                return f"输出目录无写权限。请检查目录权限或更换输出路径。"
        return "请检查输出路径是否正确，磁盘空间是否充足。"


class ConfigurationError(ComplianceScannerError):
    """
    配置错误

    可能的原因：
    - 配置文件格式错误
    - 缺少必需的配置项
    - 配置值无效
    """

    def __init__(
        self,
        message: str,
        config_key: Optional[str] = None,
        config_file: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if config_key:
            details["config_key"] = config_key
        if config_file:
            details["config_file"] = config_file

        suggestion = "请检查配置文件格式是否正确，参考config.yaml.example示例。"

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )


class ValidationError(ComplianceScannerError):
    """
    数据验证错误

    可能的原因：
    - 数据格式不符合预期
    - 必填字段缺失
    - 数据类型错误
    """

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        expected_type: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        details = details or {}
        if field:
            details["field"] = field
        if expected_type:
            details["expected_type"] = expected_type

        suggestion = "请检查数据格式是否符合要求。"

        super().__init__(
            message=message,
            details=details,
            suggestion=suggestion
        )


# 异常转换为API响应的辅助函数
def error_to_api_response(error: Exception) -> Dict[str, Any]:
    """
    将异常转换为API响应格式

    Args:
        error: 异常对象

    Returns:
        标准化的错误响应字典
    """
    if isinstance(error, ComplianceScannerError):
        return {
            "success": False,
            "error": error.to_dict()
        }
    else:
        # 未知错误，转换为通用格式
        return {
            "success": False,
            "error": {
                "error_type": type(error).__name__,
                "message": str(error),
                "suggestion": "发生未知错误，请查看日志获取详细信息。"
            }
        }
