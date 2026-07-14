#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
\u914d\u7f6e\u6a21\u5757
=======
\u7edf\u4e00\u7ba1\u7406\u9879\u76ee\u7684\u6240\u6709\u914d\u7f6e\u9879\uff0c\u652f\u6301\u4ece YAML \u914d\u7f6e\u6587\u4ef6\u52a0\u8f7d\u548c\u9ed8\u8ba4\u503c\u56de\u9000\u3002

\u5c42\u7ea7\u7ed3\u6784:
    Config (\u5168\u5c40\u914d\u7f6e\u5355\u4f8b)
    \u251c\u2500\u2500 paths: PathsConfig      -- \u6570\u636e/\u8f93\u51fa\u8def\u5f84
    \u251c\u2500\u2500 insurance: InsuranceConfig -- \u533b\u4fdd\u6570\u636e\u8868\u683c\u540d\u79f0
    \u251c\u2500\u2500 tumor: TumorConfig      -- \u8111\u80bf\u7624\u5206\u7c7b\u53c2\u6570
    \u251c\u2500\u2500 viz: VizConfig          -- \u53ef\u89c6\u5316\u6837\u5f0f\u53c2\u6570
    \u251c\u2500\u2500 log_level               -- \u65e5\u5fd7\u7ea7\u522b
    \u2514\u2500\u2500 log_file                -- \u65e5\u5fd7\u6587\u4ef6\u8def\u5f84

\u4f7f\u7528\u65b9\u5f0f:
    from src.config import get_config
    cfg = get_config()
    print(cfg.paths.output_dir)
"""
import os
import yaml
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class InsuranceConfig:
    """\u533b\u4fdd\u6570\u636e\u8868\u683c\u6587\u4ef6\u540d\u914d\u7f6e"""
    insurance_info: str = "insurance_info.csv"     # \u53c2\u4fdd\u4eba\u4fe1\u606f\u8868
    medical_record: str = "medical_record.csv"     # \u5c31\u8bca\u8bb0\u5f55\u8868
    expense_detail: str = "expense_detail.csv"     # \u8d39\u7528\u660e\u7ec6\u8868


@dataclass
class TumorConfig:
    """\u8111\u80bf\u7624\u5206\u7c7b\u76f8\u5173\u914d\u7f6e"""
    classes: List[str] = field(default_factory=lambda: ["glioma", "meningioma", "pituitary", "notumor"])
    class_names_cn: Dict[str, str] = field(default_factory=lambda: {
        "glioma": "\u80f6\u8d28\u7624", "meningioma": "\u8111\u819c\u7624",
        "pituitary": "\u5782\u4f53\u7624", "notumor": "\u65e0\u80bf\u7624"
    })
    image_size: List[int] = field(default_factory=lambda: [224, 224])  # \u6a21\u578b\u8f93\u5165\u56fe\u50cf\u5c3a\u5bf8


@dataclass
class PathsConfig:
    """\u9879\u76ee\u8def\u5f84\u914d\u7f6e\uff08\u76f8\u5bf9\u4e8e\u9879\u76ee\u6839\u76ee\u5f55\uff09"""
    medical_insurance_dir: str = "../medical_insurance"           # \u533b\u4fdd\u539f\u59cb\u6570\u636e\u76ee\u5f55
    brain_tumor_dir: str = "../brain_tumor_detection/data/raw"    # \u8111\u80bf\u7624\u56fe\u50cf\u6570\u636e\u76ee\u5f55
    output_dir: str = "./outputs"                                  # \u8f93\u51fa\u6839\u76ee\u5f55


@dataclass
class VizConfig:
    """\u53ef\u89c6\u5316\u6837\u5f0f\u914d\u7f6e"""
    figure_dpi: int = 150                                          # \u56fe\u8868 DPI
    font_family: str = "SimHei"                                    # \u4e2d\u6587\u5b57\u4f53
    color_palette: List[str] = field(default_factory=lambda: ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4"])
    style: str = "seaborn-v0_8-whitegrid"                          # matplotlib \u6837\u5f0f\u8868


class Config:
    """\u5168\u5c40\u914d\u7f6e\u5355\u4f8b\u7c7b

    \u4ece config.yaml \u8bfb\u53d6\u914d\u7f6e\uff0c\u652f\u6301\u9ed8\u8ba4\u503c\u56de\u9000\u3002
    \u4f7f\u7528\u5355\u4f8b\u6a21\u5f0f\u786e\u4fdd\u5168\u5c40\u914d\u7f6e\u4e00\u81f4\u3002
    """
    _instance = None

    def __init__(self, config_path: str = None):
        """\u521d\u59cb\u5316\u914d\u7f6e

        Args:
            config_path: YAML \u914d\u7f6e\u6587\u4ef6\u8def\u5f84\uff0c\u9ed8\u8ba4\u4e3a\u9879\u76ee\u6839\u76ee\u5f55\u4e0b\u7684 config.yaml
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.yaml"
        self._config_path = Path(config_path)
        self._raw = {}
        self._load()

    def _load(self):
        """\u52a0\u8f7d YAML \u914d\u7f6e\u6587\u4ef6\u5e76\u521d\u59cb\u5316\u5404\u5b50\u914d\u7f6e\u5bf9\u8c61"""
        # \u8bfb\u53d6 YAML \u914d\u7f6e\u6587\u4ef6
        if self._config_path.exists():
            with open(self._config_path, "r", encoding="utf-8") as f:
                self._raw = yaml.safe_load(f) or {}

        # \u9879\u76ee\u6839\u76ee\u5f55\uff08config.py \u7684\u4e0a\u4e00\u7ea7\u76ee\u5f55\uff09
        base_dir = Path(__file__).parent.parent

        # \u2500\u2500 \u8def\u5f84\u914d\u7f6e \u2500\u2500
        raw_paths = self._raw.get("paths", {})
        self.paths = PathsConfig(
            medical_insurance_dir=str(base_dir / raw_paths.get("medical_insurance_dir", "../medical_insurance")),
            brain_tumor_dir=str(base_dir / raw_paths.get("brain_tumor_dir", "../brain_tumor_detection/data/raw")),
            output_dir=str(base_dir / raw_paths.get("output_dir", "./outputs")),
        )

        # \u2500\u2500 \u533b\u4fdd\u6570\u636e\u914d\u7f6e \u2500\u2500
        raw_insurance = self._raw.get("insurance", {})
        raw_tables = raw_insurance.get("tables", {})
        self.insurance = InsuranceConfig(
            insurance_info=raw_tables.get("insurance_info", "insurance_info.csv"),
            medical_record=raw_tables.get("medical_record", "medical_record.csv"),
            expense_detail=raw_tables.get("expense_detail", "expense_detail.csv"),
        )
        self._insurance_raw = raw_insurance  # \u4fdd\u7559\u539f\u59cb\u914d\u7f6e\u4ee5\u652f\u6301 property \u8bbf\u95ee

        # \u2500\u2500 \u8111\u80bf\u7624\u914d\u7f6e \u2500\u2500
        raw_tumor = self._raw.get("tumor", {})
        self.tumor = TumorConfig(
            classes=raw_tumor.get("classes", ["glioma", "meningioma", "pituitary", "notumor"]),
            class_names_cn=raw_tumor.get("class_names_cn", {}),
            image_size=raw_tumor.get("image_size", [224, 224]),
        )
        self._tumor_raw = raw_tumor

        # \u2500\u2500 \u53ef\u89c6\u5316\u914d\u7f6e \u2500\u2500
        raw_viz = self._raw.get("visualization", {})
        self.viz = VizConfig(
            figure_dpi=raw_viz.get("figure_dpi", 150),
            font_family=raw_viz.get("font_family", "SimHei"),
            color_palette=raw_viz.get("color_palette", ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4"]),
            style=raw_viz.get("style", "seaborn-v0_8-whitegrid"),
        )

        # \u2500\u2500 \u65e5\u5fd7\u914d\u7f6e \u2500\u2500
        raw_log = self._raw.get("logging", {})
        self.log_level = raw_log.get("level", "INFO")
        self.log_file = str(base_dir / raw_log.get("file", "outputs/logs/project.log"))

    @classmethod
    def get_instance(cls, config_path: str = None) -> "Config":
        """\u83b7\u53d6 Config \u5355\u4f8b\u5b9e\u4f8b

        Args:
            config_path: YAML \u914d\u7f6e\u6587\u4ef6\u8def\u5f84\uff08\u4ec5\u5728\u9996\u6b21\u521b\u5efa\u65f6\u4f7f\u7528\uff09

        Returns:
            Config \u5355\u4f8b\u5bf9\u8c61
        """
        if cls._instance is None:
            cls._instance = cls(config_path)
        return cls._instance

    # \u2500\u2500 \u4fbf\u6377\u5c5e\u6027 \u2500\u2500

    @property
    def desensitize_salt(self) -> str:
        """\u6570\u636e\u8131\u654f\u54c8\u5e0c\u76d0\u503c"""
        return self._insurance_raw.get("desensitize", {}).get("salt", "medical_insurance_salt_2024")

    @property
    def output_figures_dir(self) -> str:
        """\u56fe\u8868\u8f93\u51fa\u76ee\u5f55\u8def\u5f84"""
        return os.path.join(self.paths.output_dir, "figures")

    @property
    def output_reports_dir(self) -> str:
        """\u62a5\u544a\u8f93\u51fa\u76ee\u5f55\u8def\u5f84"""
        return os.path.join(self.paths.output_dir, "reports")

    @property
    def output_logs_dir(self) -> str:
        """\u65e5\u5fd7\u8f93\u51fa\u76ee\u5f55\u8def\u5f84"""
        return os.path.join(self.paths.output_dir, "logs")


def get_config(config_path: str = None) -> Config:
    """\u83b7\u53d6\u5168\u5c40\u914d\u7f6e\u5bf9\u8c61\u7684\u4fbf\u6377\u51fd\u6570

    Args:
        config_path: YAML \u914d\u7f6e\u6587\u4ef6\u8def\u5f84\uff08\u53ef\u9009\uff09

    Returns:
        Config \u5355\u4f8b\u5bf9\u8c61
    """
    return Config.get_instance(config_path)
