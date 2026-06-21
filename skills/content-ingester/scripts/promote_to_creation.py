import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

def clean_filename(name):
    """Strip characters that are illegal on Windows or problematic in filenames."""
    for c in r'\/:*?"<>|':
        name = name.replace(c, '')
    return name.strip()

def main():
    base_token = "MDVwblrK6anBrQszmAhcWdUTnFd"
    topics_table = "tblThefsGxetJLZf"   # 选题库
    creation_table = "tbl2knDYq7X4aae8" # 内容创作表
    
    lark_cli_path = Path(".agents/tools/lark-cli/lark-cli.exe") if Path(".agents/tools/lark-cli/lark-cli.exe").exists() else (Path(__file__).parents[5] / "tools" / "lark-cli" / "lark-cli.exe" if len(Path(__file__).parents) > 5 else Path(".agents/tools") if Path(".agents/tools").exists() else (Path(__file__).parents[5] / "tools" if len(Path(__file__).parents) > 5 else Path(__file__).parents[3] / "tools") / "lark-cli" / "lark-cli.exe")
    if not lark_cli_path.exists():
        print(f"[ERROR] lark-cli.exe not found at: {lark_cli_path}", file=sys.stderr)
        sys.exit(1)
        
    # 1. Fetch records from 选题库 where 选题状态 == 已进入创作
    print("[INFO] Fetching '已进入创作' topics from Feishu Bitable...")
    filter_json = {
        "logic": "and",
        "conditions": [
            ["选题状态", "==", "已进入创作"]
        ]
    }
    
    cmd_fetch = [
        str(lark_cli_path),
        "base",
        "+record-list",
        "--base-token", base_token,
        "--table-id", topics_table,
        "--filter-json", json.dumps(filter_json, ensure_ascii=False),
        "--format", "json"
    ]
    
    res_f = subprocess.run(cmd_fetch, capture_output=True, text=True, encoding="utf-8")
    if res_f.returncode != 0:
        print(f"[ERROR] Failed to fetch topics: {res_f.stderr}", file=sys.stderr)
        sys.exit(1)
        
    res_data = json.loads(res_f.stdout)
    res_data_data = res_data.get("data", {})
    raw_rows = res_data_data.get("data", []) or []
    fields_list = res_data_data.get("fields", [])
    record_ids = res_data_data.get("record_id_list", [])
    
    topics = []
    for idx, row in enumerate(raw_rows):
        fields_map = {}
        for f_idx, field_name in enumerate(fields_list):
            if f_idx < len(row):
                fields_map[field_name] = row[f_idx]
        topics.append({
            "record_id": record_ids[idx] if idx < len(record_ids) else None,
            "fields": fields_map
        })
        
    if not topics:
        print("[OK] No topics with status '已进入创作' found. Nothing to promote.")
        sys.exit(0)
        
    print(f"[INFO] Found {len(topics)} topic(s) to promote. Processing...")
    
    promoted_record_ids = []
    
    for topic in topics:
        record_id = topic.get("record_id")
        fields = topic.get("fields", {})
        topic_name = fields.get("选题名称")
        titles_formatted = fields.get("5种风格爆款标题候选", "")
        outline = fields.get("选题大纲与思路", "")
        summary = fields.get("文章摘要/引子", "")
        source_hotspot = fields.get("来源热点", "")
        incubation_time = fields.get("孵化时间", "")
        
        if not topic_name:
            continue
            
        print(f"\n[INFO] Promoting topic: '{topic_name}'")
        
        # 2. Check if already exists in 内容创作表
        check_filter = {
            "logic": "and",
            "conditions": [
                ["主题简述", "==", topic_name]
            ]
        }
        cmd_check = [
            str(lark_cli_path),
            "base",
            "+record-list",
            "--base-token", base_token,
            "--table-id", creation_table,
            "--filter-json", json.dumps(check_filter, ensure_ascii=False),
            "--format", "json"
        ]
        res_chk = subprocess.run(cmd_check, capture_output=True, text=True, encoding="utf-8")
        is_duplicate = False
        if res_chk.returncode == 0:
            chk_data = json.loads(res_chk.stdout)
            chk_rows = chk_data.get("data", {}).get("data", []) or []
            if chk_rows:
                print(f"[INFO] Topic '{topic_name}' already exists in '内容创作表'. Skipping Bitable insertion.")
                is_duplicate = True
                
        # 3. Create record in 内容创作表 if not duplicate
        if not is_duplicate:
            print("[INFO] Inserting into '内容创作表'...")
            creation_fields = ["主题简述", "AI推荐深入思考思路", "流程文字"]
            creation_row = [
                topic_name,
                outline,
                "深度思考"
            ]
            payload_create = {
                "fields": creation_fields,
                "rows": [creation_row]
            }
            cmd_create = [
                str(lark_cli_path),
                "base",
                "+record-batch-create",
                "--base-token", base_token,
                "--table-id", creation_table,
                "--json", json.dumps(payload_create, ensure_ascii=False)
            ]
            res_c = subprocess.run(cmd_create, capture_output=True, text=True, encoding="utf-8")
            if res_c.returncode != 0:
                print(f"[WARNING] Failed to insert topic into '内容创作表': {res_c.stderr}")
                continue
            print("[OK] Successfully inserted record into '内容创作表'.")
            
        # 4. Initialize local draft directory
        clean_title = clean_filename(topic_name)
        date_str = datetime.now().strftime("%Y%m%d")
        draft_dir_name = f"{date_str}-{clean_title}"
        
        workspace_root = Path(".") if Path(".agents").exists() else (Path(__file__).parents[6] if len(Path(__file__).parents) > 6 else Path(__file__).parents[4])
        draft_dir = workspace_root / "3-任务" / "AI产品经理" / "drafts" / draft_dir_name
        
        print(f"[INFO] Initializing local draft directory at: {draft_dir}")
        draft_dir.mkdir(parents=True, exist_ok=True)
        
        # Create topic-card.md
        topic_card_content = (
            f"# 选题卡片: {topic_name}\n\n"
            f"- **来源热点**: {source_hotspot}\n"
            f"- **孵化时间**: {incubation_time}\n"
            f"- **推荐标题候选**:\n{titles_formatted}\n\n"
            f"---\n\n"
            f"## 摘要/引子\n{summary}\n\n"
            f"---\n\n"
            f"## 选题大纲与思路\n{outline}\n"
        )
        (draft_dir / "topic-card.md").write_text(topic_card_content, encoding="utf-8")
        
        # Create article.yaml
        article_yaml_content = (
            f"title: {topic_name}\n"
            f"author: AI产品经理\n"
            f"digest: {summary}\n"
            f"cover_image: 'cover.png'\n"
            f"content_source: article.html\n"
            f"image_source: generated\n"
            f"user_images_dir: imgs/\n"
            f"img_analysis_file: img_analysis.md\n"
            f"need_open_comment: 1\n"
            f"only_fans_can_comment: 0\n"
            f"publish_completed: false\n"
            f"default_structure: []\n"
            f"default_closing_block: []\n"
            f"default_title_style: []\n"
            f"default_format_preset: []\n"
            f"default_cover_image_style: []\n"
            f"default_article_image_style: []\n"
            f"default_sticker_style: []\n"
        )
        (draft_dir / "article.yaml").write_text(article_yaml_content, encoding="utf-8")
        
        # Create initial empty article.md
        article_md_content = (
            f"# {topic_name}\n\n"
            f"## 引言\n{summary}\n\n"
            f"---\n\n"
            f"## 选题大纲\n{outline}\n\n"
            f"---\n\n"
            f"## 正文写作\n（请在此处开始你的内容写作...）\n"
        )
        (draft_dir / "article.md").write_text(article_md_content, encoding="utf-8")
        
        print(f"[OK] Local files initialized successfully inside: {draft_dir_name}")
        promoted_record_ids.append(record_id)
        
    # 5. Update the promoted topics in 选题库 to '已归档'
    if promoted_record_ids:
        print(f"\n[INFO] Archiving {len(promoted_record_ids)} topic(s) in '选题库'...")
        update_json = {
            "record_id_list": promoted_record_ids,
            "patch": {
                "选题状态": "已归档"
            }
        }
        cmd_update = [
            str(lark_cli_path),
            "base",
            "+record-batch-update",
            "--base-token", base_token,
            "--table-id", topics_table,
            "--json", json.dumps(update_json, ensure_ascii=False)
        ]
        res_u = subprocess.run(cmd_update, capture_output=True, text=True, encoding="utf-8")
        if res_u.returncode == 0:
            print("[OK] Topics archived successfully!")
        else:
            print(f"[WARNING] Failed to update topic status in '选题库': {res_u.stderr}")

if __name__ == "__main__":
    main()
