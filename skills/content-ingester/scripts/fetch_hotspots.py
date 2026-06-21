import os
import sys
import subprocess
import json
import argparse
import urllib.request
import urllib.parse
import urllib.error
import hashlib
from datetime import datetime, timedelta

# Standard headers to bypass basic anti-scraping
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# --- 1. Pure Python Utility Functions ---

def compute_jaccard_similarity(str1, str2):
    """Compute basic character-level Jaccard similarity to deduplicate news headlines."""
    if not str1 or not str2:
        return 0.0
    set1 = set(str1)
    set2 = set(str2)
    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))
    return intersection / union if union > 0 else 0.0

def generate_task_id(title, source):
    """Generate a unique task_id based on date and topic headline hash."""
    date_str = datetime.now().strftime("%Y%m%d")
    title_hash = hashlib.md5(title.strip().encode('utf-8')).hexdigest()[:8]
    return f"TS_{date_str}_{source}_{title_hash}"

def clean_extra_info(extra, link=""):
    """Clean the extra field from NewsNow into a user-friendly string."""
    if not extra:
        if link and "weibo" in link:
            import urllib.parse
            try:
                parsed = urllib.parse.urlparse(link)
                params = urllib.parse.parse_qs(parsed.query)
                rank = params.get("band_rank")
                if rank:
                    return f"微博热搜第 {rank[0]} 位"
            except Exception:
                pass
        return ""
        
    if isinstance(extra, str):
        if extra.strip() in ("{}", ""):
            return ""
        try:
            parsed_extra = json.loads(extra)
            if isinstance(parsed_extra, dict):
                extra = parsed_extra
        except Exception:
            pass
            
    if isinstance(extra, dict):
        info = extra.get("info", "").strip()
        hover = extra.get("hover", "").strip()
        
        rank_str = ""
        if link and "weibo" in link:
            import urllib.parse
            try:
                parsed = urllib.parse.urlparse(link)
                params = urllib.parse.parse_qs(parsed.query)
                rank = params.get("band_rank")
                if rank:
                    rank_str = f"微博热搜第 {rank[0]} 位"
            except Exception:
                pass
                
        parts = []
        if rank_str:
            parts.append(rank_str)
        if info:
            parts.append(f"热度: {info}")
        if hover:
            parts.append(f"简介: {hover}")
            
        return " | ".join(parts)
        
def load_env_keys():
    """Load API keys from aws.env at workspace root."""
    from pathlib import Path
    env_path = Path("aws.env") if Path("aws.env").exists() else (Path(__file__).parents[6] / "aws.env" if len(Path(__file__).parents) > 6 else Path(__file__).parents[4] / "aws.env")
    keys = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                keys[k.strip()] = v.strip()
    return keys

# --- 2. Ingestion Logic ---

def fetch_newsnow_source(source_id):
    url = f"https://newsnow.busiyi.world/api/s?id={source_id}"
    req = urllib.request.Request(url, headers=HEADERS)
    import time
    max_retries = 3
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                items = res_data.get('data', []) or res_data.get('items', [])
                return items if isinstance(items, list) else []
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"[WARN] Attempt {attempt+1} failed for NewsNow source '{source_id}': {e}. Retrying in 2s...", file=sys.stderr)
                time.sleep(2)
            else:
                print(f"[WARN] Failed to fetch NewsNow source '{source_id}' after {max_retries} attempts: {e}", file=sys.stderr)
                return []

def fetch_redfox_topics(api_key):
    """Fetch expert WeChat/AI tracking from RedFoxHub API."""
    url = "https://redfox.hk/story/api/cozeSkill/getWxDataByCategoryAndTime"
    
    # Calculate a 2-day sliding window to ensure we get rankings even on early morning runs
    today_dt = datetime.now()
    three_days_ago = today_dt - timedelta(days=3)
    start_date = three_days_ago.strftime("%Y-%m-%d")
    end_date = today_dt.strftime("%Y-%m-%d")
    
    payload = json.dumps({
        "type": "总排名",
        "startDate": start_date,
        "endDate": end_date
    }).encode('utf-8')
    
    headers = {
        **HEADERS,
        'X-API-KEY': api_key,
        'Content-Type': 'application/json'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            data = res_data.get('data', {})
            
            raw_items = []
            if isinstance(data, dict):
                # We pull from both 10w+ list and original list
                raw_items.extend(data.get('tenWReadingRank', []) or [])
                raw_items.extend(data.get('originalRank', []) or [])
                
            # Blacklist of WeChat author names (corporate, official promo)
            author_blacklist = [
                "网上国网", "国家电网", "南方电网", "中国石化", "中国石油", "中国海油",
                "中国建设银行", "中国工商银行", "中国农业银行", "中国银行", "招商银行", "交通银行", "邮储银行", "浦发银行", "兴业银行", "民生银行", "中信银行", "光大银行", "平安银行",
                "南方航空", "东方航空", "国际航空", "海南航空", "厦门航空", "四川航空",
                "王者荣耀", "和平精英", "腾讯游戏", "网易游戏", "米哈游", "微信派", "腾讯充值", "支付宝",
                "麦当劳", "肯德基", "星巴克", "瑞幸咖啡", "喜茶", "奈雪的茶",
                "山姆", "Sam", "Costco", "开市客", "工会", "共青团", "发布", "地铁", "公交", 
                "气象", "政府", "局", "厅", "处", "委", "移动", "联通", "电信", "彩票", "福彩", "体彩", "局王", "客服", "安全中心"
            ]
            
            # Blacklist of WeChat title keywords (marketing/promotional messages, low value market reports)
            title_blacklist = [
                "领券", "立减", "充值", "返现", "降价", "红包", "特供", "开奖", "彩票", "体验", "福利", 
                "金银卡", "金卡", "银卡", "缴费", "电费", "话费", "新赛季", "皮肤碎片", "限定史诗", 
                "活动提醒", "中奖", "开奖结果", "A股午评", "A股收评", "A股盘前", "收评：", "午评："
            ]
            
            normalized = []
            for item in raw_items:
                title = item.get("title", "").strip()
                link = item.get("oriUrl", "").strip()
                author = item.get("userName", "红狐数据").strip()
                read_num = item.get("clicksCount", "10w+")
                
                if not title:
                    continue
                    
                # Filter out corporate/official accounts (官号)
                is_blacklist_author = any(kw in author for kw in author_blacklist)
                is_blacklist_title = any(kw in title for kw in title_blacklist)
                
                if is_blacklist_author or is_blacklist_title:
                    continue
                    
                normalized.append({
                    "title": title,
                    "link": link,
                    "source": "redfox_wechat",
                    "summary": f"阅读数: {read_num} | 公众号: {author}"
                })
            return normalized
    except Exception as e:
        print(f"[WARN] Failed to fetch RedFoxHub API: {e}", file=sys.stderr)
        return []

def fetch_redfox_xhs(api_key, keyword):
    """Fetch Xiaohongshu trending articles by keyword from RedFoxHub API."""
    url = "https://redfox.hk/story/api/xhsUser/searchArticle"
    payload = json.dumps({
        "keyword": keyword,
        "offset": 0,
        "sortType": "hottest"
    }).encode('utf-8')
    
    headers = {
        'X-API-KEY': api_key,
        'Content-Type': 'application/json',
        'User-Agent': 'Mozilla/5.0'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            data = res_data.get('data', {})
            items = []
            if isinstance(data, dict):
                items = data.get('list', []) or data.get('items', [])
            elif isinstance(data, list):
                items = data
                
            normalized = []
            # We take only top 5 to keep context size clean
            for item in items[:5]:
                title = item.get("workTitle", "").strip()
                desc = item.get("workDesc", "").strip()
                link = item.get("workUrl", "").strip()
                author = item.get("accountNickname", "小红书博主").strip()
                likes = item.get("workLikedCount", 0)
                collects = item.get("workCollectedCount", 0)
                
                # If title is empty, use description's first line or snippet
                if not title and desc:
                    title = desc.split("\n")[0][:40].strip()
                    
                if title:
                    normalized.append({
                        "title": title,
                        "link": link,
                        "source": "redfox_xhs",
                        "summary": f"点赞: {likes} | 收藏: {collects} | 作者: {author}"
                    })
            return normalized
    except Exception as e:
        print(f"[WARN] Failed to fetch RedFoxHub XHS search for '{keyword}': {e}", file=sys.stderr)
        return []

# --- 3. DeepSeek AI Summarization Logic ---

def call_deepseek_api(api_key, items, mode="daily"):
    """Call DeepSeek API to distill high-value writing topics depending on the mode."""
    url = "https://api.deepseek.com/v1/chat/completions"
    
    # Format raw items to compress prompt context size
    data_list = []
    for idx, item in enumerate(items, 1):
        data_list.append(f"{idx}. [{item['source']}] {item['title']} - {item['summary']}")
    raw_text = "\n".join(data_list)
    
    if mode == "daily":
        system_prompt = """你是一个自媒体内容总监。你的任务是从一堆今日微博、知乎、百度、少数派热搜榜单中，过滤掉无写作价值的纯娱乐八卦、地方公告等。
提炼并聚合出 3-5 个最能反映当下公众关注趋势、具有大众社会共鸣、民生焦虑或科技科普价值的核心话题。
对于提炼出来的每个核心选题，你必须指明它是基于输入列表中的哪几个热点序号归纳出来的（使用1-based整数列表）。
你必须严格以 JSON 格式输出。格式如下：
{
  "topics": [
    {
      "title": "话题简明标题",
      "tag": "领域分类（如 AI科技/职场成长/心理焦虑/商业趋势/社会民生）",
      "pain_point": "核心痛点（该话题击中了读者的什么痛点或困惑？一句话说明）",
      "concept": "推荐写作切入视角（科普的底层概念、原创观点、或具有争议性的切入视角）",
      "cases_references": "原始资料中的关联热搜线索简述",
      "cases_indices": [1, 3]
    }
  ]
}"""
    elif mode == "weekly":
        system_prompt = """你是一个自媒体内容总监。你的任务是从微信公众号 10w+ 爆款文章中，提炼并聚合出 3-5 个最值得学习的爆款写作话题、叙事手法或深度情感/行业分析角度。
请特别分析这些公众号文章是如何进行“痛点痛击”和引发“朋友圈转发共鸣”的，提供适合我们参考的自媒体选题切入视角。
对于提炼出来的每个核心选题，你必须指明它是基于输入列表中的哪几个文章序号归纳出来的（使用1-based整数列表）。
你必须严格以 JSON 格式输出。格式如下：
{
  "topics": [
    {
      "title": "爆款选题标题",
      "tag": "领域分类（如 情感共鸣/职场成长/商业深度/社会观察）",
      "pain_point": "爆款核心痛点（引发读者深度赞同/转发的痛点）",
      "concept": "推荐写作切入与借鉴写法（借鉴其何种叙事套路、观点反差或金句风格）",
      "cases_references": "原始爆款文章标题与具体的公众号名称",
      "cases_indices": [1, 2]
    }
  ]
}"""
    elif mode == "xhs":
        system_prompt = """你是一个自媒体视觉总监与内容设计师。你的任务是从小红书热门笔记中，提炼并分析当下年轻人最关注的干货、实用技巧或生活痛点。
请特别拆解这些爆款笔记的“视觉钩子（Hook）”与“文案诱饵”，并转化为我们可以直接借鉴的图文选题切入与配图思路。
对于提炼出来的每个核心选题，你必须指明它是基于输入列表中的哪几个笔记序号归纳出来的（使用1-based整数列表）。
你必须严格以 JSON 格式输出。格式如下：
{
  "topics": [
    {
      "title": "小红书爆款选题",
      "tag": "领域分类（如 效率工具/搞钱副业/个人成长/生活避坑）",
      "pain_point": "年轻人痛点与困惑（为什么这条笔记会爆？）",
      "concept": "推荐文案设计与配图视觉指南（可对标的文案套路及MJ图文构图画面建议）",
      "cases_references": "原始小红书笔记标题与作者昵称",
      "cases_indices": [1, 2]
    }
  ]
}"""
    else:
        system_prompt = "请提炼3-5个高价值自媒体选题并返回选题列表（包含 cases_indices 字段对应输入的1-based序号）。"

    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"这是原始抓取的热点数据列表：\n{raw_text}\n\n请提炼 3-5 个核心选题并按 JSON 输出："}
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"}
    }).encode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'User-Agent': 'Mozilla/5.0'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            res = json.loads(response.read().decode('utf-8'))
            choice = res.get("choices", [{}])[0]
            content = choice.get("message", {}).get("content", "{}")
            try:
                return json.loads(content).get("topics", [])
            except json.JSONDecodeError as jde:
                print(f"[ERROR] JSONDecodeError parsing DeepSeek response content: {jde}", file=sys.stderr)
                print(f"RAW CONTENT:\n{content}\n", file=sys.stderr)
                return []
    except Exception as e:
        print(f"[WARN] Failed to call DeepSeek API: {e}", file=sys.stderr)
        return []

def package_topic_via_deepseek(api_key, topic_title, topic_summary):
    """Call DeepSeek API to package the topic into 5 titles, summary, and outline."""
    url = "https://api.deepseek.com/v1/chat/completions"
    
    system_prompt = """你是一位顶尖的自媒体爆款策划总监。你的任务是针对用户提供的一个全网社会/科技/心理热点，进行“爆款内容选题孵化”。
你必须生成以下内容：
1. 五种不同自媒体风格的爆款标题候选：
   - 悬念型：激发强烈好奇心
   - 干货型：强调高价值、实用性
   - 数字型：用精确数据或数量感抓人
   - 反问型：引发自我审视或辩论
   - 故事型：引入生活场景或戏剧感
2. 文章摘要/引子：一小段吸睛的话（80-128字），用于引出文章。
3. 详细大纲与思路：采用“问题 - 概念 - 观点 - 案例 - 方案”五步法，给出可执行的文章框架。

你必须严格以 JSON 格式输出。格式如下：
{
  "recommended_title": "你最推荐的一个主标题（作为最终选题名称）",
  "titles": {
    "suspense": "悬念型标题",
    "dry_goods": "干货型标题",
    "numbers": "数字型标题",
    "question": "反问型标题",
    "story": "故事型标题"
  },
  "summary": "文章摘要引子（字数80-128字，不含AI感废话）",
  "outline": "大纲内容（包含【问题】、【概念】、【观点】、【案例】、【方案】各部分的写作指导建议）"
}"""

    user_content = f"热点话题：{topic_title}\n背景与痛点：{topic_summary}"
    
    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ],
        "temperature": 0.7,
        "response_format": {"type": "json_object"}
    }).encode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'User-Agent': 'Mozilla/5.0'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            res = json.loads(response.read().decode('utf-8'))
            choice = res.get("choices", [{}])[0]
            content = choice.get("message", {}).get("content", "{}")
            return json.loads(content)
    except Exception as e:
        print(f"[WARN] DeepSeek packaging failed: {e}", file=sys.stderr)
        return None

def write_to_feishu_topics_table(lark_cli_path, base_token, table_id, topic_name, titles_formatted, outline, summary, source_hotspot):
    """Insert a packaged topic into the Feishu topics table."""
    topic_fields = ["选题名称", "5种风格爆款标题候选", "选题大纲与思路", "文章摘要/引子", "选题状态", "来源热点", "孵化时间"]
    topic_row = [
        topic_name,
        titles_formatted,
        outline,
        summary,
        "待创作",
        source_hotspot,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ]
    payload = {"fields": topic_fields, "rows": [topic_row]}
    
    cmd_create = [
        str(lark_cli_path),
        "base",
        "+record-batch-create",
        "--base-token", base_token,
        "--table-id", table_id,
        "--json", json.dumps(payload, ensure_ascii=False)
    ]
    subprocess.run(cmd_create, capture_output=True)

# --- 4. Feishu API Sync Integration ---

def get_feishu_tenant_access_token(app_id, app_secret):
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    payload = json.dumps({
        "app_id": app_id,
        "app_secret": app_secret
    }).encode('utf-8')
    headers = {'Content-Type': 'application/json'}
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            res = json.loads(response.read().decode('utf-8'))
            return res.get("tenant_access_token")
    except Exception as e:
        print(f"[ERROR] Failed to get Feishu token: {e}", file=sys.stderr)
        return None

def map_source_to_feishu(raw_src):
    """Map raw source ids to Feishu select field options."""
    if raw_src == "weibo":
        return "微博"
    elif raw_src == "zhihu":
        return "知乎"
    elif raw_src == "baidu":
        return "百度"
    elif raw_src == "sspai":
        return "少数派"
    elif raw_src == "redfox_wechat":
        return "微信周报"
    elif raw_src == "redfox_xhs":
        return "小红书趋势"
    else:
        return "其他"

def write_to_feishu_table_api(token, app_token, table_id, items):
    """Write normalized hotspots into Feishu Bitable using direct HTTP API."""
    url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    
    title_to_id = {}
    for item in items:
        raw_src = item["source"]
        src = map_source_to_feishu(raw_src)
            
        grab_date = int(datetime.now().timestamp() * 1000)
        
        payload = json.dumps({
            "fields": {
                "热点标题/关键词": item["title"],
                "热点来源": src,
                "热度数据": item["summary"],
                "参考链接": {
                    "text": "点击打开",
                    "link": item["link"]
                } if item["link"] else None,
                "筛选状态": "待筛选",
                "抓取日期": grab_date
            }
        }).encode('utf-8')
        
        req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                res = json.loads(response.read().decode('utf-8'))
                if res.get("code") == 0:
                    rec_id = res.get("data", {}).get("record", {}).get("record_id")
                    if rec_id:
                        title_to_id[item["title"]] = rec_id
        except Exception as e:
            print(f"[WARN] Failed to write to Feishu table via API: {e}", file=sys.stderr)
    return title_to_id

def write_to_feishu_table_cli(lark_cli_path, base_token, table_id, items):
    """Write normalized hotspots into Feishu Bitable using lark-cli."""
    fields = ["热点标题/关键词", "热点来源", "热度数据", "参考链接", "筛选状态", "抓取日期"]
    
    rows = []
    for item in items:
        raw_src = item["source"]
        src = map_source_to_feishu(raw_src)
            
        grab_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        rows.append([
            item["title"],
            src,
            item["summary"],
            item["link"] or "",
            "待筛选",
            grab_date
        ])
        
    import subprocess
    title_to_id = {}
    batch_size = 100
    for i in range(0, len(rows), batch_size):
        batch_rows = rows[i:i+batch_size]
        batch_items = items[i:i+batch_size]
        payload = {
            "fields": fields,
            "rows": batch_rows
        }
        cmd = [
            str(lark_cli_path),
            "base",
            "+record-batch-create",
            "--base-token", base_token,
            "--table-id", table_id,
            "--json", json.dumps(payload, ensure_ascii=False)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if res.returncode == 0:
            try:
                res_data = json.loads(res.stdout)
                rec_ids = res_data.get("data", {}).get("record_id_list", [])
                for idx, r_item in enumerate(batch_items):
                    if idx < len(rec_ids):
                        title_to_id[r_item["title"]] = rec_ids[idx]
            except Exception as e:
                print(f"[WARN] Failed to parse record IDs: {e}", file=sys.stderr)
        else:
            print(f"[WARN] Batch insert failed: {res.stderr}", file=sys.stderr)
            
    return title_to_id

# --- 5. Newsletter Generation (HTML & MD) ---

def generate_local_daily_html(items, ai_topics, template_path, output_dir, mode="daily", xhs_keywords=""):
    """Compile the HTML report using the glassmorphism template."""
    today = datetime.now().strftime("%Y-%m-%d")
    os.makedirs(output_dir, exist_ok=True)
    
    if mode == "daily":
        filename = f"微信日报_{today}.html"
        title_text = "微信日报社交热点监测"
        subtitle_text = f"监测日期: {today} · AI 过滤提炼版本 (公众关注趋势)"
    elif mode == "weekly":
        filename = f"微信周报_公众号爆款_{today}.html"
        title_text = "微信周报 (公众号爆款文章)"
        subtitle_text = f"监测日期: {today} · AI 过滤提炼版本 (爆款写法与叙事分析)"
    elif mode == "xhs":
        filename = f"小红书热点分析_{today}.html"
        title_text = f"小红书热点分析 ({xhs_keywords})"
        subtitle_text = f"监测日期: {today} · AI 过滤提炼版本 (视觉与文案设计)"
    else:
        filename = f"热点日报_{today}.html"
        title_text = "热点监测日报"
        subtitle_text = f"监测日期: {today} · AI 过滤提炼版本"
        
    out_file = os.path.join(output_dir, filename)
    
    # Read HTML Template
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            template = f.read()
    except Exception as e:
        print(f"[WARN] Failed to read HTML template '{template_path}': {e}. Using inline fallback.", file=sys.stderr)
        # Fallback minimal HTML
        template = "<html><body><h1>微信日报 {date}</h1>{ai_summary_cards}<h2>全量原始列表</h2>{raw_sources_list}</body></html>"

    # 1. Distill Cards HTML
    ai_cards_html = ""
    for topic in ai_topics:
        ai_cards_html += f"""
        <div class="topic-card">
            <div class="topic-header">
                <div class="topic-title">{topic.get('title', '无标题选题')}</div>
                <div class="topic-badge">{topic.get('tag', '未分类')}</div>
            </div>
            <div class="topic-detail">
                <strong>💡 写作切入视角:</strong> {topic.get('concept', '')}
            </div>
            <div class="topic-meta">
                <div class="meta-row">
                    <div class="meta-label">核心痛点:</div>
                    <div class="meta-val">{topic.get('pain_point', '')}</div>
                </div>
                <div class="meta-row">
                    <div class="meta-label">信源线索:</div>
                    <div class="meta-val">{topic.get('cases_references', '')}</div>
                </div>
            </div>
        </div>
        """

    # 2. Raw Sources Accordions HTML
    grouped = {}
    for item in items:
        src = item["source"]
        if src not in grouped:
            grouped[src] = []
        grouped[src].append(item)
        
    source_names = {
        "weibo": "微博热搜 🔥",
        "zhihu": "知乎热榜 💡",
        "baidu": "百度热搜 🔍",
        "sspai": "少数派热门 💻",
        "redfox_wechat": "红狐微信爆款 📈",
        "redfox_xhs": "红狐小红书热门 📕"
    }
    
    sources_html = ""
    for src, src_items in grouped.items():
        list_items_html = ""
        for item in src_items:
            list_items_html += f"""
            <li class="raw-item">
                <a class="raw-link" href="{item['link']}" target="_blank">{item['title']}</a>
                <span class="raw-extra">{item['summary']}</span>
            </li>
            """
        sources_html += f"""
        <details>
            <summary>{source_names.get(src, src)} ({len(src_items)})</summary>
            <ul class="raw-list">
                {list_items_html}
            </ul>
        </details>
        """

    # 3. Assemble and write
    template = template.replace("{date}", today)
    template = template.replace("<title>Content OS 微信日报 - {date}</title>", f"<title>Content OS - {title_text}</title>")
    template = template.replace("<h1>微信日报社交热点监测</h1>", f"<h1>{title_text}</h1>")
    template = template.replace("<div class=\"subtitle\">监测日期: {date} · AI 过滤提炼版本</div>", f"<div class=\"subtitle\">{subtitle_text}</div>")
    template = template.replace("{ai_summary_cards}", ai_cards_html or "<p style='color: var(--text-muted);'>今日无 AI 提炼选题。</p>")
    template = template.replace("{raw_sources_list}", sources_html)
    
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(template)
        
    return out_file

def generate_local_daily_report(items, ai_topics, output_dir, mode="daily", xhs_keywords=""):
    """Compile the Markdown index report."""
    today = datetime.now().strftime("%Y-%m-%d")
    os.makedirs(output_dir, exist_ok=True)
    
    if mode == "daily":
        filename = f"微信日报_{today}.md"
        title_text = f"微信日报社交热点监测汇总 ({today})"
    elif mode == "weekly":
        filename = f"微信周报_公众号爆款_{today}.md"
        title_text = f"微信周报公众号爆款监测汇总 ({today})"
    elif mode == "xhs":
        filename = f"小红书热点分析_{today}.md"
        title_text = f"小红书热点分析汇总 ({xhs_keywords}) ({today})"
    else:
        filename = f"热点日报_{today}.md"
        title_text = f"热点监测日报汇总 ({today})"
        
    report_path = os.path.join(output_dir, filename)
    
    # Categorize by source
    grouped = {}
    for item in items:
        src = item["source"]
        if src not in grouped:
            grouped[src] = []
        grouped[src].append(item)
        
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"---\ncreated: {today}\ntags:\n  - 微信日报输入\n  - 社交热点\n---\n")
        f.write(f"# {title_text}\n\n")
        f.write("> 💡 日报网页版已渲染为 HTML 格式并保存在同级目录下，包含 AI 智能过滤提炼卡片。本文件仅作为 Markdown 文本索引归档。\n\n")
        
        # 1. AI distilled topics in MD
        f.write("## 🤖 AI 智能热点提炼\n\n")
        if ai_topics:
            for idx, topic in enumerate(ai_topics, 1):
                f.write(f"### {idx}. {topic.get('title')} (`{topic.get('tag')}`)\n")
                f.write(f"- 💥 **核心痛点**: {topic.get('pain_point')}\n")
                f.write(f"- 💡 **写作切入点**: {topic.get('concept')}\n")
                f.write(f"- 🔍 **信源线索**: {topic.get('cases_references')}\n\n")
        else:
            f.write("（今日无 AI 提炼热点）\n\n")
            
        f.write("---\n\n## 原始信源列表\n\n")
        source_names = {
            "weibo": "微博热搜 🔥",
            "zhihu": "知乎热榜 💡",
            "baidu": "百度热搜 🔍",
            "sspai": "少数派热门 💻",
            "redfox_wechat": "红狐微信爆款 📈",
            "redfox_xhs": "红狐小红书热门 📕"
        }
        
        for src, src_items in grouped.items():
            name = source_names.get(src, f"外部信源 ({src})")
            f.write(f"### 【{name}】\n\n")
            for idx, item in enumerate(src_items, 1):
                title = item["title"]
                link = item["link"]
                extra = item["summary"]
                
                link_str = f"[{title}]({link})" if link else title
                extra_str = f" (`{extra}`)" if extra else ""
                f.write(f"{idx}. {link_str}{extra_str}\n")
            f.write("\n")
            
    return report_path

# --- 6. Main Loop ---

def main():
    parser = argparse.ArgumentParser(description="Ingest hotspots under a systematic, tiered structure.")
    parser.add_argument("--mode", choices=["daily", "weekly", "xhs"], default="daily", help="Tiered ingestion mode: daily (NewsNow), weekly (WeChat Public Account), or xhs (Xiaohongshu search)")
    parser.add_argument("--xhs_keywords", default="AI,Obsidian,副业", help="Comma-separated keywords for Xiaohongshu search")
    args = parser.parse_args()
    
    raw_data = []
    redfox_key = os.environ.get("REDFOX_API_KEY")
    
    # 1. Fetch NewsNow (Daily Mode Only - Free)
    if args.mode == "daily":
        newsnow_sources = {
            'weibo': '微博热搜',
            'zhihu': '知乎热榜',
            'baidu': '百度热搜',
            'sspai': '少数派热门'
        }
        print("[INFO] Running in Daily mode: fetching NewsNow sources...", file=sys.stderr)
        for sid in newsnow_sources.keys():
            items = fetch_newsnow_source(sid)
            for item in items[:15]:
                title = item.get('title', '').strip()
                link = item.get('link', '').strip() or item.get('url', '').strip()
                extra = item.get('extra', '')
                extra_str = clean_extra_info(extra, link)
                
                if title:
                    raw_data.append({
                        "title": title,
                        "link": link,
                        "source": sid,
                        "summary": extra_str.strip() if extra_str else ""
                    })
                    
    # 2. Fetch RedFoxHub WeChat (Weekly Mode Only)
    elif args.mode == "weekly":
        if not redfox_key:
            print("[ERROR] REDFOX_API_KEY environment variable is required for weekly mode.", file=sys.stderr)
            sys.exit(1)
        print("[INFO] Running in Weekly mode: fetching RedFoxHub WeChat rankings...", file=sys.stderr)
        rf_items = fetch_redfox_topics(redfox_key)
        raw_data.extend(rf_items)
        
    # 3. Fetch RedFoxHub Xiaohongshu (XHS Mode Only)
    elif args.mode == "xhs":
        if not redfox_key:
            print("[ERROR] REDFOX_API_KEY environment variable is required for xhs mode.", file=sys.stderr)
            sys.exit(1)
        print("[INFO] Running in XHS mode: fetching RedFoxHub Xiaohongshu search results...", file=sys.stderr)
        xhs_keywords = [k.strip() for k in args.xhs_keywords.split(",") if k.strip()]
        for kw in xhs_keywords:
            xhs_items = fetch_redfox_xhs(redfox_key, kw)
            raw_data.extend(xhs_items)
            
    # 4. Deduplication (Exact + Jaccard similarity)
    unique_items = []
    seen_titles = set()
    
    for item in raw_data:
        title = item["title"]
        # Exact match check
        if title in seen_titles:
            continue
            
        # Character Jaccard similarity check (threshold > 0.6 means duplicate)
        is_duplicate = False
        for seen in seen_titles:
            if compute_jaccard_similarity(title, seen) > 0.6:
                is_duplicate = True
                break
                
        if not is_duplicate:
            seen_titles.add(title)
            # Add unique task ID
            item["id"] = generate_task_id(title, item["source"])
            unique_items.append(item)
            
    # Load environment / config keys
    keys = load_env_keys()
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY") or keys.get("WRITING_MODEL_API_KEY")
    
    feishu_app_id = os.environ.get("FEISHU_APP_ID")
    feishu_app_secret = os.environ.get("FEISHU_APP_SECRET")
    feishu_app_token = os.environ.get("FEISHU_APP_TOKEN") or "MDVwblrK6anBrQszmAhcWdUTnFd"
    feishu_table_id = os.environ.get("FEISHU_TABLE_ID") or "tbloti23WkIPhSgN"
    feishu_topics_table = os.environ.get("FEISHU_TOPICS_TABLE_ID") or "tblThefsGxetJLZf"
    
    from pathlib import Path
    lark_cli_path = Path(".agents/tools/lark-cli/lark-cli.exe") if Path(".agents/tools/lark-cli/lark-cli.exe").exists() else (Path(__file__).parents[5] / "tools" / "lark-cli" / "lark-cli.exe" if len(Path(__file__).parents) > 5 else Path(".agents/tools") if Path(".agents/tools").exists() else (Path(__file__).parents[5] / "tools" if len(Path(__file__).parents) > 5 else Path(__file__).parents[3] / "tools") / "lark-cli" / "lark-cli.exe")
    
    # 5. Outgestion (Feishu Sync: Hotspots to 热点库)
    synced_to_feishu = False
    title_to_id = {}
    
    if (feishu_app_id and feishu_app_secret) or lark_cli_path.exists():
        print("[INFO] Feishu config/CLI found. Attempting hotspots sync...", file=sys.stderr)
        if feishu_app_id and feishu_app_secret:
            token = get_feishu_tenant_access_token(feishu_app_id, feishu_app_secret)
            if token:
                title_to_id = write_to_feishu_table_api(token, feishu_app_token, feishu_table_id, unique_items)
                synced_to_feishu = True
        elif lark_cli_path.exists():
            title_to_id = write_to_feishu_table_cli(lark_cli_path, feishu_app_token, feishu_table_id, unique_items)
            synced_to_feishu = True
            
    feishu_count = len(title_to_id)
    
    # 6. Call DeepSeek for AI Summarization & packaged topics to 选题库
    ai_topics = []
    if deepseek_key and unique_items:
        print(f"[INFO] DeepSeek API Key found. Distilling hot topics for mode '{args.mode}'...", file=sys.stderr)
        ai_topics = call_deepseek_api(deepseek_key, unique_items, mode=args.mode)
        print(f"[INFO] Successfully distilled {len(ai_topics)} topics via DeepSeek.", file=sys.stderr)
        
        # Package and sync distilled topics directly to 选题库
        if lark_cli_path.exists() and synced_to_feishu:
            print(f"[INFO] Packaging and syncing {len(ai_topics)} distilled topics to '选题库'...", file=sys.stderr)
            for topic in ai_topics:
                topic_title = topic.get("title")
                topic_desc = f"痛点: {topic.get('pain_point')} | 概念: {topic.get('concept')} | 信源: {topic.get('cases_references')}"
                
                # Package it
                print(f"[INFO] Packaging topic via DeepSeek: {topic_title}...", file=sys.stderr)
                packaged = package_topic_via_deepseek(deepseek_key, topic_title, topic_desc)
                if packaged:
                    # Format titles
                    titles_dict = packaged.get("titles", {})
                    titles_formatted = (
                        f"1. 悬念型：{titles_dict.get('suspense', '')}\n"
                        f"2. 干货型：{titles_dict.get('dry_goods', '')}\n"
                        f"3. 数字型：{titles_dict.get('numbers', '')}\n"
                        f"4. 反问型：{titles_dict.get('question', '')}\n"
                        f"5. 故事型：{titles_dict.get('story', '')}"
                    )
                    recommended_title = packaged.get("recommended_title") or topic_title
                    outline = packaged.get("outline", "")
                    summary = packaged.get("summary", "")
                    
                    # Match distilled topic to the record IDs of source hotspots in 热点库
                    # Match distilled topic to the record IDs of source hotspots in 热点库 using cases_indices
                    cases_indices = topic.get("cases_indices", [])
                    linked_record_ids = []
                    for idx in cases_indices:
                        try:
                            idx_int = int(idx)
                            if 1 <= idx_int <= len(unique_items):
                                item = unique_items[idx_int-1]
                                r_id = title_to_id.get(item["title"])
                                if r_id:
                                    linked_record_ids.append(r_id)
                        except (ValueError, TypeError):
                            pass
                            
                    # Fallback to robust bigram matching if indices lookup resolved nothing
                    if not linked_record_ids:
                        cases_ref = topic.get("cases_references", "")
                        topic_content = topic_title + " " + topic_desc + " " + cases_ref
                        
                        def get_bigrams(s):
                            s_clean = "".join(c for c in s if c.isalnum())
                            return set(s_clean[i:i+2] for i in range(len(s_clean)-1))
                            
                        def get_digits(s):
                            import re
                            return set(re.findall(r'\d+', s))
                            
                        topic_bigrams = get_bigrams(topic_content)
                        ref_bigrams = get_bigrams(cases_ref)
                        title_bigrams = get_bigrams(topic_title)
                        topic_digits = get_digits(topic_content)
                        
                        for title, r_id in title_to_id.items():
                            clean_title = "".join(c for c in title if c.isalnum())
                            clean_ref = "".join(c for c in cases_ref if c.isalnum())
                            clean_desc = "".join(c for c in topic_desc if c.isalnum())
                            clean_topic_title = "".join(c for c in topic_title if c.isalnum())
                            
                            # 1. Substring check
                            sub_match = (
                                clean_title in clean_ref or 
                                clean_title in clean_desc or 
                                clean_topic_title in clean_title or 
                                clean_title in clean_topic_title or
                                title in cases_ref or
                                title in topic_desc
                            )
                            
                            # 2. Number alignment check (if both have numbers, at least one number must overlap)
                            h_digits = get_digits(title)
                            number_aligns = True
                            if h_digits and topic_digits:
                                if not h_digits.intersection(topic_digits):
                                    number_aligns = False
                                    
                            # 3. Bigram overlap recall
                            h_bigrams = get_bigrams(title)
                            
                            recall_h_in_topic = len(h_bigrams.intersection(topic_bigrams)) / len(h_bigrams) if len(h_bigrams) > 0 else 0.0
                            recall_ref_in_h = len(ref_bigrams.intersection(h_bigrams)) / len(ref_bigrams) if len(ref_bigrams) > 0 else 0.0
                            recall_title_in_h = len(title_bigrams.intersection(h_bigrams)) / len(title_bigrams) if len(title_bigrams) > 0 else 0.0
                            
                            matched = False
                            if number_aligns:
                                if sub_match:
                                    matched = True
                                elif recall_h_in_topic > 0.4:
                                    matched = True
                                elif recall_ref_in_h > 0.4:
                                    matched = True
                                elif recall_title_in_h > 0.4:
                                    matched = True
                                    
                            if matched:
                                linked_record_ids.append(r_id)
                    
                    # Write to Feishu
                    write_to_feishu_topics_table(
                        lark_cli_path,
                        feishu_app_token,
                        feishu_topics_table,
                        recommended_title,
                        titles_formatted,
                        outline,
                        summary,
                        linked_record_ids
                    )
                    print(f"[OK] Synced topic to '选题库': '{recommended_title}'", file=sys.stderr)
    else:
        print("[WARN] DeepSeek API Key or unique items missing. Skipping AI summarization.", file=sys.stderr)
            
    # Generate local Daily HTML and MD files
    out_dir = r"d:\Obsidian_valt\IOTO简悦\1-输入\原始资料\clippings"
    template_path = r"d:\Obsidian_valt\IOTO简悦\.agents\skills\1. content-ingester\assets\daily_report_template.html"
    
    local_html_path = generate_local_daily_html(unique_items, ai_topics, template_path, out_dir, mode=args.mode, xhs_keywords=args.xhs_keywords)
    local_md_path = generate_local_daily_report(unique_items, ai_topics, out_dir, mode=args.mode, xhs_keywords=args.xhs_keywords)
    
    print(f"[INFO] Generated local files for mode '{args.mode}' successfully.", file=sys.stderr)
    
    # Output JSON schema for Agent stdout capturing
    output = {
        "success": True,
        "synced_to_feishu": synced_to_feishu,
        "feishu_record_count": feishu_count,
        "local_html_path": local_html_path.replace("\\", "/"),
        "local_md_path": local_md_path.replace("\\", "/"),
        "total_hotspots_count": len(unique_items),
        "ai_topics_count": len(ai_topics)
    }
    print(json.dumps(output, ensure_ascii=True))

if __name__ == "__main__":
    main()
