# -*- coding: utf-8 -*-
"""account_sync.py —— Knowlib 邮箱账号登录（PC 端）。

与网页版 / 手机 App 共用同一个 knowlib.fun 账号（邮箱验证码登录，未注册自动注册）。
题库 / 搜题记录 / 试卷同步见 cloud_sync.sync_now（Bearer 登录态）。
"""
import re

import cloud_sync

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def valid_email(email):
    return bool(EMAIL_RE.match(str(email or "").strip()))


def _norm(st, j, fail):
    j = j if isinstance(j, dict) else {}
    out = dict(j)
    out["ok"] = bool(st == 200 and j.get("ok"))
    out["msg"] = j.get("message") or ("" if out["ok"] else fail)
    return out


def send_login_code(email):
    """发送登录验证码（purpose=login；10 分钟内有效）。"""
    email = str(email or "").strip().lower()
    if not valid_email(email):
        return {"ok": False, "msg": "邮箱格式不正确"}
    st, j = cloud_sync._req("POST", "/api/auth/send-code", {"email": email, "purpose": "login"},
                            timeout=30)
    return _norm(st, j, "验证码发送失败，请检查网络后重试")


def login_code(email, code):
    """邮箱验证码登录 / 自动注册。返回 {ok, token, user, msg}。"""
    email = str(email or "").strip().lower()
    code = str(code or "").strip()
    if not valid_email(email):
        return {"ok": False, "msg": "邮箱格式不正确"}
    if not re.match(r"^\d{4,8}$", code):
        return {"ok": False, "msg": "请输入邮件里的数字验证码"}
    st, j = cloud_sync._req("POST", "/api/auth/login-code",
                            {"email": email, "code": code, "device": cloud_sync._device_info()},
                            timeout=30)
    r = _norm(st, j, "登录失败，请检查网络后重试")
    if r["ok"] and not r.get("token"):
        r["ok"] = False
        r["msg"] = "服务器没有返回登录凭证"
    return r


def me(token):
    """校验登录态并返回当前用户。"""
    st, j = cloud_sync._req("GET", "/api/auth/me", token=token, timeout=30)
    return _norm(st, j, "登录已失效，请重新登录")


def logout(token):
    """让服务端会话失效（失败也不影响本地退出）。"""
    if not token:
        return {"ok": True}
    st, j = cloud_sync._req("POST", "/api/auth/logout", {}, token=token, timeout=30)
    return _norm(st, j, "退出登录失败")
