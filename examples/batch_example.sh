#!/bin/bash
# DRG分组规则辅助工具 - 批量处理示例
# 此脚本演示如何使用 drg-assist 批量处理CSV文件中的病案数据

# 进入项目目录
cd "$(dirname "$0")/.."

echo "=========================================="
echo "DRG批量处理示例"
echo "=========================================="

# 示例1：使用默认输出目录
echo ""
echo "示例1：批量处理（默认输出目录）"
python cli.py batch -i data/sample_medical_records.csv

# 示例2：使用verbose模式查看详细进度
echo ""
echo "示例2：批量处理（verbose模式显示详细进度）"
python cli.py --verbose batch -i data/sample_medical_records.csv -o output/verbose_demo/

# 示例3：批量处理并输出JSON格式
echo ""
echo "示例3：批量处理并输出JSON格式"
python cli.py --output-format json batch -i data/sample_medical_records.csv -o output/json_demo/

# 示例4：批量处理并输出HTML报告
echo ""
echo "示例4：批量处理并输出HTML报告"
python cli.py --output-format html batch -i data/sample_medical_records.csv -o output/html_demo/

echo ""
echo "=========================================="
echo "批量处理示例执行完成！"
echo "输出目录：output/"
echo "=========================================="