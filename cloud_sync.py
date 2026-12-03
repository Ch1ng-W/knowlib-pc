# -*- coding: utf-8 -*-
"""cloud_sync.py —— Knowlib 跨端同步（同步码 + 写入密钥）。

数据放 knowlib.fun：
  q  题库（key = 题目 norm，天然去重）
  h  搜题历史（id = hash(时间+题目+答案)）
  p  我发布过的在线试卷（code/title/key）
冲突策略：同一条取 t（更新时间）更大的那份。
"""
import hashlib
import json
import os
import socket
import time
import urllib.error
import urllib.request
import uuid

import config_store
import question_bank as qbank

BASE = "https://knowlib.fun"
UA = "KnowlibPC/1.0 (+https://knowlib.fun)"


def _req(method, path, obj=None, timeout=20):
    data = None if obj is None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json; charset=utf-8",
                                          "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace") or "{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"ok": False, "message": "%s: %s" % (type(e).__name__, e)}


def new_sync_code():
    """新建一个同步码，返回 {ok, code, key, hub}。"""
    return _req("POST", "/api/sync/new")[1]


# ---------------------------------------------------------------- 本地历史
def history_path():
    return os.path.join(os.path.dirname(config_store.config_path()), "history.jsonl")


def local_history(limit=500):
    out = []
    p = history_path()
    if not os.path.exists(p):
        return out
    try:
        with open(p, encoding="utf-8") as f:
            lines = f.readlines()[-limit:]
    except Exception:
        return out
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            it = json.loads(line)
        except Exception:
            continue
        out.append({
            "id": _hist_id(it),
            "t": _ts(it.get("t")),
            "q": (it.get("q") or "")[:3000],
            "a": (it.get("a") or "")[:4000],
        })
    return out


def _hist_id(it):
    raw = "%s|%s|%s" % (it.get("t") or "", it.get("q") or "", it.get("a") or "")
    return hashlib.md5(raw.encode("utf-8", "replace")).hexdigest()[:16]


def _ts(s):
    try:
        return int(time.mktime(time.strptime(str(s), "%Y-%m-%d %H:%M:%S")) * 1000)
    except Exception:
        return int(time.time() * 1000)


# ---------------------------------------------------------------- 墓碑（删除同步）
def tomb_path():
    return os.path.join(os.path.dirname(config_store.config_path()), "deleted_hist.json")


def qtomb_path():
    """题库删除墓碑：{norm: 删除时间ms}（题库同步 key 就是 norm）"""
    return os.path.join(os.path.dirname(config_store.config_path()), "deleted_q.json")


def load_qtombs():
    p = qtomb_path()
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_qtombs(d):
    try:
        p = qtomb_path()
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def mark_q_deleted(norms):
    """本地删题后调用：记墓碑，下次同步把删除带到云端（否则会被拉回来）。"""
    norms = [str(x) for x in (norms or []) if x]
    if not norms:
        return 0
    t = prune_tombs(load_qtombs())
    now = int(time.time() * 1000)
    for n in norms:
        t[n] = now
    save_qtombs(t)
    return len(norms)


def _filter_deleted(items, tombs):
    """云端还有、但本地已经删过的题，不再合并回来。"""
    out = []
    for it in (items or []):
        k = str(it.get("k") or "")
        t = int(it.get("t") or 0)
        if k and int(tombs.get(k) or 0) >= t:
            continue
        out.append(it)
    return out


def apply_remote_q_deletes(qd, local_tombs=None):
    """把云端题库墓碑落到本地，并把墓碑合并到本地（避免自己再拉回来）。返回删了几条。"""
    local_tombs = dict(local_tombs or {})
    n = 0
    changed = False
    for it in (qd or []):
        k = str(it.get("k") or "")
        if not k:
            continue
        ts = int(it.get("t") or 0)
        if ts >= int(local_tombs.get(k) or 0):
            local_tombs[k] = ts
            changed = True
        if qbank.delete_by_norm(k):
            n += 1
    if changed:
        save_qtombs(local_tombs)
    return n


def load_tombs():
    """{历史id: 删除时间ms}"""
    p = tomb_path()
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_tombs(d):
    try:
        p = tomb_path()
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def prune_tombs(d, days=90):
    cut = int(time.time() * 1000) - days * 86400000
    try:
        return {k: v for k, v in (d or {}).items() if int(v or 0) >= cut}
    except Exception:
        return d or {}


def apply_remote_deletes(hd):
    """把云端墓碑对应的本地记录删掉。返回删了几条。"""
    ids = set()
    for it in (hd or []):
        i = it.get("id")
        if i:
            ids.add(i)
    if not ids:
        return 0
    cur = config_store.load_history(limit=100000)
    keep = [x for x in cur if _hist_id(x) not in ids]
    n = len(cur) - len(keep)
    if n:
        keep.reverse()          # load_history 是新的在前，写回要旧的在前
        config_store.write_history(keep)
        t = load_tombs()
        for i in ids:
            t.pop(i, None)
        save_tombs(t)
    return n


def delete_history(ids):
    """删本地历史 + 写墓碑（下次同步把删除带到云端）。返回删除条数。"""
    ids = [str(x) for x in (ids or []) if x]
    if not ids:
        return 0
    idset = set(ids)
    cur = config_store.load_history(limit=100000)
    keep = []
    n = 0
    for it in cur:
        if _hist_id(it) in idset:
            n += 1
        else:
            keep.append(it)
    if n:
        keep.reverse()
        config_store.write_history(keep)
        t = prune_tombs(load_tombs())
        now = int(time.time() * 1000)
        for i in ids:
            t[i] = now
        save_tombs(t)
    return n


def merge_history(remote_items):
    """把云端历史补进本地 jsonl（按 id 去重）。返回新增条数。"""
    p = history_path()
    have = set(it["id"] for it in local_history(limit=2000))
    add = []
    for it in remote_items or []:
        if it.get("id") in have:
            continue
        q = it.get("q") or ""
        a = it.get("a") or ""
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime((it.get("t") or 0) / 1000.0))
        add.append(json.dumps({"t": ts, "q": q, "a": a, "cost": 0, "sync": True},
                              ensure_ascii=False))
        have.add(it.get("id"))
    if add:
        try:
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n".join(add) + "\n")
        except Exception:
            return 0
    return len(add)


def _device_info():
    """本机标识（同一个同步码下用来区分设备）。"""
    try:
        cfg = config_store.load()
    except Exception:
        cfg = {}
    did = str(cfg.get("device_id") or "").strip()
    name = str(cfg.get("device_name") or "").strip()
    changed = False
    if not did:
        did = "dev-" + uuid.uuid4().hex[:10]
        cfg["device_id"] = did
        changed = True
    if not name:
        try:
            name = socket.gethostname() or "PC"
        except Exception:
            name = "PC"
        cfg["device_name"] = name
        changed = True
    if changed:
        try:
            config_store.save(cfg)
        except Exception:
            pass
    try:
        import platform
        osname = "Windows" if platform.system().lower().startswith("win") else platform.system()
    except Exception:
        osname = ""
    return {"id": did, "name": name, "os": osname}


# ---------------------------------------------------------------- 同步
def sync_local_wins(cfg=None):
    """以本地题库为准：云端有、本地没有的题 → 全部写墓碑（相当于删掉），再同步。

    用于「本地清理干净了，但云端每次都把旧数据推回来」的情况。
    """
    cfg = cfg or config_store.load()
    code = (cfg.get("sync_code") or "").strip()
    key = (cfg.get("sync_key") or "").strip()
    if not code or not key:
        return {"ok": False, "msg": "还没设置同步码"}
    st, remote = _req("GET", "/api/sync?code=%s&key=%s" % (code, key))
    if st == 403:
        return {"ok": False, "msg": "同步密钥不对"}
    if st != 200 or not remote.get("ok"):
        return {"ok": False, "msg": remote.get("message") or "拉取失败（%s）" % st}
    local = set(qbank.all_norms())
    tombs = prune_tombs(load_qtombs())
    now = int(time.time() * 1000)
    marked = 0
    for it in (remote.get("q") or []):
        k = str(it.get("k") or "")
        if k and k not in local:
            tombs[k] = now
            marked += 1
    if marked:
        save_qtombs(tombs)
    r = sync_now(cfg)
    r["marked"] = marked
    if r.get("ok"):
        r["msg"] = "已按本地题库为准：清掉云端 %d 道多余题目；%s" % (marked, r.get("msg") or "")
    return r


def sync_now(cfg=None):
    """双向同步一次。返回 dict(ok, added, updated, hist_added, sent, msg)。"""
    cfg = cfg or config_store.load()
    code = (cfg.get("sync_code") or "").strip()
    key = (cfg.get("sync_key") or "").strip()
    if not code or not key:
        return {"ok": False, "msg": "还没设置同步码（先去设置 → 常规 → 云同步）"}

    qloc = qbank.export_sync()
    hloc = local_history()
    papers = []
    for c, info in (cfg.get("papers") or {}).items():
        papers.append({"code": c, "title": info.get("title") or "", "t": int(info.get("t") or 0),
                       "key": info.get("key") or ""})

    # 墓碑：本地删过的历史 / 题库，也要推给云端（否则别的设备会把它们拉回来）
    tombs = prune_tombs(load_tombs())
    if tombs:
        save_tombs(tombs)
    hsend = list(hloc)
    for _tid, _tt in tombs.items():
        hsend.append({"id": _tid, "t": int(_tt or 0), "del": True})

    qtombs = prune_tombs(load_qtombs())
    if qtombs:
        save_qtombs(qtombs)
    qsend = list(qloc)
    for _nk, _nt in qtombs.items():
        qsend.append({"k": _nk, "t": int(_nt or 0), "del": True})

    st, remote = _req("GET", "/api/sync?code=%s&key=%s" % (code, key))
    if st == 403:
        return {"ok": False, "msg": "同步密钥不对"}
    if st != 200 or not remote.get("ok"):
        return {"ok": False, "msg": remote.get("message") or "拉取失败（%s）" % st}

    q_deleted = apply_remote_q_deletes(remote.get("qd"), qtombs)
    qtombs = prune_tombs(load_qtombs())
    q_remote = _filter_deleted(remote.get("q") or [], qtombs)
    added, updated = qbank.apply_remote(q_remote)
    hist_deleted = apply_remote_deletes(remote.get("hd"))

    st2, res = _req("POST", "/api/sync", {"code": code, "key": key,
                                          "q": qsend, "h": hsend, "p": papers,
                                          "device": _device_info()})
    if st2 == 403:
        return {"ok": False, "msg": "同步密钥不对"}
    if st2 != 200 or not res.get("ok"):
        return {"ok": False, "msg": res.get("message") or "上传失败（%s）" % st2}

    q_deleted += apply_remote_q_deletes(res.get("qd"), qtombs)
    qtombs = prune_tombs(load_qtombs())
    added2, updated2 = qbank.apply_remote(_filter_deleted(res.get("q") or [], qtombs))
    hist_added = merge_history(res.get("h") or [])
    hist_deleted += apply_remote_deletes(res.get("hd"))

    # 把云端「我发布过的试卷」合并回本地，这样换设备也能在组卷菜单里看到后台
    papers_got = 0
    try:
        cfg2 = config_store.load()
        local = dict(cfg2.get("papers") or {})
        for it in (res.get("p") or []):
            c = str(it.get("code") or "")
            if not c:
                continue
            t = int(it.get("t") or 0)
            if c not in local or t > int((local[c] or {}).get("t") or 0):
                local[c] = {"key": it.get("key") or "", "title": it.get("title") or "", "t": t}
                papers_got += 1
        cfg2["papers"] = local
        config_store.save(cfg2)
    except Exception:
        pass

    return {
        "ok": True,
        "added": added + added2,
        "updated": updated + updated2,
        "hist_added": hist_added,
        "hist_deleted": hist_deleted,
        "papers_got": papers_got,
        "devices": list((res.get("dev") or {}).values()),
        "sent": len(qloc),
        "total": len(res.get("q") or []),
        "q_deleted": q_deleted,
        "msg": ("同步完成：新增 %d、更新 %d、历史 +%d" % (added + added2, updated + updated2, hist_added)
                + (("、历史删除 %d" % hist_deleted) if hist_deleted else "")
                + (("、题库删除 %d" % q_deleted) if q_deleted else "")),
    }
