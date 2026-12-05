# -*- coding: utf-8 -*-
"""枫叶探针九版(收官定向): 《多喜一家人》蓝光线 from=co, url 是
co_ 开头的短令牌(21字), 不是直链——网站播放器必然有换链动作。
九版只扒两页: sid1 播放页(验自营t真身+播放页标签栏高亮的是哪条线),
sid2 播放页(全部脚本地址+页面里所有 http 链接+播放器关键词上下文),
找站方换链的接口或脚本。结果以卡片显示, 点开看简介完整行。"""
import json
import re
import ssl
import threading
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
      "Mobile/15E148 Safari/604.1")
HOSTS = ["https://zzztool.com", "https://cadkssb.com"]
TARGET = "多喜一家人"
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE
_LINES = []
_DONE = threading.Event()
_LOCK = threading.Lock()
_ST = {"host": "", "cookie": ""}


def _add(key, text):
    with _LOCK:
        _LINES.append((key, text))


def _fetch(url, ua=UA, timeout=10, limit=900000, cookie=""):
    headers = {"User-Agent": ua,
               "Referer": url.split("/")[0] + "//" + url.split("/")[2] + "/"
               if "//" in url else ""}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        data = r.read(limit)
        return r.status, r.geturl(), data.decode("utf-8", "ignore")


def _get(url, timeout=10, limit=900000):
    st, final, html = _fetch(url, timeout=timeout, limit=limit,
                             cookie=_ST["cookie"])
    if "pddf_t" in html and len(html) < 6000:
        m = re.search(r'var\s+t\s*=\s*"([0-9a-fA-F]{16,})"', html)
        if m:
            _ST["cookie"] = "pddf_t=" + m.group(1)
            st, final, html = _fetch(url, timeout=timeout, limit=limit,
                                     cookie=_ST["cookie"])
    return st, final, html


def _try(key, fn):
    try:
        fn()
    except Exception as e:
        _add(key, "%s 失败(%s: %s)" % (key, type(e).__name__, str(e)[:60]))


def _host():
    if _ST["host"]:
        return _ST["host"]
    for h in HOSTS:
        try:
            d = json.loads(_fetch(
                h + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=1",
                timeout=8)[2])
            if d.get("list"):
                _ST["host"] = h
                return h
        except Exception:
            continue
    _ST["host"] = HOSTS[0]
    return _ST["host"]


def _groups(html):
    groups, order = {}, []
    for m in re.finditer(
            r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>', html):
        href, _v, sid, nid, name = m.groups()
        if sid not in groups:
            groups[sid] = []
            order.append(sid)
        groups[sid].append((href, name))
    return dict(groups)


def _parse_fields(phtml):
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if not m:
        return "无player_aaaa 长度%d" % len(phtml)
    try:
        d = json.loads(m.group(1))
    except Exception:
        return "解析失败 原文[%s]" % m.group(1)[:200]
    u = str(d.get("url") or "")
    return "from=%s encrypt=%s 页内sid=%s url长度%d url开头[%s]" % (
        d.get("from"), d.get("encrypt"), d.get("sid"), len(u), u[:110])


def _run():
    h = _host()
    _add("B", "B 主域 %s" % h)
    vid = ""
    for tid in (2, 1):
        for p in range(1, 7):
            if vid:
                break
            try:
                d = json.loads(_fetch(
                    h + "/index.php/ajax/data?mid=1&tid=%d&page=%d&limit=10"
                    % (tid, p), timeout=8)[2])
            except Exception:
                break
            for v in d.get("list") or []:
                if TARGET in str(v.get("vod_name") or ""):
                    vid = str(v.get("vod_id"))
                    break
        if vid:
            break
    if not vid:
        vid = "80226"
    st, final, dhtml = _get(h + "/detail/%s.html" % vid)
    groups = _groups(dhtml)
    _add("W0", "W0 《%s》id=%s 组sid[%s]" % (
        TARGET, vid, ",".join(groups.keys())))
    pages = {}
    for sid in ("1", "2"):
        if sid in groups:
            href = groups[sid][0][0]
            purl = href if href.startswith("http") else h + href
            pages[sid] = _get(purl)[2]

    def w1():
        phtml = pages.get("1", "")
        i = phtml.find("mx-anthology-tabs-track")
        seg = re.sub(r'\s+', ' ', phtml[max(0, i - 100):i + 1200]) \
            if i >= 0 else "播放页无标签栏"
        _add("W1", "W1 sid1播放页字段[%s] 标签栏[%s]" % (
            _parse_fields(phtml), seg[:1250]))

    def w3():
        phtml = pages.get("2", "")
        srcs = re.findall(r'<script[^>]*src="([^"]+)"', phtml)
        urls = []
        for u in re.findall(r'https?://[^\s"\'<>]+', phtml):
            if u not in urls:
                urls.append(u)
        _add("W3", "W3 sid2播放页字段[%s] 脚本[%s] 链接[%s]" % (
            _parse_fields(phtml), " | ".join(srcs)[:500],
            " | ".join(urls[:18])[:800]))

    def w4():
        phtml = pages.get("2", "")
        out = []
        for kw in ("MacPlayer", "config", "iframe", "jiexi", "parse",
                   "player_"):
            mm = re.search(re.escape(kw), phtml, re.I)
            if mm:
                out.append("%s…[%s]" % (kw, re.sub(
                    r'\s+', ' ', phtml[max(0, mm.start() - 80):
                                       mm.start() + 150])))
        _add("W4", "W4 关键词上下文 %s" % (
            " ;; ".join(out)[:1300] or "全无"))

    if "1" in pages:
        _try("W1", w1)
    if "2" in pages:
        _try("W3", w3)
        _try("W4", w4)
    with _LOCK:
        _LINES.sort(key=lambda x: x[0])
    _DONE.set()


class Spider(_Base):
    def getName(self):
        return '枫叶探针'

    def init(self, extend=''):
        if not _DONE.is_set() and not _LINES:
            threading.Thread(target=_run, daemon=True).start()
        return None

    def _lines(self):
        with _LOCK:
            lines = [t for _, t in _LINES]
        return lines if _DONE.is_set() else (
            lines + ['正在测, 等几秒退出重进来看'] if lines
            else ['正在测, 等几秒退出重进来看'])

    def _cards(self):
        return [{'vod_id': 'p%d' % i,
                 'vod_name': s.split(' ')[0] + ' (点开看详情)' if s else '探针',
                 'vod_pic': '', 'vod_remarks': '探针', 'vod_content': s}
                for i, s in enumerate(self._lines())]

    def homeContent(self, filter=True):
        return {'class': [{'type_id': 'probe', 'type_name': '探针结果'}],
                'list': self._cards()}

    def homeVideoContent(self):
        return {'list': self._cards()}

    def categoryContent(self, tid, pg='1', filter=True, extend=None):
        cards = self._cards()
        return {'list': cards, 'page': 1, 'pagecount': 1,
                'limit': 20, 'total': len(cards)}

    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids)
        lines = self._lines()
        try:
            content = lines[int(vid[1:])]
        except Exception:
            content = ' / '.join(lines)
        return {'list': [{'vod_id': vid, 'vod_name': '探针结果(完整)',
                          'vod_pic': '', 'vod_content': content,
                          'vod_play_from': '诊断',
                          'vod_play_url': '结果$diag0'}]}

    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'url': '', 'msg': '这是探针结果, 不是播放地址'}

    def searchContent(self, key, quick=False, pg='1'):
        return {'list': []}

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None

    def destroy(self):
        return None
