# -*- coding: utf-8 -*-
"""枫叶探针五版(收官): 四版已过墙拿到真详情页与播放页——
详情 /detail/{id}.html 有选集分组, 播放页 player_aaaa encrypt=0 直出m3u8。
五版补最后四块拼图:
R1 详情页线路名: 每组选集前面的文字 + 全页画质关键词上下文;
R2 每组首集播放页的 player_aaaa(线路代码/加密/直链域名);
R3 搜索四种路径变体 + 搜索页里的ajax调用痕迹;
R4 剧集类(tid=2)详情的集数规模与首尾集名。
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


def _get(url, timeout=10, limit=600000):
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


def _text(html):
    t = re.sub(r'<script.*?</script>', ' ', html or '', flags=re.S)
    t = re.sub(r'<style.*?</style>', ' ', t, flags=re.S)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', t)


def _groups(html):
    eps = re.findall(r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>',
                     html)
    groups, firstpos = {}, {}
    for m in re.finditer(
            r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>', html):
        href, v2, sid, nid, name = m.groups()
        groups.setdefault(sid, []).append((href, name, nid))
        if sid not in firstpos:
            firstpos[sid] = m.start()
    return groups, firstpos


def _r1r2_job():
    h, vid = _host(), _ST["vid"]
    st, final, dhtml = _get(h + "/detail/%s.html" % vid)
    groups, firstpos = _groups(dhtml)
    txt = _text(dhtml)
    ctxs = []
    for sid in sorted(groups, key=lambda s: int(s) if s.isdigit() else 99):
        raw = re.sub(r'<[^>]+>', ' ', dhtml[max(0, firstpos[sid] - 1500):
                                            firstpos[sid]])
        raw = re.sub(r'\s+', ' ', raw).strip()
        ctxs.append("sid%s前文[%s]" % (sid, raw[-110:]))
    kw = []
    for m in re.finditer(r'(蓝光|2K|4K|自营|至臻|超清|高清|臻享|极速|秒播)',
                         txt):
        kw.append(txt[max(0, m.start() - 12):m.start() + 14])
        if len(kw) >= 10:
            break
    _add("R1", "R1 详情长度%d %s 关键词[%s]" % (
        len(dhtml), " ;; ".join(ctxs) or "无选集",
        " | ".join(kw) or "无"))
    outs = []
    for sid in sorted(groups, key=lambda s: int(s) if s.isdigit() else 99):
        href = groups[sid][0][0]
        purl = href if href.startswith("http") else h + href
        try:
            st2, final2, phtml = _get(purl)
            m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>',
                          phtml, re.S)
            if m:
                d = json.loads(m.group(1))
                u = str(d.get("url") or "")
                mm = re.search(r'https?://([^/]+)', u)
                outs.append("sid%s from=%s encrypt=%s url域[%s] 开头[%s]" % (
                    sid, d.get("from"), d.get("encrypt"),
                    mm.group(1) if mm else "", u[:50]))
            else:
                outs.append("sid%s 无player_aaaa 长度%d" % (sid, len(phtml)))
        except Exception as e:
            outs.append("sid%s 失败(%s)" % (sid, type(e).__name__))
    _add("R2", "R2 各组播放 %s" % (" ;; ".join(outs) or "无"))


def _r3_job():
    h = _host()
    wd = urllib.parse.quote("斗罗大陆")
    outs = []
    for path in ("/search/" + wd + "-------------.html",
                 "/vod/search/wd/" + wd + ".html",
                 "/index.php/vod/search.html?wd=" + wd):
        try:
            st, final, html = _get(h + path, limit=300000)
            hits = re.findall(r'href="([^"]*/(?:detail|post)/\d+\.html)"',
                              html)
            outs.append("%s→状态%s/长度%d/详情链接%d/含片名=%s" % (
                path[:28], st, len(html), len(hits),
                "有" if "斗罗大陆" in html else "无"))
        except Exception as e:
            outs.append("%s→失败(%s)" % (path[:28], type(e).__name__))
    try:
        st, final, html = _get(
            h + "/search/-------------.html?wd=" + wd, limit=300000)
        hints = sorted(set(re.findall(
            r'["\'](/[^"\']{0,50}?(?:ajax|api|search)[^"\']{0,30}?)["\']',
            html)))[:8]
        outs.append("搜索页接口痕迹[%s]" % (" | ".join(hints) or "无"))
    except Exception as e:
        outs.append("搜索页痕迹失败(%s)" % type(e).__name__)
    _add("R3", "R3 搜索 %s" % " ; ".join(outs))


def _r4_job():
    h = _host()
    st, final, txt = _fetch(
        h + "/index.php/ajax/data?mid=1&tid=2&page=1&limit=5", UA)
    d = json.loads(txt)
    lst = d.get("list") or []
    if not lst:
        _add("R4", "R4 tid=2 无数据")
        return
    v = lst[0]
    vid = str(v.get("vod_id"))
    st2, final2, dhtml = _get(h + "/detail/%s.html" % vid)
    groups, firstpos = _groups(dhtml)
    outs = []
    for sid in sorted(groups, key=lambda s: int(s) if s.isdigit() else 99):
        g = groups[sid]
        outs.append("sid%s共%d集 首[%s] 尾[%s]" % (
            sid, len(g), g[0][1].strip(), g[-1][1].strip()))
    _add("R4", "R4 剧集 %s id=%s 详情长度%d %s" % (
        v.get("vod_name"), vid, len(dhtml), " ; ".join(outs) or "无选集"))


def _run():
    _try("B", _pick_host)
    _try("R1", _r1r2_job)
    _try("R3", _r3_job)
    _try("R4", _r4_job)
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
