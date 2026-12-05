# YS影视 v1.0 · 2026-11-16
# -*- coding: utf-8 -*-
"""
YS影视（www.ysmv.cc）—— 曼影视自研单站 py 源（纯标准库，零第三方依赖）

协议：飞飞CMS（FeiFeiCMS 4.2）服务端渲染站，无接口、无签名、无门槛。
全链路只带浏览器 UA（urllib 默认 UA 会被站前 Cloudflare 被动检测回 403，
无 Referer 要求）。单线站（金鹰 m3u8 后端）：详情页分集块取播放页路径，
播放页明文内嵌 cms_player JSON，url 字段即 m3u8 直链，parse=0 直回。
单域名无备用域名，extend 预留改域名后门：传完整地址、host=地址、
{"host": "..."} 或 {"domain": "..."} 均可覆盖主域。
分步诊断记在详情页「简介」的末尾，盒子上点开简介即可看卡在哪一步。
"""
import json
import re
import socket
import threading
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object

# ==================== CONFIG ====================
DEFAULT_HOST = "https://www.ysmv.cc"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
# 频道写定：type_id 用频道路径段
CHANNELS = [
    ("dianying", "电影"),
    ("dianshi", "电视剧"),
    ("dongman", "动漫"),
    ("zongyi", "综艺"),
]
LINE_NAME = "金鹰"          # 取自 cms_player.name=jinyingm3u8
HTTP_TIMEOUT = 15
# ================== CONFIG 结束 ==================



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
        hosts = [getattr(sp, "_host", "") or DEFAULT_HOST]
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
    """YS影视单站源：各方法返回 dict，searchContent 三参数（webhomeTV 规范）。"""

    def __init__(self, *args, **kwargs):
        self._host = DEFAULT_HOST
        self.diag = []
        self.last_error = ""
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
        return {"list": [{"vod_id": str(vod_id), "vod_name": "YS影视诊断（点开看卡在哪一步）",
                          "vod_pic": "", "vod_remarks": "诊断",
                          "vod_content": " / ".join(lines),
                          "vod_play_from": "诊断", "vod_play_url": episodes}]}

    # ---------- 基础 ----------
    def init(self, extend=None):
        """extend 改域名后门：完整地址 / host=地址 / {"host":..} / {"domain":..}。"""
        if not extend:
            return
        s = str(extend).strip()
        try:
            if s.startswith("http"):
                self._host = self._fix_host(s)
            elif s.startswith("host="):
                self._host = self._fix_host(s[5:])
            elif s.startswith("{"):
                obj = json.loads(s)
                h = obj.get("host") or obj.get("domain")
                if h:
                    self._host = self._fix_host(h)
        except Exception:
            pass

    def getName(self):
        return "YS影视"

    @staticmethod
    def _fix_host(host):
        if host is None or (isinstance(host, str) and host.strip() == ""):
            host = DEFAULT_HOST
        h = str(host).strip().rstrip("/")
        if not h.startswith("http"):
            h = "https://" + h
        return h

    def _abs(self, url):
        u = str(url or "").strip()
        if not u:
            return ""
        if u.startswith("http://") or u.startswith("https://"):
            return u
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self._host + u
        return self._host + "/" + u

    # ---------- HTTP ----------
    def _get(self, url, timeout=HTTP_TIMEOUT):
        """带浏览器 UA 取页（本站唯一门槛就是 UA）；失败返回空串。"""
        try:
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            return ""

    # ---------- HTML 解析工具 ----------
    @staticmethod
    def _strip_tags(html):
        t = re.sub(r"<[^>]+>", " ", str(html or ""))
        t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", t).strip()

    def _parse_cards(self, html):
        """列表/搜索/首页共用卡片解析：stui-vodlist__item 块。
        取 id、海报（data-original）、角标（pic-text）、片名，去重保序。"""
        lst, seen = [], set()
        for chunk in re.split(r'<li class="stui-vodlist__item">', html or "")[1:]:
            m = re.search(r'href="/video/(\d+)\.html"', chunk)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            pm = re.search(r'data-original="([^"]+)"', chunk)
            pic = self._abs(pm.group(1)) if pm else ""
            rm = re.search(r'<span class="pic-text[^"]*">(.*?)</span>', chunk, re.S)
            remarks = self._strip_tags(rm.group(1)) if rm else ""
            nm = re.search(r'stui-vodlist__title">\s*<a[^>]*>(.*?)</a>', chunk, re.S)
            name = self._strip_tags(nm.group(1)) if nm else ""
            if not name:
                tm = re.search(r'href="/video/%s\.html" title="([^"]+?)(?:\s*-\s*YS影视在线观看|在线观看[^"]*)"' % vid, chunk)
                name = tm.group(1).strip() if tm else ""
            lst.append({"vod_id": vid, "vod_name": name, "vod_pic": pic, "vod_remarks": remarks})
        return lst

    @staticmethod
    def _pagecount(html, channel, cur):
        try:
            nums = [int(x) for x in re.findall(r'/%s/p(\d+)\.html' % re.escape(channel), html or "")]
            return max(nums) if nums else cur
        except Exception:
            return cur

    # ---------- 首页 / 分类 ----------
    def homeContent(self, filter=False):
        try: _jc_start(self)
        except Exception: pass
        cls = [{"type_id": c, "type_name": n} for c, n in CHANNELS]
        html = self._get(self._host + "/")
        lst = self._parse_cards(html) if html else []
        self._diag_log("首页", bool(html), "推荐%d条" % len(lst) if html else "首页取不到（网络或域名问题）")
        return {"class": [{"type_id": "jc", "type_name": "🔧检测"}] + cls, "filters": {}, "list": lst}

    def homeVideoContent(self):
        html = self._get(self._host + "/")
        return {"list": self._parse_cards(html) if html else []}

    def categoryContent(self, tid, pg="1", filter=None, extend=None):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        channel = str(tid or "").strip()
        if channel not in [c for c, _ in CHANNELS]:
            channel = "dianying"
        url = "%s/%s/p%d.html" % (self._host, channel, page)
        html = self._get(url)
        if not html:
            self._diag_log("列表", False, "分类%s 第%d页取不到（超页或网络问题）" % (channel, page))
            return {"page": page, "pagecount": page, "limit": 30, "total": 0, "list": []}
        lst = self._parse_cards(html)
        pc = self._pagecount(html, channel, page)
        self._diag_log("列表", bool(lst), "分类%s 第%d页 %d条（共%d页）" % (channel, page, len(lst), pc))
        return {"page": page, "pagecount": pc, "limit": 30,
                "total": (pc - 1) * 30 + len(lst) if pc > page else len(lst), "list": lst}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "YS影视检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        if not ids:
            return {"list": []}
        vid = str(ids[0])
        self.diag = []
        url = "%s/video/%s.html" % (self._host, vid)
        html = self._get(url)
        if not html:
            self._diag_log("详情", False, "id=%s 详情页取不到" % vid)
            return self._diag_vod(vid)
        # 片名 / 海报（详情页第一张 /Pics 海报即本片）
        nm = re.search(r'<h1 class="title">(.*?)</h1>', html, re.S)
        name = self._strip_tags(nm.group(1)) if nm else ""
        pm = re.search(r'data-original="(/Pics/[^"]+)"', html)
        pic = self._abs(pm.group(1)) if pm else ""
        # 元信息（详情块内带标签字段）
        block_m = re.search(r'stui-content__detail">(.*?)</div>\s*<div class="stui-content__ad', html, re.S)
        block = block_m.group(1) if block_m else html[:8000]

        def _field(label):
            m = re.search(label + r'：</span>(.*?)(?:<span class="split-line"|<p class="data"|</p>)', block, re.S)
            return self._strip_tags(m.group(1)) if m else ""

        area = _field("地区")
        year = _field("年份")
        actor = _field("主演")
        director = _field("导演")
        tm = re.search(r'类型：</span>\s*<a[^>]*>(.*?)</a>', block, re.S)
        vod_class = self._strip_tags(tm.group(1)) if tm else ""
        # 简介：优先详细剧情块，回退详情块内的截断简介
        cm = re.search(r'stui-content__desc">(.*?)</div>', html, re.S)
        content = self._strip_tags(cm.group(1)) if cm else ""
        if not content:
            dm = re.search(r'简介：</span>(.*?)<a href="#desc">', block, re.S)
            content = self._strip_tags(dm.group(1)) if dm else ""
        # 分集：详情页 playlist 块（整块被站方包在 HTML 注释里，原始 HTML 照取）
        from_names, from_urllists = [], []
        uls = re.findall(r'<ul class="stui-content__playlist[^"]*">(.*?)</ul>', html, re.S)
        for ui, ul in enumerate(uls):
            eps = {}
            pairs = re.findall(r'<a[^>]*href="/video/play/(\d+)-(\d+)-(\d+)\.html"[^>]*>(.*?)</a>', ul, re.S)
            for v2, sid, nid, txt in pairs:
                try:
                    n = int(nid)
                except Exception:
                    continue
                ep_name = self._strip_tags(txt) or ("第%d集" % n)
                ep_name = ep_name.replace("$", "_").replace("#", "_")
                eps[n] = (ep_name, "%s-%s-%s" % (v2, sid, nid))
            if not eps:
                continue
            segs = []
            for n in sorted(eps.keys()):      # 按集号数值升序，458 集也不乱
                ep_name, token = eps[n]
                segs.append(ep_name + "$" + token)
            from_names.append(LINE_NAME if ui == 0 else LINE_NAME + str(ui + 1))
            from_urllists.append("#".join(segs))
        if not from_urllists:
            self._diag_log("详情", False, "id=%s 有页面但无分集" % vid)
            return self._diag_vod(vid)
        total_eps = sum(u.count("#") + 1 for u in from_urllists)
        self._diag_log("详情接口", True, "id=%s 取到详情页 %dKB" % (vid, len(html) // 1024))
        self._diag_log("详情", True, "线路%d个 共%d集" % (len(from_names), total_eps))
        # 备注：用最后一集集名当更新进度（如「第458集」），电影为「正片」
        remarks = ""
        try:
            last_seg = from_urllists[0].split("#")[-1]
            remarks = last_seg.split("$")[0]
        except Exception:
            pass
        diag_lines = list(self.diag) or ["暂无诊断记录"]
        content_with_diag = ((content or "") + "\n\n【诊断】" + "；".join(diag_lines)).strip()
        return {"list": [{
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_actor": actor,
            "vod_director": director,
            "vod_remarks": remarks,
            "vod_content": content_with_diag,
            "vod_year": year,
            "vod_area": area,
            "vod_class": vod_class,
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
            return {"page": 1, "pagecount": 0, "limit": 30, "total": 0, "list": []}
        if "%" in key:
            try:
                dec = unquote(key)
                if dec and dec != key:
                    key = dec.strip()
            except Exception:
                pass
        try:
            page = int(pg or 1)
        except (ValueError, TypeError):
            page = 1
        if page != 1:
            # 站方搜索路由无分页参数，只回第一页
            return {"page": page, "pagecount": 1, "limit": 30, "total": 0, "list": []}
        url = "%s/vod-search-wd-%s.html" % (self._host, quote(key))
        html = self._get(url)
        lst = self._parse_cards(html) if html else []
        self._diag_log("搜索", bool(html), "「%s」%d条" % (key, len(lst)))
        return {"page": 1, "pagecount": 1, "limit": 30, "total": len(lst), "list": lst}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=""):
        pid = str(id or "")
        if pid.startswith("jc"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是检测结果，不是播放地址"}
        if pid.startswith("diag"):
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "这是诊断记录，不是播放地址"}
        # token 形如 {vid}-{sid}-{nid}，即播放页路径主体
        if not re.fullmatch(r"\d+-\d+-\d+", pid):
            self._diag_log("播放", False, "id 格式不对：%s" % pid)
            return {"parse": 0, "url": "", "header": {"User-Agent": UA}}
        url = "%s/video/play/%s.html" % (self._host, pid)
        html = self._get(url)
        if not html:
            self._diag_log("播放", False, "播放页取不到 %s" % pid)
            return {"parse": 0, "url": "", "header": {"User-Agent": UA}}
        m = re.search(r'var\s+cms_player\s*=\s*(\{.*?\})\s*;', html, re.S)
        if not m:
            self._diag_log("播放", False, "播放页无 cms_player（%s）" % pid)
            return {"parse": 0, "url": "", "header": {"User-Agent": UA}}
        try:
            obj = json.loads(m.group(1))
        except Exception:
            obj = {}
        raw = str(obj.get("url") or "").strip()
        jiexi = str(obj.get("jiexi") or "").strip()
        if not raw:
            self._diag_log("播放", False, "cms_player 无 url（%s）" % pid)
            return {"parse": 0, "url": "", "header": {"User-Agent": UA}}
        if jiexi:
            # 站方若启用解析口，交回解析口+原始地址走 parse=1 嗅探
            self._diag_log("播放", True, "走站方解析口（%s）" % (obj.get("name") or ""))
            return {"parse": 1, "url": jiexi + raw, "header": {"User-Agent": UA}}
        self._diag_log("播放", True, "直链 %s" % (raw.split("/")[2] if "//" in raw else ""))
        return {"parse": 0, "url": raw, "header": {"User-Agent": UA}}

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
