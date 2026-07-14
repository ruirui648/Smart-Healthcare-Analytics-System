#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医保数据 ETL 模块
================
负责医保原始数据的抽取（Extract）、清洗（Transform）和加载（Load）。
处理三张核心数据表: insurance_info（参保人信息）、medical_record（就诊记录）、
expense_detail（费用明细），最终合并为一张宽表供后续分析使用。

ETL 流程:
    1. load_data()          -- 加载原始 CSV 文件
    2. clean_nulls()        -- 去空处理（删除关键列为空的行，填充可选字段）
    3. convert_and_standardize() -- 类型转换与标准化
    4. fix_anomalies()      -- 异常值修复
    5. desensitize()        -- 数据脱敏（姓名/身份证/医院/医生）
    6. merge_tables()       -- 三表合并为宽表

核心入口:
    run_etl(insurance_dir, output_dir, salt) -> pd.DataFrame
"""
import os
import re
import hashlib
import pandas as pd
import numpy as np
from datetime import datetime

from src.logger import get_logger

logger = get_logger(__name__)

# 诊断名称英→中映射表（用于标准化诊断描述）
DIAGNOSIS_MAP = {
    "pneumonia": "肺炎", "diabetes": "糖尿病", "fracture": "骨折",
    "hypertension": "高血压", "gastritis": "胃炎", "bronchitis": "支气管炎",
    "anemia": "贫血", "arthritis": "关节炎", "migraine": "偏头痛",
    "asthma": "哮喘", "insomnia": "失眠", "allergy": "过敏",
    "rhinitis": "鼻炎", "hepatitis": "肝炎", "tuberculosis": "肺结核",
    "appendicitis": "阑尾炎", "pulmonary": "肺部感染",
    "cardiovascular": "心血管疾病", "nephritis": "肾炎", "dermatitis": "皮炎",
    "coronary": "冠心病", "stroke": "中风", "obesity": "肥胖症",
    "hyperlipidemia": "高脂血症", "gout": "痛风",
}


# ═══════════════════════════════════════════════════════
#  数据清洗辅助函数
# ═══════════════════════════════════════════════════════

def normalize_date(date_str):
    """标准化日期格式为 YYYY-MM-DD

    支持多种输入格式: 2023-01-01, 2023-1-1, 2023.01.01
    缺失值返回默认日期 "2023-01-01"

    Args:
        date_str: 原始日期值（可能是 str/NaN/None）

    Returns:
        格式为 YYYY-MM-DD 的日期字符串
    """
    if pd.isna(date_str):
        return "2023-01-01"
    date_str = str(date_str).strip().replace("/", "-")  # 统一分隔符为连字符
    # 支持的日期格式列表
    patterns = [
        (r"^\d{4}-\d{2}-\d{2}$", "%Y-%m-%d"),    # 2023-01-01
        (r"^\d{4}-\d{1}-\d{1}$", "%Y-%m-%d"),    # 2023-1-1
        (r"^\d{4}\.\d{2}\.\d{2}$", "%Y.%m.%d"),   # 2023.01.01
    ]
    for regex, fmt in patterns:
        if re.match(regex, date_str):
            try:
                return datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
    return date_str  # 都无法匹配则返回原值


def translate_diagnosis(diag):
    """将英文诊断名称翻译为中文

    Args:
        diag: 诊断名称（可能是英文或中文）

    Returns:
        翻译后的中文诊断名称，未知则返回原值
    """
    if pd.isna(diag):
        return "未知诊断"
    diag = str(diag).strip()
    diag_lower = diag.lower()
    # 尝试从映射表查找
    if diag_lower in DIAGNOSIS_MAP:
        return DIAGNOSIS_MAP[diag_lower]
    # 如果已含中文则直接返回
    if re.search(r"[一-鿿]", diag):
        return diag
    return diag


def mask_name_safe(name_str):
    """姓名脱敏: 保留姓氏，名用 * 替代

    示例: "张三" -> "张*", "欧阳锋" -> "欧**"

    Args:
        name_str: 原始姓名

    Returns:
        脱敏后的姓名
    """
    if pd.isna(name_str) or not name_str:
        return "***"
    name_str = str(name_str).strip()
    if len(name_str) <= 1:
        return name_str + "*"
    return name_str[0] + "*" * (len(name_str) - 1)


def mask_id_card_safe(id_str):
    """身份证号脱敏: 保留前3位和后4位

    示例: "110101199001011234" -> "110**********1234"

    Args:
        id_str: 原始身份证号

    Returns:
        脱敏后的身份证号
    """
    if pd.isna(id_str) or not id_str:
        return "********"
    id_str = str(id_str).strip()
    if len(id_str) >= 15:
        return id_str[:3] + "*" * (len(id_str) - 7) + id_str[-4:]
    return id_str[:2] + "*" * (len(id_str) - 3) + id_str[-1:]


def mask_doctor(doctor):
    """医生姓名脱敏: 仅保留姓氏，后缀为"医生"

    示例: "赵建国" -> "赵医生"

    Args:
        doctor: 原始医生姓名

    Returns:
        脱敏后的医生称呼
    """
    if pd.isna(doctor) or not doctor:
        return "未知医生"
    doctor = str(doctor).strip()
    if doctor.endswith("医生"):
        return doctor  # 已经是医生格式
    if len(doctor) >= 2:
        return doctor[0] + "医生"
    return doctor + "医生"


def hash_id_str(value, prefix, salt="medical_insurance_salt_2024"):
    """对 ID 值进行 SHA256 哈希脱敏

    使用 盐值+前缀+原始值 的方式生成哈希，确保同一原始值始终映射到同一哈希值。

    Args:
        value:  原始 ID 值
        prefix: ID 类型前缀（如 "person"、"record"、"detail"）
        salt:   脱敏盐值

    Returns:
        16 位十六进制哈希字符串
    """
    raw = f"{salt}_{prefix}_{value}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def generalize_hospital(hospital):
    """医院名称泛化处理

    将具体医院名称泛化为通用描述，如:
        "第一附属医院" -> "附属医院"
        "XX分院"       -> "分院"
        "东院区"       -> "院区"

    Args:
        hospital: 原始医院名称

    Returns:
        泛化后的医院名称
    """
    if pd.isna(hospital):
        return "未知医院"
    hospital = str(hospital).strip()
    generalizations = [
        (r"第[一二三四五六七八九十\d]+附属.*$", "附属医院"),
        (r"分院.*$", "分院"),
        (r"东院区|西院区|南院区|北院区", "院区"),
    ]
    for pattern, replacement in generalizations:
        hospital = re.sub(pattern, replacement, hospital)
    return hospital


# ═══════════════════════════════════════════════════════
#  ETL 主流程函数
# ═══════════════════════════════════════════════════════


def load_data(insurance_dir: str) -> tuple:
    """【步骤1】加载三张医保原始数据表

    读取 insurance_info.csv、medical_record.csv、expense_detail.csv
    三张核心表格，使用 utf-8-sig 编码以兼容 BOM 头。

    Args:
        insurance_dir: 医保数据所在的目录路径

    Returns:
        (df_insurance, df_medical, df_expense) 三元组
    """
    logger.info("=" * 60)
    logger.info("  加载医保数据")
    logger.info("=" * 60)

    # 定义三张表的标准文件名
    files = {
        "insurance_info": "insurance_info.csv",
        "medical_record": "medical_record.csv",
        "expense_detail": "expense_detail.csv",
    }

    dfs = {}
    for name, fname in files.items():
        fpath = os.path.join(insurance_dir, fname)
        df = pd.read_csv(fpath, encoding="utf-8-sig", dtype=str)  # 全部按字符串读入，后续再转换类型
        dfs[name] = df
        logger.info(f"  {fname}: {len(df)} 行 x {len(df.columns)} 列")

    return dfs["insurance_info"], dfs["medical_record"], dfs["expense_detail"]


def clean_nulls(df_insurance, df_medical, df_expense):
    """【步骤2】去空处理

    - 删除关键字段为空的行（如 detail_id、record_id、person_id 等主键/外键）
    - 对可选字段使用合理的默认值填充

    Args:
        df_insurance: 参保人信息表
        df_medical:   就诊记录表
        df_expense:   费用明细表

    Returns:
        清洗后的三个 DataFrame
    """
    logger.info("  去空处理...")

    # ── 费用明细表 ──
    before_e = len(df_expense)
    df_expense = df_expense.dropna(subset=["detail_id", "record_id"])  # 主键不可为空
    df_expense = df_expense.dropna(subset=["total_amount", "self_paid_amount"])  # 核心费用字段不可为空
    df_expense["item_name"] = df_expense["item_name"].fillna("未知项目")
    df_expense["item_category"] = df_expense["item_category"].fillna("其他")
    df_expense["quantity"] = df_expense["quantity"].fillna("1")
    df_expense["unit_price"] = df_expense["unit_price"].fillna("0")
    df_expense["reimbursable"] = df_expense["reimbursable"].fillna("N")
    df_expense["reimbursed_amount"] = df_expense["reimbursed_amount"].fillna("0")
    logger.info(f"    expense_detail: 删除 {before_e - len(df_expense)} 行 -> {len(df_expense)} 行")

    # ── 参保人信息表 ──
    before_i = len(df_insurance)
    df_insurance = df_insurance.dropna(subset=["person_id", "name", "id_card"])  # 核心身份信息不可为空
    df_insurance["age"] = df_insurance["age"].fillna("0")
    df_insurance["gender"] = df_insurance["gender"].fillna("未知")
    df_insurance["insurance_type"] = df_insurance["insurance_type"].fillna("城乡居民")
    df_insurance["region"] = df_insurance["region"].fillna("未知地区")
    df_insurance["register_date"] = df_insurance["register_date"].fillna("2023-01-01")
    df_insurance["status"] = df_insurance["status"].fillna("在保")
    logger.info(f"    insurance_info: 删除 {before_i - len(df_insurance)} 行 -> {len(df_insurance)} 行")

    # ── 就诊记录表 ──
    before_m = len(df_medical)
    df_medical = df_medical.dropna(subset=["record_id", "person_id", "diagnosis"])  # 核心字段不可为空
    df_medical["hospital"] = df_medical["hospital"].fillna("未知医院")
    df_medical["department"] = df_medical["department"].fillna("未知科室")
    df_medical["doctor"] = df_medical["doctor"].fillna("未知医生")
    df_medical["visit_date"] = df_medical["visit_date"].fillna("2023-01-01")
    df_medical["visit_type"] = df_medical["visit_type"].fillna("门诊")
    logger.info(f"    medical_record: 删除 {before_m - len(df_medical)} 行 -> {len(df_medical)} 行")

    return df_insurance, df_medical, df_expense


def convert_and_standardize(df_insurance, df_medical, df_expense):
    """【步骤3】类型转换与标准化

    - 金额/数量字段转为数值型
    - 日期字段统一格式
    - 枚举字段标准化（如 insurance_type、diagnosis）
    - 字符串字段去首尾空格

    Args:
        df_insurance: 参保人信息表
        df_medical:   就诊记录表
        df_expense:   费用明细表

    Returns:
        标准化后的三个 DataFrame
    """
    logger.info("  类型转换与标准化...")

    # ── 费用明细: 金额/数量转为数值 ──
    for col in ["unit_price", "total_amount", "reimbursed_amount", "self_paid_amount"]:
        df_expense[col] = pd.to_numeric(df_expense[col], errors="coerce").fillna(0.0)

    df_expense["quantity"] = pd.to_numeric(df_expense["quantity"], errors="coerce").fillna(0).astype(int)

    # 统一可报销标记为 Y/N
    df_expense["reimbursable"] = df_expense["reimbursable"].str.strip().replace({
        "是": "Y", "否": "N", "y": "Y", "n": "N", "yes": "Y", "no": "N", "1": "Y", "0": "N",
    })
    df_expense["reimbursable"] = df_expense["reimbursable"].apply(lambda x: x if x in ("Y", "N") else "N")

    # 字符串字段去空格
    for col in ["detail_id", "record_id", "item_name", "item_category"]:
        df_expense[col] = df_expense[col].str.strip()

    # ── 参保人信息: 年龄转为整数 ──
    df_insurance["age"] = pd.to_numeric(df_insurance["age"], errors="coerce").fillna(0).astype(int)

    # 参保类型标准化（简写 -> 全称）
    df_insurance["insurance_type"] = df_insurance["insurance_type"].str.strip().replace({
        "城职": "城镇职工", "城乡": "城乡居民", "灵活": "灵活就业",
        "城镇职工医保": "城镇职工", "城乡居民医保": "城乡居民", "灵活就业医保": "灵活就业",
    })

    df_insurance["register_date"] = df_insurance["register_date"].apply(normalize_date)

    for col in ["person_id", "name", "id_card", "gender", "insurance_type", "region", "status"]:
        df_insurance[col] = df_insurance[col].str.strip()

    # ── 就诊记录: 日期标准化、诊断翻译 ──
    df_medical["visit_date"] = df_medical["visit_date"].apply(normalize_date)
    df_medical["diagnosis"] = df_medical["diagnosis"].apply(translate_diagnosis)

    for col in ["record_id", "person_id", "hospital", "department", "diagnosis", "doctor", "visit_type"]:
        df_medical[col] = df_medical[col].str.strip()

    return df_insurance, df_medical, df_expense


def fix_anomalies(df_insurance, df_medical, df_expense):
    """【步骤4】异常值修复

    - 金额负值取绝对值（可能的数据录入错误）
    - 年龄异常值（负值或 >120 岁）用中位数替换

    Args:
        df_insurance: 参保人信息表
        df_medical:   就诊记录表
        df_expense:   费用明细表

    Returns:
        修复后的三个 DataFrame
    """
    logger.info("  异常值修复...")

    # ── 费用负值修复 ──
    for col in ["total_amount", "self_paid_amount", "unit_price", "reimbursed_amount"]:
        neg_count = (df_expense[col] < 0).sum()
        if neg_count > 0:
            df_expense.loc[df_expense[col] < 0, col] = df_expense.loc[df_expense[col] < 0, col].abs()
            logger.info(f"    {col}: {neg_count} 条负值已取绝对值")

    # ── 年龄异常值修复 ──
    valid_age_mask = (df_insurance["age"] >= 0) & (df_insurance["age"] <= 120)
    if not valid_age_mask.all():
        median_age = int(df_insurance.loc[valid_age_mask, "age"].median())
        neg_age = (df_insurance["age"] < 0).sum()
        over_age = (df_insurance["age"] > 120).sum()
        df_insurance.loc[~valid_age_mask, "age"] = median_age
        logger.info(f"    age: {neg_age} 条负值 + {over_age} 条超限 -> 中位数 {median_age} 填充")

    return df_insurance, df_medical, df_expense


def desensitize(df_insurance, df_medical, df_expense, salt="medical_insurance_salt_2024"):
    """【步骤5】数据脱敏

    对敏感信息进行脱敏处理，包括:
        - 姓名脱敏 (mask_name_safe)
        - 身份证号脱敏 (mask_id_card_safe)
        - person_id / record_id / detail_id 哈希化
        - 医生姓名脱敏 (mask_doctor)
        - 医院名称泛化 (generalize_hospital)

    Args:
        df_insurance: 参保人信息表
        df_medical:   就诊记录表
        df_expense:   费用明细表
        salt:         哈希盐值

    Returns:
        脱敏后的三个 DataFrame
    """
    logger.info("  数据脱敏...")

    # 姓名脱敏
    df_insurance["name"] = df_insurance["name"].apply(mask_name_safe)
    logger.info("    姓名脱敏: 保留姓氏, 名用*替代")

    # 身份证号脱敏
    df_insurance["id_card"] = df_insurance["id_card"].apply(mask_id_card_safe)
    logger.info("    身份证号脱敏: 保留前3位+后4位")

    # person_id 统一哈希（跨表关联键，需要确保两表映射一致）
    unique_person_ids = set(df_insurance["person_id"].unique()) | set(df_medical["person_id"].unique())
    person_id_map = {pid: hash_id_str(pid, "person", salt) for pid in unique_person_ids if pd.notna(pid)}
    df_insurance["person_id"] = df_insurance["person_id"].map(person_id_map)
    df_medical["person_id"] = df_medical["person_id"].map(person_id_map)
    logger.info(f"    person_id 哈希脱敏: {len(person_id_map)} 个ID")

    # record_id 统一哈希
    unique_record_ids = set(df_medical["record_id"].unique()) | set(df_expense["record_id"].unique())
    record_id_map = {rid: hash_id_str(rid, "record", salt) for rid in unique_record_ids if pd.notna(rid)}
    df_medical["record_id"] = df_medical["record_id"].map(record_id_map)
    df_expense["record_id"] = df_expense["record_id"].map(record_id_map)
    logger.info(f"    record_id 哈希脱敏: {len(record_id_map)} 个ID")

    # detail_id 哈希
    unique_detail_ids = df_expense["detail_id"].unique()
    detail_id_map = {did: hash_id_str(did, "detail", salt) for did in unique_detail_ids if pd.notna(did)}
    df_expense["detail_id"] = df_expense["detail_id"].map(detail_id_map)
    logger.info(f"    detail_id 哈希脱敏: {len(detail_id_map)} 个ID")

    # 医生姓名脱敏
    df_medical["doctor"] = df_medical["doctor"].apply(mask_doctor)
    logger.info("    医生姓名脱敏")

    # 医院名称泛化
    df_medical["hospital"] = df_medical["hospital"].apply(generalize_hospital)
    logger.info("    医院名称泛化")

    return df_insurance, df_medical, df_expense


def merge_tables(df_insurance, df_medical, df_expense) -> pd.DataFrame:
    """【步骤6】三表合并为分析宽表

    以 expense_detail 为主表，左连接 medical_record（通过 record_id），
    再左连接 insurance_info（通过 person_id）。

    合并后自动生成衍生字段:
        - year / month / quarter: 从 visit_date 提取
        - age_group: 年龄段分组
        - reimburse_rate: 报销比例 = reimbursed_amount / total_amount

    Args:
        df_insurance: 参保人信息表
        df_medical:   就诊记录表
        df_expense:   费用明细表

    Returns:
        合并后的宽表 DataFrame
    """
    logger.info("  三表合并...")

    # 费用明细 LEFT JOIN 就诊记录 ON record_id
    merged = df_expense.merge(df_medical, on="record_id", how="left", suffixes=("", "_medical"))
    # 再 LEFT JOIN 参保人信息 ON person_id
    merged = merged.merge(df_insurance, on="person_id", how="left", suffixes=("", "_insurance"))

    # 删除合并产生的重复列（merge 时重复列会带 _medical/_insurance 后缀）
    drop_cols = []
    for col in merged.columns:
        if col.endswith("_medical") or col.endswith("_insurance"):
            base = col.rsplit("_", 1)[0]
            if base in merged.columns:
                drop_cols.append(col)
    merged = merged.drop(columns=drop_cols, errors="ignore")

    # ── 衍生时间字段 ──
    if "visit_date" in merged.columns:
        merged["visit_date"] = pd.to_datetime(merged["visit_date"], errors="coerce")
        merged["year"] = merged["visit_date"].dt.year       # 年份
        merged["month"] = merged["visit_date"].dt.month     # 月份
        merged["quarter"] = merged["visit_date"].dt.quarter # 季度

    # ── 衍生年龄段字段 ──
    if "age" in merged.columns:
        bins = [0, 18, 35, 50, 65, 200]
        labels = ["0-18岁", "19-35岁", "36-50岁", "51-65岁", "65岁以上"]
        merged["age_group"] = pd.cut(merged["age"], bins=bins, labels=labels, right=True)

    # ── 计算报销比例 ──
    merged["reimburse_rate"] = np.where(
        merged["total_amount"] > 0,
        merged["reimbursed_amount"] / merged["total_amount"],
        0  # 总费用为 0 时报销比例设为 0
    )

    logger.info(f"    合并后: {len(merged)} 行 x {len(merged.columns)} 列")
    return merged


def run_etl(insurance_dir: str, output_dir: str, salt: str = "medical_insurance_salt_2024") -> pd.DataFrame:
    """ETL 流水线入口函数

    按顺序执行完整的医保数据处理流水线:
        加载 → 去空 → 标准化 → 异常修复 → 脱敏 → 合并

    处理完成后将清洗后的数据和合并宽表保存到 output_dir。

    Args:
        insurance_dir: 医保原始数据所在目录
        output_dir:    清洗后数据输出目录
        salt:          脱敏哈希盐值

    Returns:
        合并后的宽表 DataFrame (merged_all)
    """
    logger.info("=" * 60)
    logger.info("  医保数据 ETL 流水线启动")
    logger.info("=" * 60)

    # Step 1: 加载原始数据
    df_insurance, df_medical, df_expense = load_data(insurance_dir)

    # Step 2-5: 数据清洗流水线
    df_insurance, df_medical, df_expense = clean_nulls(df_insurance, df_medical, df_expense)
    df_insurance, df_medical, df_expense = convert_and_standardize(df_insurance, df_medical, df_expense)
    df_insurance, df_medical, df_expense = fix_anomalies(df_insurance, df_medical, df_expense)
    df_insurance, df_medical, df_expense = desensitize(df_insurance, df_medical, df_expense, salt)

    # 保存清洗后的三张单表
    os.makedirs(output_dir, exist_ok=True)
    df_insurance.to_csv(os.path.join(output_dir, "insurance_info_clean.csv"), index=False, encoding="utf-8-sig")
    df_medical.to_csv(os.path.join(output_dir, "medical_record_clean.csv"), index=False, encoding="utf-8-sig")
    df_expense.to_csv(os.path.join(output_dir, "expense_detail_clean.csv"), index=False, encoding="utf-8-sig")
    logger.info(f"  清洗后数据已保存至: {output_dir}")

    # Step 6: 三表合并
    merged = merge_tables(df_insurance, df_medical, df_expense)
    merged.to_csv(os.path.join(output_dir, "merged_all.csv"), index=False, encoding="utf-8-sig")
    logger.info(f"  合并宽表已保存: merged_all.csv ({len(merged)} 行)")

    logger.info("  医保数据 ETL 流水线完成")
    return merged
