import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

def load_env_keys():
    """Load API keys from aws.env at workspace root."""
    env_path = Path("aws.env")
    keys = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                keys[k.strip()] = v.strip()
    return keys

def call_deepseek_api(api_key, hotspot_title, hotspot_summary):
    """Call DeepSeek API to package the hotspot into 5 titles, summary, and outline."""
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

    user_content = f"热点标题：{hotspot_title}\n热度数据与内容简述：{hotspot_summary}"
    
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
        print(f"[WARN] DeepSeek API call failed: {e}", file=sys.stderr)
        return None

def main():
    base_token = "MDVwblrK6anBrQszmAhcWdUTnFd"
    hotspots_table = "tbloti23WkIPhSgN" # 热点库
    topics_table = "tblThefsGxetJLZf"   # 选题库
    
    lark_cli_path = Path(".agents/tools/lark-cli/lark-cli.exe") if Path(".agents/tools/lark-cli/lark-cli.exe").exists() else (Path(__file__).parents[5] / "tools" / "lark-cli" / "lark-cli.exe" if len(Path(__file__).parents) > 5 else Path(".agents/tools") if Path(".agents/tools").exists() else (Path(__file__).parents[5] / "tools" if len(Path(__file__).parents) > 5 else Path(__file__).parents[3] / "tools") / "lark-cli" / "lark-cli.exe")
    if not lark_cli_path.exists():
        print(f"[ERROR] lark-cli.exe not found at: {lark_cli_path}", file=sys.stderr)
        sys.exit(1)
        
    keys = load_env_keys()
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY") or keys.get("WRITING_MODEL_API_KEY")
    if not deepseek_key:
        print("[ERROR] DeepSeek API Key (WRITING_MODEL_API_KEY) not found in environment or aws.env", file=sys.stderr)
        sys.exit(1)
        
    # 1. Fetch records from 热点库 where 筛选状态 == 已入选
    print("[INFO] Fetching '已入选' hotspots from Feishu Bitable...")
    filter_json = {
        "logic": "and",
        "conditions": [
            ["筛选状态", "==", "已入选"]
        ]
    }
    
    cmd_fetch = [
        str(lark_cli_path),
        "base",
        "+record-list",
        "--base-token", base_token,
        "--table-id", hotspots_table,
        "--filter-json", json.dumps(filter_json, ensure_ascii=False),
        "--format", "json"
    ]
    
    res_f = subprocess.run(cmd_fetch, capture_output=True, text=True, encoding="utf-8")
            
    if res_f.returncode != 0:
        print(f"[ERROR] Failed to fetch hotspots: {res_f.stderr}", file=sys.stderr)
        sys.exit(1)
        
    res_data = json.loads(res_f.stdout)
    res_data_data = res_data.get("data", {})
    raw_rows = res_data_data.get("data", []) or []
    fields_list = res_data_data.get("fields", [])
    record_ids = res_data_data.get("record_id_list", [])
    
    records = []
    for idx, row in enumerate(raw_rows):
        fields_map = {}
        for f_idx, field_name in enumerate(fields_list):
            if f_idx < len(row):
                fields_map[field_name] = row[f_idx]
        records.append({
            "record_id": record_ids[idx] if idx < len(record_ids) else None,
            "fields": fields_map
        })
        
    if not records:
        print("[OK] No hotspots with status '已入选' found. Nothing to promote.")
        sys.exit(0)
        
    print(f"[INFO] Found {len(records)} hotspot(s) to promote. Processing...")
    
    promoted_record_ids = []
    
    for rec in records:
        record_id = rec.get("record_id")
        fields = rec.get("fields", {})
        title = fields.get("热点标题/关键词")
        summary = fields.get("热度数据", "")
        
        if not title:
            continue
            
        print(f"\n[INFO] Promoting: {title}")
        
        # 2. Call DeepSeek to package the topic
        print("[INFO] Generating titles, summary, and outline via DeepSeek...")
        packaged = call_deepseek_api(deepseek_key, title, summary)
        if not packaged:
            print(f"[WARNING] Skipping {title} due to API failure.")
            continue
            
        # Format the titles
        titles_dict = packaged.get("titles", {})
        titles_formatted = (
            f"1. 悬念型：{titles_dict.get('suspense', '')}\n"
            f"2. 干货型：{titles_dict.get('dry_goods', '')}\n"
            f"3. 数字型：{titles_dict.get('numbers', '')}\n"
            f"4. 反问型：{titles_dict.get('question', '')}\n"
            f"5. 故事型：{titles_dict.get('story', '')}"
        )
        
        # 3. Create record in 选题库
        print("[INFO] Inserting into '选题库'...")
        topic_name = packaged.get("recommended_title") or title
        
        topic_fields = ["选题名称", "5种风格爆款标题候选", "选题大纲与思路", "文章摘要/引子", "选题状态", "来源热点", "孵化时间"]
        topic_row = [
            topic_name,
            titles_formatted,
            packaged.get("outline", ""),
            packaged.get("summary", ""),
            "待创作",
            [record_id],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ]
        
        payload_create = {"fields": topic_fields, "rows": [topic_row]}
        
        cmd_create = [
            str(lark_cli_path),
            "base",
            "+record-batch-create",
            "--base-token", base_token,
            "--table-id", topics_table,
            "--json", json.dumps(payload_create, ensure_ascii=False)
        ]
        
        res_c = subprocess.run(cmd_create, capture_output=True, text=True, encoding="utf-8")
                
        if res_c.returncode != 0:
            print(f"[WARNING] Failed to insert topic: {res_c.stderr}")
            continue
            
        print(f"[OK] Successfully promoted to topic: '{topic_name}'")
        promoted_record_ids.append(record_id)
        
    # 4. Update the promoted hotspots in 热点库 to '已生成选题'
    if promoted_record_ids:
        print(f"\n[INFO] Updating status of {len(promoted_record_ids)} hotspot(s) in '热点库'...")
        update_json = {
            "record_id_list": promoted_record_ids,
            "patch": {
                "筛选状态": "已生成选题"
            }
        }
        
        cmd_update = [
            str(lark_cli_path),
            "base",
            "+record-batch-update",
            "--base-token", base_token,
            "--table-id", hotspots_table,
            "--json", json.dumps(update_json, ensure_ascii=False)
        ]
        res_u = subprocess.run(cmd_update, capture_output=True, text=True, encoding="utf-8")
                
        if res_u.returncode == 0:
            print("[OK] Hotspots status updated successfully!")
        else:
            print(f"[WARNING] Failed to update hotspots status: {res_u.stderr}")

if __name__ == "__main__":
    main()
