# 2018 新三板年报 结构化转换（GitHub Actions）

把「官网下载 PDF → GNN 版式结构化转 Markdown → 清洗」这条重 CPU 流水线搬到 GitHub Actions，
产出**沉淀回本仓库**（`out/` 目录），摆脱云沙箱休眠导致的断续推进。

## 设计原则：稳定性优先

| 决策 | 原因 |
|---|---|
| Actions **不依赖网盘** | 实测 20 并发上传网盘约 25% 失败（服务端限流），是最大不稳定源 |
| 产出 commit 回仓库 | 永久留痕、可回滚、无外部依赖；网盘补传交沙箱侧低并发做 |
| 网盘上传保留为可选开关 | `upload_drive=true` 或 `--upload-drive` 才启用 |
| 区分「查失败」与「没有」 | 并发限流曾被误判成「官网无年报」这个**终态**，会永久丢数据 |

## 架构

```
┌─ GitHub Actions (纯计算, 24×7) ───────────────────────────┐
│  pick: 读 pending.txt → 取 N 个 code                        │
│  convert: matrix 每个 code 一个 job                          │
│           查官网 → 下载 PDF → GNN 转 MD → 清洗 → 写清单     │
│  collect: 合并各 job 产物 → 打包 zip + manifest → commit 回仓库 │
└─────────────────────────────────────────────────────────────┘
                    ▲ push pending.txt          │ commit out/
                    │                           ▼
┌─ 沙箱 (轻量) ─────────────┐        仓库 out/ 目录 (永久沉淀)
│ 维护 pending.txt / 补传网盘 │        md_<run>.zip + manifest_<run>.jsonl
└───────────────────────────┘
```

## 快速开始

```bash
# 本地跑单个公司 (默认不上传网盘)
python3 convert_one.py 836012

# 触发 Actions
gh workflow run convert.yml -f count=20 -f upload_drive=false
```

`count` 控制本次处理数量，按 `pending.txt` 头部顺序取。

## 核心脚本

| 文件 | 作用 |
|---|---|
| `convert_one.py` | 单公司流程：官网查年报 → 下载 PDF → GNN 转 MD → 清洗 → 写清单 |
| `quark_rest.py` | 夸克网盘开放 API 的纯 HTTP 客户端（签名 `sha256(METHOD&path&tm&signKey)`），无 node 依赖 |
| `pack_out.py` | 合并各 job 产物 → MD 打包 zip + manifest.jsonl |
| `summarize.py` | 汇总 manifest 状态分布，列出需重试的 code |
| `sync_queue.py` | 沙箱侧闭环同步器：以**网盘实际产出**为准补记 state、重算 pending 队列 |
| `precheck.py` | 联网预检：确认 runner 能访问官网 |
| `pending.txt` | 待处理 company_cd 队列，一行一个 |

## 状态语义（重要）

| 状态 | 含义 | 终态 | 退出码 |
|---|---|---|---|
| `OK` | 转换成功 | ✅ | 0 |
| `NOMATCH` | 官网确认无该年度年报 | ✅ | 0 |
| `ERR_QUERY` | 查询异常/被限流 | ❌ 需重试 | 8 |
| `ERR_DL` | PDF 下载失败 | ❌ 需重试 | 4 |
| `ERR_CONV` | 转换后 MD 为空 | ❌ 需重试 | 5 |
| `ERR_UP` | 网盘上传失败（仅 upload_drive 模式） | ❌ 需重试 | 7 |

`NOMATCH` 需**连续 3 次确认**才判定，避免并发限流被误判成终态缺失。

## 与沙箱生产线的一致性保证

沙箱端 `md_2018_pipeline.py` 与本仓库 `convert_one.py` 的**官网查询参数、文件命名、
清洗规则完全同构**：

- 清洗正则 `_PIC_BLOCK` / `_CN_SPACE` **逐字符比对一致**
- 12 组噪声样本（图片 OCR 块、`~~2~~017`、`<mark>`、字间空格、`<br>`、数字间空格）**行为比对一致**
- 同一 code 在两端转换产出 **sha256 完全一致**（已实测 836012）

清洗四步（均在样本上核验过安全性）：

1. 删图片 OCR 乱码块 `<!-- Start of picture text -->...<!-- End of picture text -->`
2. `~~2~~ 017` → `2017`，并去掉剩余 `~~` 删除线
3. 去 `<mark>` / `</mark>` 高亮标签
4. 删「有中文参与」的字间空格：中文↔中文、数字↔中文
   （严格不碰 数字↔数字、英文↔中文、`<br>`）

## 版本锁定

`pymupdf4llm==2.1`（含 `pymupdf_layout` 的 ONNX 版式模型，51MB，**不依赖 torch**），
与沙箱端版本一致，保证两端转换结果同构。

## 性能

| 环境 | 核数 | 单文件 GNN 转换 |
|---|---|---|
| 本沙箱（4 worker 满载） | 5 核 | ~96 s |
| GitHub runner（独占 2 核） | 2 核 | ~28–56 s |

GitHub Actions 免费账户配额：私有仓库 2000 分钟/月，公开仓库不限。
