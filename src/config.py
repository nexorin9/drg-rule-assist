"""
配置管理模块

支持从 config.yaml 加载配置，并通过环境变量 DRG_CONFIG_PATH 覆盖。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class DataPaths:
    """数据文件路径配置"""
    icd10_csv_path: str = "data/icd10_sample.csv"
    icd9_cm3_csv_path: str = "data/icd9_cm3_sample.csv"
    mdc_rules_csv_path: str = "data/mdc_rules.csv"
    adrg_rules_csv_path: str = "data/adrg_rules.csv"

    def resolve(self, base_dir: Path | None = None) -> "DataPaths":
        """解析相对路径为绝对路径"""
        if base_dir is None:
            base_dir = Path(__file__).parent.parent

        def resolve_path(p: str) -> Path:
            path = Path(p)
            if path.is_absolute():
                return path
            return base_dir / path

        return DataPaths(
            icd10_csv_path=str(resolve_path(self.icd10_csv_path)),
            icd9_cm3_csv_path=str(resolve_path(self.icd9_cm3_csv_path)),
            mdc_rules_csv_path=str(resolve_path(self.mdc_rules_csv_path)),
            adrg_rules_csv_path=str(resolve_path(self.adrg_rules_csv_path)),
        )


@dataclass
class GroupingConfig:
    """分组配置"""
    strict_mode: bool = False


@dataclass
class OutputConfig:
    """输出配置"""
    default_format: str = "text"
    show_confidence: bool = True


@dataclass
class Config:
    """完整配置类"""
    data: DataPaths = field(default_factory=DataPaths)
    grouping: GroupingConfig = field(default_factory=GroupingConfig)
    output: OutputConfig = field(default_factory=OutputConfig)

    @classmethod
    def from_dict(cls, d: dict) -> "Config":
        """从字典创建配置"""
        data_dict = d.get("data", {})
        grouping_dict = d.get("grouping", {})
        output_dict = d.get("output", {})

        return cls(
            data=DataPaths(
                icd10_csv_path=data_dict.get("icd10_csv_path", DataPaths().icd10_csv_path),
                icd9_cm3_csv_path=data_dict.get("icd9_cm3_csv_path", DataPaths().icd9_cm3_csv_path),
                mdc_rules_csv_path=data_dict.get("mdc_rules_csv_path", DataPaths().mdc_rules_csv_path),
                adrg_rules_csv_path=data_dict.get("adrg_rules_csv_path", DataPaths().adrg_rules_csv_path),
            ),
            grouping=GroupingConfig(
                strict_mode=grouping_dict.get("strict_mode", GroupingConfig().strict_mode),
            ),
            output=OutputConfig(
                default_format=output_dict.get("default_format", OutputConfig().default_format),
                show_confidence=output_dict.get("show_confidence", OutputConfig().show_confidence),
            ),
        )

    def resolve_paths(self, base_dir: Path | None = None) -> "Config":
        """解析所有相对路径为绝对路径"""
        resolved_data = self.data.resolve(base_dir)
        return Config(
            data=resolved_data,
            grouping=self.grouping,
            output=self.output,
        )


# 全局配置实例
_config: Optional[Config] = None


def load_config(config_path: str | Path | None = None) -> Config:
    """加载配置文件

    优先级（从高到低）：
    1. 通过 config_path 参数指定的文件
    2. 环境变量 DRG_CONFIG_PATH 指定的文件
    3. config.yaml（相对于项目根目录）

    Args:
        config_path: 配置文件路径（可选）

    Returns:
        Config 配置对象
    """
    global _config

    # 确定配置文件路径
    path: Path | None = None

    if config_path:
        path = Path(config_path)
    elif os.environ.get("DRG_CONFIG_PATH"):
        path = Path(os.environ["DRG_CONFIG_PATH"])
    else:
        # 默认查找 config.yaml
        default_paths = [
            Path(__file__).parent.parent / "config.yaml",
            Path.cwd() / "config.yaml",
        ]
        for p in default_paths:
            if p.exists():
                path = p
                break

    # 加载配置
    if path and path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = yaml.safe_load(f) or {}
            _config = Config.from_dict(d).resolve_paths(path.parent)
        except Exception as e:
            # 配置文件加载失败，使用默认配置
            import warnings
            warnings.warn(f"配置文件加载失败: {e}，使用默认配置")
            _config = Config()
    else:
        _config = Config()

    return _config


def get_config() -> Config:
    """获取当前配置（如果未加载则先加载）"""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reset_config() -> None:
    """重置配置（用于测试）"""
    global _config
    _config = None
