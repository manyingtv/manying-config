# -*- coding: utf-8 -*-
"""枫叶探针: 一次测全改版后的新结构 (在电视上直连跑, 站点封代理IP,
云端看不到, 只能靠电视抓):
A 发布页vip1949全部链接 / B 各域名首页(手机+电脑UA)链接规律 /
C 首页链接样本 / D 分类旧ajax / E 分类页旧新路径 / F 详情页线路与
选集链接规律 / G 播放页player_aaaa与直链 / H 旧解析商死活 / I 搜索。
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
UA_PC = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
HOSTS = ["https://zzztool.com", "https://www.zzztool.com",
         "http://zzztool.com", "http://www.zzztool.com",
         "https://cadkssb.com", "https://www.cadkssb.com",
         "http://cadkssb.com",
         "https://www.maihaolian.com", "http://www.maihaolian.com",
         "https://maihaolian.com", "http://maihaolian.com"]
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE
_LINES = []
_DONE = threading.Event()
_LOCK = threading.Lock()
_HOME = {"host": "", "html": ""}
_AJAX_ID = {"id": ""}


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


def _patterns(html):
    pats = {}
    for name, pat in (("detail", r"/detail/\d+"), ("post", r"/post/\d+"),
                      ("play", r"/play/[\d-]+"), ("watch", r"/watch/[\d-]+"),
                      ("type", r"/type/"), ("sort", r"/sort/"),
                      ("voddetail", r"/vod/detail"),
                      ("vodplay", r"/vod/play"),
                      ("label", r"/label/")):
        n = len(re.findall(pat, html or ""))
        if n:
            pats[name] = n
    return ",".join("%s×%d" % (k, v) for k, v in pats.items()) or "无已知规律"


def _home_job(idx, host, ua, tag):
    key = "B%d" % idx
    st, final, html = _fetch(host + "/", ua)
    _add(key, "%s %s 首页[%s] 状态%s 长度%d 跳转%s 规律[%s]" % (
        key, tag, host, st, len(html), final if final != host + "/" else "无",
        _patterns(html)))
    if ua == UA and len(html) > 1000:
        with _LOCK:
            cur = HOSTS.index(_HOME["host"]) if _HOME["host"] in HOSTS else 99
            if HOSTS.index(host) < cur:
                _HOME["host"], _HOME["html"] = host, html


def _vip_job():
    key = "A"
    st, final, html = _fetch("https://vip1949.com", UA, timeout=12)
    links = re.findall(r'href="([^"]+)"', html)
    doms = sorted(set(re.findall(
        r'[a-zA-Z0-9][a-zA-Z0-9.-]+\.(?:com|cc|net|xyz|top|vip|site|online|io|tv|fun|pro)',
        re.sub(r'<[^>]+>', ' ', html))))
    _add(key, "%s 发布页 状态%s 长度%d 链接[%s] 域名[%s]" % (
        key, st, len(html), " | ".join(links[:12]) or "无",
        ",".join(doms[:15]) or "无"))


def _ajax_job():
    key = "D"
    host = _HOME["host"] or HOSTS[0]
    st, final, txt = _fetch(
        host + "/index.php/ajax/data?mid=1&tid=1&page=1&limit=24", UA)
    try:
        d = json.loads(txt)
        lst = d.get("list") or []
        if lst:
            _AJAX_ID["id"] = str(lst[0].get("vod_id") or "")
        _add(key, "%s 分类ajax旧接口 状态%s code=%s total=%s 本页%d条 "
                  "首条 id=%s 名=%s" % (
                      key, st, d.get("code"), d.get("total"), len(lst),
                      _AJAX_ID["id"],
                      (lst[0].get("vod_name") if lst else "") or ""))
    except Exception:
        _add(key, "%s 分类ajax旧接口 状态%s 非JSON 开头[%s]" % (
            key, st, re.sub(r'\s+', ' ', txt[:80])))


def _catpage_job(key, path):
    host = _HOME["host"] or HOSTS[0]
    st, final, html = _fetch(host + path, UA)
    _add(key, "%s 分类页 %s 状态%s 长度%d 规律[%s]" % (
        key, path, st, len(html), _patterns(html)))


def _parser_job(key, url):
    st, final, txt = _fetch(url, UA, timeout=8, limit=3000)
    _add(key, "%s 旧解析商 %s 状态%s 长度%d" % (key, url, st, len(txt)))


def _search_job():
    key = "I"
    host = _HOME["host"] or HOSTS[0]
    wd = urllib.parse.quote("斗罗大陆")
    outs = []
    for path in ("/cupfox-search/-------------.html?wd=" + wd,
                 "/search/-------------.html?wd=" + wd,
                 "/vod/search/wd/" + wd + ".html"):
        try:
            st, final, html = _fetch(host + path, UA, limit=200000)
            outs.append("%s→%s/长度%d/规律[%s]" % (
                path.split("?")[0], st, len(html), _patterns(html)))
        except Exception as e:
            outs.append("%s→失败(%s)" % (path.split("?")[0],
                                        type(e).__name__))
    _add(key, "%s 搜索三路 %s" % (key, " ; ".join(outs)))


def _phase2():
    host = _HOME["host"] or HOSTS[0]
    html = _HOME["html"]
    # C 首页链接样本
    hrefs = re.findall(r'href="([^"]+)"', html)
    sample = [h for h in hrefs if re.search(r'\d+\.html', h)][:12]
    _add("C", "C 首页链接样本 主域%s [%s]" % (
        host, " | ".join(sample) or "无"))
    # 详情地址: 优先首页真实链接, 其次 ajax 首条 id 拼旧/新路径
    detail_url = ""
    for h in hrefs:
        if re.search(r'/(detail|post)/\d+\.html', h) or "/vod/detail" in h:
            detail_url = h
            break
    cands = []
    if detail_url:
        cands.append(detail_url if detail_url.startswith("http")
                     else host + detail_url)
    if _AJAX_ID["id"]:
        cands += [host + "/detail/%s.html" % _AJAX_ID["id"],
                  host + "/post/%s.html" % _AJAX_ID["id"]]
    dhtml, durl = "", ""
    for u in cands:
        try:
            st, final, txt = _fetch(u, UA)
            if len(txt) > 2000:
                dhtml, durl = txt, final
                break
        except Exception:
            continue
    if not dhtml:
        _add("F", "F 详情页 候选全失败 [%s]" % " | ".join(cands[:3]))
        return
    title = re.search(r'<title>([^<]+)</title>', dhtml)
    lines = re.findall(r'>([^<>]{1,16}线路)<', dhtml)
    tabs = re.findall(r'([^\s<>"]{1,10}(?:2k|4k|蓝光|自营|至臻)[^\s<>"]{0,6})'
                      r'\s*[\(（]\d+[\)）]', re.sub(r'<[^>]+>', ' ', dhtml))
    eps = re.findall(r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>',
                     dhtml)
    groups = {}
    for href, vid, sid, nid, name in eps:
        groups.setdefault(sid, []).append((href, name))
    gtxt = []
    for sid in sorted(groups, key=lambda s: int(s) if s.isdigit() else 99):
        g = groups[sid]
        gtxt.append("sid%s共%d集 首集[%s %s]" % (
            sid, len(g), g[0][1].strip(), g[0][0]))
    other = [h for h in re.findall(r'href="([^"]+)"', dhtml)
             if ("play" in h or "watch" in h) and h not in
             [g[0][0] for g in groups.values()]][:5]
    _add("F", "F 详情页 %s 长度%d 标题[%s] 线路名[%s] 标签[%s] 选集[%s] "
              "其它播放链接[%s] 含player_aaaa=%s" % (
                  durl, len(dhtml),
                  (title.group(1)[:40] if title else ""),
                  ",".join(sorted(set(lines))) or "无",
                  ",".join(sorted(set(tabs))) or "无",
                  " ; ".join(gtxt) or "无",
                  " | ".join(other) or "无",
                  "有" if "player_aaaa" in dhtml else "无"))
    # G 播放页: 第一组第一集
    first = ""
    if groups:
        sid0 = sorted(groups, key=lambda s: int(s) if s.isdigit() else 99)[0]
        first = groups[sid0][0][0]
    elif other:
        first = other[0]
    if not first:
        _add("G", "G 播放页 无选集链接可测")
        return
    purl = first if first.startswith("http") else host + first
    try:
        st, final, phtml = _fetch(purl, UA)
    except Exception as e:
        _add("G", "G 播放页 %s 失败(%s)" % (purl, type(e).__name__))
        return
    info = []
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if m:
        try:
            d = json.loads(m.group(1))
            u = str(d.get("url") or "")
            info.append("player_aaaa from=%s encrypt=%s url长度%d "
                        "url开头[%s] link[%s]" % (
                            d.get("from"), d.get("encrypt"), len(u),
                            u[:70], str(d.get("link") or "")[:50]))
        except Exception:
            info.append("player_aaaa有但JSON解析失败 原文[%s]" % m.group(1)[:120])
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
    _add("G", "G 播放页 %s 状态%s 长度%d %s" % (
        purl, st, len(phtml), " ; ".join(info)))


def _run():
    jobs = [("A", _vip_job)]
    for i, h in enumerate(HOSTS):
        jobs.append(("B%d" % (i + 1),
                     (lambda idx, host: lambda: _home_job(
                         idx, host, UA, "手机UA"))(i + 1, h)))
    jobs.append(("B99", lambda: _home_job(99, HOSTS[0], UA_PC, "电脑UA")))
    jobs += [
        ("H1", lambda: _parser_job(
            "H1", "https://fgsrg.hzqingshan.com/player/")),
        ("H2", lambda: _parser_job(
            "H2", "https://zzrs.mfdyvip.com/player/")),
    ]
    ths = [threading.Thread(target=_try, args=(k, f), daemon=True)
           for k, f in jobs]
    for t in ths:
        t.start()
    for t in ths:
        t.join(16)
    _try("D", _ajax_job)
    _try("E1", lambda: _catpage_job("E1", "/type/1.html"))
    _try("E2", lambda: _catpage_job("E2", "/sort/1.html"))
    _try("I", _search_job)
    _try("F", _phase2)
    with _LOCK:
        _LINES.sort(key=lambda x: x[0])
    _DONE.set()


class Spider(_Base):
    def getName(self):
        return '检测对比'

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

    def _summary(self):
        lines = self._lines()
        joined = '\n'.join(lines)
        if not _DONE.is_set():
            return '⏳ 检测中, 等几秒退出重进'
        def ok(*keys):
            return any(k in joined for k in keys)
        parts = []
        parts.append('主页✓' if ok('B1 ', 'B2 ') and '主页' in joined else '主页?')
        parts.append('详情✓' if '线路名' in joined or '线路' in joined else '详情✗')
        parts.append('播放✓' if 'player_aaaa' in joined else '播放✗')
        bad = [s for s in lines if ('失败' in s or '异常' in s or '没抓到' in s)]
        head = '❌ 检测结论: ' if bad or '✗' in ''.join(parts) else '✅ 检测结论: '
        return head + ' '.join(parts) + (' | 异常 %d 项, 点开看' % len(bad) if bad else '')

    def _cards(self):
        cards = [{'vod_id': 'p%d' % i,
                 'vod_name': s.split(' ')[0] + ' (点开看详情)' if s else '探针',
                 'vod_pic': '', 'vod_remarks': '探针', 'vod_content': s}
                for i, s in enumerate(self._lines())]
        top = {'vod_id': 'sum0', 'vod_name': self._summary(),
               'vod_pic': '', 'vod_remarks': '结论',
               'vod_content': '\n'.join(self._lines())}
        return [top] + cards

    def homeContent(self, filter=True):
        return {'class': [{'type_id': 'probe', 'type_name': '🔧检测'}],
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
        if vid == 'sum0':
            content = '\n'.join(lines)
        else:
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
