# DRG分组规则辅助工具 (DRG-Rule-Assist)

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)](https://github.com/)

## 项目简介

读取病案首页数据（诊断ICD-10编码、手术编码），用ICD对照表+DRG分组规则库，输出推荐DRG组别+入组依据条款。人为最终确认，降低纯LLM幻觉风险。提供CLI交互界面和HTML报告输出。

## 功能特性

- **ICD-10诊断编码查询**：支持精确查找和模糊搜索
- **ICD-9-CM-3手术编码查询**：支持精确查找和模糊搜索
- **MDC主诊分类**：根据主诊断自动分类到对应MDC大类
- **ADRG核心DRG匹配**：根据手术操作匹配对应ADRG规则
- **DRG分组引擎**：完整分组流水线，输入诊断+手术→输出DRG组别+依据
- **歧义组处理**：当存在多匹配时返回多个候选，供人工确认
- **多种输出格式**：支持CLI彩色输出、JSON导出、HTML报告
- **规则冲突检测**：自动检测同一手术编码匹配多个ADRG的冲突

## 安装

```bash
pip install -e .
```

## 快速开始

### 单病案分组

```bash
drg-assist single --primary-diag J18.9 --procedures 31.1
```

### 批量处理

```bash
drg-assist batch --input-file data/sample_medical_records.csv --output-dir output/
```

### 交互式输入

```bash
drg-assist interactive
```

## 输出格式

- **CLI文本输出**：彩色终端显示，适合快速查看
- **JSON导出**：便于与其他系统对接
- **HTML报告**：适合打印和存档

## 配置

配置文件 `config.yaml` 位于项目根目录，可通过环境变量 `DRG_CONFIG_PATH` 指定自定义配置文件路径。

### 配置项说明

```yaml
# 数据文件路径配置
data:
  icd10_csv_path: "data/icd10_sample.csv"       # ICD-10 诊断编码表路径
  icd9_cm3_csv_path: "data/icd9_cm3_sample.csv" # ICD-9-CM-3 手术编码表路径
  mdc_rules_csv_path: "data/mdc_rules.csv"      # MDC 主诊分类规则路径
  adrg_rules_csv_path: "data/adrg_rules.csv"     # ADRG 核心DRG规则路径

# 分组配置
grouping:
  strict_mode: false  # true=必须完全匹配，false=允许模糊前缀匹配

# 输出配置
output:
  default_format: "text"   # 默认输出格式（text/json/html）
  show_confidence: true    # 是否显示置信度
```

### 配置说明

| 配置项 | 说明 | 可选值 |
|--------|------|--------|
| `data.icd10_csv_path` | ICD-10 诊断编码表 CSV 文件路径 | 字符串，默认为 `data/icd10_sample.csv` |
| `data.icd9_cm3_csv_path` | ICD-9-CM-3 手术编码表 CSV 文件路径 | 字符串，默认为 `data/icd9_cm3_sample.csv` |
| `data.mdc_rules_csv_path` | MDC 主诊分类规则 CSV 文件路径 | 字符串，默认为 `data/mdc_rules.csv` |
| `data.adrg_rules_csv_path` | ADRG 核心DRG规则 CSV 文件路径 | 字符串，默认为 `data/adrg_rules.csv` |
| `grouping.strict_mode` | 分组严格模式 | `true`=完全匹配，`false`=允许前缀模糊匹配 |
| `output.default_format` | 默认输出格式 | `text`（彩色CLI）、`json`、`html` |
| `output.show_confidence` | 是否在输出中显示置信度评分 | `true`=显示，`false`=隐藏 |

### 使用自定义配置

```bash
# 使用默认配置
drg-assist single --primary-diag J18.9 --procedures 31.1

# 指定自定义配置文件
drg-assist --config /path/to/custom_config.yaml single --primary-diag J18.9
```

## 扩展示例

### 扩展规则库

本工具支持用户自定义 MDC 和 ADRG 规则，方便医院根据本地规则库进行扩展。

### 添加自定义 ADRG 规则

1. 参考 `data/adrg_rules_template.csv` 模板创建新的规则文件
2. 规则文件格式：

```csv
adrg_code,adrg_name,required_mdc,icd9_cm3_codes
GU1,胃手术,K,42;43;44;45.1;45.2;45.3;45.4
GU2,肠手术,K,45.6;45.7;45.8;48
```

3. 字段说明：
   - `adrg_code`: ADRG 编码（如 GU1）
   - `adrg_name`: ADRG 名称（如 胃手术）
   - `required_mdc`: 对应的 MDC 大类编码（如 K 表示消化系统）
   - `icd9_cm3_codes`: 涉及的 ICD-9-CM-3 手术编码（多个用分号分隔）

### 添加自定义 MDC 规则

1. 参考 `data/mdc_rules_template.csv` 模板创建新的规则文件
2. 规则文件格式：

```csv
mdc_code,mdc_name,icd10_prefixes
K,消化系统疾病,K
I,循环系统疾病,I
```

3. 字段说明：
   - `mdc_code`: MDC 大类编码
   - `mdc_name`: MDC 大类名称
   - `icd10_prefixes`: 对应的 ICD-10 诊断编码前缀（多个用分号分隔）

### 验证规则文件

使用 `validate-rules` 命令验证规则文件的完整性和冲突：

```bash
# 验证默认规则文件
drg-assist validate-rules

# 验证指定规则文件
drg-assist validate-rules -a data/adrg_rules.csv -m data/mdc_rules.csv
```

该命令会检查：
- 规则文件是否存在
- 格式是否正确
- 是否存在同一手术编码匹配多个 ADRG 的冲突
- 是否有重复的 ADRG 编码

### 冲突处理

当检测到规则冲突时（如手术编码 45.1 同时匹配 GU1 和 GU2），
工具会在 `validate-rules` 时发出警告。
在分组过程中，如果存在多个匹配，会返回多个候选 DRG 组别供人工确认。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
