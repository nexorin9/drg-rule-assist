"""
病案首页数据加载器模块

支持从 CSV、Excel 文件加载病案数据，
以及从 CLI 交互式输入病案信息。
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Optional


# ICD-10 编码格式：字母 + 数字 + 小数点（可选小数部分）
# 例如：E11.2, I10, J18.900
ICD10_PATTERN = re.compile(r'^[A-Z]\d{2}(\.\d{1,3})?$')

# ICD-9-CM-3 编码格式：数字 + 小数点 + 数字
# 例如：31.1, 45.41, 51.23
ICD9_CM3_PATTERN = re.compile(r'^\d{2}\.\d{1,2}$')


@dataclass
class MedicalRecord:
    """病案首页数据类"""
    patient_id: str                    # 患者ID
    primary_diag: str                 # 主诊断 ICD-10 编码
    secondary_diags: list[str] = field(default_factory=list)  # 次诊断 ICD-10 编码列表
    procedures: list[str] = field(default_factory=list)       # 手术/操作 ICD-9-CM-3 编码列表
    age: int = 0                       # 年龄
    gender: str = ""                   # 性别（男/女）

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "patient_id": self.patient_id,
            "primary_diag": self.primary_diag,
            "secondary_diags": self.secondary_diags,
            "procedures": self.procedures,
            "age": self.age,
            "gender": self.gender,
        }


@dataclass
class ValidationError:
    """校验错误信息"""
    field_name: str
    field_value: str
    message: str

    def __str__(self) -> str:
        return f"[{self.field_name}] {self.field_value}: {self.message}"


def validate_icd10(code_str: str) -> tuple[bool, Optional[str]]:
    """校验 ICD-10 编码格式

    Args:
        code_str: ICD-10 编码字符串

    Returns:
        (是否有效, 错误信息) 元组
    """
    if not code_str or not code_str.strip():
        return False, "编码不能为空"

    code_str = code_str.strip().upper()

    if not ICD10_PATTERN.match(code_str):
        # 尝试给出修正建议
        if re.match(r'^[A-Z]\d{2}$', code_str):
            return False, f"编码 {code_str} 缺少小数点后缀（如 {code_str}.0），请确认是否完整"
        elif re.match(r'^[A-Z]\d{2}\.\d+$', code_str):
            return False, f"编码 {code_str} 小数部分最多3位，请检查"
        elif re.match(r'^[A-Z]\d+$', code_str):
            return False, f"编码 {code_str} 格式不正确，ICD-10 应为字母+2位数字+可选小数点"
        else:
            return False, f"编码 {code_str} 格式不符合 ICD-10 规范（应为字母+2位数字+可选小数点，如 I10、J18.9）"

    return True, None


def validate_icd9_cm3(code_str: str) -> tuple[bool, Optional[str]]:
    """校验 ICD-9-CM-3 手术编码格式

    Args:
        code_str: ICD-9-CM-3 编码字符串

    Returns:
        (是否有效, 错误信息) 元组
    """
    if not code_str or not code_str.strip():
        return False, "编码不能为空"

    code_str = code_str.strip()

    if not ICD9_CM3_PATTERN.match(code_str):
        # 尝试给出修正建议
        if re.match(r'^\d{2}\.\d{3,}$', code_str):
            return False, f"编码 {code_str} 小数部分最多2位，请检查"
        elif re.match(r'^\d{2}$', code_str):
            return False, f"编码 {code_str} 缺少小数点后缀（如 {code_str}.0），请确认是否完整"
        elif re.match(r'^\d{2}\.\d$', code_str):
            return False, f"编码 {code_str} 格式可能正确，请确认"
        else:
            return False, f"编码 {code_str} 格式不符合 ICD-9-CM-3 规范（应为2位数字+小数点+1-2位数字，如 45.41、31.1）"

    return True, None


class DataLoader:
    """病案首页数据加载器"""

    # CSV/Excel 表头映射
    COLUMN_PATIENT_ID = ['patient_id', '患者ID', '病案号']
    COLUMN_PRIMARY_DIAG = ['primary_diag', '主诊断', '主诊断编码', '主要诊断']
    COLUMN_SECONDARY_DIAGS = ['secondary_diags', '次诊断', '其他诊断', '次诊断编码']
    COLUMN_PROCEDURES = ['procedures', '手术', '手术编码', '手术操作']
    COLUMN_AGE = ['age', '年龄']
    COLUMN_GENDER = ['gender', '性别']

    def __init__(self) -> None:
        self._records: list[MedicalRecord] = []
        self._errors: list[ValidationError] = []

    def load_csv(self, path: str | Path) -> list[MedicalRecord]:
        """从 CSV 文件加载病案数据

        Args:
            path: CSV 文件路径

        Returns:
            加载的病案记录列表

        Raises:
            FileNotFoundError: 文件不存在
        """
        self._records.clear()
        self._errors.clear()

        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # 标准化列名
        if not rows:
            return []

        # 获取标准化列名映射
        col_map = self._normalize_columns(rows[0].keys())

        for row_num, row in enumerate(rows, start=2):
            errors = self._parse_row(row, col_map, row_num)
            self._errors.extend(errors)

        return self._records

    def load_excel(self, path: str | Path) -> list[MedicalRecord]:
        """从 Excel 文件加载病案数据

        Args:
            path: Excel 文件路径

        Returns:
            加载的病案记录列表

        Raises:
            FileNotFoundError: 文件不存在
            ImportError: 未安装 openpyxl
        """
        try:
            import openpyxl
        except ImportError:
            raise ImportError("需要安装 openpyxl 库来读取 Excel 文件: pip install openpyxl")

        self._records.clear()
        self._errors.clear()

        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        wb = openpyxl.load_workbook(path)
        ws = wb.active

        # 读取表头
        headers = [cell.value for cell in ws[1]]
        col_map = self._normalize_columns(headers)

        # 读取数据行
        for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            row_dict = dict(zip(headers, row))
            errors = self._parse_row(row_dict, col_map, row_num)
            self._errors.extend(errors)

        wb.close()
        return self._records

    def load_from_cli_input(self) -> MedicalRecord:
        """从 CLI 交互式输入病案数据

        Returns:
            输入的病案记录
        """
        print("\n" + "=" * 50)
        print("病案首页数据录入")
        print("=" * 50)

        # 患者ID
        patient_id = input("患者ID: ").strip()
        while not patient_id:
            print("  [错误] 患者ID不能为空")
            patient_id = input("患者ID: ").strip()

        # 主诊断
        primary_diag = input("主诊断 ICD-10 编码（如 J18.9）: ").strip()
        valid, msg = validate_icd10(primary_diag)
        while not valid:
            print(f"  [错误] {msg}")
            primary_diag = input("主诊断 ICD-10 编码（如 J18.9）: ").strip()
            valid, msg = validate_icd10(primary_diag)

        # 次诊断（可多个，逗号分隔）
        secondary_input = input("次诊断 ICD-10 编码（多个用逗号分隔，可直接回车跳过）: ").strip()
        secondary_diags: list[str] = []
        if secondary_input:
            for i, code in enumerate(secondary_input.split(',')):
                code = code.strip()
                if code:
                    valid, msg = validate_icd10(code)
                    if valid:
                        secondary_diags.append(code)
                    else:
                        print(f"  [警告] 次诊断 {code} 格式错误: {msg}，已忽略")

        # 手术操作（可多个，逗号分隔）
        procedures_input = input("手术/操作 ICD-9-CM-3 编码（多个用逗号分隔，可直接回车跳过）: ").strip()
        procedures: list[str] = []
        if procedures_input:
            for i, code in enumerate(procedures_input.split(',')):
                code = code.strip()
                if code:
                    valid, msg = validate_icd9_cm3(code)
                    if valid:
                        procedures.append(code)
                    else:
                        print(f"  [警告] 手术编码 {code} 格式错误: {msg}，已忽略")

        # 年龄
        age_input = input("年龄: ").strip()
        try:
            age = int(age_input) if age_input else 0
        except ValueError:
            print(f"  [警告] 年龄 '{age_input}' 非数字，使用 0")
            age = 0

        # 性别
        gender = input("性别（男/女）: ").strip()
        if gender not in ('男', '女'):
            print(f"  [警告] 性别 '{gender}' 非标准值，设为空")
            gender = ""

        print("=" * 50)
        print("录入完成!")
        print("=" * 50)

        record = MedicalRecord(
            patient_id=patient_id,
            primary_diag=primary_diag.upper(),
            secondary_diags=[d.upper() for d in secondary_diags],
            procedures=procedures,
            age=age,
            gender=gender,
        )
        self._records.append(record)
        return record

    def get_errors(self) -> list[ValidationError]:
        """获取加载过程中的校验错误列表"""
        return list(self._errors)

    def get_valid_records(self) -> list[MedicalRecord]:
        """获取校验通过的病案记录列表"""
        return list(self._records)

    def _normalize_columns(self, columns: list) -> dict[str, str]:
        """标准化列名映射

        Args:
            columns: 原始列名列表

        Returns:
            标准化列名映射 {标准名: 原始列名}
        """
        col_map: dict[str, str] = {}
        col_lower = {c.lower(): c for c in columns if c}

        # 患者ID
        for alt in self.COLUMN_PATIENT_ID:
            if alt.lower() in col_lower:
                col_map['patient_id'] = col_lower[alt.lower()]
                break

        # 主诊断
        for alt in self.COLUMN_PRIMARY_DIAG:
            if alt.lower() in col_lower:
                col_map['primary_diag'] = col_lower[alt.lower()]
                break

        # 次诊断
        for alt in self.COLUMN_SECONDARY_DIAGS:
            if alt.lower() in col_lower:
                col_map['secondary_diags'] = col_lower[alt.lower()]
                break

        # 手术操作
        for alt in self.COLUMN_PROCEDURES:
            if alt.lower() in col_lower:
                col_map['procedures'] = col_lower[alt.lower()]
                break

        # 年龄
        for alt in self.COLUMN_AGE:
            if alt.lower() in col_lower:
                col_map['age'] = col_lower[alt.lower()]
                break

        # 性别
        for alt in self.COLUMN_GENDER:
            if alt.lower() in col_lower:
                col_map['gender'] = col_lower[alt.lower()]
                break

        return col_map

    def _parse_row(
        self,
        row: dict,
        col_map: dict[str, str],
        row_num: int,
    ) -> list[ValidationError]:
        """解析一行数据

        Args:
            row: 原始行数据
            col_map: 列名映射
            row_num: 行号（用于错误信息）

        Returns:
            校验错误列表
        """
        errors: list[ValidationError] = []

        # 患者ID
        patient_id = ""
        if 'patient_id' in col_map:
            patient_id = str(row.get(col_map['patient_id'], "")).strip()
        if not patient_id:
            errors.append(ValidationError(
                field_name=f"行{row_num}_patient_id",
                field_value=patient_id or "(空)",
                message="患者ID不能为空"
            ))
            return errors  # 无法继续解析

        # 主诊断
        primary_diag = ""
        if 'primary_diag' in col_map:
            primary_diag = str(row.get(col_map['primary_diag'], "")).strip()

        valid, msg = validate_icd10(primary_diag)
        if not valid:
            errors.append(ValidationError(
                field_name=f"行{row_num}_primary_diag",
                field_value=primary_diag,
                message=msg or "主诊断编码格式错误"
            ))

        # 次诊断（逗号分隔的字符串）
        secondary_diags: list[str] = []
        if 'secondary_diags' in col_map:
            sec_str = str(row.get(col_map['secondary_diags'], "")).strip()
            if sec_str:
                for code in sec_str.split(','):
                    code = code.strip()
                    if code:
                        valid, msg = validate_icd10(code)
                        if valid:
                            secondary_diags.append(code.upper())
                        else:
                            errors.append(ValidationError(
                                field_name=f"行{row_num}_secondary_diags",
                                field_value=code,
                                message=f"次诊断 {code}: {msg}"
                            ))

        # 手术操作（逗号分隔的字符串）
        procedures: list[str] = []
        if 'procedures' in col_map:
            proc_str = str(row.get(col_map['procedures'], "")).strip()
            if proc_str:
                for code in proc_str.split(','):
                    code = code.strip()
                    if code:
                        valid, msg = validate_icd9_cm3(code)
                        if valid:
                            procedures.append(code)
                        else:
                            errors.append(ValidationError(
                                field_name=f"行{row_num}_procedures",
                                field_value=code,
                                message=f"手术编码 {code}: {msg}"
                            ))

        # 年龄
        age = 0
        if 'age' in col_map:
            age_str = str(row.get(col_map['age'], "")).strip()
            if age_str:
                try:
                    age = int(age_str)
                except ValueError:
                    errors.append(ValidationError(
                        field_name=f"行{row_num}_age",
                        field_value=age_str,
                        message=f"年龄 '{age_str}' 非数字"
                    ))

        # 性别
        gender = ""
        if 'gender' in col_map:
            gender = str(row.get(col_map['gender'], "")).strip()
            if gender and gender not in ('男', '女'):
                errors.append(ValidationError(
                    field_name=f"行{row_num}_gender",
                    field_value=gender,
                    message=f"性别 '{gender}' 非标准值（男/女），已设为空"
                ))
                gender = ""

        # 只有通过校验的记录才添加
        if not any(e.field_name.startswith(f"行{row_num}_primary_diag") for e in errors):
            record = MedicalRecord(
                patient_id=patient_id,
                primary_diag=primary_diag.upper(),
                secondary_diags=secondary_diags,
                procedures=procedures,
                age=age,
                gender=gender,
            )
            self._records.append(record)

        return errors

    def __iter__(self) -> Iterator[MedicalRecord]:
        """支持迭代遍历所有记录"""
        return iter(self._records)

    def __len__(self) -> int:
        return len(self._records)
