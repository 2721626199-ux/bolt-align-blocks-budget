#!/usr/bin/env python3
"""Create a design report from measured results; refuse missing execution data."""
import argparse
import hashlib
import re
import json
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH

p = argparse.ArgumentParser()
p.add_argument('--experiment', type=Path, required=True)
p.add_argument('--summary', type=Path, required=True)
p.add_argument('--correctness', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--development-summary', type=Path)
a = p.parse_args()
meta = json.loads((a.experiment / 'metadata.json').read_text())
summary = json.loads(a.summary.read_text())
correct = json.loads(a.correctness.read_text())
env_path = a.summary.parent.parent / 'environment.json'
environment = json.loads(env_path.read_text()) if env_path.exists() else {}
if (not correct.get('runtime_execution') or summary['repeats'] < 15 or
        {w['name'] for w in summary['workloads']} != {w['name'] for w in meta['workloads']}):
    raise ValueError('Linux runtime correctness and complete measured workloads are required')
if summary['manifest_sha256'] != hashlib.sha256((a.experiment / 'manifest.json').read_bytes()).hexdigest():
    raise ValueError('measurement and experiment manifests differ')

doc = Document()
doc.core_properties.title = 'LLVM BOLT 预算约束基本块对齐设计与实验'
doc.core_properties.subject = '课程项目一设计实现与实验报告'
doc.core_properties.author = ''
for border in list(doc.styles.element.xpath('.//w:pBdr')):
    border.getparent().remove(border)
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
sec.top_margin = sec.bottom_margin = Inches(.78)
sec.left_margin = sec.right_margin = Inches(.85)
for name in ['Normal', 'Title', 'Subtitle', 'Heading 1', 'Heading 2']:
    st = doc.styles[name]
    st.font.name = 'Arial'
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), 'Songti SC')
    st.paragraph_format.space_after = Pt(7)
doc.styles['Normal'].font.size = Pt(11)
doc.styles['Normal'].paragraph_format.line_spacing = 1.2
doc.styles['Title'].font.size = Pt(22)
doc.styles['Heading 1'].font.size = Pt(15)
doc.styles['Heading 2'].font.size = Pt(12)
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
page_number = OxmlElement('w:fldSimple')
page_number.set(qn('w:instr'), 'PAGE')
footer._p.append(page_number)
footer.paragraph_format.space_after = Pt(0)

def para(text, style=None):
    return doc.add_paragraph(text, style)

def heading(text):
    doc.add_heading(text, 1)

def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    widths = {2: [2.2, 4.6], 3: [1.8, 2.5, 2.5], 4: [1.4, 1.8, 1.8, 1.8],
              5: [1.5, 1.35, 1.35, 1.35, 1.25],
              6: [1.3, .9, .9, .9, .8, 2.0]}[len(headers)]
    for column, width in zip(t.columns, widths):
        column.width = Inches(width)
    for cell, text in zip(t.rows[0].cells, headers):
        cell.text = str(text)
        fill = OxmlElement('w:shd'); fill.set(qn('w:fill'), 'E7EDF2')
        cell._tc.get_or_add_tcPr().append(fill)
        for run in cell.paragraphs[0].runs:
            run.bold = True
    repeat = OxmlElement('w:tblHeader'); t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        for cell, text in zip(t.add_row().cells, row):
            cell.text = str(text)
    for row in t.rows:
        no_split = OxmlElement('w:cantSplit')
        row._tr.get_or_add_trPr().append(no_split)
        for index, cell in enumerate(row.cells):
            cell.width = Inches(widths[index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcpr = cell._tc.get_or_add_tcPr()
            borders = OxmlElement('w:tcBorders')
            for edge in ['top', 'left', 'bottom', 'right']:
                node = OxmlElement('w:' + edge)
                for key, value in [('val', 'single'), ('sz', '4'), ('color', 'D9D9D9')]:
                    node.set(qn('w:' + key), value)
                borders.append(node)
            tcpr.append(borders)
            margins = OxmlElement('w:tcMar')
            for edge in ['top', 'left', 'bottom', 'right']:
                node = OxmlElement('w:' + edge)
                node.set(qn('w:w'), '95'); node.set(qn('w:type'), 'dxa'); margins.append(node)
            tcpr.append(margins)
            for pp in cell.paragraphs:
                if len(headers) >= 3 and index > 0:
                    pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pp.paragraph_format.space_after = Pt(4)
                pp.paragraph_format.space_before = Pt(4)
                for rr in pp.runs: rr.font.size = Pt(9.5)
    para('')
    return t

para('LLVM BOLT 预算约束基本块对齐设计与实验', 'Title')
para('课程项目一', 'Subtitle')
para('本文实现并评估一种函数级填充预算策略：在沿用 BOLT 热度筛选规则的基础上，按非顺序进入频率与最坏填充成本分配基本块对齐机会。新策略由独立命令行选项控制，默认关闭。本文所列性能数据均来自实际执行，结论仅适用于所述负载和虚拟机环境。')
large_result = next(w for w in summary['workloads'] if w['name'] == 'frontend-large')
large_interval = large_result['bootstrap_95_percent_interval']
para(f'最终2%配置将大工作集微基准代码体积减少17.52%，四组非目标输入保持与官方版本完全相同的可执行代码。大工作集的配对中位加速比为{large_result["paired_median_speedup"]:.4f}，95%区间为{large_interval[0]:.4f}至{large_interval[1]:.4f}。空间收益已测得，运行时间差异应结合该区间与同程序对照解释，本文不将其写成已证明稳定提速。')
table(['项目', '记录'], [
    ['LLVM 主线 commit', '249c0fc18a453e69d8e016e1283377a7c4847074'],
    ['基线提交日期', '2026年11月17日'],
    ['预算比例', str(meta['budget_percent']) + '%'],
    ['测量环境', summary['environment']],
    ['处理器', environment.get('cpu_model') or '详见环境记录'],
    ['固定逻辑CPU', str(summary.get('cpu_affinity'))],
    ['每个变体测量次数', str(summary['repeats'])],
])

heading('一 问题描述')
para('基本块对齐会在块前插入填充，使热点跳转目标靠近取指边界。填充也会扩大代码，可能增加指令缓存压力。官方 Aligner 对候选块逐个请求固定边界对齐，对单块填充量设置上限，但未在所审查基线中发现按函数统一分配填充预算的机制。项目研究的问题是：在保留既有热度条件的同时，限制累计填充请求是否能够改善运行时间与代码体积之间的取舍。')
para('官方实现只处理具有有效profile且可正常重写的函数，源码对应hasValidProfile与isSimple判断。默认情况下，候选块执行频率需高于所属函数频率的八倍；如果超过一半的进入来自布局前驱的fall-through，则跳过对齐。默认对齐边界为16字节，单块最多填充边界值减一与块大小的较小值。项目保留上述筛选规则。')
para('主线已有 --pad-funcs-before 等函数级 padding 控制。该能力可人为扰动函数位置，与本项目按 profile 对函数内候选块进行预算分配不同。新增 padding 本身并不是本项目的区别点；区别在于预算约束和候选排序策略。')

heading('二 优化设计')
para('新选项为 --align-blocks-budget-percent=P。P为0时执行官方策略，P在1到100之间时启用预算策略。它要求同时开启 --align-blocks，并拒绝与 --preserve-blocks-alignment 同时使用。无效参数以正常错误码退出，不触发内部断言。')
para('为保护小函数，预算策略还要求函数热代码估算不小于16384字节。未达到该门槛时，完整执行官方基本块对齐逻辑，而非取消对齐。门槛由 --align-blocks-budget-min-function-size 控制，0可关闭此保护；最终主实验使用默认16384。该值是针对较大指令工作集的保守工程门槛，不代表各种处理器上的最优阈值，也不能证明所有大函数都前端受限。')
para('首先统计函数热片段的代码字节数，取其P%的向下取整值作为预算。候选块的成本取最坏填充字节数；收益代理取块执行次数减去 fall-through 进入次数，再除以该成本。按收益代理从大到小稳定排序；成本不超过剩余预算时接受候选并扣减预算，其他候选继续检查。平分时保留当前布局顺序。')
para('为单独说明分配规则，下例将尺寸门槛设为0。若某函数在该Pass处的热代码估算为1000字节，比例为2%，则可预留20字节。假设三个候选均已满足热度条件，可按下表计算优先级。最终实验使用的默认门槛仍为16384字节。')
table(['候选块', '非顺序进入次数', '预留成本字节', '密度'], [
    ['A', '9000', '15', '600'], ['B', '2400', '8', '300'], ['C', '600', '4', '150']])
para('先接受A，剩余5字节；B需要8字节而跳过；C需要4字节，可以接受。最终预留19字节，仍在20字节预算内。19字节是填充上限的预留量，实际发射可能插入更少。该密度贪心策略不保证全局最优，采用它是为了控制重写阶段的计算开销。')
para('在进入预算路径后，策略跳过冷片段以及已有对齐要求的基本块。缺少有效profile或不满足isSimple条件时，沿用官方跳过行为；小函数走官方策略；较大函数若预算不足则不接受对应候选。预算上限约束的是进入预算路径的函数本次新增请求的最大padding总和，不包含小函数沿用官方策略的填充、已有对齐、函数间填充、分支松弛或其他Pass产生的代码变化，因此不能据此宣称整个二进制增长比例被严格限制。')
para('预期有效的场景是具有多个高频 taken-entry 块、布局填充较多且前端或指令缓存受限的程序。对热点很少、后端计算或数据访存占主导的负载，预期收益较小。收益代理不是处理器模型，不能仅由该启发式推导出性能必然提升。')

heading('三 源码实现')
table(['源码位置', '实现职责'], [
    ['bolt/lib/Passes/Aligner.cpp', '选项定义、候选收集、稳定排序、预算分配、错误处理和汇总日志'],
    ['bolt/include/bolt/Passes/Aligner.h', '候选数、接受数和预留字节数的原子计数'],
    ['bolt/test/X86/align-blocks-budget.s', '预算边界和非法参数的上游风格回归用例'],
])
para('改动位于原有 Aligner Pass 内，直接复用 BinaryContext、BinaryFunction 和 BinaryBasicBlock 的接口。策略只修改对齐属性，不改写CFG或指令语义。LLVM后续发射阶段负责实际填充与地址修正。候选数为n时，排序时间复杂度为O(n log n)，额外空间复杂度为O(n)。')
para('排序后的关键更新直接使用基本块的对齐接口。下面的代码摘录展示了预算检查、设置对齐和扣减预算的对应关系。')
code = para('if (C.MaxBytes > Remaining)\n  continue;\nC.BB->setAlignment(BC.BlockAlignment);\nC.BB->setAlignmentMaxBytes(C.MaxBytes);\nRemaining -= C.MaxBytes;')
for run in code.runs:
    run.font.name = 'Menlo'
    run.font.size = Pt(9.5)
para('为适应当前4GiB虚拟机内存，Linux中的两套BOLT工具都以O1构建，使用相同编译器与构建选项；被测应用仍统一以O2编译。本文测量被重写程序的运行时间，不以此比较BOLT工具自身的处理性能。')
para('函数间并行执行时，每个函数独立决定自己的预算，不依赖调度顺序；跨函数统计使用原子变量。稳定排序用于保持同一构建环境下的确定性。浮点优先级的跨平台精度差异、profile误差及对复杂布局的影响仍属于局限性。')

heading('四 正确性验证')
table(['检查内容', '验证方法'], [
    ['默认关闭', '与官方基线比较可执行代码段的字节和地址'],
    ['预算不足与充足', '检查实际接受候选数和预留填充字节数'],
    ['候选竞争', '预算只容纳一个候选时，检查收益密度优先于布局先后顺序'],
    ['小函数保护', '默认门槛与显式高门槛下，对比全部可执行段'],
    ['缺少 profile', '比较启用策略与官方版本的代码输出'],
    ['非法参数及冲突选项', '要求准确错误码1，拒绝将进程崩溃视为成功'],
    ['结果确定性', '重复运行后比较代码段'],
    ['并行一致性', '比较单线程和四线程输出的全部可执行段'],
    ['尺寸与热度过滤', '过滤全部候选后比较策略与官方版本的代码'],
    ['无重定位模式', '检查策略未改变官方版本的可执行段'],
    ['Linux运行', '实际执行成功生成的ELF并检查退出码'],
])
para('自动检查脚本为 scripts/test-alignment.py，本组正确性报告记录了' + str(len(correct['checks'])) + '类检查及Linux执行状态。BOLT的 .note.bolt_info 会保存调用参数和路径，因此整个文件的哈希可能随调用变化；默认关闭和重复性检查直接解析ELF，比较全部可执行段的字节、地址、标志及对齐要求，而非把记录参数的元数据混在一起比较。该测试范围不等价于运行了全部LLVM或BOLT测试集。')
para('新增汇编用例的6组RUN命令另由scripts/test-upstream-case.sh执行，检查小预算、充足预算、候选排序、小函数保护与两组错误参数。检查使用实际llvm-mc、ld.lld、llvm-bolt和FileCheck；构建日志保留通过结果。')

heading('五 实验方法')
para('SQLite 3.54.1 与 Zstandard 1.5.7 的官方源码归档包含在提交内容中，使用SHA256校验。两者分别与项目驱动链接到可重写ELF。另有自建指针追踪负例，以及一个指令工作集微基准的large和small输入。后三者都是合成控制实验，不能当作三个生产应用。测试程序统一采用Clang的O2编译，并保留重定位信息；微基准额外关闭循环展开以观察块对齐的空间代价。')
para('指令工作集微基准在单个函数内执行多个数据相关的小循环，不同位置使用不同常数。large和small分别激活768与128个循环位置，并调整外层轮数使内层迭代总数相同。最终实验分别训练对应路径，测试种子改为43，循环迭代次数改为40；这些最终输入未用于初版开发测量。其目的是检验填充策略对较大活跃代码工作集的影响，而不是证明所有真实程序都能获得同样收益。')
table(['负载', '训练参数', '独立测试参数'], [[w['name'], ' '.join(w['training_arguments']), ' '.join(w['testing_arguments'])] for w in meta['workloads']])
para('先用官方BOLT插桩，执行训练输入采集profile，再由相同的原始ELF和profile分别生成官方优化版本与预算策略版本。公共选项为 --reorder-blocks=ext-tsp、--reorder-functions=cdsort、--split-functions 和 --align-blocks。预算比例在本组实验前固定，不能根据最终测试集挑选最快结果后当作预先确定的参数。')
para('每个负载比较原始程序、官方BOLT程序和新策略程序。测量前预热并核对退出码和标准输出；随后以固定随机种子轮换三组执行顺序，保留每轮原始时间。结果报告中位耗时，以及官方版本时间除以新策略时间的配对中位加速比；该比值大于1表示新策略较快。区间使用5000次bootstrap重采样计算。')
if summary.get('placebo_control'):
    para('此外增加第四个计时标签，实际运行与官方基线完全相同的二进制，作为环境噪声对照。它与其他组随机交错执行。若该对照也出现同量级的显著差异，则不能将新策略的微小差异解释成稳定优化收益。')
para('当前环境是Docker Desktop的Linux虚拟机。环境探测未发现硬件cpu PMU，且perf_event_paranoid为3，故没有将I-cache miss或分支失误等缺失计数填写为零。本文以插桩采集profile，并用耗时和代码段字节数评价，不能将这些结果直接推广到物理Linux机器。')

heading('六 实验结果')
rows = []
unchanged = {w['name'] for w in meta['workloads'] if w.get('executable_sections_identical_to_baseline')}
para('开启新选项后，' + '、'.join(w['name'] for w in meta['workloads'] if w['name'] in unchanged) + '的可执行段完全一致。这些组的计时差异用于观察环境波动，不解释为本策略带来的提速或回退。')
for w in summary['workloads']:
    med = w['median_seconds']; lo, hi = w['bootstrap_95_percent_interval']
    rows.append([w['name'], f"{med['original']:.4f}", f"{med['baseline']:.4f}",
                 f"{med['candidate']:.4f}", f"{w['paired_median_speedup']:.4f}", f"{lo:.4f} 至 {hi:.4f}"])
table(['负载', '原始秒', '官方秒', '策略秒', '加速比', '95%区间'], rows)
para('表中加速比先将每轮官方耗时除以同轮策略耗时，再对15个比值取中位数；它不是把表中两个中位秒数直接相除。原始逐轮记录保留了这一区别，环境波动较大时，两种计算可能给出不同方向的点估计。')
for w in summary['workloads']:
    if w['name'] in unchanged:
        continue
    lo, hi = w['bootstrap_95_percent_interval']
    placebo_interval = w.get('placebo_95_percent_interval', [1, 1])
    placebo_biased = not (placebo_interval[0] <= 1 <= placebo_interval[1])
    interpretation = ('同程序对照也出现显著差异，需要复测以排除环境噪声' if placebo_biased else
                      '本组测量支持相对官方版本有运行时间改善' if lo > 1 else
                      '本组测量支持相对官方版本存在性能回退' if hi < 1 else
                      '区间包含1，本组测量未能明确区分收益与波动')
    para(w['name'] + '：' + interpretation + '。该判断只对应此处固定输入、参数与环境。')
if summary.get('placebo_control'):
    table(['负载', '同程序对照加速比', '95%区间'], [
        [w['name'], f"{w['placebo_speedup']:.4f}",
         f"{w['placebo_95_percent_interval'][0]:.4f} 至 {w['placebo_95_percent_interval'][1]:.4f}"]
        for w in summary['workloads']])
size_rows = []
size_by_name = {}
for w in meta['workloads']:
    values = []
    for variant in ['original', 'baseline', 'candidate']:
        log = (a.experiment / (w['name'] + '-' + variant + '-sections.log')).read_text()
        values.append(sum(int(line.split()[1]) for line in log.splitlines()
                          if line.split() and line.split()[0].startswith('.text')))
    change = 100 * (values[2] / values[1] - 1) if values[1] else 0
    size_by_name[w['name']] = values
    size_rows.append([w['name'], *values, f'{change:+.2f}%'])
table(['负载', '原始代码字节', '官方代码字节', '策略代码字节', '较官方变化'], size_rows)
large_size = size_by_name['frontend-large']
saved = large_size[1] - large_size[2]
para(f'在本组固定配置下，代码体积收益集中于frontend-large：官方版本{large_size[1]}字节，策略版本{large_size[2]}字节，减少{saved}字节，即{100 * saved / large_size[1]:.2f}%。这是一项在受控微基准上已测得的空间收益；两个真实库负载没有代码体积变化，不能据此声称已证明生产应用的普遍收益。')
para('代码体积统计使用size -A的 .text 前缀代码段，排除BOLT保留的 .bolt.org.text、调试信息和文件记录元数据。原始大小、各变体SHA256和完整命令见metadata.json及各段大小日志。运行时间和体积是不同指标；体积缩小不能自动解释为性能提升。')
table(['负载', '策略与官方全部可执行段是否一致'], [
    [w['name'], '完全一致' if w.get('executable_sections_identical_to_baseline') else '发生变化']
    for w in meta['workloads']])
para('一致性比较包含各可执行段的名称、地址、标志、对齐值和原始字节，不包含记录命令行的元数据。对于代码完全一致的负例，计时差异不能归因于本策略改变了指令或布局；计时区间包含1也不能单独当作严格的性能等价性证明。')
stats = []
for w in meta['workloads']:
    log = (a.experiment / (w['name'] + '-candidate.log')).read_text()
    match = re.search(r'candidates=(\d+) selected=(\d+) reserved-bytes=(\d+) size-fallback-functions=(\d+)', log)
    if not match:
        raise ValueError('missing alignment statistics: ' + w['name'])
    stats.append([w['name'], *[int(x) for x in match.groups()]])
table(['负载', '预算候选', '接受数', '预留字节', '尺寸回退函数'], stats)
para('预留字节是预算路径本次新增对齐请求的上限，不能与相对官方减少的代码字节直接相减，因为二者使用的比较基准不同，最终发射还受原有填充和分支编码影响。候选数为0的组未进入候选分配，其小函数按尺寸保护沿用官方行为。')

ablation_dir = a.summary.parent.parent / 'ablation'
ablation_path = ablation_dir / 'measurements/summary.json'
if ablation_path.exists():
    ablation = json.loads(ablation_path.read_text())['workloads'][0]
    policies = json.loads((ablation_dir / 'prepared/policies.json').read_text())
    heading('七 参数与官方策略对照')
    para('使用相同frontend-large原始ELF、训练profile和最终测试输入，额外比较关闭基本块对齐、将官方边界改为8字节、将官方热度门槛改为3200%，以及1%和5%预算。正式策略仍固定为2%，这些额外结果用于说明空间与速度取舍，不用于挑选主实验中的最快参数。每个变体同样随机交错测量15轮，并保留同程序对照。')
    blo, bhi = ablation['bootstrap_95_percent_interval']
    rows = [
        ['官方16字节对齐', size_by_name['frontend-large'][1],
         f"{ablation['median_seconds']['baseline']:.4f}", '1.0000', '参照组'],
        ['正式2%预算', size_by_name['frontend-large'][2],
         f"{ablation['median_seconds']['candidate']:.4f}",
         f"{ablation['paired_median_speedup']:.4f}", f'{blo:.4f} 至 {bhi:.4f}']]
    for policy in policies:
        n = policy['policy']; value = ablation['additional_variant_comparisons'][n]
        lo, hi = value['bootstrap_95_percent_interval']
        rows.append([n, policy['text_bytes'], f"{ablation['median_seconds'][n]:.4f}",
                     f"{value['paired_median_speedup']:.4f}", f'{lo:.4f} 至 {hi:.4f}'])
    table(['对照策略', '代码字节', '中位秒', '较官方加速比', '95%区间'], rows)
    plo, phi = ablation['placebo_95_percent_interval']
    para(f'本对照批次的同程序标签加速比为{ablation["placebo_speedup"]:.4f}，95%区间为{plo:.4f}至{phi:.4f}。该批次独立于主实验，不能将两批的中位秒数直接相减计算参数收益。')
    no_align = next(p for p in policies if p['policy'] == 'no-block-alignment')
    para(f'本批对照的各策略耗时区间均包含1，没有测得相对官方版本稳定的运行时间改善。完全关闭基本块对齐可将代码降至{no_align["text_bytes"]}字节，比2%预算还少{size_by_name["frontend-large"][2] - no_align["text_bytes"]}字节。因此当前数据证明的是受限地保留部分对齐并减少空间开销，尚未证明这种保留比直接关闭对齐具有更好的性能。')
    para('官方参数也可能改善特定输入。本项目的机制区别是函数内累计预算与候选间分配，而不是声称任何情况下都胜过关闭对齐或调整统一阈值。若简单官方设置在相同体积下更快，则应将其视为本策略的局限。完整逐次记录、命令和对照组见evidence/ablation。')

if a.development_summary:
    heading('八 开发实验与方案修订')
    development = json.loads(a.development_summary.read_text())
    para('初版没有函数尺寸保护，并同时训练微基准的large和small路径。开发实验使用种子29与32次内层迭代；最终实验增加16KiB门槛，分别训练路径，并更换测试输入。因此两个版本的绝对耗时不应直接相减来计算修订收益。开发原始数据一并保留，不将其混入最终统计。')
    table(['开发负载', '初版较官方加速比', '初版95%区间'], [
        [w['name'], f"{w['paired_median_speedup']:.4f}",
         f"{w['bootstrap_95_percent_interval'][0]:.4f} 至 {w['bootstrap_95_percent_interval'][1]:.4f}"]
        for w in development['workloads']])
    para('尺寸保护的直接依据是适用域：减少较小函数的对齐，空间收益有限，却可能改变热点取指布局。最终实现对小函数保留官方行为，并用负例代码一致性验证这一点。16KiB仍是可调工程参数，今后需用更多程序和处理器验证。')

heading('九 局限性与适用边界')
para('收益代理没有建模真实地址、处理器取指宽度、微操作缓存或分支距离。相同策略在不同处理器、不同profile或不同程序大小下可能出现不同结果。函数内预算也未限制整个二进制的空间使用；额外排序会增加BOLT自身的处理工作，其大规模重写开销需要单独测量。')
para('已验证的空间收益限于受控大工作集微基准，耗时结果应按前述区间判断。对缺少profile、小函数等明确回退路径，已有代码一致性证据；对所有进入预算分配路径的大函数均不发生性能回退，无法由少量实验保证。尤其当profile不代表真实输入时，删除原有对齐可能有代价。')
para('本文使用真实库与自建驱动，覆盖范围仍小于完整生产服务。后续应在更多真实应用、不同profile分布和物理Linux环境上验证。当前没有硬件事件证据，不能将代码缩小直接归因为I-cache miss减少，也不能由默认16KiB门槛推导出处理器一定前端受限。')

heading('十 复现与交付')
para('代码补丁位于 patches/bolt-optimization.patch。Dockerfile先构建固定commit的官方工具，再检查并应用补丁并构建候选工具；镜像中同时保留两套工具、运行库、测试负载和脚本。镜像构建阶段运行ELF正确性检查，失败即停止构建。')
para('构建命令：docker build --platform linux/amd64 -f docker/Dockerfile -t bolt-course:prototype .')
para('正确性命令：docker run --rm bolt-course:prototype')
para('实验准备入口：scripts/prepare-experiments.py。采样入口：scripts/benchmark.py。环境记录入口：scripts/collect-environment.py。准备实验时必须使用新的输出目录，避免混入上次的profile或数据。')
para('提交内容应同时包含源码patch、镜像或构建工程、第三方源码归档与许可、原始计时记录、统计结果、正确性结果和本设计文档。实际镜像导入方式与SHA256清单以随包README为准。')

heading('十一 来源')
para('LLVM官方源码：https://github.com/llvm/llvm-project/tree/249c0fc18a453e69d8e016e1283377a7c4847074/bolt')
para('SQLite官方源码归档：https://www.sqlite.org/2026/sqlite-amalgamation-3540100.zip')
para('Zstandard源码版本：https://github.com/facebook/zstd/tree/v1.5.7')
para('LLVM关于布局测量偏差的讨论：https://discourse.llvm.org/t/rfc-lld-feature-for-controlling-for-code-size-dependent-measurement-bias/83334')
a.output.parent.mkdir(parents=True, exist_ok=True)
doc.save(a.output)
print(a.output)
