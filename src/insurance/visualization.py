#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医保数据可视化模块
================
基于医保合并宽表生成各类统计图表，包括:
    - plot_age_distribution()    -- 年龄分布图（直方图 + 年龄段柱状图）
    - plot_gender_distribution() -- 性别饼图
    - plot_insurance_type()      -- 参保类型柱状图 + 饼图
    - plot_department_visit()    -- 科室就诊横向柱状图 (Top 15)
    - plot_expense_breakdown()   -- 费用构成（类别饼图 + 类型柱状图 + 报销率）
    - plot_quarterly_trend()     -- 月度就诊与费用趋势折线图
    - plot_region_cost()         -- 地区费用分析图
    - plot_correlation_heatmap() -- 数值特征相关性热力图

核心入口:
    run_visualization(df_merged, output_dir) -> dict
"""
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from src.plotting import setup_chinese_font, setup_style, save_figure, get_color_palette, get_output_dir
from src.logger import get_logger

logger = get_logger(__name__)

# 模块加载时自动初始化中文字体和绘图样式
setup_chinese_font()
setup_style()


def plot_age_distribution(df_merged: pd.DataFrame, output_dir: str):
    """绘制参保人员年龄分布图

    左图: 年龄直方图（标注中位数和平均值线）
    右图: 年龄段分组柱状图
    """
    logger.info("  年龄分布图...")
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 每人只取一个年龄值
    person_age = df_merged.groupby("person_id")["age"].first()

    # 左图: 年龄直方图
    axes[0].hist(person_age, bins=30, color="#4ECDC4", edgecolor="white", alpha=0.8)
    axes[0].axvline(person_age.median(), color="red", linestyle="--", linewidth=2, label=f'中位年龄: {person_age.median():.0f}')
    axes[0].axvline(person_age.mean(), color="orange", linestyle="--", linewidth=2, label=f'平均年龄: {person_age.mean():.1f}')
    axes[0].set_xlabel("年龄", fontsize=12)
    axes[0].set_ylabel("人数", fontsize=12)
    axes[0].set_title("参保人员年龄分布", fontsize=14, fontweight="bold")
    axes[0].legend()

    # 右图: 年龄段柱状图
    if "age_group" in df_merged.columns:
        age_group_counts = df_merged.groupby("person_id")["age_group"].first().value_counts()
        age_order = ["0-18岁", "19-35岁", "36-50岁", "51-65岁", "65岁以上"]
        age_group_counts = age_group_counts.reindex([x for x in age_order if x in age_group_counts.index])
        colors = get_color_palette(len(age_group_counts))
        axes[1].bar(age_group_counts.index.astype(str), age_group_counts.values, color=colors, edgecolor="white")
        axes[1].set_xlabel("年龄段", fontsize=12)
        axes[1].set_ylabel("人数", fontsize=12)
        axes[1].set_title("年龄段分布", fontsize=14, fontweight="bold")
        axes[1].tick_params(axis="x", rotation=30)

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_age_distribution.png"))


def plot_gender_distribution(df_merged: pd.DataFrame, output_dir: str):
    """绘制参保人员性别分布饼图"""
    logger.info("  性别分布图...")
    person_gender = df_merged.groupby("person_id")["gender"].first().value_counts()

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = ["#FF6B6B", "#4ECDC4"]  # 男女配色
    n_cats = len(person_gender)
    wedges, texts, autotexts = ax.pie(
        person_gender.values, labels=person_gender.index,
        autopct="%1.1f%%", startangle=90, colors=colors[:n_cats],
        explode=tuple([0.02] * n_cats), textprops={"fontsize": 12},
    )
    for at in autotexts:
        at.set_fontweight("bold")
    ax.set_title("参保人员性别分布", fontsize=16, fontweight="bold")
    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_gender.png"))


def plot_insurance_type(df_merged: pd.DataFrame, output_dir: str):
    """绘制参保类型分布图

    左图: 柱状图（带数值标签）
    右图: 饼图（带百分比）
    """
    logger.info("  参保类型分布图...")
    type_counts = df_merged.groupby("person_id")["insurance_type"].first().value_counts()

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    colors = get_color_palette(len(type_counts))

    # 左图: 柱状图
    bars = axes[0].bar(type_counts.index, type_counts.values, color=colors, edgecolor="white")
    for bar, val in zip(bars, type_counts.values):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 10,
                     str(val), ha="center", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("参保类型", fontsize=12)
    axes[0].set_ylabel("人数", fontsize=12)
    axes[0].set_title("参保类型分布", fontsize=14, fontweight="bold")

    # 右图: 饼图
    wedges, texts, autotexts = axes[1].pie(
        type_counts.values, labels=type_counts.index,
        autopct="%1.1f%%", startangle=90, colors=colors,
        textprops={"fontsize": 11},
    )
    for at in autotexts:
        at.set_fontweight("bold")
    axes[1].set_title("参保类型占比", fontsize=14, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_type.png"))


def plot_department_visit(df_merged: pd.DataFrame, output_dir: str):
    """绘制科室就诊分布横向柱状图 (Top 15)"""
    logger.info("  科室就诊分布图...")
    dept_counts = df_merged.groupby("record_id")["department"].first().value_counts().head(15)

    fig, ax = plt.subplots(figsize=(12, 6))
    colors = get_color_palette(len(dept_counts))
    # 横向柱状图: 反转顺序使最大值在顶部
    bars = ax.barh(dept_counts.index[::-1], dept_counts.values[::-1], color=colors[::-1], edgecolor="white")
    for bar, val in zip(bars, dept_counts.values[::-1]):
        ax.text(bar.get_width() + 2, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=10, fontweight="bold")
    ax.set_xlabel("就诊次数", fontsize=12)
    ax.set_title("科室就诊分布 (Top 15)", fontsize=14, fontweight="bold")
    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_department.png"))


def plot_expense_breakdown(df_merged: pd.DataFrame, output_dir: str):
    """绘制费用构成分析图

    左图: 费用类别饼图
    中图: 各就诊类型平均费用柱状图
    右图: 各参保类型报销比例柱状图
    """
    logger.info("  费用构成分析图...")
    category_cost = df_merged.groupby("item_category")["total_amount"].sum().sort_values(ascending=False)
    visit_type_cost = df_merged.groupby("visit_type")["total_amount"].mean().sort_values(ascending=False)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    colors = get_color_palette()

    # 左图: 费用类别占比
    wedges, texts, autotexts = axes[0].pie(
        category_cost.values, labels=category_cost.index,
        autopct="%1.1f%%", startangle=90, colors=colors,
        textprops={"fontsize": 11},
    )
    for at in autotexts:
        at.set_fontweight("bold")
    axes[0].set_title("费用类别占比", fontsize=14, fontweight="bold")

    # 中图: 各就诊类型平均费用
    bars = axes[1].bar(visit_type_cost.index, visit_type_cost.values, color=colors[:len(visit_type_cost)], edgecolor="white")
    for bar, val in zip(bars, visit_type_cost.values):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 50,
                     f"{val:,.0f}", ha="center", fontsize=10, fontweight="bold")
    axes[1].set_xlabel("就诊类型", fontsize=12)
    axes[1].set_ylabel("平均费用 (元)", fontsize=12)
    axes[1].set_title("各类型就诊平均费用", fontsize=14, fontweight="bold")

    # 右图: 各参保类型报销比例
    reimburse_by_ins = df_merged.groupby("insurance_type").agg(
        total=("total_amount", "sum"),
        reimbursed=("reimbursed_amount", "sum"),
    )
    reimburse_by_ins["rate"] = reimburse_by_ins["reimbursed"] / reimburse_by_ins["total"]
    bars = axes[2].bar(reimburse_by_ins.index, reimburse_by_ins["rate"] * 100, color=colors[:len(reimburse_by_ins)], edgecolor="white")
    for bar, val in zip(bars, reimburse_by_ins["rate"]):
        axes[2].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                     f"{val*100:.1f}%", ha="center", fontsize=10, fontweight="bold")
    axes[2].set_xlabel("参保类型", fontsize=12)
    axes[2].set_ylabel("报销比例 (%)", fontsize=12)
    axes[2].set_title("各类型报销比例", fontsize=14, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_expense_breakdown.png"))


def plot_quarterly_trend(df_merged: pd.DataFrame, output_dir: str):
    """绘制月度就诊与费用趋势折线图

    左图: 月度就诊人次
    右图: 月度费用总额（万元）
    """
    logger.info("  季度趋势图...")
    if "year" not in df_merged.columns or "month" not in df_merged.columns:
        logger.info("    无时间字段，跳过")
        return

    df_copy = df_merged.copy()
    df_copy["year_month"] = df_copy["year"].astype(str) + "-" + df_copy["month"].astype(str).str.zfill(2)

    # 按月聚合
    monthly = df_copy.groupby("year_month").agg(
        visits=("record_id", "nunique"),
        total_amount=("total_amount", "sum"),
    ).reset_index().sort_values("year_month")

    fig, axes = plt.subplots(1, 2, figsize=(16, 5))

    # 左图: 就诊人次趋势
    axes[0].plot(range(len(monthly)), monthly["visits"], marker="o", color="#FF6B6B", linewidth=2, markersize=6)
    axes[0].set_xlabel("月份", fontsize=12)
    axes[0].set_ylabel("就诊人次", fontsize=12)
    axes[0].set_title("月度就诊趋势", fontsize=14, fontweight="bold")
    axes[0].set_xticks(range(0, len(monthly), max(1, len(monthly) // 6)))
    axes[0].set_xticklabels(monthly["year_month"].iloc[::max(1, len(monthly) // 6)], rotation=45)

    # 右图: 费用趋势
    axes[1].plot(range(len(monthly)), monthly["total_amount"] / 10000, marker="s", color="#45B7D1", linewidth=2, markersize=6)
    axes[1].set_xlabel("月份", fontsize=12)
    axes[1].set_ylabel("费用总额 (万元)", fontsize=12)
    axes[1].set_title("月度费用趋势", fontsize=14, fontweight="bold")
    axes[1].set_xticks(range(0, len(monthly), max(1, len(monthly) // 6)))
    axes[1].set_xticklabels(monthly["year_month"].iloc[::max(1, len(monthly) // 6)], rotation=45)

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_quarterly_trend.png"))


def plot_region_cost(df_merged: pd.DataFrame, output_dir: str):
    """绘制地区费用分析图

    左图: 各地区费用总额柱状图
    右图: 参保人数 vs 人均费用散点图（气泡大小表示总费用）
    """
    logger.info("  地区费用分析图...")
    region_cost = df_merged.groupby("region").agg(
        person_count=("person_id", "nunique"),
        total_amount=("total_amount", "sum"),
        avg_amount=("total_amount", "mean"),
    ).sort_values("total_amount", ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(16, 5))
    colors = get_color_palette(len(region_cost))

    # 左图: 各地区费用柱状图
    bars = axes[0].bar(region_cost.index, region_cost["total_amount"] / 10000, color=colors, edgecolor="white")
    for bar, val in zip(bars, region_cost["total_amount"]):
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                     f"{val/10000:.1f}万", ha="center", fontsize=9, fontweight="bold")
    axes[0].set_xlabel("地区", fontsize=12)
    axes[0].set_ylabel("费用总额 (万元)", fontsize=12)
    axes[0].set_title("各地区费用总额", fontsize=14, fontweight="bold")
    axes[0].tick_params(axis="x", rotation=45)

    # 右图: 散点图（气泡大小反映总费用规模）
    axes[1].scatter(region_cost["person_count"], region_cost["avg_amount"],
                    s=region_cost["total_amount"] / region_cost["total_amount"].max() * 500,
                    c=range(len(region_cost)), cmap="viridis", alpha=0.7, edgecolors="black")
    for idx, row in region_cost.iterrows():
        axes[1].annotate(idx, (row["person_count"], row["avg_amount"]), fontsize=8, ha="center", va="bottom")
    axes[1].set_xlabel("参保人数", fontsize=12)
    axes[1].set_ylabel("人均费用 (元)", fontsize=12)
    axes[1].set_title("参保人数 vs 人均费用", fontsize=14, fontweight="bold")

    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_region_cost.png"))


def plot_correlation_heatmap(df_merged: pd.DataFrame, output_dir: str):
    """绘制数值特征相关性热力图

    筛选数值型字段（年龄、数量、单价、总费用、报销额、自付额、报销率），
    使用 seaborn 热力图展示它们之间的相关性矩阵。
    """
    logger.info("  相关性热力图...")
    numeric_cols = df_merged.select_dtypes(include=[np.number]).columns.tolist()
    target_cols = ["age", "quantity", "unit_price", "total_amount", "reimbursed_amount", "self_paid_amount", "reimburse_rate"]
    available_cols = [c for c in target_cols if c in numeric_cols]

    if len(available_cols) < 2:
        logger.info("    数值列不足，跳过")
        return

    corr = df_merged[available_cols].corr()

    fig, ax = plt.subplots(figsize=(10, 8))
    mask = np.triu(np.ones_like(corr, dtype=bool))  # 上三角遮罩（只显示下三角）
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r",
                center=0, square=True, linewidths=0.5, ax=ax,
                cbar_kws={"shrink": 0.8})
    ax.set_title("数值特征相关性热力图", fontsize=16, fontweight="bold")
    fig.tight_layout()
    save_figure(fig, os.path.join(output_dir, "insurance_correlation.png"))


def run_visualization(df_merged: pd.DataFrame, output_dir: str = None):
    """医保数据可视化入口函数

    依次生成 8 张分析图表:
        1. 年龄分布图
        2. 性别分布图
        3. 参保类型分布图
        4. 科室就诊分布图
        5. 费用构成分析图
        6. 季度趋势图
        7. 地区费用分析图
        8. 相关性热力图

    Args:
        df_merged:  ETL 合并后的宽表
        output_dir: 图表输出目录（默认从配置文件读取）

    Returns:
        包含各图表文件路径的字典
    """
    if output_dir is None:
        output_dir = get_output_dir()
    os.makedirs(output_dir, exist_ok=True)

    logger.info("=" * 60)
    logger.info("  医保数据可视化")
    logger.info("=" * 60)

    plot_age_distribution(df_merged, output_dir)
    plot_gender_distribution(df_merged, output_dir)
    plot_insurance_type(df_merged, output_dir)
    plot_department_visit(df_merged, output_dir)
    plot_expense_breakdown(df_merged, output_dir)
    plot_quarterly_trend(df_merged, output_dir)
    plot_region_cost(df_merged, output_dir)
    plot_correlation_heatmap(df_merged, output_dir)

    logger.info(f"  可视化图表已保存至: {output_dir}")
    logger.info("  医保数据可视化完成")

    return {
        "age_distribution": os.path.join(output_dir, "insurance_age_distribution.png"),
        "gender": os.path.join(output_dir, "insurance_gender.png"),
        "insurance_type": os.path.join(output_dir, "insurance_type.png"),
        "department": os.path.join(output_dir, "insurance_department.png"),
        "expense_breakdown": os.path.join(output_dir, "insurance_expense_breakdown.png"),
        "quarterly_trend": os.path.join(output_dir, "insurance_quarterly_trend.png"),
        "region_cost": os.path.join(output_dir, "insurance_region_cost.png"),
        "correlation": os.path.join(output_dir, "insurance_correlation.png"),
    }
