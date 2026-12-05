# -*- coding: utf-8 -*-
"""枫叶探针六版(定向): 成品电视实测 蓝光/至臻 线路播不了、自营能播。
六版专扒带蓝光/至臻线路的片子:
S0 在电影最新三页里找一片带至臻或蓝光线路的;
S1 这片的线路名清单 + 线路标签栏原始HTML片段;
S2起 逐条线路第一集播放页: player_aaaa全文/iframe/解析字样。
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


def _line_names(html, count):
    cands = []
    pats = (r'href="javascript:[^"]*"[^>]*>([^<]{1,16})<',
            r'role="tab"[^>]*>([^<]{1,16})<',
            r'class="[^"]*(?:tab|line)[^"]*"[^>]*>\s*(?:<[^>]+>\s*)*'
            r'([^<>\s][^<]{0,15})<')
    for pat in pats:
        for m in re.finditer(pat, html):
            t = m.group(1).strip()
            if not t or t in cands:
                continue
            if re.search(r'集|排序|播放|详情|简介|收藏|分享|下载|更多|全部|'
                         r'更新|完结|连载|状态|首页|上一|下一|评论|报错', t):
                continue
            if re.fullmatch(r'[\d\s\.\-]+', t):
                continue
            cands.append(t)
        if len(cands) >= count:
            break
    return cands


def _play_dump(key, h, sid, name, href):
    purl = href if href.startswith("http") else h + href
    st, final, phtml = _get(purl)
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    aaaa = m.group(1)[:600] if m else "无"
    ifr = re.findall(r'<iframe[^>]+src="([^"]+)"', phtml)
    jx = ""
    mm = re.search(r'解析', phtml)
    if mm:
        jx = re.sub(r'\s+', ' ', phtml[max(0, mm.start() - 80):
                                       mm.start() + 120])
    vars_ = re.findall(r'var\s+\w*(?:url|play|config)\w*\s*=\s*'
                       r'["\']([^"\']{10,120})["\']', phtml, re.I)
    _add(key, "%s sid%s 线[%s] 播放页长度%d player_aaaa[%s] iframe[%s] "
              "解析字样[%s] 变量[%s]" % (
                  key, sid, name, len(phtml), aaaa,
                  " | ".join(ifr[:2]) or "无", jx or "无",
                  " | ".join(vars_[:3]) or "无"))


def _run():
    h = _host()
    _add("B", "B 主域 %s" % h)
    cands = []
    for p in (1, 2, 3):
        try:
            d = json.loads(_fetch(
                h + "/index.php/ajax/data?mid=1&tid=1&page=%d&limit=10" % p,
                timeout=8)[2])
            cands += d.get("list") or []
        except Exception:
            break
    hit, fallback = None, None
    for v in cands[:14]:
        vid = str(v.get("vod_id") or "")
        if not vid:
            continue
        try:
            st, final, dhtml = _get(h + "/detail/%s.html" % vid)
        except Exception:
            continue
        groups = _groups(dhtml)
        if not groups:
            continue
        names = _line_names(dhtml, len(groups))
        rec = (v.get("vod_name"), vid, dhtml, groups, names)
        if fallback is None and len(groups) >= 3:
            fallback = rec
        if any(("至臻" in n or "蓝光" in n) for n in names):
            hit = rec
            break
    rec = hit or fallback
    if not rec:
        _add("S0", "S0 三页里没找到多线路片子")
        _DONE.set()
        return
    name, vid, dhtml, groups, names = rec
    _add("S0", "S0 选中《%s》id=%s %s 线路名[%s] 共%d组" % (
        name, vid, "命中至臻/蓝光" if hit else "未命中, 用三线片兜底",
        "/".join(names), len(groups)))
    pos = dhtml.find("tab")
    seg = re.sub(r'\s+', ' ', dhtml[max(0, pos - 100):pos + 800]) \
        if pos >= 0 else "无tab字样"
    _add("S1", "S1 标签栏片段[%s]" % seg)
    for i, (sid, eps) in enumerate(groups):
        nm = names[i] if i < len(names) else "?"
        _try("S%d" % (2 + i),
             (lambda sid, nm, href: lambda: _play_dump(
                 "S-play", h, sid, nm, href))(sid, nm, eps[0][0]))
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
