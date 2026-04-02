"""
MDC（主要诊断大类）分类器模块

根据主诊断 ICD-10 编码前缀匹配 MDC 分类。
MDC 共分 A-N 共14个主要大类。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator


@dataclass
class MDCCategory:
    """MDC 分类数据类"""
    mdc_code: str           # MDC 编码，如 "E"
    mdc_name: str           # MDC 名称，如 "内分泌系统疾病"
    icd10_prefixes: list[str] = field(default_factory=list)  # 对应的 ICD-10 前缀列表


class MDCClassifier:
    """MDC 主诊分类器"""

    # 内置简化版 MDC 规则（当 CSV 文件不存在时使用）
    DEFAULT_RULES: list[MDCCategory] = [
        MDCCategory(
            mdc_code="A",
            mdc_name="传染病及寄生虫病全身性疾患",
            icd10_prefixes=["A", "B"]
        ),
        MDCCategory(
            mdc_code="B",
            mdc_name="肿瘤",
            icd10_prefixes=["C", "D00", "D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09"]
        ),
        MDCCategory(
            mdc_code="C",
            mdc_name="血液及造血器官疾病",
            icd10_prefixes=["D50", "D51", "D52", "D53", "D55", "D56", "D57", "D58", "D59", "D60", "D61", "D62", "D63", "D64", "D65", "D66", "D67", "D68", "D69", "D70", "D71", "D72", "D73", "D74", "D75", "D76", "D77", "D80", "D81", "D82", "D83", "D84", "D86", "D87", "D89"]
        ),
        MDCCategory(
            mdc_code="D",
            mdc_name="内分泌、营养及代谢疾病",
            icd10_prefixes=["E"]
        ),
        MDCCategory(
            mdc_code="E",
            mdc_name="精神障碍",
            icd10_prefixes=["F"]
        ),
        MDCCategory(
            mdc_code="F",
            mdc_name="神经系统疾病",
            icd10_prefixes=["G"]
        ),
        MDCCategory(
            mdc_code="G",
            mdc_name="眼及附器疾病",
            icd10_prefixes=["H00", "H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08", "H10", "H11", "H13", "H15", "H16", "H17", "H18", "H19", "H20", "H21", "H22", "H25", "H26", "H27", "H28", "H30", "H31", "H32", "H33", "H34", "H35", "H36", "H40", "H42", "H43", "H44", "H45", "H46", "H47", "H48", "H49", "H50", "H51", "H52", "H53", "H54", "H55", "H56", "H57", "H58", "H59"]
        ),
        MDCCategory(
            mdc_code="H",
            mdc_name="耳及乳突疾病",
            icd10_prefixes=["H60", "H61", "H62", "H63", "H64", "H65", "H66", "H67", "H68", "H69", "H70", "H71", "H72", "H73", "H74", "H75", "H80", "H81", "H82", "H83", "H84", "H85", "H86"]
        ),
        MDCCategory(
            mdc_code="I",
            mdc_name="循环系统疾病",
            icd10_prefixes=["I"]
        ),
        MDCCategory(
            mdc_code="J",
            mdc_name="呼吸系统疾病",
            icd10_prefixes=["J"]
        ),
        MDCCategory(
            mdc_code="K",
            mdc_name="消化系统疾病",
            icd10_prefixes=["K"]
        ),
        MDCCategory(
            mdc_code="L",
            mdc_name="皮肤、皮下组织及乳腺疾病",
            icd10_prefixes=["L"]
        ),
        MDCCategory(
            mdc_code="M",
            mdc_name="肌肉骨骼系统及结缔组织疾病",
            icd10_prefixes=["M"]
        ),
        MDCCategory(
            mdc_code="N",
            mdc_name="泌尿生殖系统疾病",
            icd10_prefixes=["N"]
        ),
        MDCCategory(
            mdc_code="O",
            mdc_name="妊娠、分娩及产褥期",
            icd10_prefixes=["O"]
        ),
        MDCCategory(
            mdc_code="P",
            mdc_name="围产期疾病",
            icd10_prefixes=["P"]
        ),
        MDCCategory(
            mdc_code="Q",
            mdc_name="先天性畸形、变形及染色体异常",
            icd10_prefixes=["Q"]
        ),
        MDCCategory(
            mdc_code="R",
            mdc_name="症状、体征及临床与实验室异常所见",
            icd10_prefixes=["R"]
        ),
        MDCCategory(
            mdc_code="S",
            mdc_name="损伤、中毒及外因作用",
            icd10_prefixes=["S"]
        ),
        MDCCategory(
            mdc_code="T",
            mdc_name="外因作用导致的疾病",
            icd10_prefixes=["T"]
        ),
    ]

    def __init__(self) -> None:
        self._rules: list[MDCCategory] = []
        self._loaded: bool = False

    def load_rules(self, path: str | Path) -> None:
        """从 CSV 文件加载 MDC 规则"""
        self._rules.clear()
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                prefixes_str = row.get('icd10_prefixes', '').strip()
                prefixes = [p.strip() for p in prefixes_str.split(';') if p.strip()]
                mdc = MDCCategory(
                    mdc_code=row['mdc_code'].strip(),
                    mdc_name=row['mdc_name'].strip(),
                    icd10_prefixes=prefixes
                )
                self._rules.append(mdc)
        self._loaded = True

    def classify(self, icd10_code: str) -> MDCCategory | None:
        """根据 ICD-10 编码分类到 MDC

        Args:
            icd10_code: ICD-10 诊断编码，如 "E11.2"

        Returns:
            匹配的 MDCCategory，未匹配返回 None
        """
        if not self._loaded:
            self._rules = self.DEFAULT_RULES.copy()

        code = icd10_code.strip().upper()
        for mdc in self._rules:
            for prefix in mdc.icd10_prefixes:
                prefix_upper = prefix.strip().upper()
                # 处理带小数点的前缀（如 D00-D09）
                if '.' in prefix_upper:
                    if code.startswith(prefix_upper):
                        return mdc
                else:
                    # 普通前缀：比较第一个字符
                    if len(code) > 0 and code[0] == prefix_upper[0]:
                        # 进一步检查前缀长度
                        if len(prefix_upper) == 1:
                            return mdc
                        elif len(code) >= len(prefix_upper) and code[:len(prefix_upper)] == prefix_upper:
                            return mdc
        return None

    def __iter__(self) -> Iterator[MDCCategory]:
        """支持迭代遍历所有 MDC 分类"""
        if not self._loaded:
            return iter(self.DEFAULT_RULES)
        return iter(self._rules)

    def __len__(self) -> int:
        if not self._loaded:
            return len(self.DEFAULT_RULES)
        return len(self._rules)
