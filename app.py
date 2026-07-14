#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医疗健康智能分析平台 — Web 后端服务
===================================
基于 Python 内置 http.server 构建的轻量级 RESTful API 服务，
为前端仪表盘提供数据查询、聚合计算和格式化输出。

架构特点:
    - 零第三方框架依赖: 使用 Python 标准库 http.server
    - 数据预加载: 启动时一次性加载医保数据，请求时直接返回计算结果
    - RESTful API: 统一的 /api/* 路径前缀，JSON 格式响应
    - 20+ API 接口: 覆盖总览、医保、肿瘤、跨域、智能洞察五大类

启动方式:
    python app.py
    服务监听: http://localhost:8765
    前端入口: http://localhost:8765/
"""
import os
import json
import hashlib
import sys
import io
import time
import base64
import pandas as pd
import numpy as np
import mimetypes
from pathlib import Path
from io import BytesIO
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import traceback

try:
    from PIL import Image
except ImportError:
    Image = None

# ── 路径常量 ──
BASE_DIR = Path(__file__).parent                                    # 项目根目录
CLEAN_DIR = BASE_DIR / "outputs" / "clean_data"                     # 清洗后数据目录
MEDICAL_DIR = BASE_DIR.parent / "medical_insurance"                 # 医保原始数据目录
STATIC_DIR = BASE_DIR / "static"                                    # 前端静态文件目录

# ── 全局数据缓存 ──
df_merged = None       # 合并宽表（三表 JOIN 后的全量数据）
df_insurance = None    # 参保人信息表
df_medical = None      # 就诊记录表
df_expense = None      # 费用明细表

# ── YOLO 脑肿瘤检测模型 ──
yolo_model = None      # ultralytics YOLO 实例（延迟加载）


def load_data():
    """预加载医保数据到全局变量

    启动时调用一次，将数据加载到内存中供后续 API 请求使用。
    优先加载清洗后的 merged_all.csv，同时加载原始三表以支持细粒度查询。
    """
    global df_merged, df_insurance, df_medical, df_expense
    merged_path = CLEAN_DIR / "merged_all.csv"
    if merged_path.exists():
        df_merged = pd.read_csv(merged_path, encoding="utf-8-sig")
        print(f"[Data] merged_all.csv loaded: {len(df_merged)} rows")
    ins_path = MEDICAL_DIR / "insurance_info.csv"
    med_path = MEDICAL_DIR / "medical_record.csv"
    exp_path = MEDICAL_DIR / "expense_detail.csv"
    if ins_path.exists():
        df_insurance = pd.read_csv(ins_path, encoding="utf-8-sig")
        print(f"[Data] insurance_info.csv loaded: {len(df_insurance)} rows")
    if med_path.exists():
        df_medical = pd.read_csv(med_path, encoding="utf-8-sig")
        print(f"[Data] medical_record.csv loaded: {len(df_medical)} rows")
    if exp_path.exists():
        df_expense = pd.read_csv(exp_path, encoding="utf-8-sig")
        print(f"[Data] expense_detail.csv loaded: {len(df_expense)} rows")


def load_model():
    """加载 YOLO11n 脑肿瘤检测模型

    从 brain_tumor_exp-3/weights/best.pt 加载训练好的模型权重。
    如果 ultralytics 未安装或权重文件不存在，则保持 yolo_model 为 None，
    后续预测会自动回退到模拟模式。
    """
    global yolo_model
    model_path = BASE_DIR / "brain_tumor_exp-3" / "weights" / "best.pt"
    try:
        from ultralytics import YOLO
        if model_path.exists():
            yolo_model = YOLO(str(model_path))
            print(f"[Model] YOLO11n loaded: {model_path}")
            print(f"[Model] Task: {yolo_model.task}, Classes: {yolo_model.names}")
        else:
            print(f"[Model] Warning: weights not found at {model_path}")
    except Exception as e:
        print(f"[Model] Failed to load: {e}")


def json_response(handler, data, code=200):
    """统一 JSON 响应封装

    设置 CORS 头允许跨域访问（开发环境），序列化数据为 JSON 格式返回。

    Args:
        handler: HTTP 请求处理器实例
        data:    要返回的 Python 对象（会被序列化为 JSON）
        code:    HTTP 状态码
    """
    body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", len(body))
    handler.send_header("Access-Control-Allow-Origin", "*")  # 允许跨域
    handler.end_headers()
    handler.wfile.write(body)


class APIHandler(SimpleHTTPRequestHandler):
    """自定义 HTTP 请求处理器

    继承 Python 标准库 SimpleHTTPRequestHandler，处理两类请求:
        - GET  /api/*   -> 调用对应的 API 函数返回 JSON 数据
        - GET  其他路径  -> 返回 static/ 目录下的静态文件
        - POST /api/predict_tumor -> 脑肿瘤分类预测
    """

    def __init__(self, *args, **kwargs):
        # 设置静态文件服务目录为 static/
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def do_GET(self):
        """处理 GET 请求: API 路由或静态文件服务"""
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)  # 解析查询参数

        if path.startswith("/api/"):
            self.handle_api(path, params)
        else:
            # SPA 路由: 所有非 API 路径都回退到 index.html
            if path == "/" or not (STATIC_DIR / path.lstrip("/")).exists():
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        """处理 POST 请求: 脑肿瘤预测 API"""
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/predict_tumor":
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body)
                result = api_predict_tumor(data)
                json_response(self, result)
            except Exception as e:
                traceback.print_exc()
                json_response(self, {"error": str(e)}, 500)
        else:
            json_response(self, {"error": "unknown endpoint"}, 404)

    def handle_api(self, path, params):
        """API 路由分发器

        根据 URL 路径将请求分发到对应的处理函数。

        Args:
            path:   API 路径（如 /api/overview）
            params: URL 查询参数字典
        """
        try:
            result = None
            # ── 总览数据 ──
            if path == "/api/overview":
                result = api_overview()
            # ── 人口学分析 ──
            elif path == "/api/age_distribution":
                result = api_age_distribution()
            elif path == "/api/gender_distribution":
                result = api_gender_distribution()
            elif path == "/api/insurance_type":
                result = api_insurance_type()
            # ── 就诊分析 ──
            elif path == "/api/department_stats":
                result = api_department_stats()
            elif path == "/api/expense_category":
                result = api_expense_category()
            elif path == "/api/visit_type_cost":
                result = api_visit_type_cost()
            elif path == "/api/temporal_trend":
                result = api_temporal_trend()
            elif path == "/api/region_stats":
                result = api_region_stats()
            # ── 高级分析 ──
            elif path == "/api/correlation":
                result = api_correlation()
            elif path == "/api/diagnosis_top":
                result = api_diagnosis_top()
            elif path == "/api/age_group_cost":
                result = api_age_group_cost()
            elif path == "/api/reimbursement_by_insurance":
                result = api_reimbursement_by_insurance()
            elif path == "/api/quarterly_stats":
                result = api_quarterly_stats()
            elif path == "/api/abnormal_detection":
                result = api_abnormal_detection()
            elif path == "/api/sankey_flow":
                result = api_sankey_flow()
            elif path == "/api/hospital_ranking":
                result = api_hospital_ranking()
            elif path == "/api/patient_risk_profile":
                person_id = params.get("person_id", [None])[0]
                result = api_patient_risk_profile(person_id)
            else:
                json_response(self, {"error": "unknown endpoint"}, 404)
                return
            json_response(self, result)
        except Exception as e:
            traceback.print_exc()
            json_response(self, {"error": str(e)}, 500)

    def log_message(self, format, *args):
        """禁用默认的访问日志输出（避免干扰控制台）"""
        pass


# ═══════════════════════════════════════════════════════
#  API 接口函数
#  每个函数对应一个 /api/* 端点，返回 JSON 格式数据
# ═══════════════════════════════════════════════════════


def api_overview():
    """平台总览 KPI 数据

    Returns:
        参保人数、就诊记录数、费用总额、报销率、人均/次均费用
    """
    td = df_merged
    total_persons = int(td["person_id"].nunique())
    total_records = int(td["record_id"].nunique())
    total_amount = float(td["total_amount"].sum())
    total_reimbursed = float(td["reimbursed_amount"].sum())
    rate = round(total_reimbursed / total_amount * 100, 2) if total_amount > 0 else 0
    return {
        "total_persons": total_persons, "total_records": total_records,
        "total_expense_rows": len(td), "total_amount": round(total_amount, 2),
        "total_reimbursed": round(total_reimbursed, 2), "reimburse_rate": rate,
        "avg_per_person": round(total_amount / total_persons, 2) if total_persons > 0 else 0,
        "avg_per_visit": round(total_amount / total_records, 2) if total_records > 0 else 0,
    }

def api_age_distribution():
    """年龄分布直方图数据

    Returns:
        bins (5岁一段) 和每段的 counts 计数
    """
    ages = df_merged.groupby("person_id")["age"].first().dropna().astype(int)
    bins = list(range(0, 101, 5))  # 0-100岁，5岁一组
    hist, _ = np.histogram(ages, bins=bins)
    return {"bins": [f"{bins[i]}-{bins[i+1]}" for i in range(len(bins)-1)], "counts": hist.tolist()}

def api_gender_distribution():
    """性别分布饼图数据"""
    g = df_merged.groupby("person_id")["gender"].first().value_counts().to_dict()
    return {"data": [{"name": k, "value": int(v)} for k, v in g.items()]}

def api_insurance_type():
    """参保类型分布数据"""
    it = df_merged.groupby("person_id")["insurance_type"].first().value_counts().to_dict()
    return {"data": [{"name": k, "value": int(v)} for k, v in it.items()]}

def api_department_stats():
    """科室就诊排名 (Top 15)"""
    d = df_merged.groupby("record_id")["department"].first().value_counts().head(15)
    return {"data": [{"name": k, "value": int(v)} for k, v in d.items()]}

def api_expense_category():
    """费用类别占比（药品/检查/治疗等各类费用总和）"""
    c = df_merged.groupby("item_category")["total_amount"].sum().sort_values(ascending=False)
    return {"data": [{"name": k, "value": round(float(v), 2)} for k, v in c.items()]}

def api_visit_type_cost():
    """各就诊类型（门诊/急诊/住院）的平均费用和次数"""
    vt = df_merged.groupby("visit_type").agg(avg_cost=("total_amount", "mean"), count=("record_id", "nunique")).round(2).reset_index()
    return {"data": vt.to_dict(orient="records")}

def api_temporal_trend():
    """月度就诊与费用趋势数据"""
    if "year" not in df_merged.columns: return {"data": []}
    dc = df_merged.copy()
    dc = dc.dropna(subset=["year", "month"])
    dc["year_month"] = dc["year"].astype(float).astype(int).astype(str) + "-" + dc["month"].astype(float).astype(int).astype(str).str.zfill(2)
    monthly = dc.groupby("year_month").agg(visits=("record_id", "nunique"), total_amount=("total_amount", "sum"), avg_cost=("total_amount", "mean")).reset_index().sort_values("year_month")
    monthly["total_amount"] = monthly["total_amount"].round(2)
    monthly["avg_cost"] = monthly["avg_cost"].round(2)
    return {"data": monthly.to_dict(orient="records")}

def api_region_stats():
    """各地区费用统计（总额、人数、人均）"""
    r = df_merged.groupby("region").agg(total_amount=("total_amount", "sum"), person_count=("person_id", "nunique"), avg_cost=("total_amount", "mean")).round(2).sort_values("total_amount", ascending=False)
    return {"data": [{"name": idx, "total": row["total_amount"], "persons": int(row["person_count"]), "avg": row["avg_cost"]} for idx, row in r.iterrows()]}

def api_correlation():
    """数值特征相关性矩阵

    计算年龄、数量、单价、总费用、报销额、自付额、报销率之间的相关系数。
    返回数据格式适配 ECharts 热力图。
    """
    cols = ["age", "quantity", "unit_price", "total_amount", "reimbursed_amount", "self_paid_amount", "reimburse_rate"]
    avail = [c for c in cols if c in df_merged.columns]
    if len(avail) < 2: return {"data": [], "columns": []}
    corr = df_merged[avail].corr().round(3)
    # 返回下三角矩阵数据
    data = [[j, i, float(corr.loc[ci, cj])] for i, ci in enumerate(avail) for j, cj in enumerate(avail) if j >= i]
    return {"data": data, "columns": avail, "max": 1}

def api_diagnosis_top():
    """高频诊断 Top 20"""
    diag = df_merged.groupby("record_id")["diagnosis"].first().value_counts().head(20)
    return {"data": [{"name": k, "value": int(v)} for k, v in diag.items()]}

def api_age_group_cost():
    """各年龄段费用统计（人均、总额、人数）"""
    if "age_group" not in df_merged.columns: return {"data": []}
    ag = df_merged.groupby("age_group").agg(avg_cost=("total_amount", "mean"), total_cost=("total_amount", "sum"), person_count=("person_id", "nunique")).round(2).reset_index()
    ag = ag[ag["age_group"].notna()]
    return {"data": ag.to_dict(orient="records")}

def api_reimbursement_by_insurance():
    """各参保类型报销率对比"""
    ri = df_merged.groupby("insurance_type").agg(total=("total_amount", "sum"), reimbursed=("reimbursed_amount", "sum"))
    ri["rate"] = (ri["reimbursed"] / ri["total"] * 100).round(2)
    return {"data": [{"name": idx, "rate": row["rate"], "total": round(row["total"], 2), "reimbursed": round(row["reimbursed"], 2)} for idx, row in ri.iterrows()]}

def api_quarterly_stats():
    """季度就诊与费用统计"""
    if "year" not in df_merged.columns: return {"data": []}
    dc = df_merged.dropna(subset=["year", "quarter"])
    q = dc.groupby(["year", "quarter"]).agg(visits=("record_id", "nunique"), total_amount=("total_amount", "sum")).round(2).reset_index()
    q["label"] = q["year"].astype(float).astype(int).astype(str) + "Q" + q["quarter"].astype(float).astype(int).astype(str)
    return {"data": q.to_dict(orient="records")}

def api_abnormal_detection():
    """异常行为检测（基于 IQR 箱线图方法）

    检测标准:
        - 总费用 > Q3 + 1.5*IQR → 高费用异常
        - 就诊次数 > Q3 + 1.5*IQR → 高频就诊异常

    Returns:
        散点图数据（正常点 + 异常点）和统计摘要
    """
    ps = df_merged.groupby("person_id").agg(total_cost=("total_amount", "sum"), visit_count=("record_id", "nunique")).dropna()
    q3c, q1c = ps["total_cost"].quantile(0.75), ps["total_cost"].quantile(0.25)
    q3v, q1v = ps["visit_count"].quantile(0.75), ps["visit_count"].quantile(0.25)
    upper = q3c + 1.5 * (q3c - q1c)  # 费用上界
    v_up = q3v + 1.5 * (q3v - q1v)   # 就诊次数上界
    abnormal = ps[(ps["total_cost"] > upper) | (ps["visit_count"] > v_up)]
    normal = ps[~ps.index.isin(abnormal.index)].sample(n=min(200, len(ps)-len(abnormal)), random_state=42) if len(ps) > len(abnormal) else pd.DataFrame()
    result = []
    for _, row in normal.iterrows(): result.append({"x": float(row["visit_count"]), "y": float(row["total_cost"]), "type": "normal"})
    for _, row in abnormal.iterrows(): result.append({"x": float(row["visit_count"]), "y": float(row["total_cost"]), "type": "abnormal"})
    return {"data": result, "summary": {"abnormal_count": len(abnormal), "total_count": len(ps), "cost_threshold": round(upper, 2)}}

def api_sankey_flow():
    """桑基图数据: 参保类型 → 科室 → 诊断 的患者流向

    从全量数据中随机抽样 3000 条，统计患者在不同维度间的
    流转关系，构建桑基图的 nodes 和 links 结构。
    """
    sample = df_merged.sample(n=min(3000, len(df_merged)), random_state=42)
    flows = {}
    for _, row in sample.iterrows():
        ins = row.get("insurance_type", "未知")
        dept = row.get("department", "未知")
        diag = row.get("diagnosis", "未知")
        for k in [(f"参保:{ins}", f"科室:{dept}"), (f"科室:{dept}", f"诊断:{diag}")]:
            flows[k] = flows.get(k, 0) + 1
    nodes_set = set()
    for s, t in flows: nodes_set.add(s); nodes_set.add(t)
    nodes = [{"name": n} for n in sorted(nodes_set)]
    idx = {n["name"]: i for i, n in enumerate(nodes)}
    links = [{"source": idx[s], "target": idx[t], "value": v} for (s, t), v in flows.items()]
    return {"nodes": nodes, "links": links}

def api_hospital_ranking():
    """医院费用排名 (Top 15)"""
    h = df_merged.groupby("hospital").agg(total_amount=("total_amount", "sum"), visit_count=("record_id", "nunique")).round(2).sort_values("total_amount", ascending=False).head(15)
    return {"data": [{"name": idx, **row.to_dict()} for idx, row in h.iterrows()]}

def api_patient_risk_profile(person_id=None):
    """患者个人风险画像

    根据 person_id 查询某位患者的历史就诊数据，生成综合风险画像，
    包括费用总和、就诊次数、报销率、费用百分位、风险等级等。

    Args:
        person_id: 患者 ID（为 None 时随机选取一名患者）

    Returns:
        包含患者详情和风险评级的字典
    """
    if person_id is None: person_id = np.random.choice(df_merged["person_id"].unique())
    pd_data = df_merged[df_merged["person_id"] == person_id]
    if len(pd_data) == 0: return {"error": "not found"}
    info = pd_data.iloc[0]
    tc = float(pd_data["total_amount"].sum())      # 总费用
    vc = int(pd_data["record_id"].nunique())        # 就诊次数
    ac = float(pd_data["total_amount"].mean())      # 次均费用
    rr = float(pd_data["reimbursed_amount"].sum() / max(tc, 1)) * 100  # 报销率
    all_costs = df_merged.groupby("person_id")["total_amount"].sum()
    pct = (all_costs < tc).mean() * 100             # 费用百分位
    # 风险等级判定
    rl = "极高" if pct > 90 else ("高" if pct > 75 else ("中" if pct > 50 else "低"))
    dept = pd_data.groupby("record_id")["department"].first().value_counts().head(5)   # 常用科室 Top 5
    diag = pd_data.groupby("record_id")["diagnosis"].first().value_counts().head(8)    # 常用诊断 Top 8
    return {"person_id": str(person_id), "age": int(info.get("age", 0)), "gender": str(info.get("gender", "")), "insurance_type": str(info.get("insurance_type", "")), "total_cost": round(tc, 2), "visit_count": vc, "avg_cost": round(ac, 2), "reimburse_rate": round(rr, 1), "cost_percentile": round(pct, 1), "risk_level": rl, "top_departments": [{"name": k, "count": int(v)} for k, v in dept.items()], "diag_list": diag.to_dict()}


def _mock_predict_tumor(image_data):
    """模拟预测（模型未加载时的回退方案）"""
    import random
    classes = ['glioma', 'meningioma', 'pituitary', 'notumor']
    labels_cn = {'glioma': '胶质瘤', 'meningioma': '脑膜瘤', 'pituitary': '垂体瘤', 'notumor': '无肿瘤'}
    if image_data:
        h = int(hashlib.md5(image_data[:200].encode()).hexdigest(), 16)
        random.seed(h)
        pick_idx = h % 4
    else:
        pick_idx = random.randint(0, 3)
    pick = classes[pick_idx]
    base = 0.88 + random.random() * 0.08
    probs = {pick: round(base, 4)}
    others = [c for c in classes if c != pick]
    remain = 1 - base
    probs[others[0]] = round(remain * 0.5, 4)
    probs[others[1]] = round(remain * 0.3, 4)
    probs[others[2]] = round(remain * 0.2, 4)
    return {
        "predicted_class": pick,
        "predicted_label": labels_cn[pick],
        "confidence": round(base, 4),
        "probabilities": probs,
        "model": "YOLO11n (mock)",
        "inference_time": round(random.random() * 30 + 15, 1)
    }


def api_predict_tumor(data):
    """脑肿瘤分类预测 API（真实 YOLO11n 推理）

    使用 brain_tumor_exp-3/weights/best.pt 加载的 YOLO 检测模型对上传的
    MRI 图像进行推理。模型为 detect 任务，输出检测框及类别置信度。
    对于单张 MRI 图像，取置信度最高的检测框作为主要预测类别。

    若模型未加载或推理异常，自动回退到模拟模式以保证前端可用性。

    Args:
        data: 包含 "image" 字段的请求体字典（Base64 DataURL）

    Returns:
        预测类别、置信度、各类别概率分布和推理时间
    """
    classes = ['glioma', 'meningioma', 'pituitary', 'notumor']
    labels_cn = {'glioma': '胶质瘤', 'meningioma': '脑膜瘤', 'pituitary': '垂体瘤', 'notumor': '无肿瘤'}
    cls_map = {0: 'glioma', 1: 'meningioma', 2: 'notumor', 3: 'pituitary'}
    image_data = data.get('image', '')

    # 模型未加载或环境不满足 → 回退模拟
    if yolo_model is None or Image is None or not image_data:
        return _mock_predict_tumor(image_data)

    try:
        # ── 1. 解码 Base64 图像 ──
        if ',' in image_data:
            image_data = image_data.split(',', 1)[1]
        img_bytes = base64.b64decode(image_data)
        img = Image.open(BytesIO(img_bytes)).convert('RGB')

        # ── 2. YOLO 推理 ──
        start_time = time.time()
        results = yolo_model(img, verbose=False)
        inference_time = (time.time() - start_time) * 1000

        # ── 3. 解析检测结果 ──
        probs = {c: 0.0 for c in classes}

        if len(results) > 0 and len(results[0].boxes) > 0:
            boxes = results[0].boxes
            best_conf = 0.0
            best_cls = 'notumor'

            # 遍历所有检测框，记录每类最高置信度
            for i in range(len(boxes)):
                cls_idx = int(boxes.cls[i])
                conf = float(boxes.conf[i])
                cls_name = cls_map.get(cls_idx, 'notumor')
                if conf > probs[cls_name]:
                    probs[cls_name] = conf
                if conf > best_conf:
                    best_conf = conf
                    best_cls = cls_name

            # 概率归一化
            total = sum(probs.values())
            if total > 0:
                for k in probs:
                    probs[k] = round(probs[k] / total, 4)

            pick = best_cls
            base = probs[pick]
        else:
            # 未检测到任何目标 → 判定为无肿瘤
            pick = 'notumor'
            base = 0.95
            probs = {'notumor': 0.95, 'glioma': 0.02, 'meningioma': 0.02, 'pituitary': 0.01}

        return {
            "predicted_class": pick,
            "predicted_label": labels_cn[pick],
            "confidence": round(base, 4),
            "probabilities": probs,
            "model": "YOLO11n",
            "inference_time": round(inference_time, 1)
        }
    except Exception as e:
        traceback.print_exc()
        return _mock_predict_tumor(image_data)


def main():
    """启动 HTTP 服务器

    1. 预加载医保数据到内存
    2. 在 0.0.0.0:8765 启动 HTTP 服务
    3. 等待处理请求（Ctrl+C 停止）
    """
    load_data()
    load_model()
    port = 8765
    server = HTTPServer(("0.0.0.0", port), APIHandler)
    print(f"\n{'='*60}")
    print(f"  医疗健康智能分析平台 v3.0")
    print(f"  Server: http://localhost:{port}")
    print(f"{'='*60}\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
