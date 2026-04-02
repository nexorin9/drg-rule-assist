"""
DRG 核心分组引擎模块

整合 MDC 分类器 + ADRG 匹配器，实现完整 DRG 分组流水线：
输入诊断 + 手术编码 → 输出 DRG 组别 + 依据。
人为最终确认，降低纯 LLM 幻觉风险。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .mdc_classifier import MDCClassifier, MDCCategory
from .adrg_matcher import ADRGMatcher, ADRGRule


class ConfidenceLevel:
    """置信度等级常量"""
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"


@dataclass
class DRGResult:
    """DRG 分组结果数据类"""
    drg_code: str                    # DRG 编码，如 "KR1"
    drg_name: str                    # DRG 名称，如 "胃手术"
    basis_clauses: list[str]         # 入组依据条款列表
    confidence: str                  # 置信度：高/中/低
    matched_mdc: MDCCategory | None  # 匹配的 MDC 分类
    matched_adrgs: list[ADRGRule]    # 匹配的 ADRG 规则列表
    primary_diag: str = ""           # 主诊断编码
    secondary_diags: list[str] = field(default_factory=list)  # 次诊断编码列表
    procedures: list[str] = field(default_factory=list)       # 手术编码列表
    is_ambiguous: bool = False       # 是否存在歧义（多个候选）
    candidates: list[DRGResult] = field(default_factory=list)  # 歧义时的候选列表

    def to_dict(self) -> dict:
        """转换为字典（用于 JSON 导出）"""
        return {
            "drg_code": self.drg_code,
            "drg_name": self.drg_name,
            "basis_clauses": self.basis_clauses,
            "confidence": self.confidence,
            "matched_mdc": {
                "mdc_code": self.matched_mdc.mdc_code,
                "mdc_name": self.matched_mdc.mdc_name,
            } if self.matched_mdc else None,
            "matched_adrgs": [
                {
                    "adrg_code": r.adrg_code,
                    "adrg_name": r.adrg_name,
                    "required_mdc": r.required_mdc,
                }
                for r in self.matched_adrgs
            ],
            "primary_diag": self.primary_diag,
            "secondary_diags": self.secondary_diags,
            "procedures": self.procedures,
            "is_ambiguous": self.is_ambiguous,
            "candidates": [c.to_dict() for c in self.candidates] if self.candidates else [],
        }


class MDCClassifierProtocol(Protocol):
    """MDC 分类器协议（用于类型注解）"""

    def classify(self, icd10_code: str) -> MDCCategory | None:
        """根据 ICD-10 编码分类到 MDC"""
        ...


class ADRGMatcherProtocol(Protocol):
    """ADRG 匹配器协议（用于类型注解）"""

    def match(self, mdc_code: str, icd9_codes: list[str]) -> list[ADRGRule]:
        """根据 MDC 分类和手术编码列表匹配 ADRG"""
        ...


class DRGGrouper:
    """DRG 核心分组引擎

    整合 MDC 分类 + ADRG 匹配，实现 DRG 分组。
    """

    # ADRG → DRG 的简化映射表（MDC + ADRG → DRG 编码/名称）
    # 实际 DRG 分组规则由国家医保局发布，这里使用简化映射演示
    _ADRG_TO_DRG_MAP: dict[tuple[str, str], tuple[str, str]] = {
        # 消化系统 (K)
        ("K", "GU1"): ("KR1", "胃切除术"),
        ("K", "GU2"): ("KR2", "肠切除术"),
        ("K", "GC1"): ("KR3", "胆道手术"),
        ("K", "HE1"): ("KR4", "肝叶切除术"),
        # 心血管系统 (I)
        ("I", "CV1"): ("IR1", "心脏直视手术"),
        ("I", "PC1"): ("IR2", "经皮冠状动脉介入治疗"),
        # 神经系统 (F)
        ("F", "VN1"): ("FR1", "颅脑手术"),
        ("F", "VB1"): ("FR2", "脑血管介入手术"),
        # 泌尿生殖系统 (N)
        ("N", "UR1"): ("NR1", "肾脏手术"),
        ("N", "UR2"): ("NR2", "男性生殖系统手术"),
        ("N", "FN1"): ("NR3", "女性生殖系统手术"),
        # 肌肉骨骼系统 (M)
        ("M", "MS1"): ("MR1", "肌肉骨骼系统手术"),
        ("M", "MS2"): ("MR2", "脊柱手术"),
        # 呼吸系统 (J)
        ("J", "RS1"): ("JR1", "肺切除术"),
        ("J", "RS2"): ("JR2", "胸腔手术"),
        # 皮肤系统 (L)
        ("L", "SK1"): ("LR1", "皮肤手术"),
        ("L", "SK2"): ("LR2", "皮瓣移植术"),
    }

    # 无手术操作时的默认 DRG（按 MDC 分类）
    _DEFAULT_DRG_BY_MDC: dict[str, tuple[str, str]] = {
        "A": ("AA1", "传染病及寄生虫病"),
        "B": ("BB1", "肿瘤（保守治疗）"),
        "D": ("DB1", "内分泌疾病（保守治疗）"),
        "E": ("EB1", "精神障碍"),
        "F": ("FB1", "神经系统疾病（保守治疗）"),
        "G": ("GB1", "眼及附器疾病"),
        "H": ("HB1", "耳及乳突疾病"),
        "I": ("IB1", "循环系统疾病（保守治疗）"),
        "J": ("JB1", "呼吸系统疾病（保守治疗）"),
        "K": ("KB1", "消化系统疾病（保守治疗）"),
        "L": ("LB1", "皮肤疾病"),
        "M": ("MB1", "肌肉骨骼疾病（保守治疗）"),
        "N": ("NB1", "泌尿生殖系统疾病（保守治疗）"),
        "O": ("OB1", "妊娠分娩"),
        "P": ("PB1", "围产期疾病"),
        "Q": ("QB1", "先天性畸形"),
        "R": ("RB1", "症状体征"),
        "S": ("SB1", "损伤（保守治疗）"),
        "T": ("TB1", "中毒（保守治疗）"),
    }

    def __init__(
        self,
        mdc_classifier: MDCClassifierProtocol | None = None,
        adrg_matcher: ADRGMatcherProtocol | None = None,
    ) -> None:
        """初始化 DRG 分组器

        Args:
            mdc_classifier: MDC 分类器实例
            adrg_matcher: ADRG 匹配器实例
        """
        self._mdc_classifier = mdc_classifier or MDCClassifier()
        self._adrg_matcher = adrg_matcher or ADRGMatcher()

    def group(
        self,
        primary_diag: str,
        secondary_diags: list[str] | None = None,
        procedures: list[str] | None = None,
    ) -> DRGResult:
        """执行 DRG 分组

        分组流水线：
        1. 主诊断 → MDC 分类
        2. 手术/操作 → ADRG 匹配
        3. MDC + ADRG → DRG 确定

        Args:
            primary_diag: 主诊断 ICD-10 编码，如 "K35.1"
            secondary_diags: 次诊断 ICD-10 编码列表
            procedures: 手术/操作 ICD-9-CM-3 编码列表，如 ["45.41", "51.23"]

        Returns:
            DRGResult 分组结果（含依据条款和置信度）
        """
        if secondary_diags is None:
            secondary_diags = []
        if procedures is None:
            procedures = []

        basis_clauses: list[str] = []
        drg_code = ""
        drg_name = ""
        confidence = ConfidenceLevel.LOW
        is_ambiguous = False

        # Step 1: 主诊断 → MDC 分类
        matched_mdc = self._mdc_classifier.classify(primary_diag)

        if matched_mdc:
            basis_clauses.append(
                f"【MDC分类】主诊断 {primary_diag} → {matched_mdc.mdc_code}（{matched_mdc.mdc_name}）"
            )
        else:
            # 无法分类到任何 MDC
            basis_clauses.append(
                f"【MDC分类】主诊断 {primary_diag} → 未匹配到任何 MDC 分类，请人工确认"
            )
            return DRGResult(
                drg_code="0000",
                drg_name="未分类",
                basis_clauses=basis_clauses,
                confidence=ConfidenceLevel.LOW,
                matched_mdc=None,
                matched_adrgs=[],
                primary_diag=primary_diag,
                secondary_diags=secondary_diags,
                procedures=procedures,
                is_ambiguous=False,
            )

        mdc_code = matched_mdc.mdc_code

        # Step 2: 手术/操作 → ADRG 匹配
        matched_adrgs: list[ADRGRule] = []
        if procedures:
            matched_adrgs = self._adrg_matcher.match(mdc_code, procedures)
            if matched_adrgs:
                adrg_names = ", ".join([f"{r.adrg_code}({r.adrg_name})" for r in matched_adrgs])
                proc_list = ", ".join(procedures)
                basis_clauses.append(
                    f"【ADRG匹配】手术编码 [{proc_list}] → 匹配到 {len(matched_adrgs)} 条 ADRG：{adrg_names}"
                )
            else:
                basis_clauses.append(
                    f"【ADRG匹配】手术编码 [{', '.join(procedures)}] 在 MDC {mdc_code} 下未匹配到任何 ADRG"
                )
        else:
            basis_clauses.append("【ADRG匹配】无手术操作编码，跳过 ADRG 匹配")

        # Step 3: MDC + ADRG → DRG 确定
        candidate_results: list[DRGResult] = []  # 初始化候选列表
        if matched_adrgs:
            # 3a. 有匹配的 ADRG
            for adrg in matched_adrgs:
                key = (mdc_code, adrg.adrg_code)
                if key in self._ADRG_TO_DRG_MAP:
                    code, name = self._ADRG_TO_DRG_MAP[key]
                else:
                    # 未在映射表中，生成默认 DRG 编码
                    code = f"{mdc_code}{adrg.adrg_code[:1]}X"
                    name = f"{adrg.adrg_name}"

                # 为每个候选创建单独的 DRGResult
                candidate_basis = list(basis_clauses)  # 复制当前依据条款
                candidate_basis.append(
                    f"【DRG确定】候选 {len(candidate_results) + 1}：MDC {mdc_code} + ADRG {adrg.adrg_code} → {code}（{name}）"
                )
                candidate_result = DRGResult(
                    drg_code=code,
                    drg_name=name,
                    basis_clauses=candidate_basis,
                    confidence=ConfidenceLevel.HIGH,  # 单个匹配为高置信
                    matched_mdc=matched_mdc,
                    matched_adrgs=[adrg],
                    primary_diag=primary_diag,
                    secondary_diags=secondary_diags,
                    procedures=procedures,
                    is_ambiguous=False,
                    candidates=[],
                )
                candidate_results.append(candidate_result)

            if len(candidate_results) == 1:
                # 唯一匹配
                drg_code = candidate_results[0].drg_code
                drg_name = candidate_results[0].drg_name
                confidence = ConfidenceLevel.HIGH
                basis_clauses.append(
                    f"【DRG确定】唯一匹配：MDC {mdc_code} + ADRG {matched_adrgs[0].adrg_code} → {drg_code}（{drg_name}）"
                )
            else:
                # 多个匹配（歧义）
                is_ambiguous = True
                # 返回置信度最高的（列表第一个）
                drg_code = candidate_results[0].drg_code
                drg_name = candidate_results[0].drg_name
                confidence = ConfidenceLevel.MEDIUM
                basis_clauses.append(
                    f"【DRG确定】存在 {len(candidate_results)} 个候选 DRG（建议人工确认）："
                )
                for i, cr in enumerate(candidate_results):
                    basis_clauses.append(f"  候选 {i + 1}: {cr.drg_code}（{cr.drg_name}）")
                basis_clauses.append(f"  默认返回置信度最高的：{drg_code}（{drg_name}）")
        else:
            # 3b. 无手术操作或无 ADRG 匹配，使用默认 DRG
            key = mdc_code
            if key in self._DEFAULT_DRG_BY_MDC:
                drg_code, drg_name = self._DEFAULT_DRG_BY_MDC[key]
                confidence = ConfidenceLevel.MEDIUM if matched_mdc else ConfidenceLevel.LOW
                basis_clauses.append(
                    f"【DRG确定】无匹配手术操作，使用 MDC {mdc_code} 默认 DRG：{drg_code}（{drg_name}）"
                )
            else:
                drg_code = f"{mdc_code}X00"
                drg_name = "未分类"
                confidence = ConfidenceLevel.LOW
                basis_clauses.append(
                    "【DRG确定】无法确定 DRG，请人工确认"
                )

        return DRGResult(
            drg_code=drg_code,
            drg_name=drg_name,
            basis_clauses=basis_clauses,
            confidence=confidence,
            matched_mdc=matched_mdc,
            matched_adrgs=matched_adrgs,
            primary_diag=primary_diag,
            secondary_diags=secondary_diags,
            procedures=procedures,
            is_ambiguous=is_ambiguous,
            candidates=candidate_results if is_ambiguous else [],
        )

    def group_batch(
        self,
        records: list[dict],
    ) -> list[DRGResult]:
        """批量分组

        Args:
            records: 病案记录列表，每条记录包含 primary_diag, secondary_diags, procedures

        Returns:
            分组结果列表
        """
        results: list[DRGResult] = []
        for record in records:
            result = self.group(
                primary_diag=record.get("primary_diag", ""),
                secondary_diags=record.get("secondary_diags", []),
                procedures=record.get("procedures", []),
            )
            results.append(result)
        return results
