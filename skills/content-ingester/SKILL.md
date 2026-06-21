---
name: content_ingester
description: "阶段一热点监测与选题立项，支持爬取 NewsNow / RedFoxHub 热点数据，自动生成微信日报并同步至飞书"
---
# Content Ingester (热点嗅探与选题) 技能指南

此技能用于在自媒体闭环系统（Content OS）中执行“第一阶段”任务。它可以根据系统化分工，定时或被动地爬取不同热度维度的数据，并通过去重过滤，自动向飞书选题多维表格录入卡片或生成本地 clippings 文件。

## 运行终端要求
*   本技能常驻于云端或本地的 **OpenClaw 后台** 触发。
*   人类亦可在本地 terminal 中手动运行以调试数据。

## 人机协同 SOP (三阶段漏斗工作流)

### 🟢 阶段一：热点嗅探与入库
1. **拉取热点数据**：
   - 运行 `python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/fetch_hotspots.py" --mode [daily|weekly|xhs]`。
   - **`daily` (每日大盘)**：仅抓取 NewsNow 免费公共热榜（微博、知乎、百度、少数派），分析公众关注趋势，日更。
   - **`weekly` (爆款写法)**：仅抓取 RedFox 微信公众号排行榜，学习 10w+ 深度叙事套路，建议每周六运行。
   - **`xhs` (垂直探索)**：根据关键词抓取小红书热门笔记。
2. **同步至飞书或本地降级**：
   - 脚本会自动将去重后的原始热点写入飞书 **`热点库`** (Table ID: `tbloti23WkIPhSgN`)，默认状态为 `"待筛选"`。
   - 若无飞书凭证，则在 Obsidian `1-输入/原始资料/clippings/` 目录下生成 HTML/MD 报告。

### 🟢 阶段二：热点晋升为选题
1. **人工筛选**：
   - 人类在飞书 **`热点库`** 中浏览抓取的热点，将看好的热点 `筛选状态` 改为 `"已入选"`。
2. **生成选题**：
   - 运行选题孵化脚本：
     ```powershell
     python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/promote_to_topics.py"
     ```
   - 脚本会调用 DeepSeek API 自动孵化选题，生成推荐主标题、5种不同风格爆款候选标题、引子摘要与详细大纲思路，并写入飞书 **`选题库`** (Table ID: `tblThefsGxetJLZf`)，默认状态为 `"待创作"`。
   - 原始热点在 `热点库` 中的状态会被自动置为 `"已生成选题"`，避免重复处理。

### 🟢 阶段三：选题立项进入创作
1. **人工立项**：
   - 人类在飞书 **`选题库`** 中选定选题，将 `选题状态` 改为 `"已进入创作"`。
2. **同步创作与本地初始化**：
   - 运行创作同步脚本：
     ```powershell
     python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/promote_to_creation.py"
     ```
   - 脚本会将选题同步至主 **`内容创作表`** (Table ID: `tbl2knDYq7X4aae8`)。
   - 脚本会在 Obsidian 本地 `3-任务/AI产品经理/drafts/` 目录下自动生成对应的选题文件夹与初始文件：
     - `topic-card.md` (包含选题名称、来源、标题候选与大纲思路，作为 Obsidian 双链与参考)
     - `article.yaml` (排版分发共享的元数据配置)
     - `article.md` (初始写作 Markdown，包含引言大纲)
   - 选题在 `选题库` 中的状态会被自动置为 `"已归档"`。

