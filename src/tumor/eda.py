#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脑肿瘤 MRI 图像 EDA 模块
=======================
对脑肿瘤 MRI 图像数据集进行探索性数据分析 (Exploratory Data Analysis)，
包括:
    - scan_dataset()            -- 扫描数据集目录结构
    - analyze_class_distribution() -- 类别分布分析（训练/测试集数量、不平衡比）
    - analyze_image_sizes()     -- 图像尺寸分布分析（宽高均值/标准差）
    - analyze_pixel_intensity() -- 像素强度分布分析（灰度均值/标准差）

数据集结构:
    data/raw/
    ├── Training/    (训练集: glioma, meningioma, pituitary, notumor)
    └── Testing/     (测试集: 同上四类)

核心入口:
    run_eda(data_dir) -> dict
"""
import os
import cv2
import numpy as np
from pathlib import Path
from collections import defaultdict, Counter

from src.logger import get_logger
from src.config import get_config

logger = get_logger(__name__)

# 肿瘤类别英文 → 中文映射
CN_NAMES = {
    "glioma": "胶质瘤",
    "meningioma": "脑膜瘤",
    "pituitary": "垂体瘤",
    "notumor": "无肿瘤",
}


def scan_dataset(data_dir: str) -> dict:
    """扫描脑肿瘤数据集目录结构

    遍历 Training/Testing 两个子目录，统计每个类别下的图像文件。

    Args:
        data_dir: 数据集根目录路径

    Returns:
        {"Training": {"glioma": {"path": ..., "count": N, "image_paths": [...]}, ...},
         "Testing":  {...}}
    """
    logger.info("  扫描脑肿瘤数据集...")
    data = {"Training": {}, "Testing": {}}
    mri_path = Path(data_dir)

    for split_name in ["Training", "Testing"]:
        split_dir = mri_path / split_name
        if not split_dir.exists():
            logger.info(f"    目录不存在: {split_dir}")
            data[split_name] = {}
            continue

        # 遍历每个肿瘤类别的子目录
        for class_dir in split_dir.iterdir():
            if class_dir.is_dir():
                # 收集所有 jpg/png 图像文件
                images = list(class_dir.glob("*.jpg")) + list(class_dir.glob("*.png"))
                data[split_name][class_dir.name] = {
                    "path": str(class_dir),
                    "count": len(images),
                    "image_paths": [str(p) for p in images],
                }

    return data


def analyze_class_distribution(dataset_info: dict) -> dict:
    """分析训练集/测试集的类别分布

    计算每个类别在训练集和测试集中的样本数量、总数量，
    以及训练集的类别不平衡比（最大类别数 / 最小类别数）。

    Args:
        dataset_info: scan_dataset() 返回的数据集信息字典

    Returns:
        包含各类别分布统计的字典
    """
    # 提取训练/测试集中每个类别的样本数
    train_counts = {k: v["count"] for k, v in dataset_info.get("Training", {}).items()}
    test_counts = {k: v["count"] for k, v in dataset_info.get("Testing", {}).items()}

    all_classes = sorted(set(list(train_counts.keys()) + list(test_counts.keys())))
    total_train = sum(train_counts.values())
    total_test = sum(test_counts.values())

    # 构建每个类别的分布信息
    distribution = {}
    for cls in all_classes:
        distribution[cls] = {
            "cn_name": CN_NAMES.get(cls, cls),
            "train": train_counts.get(cls, 0),
            "test": test_counts.get(cls, 0),
            "total": train_counts.get(cls, 0) + test_counts.get(cls, 0),
        }

    # 计算类别不平衡比（最大样本数 / 最小样本数）
    train_max = max(train_counts.values()) if train_counts else 1
    train_min = min(train_counts.values()) if train_counts else 1
    imbalance = train_max / train_min if train_min > 0 else float("inf")

    logger.info(f"    训练集: {total_train} 张, 测试集: {total_test} 张")
    logger.info(f"    类别不平衡比: {imbalance:.2f}:1")

    return {
        "total_train": total_train,
        "total_test": total_test,
        "total": total_train + total_test,
        "num_classes": len(all_classes),
        "imbalance_ratio": round(imbalance, 2),
        "distribution": distribution,
    }


def analyze_image_sizes(dataset_info: dict, sample_per_class: int = 50) -> dict:
    """分析图像尺寸分布

    对每个类别抽样读取图像，统计宽高的均值、标准差等分布特征。

    Args:
        dataset_info:      数据集信息字典
        sample_per_class:  每类最多抽样数量（避免全量读取导致内存溢出）

    Returns:
        包含各类别尺寸统计和整体均值宽高的字典
    """
    logger.info("  分析图像尺寸分布...")
    sizes_by_class = defaultdict(list)

    # 遍历训练集和测试集，均匀抽样读取图像尺寸
    for split_name in ["Training", "Testing"]:
        split_data = dataset_info.get(split_name, {})
        for class_name, class_info in split_data.items():
            images = class_info.get("image_paths", [])
            step = max(1, len(images) // sample_per_class)  # 等间隔抽样
            sampled = images[::step][:sample_per_class]
            for img_path in sampled:
                try:
                    img = cv2.imread(img_path)
                    if img is not None:
                        sizes_by_class[class_name].append((img.shape[1], img.shape[0]))  # (width, height)
                except Exception:
                    pass

    # 按类别统计尺寸
    size_stats = {}
    for cls, sizes in sizes_by_class.items():
        if not sizes:
            continue
        widths = [s[0] for s in sizes]
        heights = [s[1] for s in sizes]
        size_stats[cls] = {
            "cn_name": CN_NAMES.get(cls, cls),
            "mean_width": round(np.mean(widths), 1),
            "std_width": round(np.std(widths), 1),
            "mean_height": round(np.mean(heights), 1),
            "std_height": round(np.std(heights), 1),
            "sample_count": len(sizes),
        }

    # 整体尺寸统计
    all_widths = [s[0] for sizes in sizes_by_class.values() for s in sizes]
    all_heights = [s[1] for sizes in sizes_by_class.values() for s in sizes]

    if all_widths:
        logger.info(f"    平均尺寸: {np.mean(all_widths):.0f} x {np.mean(all_heights):.0f}")

    return {
        "by_class": size_stats,
        "overall_mean_width": round(np.mean(all_widths), 1) if all_widths else 0,
        "overall_mean_height": round(np.mean(all_heights), 1) if all_heights else 0,
    }


def analyze_pixel_intensity(dataset_info: dict, sample_per_class: int = 30) -> dict:
    """分析像素强度（灰度值）分布

    仅从训练集中抽样读取灰度图像，统计每类的像素强度均值、
    标准差、最小值和最大值。

    Args:
        dataset_info:      数据集信息字典
        sample_per_class:  每类最多抽样数量

    Returns:
        各类别像素强度统计字典
    """
    logger.info("  分析像素强度分布...")
    intensity_stats = {}

    # 仅分析训练集（与模型训练数据一致）
    for split_name in ["Training"]:
        split_data = dataset_info.get(split_name, {})
        for class_name, class_info in split_data.items():
            images = class_info.get("image_paths", [])
            step = max(1, len(images) // sample_per_class)
            sampled = images[::step][:sample_per_class]

            means, stds = [], []
            for img_path in sampled:
                try:
                    img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)  # 以灰度模式读取
                    if img is not None:
                        means.append(np.mean(img))  # 该图像的像素均值
                        stds.append(np.std(img))    # 该图像的像素标准差
                except Exception:
                    pass

            if means:
                intensity_stats[class_name] = {
                    "cn_name": CN_NAMES.get(class_name, class_name),
                    "mean_intensity": round(np.mean(means), 1),  # 各类样本均值的平均
                    "std_intensity": round(np.mean(stds), 1),    # 各类样本标准差的平均
                    "min_intensity": round(np.min(means), 1),
                    "max_intensity": round(np.max(means), 1),
                    "sample_count": len(means),
                }

    return intensity_stats


def run_eda(data_dir: str = None) -> dict:
    """脑肿瘤 MRI 图像 EDA 入口函数

    依次执行数据集扫描、类别分布分析、图像尺寸分析和像素强度分析。

    Args:
        data_dir: 数据集根目录（默认从配置文件读取）

    Returns:
        包含 dataset_info、class_distribution、size_analysis、intensity_analysis 的字典
    """
    if data_dir is None:
        cfg = get_config()
        data_dir = cfg.paths.brain_tumor_dir

    logger.info("=" * 60)
    logger.info("  脑肿瘤 MRI 图像探索性分析 (EDA)")
    logger.info("=" * 60)

    # Step 1: 扫描数据集
    dataset_info = scan_dataset(data_dir)

    # 检查数据完整性
    if not dataset_info.get("Training") or not dataset_info.get("Testing"):
        logger.info("  ⚠ 训练集或测试集为空，跳过分析")
        return {"dataset_info": dataset_info, "class_distribution": {}, "size_analysis": {}, "intensity_analysis": {}}

    # Step 2-4: 各项分析
    class_dist = analyze_class_distribution(dataset_info)
    size_analysis = analyze_image_sizes(dataset_info)
    intensity_analysis = analyze_pixel_intensity(dataset_info)

    logger.info("  脑肿瘤 EDA 完成")
    return {
        "dataset_info": dataset_info,
        "class_distribution": class_dist,
        "size_analysis": size_analysis,
        "intensity_analysis": intensity_analysis,
    }
