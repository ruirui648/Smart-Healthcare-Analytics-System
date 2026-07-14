#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志模块
=======
提供统一的日志管理功能，支持控制台彩色输出和文件持久化。

核心组件:
    ColoredFormatter -- 带 ANSI 颜色标记的日志格式化器
    LoggerMixin       -- 为任意类混入 logger 属性的 Mixin 类
    setup_logger()    -- 创建并配置 logger 实例
    get_logger()      -- 从全局配置自动获取日志参数并创建 logger

使用方式:
    from src.logger import get_logger
    logger = get_logger(__name__)
    logger.info("这是一条信息日志")
"""
import logging
import os
import sys
from datetime import datetime


class ColoredFormatter(logging.Formatter):
    """带颜色的控制台日志格式化器

    根据日志级别为输出添加 ANSI 颜色标记:
        DEBUG    -> 青色
        INFO     -> 绿色
        WARNING  -> 黄色
        ERROR    -> 红色
        CRITICAL -> 紫色
    """
    COLORS = {
        "DEBUG": "\033[36m",       # 青色
        "INFO": "\033[32m",        # 绿色
        "WARNING": "\033[33m",     # 黄色
        "ERROR": "\033[31m",       # 红色
        "CRITICAL": "\033[35m",    # 紫色
    }
    RESET = "\033[0m"              # 重置颜色

    def format(self, record):
        """格式化日志记录，为级别名和消息文本添加颜色"""
        # Windows 和 Linux/macOS 均支持 ANSI 颜色（现代终端）
        if sys.platform == "win32":
            color = self.COLORS.get(record.levelname, "")
            if color:
                record.levelname = f"{color}{record.levelname}{self.RESET}"
                record.msg = f"{color}{record.msg}{self.RESET}"
        else:
            color = self.COLORS.get(record.levelname, "")
            if color:
                record.levelname = f"{color}{record.levelname}{self.RESET}"
                record.msg = f"{color}{record.msg}{self.RESET}"
        return super().format(record)


class LoggerMixin:
    """日志混入类

    为任意类自动提供 self.logger 属性，无需手动创建 logger。
    使用示例:
        class MyModule(LoggerMixin):
            def do_something(self):
                self.logger.info("something done")
    """
    @property
    def logger(self):
        """惰性初始化 logger，以类名作为 logger 名称"""
        if not hasattr(self, "_logger"):
            self._logger = get_logger(self.__class__.__name__)
        return self._logger


def setup_logger(name: str, log_file: str = None, level: str = "INFO") -> logging.Logger:
    """创建并配置一个 logger 实例

    Args:
        name:     logger 名称（通常为 __name__ 或模块名）
        log_file: 日志文件路径，为 None 则只输出到控制台
        level:    日志级别字符串（DEBUG/INFO/WARNING/ERROR/CRITICAL）

    Returns:
        配置完成的 logging.Logger 实例

    特性:
        - 控制台输出带颜色标记（ColoredFormatter）
        - 文件输出使用完整时间戳格式
        - 自动清空已有 handler，避免重复输出
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()  # 清空已有 handler，防止重复添加

    # 日志格式: [时间] [级别] [名称] 消息内容
    fmt = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"

    # ── 控制台输出 handler（带颜色）──
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(ColoredFormatter(fmt, datefmt="%H:%M:%S"))
    logger.addHandler(console_handler)

    # ── 文件输出 handler（完整时间戳）──
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(fmt, datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """获取 logger（自动从全局配置读取日志文件路径和级别）

    Args:
        name: logger 名称

    Returns:
        配置完成的 logging.Logger 实例
    """
    from src.config import get_config
    cfg = get_config()
    return setup_logger(name, log_file=cfg.log_file, level=cfg.log_level)
