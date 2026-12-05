# 剧下饭 v1.1 · 2026-11-15（诊断改放简介）
# -*- coding: utf-8 -*-
"""
剧下饭 —— 曼影视自研单站 py 源（纯标准库，零第三方依赖）

协议：站方接口 + 签名型。请求参数按 key 排序拼串后整体做 AES-256-ECB
加密生成 datasign（签名实现为手写 AES，纯标准库，不依赖 pycryptodome）。
域名共 8 个，每次请求按「当前域名 → 全表」逐个轮换试，以响应含
"code" 字段判成败，单域名抽风对业务无感。
服务端不下发的隐藏直播分类（22023）手动补进分类栏。
分步诊断记在详情页「简介」的末尾，盒子上点开简介即可看卡在哪一步。
"""
import json
import socket
import threading
import time
from base64 import b64encode
from urllib.parse import quote_plus, unquote
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object

# ==================== CONFIG ====================
# 域名表：请求级轮换，每次请求按 当前域名 → 本表顺序 逐个试
BASE_URLS = [
    "http://manian.juxiafan.com",
    "http://195.225.24.128:6213",
    "http://jugaoqing.com",
    "http://jumianfei.com",
    "http://juyongjiu.com",
    "http://kuailezhuiju2.com",
    "http://zhuiju666.com",
    "http://194.147.100.155:7744",
]
AES_KEY = b"kZ6fT8oF6oM8eX6lF7eH2rJ3pW7gW0kC"   # datasign 签名密钥（站方协议既定）
UA = "okhttp/4.12.0"
LIVE_TYPE_ID = 22023      # 隐藏直播分类（服务端不下发，手动补进分类栏）
HTTP_TIMEOUT = 12
# ================== CONFIG 结束 ==================

# ======================= 手写 AES-256-ECB（纯标准库） =======================

def _build_sbox():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) ^ (0x1B if p & 0x80 else 0)) & 0xFF
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q ^= 0x09 if (q & 0x80) else 0
        q &= 0xFF
        xformed = q ^ ((q << 1) | (q >> 7)) & 0xFF
        xformed = (xformed ^ ((q << 2) | (q >> 6))) & 0xFF
        xformed = (xformed ^ ((q << 3) | (q >> 5))) & 0xFF
        xformed = (xformed ^ ((q << 4) | (q >> 4))) & 0xFF
        sbox[p] = xformed ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox

_SBOX = _build_sbox()
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]

def _xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF

_COL2 = [_xtime(i) for i in range(256)]
_COL3 = [_xtime(i) ^ i for i in range(256)]

def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        temp = list(w[i - 1])
        if i % nk == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - nk][j] ^ temp[j] for j in range(4)])
    return w, nr

def _encrypt_block(block, w, nr):
    def _rk(r):
        return [x for word in w[r * 4:(r * 4) + 4] for x in word]
    s = list(block)
    rk0 = _rk(0)
    for j in range(16):
        s[j] ^= rk0[j]
    for r in range(1, nr):
        s = [_SBOX[b] for b in s]
        s = [s[0], s[5], s[10], s[15],
             s[4], s[9], s[14], s[3],
             s[8], s[13], s[2], s[7],
             s[12], s[1], s[6], s[11]]
        t = [0] * 16
        for c in range(4):
            i = c * 4
            a0, a1, a2, a3 = s[i], s[i + 1], s[i + 2], s[i + 3]
            t[i] = _COL2[a0] ^ _COL3[a1] ^ a2 ^ a3
            t[i + 1] = a0 ^ _COL2[a1] ^ _COL3[a2] ^ a3
            t[i + 2] = a0 ^ a1 ^ _COL2[a2] ^ _COL3[a3]
            t[i + 3] = _COL3[a0] ^ a1 ^ a2 ^ _COL2[a3]
        s = t
        rk = _rk(r)
        s = [s[j] ^ rk[j] for j in range(16)]
    s = [_SBOX[b] for b in s]
    s = [s[0], s[5], s[10], s[15],
         s[4], s[9], s[14], s[3],
         s[8], s[13], s[2], s[7],
         s[12], s[1], s[6], s[11]]
    rk = _rk(nr)
    s = [s[j] ^ rk[j] for j in range(16)]
    return bytes(s)

def _datasign(plaintext):
    """PKCS7 填充 + 手写 AES-256-ECB 加密 -> base64，即站方 datasign。
    与站方约定的输出一致，纯标准库实现，任何盒子环境结果相同。"""
    data = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    pad = 16 - len(data) % 16
    data = data + bytes([pad]) * pad
    w, nr = _expand_key(AES_KEY)
    out = bytearray()
    for i in range(0, len(data), 16):
        out += _encrypt_block(bytes(data[i:i + 16]), w, nr)
    return b64encode(bytes(out)).decode()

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
    """剧下饭单站源：各方法返回 dict，searchContent 三参数（webhomeTV 规范）。"""

    def __init__(self, *args, **kwargs):
        self._host = BASE_URLS[0]
        self.diag = []
        self.last_error = ""
        self._last_host = ""
        self._tried = 0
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
        return {"list": [{"vod_id": str(vod_id), "vod_name": "剧下饭诊断（点开看卡在哪一步）",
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
                except Exception:
                    pass

    def getName(self):
        return "剧下饭"

    @staticmethod
    def _fix_host(host):
        if host is None or (isinstance(host, str) and host.strip() == ""):
            host = BASE_URLS[0]
        return str(host).rstrip("/")

    # ---------- HTTP / 签名 ----------
    def _http(self, method, url, body=None, content_type=None, timeout=HTTP_TIMEOUT):
        headers = {"User-Agent": UA}
        data = None
        if body is not None:
            data = body.encode("utf-8") if isinstance(body, str) else body
            headers["Content-Length"] = str(len(data))
        if content_type:
            headers["Content-Type"] = content_type
        req = Request(url, data=data, headers=headers, method=method)
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")

    def _post(self, path, body=None, content_type=None):
        """请求级域名轮换：当前域名优先，其后逐个试完全表，
        响应含 "code" 字段才算成功；全失败返回最后一次响应。"""
        urls = []
        h = self._fix_host(self._host)
        if h not in urls:
            urls.append(h)
        for b in BASE_URLS:
            if b not in urls:
                urls.append(b)
        last = "{}"
        self._tried = 0
        for u in urls:
            self._tried += 1
            try:
                last = self._http("POST", u + path, body, content_type)
                if '"code"' in last:
                    self._last_host = u
                    if u != h:
                        self._host = u      # 记住可用域名，后续请求少绕路
                    return last
            except Exception:
                continue
        self._last_host = ""
        return last

    def _get(self, url, timeout=HTTP_TIMEOUT):
        try:
            return self._http("GET", url, timeout=timeout)
        except Exception:
            return "{}"

    def _post_form(self, path, params):
        params = dict(params)
        params["timestamp"] = str(int(time.time()))
        items = sorted(params.items())
        concat = "&".join(k + "=" + quote_plus(str(v)) for k, v in items)
        form = "&".join(k + "=" + quote_plus(str(v)) for k, v in items)
        form += "&datasign=" + quote_plus(_datasign(concat))
        return self._post(path, form, "application/x-www-form-urlencoded")

    def _post_json(self, path, params):
        params = dict(params)
        params["timestamp"] = str(int(time.time()))
        items = sorted(params.items())
        concat = "&".join(k + "=" + str(v) for k, v in items)
        obj = dict(items)
        obj["datasign"] = _datasign(concat)
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        return self._post(path, body, "application/json;charset=UTF-8")

    # ---------- 列表拼装 ----------
    @staticmethod
    def _build_list(resp, page=1, id_desc=False):
        try:
            data = json.loads(resp).get("data") or {}
        except Exception:
            data = {}
        lst = []
        for v in data.get("list") or []:
            if not v.get("id"):
                continue
            lst.append({
                "vod_id": str(v.get("id")),
                "vod_name": v.get("name") or "",
                "vod_pic": v.get("videoPic") or "",
                "vod_remarks": v.get("remarks") or "",
            })
        # 本地按 id 降序：搜索时 id 大 = 收录晚 = 越新，最新的排在头部
        if id_desc and lst:
            try:
                lst.sort(key=lambda v: int(v.get("vod_id") or 0), reverse=True)
            except Exception:
                pass
        try:
            pg = int(page) or 1
        except (ValueError, TypeError):
            pg = 1
        try:
            pagecount = int(data.get("totalPage") or 1)
        except (ValueError, TypeError):
            pagecount = 1
        if pagecount < pg:
            pagecount = pg
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": data.get("limit") or 20,
            "total": data.get("totalCount") or 0,
            "list": lst,
        }

    # ---------- 首页 / 分类 ----------
    def homeContent(self, filter=False):
        try: _jc_start(self)
        except Exception: pass
        resp = self._post("/api/v1/video/classifies", None, None)
        try:
            data = json.loads(resp).get("data") or []
        except Exception:
            data = []
        cls = [{"type_id": str(c.get("id")), "type_name": c.get("name") or ""}
               for c in data if c.get("id") and c.get("name")]
        # 按 type_id 升序，与 App 首页顺序一致
        cls.sort(key=lambda x: int(x["type_id"]) if str(x["type_id"]).isdigit() else 10 ** 9)
        # 服务端不下发隐藏直播分类，手动追加到分类栏末尾
        if str(LIVE_TYPE_ID) not in [str(c.get("type_id")) for c in cls]:
            cls.append({"type_id": str(LIVE_TYPE_ID), "type_name": "直播"})
        if cls and self._last_host:
            self._diag_log("分类", True, "%d个（域名 %s，试了%d个）" % (len(cls), self._last_host, self._tried))
        else:
            self._diag_log("分类", False, "8个域名全试完无有效响应")
        # 只返回纯分类列表，各分类以分类页展示，不塞推荐卡
        return {"class": [{"type_id": "jc", "type_name": "🔧检测"}] + cls, "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg="1", filter=None, extend=None):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        try:
            type_id = int(tid)
        except Exception:
            type_id = 0
        # ---- 直播分类：服务端不下发，走 liveVideo 接口返回直播分组 ----
        if type_id == LIVE_TYPE_ID:
            lst = []
            try:
                r = self._get(self._fix_host(self._host) + "/api/v1/video/liveVideo")
                data = (json.loads(r).get("data") or {})
                for v in data.get("list") or []:
                    if not v.get("id"):
                        continue
                    lst.append({
                        "vod_id": str(v.get("id")),
                        "vod_name": v.get("name") or "",
                        "vod_pic": v.get("videoPic") or "",
                        "vod_remarks": v.get("remarks") or ("直播" if v.get("typeId") else ""),
                    })
            except Exception as e:
                self._diag_log("直播列表", False, e)
            self._diag_log("直播列表", bool(lst), "%d个" % len(lst))
            return {"page": 1, "pagecount": 1, "limit": len(lst), "total": len(lst), "list": lst}
        # 默认走 /video/index（保留服务端原始顺序）。
        # 注意：服务端忽略 page 参数，必须用 pageNum 才能真正翻页。
        resp = self._post_json("/api/v1/video/index", {"pageNum": page, "typeId": type_id})
        res = self._build_list(resp, page, False)
        note = ""
        # 服务端把部分分类降级为只返回少量条目时，
        # 改用 /video/search 空关键词 + typeId 兜底，拿完整列表（最新在前）。
        if len(res.get("list") or []) < 10:
            resp2 = self._post_json("/api/v1/video/search", {"keyword": "", "typeId": type_id, "pageNum": page})
            res = self._build_list(resp2, page, True)
            note = "（index 条目少，已走 search 兜底）"
        n = len(res.get("list") or [])
        self._diag_log("列表", n > 0, "分类%s 第%d页 %d条%s" % (tid, page, n, note))
        return res

    # ---------- 详情 ----------
    def _fetch_detail(self, vid):
        resp = self._post_form("/api/v1/video/videoDetails", {"id": str(vid)})
        try:
            return json.loads(resp).get("data") or {}
        except Exception:
            return {}

    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "剧下饭检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        if not ids:
            return {"list": []}
        vid = ids[0]
        data = self._fetch_detail(vid)
        if not data:
            self._diag_log("详情", False, "id=%s 服务端无数据返回" % vid)
            return self._diag_vod(vid)
        sources = data.get("playerSource") or []
        from_names, from_urllists = [], []
        seen = {}
        for src in sources:
            eps = src.get("episodes") or []
            if not eps:
                continue
            name = src.get("sourceName") or "剧下饭"
            if name in seen:          # 同名线路加序号区分
                seen[name] += 1
                name = name + str(seen[name])
            else:
                seen[name] = 1
            segs = []
            for i, ep in enumerate(eps, 1):
                ep_name = (ep.get("episodeName") or "") or ("第" + str(i) + "集")
                ep_name = ep_name.replace("$", "_").replace("#", "_")
                segs.append(ep_name + "$" + str(vid) + "_" + str(i))
            from_names.append(name)
            from_urllists.append("#".join(segs))
        if not from_urllists:
            self._diag_log("详情", False, "id=%s 有数据但无可用线路" % vid)
            return self._diag_vod(vid)
        self._diag_log("详情", True, "线路%d个" % len(from_names))
        # v1.1: 诊断改放简介末尾, 不再单开线路(防自动换线误入/撑大选集)
        diag_lines = list(self.diag) or ["暂无诊断记录"]
        content_with_diag = ((data.get("content") or "") + "\n\n【诊断】" + "；".join(diag_lines)).strip()
        return {"list": [{
            "vod_id": str(data.get("id") or vid),
            "vod_name": data.get("name") or "",
            "vod_pic": data.get("videoPic") or "",
            "vod_actor": data.get("actor") or "",
            "vod_director": data.get("director") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_content": content_with_diag,
            "vod_year": data.get("year") or "",
            "vod_area": data.get("area") or "",
            "vod_play_from": "$$$".join(from_names),
            "vod_play_url": "$$$".join(from_urllists),
        }]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def searchContentPage(self, key, quick, pg="1"):
        try:
            return self._search(key, pg)
        except Exception as e:
            self._diag_log("搜索", False, e)
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0, "list": []}

    def _search(self, key, pg="1"):
        key = (key or "").strip().strip('"').strip("'")
        if not key:
            return {"page": 1, "pagecount": 0, "limit": 20, "total": 0, "list": []}
        # 兼容播放器传入 URL 编码关键词：服务端把 % 当通配符，
        # 编码形态会搜出大量无关结果，必须先解码回原文
        if "%" in key:
            try:
                dec = unquote(key)
                if dec and dec != key:
                    key = dec.strip()
            except Exception:
                pass
        # 兼容 \uXXXX 转义形态的关键词
        if key and "\\u" in key and all(ord(ch) < 128 for ch in key):
            try:
                dec = key.encode("ascii").decode("unicode_escape")
                if dec and dec != key:
                    key = dec
            except Exception:
                pass
        try:
            page = int(pg or 1)
        except (ValueError, TypeError):
            page = 1
        if page < 1:
            page = 1
        resp = self._post_json("/api/v1/video/search", {"keyword": key, "pageNum": page})
        res = self._build_list(resp, page, True)
        self._diag_log("搜索", True, "「%s」%d条" % (key, len(res.get("list") or [])))
        return res

    # ---------- 播放 ----------
    def _analysis_url(self, source_code, pc):
        """服务端 /api/v1/player/analysisUrl 把加密 playerCode 解析成真实播放地址。
        直播（zhibo/difang/huya）与点播加密码（co_xxx）均由此返回秒播地址。
        成功返回 URL 字符串，失败返回空串。"""
        if not source_code or not pc:
            return ""
        try:
            r = self._post_form("/api/v1/player/analysisUrl", {"from": source_code, "code": pc})
            u = (json.loads(r).get("data") or "")
            if str(u).startswith("http"):
                return str(u)
        except Exception:
            pass
        return ""

    def playerContent(self, flag, id, vipFlags=""):
        pid = str(id or "")
        if pid.startswith("jc"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是检测结果，不是播放地址"}
        if pid.startswith("diag"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是诊断记录，不是播放地址"}
        try:
            vid, ep = pid.rsplit("_", 1)
            ep = int(ep)
        except Exception:
            return {"parse": 0, "url": pid, "header": {"User-Agent": UA}}
        data = self._fetch_detail(vid)
        sources = data.get("playerSource") or []
        flag_s = str(flag or "").strip()
        # 优先用户当前选中的线路，其余线路作为备选
        ordered = [src for src in sources if str(src.get("sourceName") or "").strip() == flag_s]
        for src in sources:
            if src not in ordered:
                ordered.append(src)
        for src in ordered:
            eps = src.get("episodes") or []
            if not eps or ep > len(eps):
                continue
            pc = (eps[ep - 1] or {}).get("playerCode") or ""
            parse_url = src.get("parseUrl") or ""
            source_code = src.get("sourceCode") or ""
            if parse_url and pc:
                j = self._get(parse_url + pc)
                try:
                    u = json.loads(j).get("url") or ""
                except Exception:
                    u = ""
                if u:
                    self._diag_log("播放", True, "线路解析 parseUrl（%s）" % (src.get("sourceName") or ""))
                    return {"parse": 0, "url": u, "header": {"User-Agent": UA}}
            # 直播/加密码：优先走服务端 analysisUrl 秒播解析
            if pc and not str(pc).startswith("http"):
                u = self._analysis_url(source_code, pc)
                if u:
                    headers = {"User-Agent": UA}
                    if source_code == "huya":
                        headers["Referer"] = "https://www.huya.com/"
                    self._diag_log("播放", True, "服务端解析 analysisUrl（%s）" % source_code)
                    return {"parse": 0, "url": u, "header": headers}
                # 解析失败：仍把 code 原样返回，交由播放器自行尝试
                self._diag_log("播放", False, "analysisUrl 无结果，原样交播放器（%s）" % source_code)
                return {"parse": 0, "url": pc, "header": {"User-Agent": UA}}
            elif pc:
                self._diag_log("播放", True, "直链直返")
                return {"parse": 0, "url": pc, "header": {"User-Agent": UA}}
        self._diag_log("播放", False, "id=%s 无可用集数/线路" % pid)
        return {"parse": 0, "url": "", "header": {"User-Agent": UA}}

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
    return json.dumps({"list": []}, ensure_ascii=False)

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
