"""
规则扩展示例和验证功能测试
"""

import csv
from pathlib import Path

import pytest

from src.adrg_matcher import ADRGMatcher, ADRGRule


class TestADRGRuleTemplates:
    """测试ADRG规则模板"""

    def test_template_file_exists(self):
        """验证模板文件存在"""
        template_path = Path(__file__).parent.parent / "data" / "adrg_rules_template.csv"
        assert template_path.exists(), "ADRG规则模板文件不存在"

    def test_template_file_format(self):
        """验证模板文件格式正确"""
        template_path = Path(__file__).parent.parent / "data" / "adrg_rules_template.csv"
        with open(template_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) >= 3, "模板应包含至少3条示例数据"

        # 验证必需列
        required_cols = {'adrg_code', 'adrg_name', 'required_mdc', 'icd9_cm3_codes'}
        assert required_cols.issubset(rows[0].keys()), "模板缺少必需列"

        # 验证示例数据有合理的值
        for row in rows:
            assert row['adrg_code'], "ADRG编码不能为空"
            assert row['adrg_name'], "ADRG名称不能为空"
            assert row['required_mdc'], "MDC编码不能为空"
            assert row['icd9_cm3_codes'], "手术编码不能为空"

    def test_template_can_be_loaded(self):
        """验证模板可以被加载器正确加载"""
        template_path = Path(__file__).parent.parent / "data" / "adrg_rules_template.csv"
        matcher = ADRGMatcher()
        matcher.load_rules(template_path)

        assert len(matcher) >= 3, "应能加载模板中的所有规则"


class TestMDCRuleTemplates:
    """测试MDC规则模板"""

    def test_template_file_exists(self):
        """验证模板文件存在"""
        template_path = Path(__file__).parent.parent / "data" / "mdc_rules_template.csv"
        assert template_path.exists(), "MDC规则模板文件不存在"

    def test_template_file_format(self):
        """验证模板文件格式正确"""
        template_path = Path(__file__).parent.parent / "data" / "mdc_rules_template.csv"
        with open(template_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) >= 3, "模板应包含至少3条示例数据"

        # 验证必需列
        required_cols = {'mdc_code', 'mdc_name', 'icd10_prefixes'}
        assert required_cols.issubset(rows[0].keys()), "模板缺少必需列"

    def test_template_can_be_loaded(self):
        """验证MDC模板可以被正确加载"""
        from src.mdc_classifier import MDCClassifier

        template_path = Path(__file__).parent.parent / "data" / "mdc_rules_template.csv"
        classifier = MDCClassifier()
        classifier.load_rules(template_path)

        assert len(list(classifier._rules)) >= 3, "应能加载模板中的所有规则"


class TestRuleConflictDetection:
    """测试规则冲突检测"""

    def test_detect_no_conflict(self):
        """测试无冲突情况"""
        matcher = ADRGMatcher()
        # 创建无冲突的规则
        rules = [
            ADRGRule("RR1", "手术1", "K", ["45.1", "45.2"]),
            ADRGRule("RR2", "手术2", "K", ["45.3", "45.4"]),
        ]
        matcher._rules = rules
        matcher._loaded = True

        conflicts = matcher.detect_conflicts()
        assert len(conflicts) == 0, "无冲突时应返回空列表"

    def test_detect_conflict_same_code_multiple_adrg(self):
        """测试检测同一手术编码匹配多个ADRG"""
        matcher = ADRGMatcher()
        # 创建有冲突的规则：45.1 同时匹配 RR1 和 RR2
        rules = [
            ADRGRule("RR1", "手术1", "K", ["45.1", "45.2"]),
            ADRGRule("RR2", "手术2", "K", ["45.1", "45.3"]),
        ]
        matcher._rules = rules
        matcher._loaded = True

        conflicts = matcher.detect_conflicts()
        assert len(conflicts) == 1, "应检测到1个冲突"
        assert conflicts[0]["icd9_code"] == "45.1"
        assert len(conflicts[0]["matched_adrgs"]) == 2

    def test_validate_valid_rules_file(self):
        """测试验证有效的规则文件"""
        template_path = Path(__file__).parent.parent / "data" / "adrg_rules_template.csv"
        matcher = ADRGMatcher()
        is_valid, errors = matcher.validate_rules_file(template_path)

        assert is_valid, f"模板文件应验证通过: {errors}"
        assert len(errors) == 0, "模板文件不应有错误"

    def test_validate_nonexistent_file(self):
        """测试验证不存在的文件"""
        matcher = ADRGMatcher()
        is_valid, errors = matcher.validate_rules_file("/nonexistent/path.csv")

        assert not is_valid, "不存在的文件应验证失败"
        assert len(errors) > 0, "应返回错误信息"


class TestRuleConflictWarning:
    """测试冲突警告功能"""

    def test_match_returns_multiple_when_conflict(self):
        """测试冲突时返回多个匹配"""
        matcher = ADRGMatcher()
        # 冲突规则
        rules = [
            ADRGRule("RR1", "手术1", "K", ["45.1"]),
            ADRGRule("RR2", "手术2", "K", ["45.1"]),
        ]
        matcher._rules = rules
        matcher._loaded = True

        matches = matcher.match("K", ["45.1"])
        assert len(matches) == 2, "冲突时应返回多个匹配"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
