# My Content OS Skills

这是一个包含热点嗅探选题、微信公众号一站式创作发布、小红书图文视觉策划的 AI 技能（Skill）包，适用于 [OpenClaw](https://github.com/openclaw/openclaw) 及类似 agent 系统。

## 🚀 一句话安装

直接在支持 Skill 的 AI 聊天框中发送以下命令：

```text
帮我安装这个skill: https://github.com/a1027504186/my-content-os-skills
```

---

## 🛠️ 包含技能列表

### 1. 热点嗅探与选题立项 (`content-ingester`)
- **功能**：自动爬取 NewsNow / RedFoxHub 热点数据，自动生成微信/微信公众号热点日报，并一键推送到飞书选题多维表格，自动生成爆款选题大纲与立项。
- **核心命令**：
  - 抓取热点：`python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/fetch_hotspots.py" --mode daily`
  - 孵化选题：`python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/promote_to_topics.py"`
  - 选题立项：`python ".agents/skills/my-content-os-skills/skills/content-ingester/scripts/promote_to_creation.py"`

### 2. 微信公众号排版配图与发布 (`wechat-creator`)
- **功能**：微信文章改写去除 AI 味，利用 API 生成 `2.35:1` 封面，编译为微信富文本排版 HTML，一键发布到微信公众号草稿箱并同步飞书创作表。
- **核心命令**：
  - 公众号封面设计：`python ".agents/skills/my-content-os-skills/skills/wechat-creator/scripts/generate_wechat_cover.py" --input-md "<article.md>" --platform wechat --only-cover`
  - 编译排版与同步草稿箱：由 AI 配合执行或由具体脚本处理。

### 3. 小红书视觉指导与图文卡片 (`xhs-creator`)
- **功能**：小红书高级 3:4 竖版图文视觉导演，设计页面层级、生成 Midjourney 英文提示词、统一视觉母版风格、批量下载合成卡片图文并配文案。
- **核心命令**：
  - 运行小红书批量图文生图：`python ".agents/skills/my-content-os-skills/skills/xhs-creator/scripts/generate_xhs_slides.py"`

---

## ⚙️ 环境依赖与配置

1. **凭证配置**：
   在你的 Workspace 根目录下，必须存有 `aws.env` 文件，其中配置有以下环境变量：
   ```env
   FEISHU_APP_ID=xxx
   FEISHU_APP_SECRET=xxx
   DEEPSEEK_API_KEY=xxx
   WECHAT_APP_ID=xxx
   WECHAT_APP_SECRET=xxx
   ```
2. **工具链**：
   飞书操作需要本地安装有 [lark-cli.exe](file:///.agents/tools/lark-cli/lark-cli.exe)。

---

## 📄 开源许可证
MIT License.
