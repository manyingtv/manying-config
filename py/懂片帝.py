# -*- coding: utf-8 -*-
"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '懂片帝4K[优]',
  lang: 'hipy',
})
================================================================================
懂片帝 dongpian1.com  TVBox Spider（自愈版）
--------------------------------------------------------------------------------
相比原版的 3 处关键升级：
  1) SIGN_KEY 自动抓取：不再写死。启动/失效时自动拉首页 -> 定位
     movie-card-runtime-*.js -> 正则抠出当前 KEY，并缓存。key 轮换后可自愈。
  2) 多域名自动切换：主站挂了自动切备用域名（HOSTS 列表）。
  3) 401/403 时自动刷新 key 并重试一次，签名头名不变，只换 key。
其余逻辑（HLS 去广告代理 / 详情白名单 / 4K 排序 / 播放解析）与原版一致。

用法：
  - TVBox：作为 jar/hipy 蜘蛛导入；或在配置里 type:3 指向本文件。
  - 电脑测试：python 懂片帝4K_自愈版.py   （会跑一遍自检）
依赖：requests   （可选：若想更稳地抓 key，可 pip install playwright）
================================================================================
"""
import re
import json
import hmac
import hashlib
import time
import secrets
import uuid
import threading
import requests
from urllib.parse import quote, unquote, urljoin, urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

try:
    from base.spider import Spider as BaseSpider
    RUN_IN_TVBOX = True
except ImportError:
    RUN_IN_TVBOX = False
    class BaseSpider:
        def init(self, extend=""): pass
        def getName(self): return "懂片帝4K"


# ==================== 全局配置 ====================
# 备用域名：主站打不开时按顺序尝试，可自行增删
HOSTS = [
    "https://dongpian1.com",
    "https://dongpian17.com",
]

# 兜底 KEY：仅在网络抓不到、且站方恰好未轮换时救急；抓到新的会被覆盖
FALLBACK_SIGN_KEY = "8b9a908a05eac640e1ee06f52acaa741bfe4ba9e004eeffdbeb635e532e06666"

UA = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36")


# ==================== HLS 清洗（与原版一致） ====================
def clean_m3u8(text, ad_keywords, min_duration=0.5):
    try:
        lines = text.splitlines()
        if not lines or lines[0].strip() != "#EXTM3U":
            return text
        if "#EXT-X-MAP:" in text:
            return text
        header_lines, segments = [], []
        cur = {"tags": [], "uri": "", "dur": 0.0}
        in_seg = False
        orig_seq = 0
        has_endlist = False
        for line in lines:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#EXTINF:"):
                in_seg = True
                m = re.search(r"#EXTINF:([0-9.]+)", s)
                cur["dur"] = float(m.group(1)) if m else 3.0
                cur["tags"].append(line)
            elif s.startswith("#EXT-X-MEDIA-SEQUENCE:"):
                m = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", s)
                if m:
                    orig_seq = int(m.group(1))
            elif s == "#EXT-X-ENDLIST":
                has_endlist = True
            elif s.startswith("#"):
                if in_seg:
                    cur["tags"].append(line)
                else:
                    header_lines.append(line)
            else:
                if in_seg:
                    cur["uri"] = s
                    segments.append(cur)
                    cur = {"tags": [], "uri": "", "dur": 0.0}
                    in_seg = False
                else:
                    header_lines.append(line)
        if not segments:
            return text
        cleaned, removed = [], 0
        for seg in segments:
            uri_low = seg["uri"].lower()
            is_ad = any(k in uri_low for k in ad_keywords)
            if 0 < seg["dur"] < min_duration:
                is_ad = True
            if is_ad:
                removed += 1
                continue
            cleaned.extend(seg["tags"])
            cleaned.append(seg["uri"])
        seg_count = sum(1 for x in cleaned if not x.strip().startswith("#"))
        if seg_count < 3:
            return text
        out = ["#EXTM3U"]
        out.extend(l for l in header_lines if not l.strip().startswith("#EXTM3U"))
        if removed > 0:
            out.append(f"#EXT-X-MEDIA-SEQUENCE:{orig_seq + removed}")
        out.extend(cleaned)
        if has_endlist:
            out.append("#EXT-X-ENDLIST")
        return "\n".join(out)
    except Exception:
        return text


def absolutize_m3u8(text, base_url, proxy_port=0):
    try:
        p = urlparse(base_url)
        base_dir = p.path.rsplit("/", 1)[0] + "/"
        base = f"{p.scheme}://{p.netloc}{base_dir}"
        out = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                out.append(line)
                continue
            if s.startswith("#EXT-X-KEY:") or s.startswith("#EXT-X-MAP:"):
                def repl(m):
                    uri = m.group(1)
                    abs_uri = uri if uri.startswith("http") else urljoin(base, uri)
                    if proxy_port > 0:
                        return f'URI="http://127.0.0.1:{proxy_port}/?url={quote(abs_uri, safe="")}"'
                    return f'URI="{abs_uri}"'
                out.append(re.sub(r'URI="([^"]+)"', repl, s))
            elif s.startswith("#"):
                out.append(line)
            else:
                out.append(urljoin(base, s))
        return "\n".join(out)
    except Exception:
        return text


# ==================== HLS 代理（与原版一致） ====================
class HLSProxyServer:
    _server = None
    _port = 0
    _lock = threading.Lock()
    _session = None
    _session_lock = threading.Lock()
    _cache = {}
    _cache_lock = threading.Lock()
    _cache_ttl = 8

    class _ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    @classmethod
    def _get_session(cls, ua, referer):
        if cls._session is None:
            with cls._session_lock:
                if cls._session is None:
                    s = requests.Session()
                    s.headers.update({"User-Agent": ua, "Accept": "*/*",
                                      **({"Referer": referer} if referer else {})})
                    cls._session = s
        return cls._session

    @classmethod
    def _fetch(cls, url, ua, referer):
        with cls._cache_lock:
            hit = cls._cache.get(url)
            if hit and time.time() - hit[0] < cls._cache_ttl:
                return hit[1]
        try:
            r = cls._get_session(ua, referer).get(url, timeout=6)
            text = r.content.decode("utf-8", "replace")
            with cls._cache_lock:
                cls._cache[url] = (time.time(), text)
                if len(cls._cache) > 100:
                    items = sorted(cls._cache.items(), key=lambda x: x[1][0])
                    for k, _ in items[:50]:
                        cls._cache.pop(k, None)
            return text
        except Exception:
            return None

    @classmethod
    def start(cls, config):
        with cls._lock:
            if cls._server is not None:
                return cls._port
            for port in range(9979, 9999):
                try:
                    handler = cls._make_handler(config)
                    srv = cls._ThreadingHTTPServer(("127.0.0.1", port), handler)
                    threading.Thread(target=srv.serve_forever, daemon=True).start()
                    cls._server = srv
                    cls._port = port
                    return port
                except OSError:
                    continue
                except Exception:
                    continue
            return 0

    @classmethod
    def stop(cls):
        with cls._lock:
            if cls._server is not None:
                try:
                    cls._server.shutdown()
                except Exception:
                    pass
                cls._server = None
                cls._port = 0

    @classmethod
    def _make_handler(cls, config):
        ad_keywords = config.get("ad_keywords", [])
        min_duration = config.get("min_duration", 0.5)
        default_ua = config.get("ua", "Mozilla/5.0")
        default_ref = config.get("referer", "")

        class Handler(BaseHTTPRequestHandler):
            def _rewrite_master(self, text, base_url):
                port = HLSProxyServer._port
                if port <= 0:
                    return text
                out = []
                for line in text.splitlines():
                    s = line.strip()
                    if not s or s.startswith("#"):
                        out.append(line)
                        continue
                    absolute = urljoin(base_url, s)
                    if ".m3u8" in absolute.lower():
                        out.append(f"http://127.0.0.1:{port}/?url={quote(absolute, safe='')}")
                    else:
                        out.append(absolute)
                return "\n".join(out)

            def _do_fetch(self):
                try:
                    parsed = urlparse(self.path)
                    params = parse_qs(parsed.query)
                    target = params.get("url", [""])[0]
                    if not target:
                        self.send_response(400)
                        self.end_headers()
                        return
                    is_m3u8 = "m3u8" in target.lower()
                    if not is_m3u8:
                        try:
                            r = requests.get(target, headers={"User-Agent": default_ua,
                                             "Referer": default_ref}, timeout=10, stream=True)
                            self.send_response(r.status_code)
                            for k, v in r.headers.items():
                                if k.lower() not in ("content-length", "transfer-encoding", "connection"):
                                    self.send_header(k, v)
                            self.end_headers()
                            for chunk in r.iter_content(8192):
                                self.wfile.write(chunk)
                            return
                        except Exception:
                            self.send_response(502)
                            self.end_headers()
                            return
                    text = HLSProxyServer._fetch(target, default_ua, default_ref)
                    if text is None:
                        self.send_response(302)
                        self.send_header("Location", target)
                        self.end_headers()
                        return
                    if "#EXT-X-STREAM-INF" in text:
                        text = self._rewrite_master(text, target)
                    else:
                        text = clean_m3u8(text, ad_keywords, min_duration)
                        text = absolutize_m3u8(text, target, HLSProxyServer._port)
                    body = text.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.apple.mpegurl")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "max-age=6")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(body)
                except Exception:
                    try:
                        self.send_response(302)
                        self.send_header("Location", target)
                        self.end_headers()
                    except Exception:
                        pass

            def do_GET(self):
                self._do_fetch()
            def do_HEAD(self):
                self._do_fetch()
            def do_OPTIONS(self):
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "*")
                self.end_headers()
            def log_message(self, *args):
                pass

        return Handler


# ==================== Spider ====================

# ================= 自检(分类版) =================
import socket as _jc_socket
import threading as _jc_threading
from urllib.parse import urlparse as _jc_urlparse

_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = _jc_threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_run(sp, hosts):
    lines = []

    def add(t):
        lines.append(t)

    for h in hosts:
        if not h:
            continue
        try:
            u = _jc_urlparse(h)
            port = u.port or (443 if u.scheme == "https" else 80)
            s = _jc_socket.create_connection((u.hostname, port), timeout=6)
            s.close()
            add("✅ 域名连通: %s" % h)
        except Exception as e:
            add("❌ 域名连通: %s (%s)" % (h, str(e)[:60]))
    first_vod = None
    try:
        cls = sp.homeContent(False).get("class", [])
        real = [c for c in cls if str(c.get("type_id")) != "jc"]
        add("✅ 分类表: %d 个" % len(real) if real else "❌ 分类表: 空")
        if real:
            tid = str(real[0].get("type_id"))
            try:
                cat = sp.categoryContent(tid, "1", False, None)
                lst = cat.get("list", [])
                add("✅ 分类片单: 「%s」%d 条" % (real[0].get("type_name", tid), len(lst)) if lst else "❌ 分类片单: 「%s」0 条" % real[0].get("type_name", tid))
                if lst:
                    first_vod = lst[0]
            except Exception as e:
                add("❌ 分类片单: " + str(e)[:80])
    except Exception as e:
        add("❌ 分类表: " + str(e)[:80])
    if first_vod:
        try:
            det = sp.detailContent([first_vod.get("vod_id")]).get("list", [])
            if det and det[0].get("vod_play_url"):
                add("✅ 详情: 《%s》线路 %d 条" % (first_vod.get("vod_name", ""), len(str(det[0].get("vod_play_from", "")).split("$$$"))))
                fu = det[0].get("vod_play_url", "")
                ep = fu.split("#")[0]
                ep_id = ep.split("$", 1)[1] if "$" in ep else ""
                flag = str(det[0].get("vod_play_from", "")).split("$$$")[0]
                try:
                    pr = sp.playerContent(flag, ep_id, None)
                    u = pr.get("url") or ""
                    add("✅ 播放: 第一线取到地址" if u else "❌ 播放: 第一线没取到地址 " + str(pr.get("msg", ""))[:50])
                except Exception as e:
                    add("❌ 播放: " + str(e)[:80])
            else:
                add("❌ 详情: 《%s》打不开或没有线路" % first_vod.get("vod_name", ""))
        except Exception as e:
            add("❌ 详情: " + str(e)[:80])
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp, hosts):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    _jc_threading.Thread(target=_jc_run, args=(sp, hosts), daemon=True).start()


class Spider(BaseSpider):
    PAGE_SIZE = 20
    ENABLE_HLS_CLEAN = True

    PLAIN_WHITELIST_IDS = {"yyzy1080", "mdzy", "ikun", "wsyzy", "zuida", "liangzi", "niuniu"}
    PLAIN_WHITELIST_NAMES = {"1080zyk", "魔都资源", "ikun资源", "无水印资源",
                             "最大资源", "量子资源", "牛牛资源"}
    KIND_MAP = {"movie": "movie", "series": "series", "anime": "anime",
                "variety": "variety", "short": "short"}
    PLAY_HEADERS = {"User-Agent": UA, "Origin": HOSTS[0], "Referer": HOSTS[0] + "/"}

    # ---- 运行时状态 ----
    host = HOSTS[0]
    SIGN_KEY = FALLBACK_SIGN_KEY
    _key_lock = threading.Lock()
    _key_ts = 0           # 上次成功抓 key 的时间
    _key_ttl = 6 * 3600   # key 缓存 6 小时，过期再抓

    def init(self, extend=""):
        # 允许 extend 里覆盖域名 / key：{"host":"https://xxx","sign_key":"xxx"}
        ext = {}
        if isinstance(extend, str) and extend.strip():
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        elif isinstance(extend, dict):
            ext = extend
        if ext.get("host"):
            self.host = ext["host"].rstrip("/")
        if ext.get("sign_key"):
            self.SIGN_KEY = ext["sign_key"]
        self.proxy_config = {
            "ad_keywords": ["advert", "preroll", "片头", "广告", "/gg/", "banner",
                            "promo", "casino", "博彩", "充值", "sponsor", "/ad/",
                            "/ads/", "ad.mp4", "ad.m3u8"],
            "min_duration": 0.5,
            "ua": self.PLAY_HEADERS["User-Agent"],
            "referer": self.host + "/",
        }
        # 首次抓一次 key（失败则用兜底 key，不阻塞启动）
        self._refresh_key(force=False)

    def destroy(self):
        try:
            HLSProxyServer.stop()
        except Exception:
            pass

    # ========== 自动抓取最新 SIGN_KEY ==========
    def _refresh_key(self, force=False):
        """拉首页 -> 找 movie-card-runtime-*.js -> 正则抠 64 位 hex key。
        成功返回 True 并更新 self.SIGN_KEY；失败保留旧值/兜底值。"""
        with self._key_lock:
            if not force and (time.time() - self._key_ts) < self._key_ttl and self.SIGN_KEY:
                return True
            for base in HOSTS:
                try:
                    home = requests.get(base + "/", headers={"User-Agent": UA}, timeout=12)
                    if home.status_code != 200:
                        continue
                    html = home.text
                    # 找运行时 js 文件名
                    m = re.search(r'(/[^"\']*movie-card-runtime-[^"\']*?\.js)', html)
                    js_urls = []
                    if m:
                        js_urls.append(urljoin(base + "/", m.group(1)))
                    # 兜底：抓首页里所有本地 js 逐个找
                    if not js_urls:
                        js_urls = [urljoin(base + "/", s) for s in
                                   re.findall(r'src="([^"]+?\.js)"', html)][:8]
                    for ju in js_urls:
                        try:
                            jr = requests.get(ju, headers={"User-Agent": UA,
                                              "Referer": base + "/"}, timeout=12)
                            if jr.status_code != 200:
                                continue
                            js = jr.text
                            # key 常见形态：64 位十六进制；附近常带 sign/KEY/secret 字样
                            cand = re.findall(r'\b([0-9a-fA-F]{64})\b', js)
                            if cand:
                                # 优先取靠近 sign/key 标识的那一个
                                picked = cand[0]
                                low = js.lower()
                                for c in cand:
                                    idx = low.find(c.lower())
                                    if idx > 0 and any(w in low[max(0, idx-40):idx]
                                                       for w in ("sign", "key", "secret", "hmac")):
                                        picked = c
                                        break
                                self.SIGN_KEY = picked
                                self.host = base
                                self._key_ts = time.time()
                                self.PLAY_HEADERS["Origin"] = base
                                self.PLAY_HEADERS["Referer"] = base + "/"
                                self.proxy_config["referer"] = base + "/"
                                print(f"[key] 已更新 SIGN_KEY（来自 {ju}）：{picked[:12]}...")
                                return True
                        except Exception:
                            continue
                except Exception:
                    continue
            print("[key] 自动抓 key 失败，沿用当前/兜底 key")
            return False

    # ========== 签名 ==========
    def _sign(self, method, api, search_or_data=""):
        ts = str(int(time.time() * 1000))
        n = secrets.token_hex(16)
        msg = f"{method.upper()}\n{api}{search_or_data}\n{ts}\n{n}"
        sig = hmac.new(self.SIGN_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()
        return {"x-ai-movie-timestamp": ts, "x-ai-movie-nonce": n, "x-ai-movie-signature": sig}

    def _get_json(self, path, params=None, tag=""):
        query_string = ""
        if params:
            query_string = "?" + "&".join(f"{k}={v}" for k, v in params.items())
        url = self.host + path + query_string
        headers = self._sign("GET", path, query_string)
        try:
            r = requests.get(url, headers=headers, timeout=15)
        except Exception as e:
            print(f"[{tag}] GET {path} -> EXC {e}")
            return None
        # 403/401 -> 刷新 key 重试一次
        if r.status_code in (401, 403):
            print(f"[{tag}] {r.status_code} 疑似 key 失效，刷新后重试…")
            if self._refresh_key(force=True):
                headers = self._sign("GET", path, query_string)
                try:
                    r = requests.get(url, headers=headers, timeout=15)
                except Exception as e:
                    print(f"[{tag}] 重试 EXC {e}")
                    return None
        if r.status_code != 200:
            print(f"[{tag}] GET {path} -> {r.status_code}: {r.text[:150]}")
            return None
        try:
            return r.json()
        except Exception:
            print(f"[{tag}] GET {path} -> 非 JSON")
            return None

    def _post_json(self, path, query_string, body_dict, tag=""):
        body_str = json.dumps(body_dict, ensure_ascii=False, separators=(",", ":"))
        url = self.host + path + query_string
        headers = self._sign("POST", path, query_string)
        headers["Content-Type"] = "application/json"
        try:
            r = requests.post(url, headers=headers, data=body_str.encode("utf-8"), timeout=15)
        except Exception as e:
            print(f"[{tag}] POST {path} -> EXC {e}")
            return None
        if r.status_code in (401, 403):
            if self._refresh_key(force=True):
                headers = self._sign("POST", path, query_string)
                headers["Content-Type"] = "application/json"
                try:
                    r = requests.post(url, headers=headers,
                                      data=body_str.encode("utf-8"), timeout=15)
                except Exception as e:
                    print(f"[{tag}] 重试 EXC {e}")
                    return None
        if r.status_code not in (200, 201):
            print(f"[{tag}] POST {path} -> {r.status_code}: {r.text[:150]}")
            return None
        try:
            return r.json()
        except Exception:
            return None

    # ========== 筛选 ==========
    @staticmethod
    def _sort_options():
        return [{"n": "热度", "v": "trending"}, {"n": "最近更新", "v": "new"},
                {"n": "评分", "v": "score"}, {"n": "上映时间", "v": "time"}]

    @staticmethod
    def _window_options():
        return [{"n": "日榜", "v": "day"}, {"n": "周榜", "v": "week"},
                {"n": "月榜", "v": "month"}, {"n": "全部", "v": "all"}]

    def _build_filter_objects(self, tid):
        return [{"key": "sort", "name": "排序", "value": self._sort_options()},
                {"key": "window", "name": "榜单", "value": self._window_options()}]

    def _build_filters_dict(self, tid):
        return {"sort": self._sort_options(), "window": self._window_options()}

    # ========== 首页 ==========
    def homeContent(self, filter=False):
        try: _jc_start(self, list(HOSTS))
        except Exception: pass
        classes = [
            {"type_id": "movie", "type_name": "电影"},
            {"type_id": "series", "type_name": "电视剧"},
            {"type_id": "anime", "type_name": "动漫"},
            {"type_id": "variety", "type_name": "综艺"},
            {"type_id": "short", "type_name": "短剧"},
        ]
        filters = {c["type_id"]: self._build_filter_objects(c["type_id"]) for c in classes}
        return {"class": [{"type_id": "jc", "type_name": "🔧检测"}] + classes, "filters": filters}

    def homeVideoContent(self):
        data = self._get_json("/v1/feed/home", {"scope": "public", "mode": "preview",
                              "sections": 3, "cards": 10}, tag="homeVideoContent")
        if not data:
            return {"list": []}
        videos = []
        for sec in data.get("sections", []):
            for card in sec.get("cards", []):
                videos.append(self._card_to_vod(card))
        return {"list": videos[:50]}

    # ========== 分类 ==========
    def categoryContent(self, tid="movie", pg="1", filter=False, extend=None):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        kind = self.KIND_MAP.get(str(tid), "movie")
        try:
            pg_num = int(pg or 1)
        except Exception:
            pg_num = 1
        ext = self._safe_dict(extend)
        sort = str(ext.get("sort") or "trending")
        window = str(ext.get("window") or "day")
        data = self._get_json("/v1/browse/catalog", {"sort": sort, "window": window,
                              "page": pg_num, "limit": 20, "kind": kind}, tag="categoryContent")
        if not data:
            return {"list": [], "page": pg_num, "pagecount": 1, "limit": 20,
                    "total": 0, "filters": self._build_filters_dict(tid)}
        videos = [self._card_to_vod(c) for c in data.get("cards", [])]
        pagination = data.get("pagination") or {}
        has_more = pagination.get("has_more", False)
        pagecount = min(pg_num + 1, 999) if has_more else pg_num
        return {"list": videos, "page": pg_num, "pagecount": pagecount,
                "limit": 20, "total": pagecount * 20,
                "filters": self._build_filters_dict(tid)}

    # ========== 搜索 ==========
    def searchContent(self, key="", quick=False, pg="1"):
        if not key:
            return {"list": []}
        thread_body = {"title": key, "metadata": {
            "search_fields": "all", "search_scope_label": "综合", "search_mode": "fast",
            "source": "movie_composer_route", "submission_id": str(uuid.uuid4())}}
        thread = self._post_json("/v1/threads", "", thread_body, tag="searchContent/thread")
        thread_id = (thread or {}).get("id", "")
        if not thread_id:
            return {"list": []}
        time.sleep(1.2)
        try:
            pg_num = int(pg or 1)
        except Exception:
            pg_num = 1
        data = self._get_json("/v1/browse/catalog", {"page": pg_num, "limit": 20,
                              "query_mode": "fast_v3", "thread_id": thread_id,
                              "search_fields": "all", "q": quote(key)}, tag="searchContent/query")
        if not data:
            return {"list": []}
        raw = data.get("cards") or data.get("results") or data.get("items") or []
        return {"list": [self._card_to_vod(c) for c in raw], "page": pg_num}

    # ========== 详情 ==========
    def detailContent(self, ids=None):
        _f = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_f).startswith("jc"):
            return {"list": [{"vod_id": str(_f), "vod_name": "检测", "vod_pic": "", "vod_content": "\n".join(_jc_texts()), "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        ids = self._safe_list(ids)
        if not ids:
            return {"list": []}
        vod_id = str(ids[0])
        data = self._get_json(f"/v1/catalog/{vod_id}", tag="detailContent")
        if not data:
            return {"list": []}
        episodes = data.get("episodes") or []
        if not episodes:
            return {"list": []}
        first_token = episodes[0].get("token", "")
        lines = []
        if first_token:
            resolve_data = self._get_json(f"/v1/playback/resolve/{first_token}",
                                          tag="detailContent/resolve")
            if resolve_data:
                lines = resolve_data.get("line_options") or []
        filtered = []
        for opt in lines:
            kind = opt.get("url_kind") or ""
            label = opt.get("label") or opt.get("provider_name") or ""
            pid = opt.get("provider_id") or ""
            if kind == "resolve_ticket":
                # 官方/专享线已改登录后播放(401), 游客取不到地址, 直接剔除
                continue
            if kind == "m3u8" or opt.get("url", "").startswith("http"):
                if pid in self.PLAIN_WHITELIST_IDS or label in self.PLAIN_WHITELIST_NAMES:
                    filtered.append(opt)
        lines = filtered
        def _priority(opt):
            label = opt.get("label") or opt.get("provider_name") or ""
            is_4k = "4K" in label or "4k" in label
            is_official = opt.get("url_kind") == "resolve_ticket"
            weight = -(opt.get("preference_weight") or 0)
            return (0, weight) if is_4k else ((1, weight) if is_official else (2, weight))
        lines.sort(key=_priority)
        play_from_list, play_url_list = [], []
        for opt in lines:
            line_id = opt.get("playback_source_id") or opt.get("id") or ""
            if not line_id:
                continue
            name = opt.get("label") or opt.get("provider_name") or line_id
            play_from_list.append(name)
            ep_strs = []
            for ep in episodes:
                ep_num = ep.get("number", 0)
                ep_title = ep.get("title") or f"第{ep_num}集"
                ep_key = ep.get("token") or str(ep_num)
                ep_strs.append(f"{ep_title}${vod_id}|{line_id}|{ep_key}")
            play_url_list.append("#".join(ep_strs))
        # 只剩官方线的片没有可播线路, 如实留空, 不造默认线路
        return {"list": [{
            "vod_id": vod_id,
            "vod_name": data.get("title") or "",
            "vod_pic": data.get("poster_url") or "",
            "vod_content": data.get("description") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_actor": "、".join(data.get("actors") or []),
            "vod_director": "、".join(data.get("directors") or []),
            "vod_play_from": "$$$".join(play_from_list),
            "vod_play_url": "$$$".join(play_url_list),
        }]}

    # ========== 播放 ==========
    def playerContent(self, flag="", id="", vipFlags=None):
        if str(id or "").startswith("jc"):
            return {"parse": 0, "url": "", "msg": "这是检测结果，不是播放地址"}
        id = str(id or "")
        if id.startswith("http") and (".m3u8" in id or ".mp4" in id):
            return {"parse": 0, "url": id, "header": self.PLAY_HEADERS}
        parts = id.split("|")
        if len(parts) != 3:
            return {"parse": 1, "url": "", "msg": "id 格式错误"}
        vod_id, line_id, ep_num = parts
        detail = self._get_json(f"/v1/catalog/{vod_id}", tag="playerContent/detail")
        if not detail:
            return {"parse": 1, "url": "", "msg": "详情加载失败"}
        target_token = None
        for ep in detail.get("episodes") or []:
            if str(ep.get("token") or "") == str(ep_num) or (
                    ep.get("number") is not None and str(ep.get("number")) == str(ep_num)):
                target_token = ep.get("token")
                break
        if not target_token:
            return {"parse": 1, "url": "", "msg": "找不到这一集"}
        resolve = self._get_json(f"/v1/playback/resolve/{target_token}", tag="playerContent/resolve")
        if not resolve:
            return {"parse": 1, "url": "", "msg": "resolve 失败"}
        lines = resolve.get("line_options") or []
        target_line = None
        for opt in lines:
            oid = opt.get("playback_source_id") or opt.get("id") or ""
            if oid == line_id:
                target_line = opt
                break
        if not target_line:
            for opt in lines:
                name = opt.get("label") or opt.get("provider_name") or ""
                if name == line_id:
                    target_line = opt
                    break
        if not target_line:
            return {"parse": 1, "url": "", "msg": f"线路 {line_id} 不存在"}
        url = target_line.get("url") or ""
        kind = target_line.get("url_kind") or ""
        label = target_line.get("label") or ""
        if kind == "resolve_ticket" or url.startswith("resolve://"):
            ticket = url.replace("resolve://", "")
            line_data = self._post_json("/v1/playback/resolve-line", "?view=compact",
                                        {"ticket": ticket}, tag=f"line/{label}")
            play_url = ((line_data or {}).get("line") or {}).get("url", "")
            if play_url:
                return {"parse": 0, "url": play_url, "header": self.PLAY_HEADERS}
            return {"parse": 1, "url": "", "msg": f"「{label}」解析失败"}
        if kind == "m3u8" or (url.startswith("http") and ".m3u8" in url):
            if self.ENABLE_HLS_CLEAN:
                port = HLSProxyServer.start(self.proxy_config)
                if port > 0:
                    proxy_url = f"http://127.0.0.1:{port}/?url={quote(url, safe='')}"
                    return {"parse": 0, "url": proxy_url, "header": self.PLAY_HEADERS}
            return {"parse": 0, "url": url, "header": self.PLAY_HEADERS}
        return {"parse": 1, "url": "", "msg": "线路类型不支持"}

    # ========== 辅助 ==========
    def _card_to_vod(self, card):
        return {"vod_id": str(card.get("id") or ""), "vod_name": card.get("title") or "",
                "vod_pic": card.get("poster_url") or "",
                "vod_remarks": card.get("remarks") or ""}

    @staticmethod
    def _safe_list(v):
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, (str, int)):
            return [str(v)]
        return []

    @staticmethod
    def _safe_dict(v):
        if v is None:
            return {}
        if isinstance(v, dict):
            return v
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return {}
            try:
                d = json.loads(s)
                return d if isinstance(d, dict) else {}
            except Exception:
                return {}
        return {}


# ==================== 测试入口 ====================
if __name__ == "__main__":
    spider = Spider()
    spider.init()
    print("当前 host:", spider.host)
    print("当前 KEY:", spider.SIGN_KEY[:16], "...")
    try:
        home = spider.homeVideoContent().get("list", [])
        print("0. homeVideoContent:", len(home))
        hc = spider.homeContent(True)
        print("1. filters dict:", isinstance(hc.get("filters"), dict))
        if home:
            vid = home[0]["vod_id"]
            res = spider.detailContent([vid])
            lst = res.get("list", [])
            print("2. detailContent:", len(lst), "条")
            if lst:
                lines = (lst[0].get("vod_play_from") or "").split("$$$")
                print("   线路数:", len(lines))
                for i, name in enumerate(lines):
                    print(f"     [{i}] {name}")
                groups = (lst[0].get("vod_play_url") or "").split("$$$")
                print("\n3. 测试前 2 条线路播放")
                for i in range(min(2, len(lines))):
                    if i >= len(groups) or not groups[i]:
                        continue
                    ep_id = groups[i].split("#")[0].split("$")[1]
                    play_res = spider.playerContent("", ep_id)
                    is_proxy = str(play_res.get("url", "")).startswith("http://127.0.0.1")
                    print(f"   [{lines[i]}] parse={play_res.get('parse')} "
                          f"proxy={is_proxy} url={str(play_res.get('url'))[:70]}")
    finally:
        spider.destroy()
