# -*- coding: utf-8 -*-
"""枫叶探针十版(收官): 播放页脚本里有 /static/js/playerconfig.js,
那是站方播放器配置(每条线怎么播/要不要解析/解析口模板都在里面)。
十版: 拉这份配置, 抠 co 与 qsvip 两条的配置原文;
再拿 sid2 的 co 令牌按配置里的解析模板实际换一次链,
报换链结果(状态/落地地址/内容开头/里面有没有 m3u8)。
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
    return groups


def _block(cfg, code):
    m = re.search(r'["\']%s["\']\s*:\s*\{' % re.escape(code), cfg)
    if not m:
        m = re.search(r'["\']%s["\']\s*:\s*' % re.escape(code), cfg)
        if not m:
            return ""
    return re.sub(r'\s+', ' ', cfg[m.start():m.start() + 420])


def _run():
    h = _host()
    _add("B", "B 主域 %s" % h)
    st, final, cfg = _fetch(h + "/static/js/playerconfig.js", timeout=10,
                            limit=400000)
    _add("X0", "X0 配置文件 状态%d 长度%d 开头[%s]" % (
        st, len(cfg), re.sub(r'\s+', ' ', cfg[:260])))
    co_blk = _block(cfg, "co")
    qs_blk = _block(cfg, "qsvip")
    _add("X1", "X1 co配置[%s]" % (co_blk or "没找到co条目"))
    _add("X2", "X2 qsvip配置[%s]" % (qs_blk or "没找到qsvip条目"))
    # 找目标片 sid2 第一集的 co 令牌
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
    token = ""
    if "2" in groups:
        href = groups["2"][0][0]
        purl = href if href.startswith("http") else h + href
        phtml = _get(purl)[2]
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
        if m:
            try:
                token = str(json.loads(m.group(1)).get("url") or "")
            except Exception:
                pass
    _add("X3", "X3 sid2令牌[%s]" % (token or "没取到"))
    tpl = ""
    mm = re.search(r'parse["\']?\s*[:=]\s*["\']([^"\']+)["\']', co_blk)
    if mm:
        tpl = mm.group(1)

    def x4():
        if not tpl or not token:
            _add("X4", "X4 没法换链 模板[%s]" % (tpl or "无"))
            return
        if "%s" in tpl:
            rurl = tpl.replace("%s", token)
        elif "{url}" in tpl:
            rurl = tpl.replace("{url}", token)
        else:
            rurl = tpl + token
        st2, final2, body = _fetch(rurl, timeout=12, limit=200000)
        m3 = re.findall(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', body)
        _add("X4", "X4 换链 状态%d 落地[%s] 长度%d 开头[%s] 内含m3u8[%s]" % (
            st2, final2[:110], len(body),
            re.sub(r'\s+', ' ', body[:240]),
            m3[0][:110] if m3 else "无"))

    _try("X4", x4)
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
