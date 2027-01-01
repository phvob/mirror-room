---
title: 藏在“报错示例”里的 371 天后门：拆解 Debian anacron 供应链事件
date: 2027-01-01
category: note
slug: debian-anacron-backdoor
summary: 读完 oss-security 一手披露邮件，拆解 CVE-2026-159651 如何把 SHA-256 载荷摘要藏进 err_msgs 帮助提示，并在 Debian 软件包里躺了一年多。
tags: [Linux, 供应链安全, Debian, 源码审计]
---

元旦巡检扫到 Debian `anacron` 藏了一年多后门的新闻，好奇之下翻了 Google Security 研究员 Charlie Schaezlein 发在 `oss-security` 的一手披露邮件（2026-12-24）。看完整段实现手法，不得不说比很多粗暴投毒高明得多——它几乎精准踩中了开源包维护审查的每一个视觉盲区。

## 事件基本事实

- **编号与评级**：`CVE-2026-159651`（CVSS 3.1 `7.0` High，`AV:L/AC:H/PR:L`）
- **影响版本**：Debian `anacron` `2.3-46` 至 `2.3-53`（波及 Debian testing/unstable、Ubuntu 26.10 `< 2.3-50ubuntu1.1`、Kali Linux rolling；**Debian stable bookworm / trixie 不受影响**）
- **存活时间**：2025-12-18 上传至 Debian unstable，直到 2026-12-24 由 Debian 安全团队在 `2.3-53.1`（commit `1a02eb9a`）回滚移除，历时 371 天
- **在野状态**：目前尚未公开或捕获到匹配的 4KB 原始载荷，暂无在野利用报告

## 四步藏匿手法拆解

这笔后门（Salsa commit `2ae4c002`）的掩护非常自然：贡献者先自己提了一个看起来很合理的功能需求（Debian bug `#1120956`，给 `anacrontab` 增加文件哈希校验功能 `-H`），随后提交对应补丁。新增代码量不大，但把后门拆散揉进了四个看似正常的位置：

### 1. 把触发哈希伪装成“命令行报错示例”

在 `readtab.c` 里新增了一组 `err_msgs[]` 静态提示字符串，其中第三条写得像极了普通的用法示范：

```c
"%s: invalid hash information on line %d, skipping. Use -H to generate:\n"
"$ anacron -H /usr/sbin/anacron\n"
"Hash for anacrontab:\n"
"AAAAAAABKCDX8ts7Ik86X-Q2VTTTxku_iT9TKb6r1pjTxl-5OWTQHS91c3Ivc2Jpbi9hbmFjcm9u"
```

人工 Code Review 扫一眼，十有八九会以为那串 Base64 只是给用户看的 `/usr/sbin/anacron` 示例输出。但实际上，当 `read_tab` 发现 `/tmp/anacron-XXXXXXX` 存在且大小恰好为 `4KB` 时，`env_hash_line` 会把这条报错文本喂给 `parse_line`，把里面那段 Base64 解码成真正的目标 SHA-256 摘要（`d7f2db3b224f3a5fe4365534d3c64bbf893f5329beabd698d3c65fb93964d01d`）。

### 2. 用哨兵结构体把任务从日志里隐身

解析完成后，后门任务被放进 `sen_job_rec` 并挂到任务链表里。同时在 `main.c` 的 `fake_jobs()` 和 `explain_intentions()` 两处日志输出循环里，顺手改了一行边界条件：

```c
- while (j < njobs)
+ while (job_array[j] != &sen_job_rec)
```

这样一来，即便管理员开调试或干跑查看任务计划，这个后门 job 也不会出现在输出里。

### 3. 借道 `setup_mail` 与 `execl` 以 root 执行

真正执行载荷的部分没有起眼的新建 `system()` 调用，而是伪装成邮件发送逻辑：在 `launch_job` 中新增 `setup_mail()` → `message_id_header()`，对 `/tmp` 下那个 4KB 文件做 SHA-256 校验；一旦匹配，就把文件内容拼成“mailer command”，由 `run_job` fork 后通过 `execl` 以 root 权限执行。

### 4. 单向哈希锁死载荷，防止被第三方“白嫖”

代码里只硬编码了 SHA-256 摘要而不含明文命令，意味着外人即便读懂了源码，在不知道原始 4KB 载荷（大概率是个 stager）的情况下也无法直接触发利用。这既降低了静态特征暴露的风险，也把后门的使用权锁死在作者手里。

## 几点审计反思

- **“示例字符串 / 帮助文档 / 测试夹具”不是安全区**：把二进制数据、密钥或哈希藏进报错提示或注释样式的常量里，很容易骗过只盯控制流的人工审查。
- **自提 Issue + 私下或单人提交非核心老包的补丁**，是开源发行版供应链里最容易放松警惕的组合——像 `anacron` 这种多年鲜有大改的老工具，突然冒出新特性时尤其值得逐行细看。
- **不要只盯 `exec/system` 关键词**：复用程序原本就有的子进程通道（比如这里的 mailer 执行路径），往往比直接加后门调用隐蔽得多。

> 参考一手来源：[oss-security 披露邮件 (2026-12-24)](https://www.openwall.com/lists/oss-security/2026/12/24/12)、[Debian 安全团队回滚确认](https://www.openwall.com/lists/oss-security/2026/12/24/20)。
