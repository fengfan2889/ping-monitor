# Ping Monitor

网络延迟监控工具，带时间戳输出，同时记录到控制台和日志文件。

## 使用

```bash
# 持续 ping（默认 8.8.8.8）
ping_monitor.exe

# ping 指定目标
ping_monitor.exe -t baidu.com

# ping 10 次后退出
ping_monitor.exe -c 10

# 每 2 秒 ping 一次
ping_monitor.exe -i 2

# 自定义日志目录
ping_monitor.exe -l D:\logs
```

## 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-t, --target` | Ping 目标地址 | 8.8.8.8 |
| `-c, --count` | Ping 次数，0=无限 | 0 |
| `-i, --interval` | Ping 间隔秒数 | 1 |
| `-l, --log-dir` | 日志目录 | ./logs/ |

## 输出示例

```
[2026-06-07 12:00:00] OK  8.8.8.8              seq=1     time=11ms   TTL=117
[2026-06-07 12:00:01] OK  8.8.8.8              seq=2     time=10ms   TTL=117
[2026-06-07 12:00:02] FAIL 8.8.8.8             seq=3     [超时]
```

## 打包

```bash
python -m PyInstaller --onefile --console ping_monitor.py
```

exe 生成在 `dist/ping_monitor.exe`，可脱离 Python 环境独立运行。
