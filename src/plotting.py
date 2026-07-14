#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
绘图工具模块
===========
提供 matplotlib 可视化的通用工具函数，包括中文字体设置、样式配置、
图表保存等功能。所有可视化模块均依赖此模块完成基础绘图设置。

核心函数:
    setup_chinese_font() -- 自动检测并配置中文字体
    setup_style()        -- 设置 seaborn/matplotlib 绘图样式
    save_figure()        -- 统一保存图表（自动创建目录）
    get_color_palette()  -- 获取颜色调色板（优先使用配置文件中的颜色）
    get_output_dir()     -- 获取图表输出目录路径
"""
import os
import matplotlib
matplotlib.use("Agg")  # 使用非交互式后端，无需 GUI 环境
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
import numpy as np
from pathlib import Path


def _find_chinese_font():
    """自动搜索系统中可用的中文字体

    按优先级依次尝试常见的中文字体名称。

    Returns:
        matplotlib.font_manager.FontEntry 对象，若未找到则返回 None
    """
    candidates = ["SimHei", "Microsoft YaHei", "KaiTi", "SimSun", "STXihei", "STKaiti",
                  "PingFang SC", "Noto Sans CJK SC", "FangSong"]
    for f in fm.fontManager.ttflist:
        if f.name in candidates:
            return f
    return None


def setup_chinese_font():
    """配置 matplotlib 使用中文字体

    自动检测系统可用的中文字体，若未找到则回退到英文 DejaVu Sans。
    同时设置 axes.unicode_minus = False 以正常显示负号。

    Returns:
        找到的字体名称字符串，若未找到则返回 None
    """
    font_obj = _find_chinese_font()
    if font_obj is not None:
        fm.fontManager.addfont(font_obj.fname)
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = [font_obj.name, "DejaVu Sans"]
    else:
        plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]  # 回退到英文
    plt.rcParams["axes.unicode_minus"] = False  # 解决负号显示为方块的问题
    return font_obj.name if font_obj else None


def setup_style(style: str = "seaborn-v0_8-whitegrid"):
    """设置 matplotlib 全局绘图样式

    Args:
        style: matplotlib 样式表名称，默认为 seaborn 白底网格风格
    """
    try:
        plt.style.use(style)
    except Exception:
        plt.style.use("seaborn-v0_8-whitegrid")  # 样式不可用时回退


def save_figure(fig, filepath: str, dpi: int = 150, close: bool = True):
    """统一保存 matplotlib 图表

    Args:
        fig:      matplotlib Figure 对象
        filepath: 保存路径
        dpi:      图像分辨率（默认 150）
        close:    保存后是否关闭 figure（默认 True，释放内存）

    特性:
        - 自动创建输出目录
        - 使用 bbox_inches='tight' 避免标签被裁剪
        - 白色背景 + 无边框
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    fig.savefig(filepath, dpi=dpi, bbox_inches="tight", facecolor="white", edgecolor="none")
    if close:
        plt.close(fig)


def get_output_dir() -> str:
    """获取图表输出目录路径（从配置文件读取）

    Returns:
        图表输出目录的绝对路径
    """
    from src.config import get_config
    return get_config().output_figures_dir


def get_color_palette(n: int = 6):
    """获取颜色调色板

    优先使用 config.yaml 中定义的颜色方案，当需要的颜色数量
    超出配置数量时，使用 seaborn husl 自动扩展。

    Args:
        n: 需要的颜色数量

    Returns:
        长度为 n 的十六进制颜色码列表
    """
    from src.config import get_config
    palette = get_config().viz.color_palette
    if n <= len(palette):
        return palette[:n]
    return sns.color_palette("husl", n).as_hex()
