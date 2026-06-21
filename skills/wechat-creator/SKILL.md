---
name: wechat-creator
description: 阶段二（微信）：微信公众号内容与视觉创作全家桶，包含写作、排版、审查自检与草稿箱发布
---

# WeChat Creator Skill SOP

本技能负责微信公众号文章的一站式“创作、审稿、配图、排版、发布”全流程。

## 🛠️ 工作流

1. **内容改写（去 AI 腔）**：
   - 运行大刀阔斧的改写，去除 AI 腔词汇，打碎段落。
   - 调用子模块中的 `write.py`（指定 `--instruction` 及调高温度），读取大盘规范 `.aws-article/writing-spec.md`：
     ```bash
     python ".agents/skills/my-content-os-skills/skills/wechat-creator/wechat-article-skills/skills/aws-wechat-article-writing/scripts/write.py" rewrite "3-任务/AI产品经理/drafts/<文章目录>/article.md" --instruction "用更有网感和痛点共鸣口吻改写" -o "3-任务/AI产品经理/drafts/<文章目录>/article.md"
     ```

2. **自媒体审稿（错别字与 AI 味自检）**：
   - 使用 `review.py` 自检文章，获取修改建议。

3. **公众号封面设计与自适应下载**：
   - 运行 `generate_wechat_cover.py` 分析 `article.md`，通过 API 易并发绘制并下载 `2.35:1` 的封面图，保存为 `cover.png`：
     ```bash
     python ".agents/skills/my-content-os-skills/skills/wechat-creator/scripts/generate_wechat_cover.py" --input-md "3-任务/AI产品经理/drafts/<文章目录>/article.md" --platform wechat --only-cover
     ```

4. **格式化与发布**：
   - 编译 HTML 微信排版：
     ```bash
     python ".agents/skills/my-content-os-skills/skills/wechat-creator/wechat-article-skills/skills/aws-wechat-article-formatting/scripts/format.py" "3-任务/AI产品经理/drafts/<文章目录>"
     ```
   - 同步到微信草稿箱：
     ```bash
     python ".agents/skills/my-content-os-skills/skills/wechat-creator/wechat-article-skills/skills/aws-wechat-article-publish/scripts/publish.py" --account 1 full "3-任务/AI产品经理/drafts/<文章目录>"
     ```
