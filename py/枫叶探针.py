# -*- coding: utf-8 -*-
"""枫叶探针四版: 三版已抠出验证墙的过法——壳页脚本里明文写着
var t="令牌"; document.cookie="pddf_t="+t。四版照此过墙, 拿真页面:
Q1 过墙后的详情页(线路名/标签/选集分组/其它播放链接);
Q2 第一集播放页的 player_aaaa 与直链样本;
Q3 过墙后的搜索页两路(链接样本与片名命中);
Q4 令牌连取两次比对(看令牌转不转, 决定缓存时长)。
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
_ST = {"host": "", "vid": "98936", "cookie": ""}


def _add(key, text):
    with _LOCK:
        _LINES.append((key, text))


def _fetch(url, ua=UA, timeout=10, limit=400000, cookie=""):
    headers = {"User-Agent": ua,
               "Referer": url.split("/")[0] + "//" + url.split("/")[2] + "/"
               if "//" in url else ""}
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        data = r.read(limit)
        return r.status, r.geturl(), data.decode("utf-8", "ignore")


def _get(url, timeout=10, limit=400000):
    """过墙取页: 先无cookie取, 若是验证壳就抠令牌带cookie重取。"""
    st, final, html = _fetch(url, timeout=timeout, limit=limit,
                             cookie=_ST["cookie"])
    if "pddf_t" in html and len(html) < 5000:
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
    return _ST["host"] or HOSTS[0]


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
                _add("B", "B 主域选定 %s 首条id=%s" % (h, _ST["vid"]))
                return
        except Exception as e:
            _add("B", "B %s ajax失败(%s)" % (h, type(e).__name__))
    _add("B", "B 两域ajax都不通, 后续按 zzztool 硬测")


def _detail_job():
    h, vid = _host(), _ST["vid"]
    durl = h + "/detail/%s.html" % vid
    st, final, dhtml = _get(durl, limit=600000)
    title = re.search(r'<title>([^<]+)</title>', dhtml)
    lines = re.findall(r'>([^<>]{1,16}线路)<', dhtml)
    tabs = re.findall(r'([^\s<>"]{1,10}(?:2k|4k|蓝光|自营|至臻)[^\s<>"]{0,6})'
                      r'\s*[\(（]\d+[\)）]', re.sub(r'<[^>]+>', ' ', dhtml))
    eps = re.findall(r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>',
                     dhtml)
    groups = {}
    for href, v2, sid, nid, name in eps:
        groups.setdefault(sid, []).append((href, name))
    gtxt = []
    for sid in sorted(groups, key=lambda s: int(s) if s.isdigit() else 99):
        g = groups[sid]
        gtxt.append("sid%s共%d集 首集[%s %s]" % (
            sid, len(g), g[0][1].strip(), g[0][0]))
    other = [x for x in re.findall(r'href="([^"]+)"', dhtml)
             if ("play" in x or "watch" in x) and x not in
             [g[0][0] for g in groups.values()]][:5]
    _add("Q1", "Q1 详情过墙 %s 状态%s 长度%d 标题[%s] 线路名[%s] 标签[%s] "
               "选集[%s] 其它播放链接[%s] 含player_aaaa=%s" % (
                   durl, st, len(dhtml),
                   (title.group(1)[:40] if title else ""),
                   ",".join(sorted(set(lines))) or "无",
                   ",".join(sorted(set(tabs))) or "无",
                   " ; ".join(gtxt) or "无",
                   " | ".join(other) or "无",
                   "有" if "player_aaaa" in dhtml else "无"))
    _ST["groups"] = groups
    _ST["other"] = other


def _play_job():
    h = _host()
    groups = _ST.get("groups") or {}
    first = ""
    if groups:
        sid0 = sorted(groups, key=lambda s: int(s) if s.isdigit() else 99)[0]
        first = groups[sid0][0][0]
    elif _ST.get("other"):
        first = _ST["other"][0]
    if not first:
        _add("Q2", "Q2 播放页 无选集链接可测")
        return
    purl = first if first.startswith("http") else h + first
    st, final, phtml = _get(purl, limit=600000)
    info = []
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if m:
        try:
            d = json.loads(m.group(1))
            u = str(d.get("url") or "")
            info.append("player_aaaa from=%s encrypt=%s url长度%d "
                        "url开头[%s] link[%s] next[%s]" % (
                            d.get("from"), d.get("encrypt"), len(u),
                            u[:70], str(d.get("link") or "")[:50],
                            str(d.get("next") or "")[:40]))
        except Exception:
            info.append("player_aaaa有但JSON解析失败 原文[%s]"
                        % m.group(1)[:150])
    else:
        info.append("无player_aaaa")
        for pat, nm in ((r'"url"\s*:\s*"([^"]+)"', "json-url"),
                        (r'var\s+\w*url\w*\s*=\s*"([^"]+)"', "var-url"),
                        (r'<iframe[^>]+src="([^"]+)"', "iframe"),
                        (r'<video[^>]+src="([^"]+)"', "video")):
            got = re.findall(pat, phtml)
            if got:
                info.append("%s[%s]" % (nm, " | ".join(got[:3])[:150]))
    m3 = re.findall(r'https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*', phtml)
    info.append("直链样本[%s]" % (" | ".join(m3[:3])[:180] or "无"))
    _add("Q2", "Q2 播放页 %s 状态%s 长度%d %s" % (
        purl, st, len(phtml), " ; ".join(info)))


def _search_job():
    h = _host()
    wd = urllib.parse.quote("斗罗大陆")
    outs = []
    for path in ("/search/-------------.html?wd=" + wd,
                 "/index.php/vod/search/wd/" + wd + ".html"):
        try:
            st, final, html = _get(h + path, limit=300000)
            hits = re.findall(r'href="([^"]*/(?:detail|post)/\d+\.html)"',
                              html)
            outs.append("%s→状态%s/长度%d/详情链接%d个/样本[%s]/含片名=%s" % (
                path.split("?")[0], st, len(html), len(hits),
                " | ".join(hits[:4]) or "无",
                "有" if "斗罗大陆" in html else "无"))
        except Exception as e:
            outs.append("%s→失败(%s)" % (path.split("?")[0],
                                        type(e).__name__))
    _add("Q3", "Q3 搜索过墙 %s" % " ; ".join(outs))


def _token_job():
    h, vid = _host(), _ST["vid"]
    ts = []
    for i in range(2):
        try:
            st, final, html = _fetch(h + "/detail/%s.html" % vid, UA,
                                     timeout=8)
            m = re.search(r'var\s+t\s*=\s*"([0-9a-fA-F]{16,})"', html)
            ts.append(m.group(1)[:16] if m else "无令牌")
        except Exception as e:
            ts.append("失败(%s)" % type(e).__name__)
    _add("Q4", "Q4 令牌两次[%s] 同一个=%s" % (
        " | ".join(ts), "是" if len(set(ts)) == 1 else "否"))


def _run():
    _try("B", _pick_host)
    _try("Q1", _detail_job)
    _try("Q2", _play_job)
    _try("Q3", _search_job)
    _try("Q4", _token_job)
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
