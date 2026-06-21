import os
import sys
import json
import argparse
import urllib.request
import urllib.error
import base64
import concurrent.futures
from datetime import datetime

def load_vibe_presets():
    """Load Midjourney visual vibe presets from assets directory."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    vibe_path = os.path.join(script_dir, "..", "assets", "midjourney_vibe.txt")
    if os.path.exists(vibe_path):
        try:
            with open(vibe_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"[WARN] Failed to read midjourney_vibe.txt: {e}", file=sys.stderr)
    return "Use Neomorphism 3D glass, aspect ratio 3:4, and v6.0 version."

def call_deepseek_storyboard(api_key, text_content, theme, presets, platform="xhs"):
    """Call DeepSeek API to generate structured storyboard and Midjourney prompts depending on the platform."""
    url = "https://api.deepseek.com/v1/chat/completions"
    
    if platform == "xhs":
        system_prompt = f"""你是一个顶级的自媒体视觉总监，专注于【小红书短图文】风格的分镜拆解与设计。
小红书的定位是“图为主，文为辅”。图片是绝对的视觉主体（承载主要信息），文字必须非常简短、张力强、切中用户情绪。
请基于以下给出的【Midjourney视觉控制预设】，生成一致风格的小红书多图卡片分镜脚本。
用户指定的主视觉风格主题是：{theme}

【Midjourney视觉控制预设】：
{presets}

你的输出必须是严格的 JSON 结构，包含主题和每一页的分镜。JSON 格式如下：
{{
  "theme": "主视觉风格名称",
  "palette": "色调配色，例如: Indigo & Peach Pink",
  "slides": [
    {{
      "page_num": 1,
      "page_type": "封面",
      "hook": "画面视觉描述（如：画面中央悬浮着一个由透明玻璃制成的3D脑袋，脑内闪烁着发光的数据晶体，背景是朦胧的极光紫）",
      "texts": [
        "第一行主要大字文案（字数极少，抓眼球/痛点）",
        "第二行辅助说明文案（情绪激发）"
      ],
      "mj_prompt": "根据提示词公式和所选主题生成的 Midjourney 英文生图提示词，必须以 --ar 3:4 --v 6.0 结尾，构图要干净并给后续卡片排版留白"
    }},
    {{
      "page_num": 2,
      "page_type": "内容页",
      "hook": "本页幻灯片的视觉钩子描述（突出一个核心概念）",
      "texts": [
        "该页卡片呈现的核心文案点（极简，不超过两行，利用 Emoji 编排）"
      ],
      "mj_prompt": "生成的 Midjourney 英文生图提示词，必须以 --ar 3:4 --v 6.0 结尾"
    }}
  ]
}}
请注意：分镜包含 1 个封面页，3-4 个核心内容页，1 个引导互动的封底页（如引导点赞收藏）。总页数在 5-6 页。小红书所有页面比例强制使用竖屏比例后缀 `--ar 3:4 --v 6.0`。
"""
    elif platform == "wechat":
        system_prompt = f"""你是一个顶级的自媒体视觉总监，专注于【微信公众号长图文】风格的配图设计。
公众号的定位是“文为主，图为辅”。主要信息和逻辑由正文段落承载，图片的作用是配合段落文字帮助理解（例如具体的场景图、逻辑概念图、流程示意图、隐喻图等）。
【关键规则】：微信插图绝对不能包含任何文字、标签、拼写字母或对话框（no text, no letters, no labels, no speech bubbles），它必须是高质感、纯净的纯视觉插图。

请基于以下给出的【Midjourney视觉控制预设】，生成一致风格的微信大图封面与段落章节插图分镜。
用户指定的主视觉风格主题是：{theme}

【Midjourney视觉控制预设】：
{presets}

你的输出必须是严格的 JSON 结构，包含主题和配图分镜。JSON 格式如下：
{{
  "theme": "主视觉风格名称",
  "palette": "色调配色，例如: Dark Slate & Neon Green",
  "slides": [
    {{
      "page_num": 1,
      "page_type": "微信大图封面",
      "hook": "用于吸引点击的封面大图视觉描述，具有高度视觉冲击力和深度（如：一个多面体水晶悬浮在半空中，反射出绚丽的光芒）",
      "texts": [
        "文章的主标题（仅作为参考，提示词中绝对不能渲染这行字）"
      ],
      "mj_prompt": "生成的微信封面英文生图提示词，必须包含 'clean, no text, no labels, no words'，且必须以 --ar 2.35:1 结尾"
    }},
    {{
      "page_num": 2,
      "page_type": "文章章节插图",
      "hook": "配合本章节内容（如 PARA 配置、Wiki 检查）理解的具象场景图、概念图或逻辑示意图描述",
      "texts": [
        "本章节的名称（仅供参考，提示词中绝对不能包含这些文字）"
      ],
      "mj_prompt": "配合本章节的英文生图提示词，必须包含 'clean, no text, no labels, no words, no speech bubbles'，且必须以 --ar 16:9 结尾"
    }}
  ]
}}
请注意：分镜包含 1 个微信大图封面，以及根据文章中二级标题划分的每个主要核心段落/章节的 1 个“文章章节插图”（通常为 3-5 个章节配图，确保每个主要章节都配有一张插图）。大图封面的生图提示词后缀统一使用 `--ar 2.35:1`，公众号的所有其它章节插图比例必须为横版 16:9，生图提示词后缀统一使用 `--ar 16:9`。
"""
    else:
        system_prompt = "请生成视觉分镜脚本。"

    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"这是要拆解的文案内容：\n{text_content}\n\n请按照 JSON 格式输出完整的视觉导演分镜脚本："}
        ],
        "temperature": 0.4,
        "response_format": {"type": "json_object"}
    }).encode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'User-Agent': 'Mozilla/5.0'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            res = json.loads(response.read().decode('utf-8'))
            choice = res.get("choices", [{}])[0]
            content = choice.get("message", {}).get("content", "{}")
            return json.loads(content)
    except Exception as e:
        print(f"[ERROR] DeepSeek API Call failed: {e}", file=sys.stderr)
        return {}

def generate_and_save_image(api_key, prompt, out_path):
    """Call API易 to generate image via gpt-image-2 and save it locally."""
    url = "https://api.apiyi.com/v1/images/generations"
    
    payload = json.dumps({
        "model": "gpt-image-2",
        "prompt": prompt.strip(),
        "n": 1
    }).encode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'User-Agent': 'Mozilla/5.0'
    }
    
    req = urllib.request.Request(url, data=payload, headers=headers, method='POST')
    try:
        # 90-second timeout for image generation
        with urllib.request.urlopen(req, timeout=90) as response:
            res = json.loads(response.read().decode('utf-8'))
            data = res.get("data", [])
            if not data:
                print(f"[WARN] No image data returned for prompt: {prompt[:40]}...", file=sys.stderr)
                return False
                
            item = data[0]
            if "b64_json" in item:
                img_data = base64.b64decode(item["b64_json"])
                with open(out_path, "wb") as f:
                    f.write(img_data)
                print(f"[SUCCESS] Saved image from Base64: {out_path}")
                return True
            elif "url" in item:
                img_url = item["url"]
                req_img = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req_img, timeout=30) as img_res:
                    with open(out_path, "wb") as f:
                        f.write(img_res.read())
                print(f"[SUCCESS] Downloaded image from URL: {out_path}")
                return True
            else:
                print(f"[WARN] Unknown data format in response: {item.keys()}", file=sys.stderr)
                return False
    except Exception as e:
        print(f"[ERROR] Image generation failed for prompt: {prompt[:40]}... Error: {e}", file=sys.stderr)
        if hasattr(e, 'read'):
            try:
                print("Response body:", e.read().decode('utf-8', errors='ignore'), file=sys.stderr)
            except:
                pass
        return False

def main():
    parser = argparse.ArgumentParser(description="Visual Director Storyboard Generator")
    parser.add_argument("--input-md", required=True, help="Path to the input markdown draft file")
    parser.add_argument("--theme", default="neomorphism", help="Visual theme preset (neomorphism/vector/papercraft)")
    parser.add_argument("--platform", choices=["xhs", "wechat"], default="xhs", help="Target platform for visual storyboard (xhs/wechat)")
    parser.add_argument("--only-cover", type=lambda x: (str(x).lower() in ['true', '1', 'yes']), default=True, help="Only generate image for the cover page to save cost")
    args = parser.parse_args()
    
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("[ERROR] Environment variable DEEPSEEK_API_KEY is not set.", file=sys.stderr)
        sys.exit(1)
        
    if not os.path.exists(args.input_md):
        print(f"[ERROR] Input markdown file does not exist: {args.input_md}", file=sys.stderr)
        sys.exit(1)
        
    # Read input draft
    try:
        with open(args.input_md, 'r', encoding='utf-8') as f:
            text_content = f.read()
    except Exception as e:
        print(f"[ERROR] Failed to read input file: {e}", file=sys.stderr)
        sys.exit(1)
        
    print("[INFO] Loading visual presets...")
    presets = load_vibe_presets()
    
    print(f"[INFO] Generating storyboard using theme: {args.theme} for platform: {args.platform}...")
    storyboard_data = call_deepseek_storyboard(api_key, text_content, args.theme, presets, platform=args.platform)
    
    if not storyboard_data or "slides" not in storyboard_data:
        print("[ERROR] Failed to parse valid storyboard data from DeepSeek.", file=sys.stderr)
        sys.exit(1)
        
    # Generate output markdown
    topic_title = os.path.splitext(os.path.basename(args.input_md))[0]
    date_str = datetime.now().strftime("%Y%m%d")
    
    # Target directory d:/Obsidian_valt/IOTO简悦/3-任务/AI产品经理/drafts/
    output_dir = "d:/Obsidian_valt/IOTO简悦/3-任务/AI产品经理/drafts"
    os.makedirs(output_dir, exist_ok=True)
    
    output_filename = f"{args.platform}_storyboard_{date_str}.md"
    output_path = os.path.join(output_dir, output_filename)
    
    # Check if API易 key is available for generating images
    apiyi_key = os.environ.get("APIYI_API_KEY")
    images_mapping = {}
    
    if apiyi_key:
        print("[INFO] APIYI_API_KEY found. Generating actual images via API易 gpt-image-2...", file=sys.stderr)
        images_dir = os.path.join(output_dir, "images", f"{args.platform}_storyboard_{date_str}")
        os.makedirs(images_dir, exist_ok=True)
        
        slides = storyboard_data.get("slides", [])
        tasks = []
        for slide in slides:
            p_num = slide.get("page_num", "?")
            mj_prompt = slide.get("mj_prompt", "")
            if not mj_prompt:
                continue
            
            # If only-cover is True, only generate page 1
            if args.only_cover and str(p_num) != "1":
                continue
                
            img_filename = f"page_{p_num}.png"
            img_path = os.path.join(images_dir, img_filename)
            tasks.append((p_num, mj_prompt, img_path))
            
        if tasks:
            print(f"[INFO] Launching {len(tasks)} parallel image generation tasks...", file=sys.stderr)
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
                future_to_page = {
                    executor.submit(generate_and_save_image, apiyi_key, prompt, path): (page_num, path)
                    for page_num, prompt, path in tasks
                }
                for future in concurrent.futures.as_completed(future_to_page):
                    page_num, path = future_to_page[future]
                    try:
                        success = future.result()
                        if success:
                            # Save the absolute path
                            images_mapping[page_num] = path.replace("\\", "/")
                    except Exception as exc:
                        print(f"[ERROR] Page {page_num} generated an exception: {exc}", file=sys.stderr)
                        
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"# 选题: {topic_title}\n")
            f.write("---\n")
            f.write(f"Platform: {args.platform}\n")
            f.write(f"VisualTheme: \"{storyboard_data.get('theme', args.theme)}\"\n")
            f.write(f"ColorPalette: \"{storyboard_data.get('palette', 'Default')}\"\n")
            f.write("---\n\n")
            
            for slide in storyboard_data.get("slides", []):
                p_num = slide.get("page_num", "?")
                p_type = slide.get("page_type", "内容页")
                f.write(f"## Page {p_num} ({p_type})\n")
                
                # Embed image if available
                if p_num in images_mapping:
                    f.write(f"![Page {p_num} Illustration](file:///{images_mapping[p_num]})\n\n")
                    
                f.write(f"- **视觉钩子 (Hook)**: {slide.get('hook', '')}\n")
                f.write("- **文案呈现 (Texts)**:\n")
                for txt in slide.get("texts", []):
                    f.write(f"  - {txt}\n")
                f.write(f"- **生图提示词 (Midjourney)**: `{slide.get('mj_prompt', '')}`\n\n")
                
        print(f"[SUCCESS] Storyboard generated successfully: {output_path}")
        print(json.dumps({
            "success": True,
            "platform": args.platform,
            "theme": storyboard_data.get('theme', args.theme),
            "palette": storyboard_data.get('palette', 'Default'),
            "output_path": output_path,
            "slides_count": len(storyboard_data.get("slides", []))
        }))
    except Exception as e:
        print(f"[ERROR] Failed to write storyboard output file: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
