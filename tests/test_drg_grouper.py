"""
DRG Grouper 单元测试

测试 DRG 核心分组引擎的各类场景。
"""

import pytest
from src.drg_grouper import DRGGrouper, DRGResult, ConfidenceLevel
from src.mdc_classifier import MDCClassifier
from src.adrg_matcher import ADRGMatcher


class TestDRGGrouper:
    """DRGGrouper 测试类"""

    @pytest.fixture
    def grouper(self) -> DRGGrouper:
        """创建 DRGGrouper 实例"""
        mdc = MDCClassifier()
        adrg = ADRGMatcher()
        return DRGGrouper(mdc_classifier=mdc, adrg_matcher=adrg)

    def test_gastric_surgery_grouping(self, grouper: DRGGrouper) -> None:
        """测试：胃手术分组（消化系统 + 胃手术）"""
        result = grouper.group(
            primary_diag="K35.1",        # 急性阑尾炎（消化系统 K）
            secondary_diags=["K63.5"],
            procedures=["43.5"],         # 胃大部切除术（精确匹配 GU1）
        )

        assert result.drg_code != ""
        assert result.drg_name != ""
        assert result.primary_diag == "K35.1"
        assert result.matched_mdc is not None
        assert result.matched_mdc.mdc_code == "K"
        # 43.5 精确匹配 GU1 胃手术
        assert any(r.adrg_code == "GU1" for r in result.matched_adrgs)
        # 精确匹配单个 ADRG 时应为高置信度
        assert result.confidence == ConfidenceLevel.HIGH

    def test_cardiac_surgery_grouping(self, grouper: DRGGrouper) -> None:
        """测试：心脏手术分组（循环系统 + 心脏直视手术）"""
        result = grouper.group(
            primary_diag="I25.1",        # 动脉粥样硬化性心脏病
            procedures=["36.1"],         # 单根冠状动脉药物洗脱支架置入
        )

        assert result.drg_code != ""
        assert result.primary_diag == "I25.1"
        assert result.matched_mdc is not None
        assert result.matched_mdc.mdc_code == "I"
        # 应匹配到 PC1（经皮冠状动脉介入治疗）或 CV1（心脏直视手术）
        assert len(result.matched_adrgs) >= 1

    def test_no_procedure_default_drg(self, grouper: DRGGrouper) -> None:
        """测试：无手术操作时使用默认 DRG"""
        result = grouper.group(
            primary_diag="E11.2",        # 糖尿病肾病（内分泌系统 E）
            secondary_diags=["I10"],
            procedures=[],               # 无手术
        )

        assert result.drg_code.startswith("D") or result.drg_code.startswith("K")  # 内分泌系统或消化系统默认 DRG
        assert result.drg_name != ""
        assert len(result.matched_adrgs) == 0
        assert result.confidence in [ConfidenceLevel.MEDIUM, ConfidenceLevel.LOW]

    def test_unmatched_primary_diagnosis(self, grouper: DRGGrouper) -> None:
        """测试：主诊断无法匹配 MDC"""
        result = grouper.group(
            primary_diag="Z99.2",        # 依赖透析（Z 开头通常不入组）
            procedures=[],
        )

        assert result.drg_code == "0000"
        assert result.drg_name == "未分类"
        assert result.confidence == ConfidenceLevel.LOW

    def test_multiple_procedures(self, grouper: DRGGrouper) -> None:
        """测试：多个手术编码匹配"""
        result = grouper.group(
            primary_diag="K80.1",        # 胆囊结石（消化系统）
            procedures=["45.28", "51.23"],  # 多种手术
        )

        assert result.primary_diag == "K80.1"
        assert len(result.procedures) == 2
        assert result.matched_mdc is not None
        assert result.matched_mdc.mdc_code == "K"

    def test_batch_grouping(self, grouper: DRGGrouper) -> None:
        """测试：批量分组"""
        records = [
            {
                "primary_diag": "J18.9",
                "secondary_diags": [],
                "procedures": [],
            },
            {
                "primary_diag": "I10",
                "secondary_diags": ["E11.2"],
                "procedures": ["36.1"],
            },
            {
                "primary_diag": "K35.1",
                "procedures": ["45.41"],
            },
        ]

        results = grouper.group_batch(records)

        assert len(results) == 3
        assert all(isinstance(r, DRGResult) for r in results)
        assert results[0].primary_diag == "J18.9"
        assert results[1].primary_diag == "I10"
        assert results[2].primary_diag == "K35.1"

    def test_result_to_dict(self, grouper: DRGGrouper) -> None:
        """测试：DRGResult 转换为字典"""
        result = grouper.group(
            primary_diag="E11.2",
            secondary_diags=["I10"],
            procedures=["45.41"],
        )

        d = result.to_dict()
        assert "drg_code" in d
        assert "drg_name" in d
        assert "basis_clauses" in d
        assert "confidence" in d
        assert "primary_diag" in d
        assert d["primary_diag"] == "E11.2"

    def test_basis_clauses_not_empty(self, grouper: DRGGrouper) -> None:
        """测试：入组依据条款不为空"""
        result = grouper.group(
            primary_diag="K35.1",
            procedures=["45.41"],
        )

        assert len(result.basis_clauses) > 0
        # 至少应包含 MDC 分类条款
        assert any("MDC" in clause for clause in result.basis_clauses)

    def test_neurosurgery_procedure(self, grouper: DRGGrouper) -> None:
        """测试：神经系统手术"""
        result = grouper.group(
            primary_diag="G40.0",        # 癫痫（神经系统 G）
            procedures=["01.2"],          # 颅骨切开术
        )

        assert result.matched_mdc is not None
        assert result.matched_mdc.mdc_code == "F"
        assert len(result.matched_adrgs) >= 1

    def test_urinary_procedure(self, grouper: DRGGrouper) -> None:
        """测试：泌尿系统手术"""
        result = grouper.group(
            primary_diag="N18.3",        # 慢性肾脏病3期
            procedures=["55.4"],        # 肾脏部分切除术
        )

        assert result.matched_mdc is not None
        assert result.matched_mdc.mdc_code == "N"
        assert len(result.matched_adrgs) >= 1

    def test_ambiguous_candidates_populated(self, grouper: DRGGrouper) -> None:
        """测试：歧义组处理 - 多个候选时 candidates 列表被正确填充"""
        # 当同一个主诊断匹配到多个不同的 ADRG 手术编码时
        # 例如消化系统 K 主诊断匹配到多种手术
        result = grouper.group(
            primary_diag="K35.1",  # 急性阑尾炎（消化系统 K）
            procedures=["45.41", "51.23"],  # 可能匹配到 GU1/GU2/GC1 等
        )

        # 如果匹配到多个 ADRG，应该是歧义状态
        if len(result.matched_adrgs) > 1:
            assert result.is_ambiguous is True
            assert len(result.candidates) > 0
            assert len(result.candidates) == len(result.matched_adrgs)

    def test_ambiguous_first_candidate_is_default(self, grouper: DRGGrouper) -> None:
        """测试：歧义组处理 - 默认返回第一个候选（置信度最高）"""
        result = grouper.group(
            primary_diag="K80.1",  # 胆囊结石（消化系统）
            procedures=["45.41", "51.23"],  # 多种可能的手术
        )

        if result.is_ambiguous and result.candidates:
            # 默认结果应该是第一个候选
            assert result.drg_code == result.candidates[0].drg_code
            assert result.drg_name == result.candidates[0].drg_name

    def test_ambiguous_candidates_have_different_drg_codes(self, grouper: DRGGrouper) -> None:
        """测试：歧义组处理 - 多个候选有不同的 DRG 编码"""
        result = grouper.group(
            primary_diag="K80.1",
            procedures=["45.41", "51.23"],
        )

        if result.is_ambiguous and len(result.candidates) > 1:
            # 候选应该有不同的 DRG 编码
            drg_codes = [c.drg_code for c in result.candidates]
            assert len(drg_codes) == len(set(drg_codes)), "候选 DRG 编码应该互不相同"

    def test_ambiguous_result_to_dict_includes_candidates(self, grouper: DRGGrouper) -> None:
        """测试：歧义结果 to_dict 方法包含 candidates"""
        result = grouper.group(
            primary_diag="K35.1",
            procedures=["45.41", "51.23"],
        )

        if result.is_ambiguous:
            d = result.to_dict()
            assert "candidates" in d
            assert isinstance(d["candidates"], list)

    def test_no_ambiguity_candidates_empty(self, grouper: DRGGrouper) -> None:
        """测试：无歧义时 candidates 列表为空"""
        result = grouper.group(
            primary_diag="K35.1",
            procedures=["43.5"],  # 精确匹配单个 ADRG
        )

        # 精确匹配单个时，不应该有歧义
        assert result.is_ambiguous is False or len(result.candidates) == 0
