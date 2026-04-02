"""
ICD-10 医保版编码参照表模块

提供 ICD-10 诊断编码的加载、查询、搜索功能。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class ICD10Code:
    """ICD-10 编码数据类"""
    code: str           # 编码，如 "E11.2"
    name: str           # 名称，如 "糖尿病肾病"
    category: str        # 分类，如 "内分泌系统"


class ICDReferenceTable:
    """ICD-10 编码参照表"""

    def __init__(self) -> None:
        self._codes: dict[str, ICD10Code] = {}

    def load_csv(self, path: str | Path) -> None:
        """从 CSV 文件加载 ICD-10 编码数据"""
        self._codes.clear()
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                code = ICD10Code(
                    code=row['code'].strip(),
                    name=row['name'].strip(),
                    category=row['category'].strip()
                )
                self._codes[code.code] = code

    def find_by_code(self, code: str) -> ICD10Code | None:
        """根据编码精确查找"""
        return self._codes.get(code.strip())

    def search_by_keyword(self, keyword: str) -> list[ICD10Code]:
        """根据关键词模糊搜索（搜索名称和分类）"""
        keyword = keyword.strip().lower()
        results: list[ICD10Code] = []
        for icd_code in self._codes.values():
            if keyword in icd_code.name.lower() or keyword in icd_code.category.lower():
                results.append(icd_code)
        return results

    def search_prefix(self, prefix: str) -> list[ICD10Code]:
        """根据编码前缀搜索"""
        prefix = prefix.strip().upper()
        results: list[ICD10Code] = []
        for icd_code in self._codes.values():
            if icd_code.code.upper().startswith(prefix):
                results.append(icd_code)
        return results

    def __iter__(self) -> Iterator[ICD10Code]:
        """支持迭代遍历所有编码"""
        return iter(self._codes.values())

    def __len__(self) -> int:
        return len(self._codes)
