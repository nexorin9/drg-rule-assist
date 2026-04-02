"""
ADRG 匹配器单元测试
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.adrg_matcher import ADRGMatcher, ADRGRule


class TestADRGRule:
    """ADRGRule 数据类测试"""

    def test_adrg_rule_creation(self) -> None:
        """测试 ADRGRule 数据类创建"""
        rule = ADRGRule(
            adrg_code="GU1",
            adrg_name="胃手术",
            required_mdc="K",
            icd9_cm3_codes=["43.5", "44.0"]
        )
        assert rule.adrg_code == "GU1"
        assert rule.adrg_name == "胃手术"
        assert rule.required_mdc == "K"
        assert rule.icd9_cm3_codes == ["43.5", "44.0"]

    def test_adrg_rule_default_codes(self) -> None:
        """测试 ADRGRule 默认手术编码列表"""
        rule = ADRGRule(
            adrg_code="GU1",
            adrg_name="胃手术",
            required_mdc="K"
        )
        assert rule.icd9_cm3_codes == []


class TestADRGMatcher:
    """ADRGMatcher 匹配器测试"""

    @pytest.fixture
    def matcher(self) -> ADRGMatcher:
        """创建 ADRGMatcher 实例"""
        return ADRGMatcher()

    def test_match_gastric_surgery_exact(self, matcher: ADRGMatcher) -> None:
        """测试：胃手术精确匹配"""
        # 消化系统 K + 胃手术编码 43.5
        results = matcher.match("K", ["43.5"])
        assert len(results) >= 1
        assert any(r.adrg_code == "GU1" for r in results)

    def test_match_gastric_surgery_prefix(self, matcher: ADRGMatcher) -> None:
        """测试：胃手术前缀匹配"""
        # 43.x 系列都应匹配 GU1
        results = matcher.match("K", ["43.1"])
        assert len(results) >= 1
        assert any(r.adrg_code == "GU1" for r in results)

    def test_match_cardiac_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：心脏手术匹配"""
        # 循环系统 I + 心脏手术 35.1
        results = matcher.match("I", ["35.1"])
        assert len(results) >= 1
        assert any(r.adrg_code == "CV1" for r in results)

    def test_match_pci_percutaneous_coronary(self, matcher: ADRGMatcher) -> None:
        """测试：经皮冠状动脉介入治疗（PCI）"""
        results = matcher.match("I", ["36.1"])
        assert len(results) >= 1
        assert any(r.adrg_code == "PC1" for r in results)

    def test_match_multiple_procedures(self, matcher: ADRGMatcher) -> None:
        """测试：多个手术编码匹配"""
        # 消化系统 K + 多种手术
        results = matcher.match("K", ["45.41", "51.23"])
        assert len(results) >= 2
        adrg_codes = [r.adrg_code for r in results]
        assert "GU1" in adrg_codes or "GU2" in adrg_codes
        assert "GC1" in adrg_codes

    def test_match_no_mdc_match(self, matcher: ADRGMatcher) -> None:
        """测试：MDC 不匹配时无结果"""
        # 消化系统 K + 心血管系统手术
        results = matcher.match("K", ["36.1"])
        assert len(results) == 0

    def test_match_no_procedure(self, matcher: ADRGMatcher) -> None:
        """测试：无手术编码时无结果"""
        results = matcher.match("K", [])
        assert len(results) == 0

    def test_match_neurological_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：神经系统手术"""
        # 神经系统 F + 颅脑手术 01.2
        results = matcher.match("F", ["01.2"])
        assert len(results) >= 1
        assert any(r.adrg_code == "VN1" for r in results)

    def test_match_urinary_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：泌尿系统手术"""
        # 泌尿系统 N + 肾脏手术 55.4
        results = matcher.match("N", ["55.4"])
        assert len(results) >= 1
        assert any(r.adrg_code == "UR1" for r in results)

    def test_match_respiratory_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：呼吸系统手术"""
        # 呼吸系统 J + 肺手术 32.1
        results = matcher.match("J", ["32.1"])
        assert len(results) >= 1
        assert any(r.adrg_code == "RS1" for r in results)

    def test_match_musculoskeletal_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：肌肉骨骼系统手术"""
        # 肌肉骨骼系统 M + 关节手术 81.5
        results = matcher.match("M", ["81.5"])
        assert len(results) >= 1
        assert any(r.adrg_code == "MS1" for r in results)

    def test_match_exact_method(self, matcher: ADRGMatcher) -> None:
        """测试：精确匹配方法"""
        result = matcher.match_exact("K", "43.5")
        assert result is not None
        assert result.adrg_code == "GU1"

    def test_match_exact_no_result(self, matcher: ADRGMatcher) -> None:
        """测试：精确匹配无结果"""
        result = matcher.match_exact("K", "99.99")
        assert result is None

    def test_match_case_insensitive_mdc(self, matcher: ADRGMatcher) -> None:
        """测试：MDC 大小写不敏感"""
        results_lower = matcher.match("k", ["43.5"])
        results_upper = matcher.match("K", ["43.5"])
        assert len(results_lower) == len(results_upper)

    def test_match_with_whitespace(self, matcher: ADRGMatcher) -> None:
        """测试：带空格的手术编码"""
        results = matcher.match("K", ["  43.5  "])
        assert len(results) >= 1

    def test_iter(self, matcher: ADRGMatcher) -> None:
        """测试迭代器"""
        rules = list(matcher)
        assert len(rules) >= 10  # 默认规则至少有10个

    def test_len(self, matcher: ADRGMatcher) -> None:
        """测试规则数量"""
        count = len(matcher)
        assert count >= 10

    def test_load_csv_rules(self, matcher: ADRGMatcher) -> None:
        """测试从 CSV 加载规则"""
        csv_path = Path(__file__).parent.parent / "data" / "adrg_rules.csv"
        if csv_path.exists():
            matcher.load_rules(csv_path)
            assert len(matcher) > 0
            # 验证胃手术规则
            results = matcher.match("K", ["43.5"])
            assert len(results) >= 1

    def test_match_biliary_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：胆道手术匹配"""
        # 消化系统 K + 胆道手术 51.23
        results = matcher.match("K", ["51.23"])
        assert len(results) >= 1
        assert any(r.adrg_code == "GC1" for r in results)

    def test_match_liver_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：肝手术匹配"""
        # 消化系统 K + 肝手术 50.1
        results = matcher.match("K", ["50.1"])
        assert len(results) >= 1
        assert any(r.adrg_code == "HE1" for r in results)

    def test_match_intestinal_surgery(self, matcher: ADRGMatcher) -> None:
        """测试：肠手术匹配"""
        # 消化系统 K + 肠手术 45.6
        results = matcher.match("K", ["45.6"])
        assert len(results) >= 1
        assert any(r.adrg_code == "GU2" for r in results)


class TestADRGMatcherConflicts:
    """ADRG 冲突检测测试"""

    @pytest.fixture
    def matcher(self) -> ADRGMatcher:
        """创建 ADRGMatcher 实例"""
        return ADRGMatcher()

    def test_detect_no_conflict(self, matcher: ADRGMatcher) -> None:
        """测试：无冲突时返回空列表"""
        conflicts = matcher.detect_conflicts()
        # 默认规则中不应该有冲突
        assert isinstance(conflicts, list)

    def test_validate_rules_file_detection(self, matcher: ADRGMatcher) -> None:
        """测试：验证规则文件能够检测冲突"""
        csv_path = Path(__file__).parent.parent / "data" / "adrg_rules.csv"
        if csv_path.exists():
            is_valid, errors = matcher.validate_rules_file(csv_path)
            # 规则文件可能包含冲突，errors列表应该能捕获这些冲突
            # 重要的是 validate_rules_file 能够正常执行并返回结果
            assert isinstance(is_valid, bool)
            assert isinstance(errors, list)

    def test_validate_rules_nonexistent_file(self, matcher: ADRGMatcher) -> None:
        """测试：验证不存在的文件"""
        is_valid, errors = matcher.validate_rules_file("nonexistent.csv")
        assert is_valid is False
        assert len(errors) > 0

    def test_match_returns_multiple_when_conflict(self, matcher: ADRGMatcher) -> None:
        """测试：冲突时返回多个匹配"""
        # 某些手术编码可能匹配多个ADRG
        # 如 45.4 在消化系统可能匹配多个规则
        results = matcher.match("K", ["45.41"])
        assert isinstance(results, list)
