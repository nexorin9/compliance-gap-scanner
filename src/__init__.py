"""
合规差距扫描台账 - 核心模块
"""

from .regulation_parser import (
    RegulationParser,
    Regulation,
    Clause,
    parse_regulation,
    extract_clauses_from_file
)

from .main import ComplianceGapScanner

from .exceptions import (
    ComplianceScannerError,
    RegulationParseError,
    DataNotFoundError,
    GapDetectionError,
    ExportError,
    ConfigurationError,
    ValidationError,
    error_to_api_response
)

__all__ = [
    'RegulationParser',
    'Regulation',
    'Clause',
    'parse_regulation',
    'extract_clauses_from_file',
    'ComplianceGapScanner',
    'ComplianceScannerError',
    'RegulationParseError',
    'DataNotFoundError',
    'GapDetectionError',
    'ExportError',
    'ConfigurationError',
    'ValidationError',
    'error_to_api_response'
]