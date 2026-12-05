# -*- coding: utf-8 -*-
"""枫叶探针十三版: 修复版上了电视后蓝光多数仍播不了, 本版把枫叶.py 的
换链全程在 6 部片的蓝光线上逐步复跑, 每步报成败:
找蓝光组 -> 播放页 from/令牌 -> 配置 ps/parse -> 播放器页 data-te
-> mplayer 换链 -> 换回的 m3u8 实拉验活。哪一步断的一看便知。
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


def _fetch(url, timeout=10, limit=900000, cookie="", referer="", data=None):
    if referer:
        ref = referer
    elif "//" in url:
        ref = url.split("/")[0] + "//" + url.split("/")[2] + "/"
    else:
        ref = ""
    headers = {"User-Agent": UA, "Referer": ref}
    if cookie:
        headers["Cookie"] = cookie
    if data is not None:
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, headers=headers, data=data)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return r.status, r.geturl(), r.read(limit).decode("utf-8", "ignore")


def _get(url, timeout=10, limit=900000):
    st, final, html = _fetch(url, timeout=timeout, limit=limit,
                             cookie=_ST["cookie"])[0:3]
    if "pddf_t" in html and len(html) < 6000:
        m = re.search(r'var\s+t\s*=\s*"([0-9a-fA-F]{16,})"', html)
        if m:
            _ST["cookie"] = "pddf_t=" + m.group(1)
            st, final, html = _fetch(url, timeout=timeout, limit=limit,
                                     cookie=_ST["cookie"])[0:3]
    return st, final, html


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


def _config(h):
    cfg = {}
    try:
        txt = _fetch(h + "/static/js/playerconfig.js", timeout=8)[2]
        for m in re.finditer(r'"([A-Za-z0-9_]+)"\s*:\s*\{([^{}]*)\}', txt):
            body = m.group(2)
            ps = re.search(r'"ps"\s*:\s*"(\d+)"', body)
            pa = re.search(r'"parse"\s*:\s*"([^"]*)"', body)
            cfg[m.group(1)] = (ps.group(1) if ps else "",
                               pa.group(1).replace("\\/", "/") if pa else "")
    except Exception:
        pass
    return cfg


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


def _names(html, count):
    cands = []
    for pat in (r'href="javascript:[^"]*"[^>]*>([^<]{1,16})<',
                r'role="tab"[^>]*>([^<]{1,16})<',
                r'class="[^"]*(?:tab|line)[^"]*"[^>]*>\s*(?:<[^>]+>\s*)*'
                r'([^<>\s][^<]{0,15})<'):
        for m in re.finditer(pat, html):
            t = m.group(1).strip()
            if not t:
                continue
            if re.search(r'集|排序|播放|详情|简介|收藏|分享|下载|更多|全部|'
                         r'更新|完结|连载|状态|首页|上一|下一|评论|报错', t):
                continue
            if re.fullmatch(r'[\d\s\.\-]+', t):
                continue
            cands.append(t)
        if len(cands) >= count:
            break
    out = cands[:count]
    while len(out) < count:
        out.append('线路%d' % (len(out) + 1))
    return out


def _chain(idx, h, cfg, title, href):
    steps = []
    purl = href if href.startswith("http") else h + href
    try:
        phtml = _get(purl)[2]
    except Exception as e:
        _add("P%d" % idx, "P%d 《%s》播放页拉不到(%s)" % (
            idx, title, repr(e)[:60]))
        return
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if not m:
        _add("P%d" % idx, "P%d 《%s》播放页无 player_aaaa(长%d)" % (
            idx, title, len(phtml)))
        return
    d = json.loads(m.group(1))
    frm, tok = str(d.get("from") or ""), str(d.get("url") or "")
    steps.append("from=%s 令牌[%s]" % (frm, tok[:26]))
    ent = cfg.get(frm)
    if not ent:
        steps.append("配置里没这条线")
        _add("P%d" % idx, "P%d 《%s》%s" % (idx, title, " | ".join(steps)))
        return
    ps, tpl = ent
    steps.append("ps=%s 口[%s]" % (ps, tpl[:52]))
    if ps != "1" or "/player/" not in tpl:
        _add("P%d" % idx, "P%d 《%s》%s" % (idx, title, " | ".join(steps)))
        return
    ppurl = tpl + tok
    origin = "/".join(ppurl.split("/")[:3])
    try:
        ph = _fetch(ppurl, timeout=10, referer=purl)[2]
        mu = re.search(r'data-u="([^"]+)"', ph)
        mt = re.search(r'data-te="([^"]+)"', ph)
        steps.append("播放器页长%d te=%s" % (len(ph), "有" if mt else "无"))
        if not mt:
            _add("P%d" % idx, "P%d 《%s》%s" % (idx, title,
                                               " | ".join(steps)))
            return
        data = urllib.parse.urlencode(
            {"url": mu.group(1) if mu else tok,
             "token": mt.group(1)}).encode("utf-8")
        txt = _fetch(origin + "/player/mplayer.php", timeout=10,
                     referer=ppurl, data=data)[2]
        jd = json.loads(txt)
        real = str(jd.get("url") or "")
        steps.append("换链code=%s 地址[%s]" % (jd.get("code"), real[:64]))
        if real:
            st3, fin3, head = _fetch(real, timeout=10, limit=400,
                                     referer=h + "/")
            steps.append("m3u8实拉 状态%d 是列表=%s" % (
                st3, "#EXTM3U" in head))
    except Exception as e:
        steps.append("断在换链(%s)" % repr(e)[:70])
    _add("P%d" % idx, "P%d 《%s》%s" % (idx, title, " | ".join(steps)))


def _title_of(html):
    m = re.search(r'<title>([^<]+)</title>', html)
    t = m.group(1) if m else ""
    mm = re.search(r'《([^》]+)》', t)
    return mm.group(1) if mm else t.split('-')[0].strip()


def _census(h):
    # T1: 多喜一家人 列表名 vs 详情名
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
                if "多喜一家人" in str(v.get("vod_name") or ""):
                    vid = str(v.get("vod_id"))
                    break
        if vid:
            break
    if vid:
        try:
            dhtml = _get(h + "/detail/%s.html" % vid)[2]
            gs = _groups(dhtml)
            nep = sum(len(e) for _s, e in gs)
            _add("T1", "T1 列表《多喜一家人》id=%s -> 详情打开是《%s》"
                 " 线路%d组共%d集" % (vid, _title_of(dhtml), len(gs), nep))
        except Exception as e:
            _add("T1", "T1 详情拉不到(%s)" % repr(e)[:60])
    else:
        _add("T1", "T1 列表里没找到多喜一家人")
    if vid:
        try:
            dhtml = _get(h + "/detail/%s.html" % vid)[2]
            prefs = {}
            for m in re.finditer(
                    r'href="[^"]*?/play/(\d+)-(\d+)-(\d+)\.html"', dhtml):
                prefs[m.group(1)] = prefs.get(m.group(1), 0) + 1
            own = '391' + vid
            foreign = {k: c for k, c in prefs.items() if k != own}
            _add("T3", "T3 多喜详情播放链接 本片号%s共%d条 外片[%s]" % (
                own, prefs.get(own, 0),
                foreign if foreign else "无"))
        except Exception as e:
            _add("T3", "T3 拉不到(%s)" % repr(e)[:50])
    # T2: 抽查电影最新 5 部, 列表名与详情名对不对得上
    rows = []
    try:
        d = json.loads(_fetch(
            h + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=10",
            timeout=8)[2])
        for v in (d.get("list") or [])[:5]:
            nm = str(v.get("vod_name") or "")
            try:
                dh = _get(h + "/detail/%s.html" % v.get("vod_id"))[2]
                rn = _title_of(dh)
                rows.append("%s->%s %s" % (nm, rn,
                                           "对" if rn and rn in nm or
                                           nm in rn else "串!"))
            except Exception:
                rows.append("%s->拉不到" % nm)
    except Exception:
        pass
    _add("T2", "T2 抽查5部[%s]" % " | ".join(rows))


def _run():
    h = _host()
    cfg = _config(h)
    _add("P0", "P0 主域 %s 配置 %d 条, 开始逐片验蓝光链" % (h, len(cfg)))
    _census(h)
    tried, idx = 0, 0
    seen = set()
    for tid in (1, 2):
        for p in range(1, 5):
            if idx >= 6:
                break
            try:
                d = json.loads(_fetch(
                    h + "/index.php/ajax/data?mid=1&tid=%d&page=%d&limit=10"
                    % (tid, p), timeout=8)[2])
            except Exception:
                break
            for v in d.get("list") or []:
                if idx >= 6:
                    break
                vid = str(v.get("vod_id") or "")
                if not vid or vid in seen:
                    continue
                seen.add(vid)
                tried += 1
                try:
                    dhtml = _get(h + "/detail/%s.html" % vid)[2]
                except Exception:
                    continue
                gs = _groups(dhtml)
                nms = _names(dhtml, len(gs))
                hit = None
                for (sid, eps), nm in zip(gs, nms):
                    if "蓝光" in nm and eps:
                        hit = eps[0][0]
                        break
                if not hit:
                    continue
                idx += 1
                _chain(idx, h, cfg, str(v.get("vod_name") or ""), hit)
        if idx >= 6:
            break
    _add("P9", "P9 扫了%d部, 其中%d部带蓝光并验完链" % (tried, idx))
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
