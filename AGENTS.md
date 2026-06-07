# Ping Monitor 项目开发规则

## 文档维护规则

### 开发日志更新（每次开发必须）
每次开发会话结束时，必须更新 `doc/开发日志.md`：
1. 在文件末尾添加新的开发记录
2. 记录日期时间、任务目标、文件变更、当前状态
3. 如有阻塞问题，在备注中说明

### 设计文档更新（架构变更时）
当发生以下情况时更新 `doc/设计文档.md`：
- 新增/删除核心模块
- 技术栈变更
- 架构调整
- 关键决策变更

### 开发计划更新（任务状态变更时）
当任务完成或计划调整时更新 `doc/开发计划.md`：
- 标记已完成任务
- 调整优先级
- 添加新任务

## 使用说明

```bash
# 持续 ping（默认 8.8.8.8）
python ping_monitor.py

# ping 指定目标
python ping_monitor.py -t baidu.com

# ping 10 次后退出
python ping_monitor.py -c 10

# 每 2 秒 ping 一次
python ping_monitor.py -i 2

# 自定义日志目录
python ping_monitor.py -l D:\logs
```

## 日志规范

**记录错误时必须包含 context**：
- 使用 `logger.exception()` 或 `logger.error(msg, exc_info=True)` 记录异常
- 开发日志中记录错误时，必须说明上下文

## 输出示例

```
[2026-06-07 12:00:00] ✓  8.8.8.8              seq=1     time=11ms   TTL=117
[2026-06-07 12:00:01] ✓  8.8.8.8              seq=2     time=10ms   TTL=117
[2026-06-07 12:00:02] ✗  8.8.8.8              seq=3     [超时]
```
