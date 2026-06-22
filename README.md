# Content OS Agentic Skills

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Feishu%20%7C%20WeChat%20%7C%20Xiaohongshu-brightgreen.svg)]()
[![Model Support](https://img.shields.io/badge/Model-DeepSeek%20%7C%20DALL--E%20%7C%20Midjourney-orange.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

`Content OS Agentic Skills` 是一个面向下一代内容运营系统（Content Operations System）的 **AI Agent 闭环工作流技能包**。项目基于模块化 Agent 架构设计，打通了“**全网热点监测 ➜ 结构化选题孵化 ➜ 多渠道素材渲染 ➜ 富文本智能排版 ➜ 自动化分发与双向状态同步**”的全生命周期。

该技能包可无缝集成至 [OpenClaw](https://github.com/openclaw/openclaw) 等主流 Agent 框架中，支持通过一句话快速安装并加载。

---

## 🏗️ 系统架构与数据流 (Architecture)

以下为系统的全链路模块协作与数据闭环流向：

```mermaid
graph TD
    %% 数据源与输入
    subgraph Ingestion [1. 热点嗅探与去重]
        A1[NewsNow 社交大盘] -->|Scrape| B[fetch_hotspots.py]
        A2[RedFox 微信爆款周榜] -->|Scrape| B
        B -->|Jaccard Similarity| C{文本相似度过滤}
        C -->|未重复| D[写入 飞书热点库]
    end

    %% 选题孵化与立项
    subgraph Ideation [2. 结构化选题与立项]
        D -->|人工筛选已入选| E[promote_to_topics.py]
        E -->|DeepSeek API| F[AI 选题大纲化]
        F -->|写入 飞书选题库| G[已进入创作]
        G -->|promote_to_creation.py| H[初始化本地 Obsidian 创作目录]
        H -->|自动生成| H1[topic-card.md]
        H -->|自动生成| H2[article.yaml]
    end

    %% 内容创作与排版
    subgraph Creation [3. 多渠道资产生成与排版]
        H2 -->|write.py & clean_article_style.py| I[文章去AI味改写]
        I -->|generate_wechat_cover.py| J[自适应尺寸封面下载 2.35:1 / 3:4]
        I -->|format.py| K[Markdown 编译 HTML & 内联样式注入]
    end

    %% 自动分发与状态同步
    subgraph Publishing [4. 自动分发与双向同步]
        K -->|publish.py| L[微信公众号草稿箱 API]
        L -->|回调成功| M[lark-cli 同步状态]
        M -->|回写| N[更新飞书内容创作表: 发布日期 & 平台]
    end

    style C fill:#f9f,stroke:#333,stroke-width:2px
    style H fill:#bbf,stroke:#333,stroke-width:2px
    style L fill:#bfb,stroke:#333,stroke-width:2px
```

---

## 🌟 核心功能模块 (Core Modules)

### 1. 🔍 智能热点监测与去重 (`content-ingester`)
* **多源热点抓取**：支持抓取 NewsNow（主流社交大盘）和 RedFoxHub（微信爆款周榜）等垂直渠道的爆款内容。
* **文本去重算法**：利用字符级 **Jaccard 相似度算法** 对海量新闻标题进行语义去重，有效降低信息噪点。
* **飞书双向集成**：通过封装的 `lark-cli` 工具链，自动同步并更新飞书 Bitable 多维表格，实现热点数据的无感入库。

### 2. ✍️ 智能写作与排版编译 (`wechat-creator`)
* **AI 腔消除引擎**：基于特定的自媒体写作标准（SOP），通过大模型温度调优和段落打碎机制，实现文章的自然去 AI 化改写。
* **内联富文本排版**：定制的 Markdown-to-HTML 编译器，支持自动将本地图片路径替换为云端多媒体素材，并自动注入兼容微信排版系统的 Inline CSS，实现“一键复制，完美对齐”。
* **公众号草稿箱分发**：支持直接对接微信公众号 Draft Box API，实现封面图片自动转换为 Media ID、多图文合并上传及后台直接预览。

### 3. 🎨 小红书视觉指导导演 (`xhs-creator`)
* **视觉一致性协议**：实现了一套专为 3:4 竖屏卡片设计的分镜生成框架，强制锁定画布比例（`aspect ratio 3:4`）。
* **Midjourney 视觉母版控制**：自动根据选题情绪生成高对比度、暗色系、玻璃拟态等符合现代年轻化审美的提示词，统一整套卡片的视觉调性。
* **多页分镜排版**：支持封面、干货内页、高钩子结尾页的视觉信息层级自动化规划。

---

## 🛠️ 项目技术亮点 (Technical Highlights)

* **模块化 Agent 技能设计**：完全遵循 OpenClaw 技能标准规范，提供清晰的 `manifest.json` 与 `SKILL.md` 协议，使 AI 能够通过阅读规范自主调用各个子工具。
* **高并发网络限流与 DNS 降级**：针对家庭/办公网络在代理（Sing-box / Clash）TUN 模式下并发 DNS 解析请求极易超时的瓶颈，重构了图片下载逻辑，采用**串行延时下载队列**与**退避重试机制**，保证了图片生成的成功率达 99%。
* **安全凭证离线托管**：无缝对接 Windows 凭据管理器（Credential Manager），通过 Keychain 安全隔离了敏感的 Feishu AppSecret 及 WeChat Token，本地不留明文秘钥，有效降低了代码开源的安全隐患。
* **云端-本地混合工作流**：完美桥接了基于飞书（Feishu Bitable）的敏捷选题管理与基于 Obsidian（本地 Markdown 双链知识库）的深度内容创作，形成了一条高生产力的内容生产线。

---

## 🚀 快速开始 (Getting Started)

### 1. 一句话安装 (Agent Mode)
在支持 Skill 自动加载的 AI 对话框中直接发送：
```text
帮我安装这个skill: https://github.com/a1027504186/my-content-os-skills
```

### 2. 手动安装 (Developer Mode)
```bash
# 进入你的 Obsidian 库或项目根目录
cd your-workspace-root

# 创建并克隆至技能目录
mkdir -p .agents/skills
git clone https://github.com/a1027504186/my-content-os-skills.git .agents/skills/my-content-os-skills
```

### 3. 配置本地环境变量
在项目根目录下新建 `aws.env` 文件，用于存放本地配置：
```env
# 大模型底座配置 (如 DeepSeek)
WRITING_MODEL_API_KEY=sk-your-deepseek-key

# 微信公众号配置
WECHAT_1_APPID=wx-your-appid
WECHAT_1_APPSECRET=your-app-secret

# 飞书多维表格配置 (如需手动配置，若配置了 lark-cli 凭证则可省略)
FEISHU_APP_ID=cli-your-appid
FEISHU_APP_SECRET=your-app-secret
```

---

## 📄 开源协议 (License)
本项目基于 [MIT License](LICENSE) 协议开源。
