# 2018 新三板年报 结构化转换（GitHub Actions）

把「官网下载 PDF → GNN 版式结构化转 Markdown → 清洗 → 上传网盘」这条重 CPU 流水线
搬到 GitHub Actions 执行，摆脱云沙箱休眠导致的断续推进。

## 架构：算力与 IO 分离

```
┌─ 沙箱 (轻量, 休眠也不影响产出) ─┐      ┌─ GitHub Actions (纯计算) ─┐
│ 维护 pending.txt (待处理 code)  │ ─push→ │ 查官网 → 下载 PDF          │
│ 读回网盘产出 → 校验 → 更新状态 │ ←───── │ GNN 转 MD → 清洗 → 上传网盘 │
└───────────────────────────────┘        └────────────────────────────┘
```

- **Actions 只做 CPU 密集的转换**，不受沙箱休眠影响；矩阵并行，一个 code 一个 job。
- **网盘凭证只存在于 GitHub Secrets**，不进仓库、不进日志。
- 待处理清单 `pending.txt` 是两端唯一的接口，沙箱侧负责推进。

## 快速开始

```bash
# 本地跑单个公司 (不传网盘凭证则不落网盘)
python3 convert_one.py 836012 --no-upload

# 触发 Actions (GitHub 网页端 Actions → Run workflow, 或命令行)
gh workflow run convert.yml -f count=5 -f upload=true
```

`count` 控制本次处理数量，按 `pending.txt` 头部顺序取。

## 核心脚本

| 文件 | 作用 |
|---|---|
| `convert_one.py` | 单公司全流程：官网查年报 → 下载 PDF → GNN 转 MD → 清洗 → 上传网盘(PDF+MD) |
| `quark_rest.py` | 夸克网盘开放 API 的纯 HTTP 客户端（签名 `sha256(METHOD&path&tm&signKey)`），无 node 依赖 |
| `precheck.py` | 联网预检：确认 runner 能访问官网与网盘 API |
| `pending.txt` | 待处理 company_cd 队列，一行一个 |

## 与沙箱生产线的一致性保证

沙箱端 `md_2018_pipeline.py` 与本仓库 `convert_one.py` 的**官网查询参数、文件命名、
清洗规则完全同构**：

- 清洗正则 `_PIC_BLOCK` / `_CN_SPACE` **逐字符比对一致**
- 12 组噪声样本（图片 OCR 块、`~~2~~017`、`<mark>`、字间空格、`<br>`、数字间空格）**行为比对一致**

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
| 本沙箱 | 5 核（4 worker 满载） | ~96 s |
| GitHub runner | 2 核/job | ~60–150 s，矩阵并行 |
