# Smart-Healthcare-Analytics-System
基于医保结构化数据与脑肿瘤 MRI 影像，构建端到端的医疗健康智能分析平台，涵盖数据清洗脱敏、数仓建模、统计分析、机器学习预测、深度学习检测、跨域关联分析及 Web 可视化全流程。
技术栈
大数据：Hadoop / Hive（ODS→DWD→DM 三层数仓）、Spark SQL、Spark MLlib、Shell
深度学习：PyTorch、Ultralytics YOLO11、CUDA
机器学习：线性回归、随机森林、逻辑回归、决策树
数据处理：Pandas、NumPy、OpenCV
可视化：Matplotlib、Seaborn、ECharts
Web 服务：Python RESTful API
数据库：Hive（数仓）、MySQL（报表层）
项目结构
├── dataset/                  # 数仓 HQL、Shell ETL 脓线、ML 模型脚本
│   ├── hql/                  # ODS→DWD→DM + Spark 分析 HQL
│   ├── sh/                   # 4 步自动化 ETL 脓线
│   ├── ml/                   # 费用预测 & 异常检测 PySpark 代码
│   └── csv/                  # 分析结果 CSV
├── healthcare_analysis_v3/   # 主项目（清洗 + 统计 + ML + DL + Web）
│   ├── app.py                # 主程序入口，RESTful API 服务（20+ 接口）
│   ├── config.yaml           # 配置驱动
│   ├── src/                  # 核心模块
│   │   ├── data_cleaner/     # 6 步清洗 + SHA256 脱敏
│   │   ├── spark_analyzer/   # 12 主题 SQL + MLlib Pipeline
│   │   ├── tumor_detector/   # YOLO11n 训练 & 推理
│   │   ├── cross_domain/     # 跨域关联分析
│   │   └── visualizer/       # 图表生成 & 仪表盘
│   └── outputs/              # 分析结果（图表、报告、CSV）
├── brain_tumor_detection/    # YOLO11 训练代码 & 7200 张 MRI 数据集
├── medical_insurance/        # 医保原始 CSV 数据
├── code/                     # MRI 图像分析探索代码
核心模块
1. 医保数据数仓 ETL
ODS→DWD→DM 三层架构，Hive 分区 + ORC 列式格式
4 步 Shell 自动化管线，DWD 宽表 28 字段，DM 层 4 张聚合表
2. Spark SQL 多维分析 + MLlib
12 个分析主题（帕累托、环比 LAG 窗口函数等）
费用预测 Pipeline（RMSE/R²）+ 异常行为三分类（AUC/F1）
3. 数据清洗与脱敏
6 步流水线，SHA256 哈希脱敏
综合质量评分 64.1 → 99.9
4. 脑肿瘤 MRI 深度学习检测
YOLO11n 训练 7200 张 MRI（胶质瘤/脑膜瘤/垂体瘤/无肿瘤）
mAP50 = 0.994，Precision = 0.985，Recall = 0.983
5. 跨域关联分析
医保 + MRI 跨域融合，肿瘤患者费用对比
6. Web 可视化平台
20+ RESTful API，ECharts 仪表盘，一键执行全流程
