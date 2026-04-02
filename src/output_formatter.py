"""
CLI 分组结果输出格式化器模块

提供彩色终端输出、表格格式化、分页显示等功能，
用于将 DRG 分组结果以可读性良好的方式展示给用户。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

from .drg_grouper import DRGResult, ConfidenceLevel


class OutputMode(Enum):
    """输出模式枚举"""
    SUMMARY = "summary"      # 摘要模式
    DETAILED = "detailed"   # 详细模式


class ANSIColors:
    """ANSI 颜色代码"""
    # 基础色
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # 前景色
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # 背景色
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"


@dataclass
class OutputConfig:
    """输出配置"""
    use_colors: bool = True           # 是否使用彩色输出
    mode: OutputMode = OutputMode.SUMMARY  # 输出模式
    show_patient_id: bool = True      # 是否显示患者ID
    page_size: int = 20              # 分页大小（0=不分页）


class OutputFormatter:
    """DRG 分组结果输出格式化器

    支持彩色终端输出、表格格式化、摘要/详细模式切换。
    """

    # 置信度颜色映射
    CONFIDENCE_COLORS = {
        ConfidenceLevel.HIGH: ANSIColors.GREEN,
        ConfidenceLevel.MEDIUM: ANSIColors.YELLOW,
        ConfidenceLevel.LOW: ANSIColors.RED,
    }

    # 置信度文字映射
    CONFIDENCE_TEXT = {
        ConfidenceLevel.HIGH: "高置信",
        ConfidenceLevel.MEDIUM: "中置信",
        ConfidenceLevel.LOW: "低置信",
    }

    def __init__(self, config: Optional[OutputConfig] = None) -> None:
        """初始化格式化器

        Args:
            config: 输出配置，默认为 DefaultOutputConfig
        """
        self.config = config or OutputConfig()

    def _colorize(self, text: str, color: str) -> str:
        """为文本添加颜色

        Args:
            text: 原始文本
            color: ANSI 颜色代码

        Returns:
            带颜色的文本（如果启用彩色输出）
        """
        if not self.config.use_colors:
            return text
        return f"{color}{text}{ANSIColors.RESET}"

    def _bold(self, text: str) -> str:
        """加粗文本"""
        if not self.config.use_colors:
            return text
        return f"{ANSIColors.BOLD}{text}{ANSIColors.RESET}"

    def _get_confidence_color(self, confidence: str) -> str:
        """获取置信度对应的颜色"""
        return self.CONFIDENCE_COLORS.get(confidence, ANSIColors.WHITE)

    def _format_header(self, title: str, width: int = 60) -> str:
        """格式化标题栏

        Args:
            title: 标题文本
            width: 总宽度

        Returns:
            格式化后的标题
        """
        padding = width - len(title) - 2
        left_pad = padding // 2
        right_pad = padding - left_pad
        line = "=" * width
        title_line = "=" + " " * left_pad + title + " " * right_pad + "="
        return f"\n{line}\n{title_line}\n{line}\n"

    def _format_divider(self, char: str = "-", width: int = 60) -> str:
        """格式化分隔线"""
        return char * width

    def _format_table_row(self, cells: list[str], widths: list[int]) -> str:
        """格式化表格行

        Args:
            cells: 单元格内容列表
            widths: 各列宽度列表

        Returns:
            格式化后的表格行
        """
        row = "|"
        for cell, width in zip(cells, widths):
            row += f" {cell:<{width}} |"
        return row

    def format_result(
        self,
        result: DRGResult,
        patient_id: Optional[str] = None,
    ) -> str:
        """格式化分组结果（主方法）

        Args:
            result: DRG 分组结果
            patient_id: 患者ID（可选）

        Returns:
            格式化后的字符串
        """
        if self.config.mode == OutputMode.DETAILED:
            return self.format_detailed(result, patient_id)
        return self.format_summary(result, patient_id)

    def format_summary(
        self,
        result: DRGResult,
        patient_id: Optional[str] = None,
    ) -> str:
        """格式化分组结果摘要

        Args:
            result: DRG 分组结果
            patient_id: 患者ID（可选）

        Returns:
            格式化后的摘要字符串
        """
        lines: list[str] = []

        # 标题
        lines.append(self._format_header("DRG 分组结果"))

        # 患者信息行
        if self.config.show_patient_id and patient_id:
            lines.append(f"  患者ID: {self._bold(patient_id)}")
            lines.append("")

        # DRG 结果卡片
        confidence_color = self._get_confidence_color(result.confidence)
        confidence_text = self.CONFIDENCE_TEXT.get(
            result.confidence, result.confidence
        )

        lines.append(f"  {'推荐DRG组别:':<12} {self._bold(result.drg_code)} ({result.drg_name})")
        lines.append(f"  {'置信度:':<12} {self._colorize(confidence_text, confidence_color)}")

        if result.is_ambiguous:
            lines.append(f"  {self._colorize('⚠ 存在歧义，建议人工确认', ANSIColors.YELLOW)}")

        lines.append("")

        # 诊断信息
        lines.append(self._format_divider())
        lines.append("  诊断信息")
        lines.append(f"  {'主诊断:':<12} {result.primary_diag}")
        if result.secondary_diags:
            lines.append(f"  {'次诊断:':<12} {', '.join(result.secondary_diags)}")
        if result.procedures:
            lines.append(f"  {'手术操作:':<12} {', '.join(result.procedures)}")

        lines.append("")

        # 入组依据
        lines.append(self._format_divider())
        lines.append("  入组依据条款")
        for i, clause in enumerate(result.basis_clauses, 1):
            lines.append(f"  {i}. {clause}")

        lines.append("")
        lines.append(self._format_divider("=", width=60))

        return "\n".join(lines)

    def format_detailed(
        self,
        result: DRGResult,
        patient_id: Optional[str] = None,
    ) -> str:
        """格式化分组结果详情（展示完整匹配流程）

        Args:
            result: DRG 分组结果
            patient_id: 患者ID（可选）

        Returns:
            格式化后的详细字符串
        """
        lines: list[str] = []

        # 标题
        lines.append(self._format_header("DRG 分组结果（详细）"))

        # 患者信息
        if self.config.show_patient_id and patient_id:
            lines.append(f"  患者ID: {self._bold(patient_id)}")

        lines.append("")

        # Step 1: 输入信息
        lines.append(self._colorize("【Step 1】输入信息", ANSIColors.CYAN))
        lines.append(f"  主诊断:   {result.primary_diag}")
        lines.append(f"  次诊断:   {', '.join(result.secondary_diags) if result.secondary_diags else '（无）'}")
        lines.append(f"  手术操作: {', '.join(result.procedures) if result.procedures else '（无）'}")

        lines.append("")

        # Step 2: MDC 分类结果
        lines.append(self._colorize("【Step 2】MDC 主诊分类", ANSIColors.CYAN))
        if result.matched_mdc:
            lines.append(f"  分类结果: {result.matched_mdc.mdc_code} - {result.matched_mdc.mdc_name}")
        else:
            lines.append(f"  {self._colorize('无法分类到任何 MDC', ANSIColors.RED)}")

        lines.append("")

        # Step 3: ADRG 匹配结果
        lines.append(self._colorize("【Step 3】ADRG 手术匹配", ANSIColors.CYAN))
        if result.matched_adrgs:
            lines.append(f"  匹配到 {len(result.matched_adrgs)} 条 ADRG 规则:")
            for r in result.matched_adrgs:
                lines.append(f"    - {r.adrg_code}: {r.adrg_name}")
        else:
            lines.append("  未匹配到任何 ADRG 规则")

        lines.append("")

        # Step 4: DRG 确定结果
        lines.append(self._colorize("【Step 4】DRG 分组确定", ANSIColors.CYAN))
        confidence_color = self._get_confidence_color(result.confidence)
        confidence_text = self.CONFIDENCE_TEXT.get(
            result.confidence, result.confidence
        )

        lines.append(f"  DRG 编码: {self._bold(result.drg_code)}")
        lines.append(f"  DRG 名称: {result.drg_name}")
        lines.append(f"  置信度:   {self._colorize(confidence_text, confidence_color)}")

        if result.is_ambiguous:
            lines.append(f"  {self._colorize('⚠ 存在歧义，建议人工确认', ANSIColors.YELLOW)}")

        lines.append("")

        # Step 5: 入组依据条款
        lines.append(self._colorize("【Step 5】入组依据条款", ANSIColors.CYAN))
        for i, clause in enumerate(result.basis_clauses, 1):
            lines.append(f"  {i}. {clause}")

        lines.append("")
        lines.append(self._format_divider("=", width=60))

        return "\n".join(lines)

    def format_batch_results(
        self,
        results: list[DRGResult],
        patient_ids: Optional[list[str]] = None,
    ) -> str:
        """格式化批量分组结果（表格形式）

        Args:
            results: 分组结果列表
            patient_ids: 患者ID列表（与 results 对应）

        Returns:
            格式化后的表格字符串
        """
        if not results:
            return "无分组结果"

        lines: list[str] = []

        # 标题
        lines.append(self._format_header("批量 DRG 分组结果"))

        # 表头
        col_widths = [12, 10, 8, 20]
        headers = ["患者ID", "DRG编码", "置信度", "DRG名称"]
        lines.append(self._format_table_row(headers, col_widths))
        lines.append(self._format_table_row(["-" * w for w in col_widths], col_widths))

        # 数据行
        for i, result in enumerate(results):
            pid = patient_ids[i] if patient_ids and i < len(patient_ids) else f"#{i + 1}"
            conf_text = self.CONFIDENCE_TEXT.get(result.confidence, result.confidence)

            # DRG 名称截断（如果太长）
            drg_name = result.drg_name[:18] + ".." if len(result.drg_name) > 20 else result.drg_name

            row = [
                pid[:12],
                result.drg_code[:10],
                conf_text[:6],
                drg_name,
            ]
            lines.append(self._format_table_row(row, col_widths))

        lines.append("")
        lines.append(self._format_divider("=", width=60))
        lines.append(f"  共 {len(results)} 条记录")

        # 统计信息
        confidence_counts = {"高": 0, "中": 0, "低": 0}
        for r in results:
            if r.confidence == ConfidenceLevel.HIGH:
                confidence_counts["高"] += 1
            elif r.confidence == ConfidenceLevel.MEDIUM:
                confidence_counts["中"] += 1
            else:
                confidence_counts["低"] += 1

        lines.append(f"  高置信: {confidence_counts['高']} | 中置信: {confidence_counts['中']} | 低置信: {confidence_counts['低']}")

        return "\n".join(lines)

    def export_json(
        self,
        result: DRGResult,
        output_path: str,
        patient_id: Optional[str] = None,
    ) -> None:
        """导出分组结果为 JSON 文件

        Args:
            result: DRG 分组结果
            output_path: 输出文件路径
            patient_id: 患者ID（可选）
        """
        export_data = {
            "patient_id": patient_id,
            "primary_diag": result.primary_diag,
            "secondary_diags": result.secondary_diags,
            "procedures": result.procedures,
            "drg_result": result.to_dict(),
            "timestamp": datetime.now().isoformat(),
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

    def export_batch_json(
        self,
        results: list[DRGResult],
        output_path: str,
        patient_ids: Optional[list[str]] = None,
    ) -> None:
        """批量导出分组结果为 JSON 文件

        Args:
            results: 分组结果列表
            output_path: 输出文件路径
            patient_ids: 患者ID列表（与 results 对应，可选）
        """
        export_list = []
        for i, result in enumerate(results):
            pid = patient_ids[i] if patient_ids and i < len(patient_ids) else None
            export_item = {
                "patient_id": pid,
                "primary_diag": result.primary_diag,
                "secondary_diags": result.secondary_diags,
                "procedures": result.procedures,
                "drg_result": result.to_dict(),
                "timestamp": datetime.now().isoformat(),
            }
            export_list.append(export_item)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_list, f, ensure_ascii=False, indent=2)

    @staticmethod
    def format_error(message: str, use_colors: bool = True) -> str:
        """格式化错误信息

        Args:
            message: 错误消息
            use_colors: 是否使用彩色输出

        Returns:
            格式化后的错误字符串
        """
        if use_colors:
            return f"\n{ANSIColors.RED}错误: {message}{ANSIColors.RESET}\n"
        return f"\n错误: {message}\n"

    @staticmethod
    def format_warning(message: str, use_colors: bool = True) -> str:
        """格式化警告信息

        Args:
            message: 警告消息
            use_colors: 是否使用彩色输出

        Returns:
            格式化后的警告字符串
        """
        if use_colors:
            return f"{ANSIColors.YELLOW}警告: {message}{ANSIColors.RESET}"
        return f"警告: {message}"

    @staticmethod
    def format_success(message: str, use_colors: bool = True) -> str:
        """格式化成功信息

        Args:
            message: 成功消息
            use_colors: 是否使用彩色输出

        Returns:
            格式化后的成功字符串
        """
        if use_colors:
            return f"{ANSIColors.GREEN}成功: {message}{ANSIColors.RESET}"
        return f"成功: {message}"

    def format_candidates(
        self,
        candidates: list[DRGResult],
        patient_id: Optional[str] = None,
    ) -> str:
        """格式化歧义候选列表（供用户选择）

        Args:
            candidates: 候选 DRG 结果列表
            patient_id: 患者ID（可选）

        Returns:
            格式化后的候选列表字符串
        """
        lines: list[str] = []

        # 标题
        lines.append(self._format_header("DRG 候选列表（请选择）"))

        # 患者信息
        if patient_id:
            lines.append(f"  患者ID: {self._bold(patient_id)}")
            lines.append("")

        lines.append(self._colorize("存在多个可能的 DRG 分组，请输入编号选择：", ANSIColors.YELLOW))
        lines.append("")

        # 逐条显示候选
        for i, candidate in enumerate(candidates, 1):
            confidence_color = self._get_confidence_color(candidate.confidence)
            confidence_text = self.CONFIDENCE_TEXT.get(
                candidate.confidence, candidate.confidence
            )

            lines.append(f"  【{i}】 {candidate.drg_code} - {candidate.drg_name}")
            lines.append(f"      置信度: {self._colorize(confidence_text, confidence_color)}")

            # 显示匹配的 ADRG
            if candidate.matched_adrgs:
                adrg_names = ", ".join([f"{r.adrg_code}({r.adrg_name})" for r in candidate.matched_adrgs])
                lines.append(f"      匹配ADRG: {adrg_names}")

            lines.append("")

        lines.append(self._format_divider("="))
        lines.append("  请输入候选编号 (1-{}) 选择分组结果：".format(len(candidates)))

        return "\n".join(lines)
