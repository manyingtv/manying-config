# -*- coding: utf-8 -*-
"""枫叶探针三版: 二版定性 详情/播放HTML页被一堵JS验证墙挡住(2156字
「加载中」转圈页, pfcs/pfcp 动画), ajax数据口没被挡。
三版专攻这堵墙与ajax字段全集:
P1 带上响应Set-Cookie重访详情页/播放页, 看能不能过墙出选集;
P2 空壳页内嵌脚本原文; P3 墙脚本里 cookie/sha/md5/跳转 关键行;
P4 ajax/data 单条字段全清单 + 线路字段在不在、有多长。
结果以卡片显示, 点开看简介完整行。"""
import http.cookiejar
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


def _opener(with_cookies=False):
    handlers = [urllib.request.HTTPSHandler(context=_CTX)]
    if with_cookies:
        handlers.append(urllib.request.HTTPCookieProcessor(
            http.cookiejar.CookieJar()))
    return urllib.request.build_opener(*handlers)


def _fetch(url, ua=UA, timeout=10, limit=400000, opener=None):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua, "Referer": url.split("/")[0] + "//" +
        url.split("/")[2] + "/" if "//" in url else ""})
    op = opener or _opener()
    with op.open(req, timeout=timeout) as r:
        data = r.read(limit)
        return r.status, r.geturl(), data.decode("utf-8", "ignore"), r.headers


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
            st, final, txt, hdrs = _fetch(
                h + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=10",
                UA, timeout=8)
            d = json.loads(txt)
            if d.get("list"):
                _ST["host"] = h
                _ST["vid"] = str(d["list"][0].get("vod_id") or "98936")
                _add("B", "B 主域选定 %s (ajax total=%s 首条id=%s)"
                     % (h, d.get("total"), _ST["vid"]))
                return
        except Exception as e:
            _add("B", "B %s ajax失败(%s)" % (h, type(e).__name__))
    _add("B", "B 两域ajax都不通, 后续按 zzztool 硬测")


def _wall_job():
    h, vid = _host(), _ST["vid"]
    op = _opener(with_cookies=True)
    durl = h + "/detail/%s.html" % vid
    st, final, html, hdrs = _fetch(durl, UA, opener=op)
    sc = hdrs.get_all("Set-Cookie") or []
    names = ",".join(c.split("=")[0].strip() for c in sc) or "无"
    scripts = re.findall(r'<script(?![^>]+src)[^>]*>(.*?)</script>',
                         html, re.S)
    body = "\n".join(s.strip() for s in scripts if s.strip())
    _add("P2", "P2 详情壳 长度%d Set-Cookie[%s] 内嵌脚本[%s]" % (
        len(html), names, re.sub(r'\s+', ' ', body)[:1400] or "无"))
    keys = []
    for kw in ("cookie", "sha1", "sha256", "md5", "location", "reload",
               "token", "nonce", "pow", "challenge"):
        for m in re.finditer(re.escape(kw), body, re.I):
            seg = body[max(0, m.start() - 60):m.start() + 120]
            keys.append("%s…[%s]" % (kw, re.sub(r'\s+', ' ', seg)))
            break
    _add("P3", "P3 墙关键行 %s" % (" ;; ".join(keys)[:1400] or "无"))
    # 带上 cookie 重访详情页
    st2, final2, html2, hdrs2 = _fetch(durl, UA, opener=op)
    eps = re.findall(r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"', html2)
    lines = re.findall(r'>([^<>]{1,16}线路)<', html2)
    _add("P1", "P1 详情带Cookie重访 状态%s 长度%d 选集数%d 线路名[%s] "
               "含player_aaaa=%s 标题[%s]" % (
                   st2, len(html2), len(eps),
                   ",".join(sorted(set(lines))) or "无",
                   "有" if "player_aaaa" in html2 else "无",
                   (re.search(r'<title>([^<]+)</title>', html2).group(1)[:30]
                    if re.search(r'<title>([^<]+)</title>', html2) else "")))
    # 同一 cookie 再访播放页(老式路径)
    purl = h + "/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid
    try:
        st3, final3, html3, hdrs3 = _fetch(purl, UA, opener=op)
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>',
                      html3, re.S)
        _add("P1b", "P1b 播放老路径带Cookie 状态%s 长度%d 跳转%s "
                    "player_aaaa=%s" % (
                        st3, len(html3),
                        final3 if final3 != purl else "无",
                        ("有 " + m.group(1)[:150]) if m else "无"))
    except Exception as e:
        _add("P1b", "P1b 播放老路径 失败(%s)" % type(e).__name__)


def _fields_job():
    h = _host()
    st, final, txt, hdrs = _fetch(
        h + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=10", UA)
    d = json.loads(txt)
    lst = d.get("list") or []
    if not lst:
        _add("P4", "P4 ajax无list")
        return
    v = lst[0]
    keys = ",".join(sorted(v.keys()))
    pf = v.get("vod_play_from")
    pu = v.get("vod_play_url")
    _add("P4", "P4 首条 id=%s 名=%s 字段全清单[%s] 线路字段=%s 播放字段=%s "
               "线路值[%s] 播放值前200[%s] detail_link[%s]" % (
                   v.get("vod_id"), v.get("vod_name"), keys,
                   "有" if "vod_play_from" in v else "无",
                   "有" if "vod_play_url" in v else "无",
                   str(pf or "")[:60], str(pu or "")[:200],
                   str(v.get("detail_link") or "")[:80]))


def _run():
    _try("B", _pick_host)
    _try("P1", _wall_job)
    _try("P4", _fields_job)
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
