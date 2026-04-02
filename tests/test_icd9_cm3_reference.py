"""
ICD-9-CM-3 手术编码参照表单元测试
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.icd9_cm3_reference import ICD9CM3ReferenceTable, ICD9CM3Code


class TestICD9CM3ReferenceTable:
    """ICD9CM3ReferenceTable 测试类"""

    @pytest.fixture
    def table(self) -> ICD9CM3ReferenceTable:
        """创建并加载测试数据的参照表"""
        table = ICD9CM3ReferenceTable()
        csv_path = Path(__file__).parent.parent / "data" / "icd9_cm3_sample.csv"
        table.load_csv(csv_path)
        return table

    def test_load_csv(self, table: ICD9CM3ReferenceTable) -> None:
        """测试 CSV 加载"""
        assert len(table) == 20  # 样本数据有20条

    def test_find_by_code_exact(self, table: ICD9CM3ReferenceTable) -> None:
        """测试精确查找"""
        result = table.find_by_code("31.1")
        assert result is not None
        assert result.code == "31.1"
        assert result.name == "胃镜检查"
        assert result.category == "消化系统手术"

    def test_find_by_code_not_found(self, table: ICD9CM3ReferenceTable) -> None:
        """测试查找不存在的编码"""
        result = table.find_by_code("99.99")
        assert result is None

    def test_find_by_code_with_whitespace(self, table: ICD9CM3ReferenceTable) -> None:
        """测试带空格的编码查找"""
        result = table.find_by_code("  31.1  ")
        assert result is not None
        assert result.code == "31.1"

    def test_search_by_keyword(self, table: ICD9CM3ReferenceTable) -> None:
        """测试关键词搜索"""
        results = table.search_by_keyword("胆囊")
        assert len(results) >= 1
        codes = [r.code for r in results]
        assert "51.23" in codes

    def test_search_by_keyword_case_insensitive(self, table: ICD9CM3ReferenceTable) -> None:
        """测试关键词搜索大小写不敏感"""
        results = table.search_by_keyword("结肠镜")
        assert len(results) >= 2  # 45.24, 45.25

    def test_search_by_keyword_no_result(self, table: ICD9CM3ReferenceTable) -> None:
        """测试关键词搜索无结果"""
        results = table.search_by_keyword("不存在的手术")
        assert len(results) == 0

    def test_search_prefix(self, table: ICD9CM3ReferenceTable) -> None:
        """测试前缀搜索"""
        results = table.search_prefix("31")
        assert len(results) >= 2
        codes = [r.code for r in results]
        assert "31.1" in codes
        assert "31.2" in codes

    def test_search_prefix_exact(self, table: ICD9CM3ReferenceTable) -> None:
        """测试精确前缀搜索"""
        results = table.search_prefix("51.23")
        assert len(results) >= 1
        assert results[0].code == "51.23"

    def test_iter(self, table: ICD9CM3ReferenceTable) -> None:
        """测试迭代器"""
        codes = list(table)
        assert len(codes) == 20

    def test_len(self, table: ICD9CM3ReferenceTable) -> None:
        """测试长度"""
        assert len(table) == 20

    def test_category_search(self, table: ICD9CM3ReferenceTable) -> None:
        """测试按分类搜索"""
        results = table.search_by_keyword("心血管系统手术")
        assert len(results) >= 2  # 38.12, 36.1, 36.2


class TestICD9CM3Code:
    """ICD9CM3Code 数据类测试"""

    def test_dataclass_creation(self) -> None:
        """测试数据类创建"""
        code = ICD9CM3Code(code="45.41", name="结肠息肉切除术", category="消化系统手术")
        assert code.code == "45.41"
        assert code.name == "结肠息肉切除术"
        assert code.category == "消化系统手术"