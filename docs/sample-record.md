# 试运行每日巡检记录（示例 · 虚构数据）

> 本文件是 `docs/inspection-checklist.md` 的**一次完整填写示例**，用于演示「每项都有结果与证据、异常项均关联问题单」的记录口径。
> 记录中的企业、联系人、手机号、反馈与问题单**全部为虚构演练数据**（企业名以「虚构」开头，手机号使用 139 开头的虚构号段（139****0000），邮箱域名为 example.invalid），不对应任何真实客户或个人信息。

## 0. 记录头

| 字段 | 内容 |
| --- | --- |
| 巡检日期 | 2026-12-13（统计口径日 D-1 = 2026-12-12） |
| 班次 / 值班员 | 白班 / 虚构值班员 A（巡检账号 `inspect01`，只读角色 inspector） |
| 巡检表版本 | 22 项版（F01–F06、D01–D05、P01–P07、Q01–Q04） |
| 环境 | 试运行环境 trial-01，PostgreSQL 16.16，应用版本 trial-2026.12.12 |
| 起止时间 | 09:30–09:57，用时 27 分钟（预算 28.5 分钟，上限 30 分钟） |
| 结论 | 22 项全部执行完毕：**18 项正常、4 项异常**，4 张问题单当日开出，无 P0 |

## 1. 逐项结果

| 编号 | 巡检项 | 结果 | 实测值 | 证据 | 关联问题单 |
| --- | --- | --- | --- | --- | --- |
| F01 | 登录链路 | 正常 | http=200，下发 token，role=inspector，4.8 ms | evidence/smoke.log [F01] | — |
| F02 | 会员搜索 | 正常 | http=200，命中 3 条，首条「虚构会员企业01」，2.2 ms，无跨 org 数据 | evidence/smoke.log [F02] | — |
| F03 | 活动报名 | 正常 | 首次 200 且 seats_left 42→41；重复提交 409 duplicate_registration，未重复扣减；5.0 ms | evidence/smoke.log [F03] | — |
| F04 | 商机状态流转 | 正常 | 新建→跟进→洽谈 均 200；成交后再回退 409 terminal_state；stage_history 3 条可查；36.5 ms | evidence/smoke.log [F04] | — |
| F05 | 小程序首页加载 | 正常 | http=200，5 个模块齐全（活动预告、会员服务、资源对接、政策速递、我的），3.3 ms | evidence/smoke.log [F05] | — |
| F06 | 驾驶舱 KPI | 正常 | http=200，6 张 KPI 卡均非空，2.9 ms | evidence/smoke.log [F06] | — |
| D01 | 新增会员企业缺统一社会信用代码 | **异常** | 前一日新增 8 家：缺信用代码 3 家、格式非法 1 家（阈值 0） | evidence/check-sql.log [Q1]、evidence/check-sql.png | ISSUE-20261213-01 |
| D02 | 联系人手机号格式错误数 | **异常** | 在册 49 条：缺失 0、格式错误 2 条（阈值 0） | evidence/check-sql.log [Q2]、evidence/check-sql.png | ISSUE-20261213-02 |
| D03 | 疑似重复联系人数 | 正常 | 重复组 1 个、涉及 3 条、可合并 2 条（≤ 5 条基线） | evidence/check-sql.log [Q3]、evidence/check-sql.png | — |
| D04 | 软删除记录数日环比 | 正常 | contacts 5/5 0.0%、feedback 7/8 +14.3%、member_companies 3/3 0.0%、opportunities 7/6 −14.3%，合计 22/22 0.0%，全部 ok（阈值 ±20%） | evidence/check-sql.log [Q4]、evidence/check-sql.png | — |
| D05 | 商机金额字段异常 | 正常 | 商机 17 条，金额为空或为负 0 条 | evidence/metrics.log [M5] | — |
| P01 | 接口 P95 响应时间 | 正常 | P95 = 608 ms < 800 ms | evidence/metrics.log [M1] | — |
| P02 | 5xx 错误率 | 正常 | 0.81%（5 / 620）< 1% | evidence/metrics.log [M2] | — |
| P03 | 数据库连接数 | 正常 | 连接 4 / 100（4.0%）< 70%，空闲长事务 0 | evidence/metrics.log [M3][M4] | — |
| P04 | 磁盘使用率 | 正常 | 71.20% < 75% | evidence/metrics.log [M6] | — |
| P05 | Redis 内存占用 | 正常 | 62.40% < 70% maxmemory | evidence/metrics.log [M7] | — |
| P06 | 前一日备份任务 | 正常 | 备份成功，2026-12-12 02:00 开始，耗时 374 s，校验通过 | evidence/metrics.log [M8] | — |
| P07 | 定时任务成功率 | 正常 | 48 个任务，失败 0 | evidence/metrics.log [M9] | — |
| Q01 | 新增反馈数 | 正常 | 前一日 7 条，环比前日 6 条 +16.7%（阈值 ±50%） | evidence/check-sql.log [Q5] | — |
| Q02 | 未定级反馈数 | **异常** | 未定级且未闭环 4 条（阈值 0，需当日 2 小时内定级） | evidence/check-sql.log [Q5]、evidence/check-sql.png | ISSUE-20261213-03 |
| Q03 | 超时未响应 P0/P1 数 | **异常** | 超时未首次响应 1 条（P1 超 30 分钟，阈值 0） | evidence/check-sql.log [Q5]、evidence/check-sql.png | ISSUE-20261213-04 |
| Q04 | 问题单闭环率 | 正常 | 近 7 日闭环率 85.0% ≥ 80% | evidence/check-sql.log [Q5]、evidence/check-sql.png | — |

## 2. 异常跟踪（当日开单）

| 问题单编号 | 关联巡检项 | 标题 | 等级 | 状态 | 首次响应 | 处置时限 |
| --- | --- | --- | --- | --- | --- | --- |
| ISSUE-20261213-01 | D01 | 前一日新增企业 3 家缺统一社会信用代码、1 家格式非法 | P2 | in_progress | 2026-12-13 08:50 | 3 个工作日 |
| ISSUE-20261213-02 | D02 | 虚构联系人58/59 手机号格式错误（2 条） | P2 | in_progress | 2026-12-13 09:00 | 3 个工作日 |
| ISSUE-20261213-03 | Q02 | 昨日新增反馈 4 条未定级，超 2 小时未处理 | P2 | open | 2026-12-13 09:10 | 当日定级 |
| ISSUE-20261213-04 | Q03 | 网关 5xx 瞬时突增 P1 告警待首次响应（超 30 分钟） | P1 | open | 未响应 | 15 分钟内响应 |

## 3. 交接说明

1. 4 张问题单编号与 `docs/exception-handling.md` 的 `ISSUE-YYYYMMDD-NN` 规则一致，均已回填值班台账。
2. ISSUE-20261213-04 为 P1 且尚未首次响应，已同时通知值班经理，按 P0 级升级流程跟踪，下一班次交接时优先复核。
3. 连续 2 日未闭环的异常（当前无）将在次日交接时升一级；本记录归档为 `inspection-20261213.md`。
4. 巡检为只读：除 F03 用「虚构巡检会员」提交一次报名（该活动预留名额 1 个，巡检后由系统回滚）外，未改动任何业务数据。

## 4. 签字

| 角色 | 姓名 / 工号 | 时间 |
| --- | --- | --- |
| 值班员 | 虚构值班员 A / INSP-001 | 2026-12-13 09:57 |
| 接班人 | 虚构值班员 B / INSP-002 | 2026-12-13 10:00 |
