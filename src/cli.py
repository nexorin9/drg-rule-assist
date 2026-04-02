"""
DRG 分组规则辅助工具 CLI 入口

使用 click 框架实现，支持单病案分组、批量处理、交互式输入三种模式。
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Optional

import click
from tqdm import tqdm

# 导入项目模块
from src.drg_grouper import DRGGrouper
from src.mdc_classifier import MDCClassifier
from src.adrg_matcher import ADRGMatcher
from src.data_loader import DataLoader, validate_icd10, validate_icd9_cm3
from src.output_formatter import OutputFormatter
from src.report_generator import HTMLReportGenerator
from src.config import load_config, Config


# 全局选项的上下文默认值
class CLIContext:
    """CLI 全局上下文"""

    def __init__(self) -> None:
        self.verbose: bool = False
        self.output_format: str = "text"
        self.data_dir: Path = Path(__file__).parent.parent / "data"
        self.config: Config | None = None
        self.log_level: str = "INFO"


# 创建全局上下文对象
cli_context = click.make_pass_decorator(CLIContext, ensure=True)


# ============================================================
# 日志配置
# ============================================================

def _setup_logging(log_level: str, verbose: bool) -> None:
    """配置 Python logging

    Args:
        log_level: 日志级别（DEBUG/INFO/WARNING/ERROR）
        verbose: 是否为 verbose 模式
    """
    # 创建 logs 目录
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)

    # 日志文件路径
    log_file = log_dir / "drg-assist.log"

    # 日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # 获取根日志记录器
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_level))

    # 清除已有的 handlers
    logger.handlers.clear()

    # 文件 handler（始终写入文件）
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(getattr(logging, log_level))
    file_formatter = logging.Formatter(log_format, date_format)
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 控制台 handler（verbose 模式下显示详细日志）
    if verbose:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, log_level))
        console_formatter = logging.Formatter(log_format, date_format)
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)


# ============================================================
# 主命令组
# ============================================================

@click.group()
@click.option(
    "--verbose", "-v",
    is_flag=True,
    default=False,
    help="显示详细输出"
)
@click.option(
    "--output-format",
    type=click.Choice(["text", "json", "html"], case_sensitive=False),
    default="text",
    help="输出格式（text/json/html）"
)
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    default=None,
    help="指定配置文件路径（默认：config.yaml 或环境变量 DRG_CONFIG_PATH）"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    default="INFO",
    help="日志级别（DEBUG/INFO/WARNING/ERROR）"
)
@click.version_option(version="1.0.0", prog_name="drg-assist")
@click.pass_context
def drg_assist(ctx: click.Context, verbose: bool, output_format: str, config: Optional[str], log_level: str) -> None:
    """DRG 分组规则辅助工具

    读取病案首页数据（诊断 ICD-10 编码、手术编码），
    用 ICD 对照表 + DRG 分组规则库，输出推荐 DRG 组别 + 入组依据条款。
    人为最终确认，降低纯 LLM 幻觉风险。
    """
    # 将选项存入上下文
    ctx.ensure_object(CLIContext)
    ctx.obj.verbose = verbose
    ctx.obj.output_format = output_format.lower()
    ctx.obj.log_level = log_level.upper()

    # 配置日志
    _setup_logging(log_level.upper(), verbose)

    # 加载配置
    cfg = load_config(config)
    ctx.obj.config = cfg

    # 如果 CLI 指定了输出格式，覆盖配置文件中的默认格式
    if output_format != "text":
        cfg.output.default_format = output_format


# ============================================================
# single 子命令：单病案分组
# ============================================================

@drg_assist.command("single")
@click.option(
    "--primary-diag", "-p",
    required=True,
    help="主诊断 ICD-10 编码（如 J18.9）"
)
@click.option(
    "--secondary-diags", "-s",
    default="",
    help="次诊断 ICD-10 编码列表（多个用逗号分隔）"
)
@click.option(
    "--procedures", "-r",
    default="",
    help="手术/操作 ICD-9-CM-3 编码列表（多个用逗号分隔）"
)
@click.option(
    "--patient-id", "-i",
    default="",
    help="患者ID（可选）"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    default=None,
    help="输出文件路径（可选，默认输出到终端）"
)
@click.pass_context
def single(ctx: click.Context, primary_diag: str, secondary_diags: str, procedures: str, patient_id: str, output: Optional[str]) -> None:
    """单病案 DRG 分组

    输入主诊断编码和手术编码，输出推荐 DRG 组别及入组依据。

    示例:
        drg-assist single -p J18.9 -r 31.1
        drg-assist single -p K35.1 -s I10,E11.2 -r 45.41,51.23 -i P001
    """
    # 解析次诊断
    secondary_list: list[str] = []
    if secondary_diags:
        for code in secondary_diags.split(","):
            code = code.strip()
            if code:
                secondary_list.append(code)

    # 解析手术编码
    procedure_list: list[str] = []
    if procedures:
        for code in procedures.split(","):
            code = code.strip()
            if code:
                procedure_list.append(code)

    # 校验主诊断
    valid, msg = validate_icd10(primary_diag)
    if not valid:
        click.echo(OutputFormatter.format_error(f"主诊断编码格式错误: {msg}"), err=True)
        sys.exit(1)

    # 校验次诊断
    for code in secondary_list:
        valid, msg = validate_icd10(code)
        if not valid:
            click.echo(OutputFormatter.format_warning(f"次诊断 {code} 格式错误: {msg}，已忽略"), err=True)

    # 校验手术编码
    for code in procedure_list:
        valid, msg = validate_icd9_cm3(code)
        if not valid:
            click.echo(OutputFormatter.format_warning(f"手术编码 {code} 格式错误: {msg}，已忽略"), err=True)

    # 初始化分组器（使用配置中的规则路径）
    mdc_classifier = MDCClassifier()
    adrg_matcher = ADRGMatcher()

    # 如果配置中有自定义规则路径，则加载
    if ctx.obj.config:
        cfg = ctx.obj.config
        data_paths = cfg.data
        base_dir = Path(__file__).parent.parent
        if not Path(data_paths.mdc_rules_csv_path).is_absolute():
            mdc_rules_path = base_dir / data_paths.mdc_rules_csv_path
        else:
            mdc_rules_path = Path(data_paths.mdc_rules_csv_path)
        if not Path(data_paths.adrg_rules_csv_path).is_absolute():
            adrg_rules_path = base_dir / data_paths.adrg_rules_csv_path
        else:
            adrg_rules_path = Path(data_paths.adrg_rules_csv_path)

        if mdc_rules_path.exists():
            mdc_classifier.load_rules(mdc_rules_path)
        if adrg_rules_path.exists():
            adrg_matcher.load_rules(adrg_rules_path)

    grouper = DRGGrouper(mdc_classifier=mdc_classifier, adrg_matcher=adrg_matcher)

    # 执行分组
    result = grouper.group(
        primary_diag=primary_diag.upper(),
        secondary_diags=[c.upper() for c in secondary_list],
        procedures=procedure_list,
    )

    # 获取上下文中的格式设置
    output_format = ctx.obj.output_format

    # 根据格式输出
    if output_format == "json":
        # JSON 格式输出
        formatter = OutputFormatter()
        if output:
            formatter.export_json(result, output, patient_id or None)
            click.echo(OutputFormatter.format_success(f"结果已导出到 {output}"))
        else:
            import json
            from datetime import datetime
            export_data = {
                "patient_id": patient_id or None,
                "primary_diag": primary_diag.upper(),
                "secondary_diags": [c.upper() for c in secondary_list],
                "procedures": procedure_list,
                "drg_result": result.to_dict(),
                "timestamp": datetime.now().isoformat(),
            }
            click.echo(json.dumps(export_data, ensure_ascii=False, indent=2))
    elif output_format == "html":
        # HTML 格式输出
        if not output:
            output = "drg_report.html"
        report_gen = HTMLReportGenerator()
        report_gen.generate(result, output, patient_id=patient_id or None)
        click.echo(OutputFormatter.format_success(f"HTML 报告已生成: {output}"))
    else:
        # Text 格式输出（默认）
        formatter = OutputFormatter()
        text_output = formatter.format_result(result, patient_id or None)
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(text_output)
            click.echo(OutputFormatter.format_success(f"结果已保存到 {output}"))
        else:
            click.echo(text_output)


# ============================================================
# batch 子命令：批量处理
# ============================================================

@drg_assist.command("batch")
@click.option(
    "--input-file", "-i",
    required=True,
    type=click.Path(exists=True),
    help="输入 CSV 文件路径"
)
@click.option(
    "--output-dir", "-o",
    type=click.Path(),
    default=None,
    help="输出目录（可选，默认在输入文件同目录下创建 output/）"
)
@click.pass_context
def batch(ctx: click.Context, input_file: str, output_dir: Optional[str]) -> None:
    """批量处理 CSV 文件中的病案数据

    读取包含多行病案数据的 CSV 文件，批量执行 DRG 分组，
    并输出分组结果。

    CSV 文件格式（支持多种列名）:
        patient_id, primary_diag, secondary_diags, procedures, age, gender
        P001, J18.9, I10, 31.1, 65, 男

    示例:
        drg-assist batch -i data/sample_medical_records.csv
        drg-assist batch -i data/sample_medical_records.csv -o results/
    """
    input_path = Path(input_file)

    # 确定输出目录
    if output_dir:
        out_dir = Path(output_dir)
    else:
        out_dir = input_path.parent / "output"

    out_dir.mkdir(parents=True, exist_ok=True)

    # 加载数据
    loader = DataLoader()
    try:
        records = loader.load_csv(input_path)
    except FileNotFoundError:
        click.echo(OutputFormatter.format_error(f"文件不存在: {input_path}"), err=True)
        sys.exit(1)

    if not records:
        click.echo(OutputFormatter.format_warning("CSV 文件中没有有效的病案记录"))
        sys.exit(0)

    # 输出格式
    output_format = ctx.obj.output_format

    # 初始化分组器（使用配置中的规则路径）
    mdc_classifier = MDCClassifier()
    adrg_matcher = ADRGMatcher()

    # 如果配置中有自定义规则路径，则加载
    if ctx.obj.config:
        cfg = ctx.obj.config
        data_paths = cfg.data
        base_dir = Path(__file__).parent.parent
        if not Path(data_paths.mdc_rules_csv_path).is_absolute():
            mdc_rules_path = base_dir / data_paths.mdc_rules_csv_path
        else:
            mdc_rules_path = Path(data_paths.mdc_rules_csv_path)
        if not Path(data_paths.adrg_rules_csv_path).is_absolute():
            adrg_rules_path = base_dir / data_paths.adrg_rules_csv_path
        else:
            adrg_rules_path = Path(data_paths.adrg_rules_csv_path)

        if mdc_rules_path.exists():
            mdc_classifier.load_rules(mdc_rules_path)
        if adrg_rules_path.exists():
            adrg_matcher.load_rules(adrg_rules_path)

    grouper = DRGGrouper(mdc_classifier=mdc_classifier, adrg_matcher=adrg_matcher)

    # 批量分组
    results = []
    errors = loader.get_errors()
    logger = logging.getLogger(__name__)

    if errors:
        click.echo(OutputFormatter.format_warning(f"发现 {len(errors)} 条校验错误"))
        for err in errors[:5]:  # 只显示前5条
            click.echo(f"  - {err}")
        if len(errors) > 5:
            click.echo(f"  ... 还有 {len(errors) - 5} 条错误")
        logger.warning(f"CSV 文件中发现 {len(errors)} 条校验错误")

    # 进度显示
    click.echo(f"开始处理 {len(records)} 条病案记录...")
    logger.info(f"开始批量处理 {len(records)} 条病案记录，输入文件: {input_path}")

    # 使用 tqdm 显示进度条
    with tqdm(total=len(records), desc="DRG分组进度", unit="条") as pbar:
        for idx, record in enumerate(records):
            start_time = time.time()

            result = grouper.group(
                primary_diag=record.primary_diag,
                secondary_diags=record.secondary_diags,
                procedures=record.procedures,
            )
            results.append(result)

            # 计算处理耗时
            elapsed = time.time() - start_time

            # 记录日志
            logger.info(
                f"处理完成: patient_id={record.patient_id}, "
                f"primary_diag={record.primary_diag}, "
                f"drg_code={result.drg_code}, drg_name={result.drg_name}, "
                f"confidence={result.confidence}, "
                f"elapsed={elapsed:.3f}s"
            )

            # 更新进度条
            pbar.update(1)
            pbar.set_postfix({
                "当前": record.patient_id or f"记录{idx+1}",
                "DRG": result.drg_code,
                "置信": result.confidence
            })

    # 输出结果
    if output_format == "json":
        output_file = out_dir / "drg_results.json"
        formatter = OutputFormatter()
        patient_ids = [r.patient_id for r in records]
        formatter.export_batch_json(results, str(output_file), patient_ids)
        click.echo(OutputFormatter.format_success(f"JSON 结果已保存到: {output_file}"))
    elif output_format == "html":
        report_gen = HTMLReportGenerator()
        patient_ids = [r.patient_id for r in records]
        report_gen.generate_batch(results, out_dir / "html", patient_ids)
        click.echo(OutputFormatter.format_success(f"HTML 报告已生成到: {out_dir / 'html'}/"))
    else:
        # Text 批量输出
        output_file = out_dir / "drg_results.txt"
        formatter = OutputFormatter()
        patient_ids = [r.patient_id for r in records]
        text_output = formatter.format_batch_results(results, patient_ids)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(text_output)
        click.echo(OutputFormatter.format_success(f"文本结果已保存到: {output_file}"))

    # 统计摘要
    click.echo(f"\n处理完成！共 {len(results)} 条记录:")
    high = sum(1 for r in results if r.confidence == "高")
    medium = sum(1 for r in results if r.confidence == "中")
    low = sum(1 for r in results if r.confidence == "低")
    ambiguous = sum(1 for r in results if r.is_ambiguous)
    click.echo(f"  高置信: {high} | 中置信: {medium} | 低置信: {low}")
    if ambiguous > 0:
        click.echo(OutputFormatter.format_warning(f"其中 {ambiguous} 条存在歧义，建议人工确认"))


# ============================================================
# interactive 子命令：交互式输入
# ============================================================

@drg_assist.command("validate-rules")
@click.option(
    "--adrg-file",
    "-a",
    type=click.Path(exists=True),
    default=None,
    help="ADRG规则文件路径（默认：使用config.yaml中的路径）"
)
@click.option(
    "--mdc-file",
    "-m",
    type=click.Path(exists=True),
    default=None,
    help="MDC规则文件路径（默认：使用config.yaml中的路径）"
)
@click.pass_context
def validate_rules(ctx: click.Context, adrg_file: Optional[str], mdc_file: Optional[str]) -> None:
    """验证规则文件的完整性和冲突

    检查ADRG和MDC规则文件是否存在、格式正确，
    并检测同一手术编码是否匹配多个ADRG的冲突。

    示例:
        drg-assist validate-rules
        drg-assist validate-rules -a data/adrg_rules.csv -m data/mdc_rules.csv
    """
    base_dir = Path(__file__).parent.parent
    adrg_path = None
    mdc_path = None

    if ctx.obj.config:
        cfg = ctx.obj.config
        if adrg_file:
            adrg_path = Path(adrg_file)
        else:
            adrg_path = base_dir / cfg.data.adrg_rules_csv_path

        if mdc_file:
            mdc_path = Path(mdc_file)
        else:
            mdc_path = base_dir / cfg.data.mdc_rules_csv_path
    else:
        adrg_path = Path(adrg_file) if adrg_file else base_dir / "data/adrg_rules.csv"
        mdc_path = Path(mdc_file) if mdc_file else base_dir / "data/mdc_rules.csv"

    click.echo("开始验证规则文件...")

    has_error = False

    # 验证ADRG规则
    if adrg_path and adrg_path.exists():
        click.echo(f"\n检查 ADRG 规则: {adrg_path}")
        matcher = ADRGMatcher()
        is_valid, errors = matcher.validate_rules_file(adrg_path)
        if is_valid:
            click.echo(OutputFormatter.format_success("ADRG 规则文件验证通过"))
        else:
            click.echo(OutputFormatter.format_error("ADRG 规则文件存在以下问题:"))
            for err in errors:
                click.echo(f"  - {err}")
            has_error = True
    else:
        click.echo(OutputFormatter.format_warning(f"ADRG 规则文件不存在: {adrg_path}"))

    # 验证MDC规则
    if mdc_path and mdc_path.exists():
        click.echo(f"\n检查 MDC 规则: {mdc_path}")
        import csv
        try:
            with open(mdc_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                required_cols = {'mdc_code', 'mdc_name', 'icd10_prefixes'}
                if rows:
                    if not required_cols.issubset(rows[0].keys()):
                        click.echo(OutputFormatter.format_error("MDC 规则文件缺少必需列"))
                        has_error = True
                    else:
                        click.echo(OutputFormatter.format_success("MDC 规则文件验证通过"))
                else:
                    click.echo(OutputFormatter.format_warning("MDC 规则文件为空"))
        except Exception as e:
            click.echo(OutputFormatter.format_error(f"MDC 规则文件读取失败: {str(e)}"))
            has_error = True
    else:
        click.echo(OutputFormatter.format_warning(f"MDC 规则文件不存在: {mdc_path}"))

    if has_error:
        sys.exit(1)
    else:
        click.echo("\n" + OutputFormatter.format_success("所有规则文件验证通过！"))


@drg_assist.command("interactive")
@click.pass_context
def interactive(ctx: click.Context) -> None:
    """交互式输入病案数据并进行 DRG 分组

    启动交互式问答，输入病案首页信息并执行分组。
    适合临时查询或演示使用。

    示例:
        drg-assist interactive
    """
    loader = DataLoader()

    # 交互式输入
    record = loader.load_from_cli_input()

    # 执行分组（使用配置中的规则路径）
    mdc_classifier = MDCClassifier()
    adrg_matcher = ADRGMatcher()

    # 如果配置中有自定义规则路径，则加载
    if ctx.obj.config:
        cfg = ctx.obj.config
        data_paths = cfg.data
        base_dir = Path(__file__).parent.parent
        if not Path(data_paths.mdc_rules_csv_path).is_absolute():
            mdc_rules_path = base_dir / data_paths.mdc_rules_csv_path
        else:
            mdc_rules_path = Path(data_paths.mdc_rules_csv_path)
        if not Path(data_paths.adrg_rules_csv_path).is_absolute():
            adrg_rules_path = base_dir / data_paths.adrg_rules_csv_path
        else:
            adrg_rules_path = Path(data_paths.adrg_rules_csv_path)

        if mdc_rules_path.exists():
            mdc_classifier.load_rules(mdc_rules_path)
        if adrg_rules_path.exists():
            adrg_matcher.load_rules(adrg_rules_path)

    grouper = DRGGrouper(mdc_classifier=mdc_classifier, adrg_matcher=adrg_matcher)

    result = grouper.group(
        primary_diag=record.primary_diag,
        secondary_diags=record.secondary_diags,
        procedures=record.procedures,
    )

    # 输出结果
    output_format = ctx.obj.output_format

    # 如果存在歧义，在交互模式下让用户选择
    if result.is_ambiguous and result.candidates:
        formatter = OutputFormatter()
        candidates_output = formatter.format_candidates(result.candidates, record.patient_id)
        click.echo(candidates_output)

        # 提示用户选择
        while True:
            choice_str = click.prompt("请输入候选编号").strip()
            try:
                choice = int(choice_str)
                if 1 <= choice <= len(result.candidates):
                    # 用户选择了某个候选
                    selected_candidate = result.candidates[choice - 1]
                    # 更新结果为选中的候选
                    result = selected_candidate
                    click.echo(OutputFormatter.format_success(f"已选择: {result.drg_code} - {result.drg_name}"))
                    break
                else:
                    click.echo(OutputFormatter.format_warning(f"无效编号，请输入 1-{len(result.candidates)} 之间的数字"))
            except ValueError:
                click.echo(OutputFormatter.format_warning("请输入有效数字"))

    if output_format == "json":
        import json
        from datetime import datetime
        export_data = {
            "patient_id": record.patient_id,
            "primary_diag": record.primary_diag,
            "secondary_diags": record.secondary_diags,
            "procedures": record.procedures,
            "drg_result": result.to_dict(),
            "timestamp": datetime.now().isoformat(),
        }
        click.echo(json.dumps(export_data, ensure_ascii=False, indent=2))
    elif output_format == "html":
        output_file = f"drg_report_{record.patient_id}.html"
        report_gen = HTMLReportGenerator()
        report_gen.generate(result, output_file, patient_id=record.patient_id)
        click.echo(OutputFormatter.format_success(f"HTML 报告已生成: {output_file}"))
    else:
        formatter = OutputFormatter()
        text_output = formatter.format_result(result, record.patient_id)
        click.echo(text_output)

        # 如果存在歧义，提示用户确认
        if result.is_ambiguous:
            click.echo(OutputFormatter.format_warning("存在多个可能的 DRG 组别，建议人工确认"))
            click.echo("按回车键退出...")


# ============================================================
# 入口点
# ============================================================

if __name__ == "__main__":
    drg_assist()
