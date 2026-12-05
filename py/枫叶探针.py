# -*- coding: utf-8 -*-
"""枫叶探针八版(按名定向): 目标《多喜一家人》(用户图证带蓝光2k线)。
七版扫描上限被电影占满没轮到剧集。八版: 先在剧集/电影列表按片名找到它,
再扒详情: U1 线路名原文片段, U-play起 每组首集播放页解析字段
(from/encrypt/url开头/解析痕迹)。结果以卡片显示, 点开看简介完整行。"""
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


def _fetch(url, ua=UA, timeout=10, limit=600000, cookie=""):
    headers = {"User-Agent": ua,
               "Referer": url.split("/")[0] + "//" + url.split("/")[2] + "/"
               if "//" in url else ""}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        data = r.read(limit)
        return r.status, r.geturl(), data.decode("utf-8", "ignore")


def _get(url, timeout=10, limit=600000):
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
    return [(sid, groups[sid]) for sid in order]


def _names(html):
    names = []
    pats = (r'<a[^>]*href="javascript:;"[^>]*>([^<]{1,16})</a>',
            r'<a[^>]*role="tab"[^>]*>([^<]{1,16})</a>',
            r'<[^>]*class="[^"]*(?:tab|line)[^"]*"[^>]*>([^<]{1,16})</')
    for pat in pats:
        for m in re.finditer(pat, html, re.I):
            t = re.sub(r'\s+', '', m.group(1))
            t = re.sub(r'\(\d+\)$', '', t)
            if t and t not in names and not re.search(
                    r'排序|顺序|倒序|正序|换源|收藏|首页|搜索', t):
                names.append(t)
        if names:
            break
    return names


def _play_parse(key, h, sid, href):
    purl = href if href.startswith("http") else h + href
    st, final, phtml = _get(purl)
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if not m:
        _add(key, "%s sid%s 无player_aaaa 长度%d" % (key, sid, len(phtml)))
        return
    try:
        d = json.loads(m.group(1))
    except Exception:
        _add(key, "%s sid%s player_aaaa解析失败 原文[%s]" % (
            key, sid, m.group(1)[:200]))
        return
    u = str(d.get("url") or "")
    ctx = ""
    for kw in ("jx", "parse", "/api", "jiexi"):
        mm = re.search(re.escape(kw), phtml, re.I)
        if mm:
            ctx = "%s…[%s]" % (kw, re.sub(
                r'\s+', ' ', phtml[max(0, mm.start() - 60):
                                   mm.start() + 110]))
            break
    _add(key, "%s sid%s from=%s encrypt=%s 页内sid=%s url长度%d url开头[%s] "
              "url_next开头[%s] 解析痕迹[%s]" % (
                  key, sid, d.get("from"), d.get("encrypt"), d.get("sid"),
                  len(u), u[:110], str(d.get("url_next") or "")[:60],
                  ctx or "无"))


def _run():
    h = _host()
    _add("B", "B 主域 %s" % h)
    found = None
    for tid in (2, 1):
        for p in range(1, 7):
            if found:
                break
            try:
                d = json.loads(_fetch(
                    h + "/index.php/ajax/data?mid=1&tid=%d&page=%d&limit=10"
                    % (tid, p), timeout=8)[2])
            except Exception:
                break
            for v in d.get("list") or []:
                if TARGET in str(v.get("vod_name") or ""):
                    found = v
                    break
        if found:
            break
    if not found:
        _add("U0", "U0 剧集/电影各6页没找到《%s》" % TARGET)
        _DONE.set()
        return
    vid = str(found.get("vod_id"))
    st, final, dhtml = _get(h + "/detail/%s.html" % vid)
    groups = _groups(dhtml)
    names = _names(dhtml)
    _add("U0", "U0 找到《%s》id=%s 线路名抽到[%s] 共%d组 sid序[%s]" % (
        found.get("vod_name"), vid, "/".join(names), len(groups),
        ",".join(s for s, _ in groups)))
    segs = []
    for kw in ("蓝光", "至臻"):
        for mm in re.finditer(kw, dhtml):
            segs.append("%s…[%s]" % (kw, re.sub(
                r'\s+', ' ', dhtml[max(0, mm.start() - 160):
                                   mm.start() + 160])))
            break
    _add("U1", "U1 线路名原文 %s" % (" ;; ".join(segs)[:1300] or "无"))
    for i, (sid, eps) in enumerate(groups):
        nm = names[i] if i < len(names) else "?"
        _try("U%d" % (2 + i),
             (lambda sid, href, nm: lambda: _play_parse(
                 "U-play[%s]" % nm, h, sid, href))(sid, eps[0][0], nm))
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
