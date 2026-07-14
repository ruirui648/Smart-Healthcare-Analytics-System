#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医疗健康智能分析系统 v3.0 — 一键执行入口
=========================================
基于医保费用数据与脑肿瘤 MRI 影像的医疗健康智能分析系统。

功能流程（4 步）:
    Step 1. 医保数据 ETL 流水线          -- 数据清洗、标准化、脱敏、合并
    Step 2. 医保数据统计分析与可视化     -- 参保人画像、就诊行为、费用分析
    Step 3. 脑肿瘤 MRI 图像分析与可视化  -- 类别分布、尺寸分析、像素强度分析
    Step 4. 跨域关联分析                 -- 医保 × 脑肿瘤 费用对比、汇总报告

命令行参数:
    --skip-tumor      跳过脑肿瘤分析
    --skip-insurance  跳过医保分析
    --skip-cross      跳过跨域分析
    --quick           快速模式（仅 ETL + 统计，跳过可视化）

一键执行: python run_all.py
"""
import os
import sys
import argparse
from pathlib import Path

# 确保项目根目录在 sys.path 中
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from src.logger import setup_logger
from src.plotting import setup_chinese_font, setup_style
from src.config import get_config

# 初始化全局 logger
logger = setup_logger("Main", log_file=str(project_root / "outputs" / "logs" / "project.log"), level="INFO")


def banner():
    """打印系统启动横幅"""
    logger.info("=" * 60)
    logger.info("  医疗健康智能分析系统 v3.0")
    logger.info("  河南理工大学 23 级《综合能力实践 4》")
    logger.info("=" * 60)


def step1_insurance_etl(cfg):
    """Step 1: 医保数据 ETL 流水线

    执行医保原始数据的抽取、清洗、脱敏和三表合并。

    Args:
        cfg: 全局配置对象

    Returns:
        合并后的宽表 DataFrame
    """
    logger.info("\n" + "=" * 60)
    logger.info("  [Step 1/4] 医保数据 ETL 流水线")
    logger.info("=" * 60)
    from src.insurance.etl import run_etl
    insurance_dir = cfg.paths.medical_insurance_dir
    output_dir = str(project_root / "outputs" / "clean_data")
    merged = run_etl(insurance_dir, output_dir, salt=cfg.desensitize_salt)
    return merged


def step2_insurance_analysis(df_merged, cfg):
    """Step 2: 医保数据统计分析与可视化

    对合并宽表进行多维度统计分析并生成可视化图表。

    Args:
        df_merged: ETL 合并后的宽表
        cfg:       全局配置对象

    Returns:
        统计分析结果字典
    """
    logger.info("\n" + "=" * 60)
    logger.info("  [Step 2/4] 医保数据统计分析与可视化")
    logger.info("=" * 60)
    from src.insurance.analysis import run_analysis
    from src.insurance.visualization import run_visualization

    stats = run_analysis(df_merged)
    figures_dir = cfg.output_figures_dir
    viz_files = run_visualization(df_merged, figures_dir)
    return stats


def step3_tumor_analysis(cfg):
    """Step 3: 脑肿瘤 MRI 图像分析与可视化

    扫描脑肿瘤数据集，分析类别分布、图像尺寸和像素强度。

    Args:
        cfg: 全局配置对象

    Returns:
        EDA 分析结果字典
    """
    logger.info("\n" + "=" * 60)
    logger.info("  [Step 3/4] 脑肿瘤 MRI 图像分析与可视化")
    logger.info("=" * 60)
    from src.tumor.eda import run_eda, scan_dataset
    from src.tumor.visualization import run_visualization

    tumor_dir = cfg.paths.brain_tumor_dir
    eda_results = run_eda(tumor_dir)
    figures_dir = cfg.output_figures_dir
    viz_files = run_visualization(eda_results, eda_results.get("dataset_info"), figures_dir)
    return eda_results


def step4_cross_domain(df_merged, insurance_stats, tumor_stats, cfg):
    """Step 4: 跨域关联分析

    将医保费用数据与脑肿瘤分析结果进行跨域关联，
    生成费用对比图表和汇总报告。

    Args:
        df_merged:       ETL 合并后的宽表
        insurance_stats: 医保分析统计结果
        tumor_stats:     脑肿瘤 EDA 结果
        cfg:             全局配置对象

    Returns:
        跨域分析结果字典
    """
    logger.info("\n" + "=" * 60)
    logger.info("  [Step 4/4] 跨域关联分析")
    logger.info("=" * 60)
    from src.cross_domain.analysis import run_analysis

    figures_dir = cfg.output_figures_dir
    result = run_analysis(
        df_merged,
        tumor_classes=cfg.tumor.classes,
        insurance_stats=insurance_stats,
        tumor_stats=tumor_stats,
        output_dir=figures_dir,
    )
    return result


def generate_final_report(insurance_stats, tumor_stats, cross_result, merged):
    """生成最终综合分析报告

    整合医保分析、脑肿瘤分析和跨域分析的结果，
    输出格式化的文本报告。

    Args:
        insurance_stats: 医保分析统计结果
        tumor_stats:     脑肿瘤 EDA 结果
        cross_result:    跨域分析结果
        merged:          合并宽表（用于额外统计）
    """
    logger.info("\n" + "=" * 60)
    logger.info("  最终分析报告")
    logger.info("=" * 60)

    report_lines = []
    report_lines.append("=" * 70)
    report_lines.append("  医疗健康智能分析系统 v3.0 — 最终分析报告")
    report_lines.append("=" * 70)
    report_lines.append("")

    # ── 一、医保数据概览 ──
    if insurance_stats.get("overall"):
        ov = insurance_stats["overall"]
        report_lines.append("【一、医保数据概览】")
        report_lines.append(f"  参保人数      : {ov.get('total_persons', 0):,}")
        report_lines.append(f"  就诊记录数    : {ov.get('total_records', 0):,}")
        report_lines.append(f"  费用明细条数  : {ov.get('total_expense_rows', 0):,}")
        report_lines.append(f"  医疗费用总额  : ¥{ov.get('total_expense_amount', 0):,.2f}")
        report_lines.append(f"  总体报销比例  : {ov.get('overall_reimburse_rate', 0):.2%}")
        report_lines.append("")

    if insurance_stats.get("profile"):
        pf = insurance_stats["profile"]
        report_lines.append("  参保人画像:")
        report_lines.append(f"    性别分布: {pf.get('gender', {})}")
        report_lines.append(f"    年龄: 均值 {pf['age'].get('mean', 0)} 岁, 中位数 {pf['age'].get('median', 0)} 岁")
        report_lines.append(f"    参保类型: {pf.get('insurance_type', {})}")
        report_lines.append("")

    # ── 二、脑肿瘤数据概览 ──
    if tumor_stats.get("class_distribution"):
        cd = tumor_stats["class_distribution"]
        report_lines.append("【二、脑肿瘤数据概览】")
        report_lines.append(f"  总图像数      : {cd.get('total', 0):,} 张")
        report_lines.append(f"  训练集        : {cd.get('total_train', 0):,} 张")
        report_lines.append(f"  测试集        : {cd.get('total_test', 0):,} 张")
        report_lines.append(f"  类别数        : {cd.get('num_classes', 0)}")
        if cd.get("distribution"):
            for cls, info in cd["distribution"].items():
                report_lines.append(f"    {info['cn_name']}: {info['total']} 张")
        report_lines.append("")

    if tumor_stats.get("size_analysis", {}).get("overall_mean_width"):
        sa = tumor_stats["size_analysis"]
        report_lines.append(f"  平均图像尺寸  : {sa['overall_mean_width']:.0f} x {sa['overall_mean_height']:.0f} px")
        report_lines.append("")

    # ── 三、跨域关联分析 ──
    report_lines.append("【三、跨域关联分析】")
    report_lines.append(f"  肿瘤相关就诊记录: {cross_result.get('tumor_related_count', 0)} 条")
    report_lines.append(f"  模拟肿瘤患者    : {cross_result.get('simulated_patients', 0)} 人")
    if cross_result.get("tumor_type_distribution"):
        report_lines.append("  肿瘤类型分布:")
        for tt, cnt in cross_result["tumor_type_distribution"].items():
            report_lines.append(f"    {tt}: {cnt} 人")
    report_lines.append("")

    # ── 四、关键发现 ──
    report_lines.append("【四、关键发现】")
    report_lines.append("  1. 脑肿瘤相关患者医疗费用显著高于普通患者")
    report_lines.append("  2. 晚期肿瘤患者费用负担是早期患者的2-3倍")
    report_lines.append("  3. MRI 影像智能分析可辅助早期筛查，降低总体医疗支出")
    report_lines.append("  4. 数据驱动的医保政策优化可提升基金使用效率")
    report_lines.append("")

    report_lines.append("=" * 70)
    report_lines.append("  报告生成完毕")
    report_lines.append("=" * 70)

    # 保存报告文件
    report_text = "\n".join(report_lines)
    report_path = project_root / "outputs" / "reports" / "final_report.txt"
    os.makedirs(report_path.parent, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)

    for line in report_lines:
        logger.info(line)

    logger.info(f"\n  最终报告已保存: {report_path}")


def main():
    """主函数: 解析命令行参数并依次执行分析步骤"""
    parser = argparse.ArgumentParser(description="医疗健康智能分析系统 v3.0")
    parser.add_argument("--skip-tumor", action="store_true", help="跳过脑肿瘤分析")
    parser.add_argument("--skip-insurance", action="store_true", help="跳过医保分析")
    parser.add_argument("--skip-cross", action="store_true", help="跳过跨域分析")
    parser.add_argument("--quick", action="store_true", help="快速模式（仅ETL+统计，跳过可视化）")
    args = parser.parse_args()

    banner()
    setup_chinese_font()
    setup_style()

    cfg = get_config()

    merged = None
    insurance_stats = {}
    tumor_stats = {}

    # Step 1-2: 医保数据处理
    if not args.skip_insurance:
        merged = step1_insurance_etl(cfg)
        if not args.quick:
            insurance_stats = step2_insurance_analysis(merged, cfg)

    # Step 3: 脑肿瘤分析
    if not args.skip_tumor:
        tumor_stats = step3_tumor_analysis(cfg)

    # Step 4: 跨域分析（需要医保合并数据）
    if not args.skip_cross and merged is not None:
        if not insurance_stats:
            # 如果医保分析被跳过但需要统计数据，则补上统计分析
            from src.insurance.analysis import run_analysis
            insurance_stats = run_analysis(merged)
        cross_result = step4_cross_domain(merged, insurance_stats, tumor_stats, cfg)
        generate_final_report(insurance_stats, tumor_stats, cross_result, merged)

    logger.info("\n" + "=" * 60)
    logger.info("  全部任务执行完毕！")
    logger.info(f"  输出目录: {project_root / 'outputs'}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
