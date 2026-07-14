#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脑肿瘤 MRI 数据可视化模块
=======================
基于 EDA 分析结果生成脑肿瘤数据相关的可视化图表，包括:
    - plot_class_distribution()  -- 类别分布图（分组柱状图 + 饼图）
    - plot_size_distribution()   -- 图像尺寸分布图（柱状图 + 散点图）
    - plot_pixel_intensity()     -- 像素强度柱状图（带误差线）
    - plot_sample_images()       -- 样本图像展示网格

核心入口:
    run_visualization(eda_results, dataset_info, output_dir) -> dict
"""
import os
import cv2
import numpy as np
import matplotlib.pyplot as plt
from collections import defaultdict

from src.plotting import setup_chinese_font, setup_style, save_figure, get_color_palette, get_output_dir
from src.logger import get_logger

logger = get_logger(__name__)

# 模块加载时初始化字体和样式
setup_chinese_font()
setup_style()


def plot_class_distribution(eda_results: dict, output_dir: str):
    """绘制脑肿瘤图像类别分布图

    左图: 训练集/测试集分组柱状图
    右图: 各类别总样本占比饼图

    Args:
        eda_results: run_eda() 返回的 EDA 结果字典
        output_dir:  图表输出目录
    """
    class_dist = eda_results.get("class_distribution", {})
    if not class_dist or not class_dist.get("distribution"):
        logger.info("    无类别分布数据，跳过")
        return

    distribution = class_dist["distribution"]
    classes = list(distribution.keys())
    cn_names = [distribution[c]["cn_name"] for c in classes]  # 中文类别名
    train_counts = [distribution[c]["train"] for c in classes]
    test_counts = [distribution[c]["test"] for c in classes]
    colors = get_color_palette(len(classes))

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 左图: 分组柱状图
    x = range(len(classes))
    width = 0.35
    bars1 = axes[0].bar([i - width / 2 for i in x], train_counts, width, label="训练集", color="#4ECDC4", edgecolor="white")
    bars2 = axes[0].bar([i + width / 2 for i in x], test_counts, width, label="测试集", color="#FF6B6B", edgecolor="white")
    # 数值标签
    for bar, val in zip(bars1, train_counts):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 10, str(val), ha="center", fontsize=9, fontweight="bold")
    for bar, val in zip(bars2, test_counts):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 10, str(val), ha="center", fontsize=9, fontweight="bold")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cn_names, fontsize=11)
    axes[0].set_xlabel("肿瘤类别", fontsize=12)
    axes[0].set_ylabel("图像数量", fontsize=12)
    axes[0].set_title(f"脑肿瘤图像类别分布\n总计: {class_dist['total']:,} 张", fontsize=14, fontweight="bold")
    axes[0].legend()

    # 右图: 饼图
    total_all = sum(train_counts[i] + test_counts[i] for i in range(len(classes)))
    wedges, texts, autotexts = axes[1].pie(
        [train_counts[i] + test_counts[i] for i in range(len(classes))],
        labels=cn_names,
        autopct=lambda pct: f'{pct:.1f}%',
        startangle=90, colors=colors,
        textprops={"fontsize": 11},
    )
    for at in autotexts:
        at.set_fontweight("bold")
    axes[1].set_title("类别占比", fontsize=14, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "tumor_class_distribution.png"))


def plot_size_distribution(eda_results: dict, output_dir: str):
    """绘制图像尺寸分布图

    左图: 各类别平均宽高分组柱状图
    右图: 各类别 (平均宽, 平均高) 散点图

    Args:
        eda_results: run_eda() 返回的 EDA 结果字典
        output_dir:  图表输出目录
    """
    size_data = eda_results.get("size_analysis", {}).get("by_class", {})
    if not size_data:
        logger.info("    无尺寸分析数据，跳过")
        return

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    classes = list(size_data.keys())
    cn_names = [size_data[c]["cn_name"] for c in classes]
    colors = get_color_palette(len(classes))

    # 左图: 平均宽高柱状图
    mean_widths = [size_data[c]["mean_width"] for c in classes]
    mean_heights = [size_data[c]["mean_height"] for c in classes]
    x = range(len(classes))
    width = 0.3
    axes[0].bar([i - width / 2 for i in x], mean_widths, width, label="平均宽度", color=colors, edgecolor="white", alpha=0.8)
    axes[0].bar([i + width / 2 for i in x], mean_heights, width, label="平均高度", color=[c for c in colors], edgecolor="white", alpha=0.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cn_names, fontsize=11)
    axes[0].set_xlabel("肿瘤类别", fontsize=12)
    axes[0].set_ylabel("像素", fontsize=12)
    axes[0].set_title("各类别平均图像尺寸", fontsize=14, fontweight="bold")
    axes[0].legend()

    # 右图: 散点图（x=平均宽度, y=平均高度）
    for cls, info in size_data.items():
        axes[1].scatter(info["mean_width"], info["mean_height"], s=200, alpha=0.7, edgecolors="black", label=info["cn_name"])
    axes[1].set_xlabel("平均宽度 (px)", fontsize=12)
    axes[1].set_ylabel("平均高度 (px)", fontsize=12)
    axes[1].set_title("图像尺寸散点图", fontsize=14, fontweight="bold")
    axes[1].legend(fontsize=10)

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "tumor_size_distribution.png"))


def plot_pixel_intensity(eda_results: dict, output_dir: str):
    """绘制各类别像素强度分布柱状图（带误差线）

    展示每类肿瘤图像的像素强度均值及其标准差，
    帮助分析不同类别图像的灰度特征差异。

    Args:
        eda_results: run_eda() 返回的 EDA 结果字典
        output_dir:  图表输出目录
    """
    intensity_data = eda_results.get("intensity_analysis", {})
    if not intensity_data:
        logger.info("    无像素强度数据，跳过")
        return

    fig, ax = plt.subplots(figsize=(10, 6))
    classes = list(intensity_data.keys())
    cn_names = [intensity_data[c]["cn_name"] for c in classes]
    means = [intensity_data[c]["mean_intensity"] for c in classes]
    stds = [intensity_data[c]["std_intensity"] for c in classes]
    colors = get_color_palette(len(classes))

    x = range(len(classes))
    bars = ax.bar(x, means, yerr=stds, color=colors, edgecolor="white", capsize=8, alpha=0.8)
    # 在柱顶标注 mean±std
    for bar, mean_val, std_val in zip(bars, means, stds):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{mean_val:.0f}±{std_val:.0f}", ha="center", fontsize=10, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cn_names, fontsize=12)
    ax.set_xlabel("肿瘤类别", fontsize=12)
    ax.set_ylabel("平均像素强度", fontsize=12)
    ax.set_title("各类别像素强度分布\n(280种灰度范围)", fontsize=14, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "tumor_pixel_intensity.png"))


def plot_sample_images(dataset_info: dict, output_dir: str):
    """绘制脑肿瘤 MRI 样本图像展示网格

    每行对应一个肿瘤类别，每列展示该类的前 N 张样本图像。

    Args:
        dataset_info: 数据集信息字典（包含 Training 下的各类图像路径）
        output_dir:   图表输出目录
    """
    logger.info("  样本图像展示...")
    # 兼容两种传入格式
    training_data = dataset_info.get("dataset_info", {}).get("Training", {})
    if not training_data:
        training_data = dataset_info.get("Training", {})

    classes = sorted(training_data.keys())
    if not classes:
        logger.info("    无训练数据，跳过")
        return

    n_cols = 4  # 每类展示 4 张
    n_rows = len(classes)

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(12, 3 * n_rows))
    if n_rows == 1:
        axes = axes.reshape(1, -1)

    for row, cls in enumerate(classes):
        class_info = training_data[cls]
        cn_name = class_info.get("cn_name", cls)
        image_paths = class_info.get("image_paths", [])

        for col in range(n_cols):
            ax = axes[row, col]
            if col < len(image_paths):
                img = cv2.imread(image_paths[col])
                if img is not None:
                    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)  # BGR -> RGB
                    ax.imshow(img_rgb, cmap="gray")
                ax.set_title(f"{cn_name} #{col + 1}", fontsize=10)
            ax.axis("off")

    plt.suptitle("脑肿瘤 MRI 样本图像展示", fontsize=16, fontweight="bold", y=0.98)
    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "tumor_sample_images.png"))


def run_visualization(eda_results: dict, dataset_info: dict = None, output_dir: str = None):
    """脑肿瘤数据可视化入口函数

    依次生成 4 张分析图表:
        1. 类别分布图
        2. 图像尺寸分布图
        3. 像素强度分布图
        4. 样本图像展示

    Args:
        eda_results:  run_eda() 返回的 EDA 结果字典
        dataset_info: 数据集信息字典（可选，用于样本展示）
        output_dir:   图表输出目录（默认从配置文件读取）

    Returns:
        包含各图表文件路径的字典
    """
    if output_dir is None:
        output_dir = get_output_dir()
    os.makedirs(output_dir, exist_ok=True)

    logger.info("=" * 60)
    logger.info("  脑肿瘤数据可视化")
    logger.info("=" * 60)

    plot_class_distribution(eda_results, output_dir)
    plot_size_distribution(eda_results, output_dir)
    plot_pixel_intensity(eda_results, output_dir)

    # 样本图像展示（兼容不同入参格式）
    if dataset_info:
        plot_sample_images({"dataset_info": dataset_info, "Training": dataset_info.get("Training", {})}, output_dir)
    elif eda_results.get("dataset_info"):
        plot_sample_images(eda_results, output_dir)

    logger.info(f"  可视化图表已保存至: {output_dir}")
    logger.info("  脑肿瘤数据可视化完成")

    return {
        "class_distribution": os.path.join(output_dir, "tumor_class_distribution.png"),
        "size_distribution": os.path.join(output_dir, "tumor_size_distribution.png"),
        "pixel_intensity": os.path.join(output_dir, "tumor_pixel_intensity.png"),
        "sample_images": os.path.join(output_dir, "tumor_sample_images.png"),
    }
