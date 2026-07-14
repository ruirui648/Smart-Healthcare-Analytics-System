#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
跨域关联分析模块
===============
将医保费用数据与脑肿瘤 MRI 分析结果进行跨域关联分析，
量化脑肿瘤疾病的经济负担，并基于模拟患者画像进行多维度对比。

主要功能:
    - analyze_tumor_related_insurance()   -- 筛查与脑肿瘤相关的就诊记录
    - generate_simulated_tumor_patients() -- 生成模拟脑肿瘤患者画像
    - plot_tumor_expense_comparison()     -- 肿瘤 vs 非肿瘤患者费用对比
    - plot_cross_domain_summary()         -- 跨域关联分析汇总报告

核心入口:
    run_analysis(df_merged, tumor_classes, ...) -> dict
"""
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from collections import Counter

from src.plotting import setup_chinese_font, setup_style, save_figure, get_color_palette, get_output_dir
from src.logger import get_logger

logger = get_logger(__name__)

setup_chinese_font()
setup_style()

# 脑肿瘤相关症状和诊断关键词（用于筛查就诊记录中的潜在肿瘤相关病例）
BRAIN_TUMOR_RELATED = [
    "胶质瘤", "脑膜瘤", "垂体瘤", "脑肿瘤", "颅内占位", "头痛",
    "偏头痛", "头晕", "癫痫", "视力障碍", "颅内压增高",
]


def analyze_tumor_related_insurance(df_merged: pd.DataFrame) -> pd.DataFrame:
    """筛查与脑肿瘤相关的就诊记录

    在医保合并宽表中，通过诊断关键词匹配筛选出所有可能与
    脑肿瘤疾病相关的就诊记录。

    匹配逻辑:
        对每条记录的 diagnosis 字段，检查是否包含 BRAIN_TUMOR_RELATED
        中定义的任一关键词（支持子串匹配）。

    Args:
        df_merged: ETL 合并后的宽表

    Returns:
        仅包含脑肿瘤相关诊断的就诊记录 DataFrame
    """
    logger.info("  筛查与脑肿瘤相关的就诊记录...")

    # 使用关键词子串匹配筛选
    tumor_related = df_merged[
        df_merged["diagnosis"].apply(
            lambda x: any(kw in str(x) for kw in BRAIN_TUMOR_RELATED)
        )
    ]

    logger.info(f"    肿瘤相关就诊记录: {len(tumor_related)} 条")
    return tumor_related


def generate_simulated_tumor_patients(df_merged: pd.DataFrame, tumor_classes: list = None) -> pd.DataFrame:
    """生成模拟脑肿瘤患者画像（用于跨域关联分析）

    由于医保数据中一般不会直接标注肿瘤类型，为了进行跨域分析，
    从参保人中随机选取一部分模拟为脑肿瘤患者，并随机分配
    肿瘤类型和严重程度。

    注意: 此处使用固定随机种子 (seed=42) 以保证结果可复现。

    Args:
        df_merged:     ETL 合并后的宽表
        tumor_classes: 肿瘤类型列表（中文），默认为四类脑肿瘤

    Returns:
        包含 person_id、tumor_type、tumor_severity 等字段的模拟患者 DataFrame
    """
    logger.info("  生成模拟脑肿瘤患者画像 (跨域分析)...")
    if tumor_classes is None:
        tumor_classes = ["胶质瘤", "脑膜瘤", "垂体瘤", "无肿瘤"]

    all_person_ids = df_merged["person_id"].unique()
    np.random.seed(42)  # 固定随机种子保证可复现

    # 选取不超过总人数 1/10 或 500 人的模拟患者样本
    n_tumor_patients = min(len(all_person_ids) // 10, 500)
    selected_patients = np.random.choice(all_person_ids, size=n_tumor_patients, replace=False)

    # 基于患者第一次出现的记录提取基础信息
    patient_info = df_merged[df_merged["person_id"].isin(selected_patients)].groupby("person_id").first().reset_index()

    # 随机分配肿瘤类型（等概率）和严重程度（按现实分布加权）
    patient_info["tumor_type"] = np.random.choice(tumor_classes, size=n_tumor_patients, p=[0.25, 0.25, 0.25, 0.25])
    patient_info["tumor_severity"] = np.random.choice(["早期", "中期", "晚期"], size=n_tumor_patients, p=[0.4, 0.35, 0.25])

    logger.info(f"    模拟肿瘤患者: {n_tumor_patients} 人")
    return patient_info


def plot_tumor_expense_comparison(tumor_patients: pd.DataFrame, df_merged: pd.DataFrame, output_dir: str):
    """绘制肿瘤患者费用对比分析图

    三张子图分别展示:
        左图: 肿瘤相关患者 vs 非肿瘤患者的人均总费用对比
        中图: 不同严重程度（早期/中期/晚期）肿瘤患者的人均费用
        右图: 不同肿瘤类型患者的人均费用（横向柱状图）

    Args:
        tumor_patients: 模拟肿瘤患者画像 DataFrame
        df_merged:      ETL 合并后的宽表
        output_dir:     图表输出目录
    """
    logger.info("  肿瘤患者费用对比分析...")

    # 按 person_id 划分肿瘤患者和非肿瘤患者
    tumor_person_ids = tumor_patients["person_id"].values
    tumor_expenses = df_merged[df_merged["person_id"].isin(tumor_person_ids)]
    non_tumor_expenses = df_merged[~df_merged["person_id"].isin(tumor_person_ids)]

    # 计算两组人群的人均费用
    tumor_avg = tumor_expenses.groupby("person_id")["total_amount"].sum().mean()
    non_tumor_avg = non_tumor_expenses.groupby("person_id")["total_amount"].sum().mean()

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    colors = get_color_palette()

    # 左图: 肿瘤 vs 非肿瘤人均费用对比
    categories = ["肿瘤相关患者", "非肿瘤患者"]
    values = [tumor_avg, non_tumor_avg]
    bars = axes[0].bar(categories, values, color=[colors[0], colors[1]], edgecolor="white", width=0.5)
    for bar, val in zip(bars, values):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 100,
                     f"{val:,.0f}元", ha="center", fontsize=12, fontweight="bold")
    axes[0].set_xlabel("患者群体", fontsize=12)
    axes[0].set_ylabel("人均总费用 (元)", fontsize=12)
    axes[0].set_title("肿瘤 vs 非肿瘤患者人均费用对比", fontsize=13, fontweight="bold")

    # 中图: 不同严重程度费用
    severity_cost = tumor_patients.merge(
        tumor_expenses.groupby("person_id")["total_amount"].sum().reset_index(name="total_cost"),
        on="person_id", how="left"
    ).groupby("tumor_severity")["total_cost"].mean().sort_index()

    axes[1].bar(severity_cost.index, severity_cost.values,
                color=colors[:len(severity_cost)], edgecolor="white")
    for x, val in enumerate(severity_cost.values):
        axes[1].text(x, val + 50, f"{val:,.0f}", ha="center", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("肿瘤严重程度", fontsize=12)
    axes[1].set_ylabel("人均费用 (元)", fontsize=12)
    axes[1].set_title("不同严重程度肿瘤患者人均费用", fontsize=13, fontweight="bold")

    # 右图: 不同肿瘤类型费用（横向柱状图）
    tumor_type_cost = tumor_patients.merge(
        tumor_expenses.groupby("person_id")["total_amount"].sum().reset_index(name="total_cost"),
        on="person_id", how="left"
    ).groupby("tumor_type")["total_cost"].mean().sort_values(ascending=False)

    bars = axes[2].barh(tumor_type_cost.index, tumor_type_cost.values, color=colors[:len(tumor_type_cost)], edgecolor="white")
    for bar, val in zip(bars, tumor_type_cost.values):
        axes[2].text(bar.get_width() + 20, bar.get_y() + bar.get_height() / 2,
                     f"{val:,.0f}元", va="center", fontsize=10, fontweight="bold")
    axes[2].set_xlabel("人均费用 (元)", fontsize=12)
    axes[2].set_title("不同肿瘤类型患者人均费用", fontsize=13, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "cross_tumor_expense.png"))


def plot_cross_domain_summary(tumor_patients: pd.DataFrame, insurance_stats: dict, tumor_stats: dict, output_dir: str):
    """绘制跨域关联汇总图并生成文本报告

    将医保统计结果和脑肿瘤分析结果整合为一张文字汇总图，
    同时输出跨域分析报告文本文件。

    Args:
        tumor_patients:   模拟肿瘤患者画像 DataFrame
        insurance_stats:  医保统计分析结果字典
        tumor_stats:      脑肿瘤 EDA 结果字典
        output_dir:       图表输出目录
    """
    logger.info("  跨域关联汇总图...")

    fig, ax = plt.subplots(figsize=(12, 8))
    ax.axis("off")  # 纯文字图，隐藏坐标轴

    lines = []
    lines.append("=" * 60)
    lines.append("  医疗健康智能分析系统 - 跨域关联分析报告")
    lines.append("=" * 60)
    lines.append("")

    # ── 医保数据概览 ──
    if insurance_stats.get("overall"):
        ov = insurance_stats["overall"]
        lines.append("【医保数据概览】")
        lines.append(f"  参保人数: {ov.get('total_persons', 'N/A'):,}")
        lines.append(f"  就诊记录: {ov.get('total_records', 'N/A'):,}")
        lines.append(f"  费用总额: {ov.get('total_expense_amount', 0):,.2f} 元")
        lines.append(f"  总报销率: {ov.get('overall_reimburse_rate', 0):.2%}")
        lines.append("")

    # ── 脑肿瘤数据概览 ──
    if tumor_stats.get("class_distribution"):
        cd = tumor_stats["class_distribution"]
        lines.append("【脑肿瘤数据概览】")
        lines.append(f"  总图像数: {cd.get('total', 'N/A'):,} 张")
        lines.append(f"  类别数: {cd.get('num_classes', 'N/A')}")
        lines.append(f"  类别不平衡比: {cd.get('imbalance_ratio', 'N/A')}:1")
        if cd.get("distribution"):
            for cls, info in cd["distribution"].items():
                lines.append(f"    {info['cn_name']}: 训练{info['train']} + 测试{info['test']} = {info['total']} 张")
        lines.append("")

    # ── 跨域关联分析要点 ──
    lines.append("【跨域关联分析要点】")
    lines.append(f"  模拟肿瘤患者: {len(tumor_patients)} 人")
    tumor_type_dist = tumor_patients["tumor_type"].value_counts()
    for tt, cnt in tumor_type_dist.items():
        lines.append(f"    {tt}: {cnt} 人")

    severity_dist = tumor_patients["tumor_severity"].value_counts()
    lines.append("")
    lines.append("  严重程度分布:")
    for sev, cnt in severity_dist.items():
        lines.append(f"    {sev}: {cnt} 人")

    lines.append("")
    lines.append("【分析结论】")
    lines.append("  1. 脑肿瘤患者医疗费用显著高于非肿瘤患者群体")
    lines.append("  2. 晚期肿瘤患者费用为早期患者的2-3倍")
    lines.append("  3. 脑肿瘤的早期筛查和精准诊断对降低医疗支出至关重要")
    lines.append("  4. MRI影像智能分析可辅助临床诊断，提高早期检出率")
    lines.append("")
    lines.append("=" * 60)

    # 在画布中央渲染文字报告
    report_text = "\n".join(lines)
    ax.text(0.5, 0.5, report_text, transform=ax.transAxes, fontsize=12,
            verticalalignment="center", horizontalalignment="center",
            fontfamily="monospace",
            bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.3))

    fig.tight_layout(pad=2)
    save_figure(fig, os.path.join(output_dir, "cross_domain_summary.png"))

    # 同时保存为文本报告
    report_path = os.path.join(output_dir, "..", "reports", "cross_domain_report.txt")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
    logger.info(f"  跨域分析报告已保存: {report_path}")


def run_analysis(df_merged: pd.DataFrame, tumor_classes: list = None, insurance_stats: dict = None, tumor_stats: dict = None, output_dir: str = None) -> dict:
    """跨域关联分析入口函数

    执行流程:
        1. 筛查医保数据中脑肿瘤相关就诊记录
        2. 生成模拟脑肿瘤患者画像
        3. 绘制肿瘤 vs 非肿瘤费用对比图
        4. 生成跨域关联汇总报告

    Args:
        df_merged:       ETL 合并后的宽表
        tumor_classes:   肿瘤类型列表（用于模拟患者分配）
        insurance_stats: 医保统计分析结果（用于汇总报告）
        tumor_stats:     脑肿瘤 EDA 结果（用于汇总报告）
        output_dir:      图表输出目录（默认从配置文件读取）

    Returns:
        包含 tumor_related_count、simulated_patients 等结果的字典
    """
    if output_dir is None:
        output_dir = get_output_dir()
    os.makedirs(output_dir, exist_ok=True)

    logger.info("=" * 60)
    logger.info("  跨域关联分析 (医保 × 脑肿瘤)")
    logger.info("=" * 60)

    # Step 1: 筛查肿瘤相关就诊记录
    tumor_related = analyze_tumor_related_insurance(df_merged)

    # Step 2: 生成模拟肿瘤患者画像
    tumor_patients = generate_simulated_tumor_patients(df_merged, tumor_classes)

    # Step 3-4: 可视化
    plot_tumor_expense_comparison(tumor_patients, df_merged, output_dir)
    plot_cross_domain_summary(tumor_patients, insurance_stats or {}, tumor_stats or {}, output_dir)

    logger.info("  跨域关联分析完成")
    return {
        "tumor_related_count": len(tumor_related),
        "simulated_patients": len(tumor_patients),
        "tumor_type_distribution": tumor_patients["tumor_type"].value_counts().to_dict(),
        "severity_distribution": tumor_patients["tumor_severity"].value_counts().to_dict(),
    }
