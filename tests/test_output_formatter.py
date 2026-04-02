"""
output_formatter 模块单元测试

测试 CLI 分组结果的彩色输出、表格格式化、摘要/详细模式等功能。
"""

import pytest
from unittest.mock import MagicMock

from src.output_formatter import (
    OutputFormatter,
    OutputConfig,
    OutputMode,
    ANSIColors,
)
from src.drg_grouper import DRGResult, ConfidenceLevel, MDCCategory, ADRGRule


@pytest.fixture
def sample_mdc():
    """示例 MDC 分类"""
    return MDCCategory(
        mdc_code="K",
        mdc_name="消化系统疾病",
        icd10_prefixes=["K00-K93"],
    )


@pytest.fixture
def sample_adrg():
    """示例 ADRG 规则"""
    return ADRGRule(
        adrg_code="GU1",
        adrg_name="胃手术",
        required_mdc="K",
        icd9_cm3_codes=["45.41", "45.43"],
    )


@pytest.fixture
def sample_drg_result(sample_mdc, sample_adrg):
    """示例 DRG 分组结果"""
    return DRGResult(
        drg_code="KR1",
        drg_name="胃切除术",
        basis_clauses=[
            "【MDC分类】主诊断 K35.1 → K（消化系统疾病）",
            "【ADRG匹配】手术编码 [45.41] → 匹配到 1 条 ADRG：GU1(胃手术)",
            "【DRG确定】唯一匹配：MDC K + ADRG GU1 → KR1（胃切除术）",
        ],
        confidence=ConfidenceLevel.HIGH,
        matched_mdc=sample_mdc,
        matched_adrgs=[sample_adrg],
        primary_diag="K35.1",
        secondary_diags=["K80.0", "K81.0"],
        procedures=["45.41"],
        is_ambiguous=False,
    )


@pytest.fixture
def low_confidence_result():
    """低置信度结果（无匹配）"""
    return DRGResult(
        drg_code="0000",
        drg_name="未分类",
        basis_clauses=[
            "【MDC分类】主诊断 Z99.8 → 未匹配到任何 MDC 分类，请人工确认",
        ],
        confidence=ConfidenceLevel.LOW,
        matched_mdc=None,
        matched_adrgs=[],
        primary_diag="Z99.8",
        secondary_diags=[],
        procedures=[],
        is_ambiguous=False,
    )


@pytest.fixture
def ambiguous_result(sample_mdc, sample_adrg):
    """歧义结果（多候选）"""
    # 创建第二个候选
    adrg2 = ADRGRule(
        adrg_code="GU2",
        adrg_name="肠切除术",
        required_mdc="K",
        icd9_cm3_codes=["45.6", "45.7"],
    )

    candidate1 = DRGResult(
        drg_code="KR1",
        drg_name="胃切除术",
        basis_clauses=[
            "【MDC分类】主诊断 K31.1 → K（消化系统疾病）",
            "【DRG确定】候选 1：MDC K + ADRG GU1 → KR1（胃切除术）",
        ],
        confidence=ConfidenceLevel.HIGH,
        matched_mdc=sample_mdc,
        matched_adrgs=[sample_adrg],
        primary_diag="K31.1",
        secondary_diags=[],
        procedures=["45.41"],
        is_ambiguous=False,
        candidates=[],
    )

    candidate2 = DRGResult(
        drg_code="KR2",
        drg_name="肠切除术",
        basis_clauses=[
            "【MDC分类】主诊断 K31.1 → K（消化系统疾病）",
            "【DRG确定】候选 2：MDC K + ADRG GU2 → KR2（肠切除术）",
        ],
        confidence=ConfidenceLevel.HIGH,
        matched_mdc=sample_mdc,
        matched_adrgs=[adrg2],
        primary_diag="K31.1",
        secondary_diags=[],
        procedures=["45.6"],
        is_ambiguous=False,
        candidates=[],
    )

    return DRGResult(
        drg_code="KR1",
        drg_name="胃切除术",
        basis_clauses=[
            "【MDC分类】主诊断 K31.1 → K（消化系统疾病）",
            "【ADRG匹配】手术编码 [45.41, 45.43] → 匹配到 2 条 ADRG",
            "【DRG确定】存在 2 个候选 DRG（建议人工确认）：",
            "  候选 1: KR1（胃切除术）",
            "  候选 2: KR2（肠切除术）",
            "  默认返回置信度最高的：KR1（胃切除术）",
        ],
        confidence=ConfidenceLevel.MEDIUM,
        matched_mdc=sample_mdc,
        matched_adrgs=[sample_adrg],
        primary_diag="K31.1",
        secondary_diags=[],
        procedures=["45.41", "45.43"],
        is_ambiguous=True,
        candidates=[candidate1, candidate2],
    )


class TestOutputConfig:
    """OutputConfig 配置类测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = OutputConfig()
        assert config.use_colors is True
        assert config.mode == OutputMode.SUMMARY
        assert config.show_patient_id is True
        assert config.page_size == 20

    def test_custom_config(self):
        """测试自定义配置"""
        config = OutputConfig(
            use_colors=False,
            mode=OutputMode.DETAILED,
            show_patient_id=False,
            page_size=50,
        )
        assert config.use_colors is False
        assert config.mode == OutputMode.DETAILED
        assert config.show_patient_id is False
        assert config.page_size == 50


class TestOutputFormatterSummary:
    """摘要模式测试"""

    def test_format_summary_basic(self, sample_drg_result):
        """测试基本摘要格式化"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(sample_drg_result)

        assert "DRG 分组结果" in output
        assert "KR1" in output
        assert "胃切除术" in output
        assert "高" in output

    def test_format_summary_with_patient_id(self, sample_drg_result):
        """测试带患者ID的摘要"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(sample_drg_result, patient_id="P12345")

        assert "P12345" in output
        assert "患者ID" in output

    def test_format_summary_hides_patient_id_when_disabled(
        self, sample_drg_result
    ):
        """测试禁用患者ID显示"""
        config = OutputConfig(use_colors=False, show_patient_id=False)
        formatter = OutputFormatter(config)
        output = formatter.format_summary(sample_drg_result, patient_id="P12345")

        assert "P12345" not in output

    def test_format_summary_shows_procedures(self, sample_drg_result):
        """测试显示手术操作信息"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(sample_drg_result)

        assert "45.41" in output
        assert "K35.1" in output
        assert "K80.0" in output

    def test_format_summary_shows_ambiguous_warning(self, ambiguous_result):
        """测试歧义警告显示"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(ambiguous_result)

        assert "歧义" in output
        assert "建议人工确认" in output


class TestOutputFormatterDetailed:
    """详细模式测试"""

    def test_format_detailed_basic(self, sample_drg_result):
        """测试基本详细格式化"""
        config = OutputConfig(use_colors=False, mode=OutputMode.DETAILED)
        formatter = OutputFormatter(config)
        output = formatter.format_detailed(sample_drg_result)

        assert "DRG 分组结果（详细）" in output
        assert "Step 1" in output
        assert "Step 2" in output
        assert "Step 3" in output
        assert "Step 4" in output
        assert "Step 5" in output

    def test_format_detailed_shows_all_steps(self, sample_drg_result):
        """测试显示所有步骤"""
        config = OutputConfig(use_colors=False, mode=OutputMode.DETAILED)
        formatter = OutputFormatter(config)
        output = formatter.format_detailed(sample_drg_result)

        assert "输入信息" in output
        assert "MDC 主诊分类" in output
        assert "ADRG 手术匹配" in output
        assert "DRG 分组确定" in output
        assert "入组依据条款" in output

    def test_format_detailed_with_patient_id(self, sample_drg_result):
        """测试带患者ID的详细模式"""
        config = OutputConfig(use_colors=False, mode=OutputMode.DETAILED)
        formatter = OutputFormatter(config)
        output = formatter.format_detailed(sample_drg_result, patient_id="P12345")

        assert "P12345" in output


class TestOutputFormatterMainMethod:
    """format_result 主方法测试"""

    def test_format_result_uses_summary_mode_by_default(
        self, sample_drg_result
    ):
        """测试默认使用摘要模式"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_result(sample_drg_result)

        assert "DRG 分组结果" in output
        assert "DRG 分组结果（详细）" not in output

    def test_format_result_switches_to_detailed_mode(
        self, sample_drg_result
    ):
        """测试切换到详细模式"""
        config = OutputConfig(use_colors=False, mode=OutputMode.DETAILED)
        formatter = OutputFormatter(config)
        output = formatter.format_result(sample_drg_result)

        assert "DRG 分组结果（详细）" in output


class TestOutputFormatterBatch:
    """批量结果格式化测试"""

    def test_format_batch_results_empty(self):
        """测试空批量结果"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_batch_results([])

        assert "无分组结果" in output

    def test_format_batch_results_single(self, sample_drg_result):
        """测试单条批量结果"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_batch_results([sample_drg_result], ["P001"])

        assert "批量 DRG 分组结果" in output
        assert "P001" in output
        assert "KR1" in output

    def test_format_batch_results_multiple(self, sample_drg_result):
        """测试多条批量结果"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))

        results = [
            sample_drg_result,
            sample_drg_result,
        ]
        patient_ids = ["P001", "P002"]

        output = formatter.format_batch_results(results, patient_ids)

        assert "P001" in output
        assert "P002" in output
        assert "KR1" in output
        assert "共 2 条记录" in output

    def test_format_batch_results_without_patient_ids(
        self, sample_drg_result
    ):
        """测试无患者ID的批量结果"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_batch_results([sample_drg_result])

        assert "#1" in output
        assert "P001" not in output

    def test_format_batch_results_confidence_stats(
        self, sample_drg_result, low_confidence_result
    ):
        """测试置信度统计"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))

        results = [
            sample_drg_result,  # 高
            sample_drg_result,  # 高
            low_confidence_result,  # 低
        ]

        output = formatter.format_batch_results(results)

        assert "高置信: 2" in output
        assert "低置信: 1" in output


class TestOutputFormatterStaticMethods:
    """静态方法测试"""

    def test_format_error(self):
        """测试错误信息格式化"""
        output = OutputFormatter.format_error("文件不存在")

        assert "错误" in output
        assert "文件不存在" in output

    def test_format_warning(self):
        """测试警告信息格式化"""
        output = OutputFormatter.format_warning("编码格式异常")

        assert "警告" in output
        assert "编码格式异常" in output

    def test_format_success(self):
        """测试成功信息格式化"""
        output = OutputFormatter.format_success("分组完成")

        assert "成功" in output
        assert "分组完成" in output

    def test_format_error_without_colors(self):
        """测试不带颜色的错误信息"""
        output = OutputFormatter.format_error("错误消息", use_colors=False)

        assert "错误" in output
        assert "\033[" not in output  # 无 ANSI 转义码


class TestANSIColors:
    """ANSI 颜色代码测试"""

    def test_colors_defined(self):
        """测试颜色代码已定义"""
        assert ANSIColors.RED
        assert ANSIColors.GREEN
        assert ANSIColors.YELLOW
        assert ANSIColors.RESET

    def test_reset_code(self):
        """测试重置代码"""
        assert "0" in ANSIColors.RESET


class TestConfidenceFormatting:
    """置信度格式化测试"""

    def test_high_confidence_in_summary(self, sample_drg_result):
        """测试高置信度显示"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(sample_drg_result)

        assert "高" in output
        assert "KR1" in output

    def test_low_confidence_in_summary(self, low_confidence_result):
        """测试低置信度显示"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(low_confidence_result)

        assert "低" in output
        assert "0000" in output
        assert "未分类" in output

    def test_medium_confidence_in_summary(self, ambiguous_result):
        """测试中置信度显示"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_summary(ambiguous_result)

        assert "中" in output
        assert "歧义" in output


class TestJsonExport:
    """JSON 导出功能测试"""

    def test_export_json_single_result(self, sample_drg_result, tmp_path):
        """测试单条结果 JSON 导出"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "result.json"

        formatter.export_json(sample_drg_result, str(output_file), patient_id="P001")

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["patient_id"] == "P001"
        assert data["primary_diag"] == "K35.1"
        assert data["procedures"] == ["45.41"]
        assert data["drg_result"]["drg_code"] == "KR1"
        assert data["drg_result"]["drg_name"] == "胃切除术"
        assert data["drg_result"]["confidence"] == "高"
        assert "timestamp" in data

    def test_export_json_without_patient_id(self, sample_drg_result, tmp_path):
        """测试不带患者ID的JSON导出"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "result.json"

        formatter.export_json(sample_drg_result, str(output_file))

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["patient_id"] is None
        assert data["drg_result"]["drg_code"] == "KR1"

    def test_export_batch_json_multiple_results(self, sample_drg_result, tmp_path):
        """测试批量 JSON 导出"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "batch.json"

        results = [
            sample_drg_result,
            sample_drg_result,
        ]
        patient_ids = ["P001", "P002"]

        formatter.export_batch_json(results, str(output_file), patient_ids)

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert isinstance(data, list)
        assert len(data) == 2
        assert data[0]["patient_id"] == "P001"
        assert data[0]["drg_result"]["drg_code"] == "KR1"
        assert data[1]["patient_id"] == "P002"
        assert data[1]["drg_result"]["drg_code"] == "KR1"

    def test_export_batch_json_without_patient_ids(self, sample_drg_result, tmp_path):
        """测试批量导出不带患者ID"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "batch.json"

        results = [sample_drg_result]
        formatter.export_batch_json(results, str(output_file))

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert len(data) == 1
        assert data[0]["patient_id"] is None

    def test_export_batch_json_empty_results(self, tmp_path):
        """测试批量导出空列表"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "batch.json"

        formatter.export_batch_json([], str(output_file))

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert isinstance(data, list)
        assert len(data) == 0

    def test_export_json_ambiguous_result(self, ambiguous_result, tmp_path):
        """测试歧义结果的 JSON 导出"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "ambiguous.json"

        formatter.export_json(ambiguous_result, str(output_file), patient_id="P003")

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["patient_id"] == "P003"
        assert data["drg_result"]["is_ambiguous"] is True
        assert data["drg_result"]["confidence"] == "中"

    def test_export_json_low_confidence_result(self, low_confidence_result, tmp_path):
        """测试低置信度结果的 JSON 导出"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "low_conf.json"

        formatter.export_json(low_confidence_result, str(output_file))

        assert output_file.exists()
        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["drg_result"]["drg_code"] == "0000"
        assert data["drg_result"]["confidence"] == "低"

    def test_export_json_timestamp_format(self, sample_drg_result, tmp_path):
        """测试 JSON 时间戳格式"""
        formatter = OutputFormatter(OutputConfig())
        output_file = tmp_path / "timestamp.json"

        formatter.export_json(sample_drg_result, str(output_file))

        import json
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        # ISO 格式时间戳应包含日期和时间
        assert "T" in data["timestamp"]
        # 验证时间戳可解析
        from datetime import datetime
        parsed = datetime.fromisoformat(data["timestamp"])
        assert parsed.year == 2026


class TestFormatCandidates:
    """format_candidates 候选列表格式化测试"""

    def test_format_candidates_basic(self, ambiguous_result):
        """测试基本候选列表格式化"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates(ambiguous_result.candidates, patient_id="P001")

        assert "DRG 候选列表" in output
        assert "P001" in output
        assert "KR1" in output
        assert "KR2" in output
        assert "胃切除术" in output
        assert "肠切除术" in output

    def test_format_candidates_includes_drg_codes(self, ambiguous_result):
        """测试候选列表包含 DRG 编码"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates(ambiguous_result.candidates)

        assert "【1】" in output
        assert "【2】" in output

    def test_format_candidates_empty_list(self):
        """测试空候选列表"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates([])

        assert "DRG 候选列表" in output
        assert "请输入候选编号" in output

    def test_format_candidates_single_candidate(self, sample_drg_result):
        """测试单个候选"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates([sample_drg_result])

        assert "【1】" in output
        assert "KR1" in output

    def test_format_candidates_with_confidence(self, ambiguous_result):
        """测试候选列表包含置信度信息"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates(ambiguous_result.candidates)

        # 候选应该有高置信度
        assert "高" in output

    def test_format_candidates_with_adrg_info(self, ambiguous_result):
        """测试候选列表包含 ADRG 匹配信息"""
        formatter = OutputFormatter(OutputConfig(use_colors=False))
        output = formatter.format_candidates(ambiguous_result.candidates)

        # 候选应该显示匹配的 ADRG
        assert "GU1" in output or "GU2" in output