#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医保数据统计分析模块
==================
基于 ETL 合并后的宽表进行多维度统计分析，包括:
    - person_profile()   -- 参保人画像分析（性别、年龄、参保类型等）
    - visit_analysis()   -- 就诊行为分析（就诊类型、科室、诊断等）
    - expense_analysis() -- 费用统计分析（总额、报销率、分类费用等）

核心入口:
    run_analysis(df_merged) -> dict
"""
import pandas as pd
import numpy as np
from collections import Counter

from src.logger import get_logger

logger = get_logger(__name__)


def person_profile(df_merged: pd.DataFrame) -> dict:
    """参保人画像分析

    分析参保人的基本人口学特征，包括性别分布、年龄统计、
    参保类型分布、地区分布、状态分布和年龄段分布。

    Args:
        df_merged: ETL 合并后的宽表

    Returns:
        包含各项画像统计指标的字典
    """
    logger.info("  参保人画像分析...")

    # 去重: 每人只计一次（groupby person_id + first）
    total_persons = df_merged["person_id"].nunique()

    gender_stats = df_merged.groupby("person_id")["gender"].first().value_counts().to_dict()

    age_stats = {
        "mean": round(df_merged.groupby("person_id")["age"].first().mean(), 1),
        "median": df_merged.groupby("person_id")["age"].first().median(),
        "min": int(df_merged.groupby("person_id")["age"].first().min()),
        "max": int(df_merged.groupby("person_id")["age"].first().max()),
    }

    insurance_type_stats = df_merged.groupby("person_id")["insurance_type"].first().value_counts().to_dict()
    region_stats = df_merged.groupby("person_id")["region"].first().value_counts().to_dict()
    status_stats = df_merged.groupby("person_id")["status"].first().value_counts().to_dict()

    if "age_group" in df_merged.columns:
        age_group_stats = df_merged.groupby("person_id")["age_group"].first().value_counts().to_dict()
    else:
        age_group_stats = {}

    return {
        "total_persons": total_persons,
        "gender": gender_stats,
        "age": age_stats,
        "insurance_type": insurance_type_stats,
        "region": region_stats,
        "status": status_stats,
        "age_group": age_group_stats,
    }


def visit_analysis(df_merged: pd.DataFrame) -> dict:
    """就诊行为分析

    分析就诊记录的分布规律，按就诊类型、科室、医院、诊断进行统计，
    并计算季度就诊趋势。

    Args:
        df_merged: ETL 合并后的宽表

    Returns:
        包含就诊分析结果的字典
    """
    logger.info("  就诊行为分析...")

    total_records = df_merged["record_id"].nunique()

    # 去重: 每条就诊记录只计一次
    visit_type_stats = df_merged.groupby("record_id")["visit_type"].first().value_counts().to_dict()
    department_stats = df_merged.groupby("record_id")["department"].first().value_counts().to_dict()
    hospital_stats = df_merged.groupby("record_id")["hospital"].first().value_counts().to_dict()

    # 高频诊断 Top 15
    top_diagnoses = (
        df_merged.groupby("record_id")["diagnosis"].first()
        .value_counts().head(15).to_dict()
    )

    # 季度就诊趋势
    if "year" in df_merged.columns and "quarter" in df_merged.columns:
        quarterly = (
            df_merged.groupby(["year", "quarter"])["record_id"]
            .nunique().reset_index(name="visit_count")
        )
    else:
        quarterly = pd.DataFrame()

    return {
        "total_records": total_records,
        "visit_type": visit_type_stats,
        "department": department_stats,
        "hospital": hospital_stats,
        "top_diagnoses": top_diagnoses,
        "quarterly_trend": quarterly,
    }


def expense_analysis(df_merged: pd.DataFrame) -> dict:
    """费用统计分析

    多维度分析医疗费用数据，包括:
        - 总费用、总报销、总自付、整体报销率
        - 人均费用和次均费用分布
        - 按费用类别、就诊类型、参保类型的费用统计
        - 费用 Top 10 参保人
        - 不同年龄段费用差异

    Args:
        df_merged: ETL 合并后的宽表

    Returns:
        包含费用分析结果的字典
    """
    logger.info("  费用统计分析...")

    # ── 整体费用指标 ──
    total_expense = df_merged["total_amount"].sum()
    total_reimbursed = df_merged["reimbursed_amount"].sum()
    total_self_paid = df_merged["self_paid_amount"].sum()
    overall_reimburse_rate = total_reimbursed / total_expense if total_expense > 0 else 0

    # 人均费用分布
    per_person = (
        df_merged.groupby("person_id")["total_amount"]
        .sum().describe().round(2).to_dict()
    )

    # 次均费用分布
    per_visit = (
        df_merged.groupby("record_id")["total_amount"]
        .sum().describe().round(2).to_dict()
    )

    # 按费用类别统计
    category_cost = (
        df_merged.groupby("item_category")["total_amount"]
        .sum().sort_values(ascending=False).to_dict()
    )

    # 按就诊类型统计平均费用
    visit_type_cost = (
        df_merged.groupby("visit_type")["total_amount"]
        .mean().round(2).sort_values(ascending=False).to_dict()
    )

    # 按参保类型统计费用
    insurance_type_cost = (
        df_merged.groupby("insurance_type")["total_amount"]
        .agg(["sum", "mean", "count"]).round(2)
    )

    # 费用最高前 10 人
    top10_expensive = (
        df_merged.groupby("person_id")["total_amount"]
        .sum().sort_values(ascending=False).head(10).to_dict()
    )

    # 按参保类型的报销率
    if "reimburse_rate" in df_merged.columns:
        reimburse_by_insurance = (
            df_merged.groupby("insurance_type")["reimburse_rate"]
            .mean().round(4).to_dict()
        )
    else:
        reimburse_by_insurance = {}

    # 按年龄段的费用统计
    if "age_group" in df_merged.columns:
        age_cost = (
            df_merged.groupby("age_group")["total_amount"]
            .agg(["mean", "median", "sum"]).round(2)
        )
    else:
        age_cost = pd.DataFrame()

    return {
        "total_expense": total_expense,
        "total_reimbursed": total_reimbursed,
        "total_self_paid": total_self_paid,
        "overall_reimburse_rate": round(overall_reimburse_rate, 4),
        "per_person_cost": per_person,
        "per_visit_cost": per_visit,
        "category_cost": category_cost,
        "visit_type_cost": visit_type_cost,
        "insurance_type_cost": insurance_type_cost,
        "top10_expensive": top10_expensive,
        "reimburse_by_insurance": reimburse_by_insurance,
        "age_cost": age_cost,
    }


def run_analysis(df_merged: pd.DataFrame) -> dict:
    """医保数据统计分析入口函数

    依次执行参保人画像、就诊行为分析和费用统计分析，
    汇总生成整体概览和分类结果。

    Args:
        df_merged: ETL 合并后的宽表

    Returns:
        包含 overall、profile、visit、expense 四个维度的统计字典
    """
    logger.info("=" * 60)
    logger.info("  医保数据统计分析")
    logger.info("=" * 60)

    # 三个分析维度
    profile = person_profile(df_merged)
    visit = visit_analysis(df_merged)
    expense = expense_analysis(df_merged)

    # 汇总整体概览
    overall = {
        "total_persons": profile["total_persons"],
        "total_records": visit["total_records"],
        "total_expense_rows": len(df_merged),
        "total_expense_amount": round(expense["total_expense"], 2),
        "overall_reimburse_rate": expense["overall_reimburse_rate"],
    }

    logger.info(f"  参保人数: {overall['total_persons']}")
    logger.info(f"  就诊记录: {overall['total_records']}")
    logger.info(f"  费用总额: {overall['total_expense_amount']:,.2f}")
    logger.info(f"  总报销率: {overall['overall_reimburse_rate']:.2%}")
    logger.info("  统计分析完成")

    return {
        "overall": overall,
        "profile": profile,
        "visit": visit,
        "expense": expense,
    }
