"""
日志与监控模块
提供结构化日志记录、性能监控和错误追踪功能
"""

import logging
import os
import traceback
import functools
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, Any
from logging.handlers import RotatingFileHandler


# 全局日志器缓存
_loggers: dict[str, logging.Logger] = {}

# 默认日志目录
DEFAULT_LOG_DIR = "logs"
# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
# 默认日期格式
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
# 日志文件最大大小（10MB）
MAX_LOG_FILE_SIZE = 10 * 1024 * 1024
# 保留的日志文件数量
LOG_BACKUP_COUNT = 5


class LogPerformanceError(Exception):
    """性能日志错误"""
    pass


def get_logger(
    name: str,
    log_dir: str = DEFAULT_LOG_DIR,
    level: int = logging.INFO,
    log_to_console: bool = True,
    log_to_file: bool = True,
    format_string: Optional[str] = None,
    date_format: Optional[str] = None
) -> logging.Logger:
    """
    获取配置好的日志记录器

    Args:
        name: 日志记录器名称（通常使用 __name__）
        log_dir: 日志文件目录
        level: 日志级别（DEBUG/INFO/WARNING/ERROR）
        log_to_console: 是否输出到控制台
        log_to_file: 是否输出到文件
        format_string: 自定义格式字符串
        date_format: 自定义日期格式

    Returns:
        配置好的 logging.Logger 实例
    """
    # 如果已存在直接返回
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    # 清除已存在的处理器
    logger.handlers.clear()

    # 设置格式
    fmt = format_string or DEFAULT_FORMAT
    date_fmt = date_format or DEFAULT_DATE_FORMAT
    formatter = logging.Formatter(fmt, datefmt=date_fmt)

    # 控制台输出
    if log_to_console:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # 文件输出
    if log_to_file:
        log_dir_path = Path(log_dir)
        log_dir_path.mkdir(parents=True, exist_ok=True)

        # 生成带日期的日志文件名
        date_str = datetime.now().strftime("%Y%m%d")
        log_file = log_dir_path / f"compliance_scanner_{date_str}.log"

        # 使用 RotatingFileHandler 支持日志轮转
        file_handler = RotatingFileHandler(
            filename=str(log_file),
            maxBytes=MAX_LOG_FILE_SIZE,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # 缓存日志器
    _loggers[name] = logger

    return logger


def log_performance(logger: Optional[logging.Logger] = None):
    """
    性能日志装饰器：记录函数执行时间

    用法:
        @log_performance()
        def my_function():
            pass

        @log_performance(logger=my_logger)
        def my_function():
            pass

    Args:
        logger: 可选的日志记录器，不提供时自动获取

    Returns:
        装饰器函数
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # 获取日志器
            actual_logger = logger
            if actual_logger is None:
                actual_logger = get_logger(func.__module__)

            func_name = func.__qualname__
            start_time = datetime.now()

            actual_logger.debug(f"[PERF] {func_name} 开始执行")

            try:
                result = func(*args, **kwargs)
                elapsed = (datetime.now() - start_time).total_seconds()
                actual_logger.info(f"[PERF] {func_name} 执行完成，耗时: {elapsed:.3f}s")
                return result
            except Exception as e:
                elapsed = (datetime.now() - start_time).total_seconds()
                actual_logger.error(
                    f"[PERF] {func_name} 执行失败，耗时: {elapsed:.3f}s, 错误: {e}"
                )
                raise

        return wrapper
    return decorator


def log_function_call(logger: Optional[logging.Logger] = None):
    """
    函数调用日志装饰器：记录函数入参和出参（DEBUG级别）

    用法:
        @log_function_call()
        def my_function(arg1, arg2):
            return result
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            actual_logger = logger
            if actual_logger is None:
                actual_logger = get_logger(func.__module__)

            func_name = func.__qualname__

            # 记录入参（脱敏处理）
            safe_args = _sanitize_args(args, kwargs)
            actual_logger.debug(f"[CALL] {func_name} 入参: {safe_args}")

            try:
                result = func(*args, **kwargs)
                actual_logger.debug(f"[CALL] {func_name} 返回")
                return result
            except Exception as e:
                actual_logger.debug(f"[CALL] {func_name} 抛出异常: {type(e).__name__}")
                raise

        return wrapper
    return decorator


def _sanitize_args(args: tuple, kwargs: dict) -> dict:
    """
    脱敏处理函数参数，避免敏感信息泄露

    Args:
        args: 位置参数元组
        kwargs: 关键字参数字典

    Returns:
        脱敏后的参数字典
    """
    # 常见的敏感字段名
    sensitive_keys = {
        "password", "secret", "token", "api_key", "apikey",
        "auth", "credential", "private_key", "access_token"
    }

    safe_kwargs = {}
    for key, value in kwargs.items():
        if any(s in key.lower() for s in sensitive_keys):
            safe_kwargs[key] = "***REDACTED***"
        elif isinstance(value, str) and len(value) > 100:
            safe_kwargs[key] = value[:50] + "..."
        else:
            safe_kwargs[key] = value

    return {"kwargs": safe_kwargs}


def log_error_with_traceback(
    logger: logging.Logger,
    error: Exception,
    context_message: str = ""
) -> None:
    """
    记录错误及完整traceback到日志

    Args:
        logger: 日志记录器
        error: 异常对象
        context_message: 上下文说明信息
    """
    error_type = type(error).__name__
    error_msg = str(error)

    # 组装错误信息
    prefix = f"[ERROR] {context_message} " if context_message else "[ERROR] "
    logger.error(f"{prefix}异常类型: {error_type}, 消息: {error_msg}")

    # 记录完整traceback
    tb_str = traceback.format_exception(type(error), error, error.__traceback__)
    logger.error(f"[TRACE] 完整堆栈跟踪:\n{''.join(tb_str)}")


def setup_module_logger(
    module_name: str,
    module_logger: Optional[logging.Logger] = None
) -> logging.Logger:
    """
    为模块设置标准化的日志记录器

    Args:
        module_name: 模块名称（通常使用 __name__）
        module_logger: 模块已有的日志记录器（如果有的话）

    Returns:
        配置好的日志记录器
    """
    if module_logger is not None:
        # 已有的日志记录器，确保至少有一个处理器
        if not module_logger.handlers:
            module_logger = get_logger(module_name)
        return module_logger

    return get_logger(module_name)


class ContextLogger:
    """
    上下文日志记录器：支持在日志中携带上下文信息
    """

    def __init__(
        self,
        logger: logging.Logger,
        context: Optional[dict] = None
    ):
        """
        初始化上下文日志记录器

        Args:
            logger: 基础日志记录器
            context: 上下文信息字典
        """
        self._logger = logger
        self._context = context or {}
        self._old_factory = None

    def _add_context(self, msg: str) -> str:
        """在日志消息中添加上下文"""
        if not self._context:
            return msg

        context_str = " | ".join(f"{k}={v}" for k, v in self._context.items())
        return f"{msg} | CONTEXT: {context_str}"

    def debug(self, msg: str, *args, **kwargs):
        self._logger.debug(self._add_context(msg), *args, **kwargs)

    def info(self, msg: str, *args, **kwargs):
        self._logger.info(self._add_context(msg), *args, **kwargs)

    def warning(self, msg: str, *args, **kwargs):
        self._logger.warning(self._add_context(msg), *args, **kwargs)

    def error(self, msg: str, *args, **kwargs):
        self._logger.error(self._add_context(msg), *args, **kwargs)

    def critical(self, msg: str, *args, **kwargs):
        self._logger.critical(self._add_context(msg), *args, **kwargs)

    def exception(self, msg: str, *args, **kwargs):
        self._logger.exception(self._add_context(msg), *args, **kwargs)

    def update_context(self, **kwargs):
        """更新上下文信息"""
        self._context.update(kwargs)


def get_log_file_path(log_dir: str = DEFAULT_LOG_DIR, date_str: Optional[str] = None) -> str:
    """
    获取指定日期的日志文件路径

    Args:
        log_dir: 日志目录
        date_str: 日期字符串，格式 YYYYMMDD，默认今天

    Returns:
        日志文件的完整路径
    """
    if date_str is None:
        date_str = datetime.now().strftime("%Y%m%d")

    log_file = Path(log_dir) / f"compliance_scanner_{date_str}.log"
    return str(log_file)


def cleanup_old_logs(log_dir: str = DEFAULT_LOG_DIR, days_to_keep: int = 30) -> int:
    """
    清理过期的日志文件

    Args:
        log_dir: 日志目录
        days_to_keep: 保留最近几天的日志

    Returns:
        删除的日志文件数量
    """
    from datetime import timedelta

    log_path = Path(log_dir)
    if not log_path.exists():
        return 0

    cutoff_date = datetime.now() - timedelta(days=days_to_keep)
    deleted_count = 0

    for log_file in log_path.glob("compliance_scanner_*.log"):
        try:
            file_time = datetime.fromtimestamp(log_file.stat().st_mtime)
            if file_time < cutoff_date:
                log_file.unlink()
                deleted_count += 1
        except OSError:
            pass

    return deleted_count


# 便捷函数
def get_module_logger(module_name: str) -> logging.Logger:
    """获取模块日志记录器的便捷函数"""
    return get_logger(module_name)
