#!/usr/bin/env python3
"""
============================================================
 Ping Monitor - 网络延迟监控工具
============================================================

【这个程序是干什么的？】
  它是一个网络检测小工具，不停地 ping（网络连通性检查）某个地址，
  每次 ping 都记下"当前时间"，同时显示在屏幕上和保存到日志文件里。

【怎么用？】
  双击 exe，或者打开命令行运行：
    ping_monitor.exe              → 持续 ping 8.8.8.8（谷歌 DNS）
    ping_monitor.exe -t baidu.com → ping 百度
    ping_monitor.exe -c 10        → ping 10 次后自动退出
    ping_monitor.exe -i 2         → 每 2 秒 ping 一次（默认 1 秒）

【输出长什么样？】
  [2026-06-07 12:00:00] OK  8.8.8.8    seq=1    time=11ms   TTL=117
  [2026-06-07 12:00:01] FAIL 8.8.8.8    seq=2    [超时]

  时间  |  成功?  |  目标地址  |  第几次  |  延迟  |  生存时间
"""

# ============================================================
# 第一步：导入 Python 自带的工具箱（不需要额外安装任何东西）
# ============================================================

import argparse    # 用来解析命令行参数（比如 -t、-c、-i 这些）
import logging     # 用来同时往屏幕和文件写日志
import os          # 用来处理文件路径（创建 logs 目录）
import re          # 用来从 ping 返回的文字中提取数字（比如延迟时间）
import subprocess  # 用来在 Python 里执行系统命令（比如 ping 命令）
import sys         # 用来访问 sys.argv（用户启动时输入的命令）
import time        # 用来控制两次 ping 之间的停顿
from dataclasses import dataclass  # 一种简写方式，用来快速定义一个"数据盒子"
from datetime import datetime      # 用来获取当前时间


# ============================================================
# 第二步：定义"一次 ping 的结果"长什么样
# ============================================================
# @dataclass 是 Python 提供的一种简写，意思是：
# 这个类就是用来装数据的，不用写一堆 __init__ 初始化代码。
#
# 你可以把 PingResult 想象成一个"快递包裹"，
# 每次 ping 完，把所有信息打包好扔给调用者。
# ============================================================

@dataclass
class PingResult:
    """
    单次 ping 结果。

    里面装了这些信息：
      timestamp : 这次 ping 是什么时候发生的（精确到秒）
      target    : ping 的是哪个地址（比如 8.8.8.8）
      seq       : 这是第几次 ping（1, 2, 3, ...）
      success   : 这次 ping 成功了吗？True=成功, False=失败
      time_ms   : 延迟多少毫秒？比如 11ms。失败时是 None（空）
      ttl       : TTL（生存时间）。失败时是 None
      error_msg : 如果失败了，失败原因是什么？
    """
    timestamp: datetime    # 时间戳
    target: str            # 目标地址
    seq: int               # 序列号（第几次）
    success: bool          # 是否成功
    time_ms: float | None = None    # 延迟（毫秒），可能为空
    ttl: int | None = None          # TTL，可能为空
    error_msg: str = ""             # 错误信息，默认空字符串


# ============================================================
# 第三步：解析用户输入的命令行参数
# ============================================================
# 比如用户输入了：ping_monitor.exe -t baidu.com -c 10
# 这个函数负责把 -t baidu.com 和 -c 10 提取出来，
# 分别存到 args.target 和 args.count 里面。
# ============================================================

def parse_args() -> argparse.Namespace:
    """
    解析命令行参数。

    返回一个 args 对象，你可以通过 args.target、args.count 等方式取值。
    如果用户没传某个参数，就用等号后面的 default 默认值。
    """
    # 创建一个"参数解析器"
    parser = argparse.ArgumentParser(
        description="Ping Monitor - 网络延迟监控工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        # epilog 是帮助信息末尾显示的示例
        epilog="""\
示例:
  ping_monitor.py                     # 持续 ping 8.8.8.8
  ping_monitor.py -t baidu.com        # ping 百度
  ping_monitor.py -c 10 -i 2         # 每2秒ping一次，共10次
        """,
    )

    # 定义四个参数：-t（目标）、-c（次数）、-i（间隔）、-l（日志目录）
    # default=xxx 表示用户没传时用什么值
    # type=int/float 表示把输入转成整数/小数
    # help 是用户输入 -h 时显示的说明文字
    parser.add_argument("-t", "--target", default="8.8.8.8",
                        help="Ping 目标地址 (默认: 8.8.8.8)")
    parser.add_argument("-c", "--count", type=int, default=0,
                        help="Ping 次数，0=无限 (默认: 0)")
    parser.add_argument("-i", "--interval", type=float, default=1.0,
                        help="Ping 间隔秒数 (默认: 1)")
    parser.add_argument("-l", "--log-dir", default="",
                        help="日志目录 (默认: ./logs/)")

    # parse_args() 负责真正去读 sys.argv（用户输入的命令），然后返回结果
    return parser.parse_args()


# ============================================================
# 第四步：配置日志系统，让日志同时"显示在屏幕"和"写入文件"
# ============================================================
# logging 是 Python 自带的日志模块。
# 我们配置两个"输出通道"（handler）：
#   1. StreamHandler → 输出到控制台（屏幕）
#   2. FileHandler   → 写入到日志文件
# 这样每条日志就会同时出现在两个地方。
# ============================================================

def setup_logger(log_dir: str, target: str) -> logging.Logger:
    """
    配置双输出日志：控制台 + 文件。

    参数:
      log_dir : 日志文件存放在哪个文件夹？
      target  : ping 的目标地址（用来给日志文件名加前缀）

    返回:
      一个 logger 对象，之后调用 logger.info(...) 就会同时输出到屏幕和文件
    """

    # 1. 创建或获取名为 "ping_monitor" 的日志器
    #    logging.getLogger("名字")：如果已存在就获取，不存在就创建
    logger = logging.getLogger("ping_monitor")

    # 2. 设置日志级别为 INFO
    #    INFO 级别会显示普通信息，比它低的 DEBUG 调试信息就不显示了
    logger.setLevel(logging.INFO)

    # 3. 清空已有的输出通道（防止重复配置导致重复输出）
    logger.handlers.clear()

    # ---------- 通道一：输出到控制台（屏幕） ----------
    # StreamHandler 把日志输出到"流"里，sys.stdout 就是标准输出流（屏幕）
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    # 设置格式：只输出消息本身，不输出"[级别] 时间"等额外信息
    console.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(console)

    # ---------- 通道二：输出到日志文件 ----------
    # 如果用户没指定日志目录，默认在当前脚本所在目录下建一个 logs/ 文件夹
    if not log_dir:
        # __file__ 是当前脚本的完整路径
        # os.path.dirname 取所在目录，os.path.abspath 转成绝对路径
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")

    # 创建目录，exist_ok=True 表示如果目录已存在不会报错
    os.makedirs(log_dir, exist_ok=True)

    # 生成日志文件名，格式：ping_{目标地址}_{启动时间}.log
    # 比如：ping_8_8_8_8_20260607_120000.log
    # 把 target 里的点(.)换成下划线(_)，避免文件名出现非法字符
    safe_target = target.replace(".", "_").replace(":", "_")
    log_file = os.path.join(
        log_dir,
        f"ping_{safe_target}_{datetime.now():%Y%m%d_%H%M%S}.log",
    )

    # FileHandler 把日志写入文件
    # encoding="utf-8" 确保中文正常保存
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)

    # 在控制台打印一下日志文件的保存位置
    logger.info(f"[日志文件] {log_file}")

    return logger


# ============================================================
# 第五步：解析 ping 命令返回的文字，提取"延迟时间"和"TTL"
# ============================================================
# Windows 的 ping 命令执行后，会返回类似这样的文字：
#   英文系统：Reply from 8.8.8.8: bytes=32 time=11ms TTL=117
#   中文系统：来自 8.8.8.8 的回复: 字节=32 时间=11ms TTL=117
#
# 我们需要从这段文字中找出 time=11ms（或 时间=11ms）里的 11，
# 以及 TTL=117 里的 117。
# 这里用到了"正则表达式"（re 模块），一种文本匹配的"万能钥匙"。
# ============================================================

def parse_ping_output(output: str) -> tuple[float | None, int | None]:
    """
    解析 ping 命令输出，提取延迟（毫秒）和 TTL。

    参数:
      output : ping 命令返回的完整文字

    返回:
      (time_ms, ttl) 两个值。
      time_ms : 延迟毫秒数，比如 11.5。如果没找到就返回 None
      ttl     : TTL 值，比如 117。如果没找到就返回 None
    """

    # ----- 提取延迟 time_ms -----
    # re.search 在文字中搜索指定模式。r"..." 表示原始字符串（反斜杠不会转义）
    # (?:time|时间)  → 匹配 "time" 或 "时间"
    # [=<]           → 匹配 "=" 或 "<"（有时是 time=11ms，有时是 time<1ms）
    # (\d+\.?\d*)    → 匹配数字，比如 11 或 11.5
    # \s*ms          → 匹配任意空白字符后跟 "ms"
    # re.IGNORECASE  → 忽略大小写
    time_match = re.search(
        r"(?:time|时间)[=<](\d+\.?\d*)\s*ms",
        output,
        re.IGNORECASE,
    )

    # ----- 提取 TTL -----
    # TTL=(\d+)  → 匹配 "TTL=" 后跟数字
    ttl_match = re.search(r"TTL=(\d+)", output, re.IGNORECASE)

    # 如果有匹配结果，把字符串转成数字；否则返回 None
    time_ms = float(time_match.group(1)) if time_match else None
    ttl = int(ttl_match.group(1)) if ttl_match else None

    return time_ms, ttl


# ============================================================
# 第六步：根据 ping 返回的文字判断"失败原因"
# ============================================================
# 当 ping 失败时，Windows 会返回不同的提示，比如：
#   "请求超时。"  → 超时（没收到回复）
#   "找不到主机"  → DNS 解析失败（域名输错了？）
#   "无法访问目标主机" → 目标不可达（网络断了？）
# 这个函数负责从文字里找出对应的错误类型。
# ============================================================

def classify_error(output: str) -> str:
    """
    根据 ping 的输出文字，判断具体是什么错误。

    参数:
      output : ping 返回的文字

    返回:
      错误类型的中文描述，比如 "超时"、"DNS 解析失败"
    """
    # 把输出转成小写，方便后面比较（"超时" 和 "Timeout" 都能匹配）
    output_lower = output.lower()

    # any() 函数：如果列表里任意一个条件成立，就返回 True
    # 这里检查 output 是否包含特定的关键词

    # DNS 解析失败：ping 不认识这个域名
    if any(kw in output_lower for kw in
           ["could not find host", "找不到主机", "找不到", "名称解析"]):
        return "DNS 解析失败"

    # 目标不可达：能到路由器但到不了最终目标
    if any(kw in output_lower for kw in
           ["unreachable", "无法访问", "无法到达"]):
        return "目标不可达"

    # 超时：发出去了但没收到回复
    if any(kw in output_lower for kw in
           ["timed out", "请求超时", "超时"]):
        return "超时"

    # 网络适配器故障：本地网卡出问题了
    if any(kw in output_lower for kw in
           ["一般故障", "general failure"]):
        return "网络适配器故障"

    # TTL 过期：经过的路由器太多了，超过了 TTL 限制
    if "ttl" in output_lower and "reply" not in output_lower:
        return "TTL 过期"

    # 兜底：没识别出具体类型，就统一叫"失败"
    return "失败"


# ============================================================
# 第七步：执行一次 ping 请求
# ============================================================
# subprocess.run() 可以在 Python 里运行外部命令。
# 这里我们运行 Windows 的 ping 命令：
#   ping -n 1 8.8.8.8
# 其中 -n 1 表示只发一次 ping 请求。
# ============================================================

def run_ping(target: str, seq: int) -> PingResult:
    """
    执行一次 ping 请求，返回 PingResult（一次 ping 的结果）。

    参数:
      target : 要 ping 的地址（比如 "8.8.8.8"）
      seq    : 这是第几次 ping（从 1 开始数）

    返回:
      PingResult 对象，里面装了这次 ping 的所有信息
    """
    # 记下开始 ping 的这一刻的时间
    now = datetime.now()

    try:
        # ----- 核心：执行 ping 命令 -----
        # subprocess.run 会运行一个外部程序，等它结束后拿到结果
        # ["ping", "-n", "1", target] 相当于在命令行输入：
        #   ping -n 1 8.8.8.8
        #
        # capture_output=True  → 捕获命令的输出文字（不显示在屏幕上）
        # text=True            → 以文字形式返回（而不是字节）
        # timeout=30           → 最多等 30 秒，超时就报错
        # creationflags=...    → 不弹出命令行黑窗口（对 exe 有用）
        result = subprocess.run(
            ["ping", "-n", "1", target],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        # 合并标准输出和错误输出，去掉首尾空白
        output = (result.stdout + result.stderr).strip()

    # ----- 异常处理：各种可能出错的情况 -----
    except subprocess.TimeoutExpired:
        # ping 命令自己超时了（30秒没返回）
        return PingResult(
            timestamp=now, target=target, seq=seq,
            success=False, error_msg="进程超时",
        )
    except FileNotFoundError:
        # 系统中找不到 ping 这个命令（几乎不会发生）
        return PingResult(
            timestamp=now, target=target, seq=seq,
            success=False, error_msg="找不到 ping 命令",
        )
    except Exception as e:
        # 其他意外错误
        return PingResult(
            timestamp=now, target=target, seq=seq,
            success=False, error_msg=str(e),
        )

    # ----- 判断成功失败 -----
    # Windows 的 ping 命令：返回码 0 表示至少收到了一次回复（成功）
    #                     返回码 1 表示完全没收到回复（失败）
    success = result.returncode == 0

    # 如果成功，从输出文字中提取延迟和 TTL
    # 如果失败，延迟和 TTL 都是 None，但需要知道为什么失败
    time_ms, ttl = parse_ping_output(output) if success else (None, None)
    error_msg = classify_error(output) if not success else ""

    # 把结果打包成 PingResult 对象返回
    return PingResult(
        timestamp=now,
        target=target,
        seq=seq,
        success=success,
        time_ms=time_ms,
        ttl=ttl,
        error_msg=error_msg,
    )


# ============================================================
# 第八步：把一次 ping 的结果格式化成一行文字
# ============================================================
# 格式示例：
#   [2026-06-07 12:00:00] OK  8.8.8.8    seq=1    time=11ms   TTL=117
#   [2026-06-07 12:00:01] FAIL 8.8.8.8   seq=2    [超时]
#
# 注意：所有字符都是 ASCII 范围内的，这样在 GBK 编码的
# Windows 终端里才不会乱码（比如不能用 ✓ 符号）。
# ============================================================

def format_result(result: PingResult) -> str:
    """
    把 PingResult 格式化成一行文字。

    参数:
      result : 一次 ping 的结果

    返回:
      格式化后的字符串，可以直接打印或写日志
    """
    # strftime 是时间格式化函数
    # %Y = 年(4位), %m = 月(2位), %d = 日(2位)
    # %H = 时(24h), %M = 分, %S = 秒
    ts = result.timestamp.strftime("%Y-%m-%d %H:%M:%S")

    if result.success:
        # 成功：显示延迟时间和 TTL
        # 如果 time_ms 是 None（极端情况），显示 "N/A"
        time_str = f"{result.time_ms:.0f}ms" if result.time_ms is not None else "N/A"
        ttl_str = f"TTL={result.ttl}" if result.ttl is not None else ""
        # 20s 表示固定占 20 个字符宽度（左对齐），让输出对齐好看
        # <4d 表示数字占 4 个字符宽度（左对齐）
        # <6s 表示文字占 6 个字符宽度（左对齐）
        return (
            f"[{ts}] OK  {result.target:20s} "
            f"seq={result.seq:<4d}  time={time_str:<6s}  {ttl_str}"
        )
    else:
        # 失败：显示错误类型
        return (
            f"[{ts}] FAIL {result.target:20s} "
            f"seq={result.seq:<4d}  [{result.error_msg}]"
        )


# ============================================================
# 第九步：打印启动时的"欢迎横幅"
# ============================================================

def print_banner(logger: logging.Logger, args: argparse.Namespace):
    """
    在日志开头打印程序的配置信息。

    参数:
      logger : 日志器（同时输出到屏幕和文件）
      args   : 用户传入的参数（目标、次数等）
    """
    # 用等号画一条分割线，长度 60 个字符
    sep = "=" * 60
    # 三引号可以换行写字符串
    banner = f"""
{sep}
  Ping Monitor
  目标:     {args.target}
  次数:     {'无限' if args.count == 0 else f'{args.count} 次'}
  间隔:     {args.interval} 秒
  开始时间: {datetime.now():%Y-%m-%d %H:%M:%S}
{sep}"""
    # logger.info() 会把文字同时发到控制台和文件
    logger.info(banner)


# ============================================================
# 第十步：打印结束时的"统计摘要"
# ============================================================

def print_summary(
    logger: logging.Logger,
    target: str,
    total: int,
    success_count: int,
    fail_count: int,
):
    """
    程序结束时，打印 ping 的统计信息。

    参数:
      logger        : 日志器
      target        : 目标地址
      total         : 总 ping 次数
      success_count : 成功次数
      fail_count    : 失败次数
    """
    # 计算成功/失败百分比。如果 total=0 避免除以零错误
    success_pct = success_count / total * 100 if total > 0 else 0
    fail_pct = fail_count / total * 100 if total > 0 else 0

    sep = "=" * 60
    summary = f"""
{sep}
  Ping 统计
  目标:     {target}
  总次数:   {total}
  成功:     {success_count} ({success_pct:.1f}%)
  失败:     {fail_count} ({fail_pct:.1f}%)
  结束时间: {datetime.now():%Y-%m-%d %H:%M:%S}
{sep}"""
    logger.info(summary)


# ============================================================
# 第十一步：无参数启动时显示帮助信息
# ============================================================
# 如果用户双击 exe 或直接输入 ping_monitor.exe 没带参数，
# 先打印帮助和默认配置，等 3 秒再开始运行。
# ============================================================

def print_defaults():
    """
    无参数启动时，打印帮助信息和默认配置。
    """
    print("=" * 60)
    print("  Ping Monitor - 网络延迟监控工具")
    print("=" * 60)
    print("  未传入任何参数，使用默认配置运行：")
    print(f"    目标:     8.8.8.8")
    print(f"    次数:     无限 (Ctrl+C 停止)")
    print(f"    间隔:     1 秒")
    print(f"    日志目录: ./logs/")
    print()
    print("  可用参数:")
    print("    -t, --target    Ping 目标地址  (默认: 8.8.8.8)")
    print("    -c, --count     Ping 次数      (默认: 0=无限)")
    print("    -i, --interval  Ping 间隔秒数  (默认: 1)")
    print("    -l, --log-dir   日志目录       (默认: ./logs/)")
    print("    -h, --help      显示帮助信息")
    print()
    print("  示例:")
    print("    ping_monitor.exe -t baidu.com -c 10")
    print("    ping_monitor.exe -i 2 -l D:\\logs")
    print("=" * 60)
    print("3 秒后开始运行...")
    # 暂停 3 秒，让用户有时间阅读帮助信息
    time.sleep(3)


# ============================================================
# 第十二步：主函数 —— 程序的"总指挥"
# ============================================================
# main() 是整个程序的核心流程：
#   1. 判断有没有传参数 → 没有就打印帮助
#   2. 解析参数
#   3. 配置日志
#   4. 循环：ping → 等待 → ping → 等待 → ...（直到用户按 Ctrl+C 或达到指定次数）
#   5. 打印统计摘要
# ============================================================

def main():
    """程序的主入口。整个流程的控制中心。"""

    # ----- 判断用户是否传了参数 -----
    # sys.argv 是"命令行参数列表"
    # sys.argv[0] 是程序本身的名字（比如 ping_monitor.exe）
    # 如果列表长度只有 1，说明用户没传任何参数
    if len(sys.argv) == 1:
        print_defaults()

    # ----- 解析参数 -----
    # args 是一个对象，可以像 args.target 这样取值
    args = parse_args()

    # ----- 配置日志 -----
    logger = setup_logger(args.log_dir, args.target)

    # ----- 打印启动横幅 -----
    print_banner(logger, args)

    # ----- 初始化计数器 -----
    seq = 0             # 记录当前是第几次 ping
    success_count = 0   # 成功次数
    fail_count = 0      # 失败次数

    try:
        # ----- 主循环：不停地 ping -----
        # while True 是"无限循环"，直到被 break 或 Ctrl+C 打断
        while True:
            seq += 1  # 每循环一次，序列号加 1

            # 执行一次 ping
            result = run_ping(args.target, seq)

            # 统计成功/失败
            if result.success:
                success_count += 1
            else:
                fail_count += 1

            # 把结果写到日志（同时显示在屏幕和写入文件）
            logger.info(format_result(result))

            # 如果指定了次数（-c 参数），达到次数就退出循环
            if args.count > 0 and seq >= args.count:
                break

            # 等待指定的间隔秒数后再进行下一次 ping
            time.sleep(args.interval)

    # ----- 捕获 Ctrl+C -----
    # 用户在键盘上按 Ctrl+C 会触发 KeyboardInterrupt 异常
    # 我们捕获它，而不是让程序直接崩溃
    except KeyboardInterrupt:
        logger.info("\n[用户中断]")

    # ----- 无论正常退出还是中断，最后都打印统计 -----
    # finally 的意思是：不管 try 里发生了什么（正常结束/异常），都执行这里
    finally:
        total = success_count + fail_count
        if total > 0:
            print_summary(logger, args.target, total, success_count, fail_count)


# ============================================================
# 最后：告诉 Python 从哪里启动程序
# ============================================================
# 在 Python 里，每个文件都是一个"模块"。
# __name__ 是这个模块的名字。
# 当你直接运行这个 .py 文件时，__name__ 会被设为 "__main__"。
# 当别的文件 import 它时，__name__ 就是模块名（"ping_monitor"）。
#
# 所以这一行的意思是：
#   "如果我是被直接运行的，就从 main() 开始执行。"
# 这样做的好处是：别人 import 这个文件时不会自动运行 main()。
# ============================================================

if __name__ == "__main__":
    main()
