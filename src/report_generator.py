"""
HTML 报告生成器模块

使用 Jinja2 模板生成 DRG 分组结果的 HTML 报告，
支持浏览器查看，适合打印。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .drg_grouper import DRGResult, ConfidenceLevel
from .icd_reference import ICDReferenceTable
from .icd9_cm3_reference import ICD9CM3ReferenceTable


@dataclass
class ReportConfig:
    """报告配置"""
    title: str = "DRG 分组结果报告"
    include_icd_reference: bool = True  # 是否包含 ICD 编码对照表
    include_css: bool = True  # 是否包含内联 CSS


class HTMLReportGenerator:
    """HTML 报告生成器"""

    def __init__(
        self,
        template_dir: str | Path | None = None,
        icd10_table: ICDReferenceTable | None = None,
        icd9_cm3_table: ICD9CM3ReferenceTable | None = None,
    ) -> None:
        """初始化 HTML 报告生成器

        Args:
            template_dir: 模板目录路径，默认为 templates/
            icd10_table: ICD-10 编码参照表（用于显示诊断名称）
            icd9_cm3_table: ICD-9-CM-3 编码参照表（用于显示手术名称）
        """
        if template_dir is None:
            # 默认使用项目根目录下的 templates/
            template_dir = Path(__file__).parent.parent / "templates"
        else:
            template_dir = Path(template_dir)

        self._template_dir = template_dir
        self._icd10_table = icd10_table
        self._icd9_cm3_table = icd9_cm3_table

        # 初始化 Jinja2 环境
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml']),
        )

    def generate(
        self,
        result: DRGResult,
        output_path: str | Path,
        config: ReportConfig | None = None,
        patient_id: str | None = None,
    ) -> None:
        """生成 HTML 报告

        Args:
            result: DRG 分组结果
            output_path: 输出 HTML 文件路径
            config: 报告配置
            patient_id: 患者ID（可选）
        """
        if config is None:
            config = ReportConfig()

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 渲染模板
        template = self._jinja_env.get_template("report_template.html")
        html_content = template.render(
            config=config,
            result=result,
            patient_id=patient_id,
            icd10_table=self._icd10_table,
            icd9_cm3_table=self._icd9_cm3_table,
            now=datetime.now(),
            confidence_class=self._get_confidence_class(result.confidence),
            icd10_name=self._get_icd10_name,
            icd9_name=self._get_icd9_name,
        )

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def _get_confidence_class(self, confidence: str) -> str:
        """获取置信度对应的 CSS 类名

        Args:
            confidence: 置信度（高/中/低）

        Returns:
            CSS 类名
        """
        class_map = {
            ConfidenceLevel.HIGH: "confidence-high",
            ConfidenceLevel.MEDIUM: "confidence-medium",
            ConfidenceLevel.LOW: "confidence-low",
        }
        return class_map.get(confidence, "confidence-low")

    def _get_icd10_name(self, code: str) -> str:
        """获取 ICD-10 编码对应的名称

        Args:
            code: ICD-10 编码

        Returns:
            编码名称，未找到返回原始编码
        """
        if self._icd10_table is None:
            return code
        icd10_code = self._icd10_table.find_by_code(code)
        return icd10_code.name if icd10_code else code

    def _get_icd9_name(self, code: str) -> str:
        """获取 ICD-9-CM-3 编码对应的名称

        Args:
            code: ICD-9-CM-3 编码

        Returns:
            编码名称，未找到返回原始编码
        """
        if self._icd9_cm3_table is None:
            return code
        icd9_code = self._icd9_cm3_table.find_by_code(code)
        return icd9_code.name if icd9_code else code

    def generate_batch(
        self,
        results: list[DRGResult],
        output_dir: str | Path,
        patient_ids: list[str] | None = None,
        config: ReportConfig | None = None,
    ) -> list[str]:
        """批量生成 HTML 报告

        Args:
            results: DRG 分组结果列表
            output_dir: 输出目录
            patient_ids: 患者ID列表（与 results 一一对应）
            config: 报告配置

        Returns:
            生成的报告文件路径列表
        """
        if config is None:
            config = ReportConfig()

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        output_paths: list[str] = []
        for i, result in enumerate(results):
            pid = patient_ids[i] if patient_ids and i < len(patient_ids) else f"record_{i + 1}"
            output_path = output_dir / f"drg_report_{pid}.html"
            self.generate(result, output_path, config, pid)
            output_paths.append(str(output_path))

        return output_paths
