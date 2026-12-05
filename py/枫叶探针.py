# -*- coding: utf-8 -*-
"""枫叶探针十一版(收官): co 配置已到手——ps=1 解析型,
解析口 https://zsmyyrv.hzqingshan.com/player/?url=令牌,
但十版直连接口失败(URLError 原因被截断没看清), qsvip 条目没找到。
十一版: Y1 带本站播放页作来源头重试换链并报完整错误;
Y2 换链页内容里找 m3u8 与接口字样; Y3 配置全表(from码->ps->解析口)
顺带全文找 qsvip。结果以卡片显示, 点开看简介完整行。"""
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


def _fetch(url, ua=UA, timeout=10, limit=900000, cookie="", referer=""):
    if referer:
        ref = referer
    elif "//" in url:
        ref = url.split("/")[0] + "//" + url.split("/")[2] + "/"
    else:
        ref = ""
    headers = {"User-Agent": ua, "Referer": ref}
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
        _add(key, "%s 失败(%s: %s)" % (key, type(e).__name__, repr(e)[:150]))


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
    groups = {}
    for m in re.finditer(
            r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>', html):
        href, _v, sid, nid, name = m.groups()
        groups.setdefault(sid, []).append((href, name))
    return groups


def _run():
    h = _host()
    _add("B", "B 主域 %s" % h)
    st, final, cfg = _fetch(h + "/static/js/playerconfig.js", timeout=10,
                            limit=400000)
    # Y3: 配置全表
    rows = []
    for m in re.finditer(r'"([A-Za-z0-9_]+)"\s*:\s*\{([^{}]*)\}', cfg):
        body = m.group(2)
        ps = re.search(r'"ps"\s*:\s*"(\d)"', body)
        pa = re.search(r'"parse"\s*:\s*"([^"]*)"', body)
        sh = re.search(r'"show"\s*:\s*"([^"]*)"', body)
        rows.append("%s|ps=%s|%s|%s" % (
            m.group(1), ps.group(1) if ps else "?",
            (sh.group(1) if sh else "")[:14],
            (pa.group(1).replace("\\/", "/") if pa else "")[:64]))
    qi = [i for i, ch in enumerate(cfg) if cfg[i:i + 5].lower() == "qsvip"]
    _add("Y3", "Y3 配置共%d条 qsvip出现%d次 表[%s]" % (
        len(rows), len(qi), " ;; ".join(rows)[:1250]))
    # 取 co 令牌与播放页地址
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
    token, playurl = "", ""
    if "2" in groups:
        href = groups["2"][0][0]
        playurl = href if href.startswith("http") else h + href
        phtml = _get(playurl)[2]
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
        if m:
            try:
                token = str(json.loads(m.group(1)).get("url") or "")
            except Exception:
                pass
    rurl = "https://zsmyyrv.hzqingshan.com/player/?url=" + token

    def y1():
        st2, final2, body = _fetch(rurl, timeout=12, limit=200000,
                                   referer=playurl)
        m3 = re.findall(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', body)
        apis = []
        for u in re.findall(r'https?://[^\s"\'<>]+', body):
            if u not in apis:
                apis.append(u)
        _add("Y1", "Y1 带来源头换链 状态%d 落地[%s] 长度%d 开头[%s]" % (
            st2, final2[:100], len(body),
            re.sub(r'\s+', ' ', body[:220])))
        _add("Y2", "Y2 换链页 m3u8[%s] 链接[%s]" % (
            m3[0][:120] if m3 else "无",
            " | ".join(apis[:10])[:700] or "无"))

    if token:
        _try("Y1", y1)
    else:
        _add("Y1", "Y1 没取到令牌, 跳过换链")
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
