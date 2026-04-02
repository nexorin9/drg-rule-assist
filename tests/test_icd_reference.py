"""
ICD-10 编码参照表单元测试
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.icd_reference import ICDReferenceTable, ICD10Code


class TestICDReferenceTable:
    """ICDReferenceTable 测试类"""

    @pytest.fixture
    def table(self) -> ICDReferenceTable:
        """创建并加载测试数据的参照表"""
        table = ICDReferenceTable()
        csv_path = Path(__file__).parent.parent / "data" / "icd10_sample.csv"
        table.load_csv(csv_path)
        return table

    def test_load_csv(self, table: ICDReferenceTable) -> None:
        """测试 CSV 加载"""
        assert len(table) == 19  # 样本数据有19条

    def test_find_by_code_exact(self, table: ICDReferenceTable) -> None:
        """测试精确查找"""
        result = table.find_by_code("E11.2")
        assert result is not None
        assert result.code == "E11.2"
        assert result.name == "糖尿病肾病"
        assert result.category == "内分泌系统"

    def test_find_by_code_not_found(self, table: ICDReferenceTable) -> None:
        """测试查找不存在的编码"""
        result = table.find_by_code("X99.9")
        assert result is None

    def test_find_by_code_with_whitespace(self, table: ICDReferenceTable) -> None:
        """测试带空格的编码查找"""
        result = table.find_by_code("  E11.2  ")
        assert result is not None
        assert result.code == "E11.2"

    def test_search_by_keyword(self, table: ICDReferenceTable) -> None:
        """测试关键词搜索"""
        results = table.search_by_keyword("糖尿病")
        assert len(results) >= 3  # E11.2, E11.9, E10.9, E10.4
        codes = [r.code for r in results]
        assert "E11.2" in codes
        assert "E11.9" in codes

    def test_search_by_keyword_case_insensitive(self, table: ICDReferenceTable) -> None:
        """测试关键词搜索大小写不敏感"""
        results = table.search_by_keyword("糖")
        assert len(results) >= 3

    def test_search_by_keyword_no_result(self, table: ICDReferenceTable) -> None:
        """测试关键词搜索无结果"""
        results = table.search_by_keyword("不存在的疾病")
        assert len(results) == 0

    def test_search_prefix(self, table: ICDReferenceTable) -> None:
        """测试前缀搜索"""
        results = table.search_prefix("E11")
        assert len(results) >= 2
        codes = [r.code for r in results]
        assert "E11.2" in codes
        assert "E11.9" in codes

    def test_search_prefix_uppercase(self, table: ICDReferenceTable) -> None:
        """测试前缀搜索自动转大写"""
        results = table.search_prefix("e11")
        assert len(results) >= 2

    def test_iter(self, table: ICDReferenceTable) -> None:
        """测试迭代器"""
        codes = list(table)
        assert len(codes) == 19

    def test_len(self, table: ICDReferenceTable) -> None:
        """测试长度"""
        assert len(table) == 19


class TestICD10Code:
    """ICD10Code 数据类测试"""

    def test_dataclass_creation(self) -> None:
        """测试数据类创建"""
        code = ICD10Code(code="I10", name="高血压", category="心血管系统")
        assert code.code == "I10"
        assert code.name == "高血压"
        assert code.category == "心血管系统"
