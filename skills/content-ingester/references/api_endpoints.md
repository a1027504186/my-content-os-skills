# Ingester API 结构参考与数据字典

此文档作为 RAG 检索缓存，记录本阶段所依赖的外部数据接口格式与飞书字段规范。

---

## 1. 社交热榜 API

### 1.1 NewsNow (公共舆情)
*   **请求类型**：`GET`
*   **API 终结点**：`https://newsnow.busiyi.world/api/s?id={source}`
*   **支持源（`id` 参数）**：
    - `weibo` (微博热搜)
    - `zhihu` (知乎热榜)
    - `baidu` (百度热搜)
    - `sspai` (少数派热门)
*   **返回格式样例**：
```json
{
  "success": true,
  "data": [
    {
      "title": "话题标题文本",
      "url": "跳转链接",
      "extra": "热度指数 (可能为字符串或字典)"
    }
  ]
}
```

### 1.2 RedFoxHub (微信公众号 10w+ 爆款)
*   **请求类型**：`POST`
*   **API 终结点**：`https://redfox.hk/story/api/cozeSkill/getWxDataByCategoryAndTime`
*   **请求头**：`X-API-KEY: <REDFOX_API_KEY>`
*   **入参 Body**：
```json
{
  "type": "总排名",
  "startDate": "YYYY-MM-DD",
  "endDate": "YYYY-MM-DD"
}
```

### 1.3 RedFoxHub (小红书热门搜索)
*   **请求类型**：`POST`
*   **API 终结点**：`https://redfox.hk/story/api/xhsUser/searchArticle`
*   **请求头**：`X-API-KEY: <REDFOX_API_KEY>`
*   **入参 Body**：
```json
{
  "keyword": "关键词（如 AI/Obsidian/副业）",
  "offset": 0,
  "sortType": "hottest"
}
```

---

## 2. 飞书多维表格（选题库）API 字段字典

当向飞书推送选题时，请求 `https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records` 进行创建：

| 飞书字段名称 (Field) | 字段类型 (Type) | 写入规则 |
| :--- | :--- | :--- |
| `task_id` | 文本 (Text) | 主键，规则：`TS_` + `YYYYMMDD` + `SimHash` |
| `topic_name` | 文本 (Text) | 热点标题文本 |
| `platform` | 单选 (Single Option) | 默认选中 `双端分发` |
| `raw_clipping_link`| 超链接 (Hyperlink) | 原始热搜/爆款的跳转链接 |
| `stage_status` | 单选 (Single Option) | 固定写入 `选题中` |
| `summary` | 文本 (Text) | API 提取的简短摘要或热度说明 |
