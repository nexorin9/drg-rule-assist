"""
ICD-9-CM-3 手术编码参照表模块

提供 ICD-9-CM-3 手术操作编码的加载、查询、搜索功能。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class ICD9CM3Code:
    """ICD-9-CM-3 编码数据类"""
    code: str           # 编码，如 "31.1"
    name: str           # 名称，如 "胃镜检查"
    category: str        # 分类，如 "消化系统手术"


class ICD9CM3ReferenceTable:
    """ICD-9-CM-3 手术编码参照表"""

    def __init__(self) -> None:
        self._codes: dict[str, ICD9CM3Code] = {}

    def load_csv(self, path: str | Path) -> None:
        """从 CSV 文件加载 ICD-9-CM-3 编码数据"""
        self._codes.clear()
        with open(path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                code = ICD9CM3Code(
                    code=row['code'].strip(),
                    name=row['name'].strip(),
                    category=row['category'].strip()
                )
                self._codes[code.code] = code

    def find_by_code(self, code: str) -> ICD9CM3Code | None:
        """根据编码精确查找"""
        return self._codes.get(code.strip())

    def search_by_keyword(self, keyword: str) -> list[ICD9CM3Code]:
        """根据关键词模糊搜索（搜索名称和分类）"""
        keyword = keyword.strip().lower()
        results: list[ICD9CM3Code] = []
        for icd_code in self._codes.values():
            if keyword in icd_code.name.lower() or keyword in icd_code.category.lower():
                results.append(icd_code)
        return results

    def search_prefix(self, prefix: str) -> list[ICD9CM3Code]:
        """根据编码前缀搜索（前4位）"""
        prefix = prefix.strip()
        results: list[ICD9CM3Code] = []
        for icd_code in self._codes.values():
            # ICD-9-CM-3 手术编码通常为 2-4 位数字，可选小数点后位数
            code_prefix = icd_code.code.split('.')[0]
            if code_prefix.startswith(prefix) or icd_code.code.startswith(prefix):
                results.append(icd_code)
        return results

    def __iter__(self) -> Iterator[ICD9CM3Code]:
        """支持迭代遍历所有编码"""
        return iter(self._codes.values())

    def __len__(self) -> int:
        return len(self._codes)
