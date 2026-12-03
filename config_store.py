"""配置存取：数据统一放 %APPDATA%\\Knowlib（升级/卸载都不丢），便携模式可放 exe 同目录。

迁移规则（首次运行新版本时自动执行，只复制不删除）：
  exe 同目录 / %APPDATA%\\XiaoTuanSouTi  →  %APPDATA%\\Knowlib
涉及文件：config.json（含 API Key）、bank.db（本地题库）、history.jsonl（历史）
"""
import json
import os
import shutil
import sys

APP_NAME = "XiaoTuanSouTi"      # 旧目录名，仅用于迁移
BRAND = "Knowlib"               # 新数据目录名
REG_NAME = "Knowlib"            # 开机自启的注册表项名
APP_VERSION = "1.7.19"

DATA_FILES = ("config.json", "bank.db", "history.jsonl")

PROVIDERS = {
    "DeepSeek 官方": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "vision": "deepseek-flash",
        "key_hint": "sk- 开头，platform.deepseek.com；看图用 deepseek-flash（旧名 deepseek-v4-flash-vision-exp 也兼容）",
    },
    "阿里百炼（通义千问）": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "vision": "qwen-vl-max",
        "key_hint": "bailian.console.aliyun.com 获取 sk- Key（支持图片）",
    },
    "智谱 GLM": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-plus",
        "vision": "glm-4v-plus",
        "key_hint": "bigmodel.cn 获取（glm-4v 支持图片）",
    },
    "月之暗面 Kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-32k",
        "vision": "moonshot-v1-8k-vision-preview",
        "key_hint": "platform.moonshot.cn 获取（vision 版支持图片）",
    },
    "硅基流动 SiliconFlow": {
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "deepseek-ai/DeepSeek-V3",
        "vision": "Qwen/Qwen2.5-VL-72B-Instruct",
        "key_hint": "cloud.siliconflow.cn 获取，送免费额度（支持图片）",
    },
    "OpenAI 兼容（中转/其他）": {
        "base_url": "",
        "model": "",
        "vision": "",
        "key_hint": "填中转站的 Key，端点一般以 /v1 结尾",
    },
    "Ollama 本地（免费）": {
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5vl:7b",
        "vision": "qwen2.5vl:7b",
        "key_hint": "本地模型不需要真 Key，随便填 ollama（qwen2.5vl 支持图片）",
    },
}

VISION_PRESETS = [
    "deepseek-flash",
    "deepseek-v4-flash-vision-exp",
    "qwen-vl-max",
    "qwen-vl-plus",
    "glm-4v-plus",
    "moonshot-v1-8k-vision-preview",
    "Qwen/Qwen2.5-VL-72B-Instruct",
    "gpt-4o-mini",
    "qwen2.5vl:7b",
]

DEFAULTS = {
    "api_key": "",
    "model": "deepseek-chat",
    "provider": "DeepSeek 官方",
    "temperature": 0.2,
    "max_tokens": 900,
    "scan_interval": 1.2,
    "dedupe": True,
    "bank_first": True,
    "check_update": True,
    "close_action": "tray",
    "animations": True,
    "hotkeys": {"region": "F1", "pause": "F2", "shot": "F3",
                "again": "F4", "overlay": "F5"},
    "base_url": "https://api.deepseek.com/v1",
    "overlay_width": 560,
    "overlay_height": 0,          # 0 = 高度自适应
    "overlay_font": 14,           # 解析（正文）字号
    "overlay_answer_font": 34,    # 答案大字号
    "overlay_answer_color": "#7ee787",
    "overlay_text_color": "#d5dae3",
    "overlay_opacity": 96,
    "auto_save_bank": False,
    "vision_model": "",
    "vision_mode": "auto",
    "region": {"left": 100, "top": 100, "width": 900, "height": 420},
    "prompt": (
        "【回答要求】\n"
        "1. 按此顺序：① 第一行必须是答案，格式固定为“答案：…”（选择题写成“答案：X 选项原文”，如“答案：B 下降的直线”；填空题按顺序写每个空的答案、用“、”分隔；判断题写对/错；简答题/计算题给结论或结果）；② 简要解析（1~2 句，≤ 40 字，讲清为什么）；③ 最后给分步详解。\n"
        "2. 不要复述题干：禁止把原题抄一遍，也禁止写“题目：…”“根据题意…”“本题考查…”这类开头，直接从答案开始。\n"
        "3. 可以用简洁的 Markdown 排版（分段、编号或要点列表），让步骤清晰；但别堆砌无意义的标题和客套话。\n"
        "4. 数学公式用 LaTeX：行内用 $...$，独立成行的公式用 $$...$$。\n"
        "5. 除非用户追问，不展开多种解法。\n"
        "6. 解析里用 **粗体** 标出 1~2 处最关键的词或结论（如易错点、关键公式的用途）；不要整句加粗，也不要在 $...$ 公式内部加 **。"
    ),
}


def exe_dir():
    base = sys.argv[0] if getattr(sys, "frozen", False) else __file__
    return os.path.dirname(os.path.abspath(base))


def appdata_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, BRAND)


def is_portable():
    """exe 同目录放一个 portable.flag 就切成便携模式（数据跟程序走）。"""
    try:
        return os.path.exists(os.path.join(exe_dir(), "portable.flag"))
    except Exception:
        return False


def data_dir():
    if is_portable():
        return exe_dir()
    d = appdata_dir()
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def _migrate_once():
    """把旧位置的数据复制到新目录（目标已存在就不动，绝不删除源文件）。"""
    if is_portable():
        return
    dst = appdata_dir()
    candidates = [exe_dir(),
                  os.path.join(os.environ.get("APPDATA", ""), APP_NAME)]
    done = getattr(_migrate_once, "_done", False)
    if done:
        return
    _migrate_once._done = True
    for src in candidates:
        try:
            if not src or not os.path.isdir(src):
                continue
            if os.path.abspath(src) == os.path.abspath(dst):
                continue
            for name in DATA_FILES:
                s = os.path.join(src, name)
                d = os.path.join(dst, name)
                if os.path.exists(s) and not os.path.exists(d):
                    shutil.copy2(s, d)
        except Exception:
            continue


def config_path():
    _migrate_once()
    return os.path.join(data_dir(), "config.json")


def load():
    cfg = dict(DEFAULTS)
    p = config_path()
    changed = False
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                cfg.update(json.load(f) or {})
        except Exception:
            pass
    # 迁移旧提示词：只给字母 → 要带选项内容
    try:
        pr = str(cfg.get("prompt") or "")
        if ("选择题只给字母" in pr) or ("字母+选项内容都要有" in pr) or ("选项原文" not in pr and ("答案：xxx" in pr or "输出格式" in pr)):
            cfg["prompt"] = DEFAULTS["prompt"]
            changed = True
    except Exception:
        pass
    if changed:
        try:
            save(cfg)
        except Exception:
            pass
    return cfg


def save(cfg):
    p = config_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True, p
    except Exception as e:
        return False, str(e)


def history_path():
    return os.path.join(os.path.dirname(config_path()), "history.jsonl")


def load_history(limit=200):
    """读历史，最新的在前。"""
    p = history_path()
    if not os.path.exists(p):
        return []
    items = []
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    items.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    items.reverse()
    return items[:limit]


def clear_history():
    try:
        p = history_path()
        if os.path.exists(p):
            open(p, "w", encoding="utf-8").close()
        return True
    except Exception:
        return False


def write_history(items):
    """整份重写 history.jsonl（items 按时间从旧到新）。会先备份一份。"""
    try:
        p = history_path()
        if os.path.exists(p):
            shutil.copy2(p, p + ".bak")
        with open(p, "w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


_DEDUPE_CACHE = {}


def dedupe_history(items, keep_valid=True, threshold=0.82):
    """items 按“新在前”排序，返回 (保留列表, 被丢掉的数量)。

    同题识别（同位置、OCR 噪声、提交成功/错误/多选项多字）会形成不同 norm，
    所以除了精确去重，还要用相似度合并（同一题的截图变体）。

    优化点（2026-11-08）：
      1. 结果按内容哈希缓存——切页时不再重复算（原来每次都算，一次约 0.5s）；
      2. paper_export 只在函数顶部 import 一次，不在循环里反复 import。
    """
    global _DEDUPE_CACHE
    import hashlib

    import paper_export

    key = None
    try:
        h = hashlib.md5()
        for it in items:
            h.update(("%s\x1f%s\x1f%s\x1e" % (
                it.get("t", ""), it.get("q", ""), it.get("a", "")
            )).encode("utf-8", "ignore"))
        key = (bool(keep_valid), float(threshold), len(items), h.hexdigest())
        hit = _DEDUPE_CACHE.get(key)
        if hit is not None:
            return list(hit[0]), hit[1]
    except Exception:
        key = None

    from difflib import SequenceMatcher

    kept, dropped = [], 0
    norms = []
    for it in items:
        q = (it.get("q") or "").strip()
        a = (it.get("a") or "").strip()
        if keep_valid:
            try:
                if not paper_export.is_valid(q, a):
                    dropped += 1
                    continue
            except Exception:
                pass
        try:
            n = paper_export.norm_key(q)
        except Exception:
            n = q
        dup = False
        for old in norms:
            if abs(len(old) - len(n)) > max(20, len(n) * 0.5):
                continue
            short, long_ = (n, old) if len(n) <= len(old) else (old, n)
            r1 = SequenceMatcher(None, n, old).ratio()
            # OCR 截断（只读到一半）也算重复
            r2 = SequenceMatcher(None, short, long_[:len(short) + 2]).ratio()
            if max(r1, r2) >= threshold:
                dup = True
                break
        if dup:
            dropped += 1
            continue
        kept.append(it)
        norms.append(n)

    if key is not None:
        _DEDUPE_CACHE[key] = (list(kept), dropped)
        if len(_DEDUPE_CACHE) > 8:            # 只留最近几次，别无限涨
            _DEDUPE_CACHE.pop(next(iter(_DEDUPE_CACHE)))
    return kept, dropped


def clean_history(keep_valid=True, dedupe=True):
    """清理历史：去重（同题只留最新）+ 丢掉“无法作答/界面文字”这类无效记录。"""
    p = history_path()
    if not os.path.exists(p):
        return {"before": 0, "after": 0, "removed": 0, "dups": 0}
    raw = []
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return {"before": 0, "after": 0, "removed": 0, "dups": 0}

    before = len(raw)
    newest_first = list(reversed(raw))
    if dedupe:
        kept, dropped = dedupe_history(newest_first, keep_valid=keep_valid)
    else:
        kept, dropped = newest_first, 0
    kept.reverse()                     # 回到从旧到新
    write_history(kept)
    return {"before": before, "after": len(kept), "removed": dropped, "dups": dropped}


# ---------------------------------------------------------------- 开机自启
def launch_command():
    """返回开机自启要执行的命令行；源码运行则用 pythonw 跑 app.py。"""
    if getattr(sys, "frozen", False):
        return f'"{os.path.abspath(sys.argv[0])}" --tray'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    script = os.path.abspath(os.path.join(os.path.dirname(__file__), "app.py"))
    return f'"{exe}" "{script}" --tray'


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            try:
                winreg.QueryValueEx(k, REG_NAME)
                return True
            except FileNotFoundError:
                return False
    except Exception:
        return False


def set_autostart(on):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run",
                            0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, REG_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(k, REG_NAME)
                except FileNotFoundError:
                    pass
        return True, "ok"
    except Exception as e:
        return False, str(e)














