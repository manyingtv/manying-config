# -*- coding: utf-8 -*-
"""枫叶探针二版: 一版已定性 首页/详情页都是JS空壳、分类ajax旧接口还活着。
二版专挖数据通道:
J ajax系详情数据三路(ajax/data带ids / provide ac=detail / ac=videolist),
拿 vod_play_from 与 vod_play_url 原文;
K ajax搜索(wd参数) / L ajax无tid最新列表 / O 备用域cadkssb的ajax;
M 详情页与播放页的老式MacCMS路径与新短路径扒皮(长度/选集规律/脚本/iframe);
N 详情空壳页的JS包挖接口路径与外部域名。
结果以卡片显示, 点开看简介完整行。"""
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
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE
_LINES = []
_DONE = threading.Event()
_LOCK = threading.Lock()
_ST = {"host": "", "vid": "98936"}


def _add(key, text):
    with _LOCK:
        _LINES.append((key, text))


def _fetch(url, ua=UA, timeout=10, limit=400000):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua, "Referer": url.split("/")[0] + "//" +
        url.split("/")[2] + "/" if "//" in url else ""})
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        data = r.read(limit)
        return r.status, r.geturl(), data.decode("utf-8", "ignore")


def _try(key, fn):
    try:
        fn()
    except Exception as e:
        _add(key, "%s 失败(%s: %s)" % (key, type(e).__name__, str(e)[:60]))


def _host():
    return _ST["host"] or HOSTS[0]


def _playinfo(key, txt):
    """JSON 里找播放字段并回报; 找不到就报字段名清单。"""
    try:
        d = json.loads(txt)
    except Exception:
        _add(key, "%s 非JSON 开头[%s]" % (
            key, re.sub(r'\s+', ' ', txt[:100])))
        return
    lst = d.get("list") or []
    if not lst:
        _add(key, "%s JSON code=%s total=%s 无list 开头[%s]" % (
            key, d.get("code"), d.get("total"),
            re.sub(r'\s+', ' ', txt[:120])))
        return
    v = lst[0]
    pf = str(v.get("vod_play_from") or "")
    pu = str(v.get("vod_play_url") or "")
    _add(key, "%s code=%s total=%s 首条 id=%s 名=%s 线路[%s] "
              "play_url前240字[%s] 字段[%s]" % (
                  key, d.get("code"), d.get("total"), v.get("vod_id"),
                  v.get("vod_name"), pf, pu[:240],
                  ",".join(sorted(v.keys()))[:200]))


def _pick_host():
    for h in HOSTS:
        try:
            st, final, txt = _fetch(
                h + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=10",
                UA, timeout=8)
            d = json.loads(txt)
            if d.get("list"):
                _ST["host"] = h
                _ST["vid"] = str(d["list"][0].get("vod_id") or "98936")
                _add("B", "B 主域选定 %s (ajax 状态%s total=%s 首条id=%s)"
                     % (h, st, d.get("total"), _ST["vid"]))
                return
        except Exception as e:
            _add("B", "B %s ajax失败(%s)" % (h, type(e).__name__))
    _add("B", "B 两域ajax都不通, 后续按 zzztool 硬测")


def _j_jobs():
    h, vid = _host(), _ST["vid"]
    _try("J1", lambda: _playinfo("J1", _fetch(
        h + "/index.php/ajax/data?mid=1&ids=" + vid, UA)[2]))
    _try("J2", lambda: _playinfo("J2", _fetch(
        h + "/api.php/provide/vod/?ac=detail&ids=" + vid, UA)[2]))
    _try("J3", lambda: _playinfo("J3", _fetch(
        h + "/api.php/provide/vod/?ac=videolist&ids=" + vid, UA)[2]))


def _k_job():
    h = _host()
    wd = urllib.parse.quote("斗罗大陆")
    st, final, txt = _fetch(
        h + "/index.php/ajax/data?mid=1&wd=" + wd + "&page=1&limit=10", UA)
    try:
        d = json.loads(txt)
        lst = d.get("list") or []
        names = ",".join(str(x.get("vod_name") or "") for x in lst[:5])
        _add("K", "K ajax搜索wd 状态%s code=%s total=%s 本页%d条 首几名[%s]"
             % (st, d.get("code"), d.get("total"), len(lst), names))
    except Exception:
        _add("K", "K ajax搜索wd 状态%s 非JSON 开头[%s]" % (
            st, re.sub(r'\s+', ' ', txt[:100])))


def _l_job():
    h = _host()
    st, final, txt = _fetch(
        h + "/index.php/ajax/data?mid=1&page=1&limit=24", UA)
    try:
        d = json.loads(txt)
        lst = d.get("list") or []
        names = ",".join(str(x.get("vod_name") or "") for x in lst[:5])
        _add("L", "L ajax无tid最新 状态%s code=%s total=%s 本页%d条 首几名[%s]"
             % (st, d.get("code"), d.get("total"), len(lst), names))
    except Exception:
        _add("L", "L ajax无tid 状态%s 非JSON 开头[%s]" % (
            st, re.sub(r'\s+', ' ', txt[:100])))


def _o_job():
    st, final, txt = _fetch(
        "https://cadkssb.com/index.php/ajax/data?mid=1&tid=1&page=1&limit=10",
        UA, timeout=8)
    try:
        d = json.loads(txt)
        _add("O", "O 备用域cadkssb ajax 状态%s code=%s total=%s 本页%d条"
             % (st, d.get("code"), d.get("total"),
                len(d.get("list") or [])))
    except Exception:
        _add("O", "O 备用域cadkssb ajax 状态%s 非JSON" % st)


def _patterns(html):
    pats = {}
    for name, pat in (("detail", r"/detail/\d+"), ("play", r"/play/[\d-]+"),
                      ("voddetail", r"/vod/detail"),
                      ("vodplay", r"/vod/play")):
        n = len(re.findall(pat, html or ""))
        if n:
            pats[name] = n
    return ",".join("%s×%d" % (k, v) for k, v in pats.items()) or "无"


def _shell_job(key, path):
    h = _host()
    st, final, html = _fetch(h + path, UA, limit=200000)
    eps = re.findall(r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"', html)
    srcs = re.findall(r'<script[^>]+src="([^"]+)"', html)
    ifr = re.findall(r'<iframe[^>]+src="([^"]+)"', html)
    doms = sorted(set(re.findall(
        r'https?://([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', html)))
    _add(key, "%s %s 状态%s 长度%d 规律[%s] 选集数%d 脚本[%s] iframe[%s] "
              "外域[%s]" % (
                  key, path, st, len(html), _patterns(html), len(eps),
                  " | ".join(srcs[:8]) or "无",
                  " | ".join(ifr[:3]) or "无",
                  ",".join(d for d in doms if "zzztool" not in d
                           and "cadkssb" not in d)[:150] or "无"))
    return html


def _n_job(detail_html):
    h = _host()
    srcs = re.findall(r'<script[^>]+src="([^"]+)"', detail_html or "")
    _add("N0", "N0 详情壳原文前1000字[%s]" % re.sub(
        r'\s+', ' ', (detail_html or "")[:1000]))
    cand = [s for s in srcs if not re.search(
        r'jquery|vue|axios|swiper|lazyload|clipboard', s, re.I)]
    if not cand:
        cand = srcs[-2:]
    got = []
    for s in cand[:2]:
        url = s if s.startswith("http") else h + (s if s.startswith("/")
                                                  else "/" + s)
        try:
            st, final, js = _fetch(url, UA, timeout=15, limit=1000000)
        except Exception as e:
            got.append("%s抓失败(%s)" % (s[:40], type(e).__name__))
            continue
        apis = sorted(set(re.findall(
            r'["\'](/[^"\']{0,70}?(?:api|ajax|provide)[^"\']{0,40}?)["\']',
            js)))[:12]
        plays = sorted(set(re.findall(
            r'["\'](/[^"\']{0,50}?(?:play|detail|vod)[^"\']{0,30}?)["\']',
            js)))[:8]
        doms = sorted(set(re.findall(
            r'https?://([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', js)))
        got.append("%s 长度%d api路径[%s] 播放路径[%s] 外域[%s]" % (
            s[:50], len(js), " | ".join(apis) or "无",
            " | ".join(plays) or "无",
            ",".join(d for d in doms if "zzztool" not in d
                     and "cadkssb" not in d)[:150] or "无"))
    _add("N", "N JS包 %s" % (" ;; ".join(got) or "无可抓脚本"))


def _run():
    _try("B", _pick_host)
    _j_jobs()
    _try("K", _k_job)
    _try("L", _l_job)
    _try("O", _o_job)
    vid = _ST["vid"]
    _try("M1", lambda: _shell_job("M1", "/index.php/vod/detail/id/%s.html"
                                  % vid))
    _try("M2", lambda: _shell_job("M2", "/index.php/vod/play/id/%s/sid/1/"
                                  "nid/1.html" % vid))
    detail_html = ""
    try:
        detail_html = _shell_job("M3", "/detail/%s.html" % vid) or ""
    except Exception as e:
        _add("M3", "M3 失败(%s)" % type(e).__name__)
    _try("N", lambda: _n_job(detail_html))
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
