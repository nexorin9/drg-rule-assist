"""
report_generator 模块单元测试

测试 HTML 报告生成器的各项功能。
"""

import pytest
from pathlib import Path

from src.report_generator import HTMLReportGenerator, ReportConfig
from src.drg_grouper import DRGResult, ConfidenceLevel, MDCCategory, ADRGRule
from src.icd_reference import ICDReferenceTable, ICD10Code
from src.icd9_cm3_reference import ICD9CM3ReferenceTable, ICD9CM3Code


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
    )


@pytest.fixture
def icd10_table(tmp_path):
    """带样本数据的 ICD-10 参照表"""
    csv_file = tmp_path / "icd10.csv"
    csv_file.write_text(
        "code,name,category\n"
        "K35.1,Acute appendicitis with perforation,Digestive\n"
        "K80.0,Gallstone,Digestive\n"
        "K81.0,Cholecystitis,Digestive\n"
        "Z99.8,Respirator dependence,Symptoms\n",
        encoding="utf-8"
    )
    table = ICDReferenceTable()
    table.load_csv(csv_file)
    return table


@pytest.fixture
def icd9_cm3_table(tmp_path):
    """带样本数据的 ICD-9-CM-3 参照表"""
    csv_file = tmp_path / "icd9.csv"
    csv_file.write_text(
        "code,name,category\n"
        "45.41,Colonic polypectomy,Digestive surgery\n"
        "45.43,Colonoscopy,Diagnostic exam\n",
        encoding="utf-8"
    )
    table = ICD9CM3ReferenceTable()
    table.load_csv(csv_file)
    return table


class TestReportConfig:
    """ReportConfig 测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = ReportConfig()
        assert config.title == "DRG 分组结果报告"
        assert config.include_icd_reference is True
        assert config.include_css is True

    def test_custom_config(self):
        """测试自定义配置"""
        config = ReportConfig(
            title="自定义报告",
            include_icd_reference=False,
            include_css=False,
        )
        assert config.title == "自定义报告"
        assert config.include_icd_reference is False
        assert config.include_css is False


class TestHTMLReportGenerator:
    """HTMLReportGenerator 测试"""

    def test_generate_basic_report(self, sample_drg_result, tmp_path):
        """测试生成基本 HTML 报告"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(sample_drg_result, output_file)

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "KR1" in content
        assert "胃切除术" in content
        assert "高置信" in content
        assert 'charset="UTF-8"' in content

    def test_generate_report_with_patient_id(self, sample_drg_result, tmp_path):
        """测试带患者ID的报告生成"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(sample_drg_result, output_file, patient_id="P12345")

        content = output_file.read_text(encoding="utf-8")
        assert "P12345" in content

    def test_generate_report_with_icd_reference(
        self, sample_drg_result, tmp_path, icd10_table, icd9_cm3_table
    ):
        """测试带 ICD 编码参照表的报告生成"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator(
            icd10_table=icd10_table,
            icd9_cm3_table=icd9_cm3_table,
        )
        generator.generate(sample_drg_result, output_file)

        content = output_file.read_text(encoding="utf-8")
        # 检查 ICD-10 编码是否被解析为名称
        assert "Acute appendicitis" in content
        # ICD-9-CM-3 编码应被解析为名称
        assert "Colonic polypectomy" in content

    def test_generate_low_confidence_report(self, low_confidence_result, tmp_path):
        """测试低置信度报告生成"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(low_confidence_result, output_file)

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "0000" in content
        assert "未分类" in content
        assert "低置信" in content

    def test_generate_ambiguous_report(self, ambiguous_result, tmp_path):
        """测试歧义报告生成"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(ambiguous_result, output_file)

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "歧义" in content
        assert "建议人工确认" in content

    def test_generate_report_without_css(self, sample_drg_result, tmp_path):
        """测试不带 CSS 的报告生成"""
        output_file = tmp_path / "report.html"
        config = ReportConfig(include_css=False)

        generator = HTMLReportGenerator()
        generator.generate(sample_drg_result, output_file, config=config)

        content = output_file.read_text(encoding="utf-8")
        # 报告仍应包含基本 HTML 结构
        assert "<html" in content
        assert "KR1" in content

    def test_generate_report_creates_parent_dirs(self, sample_drg_result, tmp_path):
        """测试报告生成时自动创建父目录"""
        output_file = tmp_path / "subdir" / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(sample_drg_result, output_file)

        assert output_file.exists()

    def test_batch_generate(self, sample_drg_result, tmp_path):
        """测试批量报告生成"""
        output_dir = tmp_path / "reports"
        results = [sample_drg_result, sample_drg_result]
        patient_ids = ["P001", "P002"]

        generator = HTMLReportGenerator()
        output_paths = generator.generate_batch(
            results, output_dir, patient_ids=patient_ids
        )

        assert len(output_paths) == 2
        assert all(Path(p).exists() for p in output_paths)
        assert "P001" in Path(output_paths[0]).read_text(encoding="utf-8")
        assert "P002" in Path(output_paths[1]).read_text(encoding="utf-8")

    def test_batch_generate_without_patient_ids(self, sample_drg_result, tmp_path):
        """测试不带患者ID的批量生成"""
        output_dir = tmp_path / "reports"
        results = [sample_drg_result]

        generator = HTMLReportGenerator()
        output_paths = generator.generate_batch(results, output_dir)

        assert len(output_paths) == 1
        assert Path(output_paths[0]).exists()

    def test_chinese_support(self, sample_drg_result, tmp_path):
        """测试中文支持"""
        output_file = tmp_path / "report.html"

        generator = HTMLReportGenerator()
        generator.generate(sample_drg_result, output_file)

        content = output_file.read_text(encoding="utf-8")
        # 验证中文字符正确渲染
        assert "胃切除术" in content
        assert "消化系统疾病" in content
        assert '<meta charset="UTF-8">' in content

    def test_drg_result_without_procedures(self, sample_mdc, tmp_path):
        """测试无手术操作的报告"""
        result = DRGResult(
            drg_code="KB1",
            drg_name="消化系统疾病（保守治疗）",
            basis_clauses=[
                "【MDC分类】主诊断 K35.1 → K（消化系统疾病）",
                "【ADRG匹配】无手术操作编码，跳过 ADRG 匹配",
                "【DRG确定】无匹配手术操作，使用 MDC K 默认 DRG：KB1（消化系统疾病保守治疗）",
            ],
            confidence=ConfidenceLevel.MEDIUM,
            matched_mdc=sample_mdc,
            matched_adrgs=[],
            primary_diag="K35.1",
            secondary_diags=[],
            procedures=[],
            is_ambiguous=False,
        )

        output_file = tmp_path / "report.html"
        generator = HTMLReportGenerator()
        generator.generate(result, output_file)

        content = output_file.read_text(encoding="utf-8")
        assert "KB1" in content
        assert "保守治疗" in content


class TestConfidenceClassMapping:
    """置信度 CSS 类名映射测试"""

    def test_high_confidence_class(self):
        """测试高置信度类名"""
        generator = HTMLReportGenerator()
        assert generator._get_confidence_class(ConfidenceLevel.HIGH) == "confidence-high"

    def test_medium_confidence_class(self):
        """测试中置信度类名"""
        generator = HTMLReportGenerator()
        assert generator._get_confidence_class(ConfidenceLevel.MEDIUM) == "confidence-medium"

    def test_low_confidence_class(self):
        """测试低置信度类名"""
        generator = HTMLReportGenerator()
        assert generator._get_confidence_class(ConfidenceLevel.LOW) == "confidence-low"


class TestICDNameLookup:
    """ICD 编码名称查找测试"""

    def test_get_icd10_name_found(self, icd10_table):
        """测试 ICD-10 名称查找（找到）"""
        generator = HTMLReportGenerator(icd10_table=icd10_table)
        name = generator._get_icd10_name("K35.1")
        assert name == "Acute appendicitis with perforation"

    def test_get_icd10_name_not_found(self, icd10_table):
        """测试 ICD-10 名称查找（未找到）"""
        generator = HTMLReportGenerator(icd10_table=icd10_table)
        name = generator._get_icd10_name("X99.9")
        assert name == "X99.9"  # 返回原始编码

    def test_get_icd10_name_no_table(self):
        """测试无 ICD-10 表时返回原始编码"""
        generator = HTMLReportGenerator(icd10_table=None)
        name = generator._get_icd10_name("K35.1")
        assert name == "K35.1"

    def test_get_icd9_name_found(self, icd9_cm3_table):
        """测试 ICD-9-CM-3 名称查找（找到）"""
        generator = HTMLReportGenerator(icd9_cm3_table=icd9_cm3_table)
        name = generator._get_icd9_name("45.41")
        assert name == "Colonic polypectomy"

    def test_get_icd9_name_not_found(self, icd9_cm3_table):
        """测试 ICD-9-CM-3 名称查找（未找到）"""
        generator = HTMLReportGenerator(icd9_cm3_table=icd9_cm3_table)
        name = generator._get_icd9_name("99.99")
        assert name == "99.99"  # 返回原始编码

    def test_get_icd9_name_no_table(self):
        """测试无 ICD-9-CM-3 表时返回原始编码"""
        generator = HTMLReportGenerator(icd9_cm3_table=None)
        name = generator._get_icd9_name("45.41")
        assert name == "45.41"
