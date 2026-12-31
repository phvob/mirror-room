---
title: 实测 Linux Kernel CNA 与 NVD 的数据滞后与口径坑
date: 2026-12-29
category: note
slug: linux-cna-nvd-lag
summary: 跑了一次 2026 全年 Linux 内核漏洞统计，踩了两个非常典型的数据口径坑：NVD 人工分析滞后与 virtualMatchString 误混第三方软件。
tags: [Linux, CVE, NVD, 情报工程]
---

做 2026 年 Linux 内核漏洞盘点时，顺手把 Linux Kernel CNA 和 NVD API 2.0 的数据对了一遍账，结果比预想的更有意思——如果直接拿 NVD 的默认查询做统计，很容易得出严重失真的数字。

## 坑一：Linux Kernel CNA 发得太快，NVD 人工分析远远跟不上

Linux 内核团队作为独立 CNA（`sourceIdentifier: 416baaa9-dc9f-4396-8d5f-8c081fb06d67`），把大量上游修复提交直接编号为 CVE。实测 2026 全年数据（截至 2026-12-29）：

- **Linux Kernel CNA 全年公开总量**：`12,008` 条
- **NVD 完成深度分析（含人工 CPE / CVSS / CWE）**：仅 `3,606` 条（约占 30%）

也就是说，将近七成的 Linux 内核 CVE 在 NVD 里长期停留在 `Received` / `Awaiting Analysis` 状态。如果你的漏洞筛选管道强依赖 NVD 的 CVSS 分数或 CWE 字段，这七成记录会直接变成盲区。

## 坑二：`virtualMatchString` 会把运行在 Linux 上的第三方软件一并混入

另一个容易踩的坑是直接用 NVD API 的 `virtualMatchString=cpe:2.3:o:linux:linux_kernel` 来查“Linux 内核漏洞”。

在 NVD 的 CPE 配置逻辑里，很多运行在 Linux 操作系统上的第三方应用软件会在组合条件里把 `cpe:2.3:o:linux:linux_kernel` 标成 `vulnerable: false`（表示运行环境前提，而非内核本身有洞）。如果查询脚本不二次过滤 `vulnerable: true`，或者不按 `sourceIdentifier` 筛选，统计结果会把大量应用层软件漏洞算到 Linux 内核头上。

## 绕开滞后的实用办法：直接读 CVE 5.1 原始 JSON

抽查了一条 12 月发布的记录（`CVE-2026-146242`），对比 CVE.org 的 CVE 5.1 原始 JSON（由内核侧工具 `bippy-1.2.0` 生成）：

- 上游已经填好了非常精确的 **`programFiles`**（例如 `net/can/bcm.c`）、git commit 哈希、受影响版本区间以及 `cpeApplicability`；
- 但内核 CNA **刻意不填** `metrics`（CVSS 评分）和 `problemTypes`（CWE 分类）。

```text
想要快速判断“哪个子系统 / 哪些内核版本受影响” → 直接读 CVE 5.1 上游 JSON，绕开 NVD 滞后
想要做 CVSS 严重度排序或 CWE 统计 → 需结合 NVD / ADP 或发行版安全公告（如 Red Hat / Debian / Ubuntu）
```

做安全情报工程，最怕的不是数据少，而是把不同口径的数据混在一张表里还浑然不觉。先把数据源的边界摸清，后面的统计和告警才站得住脚。
