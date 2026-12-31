---
title: 从三个年底样本看 MCP Server 的高频安全盲区
date: 2026-12-30
category: note
slug: mcp-server-vulns-2026
summary: 拆解 UI-TARS、Pulumi MCP 与 OpenCOOP 三个 2026 年底高危样本，归纳从 stdio 走向 HTTP/SSE 时的 5 个共性缺陷与审计清单。
tags: [MCP, AI安全, 漏洞分析, 工具链]
---

2026 年底这一周，连续在 NVD 和 GitHub Security Advisories 里撞见好几起 MCP Server 的高危/严重漏洞。单独看每一条都像是“忘了加鉴权”的老问题，但把几个真实样本并排放在一起，会发现它们几乎踩在同一条结构性裂缝上：**当 MCP Server 从本地 `stdio` 迁移到 `HTTP / SSE` 远程传输时，安全假设没有跟着一起迁移。**

## 三个直核样本

| 项目 / 包 | 编号 | 评级 | 核心成因 |
|---|---|---|---|
| ByteDance UI-TARS (`mcp-http-server` 1.2.4 等) | `CVE-2026-81735`（关联 DNS Rebinding `GHSA-h392-jwjc-v348`） | CVSS 4.0 `10.0` | HTTP/SSE 传输默认监听 `::` 且认证中间件可选未启用，直接暴露 `run_command` 与文件读写；仓库虽有改绑 `127.0.0.1` 提交但未发新 npm 包且已归档，已在野利用。 |
| Pulumi MCP Server (`@pulumi/mcp-server` `< 0.3.0`) | `CVE-2026-82515` / `GHSA-3g65-p4gg-326m` | CVSS 3.1 `9.8` | HTTP 传输默认绑定全网卡、无凭据即可签发 MCP 会话，配合 registry 工具把外部传入的 provider 值交给 `pulumi package get-schema` 拉取执行，导致未认证 RCE。 |
| OpenCOOP `opencode-plugin` (`< 1.15.0`) | `CVE-2026-160567` / `GHSA-f6g8-jx5m-rw27` | CVSS 3.1 `9.1` | host 模式下 `/mcp`、`/sse`、`/messages` 缺少鉴权；监听 `0.0.0.0` 或经公网隧道暴露后，未认证攻击者可调用 `read_file`/`write_file` 读写工作区并滥用 `/ui/api`。 |

## 五个共性缺陷模式

1. **默认监听面过宽**：为了“开箱即用”或容器内联调方便，默认绑定 `0.0.0.0` 或 `::`，而不是强制 `127.0.0.1`。
2. **认证做成可选项（fail-open）**：调用方不配环境变量或启动参数时静默跳过鉴权，甚至允许无凭据直接签发 MCP Session。
3. **高危原语直接透传**：`run_command`、动态拉取执行包/插件、`write_file` 往往直接挂在 MCP 工具列表里；只要前置鉴权缺位，漏洞后果直接拉满到未认证 RCE 或工作区接管。
4. **仅绑 `127.0.0.1` 并不足以兜底**：只要本地 HTTP MCP Server 不校验 `Host` / `Origin` 头且没有 Token，浏览器里的恶意网页就可以借 DNS Rebinding 跨站调用本地工具。
5. **发布链路与源码脱节**：源码仓库改了默认监听地址，但 npm / PyPI 包没发新版甚至仓库直接归档，导致下游包管理器持续拉取带洞版本。

## 审计与防护速查清单

> 测一个基于 HTTP/SSE 的 MCP Server 时，我通常会按这四条先过一遍：

- 监听地址是否默认锁定 `127.0.0.1`？如果显式开启远端监听但未配置认证凭据，是否 **fail-closed 拒绝启动**？
- 本地 HTTP/SSE 端点是否校验 `Host` / `Origin` 白名单，并要求携带静态或短效 Bearer Token？
- 涉及命令执行、动态拉取插件/schema、文件读写的工具，是否做了参数白名单与最小权限沙箱隔离？
- 核对实际安装的包版本（npm / PyPI / 镜像），不要只看 GitHub `main` 分支的修复提交。
