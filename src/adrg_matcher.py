"""
ADRG（核心DRG）匹配器模块

根据手术编码和MDC分类匹配对应ADRG。
ADRG是DRG分组的核心中间层，介于MDC和DRG之间。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator


@dataclass
class ADRGRule:
    """ADRG 规则数据类"""
    adrg_code: str           # ADRG 编码，如 "GU1"
    adrg_name: str           # ADRG 名称，如 "胃镜手术"
    required_mdc: str        # 要求的 MDC 分类，如 "K"
    # 支持的 ICD-9-CM-3 手术编码列表（精确或前缀）
    icd9_cm3_codes: list[str] = field(default_factory=list)


class ADRGMatcher:
    """ADRG 手术匹配器"""

    # 内置简化版 ADRG 规则（当 CSV 文件不存在时使用）
    DEFAULT_RULES: list[ADRGRule] = [
        ADRGRule(
            adrg_code="GU1",
            adrg_name="胃手术",
            required_mdc="K",
            icd9_cm3_codes=["42", "43", "44", "45.1", "45.2", "45.3", "45.4"]
        ),
        ADRGRule(
            adrg_code="GU2",
            adrg_name="肠手术",
            required_mdc="K",
            icd9_cm3_codes=["45.6", "45.7", "45.8", "48"]
        ),
        ADRGRule(
            adrg_code="GC1",
            adrg_name="胆道手术",
            required_mdc="K",
            icd9_cm3_codes=["51"]
        ),
        ADRGRule(
            adrg_code="HE1",
            adrg_name="肝手术",
            required_mdc="K",
            icd9_cm3_codes=["50"]
        ),
        ADRGRule(
            adrg_code="CV1",
            adrg_name="心脏直视手术",
            required_mdc="I",
            icd9_cm3_codes=["35", "36"]
        ),
        ADRGRule(
            adrg_code="PC1",
            adrg_name="经皮冠状动脉介入治疗",
            required_mdc="I",
            icd9_cm3_codes=["36.0", "36.1", "36.2", "36.3"]
        ),
        ADRGRule(
            adrg_code="VN1",
            adrg_name="神经系统手术",
            required_mdc="F",
            icd9_cm3_codes=["01", "02", "03"]
        ),
        ADRGRule(
            adrg_code="UR1",
            adrg_name="泌尿系统手术",
            required_mdc="N",
            icd9_cm3_codes=["55", "56", "57", "58"]
        ),
        ADRGRule(
            adrg_code="MS1",
            adrg_name="肌肉骨骼系统手术",
            required_mdc="M",
            icd9_cm3_codes=["78", "79", "80", "81", "82", "83", "84"]
        ),
        ADRGRule(
            adrg_code="RS1",
            adrg_name="呼吸系统手术",
            required_mdc="J",
            icd9_cm3_codes=["30", "31", "32", "33", "34"]
        ),
        ADRGRule(
            adrg_code="FN1",
            adrg_name="女性生殖系统手术",
            required_mdc="N",
            icd9_cm3_codes=["65", "66", "67", "68", "69"]
        ),
        ADRGRule(
            adrg_code="SK1",
            adrg_name="皮肤手术",
            required_mdc="L",
            icd9_cm3_codes=["86"]
        ),
    ]

    def __init__(self) -> None:
        self._rules: list[ADRGRule] = []
        self._loaded: bool = False

    def load_rules(self, path: str | Path) -> None:
        """从 CSV 文件加载 ADRG 规则"""
        self._rules.clear()
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                codes_str = row.get('icd9_cm3_codes', '').strip()
                codes = [c.strip() for c in codes_str.split(';') if c.strip()]
                rule = ADRGRule(
                    adrg_code=row['adrg_code'].strip(),
                    adrg_name=row['adrg_name'].strip(),
                    required_mdc=row['required_mdc'].strip().upper(),
                    icd9_cm3_codes=codes
                )
                self._rules.append(rule)
        self._loaded = True

    def _match_code(self, icd9_code: str, rule_codes: list[str]) -> bool:
        """判断手术编码是否匹配规则中的编码列表

        支持精确匹配和前缀匹配（手术编码前4位）。
        """
        code = icd9_code.strip()
        for rule_code in rule_codes:
            rule_code = rule_code.strip()
            # 精确匹配
            if code == rule_code:
                return True
            # 前缀匹配（规则编码为前缀）
            if code.startswith(rule_code) or rule_code.startswith(code.split('.')[0]):
                return True
            # 检查前4位前缀
            code_prefix = code.split('.')[0]
            rule_prefix = rule_code.split('.')[0]
            if len(code_prefix) >= 2 and len(rule_prefix) >= 2:
                if code_prefix[:4].startswith(rule_prefix[:4]) or rule_prefix[:4].startswith(code_prefix[:4]):
                    return True
        return False

    def match(self, mdc_code: str, icd9_codes: list[str]) -> list[ADRGRule]:
        """根据 MDC 分类和手术编码列表匹配 ADRG

        Args:
            mdc_code: MDC 分类编码，如 "K"
            icd9_codes: ICD-9-CM-3 手术编码列表，如 ["31.1", "45.41"]

        Returns:
            匹配的 ADRGRule 列表（可能多个）
        """
        if not self._loaded:
            self._rules = self.DEFAULT_RULES.copy()

        mdc = mdc_code.strip().upper()
        matched: list[ADRGRule] = []

        for rule in self._rules:
            if rule.required_mdc != mdc:
                continue
            for icd_code in icd9_codes:
                if self._match_code(icd_code, rule.icd9_cm3_codes):
                    if rule not in matched:
                        matched.append(rule)
                    break  # 一个规则匹配到一个手术编码即可

        return matched

    def match_exact(self, mdc_code: str, icd9_code: str) -> ADRGRule | None:
        """精确匹配单个手术编码到 ADRG"""
        results = self.match(mdc_code, [icd9_code])
        return results[0] if results else None

    def __iter__(self) -> Iterator[ADRGRule]:
        """支持迭代遍历所有 ADRG 规则"""
        if not self._loaded:
            return iter(self.DEFAULT_RULES)
        return iter(self._rules)

    def __len__(self) -> int:
        if not self._loaded:
            return len(self.DEFAULT_RULES)
        return len(self._rules)

    def detect_conflicts(self) -> list[dict]:
        """检测规则文件中的冲突

        当同一手术编码匹配多个ADRG时，标记为冲突。

        Returns:
            冲突列表，每项包含:
            - icd9_code: 冲突的手术编码
            - matched_adrgs: 匹配到的ADRG列表
            - conflict_type: "duplicate" 表示重复匹配
        """
        if not self._loaded:
            self._rules = self.DEFAULT_RULES.copy()

        conflicts: list[dict] = []
        code_to_adrgs: dict[str, list[ADRGRule]] = {}

        # 遍历所有规则，建立 手术编码 -> 匹配ADRG 的映射
        for rule in self._rules:
            for icd_code in rule.icd9_cm3_codes:
                if icd_code not in code_to_adrgs:
                    code_to_adrgs[icd_code] = []
                code_to_adrgs[icd_code].append(rule)

        # 找出冲突（一个手术编码匹配多个ADRG）
        for icd_code, adrgs in code_to_adrgs.items():
            if len(adrgs) > 1:
                # 检查是否真的存在冲突（不同ADRG）
                unique_adrgs = list({a.adrg_code: a for a in adrgs}.values())
                if len(unique_adrgs) > 1:
                    conflicts.append({
                        "icd9_code": icd_code,
                        "matched_adrgs": [
                            {"code": a.adrg_code, "name": a.adrg_name}
                            for a in unique_adrgs
                        ],
                        "conflict_type": "duplicate_match"
                    })

        return conflicts

    def validate_rules_file(self, path: str | Path) -> tuple[bool, list[str]]:
        """验证规则文件的完整性和格式

        Args:
            path: 规则CSV文件路径

        Returns:
            (is_valid, error_messages) 元组
        """
        errors: list[str] = []
        path_obj = Path(path)

        if not path_obj.exists():
            return False, [f"文件不存在: {path}"]

        try:
            rules = list(self._load_rules_from_file(path_obj))
        except Exception as e:
            return False, [f"文件格式错误: {str(e)}"]

        if not rules:
            errors.append("规则文件为空")
            return False, errors

        # 检查必需列（adrg_code, adrg_name, required_mdc, icd9_cm3_codes）
        # 这里假设CSV格式正确，通过 DictReader 验证

        # 检查是否有冲突
        old_rules = self._rules.copy()
        old_loaded = self._loaded
        self._rules = rules
        self._loaded = True
        conflicts = self.detect_conflicts()
        self._rules = old_rules
        self._loaded = old_loaded

        if conflicts:
            for c in conflicts:
                adrg_names = ", ".join(a["code"] for a in c["matched_adrgs"])
                errors.append(
                    f"手术编码 {c['icd9_code']} 匹配多个ADRG: {adrg_names}"
                )

        # 检查是否有重复的ADRG编码
        adrg_codes = [r.adrg_code for r in rules]
        duplicate_codes = [code for code in adrg_codes if adrg_codes.count(code) > 1]
        if duplicate_codes:
            errors.append(f"存在重复的ADRG编码: {set(duplicate_codes)}")

        return len(errors) == 0, errors

    def _load_rules_from_file(self, path: Path) -> list[ADRGRule]:
        """从文件加载规则（不修改实例状态）"""
        rules: list[ADRGRule] = []
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                codes_str = row.get('icd9_cm3_codes', '').strip()
                codes = [c.strip() for c in codes_str.split(';') if c.strip()]
                rule = ADRGRule(
                    adrg_code=row['adrg_code'].strip(),
                    adrg_name=row['adrg_name'].strip(),
                    required_mdc=row['required_mdc'].strip().upper(),
                    icd9_cm3_codes=codes
                )
                rules.append(rule)
        return rules
