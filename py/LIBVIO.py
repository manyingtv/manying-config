# LIBVIO v1.0 · 2026-11-16
# -*- coding: utf-8 -*-
"""
LIBVIO —— 曼影视自研单站 py 源（纯标准库，零第三方依赖）

协议：网页抓取型（MacCMS v10 魔改 + stui 模板，服务端渲染），站前有一道
自研 CDN 的 JS-PoW 算力题门：挑战页注入 TS/SIG/DIFF/MODE，找 nonce 使
SHA256(SIG+nonce) 以 DIFF 开头，写 Cookie __cdn_pow 重载，服务端签发
__cdn_verified（1800 秒）。参数每次现取不写死（TS 有时带引号，格式容错）；
通行证绑 IP 不绑 UA，盒子家庭 IP 稳定天然无碍。门细节见协议档案。
只收在线直链线（player_aaaa 的 from=vr2 类、url 为 mp4/m3u8 直链）；
网盘线（kuake/xunlei2 等）与 ty_new1 加密令牌线默认不收（详情期逐线
探第一集播放页分类，探不通则保留、播放时再判）。
取流必须带 Referer（本站主域），是「直链只带 UA」默认规矩的已批准例外：
无 Referer 时 v.vimsec.app 回 403，带了回 206。
分步诊断记在详情页「简介」的末尾，盒子上点开简介即可看卡在哪一步。
"""
import hashlib
import json
import re
import socket
import threading
import time
from base64 import b64decode
from urllib.parse import quote, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object

# ==================== CONFIG ====================
# 域名表：请求级轮换（当前域名优先，其后逐个试）。
# 主域 www.libvio.io；备域 www.libvio.to 有地域限制（云端被封、盒子待验）。
# 域名再轮换时查官方发布页：libviofabu.com / libfabu.com / www.libvio.app
BASE_URLS = [
    "https://www.libvio.io",
    "https://www.libvio.to",
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
HTTP_TIMEOUT = 20
PAGE_SIZE = 12          # 列表页每页条数（站方固定）
# 分类（tid -> 站内名）：1/2/3/4/15/16 为一级分类，余为 /show/ 二级分类，
# 两类 tid 在 /show/{tid} 列表路由下通用（实测）。
CLASSES = [
    ("1", "电影"), ("2", "剧集"), ("3", "综艺"), ("4", "番剧"),
    ("15", "日韩"), ("16", "欧美"),
    ("13", "国剧"), ("14", "港台"), ("24", "泰国剧"), ("21", "纪录片"),
    ("6", "动作"), ("7", "喜剧"), ("8", "爱情"), ("9", "科幻"),
    ("10", "恐怖"), ("11", "剧情"), ("12", "战争"), ("23", "动画"),
]
# 网盘线路的 player_aaaa from 取值（详情探线与播放时据此剔除）
NETDISK_FROMS = {"kuake", "kuake2", "xunlei", "xunlei2", "baidu", "baiduyun",
                 "ali", "alipan", "115", "115yun", "quark", "weiyun", "tianyi", "uc"}
# 加密令牌线 from（url 是令牌不是直链，默认不收）
ENCRYPT_FROMS = {"ty_new1"}
# PoW 求解保护：迭代上限取 max(EXPECT*32, 65536)，绝对上限 2^24；时间预算 30 秒
POW_ABS_MAX_ITER = 1 << 24
POW_TIME_BUDGET = 30.0
# __cdn_verified 名义有效期 1800 秒，提前 60 秒视为过期
VERIFIED_TTL = 1800
VERIFIED_MARGIN = 60
# ================== CONFIG 结束 ==================

_CARD_RE = re.compile(
    r'<a class="stui-vodlist__thumb[^"]*" href="/detail/(\d+)\.html" title="([^"]*)"'
    r'[^>]*data-original="([^"]*)"[^>]*>(.*?)</a>', re.S)
_RM_RE = re.compile(r'<span class="pic-text[^"]*">([^<]*)</span>')
_PANEL_RE = re.compile(r'<div class="(playlist-panel[^"]*)">')
_EP_RE = re.compile(r'<a href="/w/(\d+)-(\d+)-(\d+)\.html"[^>]*>([^<]*)</a>')
_AAAA_RE = re.compile(r'player_aaaa\s*=\s*(\{.*?\})\s*;?\s*</script>', re.S)
# 挑战页参数（每次现取，格式容错：TS 有时带引号）
_CH_TS = re.compile(r'\bTS\s*=\s*"?(\d+)"?')
_CH_SIG = re.compile(r'\bSIG\s*=\s*"([0-9a-fA-F]+)"')
_CH_DIFF = re.compile(r'\bDIFF\s*=\s*"([0-9a-fA-F]*)"')
_CH_MODE = re.compile(r'\bMODE\s*=\s*"(\w+)"')
_CH_POW = re.compile(r'\bPOW\s*=\s*"(__cdn_pow\w*)"')
_CH_EXPECT = re.compile(r'\bEXPECT\s*=\s*(\d+)')


def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", str(s))
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
             .replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " ")
             .strip())


def _esc_unescape(s):
    """MacCMS player url 的 escape() 编码还原（%uXXXX 与 %XX）。"""
    def _u(m):
        return chr(int(m.group(1), 16))
    s = re.sub(r"%u([0-9a-fA-F]{4})", _u, s or "")
    try:
        return unquote(s)
    except Exception:
        return s


class _NoRedirect(HTTPRedirectHandler):
    """关掉自动跳转：会话层要逐跳收 Set-Cookie 并识别 302 签发通行证。"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# ======================= Spider =======================


# ================= 自检(分类版) =================
_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_check_host(u):
    from urllib.parse import urlparse
    p = urlparse(u if "://" in u else "http://" + u)
    host = p.hostname or ""
    port = p.port or (443 if p.scheme == "https" else 80)
    s = socket.create_connection((host, port), timeout=6)
    s.close()
    return "%s:%d" % (host, port)


def _jc_run(sp):
    lines = []

    def add(t):
        lines.append(t)

    # 1) 域名连通
    try:
        hosts = list(BASE_URLS)
    except Exception:
        hosts = []
    for u in hosts:
        if not u:
            continue
        try:
            hp = _jc_check_host(u)
            add("✅ 域名连通: %s 能连上" % hp)
        except Exception as e:
            add("❌ 域名连通: %s (%s)" % (u, str(e)[:60]))
    # 2) 分类表
    cls = []
    try:
        home = sp.homeContent(False)
        cls = [c for c in (home.get("class") or [])
               if str(c.get("type_id")) != "jc"]
        if cls:
            add("✅ 分类表: %d 个分类" % len(cls))
        else:
            add("❌ 分类表: 没取到分类")
    except Exception as e:
        add("❌ 分类表: " + str(e)[:100])
    # 3) 分类片单
    vids = []
    if cls:
        tid = str(cls[0].get("type_id"))
        tname = cls[0].get("type_name", "")
        try:
            cat = sp.categoryContent(tid, "1", False, None)
            vids = cat.get("list") or []
            if vids:
                add("✅ 分类片单: 「%s」第1页 %d 条" % (tname, len(vids)))
            else:
                add("❌ 分类片单: 「%s」第1页没取到" % tname)
        except Exception as e:
            add("❌ 分类片单: " + str(e)[:100])
    else:
        add("❌ 分类片单: 无分类可测")
    # 4) 详情
    det = None
    if vids:
        vid = str(vids[0].get("vod_id") or "")
        vname = vids[0].get("vod_name", "")
        try:
            d = sp.detailContent([vid])
            dl = d.get("list") or []
            if dl and (dl[0].get("vod_play_url") or dl[0].get("vod_play_from")):
                det = dl[0]
                add("✅ 详情: 《%s》有播放线路" % vname)
            else:
                add("❌ 详情: 《%s》没取到线路" % vname)
        except Exception as e:
            add("❌ 详情: " + str(e)[:100])
    else:
        add("❌ 详情: 无片单可测")
    # 5) 播放
    if det:
        try:
            fu = det.get("vod_play_url", "") or ""
            first = fu.split("#")[0]
            ep = first.split("$", 1)[1] if "$" in first else first
            flag = (det.get("vod_play_from", "") or "").split("$$$")[0]
            pr = sp.playerContent(flag, ep, None)
            u = (pr.get("url") or "") if isinstance(pr, dict) else ""
            if u:
                add("✅ 播放: 第一线第一集取到地址")
            else:
                msg = str(pr.get("msg", ""))[:60] if isinstance(pr, dict) else ""
                add("❌ 播放: 第一线第一集没取到" + (": " + msg if msg else ""))
        except Exception as e:
            add("❌ 播放: " + str(e)[:100])
    else:
        add("❌ 播放: 无详情可测")
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    threading.Thread(target=_jc_run, args=(sp,), daemon=True).start()


class Spider(_BaseSpider):
    """LIBVIO 单站源：各方法返回 dict，searchContent 三参数（webhomeTV 规范）。"""

    def __init__(self, *args, **kwargs):
        self._host = BASE_URLS[0]
        self.diag = []
        self.last_error = ""
        self._last_host = ""
        self._fetch_err = ""
        self._sess = {}        # host -> {"jar": {name: value}, "verified_exp": float}
        self._play_cache = {}  # (vid, sid) -> player_aaaa cfg（详情探线时缓存第一集）
        self._opener = build_opener(_NoRedirect)
        if kwargs.get("host"):
            self._host = self._fix_host(kwargs["host"])
        if kwargs.get("extend") is not None:
            self.init(kwargs["extend"])

    # ---------- 诊断 ----------
    def _diag_log(self, step, ok, note=""):
        try:
            entry = "%s %s%s" % (step, "成功" if ok else "失败", ("：" + str(note)) if note else "")
            self.diag.append(entry)
            self.diag = self.diag[-12:]
            if not ok and note:
                self.last_error = "%s：%s" % (step, note)
        except Exception:
            pass

    def _diag_vod(self, vod_id="0"):
        lines = list(self.diag) or ["暂无诊断记录"]
        if self.last_error:
            lines.append("最近错误：" + str(self.last_error))
        episodes = "#".join("%s$diag%d" % (t, i) for i, t in enumerate(lines))
        return {"list": [{"vod_id": str(vod_id), "vod_name": "LIBVIO诊断（点开看卡在哪一步）",
                          "vod_pic": "", "vod_remarks": "诊断",
                          "vod_content": " / ".join(lines),
                          "vod_play_from": "诊断", "vod_play_url": episodes}]}

    # ---------- 基础 ----------
    def init(self, extend=None):
        if extend:
            s = str(extend).strip()
            if s.startswith("http"):
                self._host = self._fix_host(s)
            elif s.startswith("base="):
                self._host = self._fix_host(s[5:])
            elif s.startswith("{"):
                try:
                    obj = json.loads(s)
                    if obj.get("host"):
                        self._host = self._fix_host(obj["host"])
                    # 后门：预置 __cdn_verified（门变难时临时喂 Cookie 救急）
                    cv = obj.get("cdn_verified") or obj.get("cookie_verified")
                    if cv:
                        st = self._state(self._host)
                        st["jar"]["__cdn_verified"] = str(cv)
                        st["verified_exp"] = time.time() + VERIFIED_TTL - VERIFIED_MARGIN
                except Exception:
                    pass
            elif s.startswith("cdn_verified="):
                st = self._state(self._host)
                st["jar"]["__cdn_verified"] = s.split("=", 1)[1].strip()
                st["verified_exp"] = time.time() + VERIFIED_TTL - VERIFIED_MARGIN

    def getName(self):
        return "LIBVIO"

    @staticmethod
    def _fix_host(host):
        if host is None or (isinstance(host, str) and host.strip() == ""):
            host = BASE_URLS[0]
        return str(host).rstrip("/")

    # ---------- 会话层（Cookie 罐 + 逐跳跟随 + PoW 过门） ----------
    def _state(self, host):
        st = self._sess.get(host)
        if st is None:
            st = {"jar": {}, "verified_exp": 0.0}
            self._sess[host] = st
        return st

    def _send(self, url, headers):
        """发一次请求、不跟随跳转，返回 (status, headers, body_bytes)。
        云端验证时可整体替换此方法走单连接隧道（通行证绑 IP、云端出口轮换）。"""
        req = Request(url, headers=headers, method="GET")
        try:
            with self._opener.open(req, timeout=HTTP_TIMEOUT) as resp:
                return resp.status, resp.headers, resp.read()
        except HTTPError as e:
            try:
                body = e.read()
            except Exception:
                body = b""
            return e.code, e.headers, body

    def _store_cookies(self, st, headers):
        try:
            raw_list = headers.get_all("Set-Cookie") or []
        except Exception:
            raw_list = []
        for raw in raw_list:
            m = re.match(r"\s*([^=;]+)=([^;]*)", raw or "")
            if not m:
                continue
            name, val = m.group(1).strip(), m.group(2).strip()
            if val == "" or "max-age=0" in (raw or "").lower():
                st["jar"].pop(name, None)
                if name == "__cdn_verified":
                    st["verified_exp"] = 0.0
            else:
                st["jar"][name] = val
                if name == "__cdn_verified":
                    st["verified_exp"] = time.time() + VERIFIED_TTL - VERIFIED_MARGIN

    def _request(self, host, url, referer=None):
        """带 Cookie 罐发请求并逐跳跟随跳转（每跳都收 Set-Cookie），
        返回 (status, headers, body_bytes)。"""
        st = self._state(host)
        headers = {"User-Agent": UA,
                   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                   "Accept-Language": "zh-CN,zh;q=0.9",
                   "Accept-Encoding": "identity"}
        if referer:
            headers["Referer"] = referer
        cur = url
        status, rheaders, body = 0, {}, b""
        for _ in range(6):
            h = dict(headers)
            if st["jar"]:
                h["Cookie"] = "; ".join("%s=%s" % kv for kv in st["jar"].items())
            status, rheaders, body = self._send(cur, h)
            self._store_cookies(st, rheaders)
            if status in (301, 302, 303, 307, 308):
                loc = rheaders.get("Location") or ""
                if loc:
                    if loc.startswith("/"):
                        loc = host + loc
                    cur = loc
                    continue
            return status, rheaders, body
        return status, rheaders, body

    @staticmethod
    def _is_challenge(status, headers, body):
        if status != 403:
            return False
        ch = ""
        try:
            ch = (headers.get("x-cdn-challenge") or "").lower()
        except Exception:
            pass
        if ch:
            return True
        text = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body or "")
        return "__cdn_pow" in text and "DIFF" in text

    def _solve_pow(self, host, body_text):
        """解当前挑战页的 PoW，成功返回 True 并已把 __cdn_pow 写进罐。"""
        m_ts = _CH_TS.search(body_text)
        m_sig = _CH_SIG.search(body_text)
        m_diff = _CH_DIFF.search(body_text)
        m_mode = _CH_MODE.search(body_text)
        if not (m_ts and m_sig and m_diff and m_mode):
            self._diag_log("过门", False, "挑战页参数不全（站方可能改了门）")
            return False
        ts, sig, diff, mode = m_ts.group(1), m_sig.group(1), m_diff.group(1), m_mode.group(1)
        m_pow = _CH_POW.search(body_text)
        pow_name = m_pow.group(1) if m_pow else "__cdn_pow"
        m_exp = _CH_EXPECT.search(body_text)
        expect = int(m_exp.group(1)) if m_exp else (16 ** len(diff))
        cap = min(max(expect * 32, 65536), POW_ABS_MAX_ITER)
        t0 = time.time()
        nonce = -1
        n = 0
        hb = hashlib.sha256
        sig_b = sig.encode()
        while n < cap:
            if hb(sig_b + str(n).encode()).hexdigest().startswith(diff):
                nonce = n
                break
            n += 1
            if n & 0x1FFF == 0 and time.time() - t0 > POW_TIME_BUDGET:
                break
        dt = time.time() - t0
        if nonce < 0:
            self._diag_log("过门", False, "难度%s 试%d次/%.1f秒未解出（难度可能上调）" % (diff, n, dt))
            return False
        st = self._state(host)
        st["jar"][pow_name] = "%s_%s_%d_%s" % (ts, mode, nonce, sig)
        self._diag_log("过门", True, "难度%s，试%d次，%.2f秒" % (diff, nonce + 1, dt))
        return True

    def _fetch_on(self, host, path, referer=None):
        """在指定域名上取一页：遇挑战自动解题重走（最多 2 轮）。
        成功返回 HTML 文本，失败返回空串并记 _fetch_err。"""
        url = host + path
        ref = (host + referer) if referer and referer.startswith("/") else referer
        status, headers, body = self._request(host, url, ref)
        for _ in range(2):
            if not self._is_challenge(status, headers, body):
                break
            text = body.decode("utf-8", "replace")
            if not self._solve_pow(host, text):
                self._fetch_err = "过门失败"
                return ""
            status, headers, body = self._request(host, url, ref)
        if self._is_challenge(status, headers, body):
            self._fetch_err = "过门后仍被挑战（云端出口 IP 轮换时常见，盒子单 IP 无此问题）"
            return ""
        if status != 200:
            self._fetch_err = "HTTP %s" % status
            return ""
        return body.decode("utf-8", "replace")

    def _fetch(self, path, referer=None):
        """当前域名优先轮换取页，成功返回 HTML，失败返回空串。"""
        hosts = []
        h = self._fix_host(self._host)
        if h not in hosts:
            hosts.append(h)
        for b in BASE_URLS:
            if b not in hosts:
                hosts.append(b)
        for host in hosts:
            try:
                html = self._fetch_on(host, path, referer)
            except Exception as e:
                self._fetch_err = "%s" % type(e).__name__
                html = ""
            if html:
                self._last_host = host
                if host != h:
                    self._host = host
                return html
        self._last_host = ""
        return ""

    # ---------- 列表解析（首页/分类/搜索共用卡片结构） ----------
    @staticmethod
    def _parse_cards(html):
        out, seen = [], set()
        for m in _CARD_RE.finditer(html or ""):
            vid, name, pic, inner = m.group(1), _clean(m.group(2)), m.group(3), m.group(4)
            if vid in seen:
                continue
            seen.add(vid)
            rm = _RM_RE.search(inner)
            remarks = _clean(rm.group(1)) if rm else ""
            out.append({"vod_id": vid, "vod_name": name,
                        "vod_pic": pic, "vod_remarks": remarks})
        return out

    @staticmethod
    def _pagecount(html, tid, page):
        mx = page
        for m in re.finditer(r'href="/show/%s--------(\d+)---\.html"' % re.escape(str(tid)), html or ""):
            try:
                mx = max(mx, int(m.group(1)))
            except Exception:
                pass
        return mx

    @staticmethod
    def _show_path(tid, page):
        if page <= 1:
            return "/show/%s-----------.html" % tid
        return "/show/%s--------%d---.html" % (tid, page)

    # ---------- 首页 / 分类 ----------
    def homeContent(self, filter=False):
        try: _jc_start(self)
        except Exception: pass
        cls = [{"type_id": tid, "type_name": name} for tid, name in CLASSES]
        return {"class": [{"type_id": "jc", "type_name": "🔧检测"}] + cls, "filters": {}, "list": []}

    def homeVideoContent(self):
        html = self._fetch("/")
        lst = self._parse_cards(html)[:24]
        if lst:
            self._diag_log("首页", True, "%d条（域名 %s）" % (len(lst), self._last_host))
        else:
            self._diag_log("首页", False, getattr(self, "_fetch_err", "无响应"))
        return {"list": lst}

    def categoryContent(self, tid, pg="1", filter=None, extend=None):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        tid = str(tid or "1")
        if tid not in dict(CLASSES):
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0, "list": []}
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        html = self._fetch(self._show_path(tid, page))
        lst = self._parse_cards(html)
        pc = self._pagecount(html, tid, page) if html else page
        if pc < page:
            pc = page
        if lst:
            self._diag_log("列表", True, "分类%s 第%d页 %d条" % (tid, page, len(lst)))
        else:
            self._diag_log("列表", False, getattr(self, "_fetch_err", "无响应"))
        return {"page": page, "pagecount": pc, "limit": PAGE_SIZE,
                "total": pc * PAGE_SIZE, "list": lst}

    # ---------- 播放页解析与线路分类 ----------
    def _fetch_player_cfg(self, vid, sid, nid):
        """取播放页并解析 player_aaaa，成功返回 dict，失败返回 None。"""
        html = self._fetch("/w/%s-%s-%s.html" % (vid, sid, nid),
                           referer="/detail/%s.html" % vid)
        if not html:
            return None
        m = _AAAA_RE.search(html)
        if not m:
            return None
        try:
            return json.loads(m.group(1))
        except Exception:
            return None

    @staticmethod
    def _cfg_url(cfg):
        """从 player_aaaa 取真实地址（处理 encrypt 1/2 的 escape/base64 编码）。"""
        if not cfg:
            return ""
        url = str(cfg.get("url") or "")
        enc = cfg.get("encrypt")
        if url and not url.startswith("http"):
            if enc in (1, "1"):
                url = _esc_unescape(url)
            elif enc in (2, "2"):
                try:
                    url = _esc_unescape(b64decode(url).decode("utf-8", "replace"))
                except Exception:
                    pass
        return url

    def _classify_cfg(self, cfg):
        """线路分类：direct（直链可收）/ netdisk（网盘）/ encrypt（加密令牌）/ unknown。"""
        if not cfg:
            return "unknown"
        frm = str(cfg.get("from") or "")
        url = self._cfg_url(cfg)
        if frm in NETDISK_FROMS or "pan." in url:
            return "netdisk"
        if frm in ENCRYPT_FROMS:
            return "encrypt"
        if url.startswith("http") and (".mp4" in url or ".m3u8" in url):
            return "direct"
        if url and not url.startswith("http"):
            return "encrypt"
        return "unknown"

    # ---------- 详情 ----------
    def _parse_detail(self, vid, html):
        d = {"vod_id": str(vid)}
        h1 = re.search(r'<h1 class="title">([^<]+)</h1>', html)
        d["vod_name"] = _clean(h1.group(1)) if h1 else ""
        pm = re.search(r'vod-poster__wrap">.*?<img[^>]*data-original="([^"]+)"', html, re.S)
        if not pm:
            pm = re.search(r'vod-hero__backdrop"[^>]*data-src="([^"]+)"', html)
        d["vod_pic"] = pm.group(1) if pm else ""
        items = [_clean(x) for x in re.findall(r'<span class="meta-item">([^<]*)</span>', html)]
        d["vod_actor"] = ""
        d["vod_director"] = ""
        d["vod_year"] = ""
        d["vod_area"] = ""
        d["type_name"] = ""
        d["vod_remarks"] = ""
        for it in items:
            if it.startswith("主演："):
                d["vod_actor"] = it[3:].strip()
            elif it.startswith("导演："):
                d["vod_director"] = it[3:].strip()
            elif re.match(r"^(19|20)\d{2}$", it):
                d["vod_year"] = it
            elif it.startswith("更新"):
                d["vod_remarks"] = it.replace("更新", "", 1).strip(" ：:")
        if items:
            d["type_name"] = items[0]
            if len(items) > 1 and items[1] != d["vod_year"] \
                    and not items[1].startswith(("主演", "导演", "上映", "更新", "共")):
                d["vod_area"] = items[1]
        cm = re.search(r'<span class="detail-content"[^>]*>(.*?)</span>', html, re.S)
        if not cm:
            cm = re.search(r'<span class="detail-sketch"[^>]*>(.*?)</span>', html, re.S)
        d["vod_content"] = _clean(cm.group(1)) if cm else ""
        # ---- 在线播放面板（排除 netdisk-panel） ----
        lines = []   # (sid, 线名, [(nid, sid, 集名)])
        chunks = _PANEL_RE.split(html)
        # split 结果：[面板前, class1, 内容1, class2, 内容2, ...]
        for i in range(1, len(chunks) - 1, 2):
            cls_attr, seg = chunks[i], chunks[i + 1]
            if "netdisk" in cls_attr:
                continue
            seg = seg.split('<div class="recommend-panel"')[0]
            h3 = re.search(r"<h3>([^<]*)</h3>", seg)
            name = _clean(h3.group(1)) if h3 else ""
            name = re.sub(r"播放$", "", name).strip() or "在线"
            eps = []
            for em in _EP_RE.finditer(seg):
                if em.group(1) != str(vid):
                    continue
                ep_name = _clean(em.group(4)) or ("第%s集" % em.group(3))
                ep_name = ep_name.replace("$", "_").replace("#", "_")
                eps.append((int(em.group(3)), em.group(2), ep_name))
            if eps:
                eps.sort(key=lambda x: x[0])
                lines.append((eps[0][1], name, eps))
        if not lines:
            # 无面板（多为电影）：用「立即播放」按钮兜底成一条单集线
            bm = re.search(r'class="play-btn">\s*<a href="/w/(\d+)-(\d+)-(\d+)\.html"', html)
            if bm and bm.group(1) == str(vid):
                lines.append((bm.group(2), "播放",
                              [(int(bm.group(3)), bm.group(2), "正片")]))
        # ---- 逐线探第一集：剔除网盘/加密线（探不通则保留，播放时再判） ----
        from_names, from_urls = [], []
        skipped = []
        for sid, name, eps in lines:
            cfg = self._fetch_player_cfg(vid, sid, eps[0][0])
            kind = self._classify_cfg(cfg) if cfg else "unknown"
            if cfg:
                self._play_cache[(str(vid), str(sid))] = cfg
            if kind in ("netdisk", "encrypt"):
                skipped.append("%s(%s)" % (name, "网盘" if kind == "netdisk" else "加密"))
                continue
            seen_name = name
            dup = 2
            while seen_name in from_names:
                seen_name = "%s%d" % (name, dup)
                dup += 1
            from_names.append(seen_name)
            from_urls.append("#".join(
                "%s$%s-%s-%d" % (ep_name, vid, sid, nid) for nid, _s, ep_name in eps))
        d["vod_play_from"] = "$$$".join(from_names)
        d["vod_play_url"] = "$$$".join(from_urls)
        d["_lines"] = len(from_names)
        d["_skipped"] = skipped
        return d

    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "LIBVIO检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        if not ids:
            return {"list": []}
        vid = str(ids[0])
        html = self._fetch("/detail/%s.html" % vid)
        if not html:
            self._diag_log("详情", False, "id=%s %s" % (vid, getattr(self, "_fetch_err", "无响应")))
            return self._diag_vod(vid)
        d = self._parse_detail(vid, html)
        lines = d.pop("_lines", 0)
        skipped = d.pop("_skipped", [])
        if skipped:
            self._diag_log("详情", True, "跳过%s" % "/".join(skipped))
        if lines:
            self._diag_log("详情", True, "在线线路%d个" % lines)
        else:
            self._diag_log("详情", False, "id=%s 无在线播放线（可能只有网盘资源）" % vid)
            d["vod_content"] = ((d.get("vod_content") or "") +
                                "\n（本站该片暂无在线播放线，只有网盘资源，曼影视无法播放网盘链接。）").strip()
        diag_lines = list(self.diag) or ["暂无诊断记录"]
        d["vod_content"] = ((d.get("vod_content") or "") + "\n\n【诊断】" + "；".join(diag_lines)).strip()
        return {"list": [d]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def searchContentPage(self, key, quick=False, pg="1"):
        try:
            return self._search(key, pg)
        except Exception as e:
            self._diag_log("搜索", False, e)
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0, "list": []}

    def _search(self, key, pg="1"):
        key = (key or "").strip().strip('"').strip("'")
        if not key:
            return {"page": 1, "pagecount": 0, "limit": 20, "total": 0, "list": []}
        if "%" in key:
            try:
                dec = unquote(key)
                if dec and dec != key:
                    key = dec.strip()
            except Exception:
                pass
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        wd = quote(key, safe="")
        if page <= 1:
            path = "/search/%s-------------.html" % wd
        else:
            path = "/search/%s-%d------------.html" % (wd, page)
        html = self._fetch(path)
        # 站方搜索限流：两次搜索间隔须 ≥5 秒，撞上提示页等 5.5 秒重试一次
        if html and ("请不要频繁操作" in html or "搜索时间间隔" in html):
            self._diag_log("搜索", False, "撞站方限流（间隔5秒），等5.5秒重试")
            time.sleep(5.5)
            html = self._fetch(path)
        if html and ("请不要频繁操作" in html or "搜索时间间隔" in html):
            self._diag_log("搜索", False, "重试后仍限流，稍后再搜")
            return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
        lst = self._parse_cards(html)
        pc = page
        for m in re.finditer(r'href="/search/[^"]*?-(\d+)-+\.html"', html or ""):
            try:
                pc = max(pc, int(m.group(1)))
            except Exception:
                pass
        if lst:
            self._diag_log("搜索", True, "「%s」%d条" % (key, len(lst)))
        else:
            self._diag_log("搜索", True, "「%s」0条（站内无此片）" % key)
        return {"page": page, "pagecount": pc, "limit": len(lst) or 20,
                "total": len(lst), "list": lst}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=""):
        pid = str(id or "")
        if pid.startswith("jc"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是检测结果，不是播放地址"}
        if pid.startswith("diag"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是诊断记录，不是播放地址"}
        m = re.match(r"^(\d+)-(\d+)-(\d+)$", pid)
        if not m:
            return {"parse": 0, "url": pid, "header": {"User-Agent": UA}}
        vid, sid, nid = m.group(1), m.group(2), m.group(3)
        cfg = self._play_cache.get((vid, sid)) if int(nid) == 1 else None
        if cfg is None:
            cfg = self._fetch_player_cfg(vid, sid, nid)
        host = self._fix_host(self._last_host or self._host)
        # 取流必须带 Referer（本站主域）——已批准的例外，见文件头与协议档案
        headers = {"User-Agent": UA, "Referer": host + "/"}
        if not cfg:
            self._diag_log("播放", False, "播放页取不到（%s）" % getattr(self, "_fetch_err", "无响应"))
            return {"parse": 0, "url": "", "header": headers,
                    "msg": "播放页暂时取不到，稍后重试"}
        kind = self._classify_cfg(cfg)
        url = self._cfg_url(cfg)
        if kind == "direct":
            self._diag_log("播放", True, "%s 直链（from=%s）" % (flag or "", cfg.get("from")))
            return {"parse": 0, "url": url, "header": headers}
        if kind == "netdisk":
            self._diag_log("播放", False, "%s 是网盘线（from=%s）" % (flag or "", cfg.get("from")))
            return {"parse": 0, "url": "", "header": headers,
                    "msg": "该线路是网盘资源，曼影视无法播放，请切换其他线路"}
        if kind == "encrypt":
            # 加密令牌线：交回播放页走 App 解析/嗅探兜底
            self._diag_log("播放", False, "%s 是加密线（from=%s），交播放页嗅探" % (flag or "", cfg.get("from")))
            return {"parse": 1, "url": host + "/w/%s.html" % pid, "header": headers}
        self._diag_log("播放", False, "%s 未识别线路（from=%s）" % (flag or "", cfg.get("from")))
        return {"parse": 0, "url": "", "header": headers,
                "msg": "该线路暂不支持，请切换其他线路"}

    # ---------- 杂项 ----------
    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def localProxy(self, param):
        return {"list": [], "parse": 0, "url": ""}

    def liveContent(self, url):
        return {"list": []}


# ======================= 函数式接口（模块级，webhomeTV 函数风格） =======================

_default = None

def _sp():
    global _default
    if _default is None:
        _default = Spider()
    return _default

def init(extend=None):
    _sp().init(extend)

def homeContent(filter=False):
    try:
        return json.dumps(_sp().homeContent(filter), ensure_ascii=False)
    except Exception:
        return json.dumps({"class": [], "filters": {}, "list": []}, ensure_ascii=False)

def homeVideoContent():
    return json.dumps(_sp().homeVideoContent(), ensure_ascii=False)

def categoryContent(tid, pg="1", filter=False, extend=None):
    return json.dumps(_sp().categoryContent(tid, pg, filter, extend), ensure_ascii=False)

def detailContent(ids):
    if not ids:
        return '{"list":[]}'
    return json.dumps(_sp().detailContent(ids), ensure_ascii=False)

def searchContent(key, quick=False, pg="1"):
    return json.dumps(_sp().searchContent(key, quick, pg), ensure_ascii=False)

def playerContent(flag, id, vipFlags=None):
    return json.dumps(_sp().playerContent(flag, id, vipFlags), ensure_ascii=False)

def manualVideoCheck():
    return False

def isVideoFormat(url):
    return False
