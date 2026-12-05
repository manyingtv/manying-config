# 全站测速 v1.0 · 2026-12-05
# -*- coding: utf-8 -*-
"""
全站测速 —— 一页测全部 py 站的首页速度（曼影视 hipy 字典返回，纯标准库）

打开本站后后台逐个拉取同仓库的 py 文件、本机加载并实测：
init + homeContent + homeVideoContent 的耗时与条数（首页无片单的站改测第一个分类）。
结果按耗时从快到慢排成卡片，点卡看明细。测的是电视本机网络，与实际打开各站的体感一致。
"""
import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
import traceback
from urllib.parse import quote as _quote
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

BASE = "https://manyingtv.github.io/manying-config/py/"
STATIONS = [
    ("豆瓣", "豆瓣.py"),
    ("师兄app", "师兄.py"),
    ("橘汁app", "橘汁.py"),
    ("多多影视app", "多多影视.py"),
    ("可可2站网页", "可可2站网页.py"),
    ("可可影视", "可可影视.py"),
    ("旺旺", "旺旺.py"),
    ("懂片帝", "懂片帝.py"),
    ("YS影视", "YS影视.py"),
    ("剧下饭app", "剧下饭.py"),
    ("蓝光", "蓝光.py"),
    ("LIBVIO", "LIBVIO.py"),
    ("追剧兔", "追剧兔.py"),
    ("枫叶", "枫叶.py"),
]
UA = "Mozilla/5.0 (Linux; Android 9) AppleWebKit/537.36"

_STATE = {"done": False, "started": False, "rows": []}
_LOCK = threading.Lock()


def _measure_one(name, fname, tmpdir):
    row = {"name": name, "ok": False, "sec": None, "n": 0, "note": ""}
    path = os.path.join(tmpdir, fname)
    try:
        req = Request(BASE + _quote(fname), headers={"User-Agent": UA})
        with urlopen(req, timeout=10) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
    except Exception as e:
        row["note"] = "文件拉取失败: " + str(e)[:60]
        return row
    box = {}

    def work():
        try:
            spec = importlib.util.spec_from_file_location("qs_" + str(abs(hash(fname))), path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sp = mod.Spider()
            t0 = time.time()
            try:
                sp.init("")
            except Exception:
                pass
            try:
                hc = sp.homeContent(False)
            except Exception:
                hc = sp.homeContent()
            n = len(hc.get("list", []) or [])
            first_vod = None
            try:
                hv = sp.homeVideoContent()
                lst = hv.get("list", []) or []
                n = max(n, len(lst))
                if lst:
                    first_vod = lst[0]
            except Exception:
                pass
            if n == 0:
                cls = [c for c in hc.get("class", []) if str(c.get("type_id")) != "jc"]
                if cls:
                    cat = sp.categoryContent(str(cls[0].get("type_id")), "1", False, None)
                    clst = cat.get("list", []) or []
                    n = len(clst)
                    if clst:
                        first_vod = clst[0]
                    box["via_cat"] = cls[0].get("type_name", "")
            box["sec"] = time.time() - t0
            box["n"] = n
            if first_vod:
                t1 = time.time()
                try:
                    det = sp.detailContent([first_vod.get("vod_id")]).get("list", [])
                    if det and det[0].get("vod_play_url"):
                        fu = det[0].get("vod_play_url", "")
                        ep = fu.split("#")[0]
                        ep_id = ep.split("$", 1)[1] if "$" in ep else ""
                        flag = str(det[0].get("vod_play_from", "")).split("$$$")[0]
                        pr = sp.playerContent(flag, ep_id, None)
                        box["play_ok"] = bool(pr.get("url"))
                    else:
                        box["play_ok"] = False
                except Exception:
                    box["play_ok"] = False
                box["play_sec"] = time.time() - t1
        except Exception as e:
            box["err"] = str(e)[:80]

    th = threading.Thread(target=work, daemon=True)
    th.start()
    th.join(30)
    if th.is_alive():
        row["note"] = "测速超时(30秒未返回)"
        return row
    if "err" in box:
        row["note"] = "加载/运行出错: " + box["err"]
        return row
    row["sec"] = box.get("sec", 99.0)
    row["n"] = box.get("n", 0)
    row["play_sec"] = box.get("play_sec")
    row["play_ok"] = box.get("play_ok", False)
    row["ok"] = row["n"] > 0
    if box.get("via_cat"):
        row["note"] = "首页无片单, 改测分类「%s」" % box["via_cat"]
    if not row["ok"]:
        row["note"] = (row["note"] + " 首页0条").strip()
    return row


def _run_all():
    rows = []
    try:
        tmpdir = tempfile.mkdtemp(prefix="qs_")
    except Exception:
        tmpdir = "/tmp"
    for name, fname in STATIONS:
        try:
            rows.append(_measure_one(name, fname, tmpdir))
        except Exception as e:
            rows.append({"name": name, "ok": False, "sec": None, "n": 0, "note": "异常: " + str(e)[:60]})
    def score(r):
        if r["sec"] is None:
            return 9999.0
        s = r["sec"]
        if r.get("play_sec") is not None:
            s += r["play_sec"] if r.get("play_ok") else 30.0
        return s

    rows.sort(key=score)
    with _LOCK:
        _STATE["rows"] = rows
        _STATE["done"] = True


def _start():
    with _LOCK:
        if _STATE["started"]:
            return
        _STATE["started"] = True
    threading.Thread(target=_run_all, daemon=True).start()


def _row_text(r):
    if r["sec"] is None:
        return "❌ %s" % r["name"]
    play = ""
    if r.get("play_sec") is not None:
        play = " · 播放%s%.1f秒" % ("✅" if r.get("play_ok") else "❌", r["play_sec"])
    if r["ok"] and r["sec"] <= 2:
        head = "✅ 首页%.1f秒 · %d条%s · %s" % (r["sec"], r["n"], play, r["name"])
    elif r["ok"]:
        head = "⚠️ 首页%.1f秒 · %d条%s · %s" % (r["sec"], r["n"], play, r["name"])
    else:
        head = "❌ 首页%.1f秒 · 0条%s · %s" % (r["sec"], play, r["name"])
    return head


def _cards():
    if not _STATE["done"]:
        return [{"vod_id": "jc0", "vod_name": "正在测速, 等半分钟退出重进来看", "vod_pic": "",
                 "vod_remarks": "测速", "vod_content": "正在逐个站实测首页速度"}]
    out = []
    for i, r in enumerate(_STATE["rows"]):
        detail = "%s\n首页耗时: %s\n条数: %d\n播放: %s\n%s" % (
            r["name"],
            ("%.2f 秒" % r["sec"]) if r["sec"] is not None else "无结果",
            r["n"],
            ("%.2f 秒, %s" % (r["play_sec"], "取到地址" if r.get("play_ok") else "没取到")) if r.get("play_sec") is not None else "未测",
            r["note"] or "正常")
        out.append({"vod_id": "jc%d" % i, "vod_name": _row_text(r), "vod_pic": "",
                    "vod_remarks": "测速", "vod_content": detail})
    return out


class Spider(_BaseSpider):
    def init(self, extend=""):
        try:
            _start()
        except Exception:
            pass

    def getName(self):
        return "全站测速"

    def homeContent(self, filter=False):
        try:
            _start()
        except Exception:
            pass
        return {"class": [{"type_id": "jc", "type_name": "🔧全站测速"}], "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg="1", filter=None, extend=None):
        if str(tid or "").strip() == "jc":
            cards = _cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        return {"list": [], "page": 1, "pagecount": 1, "limit": 0, "total": 0}

    def detailContent(self, ids):
        _f = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_f).startswith("jc"):
            cards = _cards()
            idx = 0
            try:
                idx = int(str(_f)[2:])
            except Exception:
                idx = 0
            text = cards[idx]["vod_content"] if 0 <= idx < len(cards) else ""
            return {"list": [{"vod_id": str(_f), "vod_name": "测速明细", "vod_pic": "",
                              "vod_content": text, "vod_play_from": "测速",
                              "vod_play_url": "全文$jc0"}]}
        return {"list": []}

    def playerContent(self, flag, id, vipFlags=""):
        return {"parse": 0, "url": "", "msg": "这是测速结果，不是播放地址"}

    def searchContent(self, key, quick, pg="1"):
        return {"list": []}
