#!/bin/bash
# DRG分组规则辅助工具 - 单病案分组示例
# 此脚本演示如何使用 drg-assist 对单个病案进行DRG分组

# 进入项目目录
cd "$(dirname "$0")/.."

echo "=========================================="
echo "DRG单病案分组示例"
echo "=========================================="

# 示例1：肺炎病例（主诊断J18.9 + 胸腔穿刺术31.1）
echo ""
echo "示例1：肺炎病例（主诊断J18.9 + 胸腔穿刺术31.1）"
python cli.py single -p J18.9 -r 31.1 -i DEMO001

# 示例2：胃溃疡病例（主诊断K25.1 + 胃镜检查45.13）
echo ""
echo "示例2：胃溃疡病例（主诊断K25.1 + 胃镜检查45.13）"
python cli.py single -p K25.1 -r 45.13 -i DEMO002

# 示例3：急性心肌梗死病例（主诊断I21.0 + 冠脉支架植入36.06）
echo ""
echo "示例3：急性心肌梗死病例（主诊断I21.0 + 冠脉支架植入36.06）"
python cli.py single -p I21.0 -r 36.06 -i DEMO003

# 示例4：糖尿病病例（主诊断E11.2，无手术）
echo ""
echo "示例4：糖尿病病例（主诊断E11.2，无手术）"
python cli.py single -p E11.2 -i DEMO004

# 示例5：多诊断复杂病例
echo ""
echo "示例5：多诊断复杂病例（主诊断K35.1 + 次诊断I10,E11.2 + 手术45.41,51.23）"
python cli.py single -p K35.1 -s I10,E11.2 -r 45.41,51.23 -i DEMO005

# 示例6：JSON格式输出
echo ""
echo "示例6：JSON格式输出"
python cli.py --output-format json single -p J18.9 -r 31.1 -i DEMO006

# 示例7：HTML报告生成
echo ""
echo "示例7：HTML报告生成"
python cli.py --output-format html single -p J18.9 -r 31.1 -i DEMO007 -o output/demo_report.html

echo ""
echo "=========================================="
echo "示例执行完成！"
echo "=========================================="