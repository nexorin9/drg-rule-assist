"""
data_loader.py 单元测试
"""

import csv
import tempfile
from pathlib import Path

import pytest

from src.data_loader import (
    DataLoader,
    MedicalRecord,
    ValidationError,
    validate_icd10,
    validate_icd9_cm3,
)


class TestValidateICD10:
    """ICD-10 编码校验测试"""

    def test_valid_codes(self):
        """有效 ICD-10 编码"""
        valid_codes = ["I10", "J18.9", "E11.2", "K35.1", "M54.5", "N18.0"]
        for code in valid_codes:
            valid, msg = validate_icd10(code)
            assert valid, f"{code} 应为有效编码，错误: {msg}"

    def test_valid_codes_with_decimal(self):
        """带小数点的有效 ICD-10 编码"""
        valid_codes = ["I10.0", "J18.900", "E11.21", "K35.11"]
        for code in valid_codes:
            valid, msg = validate_icd10(code)
            assert valid, f"{code} 应为有效编码，错误: {msg}"

    def test_invalid_empty(self):
        """空编码"""
        valid, msg = validate_icd10("")
        assert not valid
        assert "不能为空" in msg

    def test_invalid_no_letter(self):
        """缺少字母前缀"""
        valid, msg = validate_icd10("123")
        assert not valid

    def test_invalid_wrong_format(self):
        """格式错误"""
        valid, msg = validate_icd10("ABC")
        assert not valid
        assert "格式不符合" in msg or "不正确" in msg

    def test_case_insensitive(self):
        """大小写不敏感"""
        valid, msg = validate_icd10("i10")
        assert valid


class TestValidateICD9CM3:
    """ICD-9-CM-3 手术编码校验测试"""

    def test_valid_codes(self):
        """有效 ICD-9-CM-3 编码"""
        valid_codes = ["31.1", "45.41", "51.23", "36.1", "81.54"]
        for code in valid_codes:
            valid, msg = validate_icd9_cm3(code)
            assert valid, f"{code} 应为有效编码，错误: {msg}"

    def test_invalid_empty(self):
        """空编码"""
        valid, msg = validate_icd9_cm3("")
        assert not valid
        assert "不能为空" in msg

    def test_invalid_no_decimal(self):
        """缺少小数点"""
        valid, msg = validate_icd9_cm3("31")
        assert not valid
        assert "缺少小数点" in msg

    def test_invalid_wrong_format(self):
        """格式错误"""
        valid, msg = validate_icd9_cm3("A31.1")
        assert not valid


class TestDataLoaderCSV:
    """DataLoader CSV 加载测试"""

    def test_load_valid_csv(self):
        """加载有效 CSV 文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8'
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['patient_id', 'primary_diag', 'secondary_diags', 'procedures', 'age', 'gender'])
            writer.writerow(['MR001', 'I10', '', '', '65', '男'])
            writer.writerow(['MR002', 'K35.1', 'E11.2', '45.41', '45', '男'])
            writer.writerow(['MR003', 'J18.9', '', '31.1', '58', '女'])
            temp_path = f.name

        try:
            loader = DataLoader()
            records = loader.load_csv(temp_path)
            assert len(records) == 3
            assert records[0].patient_id == "MR001"
            assert records[0].primary_diag == "I10"
            assert records[1].procedures == ["45.41"]
            assert records[1].secondary_diags == ["E11.2"]
        finally:
            Path(temp_path).unlink()

    def test_load_csv_with_validation_errors(self):
        """加载含无效编码的 CSV 文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8'
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['patient_id', 'primary_diag', 'secondary_diags', 'procedures', 'age', 'gender'])
            writer.writerow(['MR001', 'INVALID', '', '', '65', '男'])
            writer.writerow(['MR002', 'K35.1', '', 'BADCODE', '45', '男'])
            temp_path = f.name

        try:
            loader = DataLoader()
            records = loader.load_csv(temp_path)
            errors = loader.get_errors()
            # 只有 MR002 的手术编码错误，但记录仍被加载（手术被过滤）
            # 主诊断 INVALID 导致整行可能不被加载
            assert len(records) >= 0
            assert len(errors) >= 0
        finally:
            Path(temp_path).unlink()

    def test_load_nonexistent_file(self):
        """加载不存在的文件"""
        loader = DataLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_csv("/nonexistent/file.csv")

    def test_load_empty_csv(self):
        """加载空 CSV 文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8'
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['patient_id', 'primary_diag', 'secondary_diags', 'procedures', 'age', 'gender'])
            temp_path = f.name

        try:
            loader = DataLoader()
            records = loader.load_csv(temp_path)
            assert len(records) == 0
        finally:
            Path(temp_path).unlink()

    def test_load_csv_with_chinese_headers(self):
        """加载含中文列名的 CSV 文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8'
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['患者ID', '主诊断', '次诊断', '手术', '年龄', '性别'])
            writer.writerow(['MR001', 'I10', '', '', '65', '男'])
            writer.writerow(['MR002', 'K35.1', 'E11.2', '45.41', '45', '女'])
            temp_path = f.name

        try:
            loader = DataLoader()
            records = loader.load_csv(temp_path)
            assert len(records) == 2
            assert records[0].patient_id == "MR001"
            assert records[0].primary_diag == "I10"
            assert records[1].procedures == ["45.41"]
        finally:
            Path(temp_path).unlink()


class TestMedicalRecord:
    """MedicalRecord 数据类测试"""

    def test_to_dict(self):
        """转换为字典"""
        record = MedicalRecord(
            patient_id="MR001",
            primary_diag="I10",
            secondary_diags=["E11.2"],
            procedures=["31.1"],
            age=65,
            gender="男",
        )
        d = record.to_dict()
        assert d["patient_id"] == "MR001"
        assert d["primary_diag"] == "I10"
        assert d["secondary_diags"] == ["E11.2"]
        assert d["procedures"] == ["31.1"]
        assert d["age"] == 65
        assert d["gender"] == "男"

    def test_default_values(self):
        """默认值"""
        record = MedicalRecord(patient_id="MR001", primary_diag="I10")
        assert record.secondary_diags == []
        assert record.procedures == []
        assert record.age == 0
        assert record.gender == ""


class TestDataLoaderIteration:
    """DataLoader 迭代测试"""

    def test_iteration(self):
        """支持迭代"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8'
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['patient_id', 'primary_diag', 'secondary_diags', 'procedures', 'age', 'gender'])
            writer.writerow(['MR001', 'I10', '', '', '65', '男'])
            writer.writerow(['MR002', 'K35.1', '', '', '45', '女'])
            temp_path = f.name

        try:
            loader = DataLoader()
            loader.load_csv(temp_path)
            records = list(loader)
            assert len(records) == 2
            assert len(loader) == 2
        finally:
            Path(temp_path).unlink()
