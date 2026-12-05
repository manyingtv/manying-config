# -*- coding: utf-8 -*-
"""
追剧兔影视 (zhuijutu) TVBox Python 爬虫 (type=3)
站点: https://zhuijutu.com  (备域名 https://zhuijutu.cc, 同站同版)

自研模板的服务端渲染站, 没有用采集接口, 靠抓网页干活:
  - 首页:     / (精选/热播分区卡片)
  - 分类:     /filter?channel=<频道>&type=&area=&year=&sort=hot&page=<页>
              频道 1=电视剧 2=电影 3=动漫 4=综艺 5=短剧, 每页 12 条
  - 详情:     /detail/<id>.html, 线路是 source-panel 面板, 分集是
              /vodplay/<id>-<线路>-<集号>.html 链接 (集号 1 起)
  - 播放:     播放页的 play-router.js 异步请求站方接口取直链:
              GET /api/play-url?vodId=<id>&playFrom=<线路>&index=<集号>
              返回 {"mode":"native","code":200,"url":"...m3u8"},
              index 与播放页地址里的集号一致 (1 起, index=0 返回 500);
              本源 playerContent 直接调这个接口, 不抓播放页。
  - 搜索:     /search?keyword=<关键词> (search-item 条目)

线路排序 (2026-11-14 云端跨洋实测起播综合):
  极速 jsm3u8 列表最快排第一, qq 第二, covip 第三, 暴风 bfzym3u8 最后;
  没见过的线路按站方原顺序附在后面, 全部保留不丢线。

注意事项:
  - 直链返回只带 UA 不带 Referer (柠檬 v1.3 教训: 带站点 Referer
    会被分片 CDN 按防盗链拒绝)。
  - qq/covip 线的 m3u8 带 auth_key 签名且绑请求网络, 必须盒子端
    现取现播 (本源就是每次点播现调接口, 没问题)。

域名在 HOSTS 列表里增删即可, 运行时自动探测/失败自动切换。

【修复版改动】针对「有分类没资源 / 播不了」:
  1) 多域名自动探测 + 请求失败自动切站 (主站挂了不用手动改 HOST)
  2) 卡片解析加通用兜底: 站方改 class / 换路径词也不会整页空
  3) 分类空结果自动试精简参数; 详情线路加全页扫描兜底 (不丢集数)
  4) 播放接口多路径兜底, 全失败回退嗅探且跟随当前可用域名
  5) 详情页简介写入 6 行合体诊断: 列表/域名/线路/播放/HTTP 一眼定位
  —— 播不了时停在详情页截图发维护者即可, 不用看日志。
"""
import gzip
import json
import re
import sys
import socket
import time
import threading
import urllib.parse
import urllib.request

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:  # 本地调试时没有 TVBox 环境
    class BaseSpider(object):
        def log(self, msg):
            print(msg)

# ================= CONFIG: 协议变了只改这里 =================
HOST = 'https://zhuijutu.com'  # 默认前缀（调用处不用改，_fetch_text 会自动换成当前可用域名）
HOSTS = [                       # 启动时/失败时自动探测切换，可自行增删
    'https://zhuijutu.com',
    'https://www.zhuijutu.com',
    'https://zhuijutu.cc',
    'https://www.zhuijutu.cc',
]
UA = ('Mozilla/5.0 (Linux; Android 11; M2007J3SC Build/RKQ1.200826.002; wv) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 '
      'Chrome/77.0.3865.120 MQQBrowser/6.2 TBS/045714 Mobile Safari/537.36')
HEADER = {'User-Agent': UA, 'Referer': HOST + '/',
          'Accept-Encoding': 'gzip'}

CLASSES = [
    ('1', '电视剧'), ('2', '电影'), ('3', '动漫'),
    ('4', '综艺'), ('5', '短剧'),
]

# 线路默认顺序: 标识越靠前越先播; 不在表里的按站方原顺序附后
FROM_ORDER = {'jsm3u8': 0, 'qq': 1, 'covip': 2, 'bfzym3u8': 3}
FROM_NAME = {
    'jsm3u8': '极速线路',
    'qq': '腾讯线路',
    'covip': '自建线路',
    'bfzym3u8': '暴风线路',
}
# ===========================================================


# ==================== 诊断面板（写进详情页简介，截图即可排错） ====================
class Diag(object):
    """咕噜式连通计数 + 懂片帝式排错明细，合体 6 行。
    「有分类没资源」时看第2行「列表」就知道是哪一步空了。"""
    _lock = threading.Lock()
    handshake = '未握手'      # 能否连到站（probe 成功=成功）
    boot = '未上报'           # 是否成功拉到过网页/JSON
    line_total = 0            # 累计解析出的线路数
    parse_total = 0           # 累计播放解析成功数
    home_n = cat_n = search_n = 0   # 首页/分类/搜索 最近一次返回条数
    host = ''
    api_path = '/api/play-url'
    play_ok = 0
    play_fail = 0
    sniff = 0                 # 回退到播放页嗅探次数
    last_http = ''
    last_err = ''
    events = []

    @classmethod
    def log(cls, msg):
        with cls._lock:
            cls.events.insert(0, '%s %s' % (time.strftime('%H:%M:%S'), msg))
            del cls.events[6:]

    @classmethod
    def set_conn(cls, ok, host='', http='', err=''):
        with cls._lock:
            if ok:
                cls.handshake = '成功'
                cls.boot = '成功'
            if host:
                cls.host = host
            if http:
                cls.last_http = http
            if err:
                cls.last_err = err[:60]

    @classmethod
    def set_fail(cls, http='', err=''):
        with cls._lock:
            cls.handshake = '失败'
            if http:
                cls.last_http = http
            if err:
                cls.last_err = err[:60]

    @classmethod
    def add_lines(cls, n):
        with cls._lock:
            cls.line_total += (n or 0)

    @classmethod
    def add_parse(cls, ok=True):
        with cls._lock:
            if ok:
                cls.parse_total += 1
                cls.play_ok += 1
            else:
                cls.play_fail += 1

    @classmethod
    def summary(cls):
        with cls._lock:
            L = ['【诊断】']
            # 第1行（咕噜式）：握手 + boot + 线路/解析计数
            L.append('握手:%s | boot:%s | 线路%d个/解析%d个'
                     % (cls.handshake, cls.boot, cls.line_total, cls.parse_total))
            # 第2行（关键）：三个入口各返回几条 —— 「有分类没资源」一眼定位
            L.append('列表:首页%d 分类%d 搜索%d(条)'
                     % (cls.home_n, cls.cat_n, cls.search_n))
            # 第3行：当前域名 + 播放接口
            L.append('域名:%s | 接口:%s' % (cls.host or '未连接', cls.api_path))
            # 第4行：播放成败 + 回退嗅探
            L.append('播放:成功%d 失败%d | 回源:%d'
                     % (cls.play_ok, cls.play_fail, cls.sniff))
            # 第5行：最近一次 HTTP / 错误原话
            if cls.last_http or cls.last_err:
                L.append('最近:%s %s' % (cls.last_http, cls.last_err[:40]))
            # 第6行：最新事件
            if cls.events:
                L.append('事件:%s' % cls.events[0])
            return '\n'.join(L)


def _strip(s):
    txt = re.sub(r'<[^>]+>', ' ', s or '')
    txt = txt.replace('&nbsp;', ' ')
    return re.sub(r'\s+', ' ', txt).strip()



# ================= 自检(分类版) =================
_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_check_host(u):
    from urllib.parse import urlparse
    p = urlparse(u if "://" in u else "http://" + u)
    host = p.hostname or ""
    port = p.port or (443 if p.scheme == "https" else 80)
    s = socket.create_connection((host, port), timeout=6)
    s.close()
    return "%s:%d" % (host, port)


def _jc_run(sp):
    lines = []

    def add(t):
        lines.append(t)

    # 1) 域名连通
    try:
        hosts = list(dict.fromkeys([getattr(sp, "host", "") or HOST] + list(HOSTS)))
    except Exception:
        hosts = []
    for u in hosts:
        if not u:
            continue
        try:
            hp = _jc_check_host(u)
            add("✅ 域名连通: %s 能连上" % hp)
        except Exception as e:
            add("❌ 域名连通: %s (%s)" % (u, str(e)[:60]))
    # 2) 分类表
    cls = []
    try:
        home = sp.homeContent(False)
        cls = [c for c in (home.get("class") or [])
               if str(c.get("type_id")) != "jc"]
        if cls:
            add("✅ 分类表: %d 个分类" % len(cls))
        else:
            add("❌ 分类表: 没取到分类")
    except Exception as e:
        add("❌ 分类表: " + str(e)[:100])
    # 3) 分类片单
    vids = []
    if cls:
        tid = str(cls[0].get("type_id"))
        tname = cls[0].get("type_name", "")
        try:
            cat = sp.categoryContent(tid, "1", False, None)
            vids = cat.get("list") or []
            if vids:
                add("✅ 分类片单: 「%s」第1页 %d 条" % (tname, len(vids)))
            else:
                add("❌ 分类片单: 「%s」第1页没取到" % tname)
        except Exception as e:
            add("❌ 分类片单: " + str(e)[:100])
    else:
        add("❌ 分类片单: 无分类可测")
    # 4) 详情
    det = None
    if vids:
        vid = str(vids[0].get("vod_id") or "")
        vname = vids[0].get("vod_name", "")
        try:
            d = sp.detailContent([vid])
            dl = d.get("list") or []
            if dl and (dl[0].get("vod_play_url") or dl[0].get("vod_play_from")):
                det = dl[0]
                add("✅ 详情: 《%s》有播放线路" % vname)
            else:
                add("❌ 详情: 《%s》没取到线路" % vname)
        except Exception as e:
            add("❌ 详情: " + str(e)[:100])
    else:
        add("❌ 详情: 无片单可测")
    # 5) 播放
    if det:
        try:
            fu = det.get("vod_play_url", "") or ""
            first = fu.split("#")[0]
            ep = first.split("$", 1)[1] if "$" in first else first
            flag = (det.get("vod_play_from", "") or "").split("$$$")[0]
            pr = sp.playerContent(flag, ep, None)
            u = (pr.get("url") or "") if isinstance(pr, dict) else ""
            if u:
                add("✅ 播放: 第一线第一集取到地址")
            else:
                msg = str(pr.get("msg", ""))[:60] if isinstance(pr, dict) else ""
                add("❌ 播放: 第一线第一集没取到" + (": " + msg if msg else ""))
        except Exception as e:
            add("❌ 播放: " + str(e)[:100])
    else:
        add("❌ 播放: 无详情可测")
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    threading.Thread(target=_jc_run, args=(sp,), daemon=True).start()


class Spider(BaseSpider):
    host = HOST
    _host_lock = threading.Lock()

    def getName(self):
        return '追剧兔影视'

    def init(self, extend=''):
        # 允许配置里指定域名：{"host":"https://xxx"}
        ext = {}
        if isinstance(extend, str) and extend.strip():
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        elif isinstance(extend, dict):
            ext = extend
        if ext.get('host'):
            self.host = str(ext['host']).rstrip('/')
        self._probe_hosts()

    def _probe_hosts(self):
        """启动时依次探测候选域名，谁能返回正常 HTML 就用谁。"""
        for h in [self.host] + [x for x in HOSTS if x != self.host]:
            try:
                hdr = dict(HEADER)
                hdr['Referer'] = h + '/'
                req = urllib.request.Request(h + '/', headers=hdr)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    body = resp.read()
                    if resp.headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    txt = body.decode('utf-8', 'ignore')
                    low = txt.lower()
                    if resp.status == 200 and ('<html' in low or '<div' in low or '<a ' in low):
                        with self._host_lock:
                            self.host = h
                        Diag.set_conn(True, host=h, http='200 GET /')
                        Diag.log('握手成功 %s' % h.split('//')[-1])
                        return True
                    Diag.set_fail(http='%s GET /' % resp.status, err=txt[:60])
            except Exception as e:
                Diag.set_fail(http='probe %s' % h.split('//')[-1], err=str(e))
                continue
        Diag.log('全部域名探测失败')
        return False

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return ('.m3u8' in u or '.mp4' in u or '.mkv' in u
                or '.ts' in u or '.flv' in u)

    def manualVideoCheck(self):
        return False

    # ---------- 基础请求（域名自愈） ----------
    @staticmethod
    def _short(u):
        try:
            p = urllib.parse.urlparse(u)
            return p.path + (('?' + p.query) if p.query else '')
        except Exception:
            return str(u)[-60:]

    def _fetch_text(self, url, data=None, tries=2):
        """所有调用处都用 HOST 拼 URL；这里剥离成纯路径，按候选域名逐个试。
        当前域名挂了会自动切到能用的那个，并把 self.host 固定下来。"""
        suffix = url[len(HOST):] if url.startswith(HOST) else None
        last = None
        for h in [self.host] + [x for x in HOSTS if x != self.host]:
            real = (h + suffix) if suffix is not None else url
            for _ in range(tries):
                try:
                    hdr = dict(HEADER)
                    hdr['Referer'] = h + '/'
                    req = urllib.request.Request(real, data=data, headers=hdr)
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        body = resp.read()
                        if resp.headers.get('Content-Encoding') == 'gzip':
                            body = gzip.decompress(body)
                        txt = body.decode('utf-8', 'ignore')
                        if h != self.host:
                            with self._host_lock:
                                self.host = h
                            Diag.log('自动切域名 -> %s' % h.split('//')[-1])
                        Diag.set_conn(True, host=h,
                                      http='%s GET %s' % (resp.status, self._short(real)))
                        return txt
                except Exception as e:
                    last = e
                    Diag.set_fail(http='ERR %s' % self._short(real), err=str(e))
                    time.sleep(0.5)
        Diag.log('请求失败 %s' % self._short(url))
        raise last

    def _fetch_json(self, url):
        txt = self._fetch_text(url)
        return json.loads(txt)

    # ---------- 列表解析 ----------
    def _parse_cards(self, html):
        """卡片列表(首页/分类共用)。站方若改了 class 名，原正则会全空，
        所以加一套「任意指向 /detail/<id>.html 的锚点」通用兜底。"""
        vods = []
        seen = set()
        # —— 原版结构（未改版时最准）——
        pat = re.compile(
            r'<a href="/detail/(\d+)\.html"[^>]*>\s*<div class="vod-card">'
            r'(.*?)</div>\s*</a>', re.S)
        for m in pat.finditer(html):
            vid, inner = m.group(1), m.group(2)
            if vid in seen:
                continue
            t = re.search(r'class="vod-title[^"]*">([^<]*)<', inner)
            if not t or not t.group(1).strip():
                continue
            seen.add(vid)
            p = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', inner)
            vods.append({'vod_id': vid, 'vod_name': t.group(1).strip(),
                         'vod_pic': p.group(1) if p else '', 'vod_remarks': ''})
        if vods:
            return vods
        # —— 通用兜底：改模板 / 绝对路径 / 换路径词 都能抠出来 ——
        pat2 = re.compile(
            r'<a\s[^>]*href="[^"]*?/(?:detail|vod|movie|info)/(\d+)\.html"'
            r'[^>]*>(.*?)</a>', re.S | re.I)
        for m in pat2.finditer(html):
            vid, block = m.group(1), m.group(2)
            if vid in seen:
                continue
            t = re.search(r'class="[^"]*(?:title|name)[^"]*"[^>]*>\s*([^<]{1,60})<',
                          block, re.I)
            if not t:
                t = re.search(r'<img[^>]+alt="([^"]{1,60})"', block, re.I)
            name = t.group(1).strip() if t else _strip(block)[:40]
            if not name or name.lower().startswith('http'):
                continue
            seen.add(vid)
            p = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"',
                          block, re.I)
            vods.append({'vod_id': vid, 'vod_name': name,
                         'vod_pic': p.group(1) if p else '', 'vod_remarks': ''})
        return vods

    def _parse_search(self, html):
        """搜索结果条目: <div class="search-item"> 海报锚点 +
        class="search-item-title" 的片名锚点, 两者都指向 /detail/<id>"""
        vods = []
        seen = set()
        pat = re.compile(
            r'<a href="/detail/(\d+)\.html" class="search-item-poster">'
            r'\s*<img[^>]+src="([^"]+)"', re.S)
        pics = {}
        for m in pat.finditer(html):
            pics[m.group(1)] = m.group(2)
        pat2 = re.compile(
            r'<a href="/detail/(\d+)\.html" class="search-item-title[^"]*">'
            r'([^<]*)</a>')
        for m in pat2.finditer(html):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            vods.append({
                'vod_id': vid,
                'vod_name': m.group(2).strip(),
                'vod_pic': pics.get(vid, ''),
                'vod_remarks': '',
            })
        return vods

    # ---------- 首页 ----------
    def homeContent(self, filter):
        try: _jc_start(self)
        except Exception: pass
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in CLASSES]
        return {'class': [{'type_id': 'jc', 'type_name': '🔧检测'}] + classes, 'filters': {}}

    def homeVideoContent(self):
        try:
            html = self._fetch_text(HOST + '/')
            vods = self._parse_cards(html)
            Diag.home_n = len(vods)
            Diag.log('首页返回%d条' % len(vods))
            return {'list': vods}
        except Exception as e:
            self.log('追剧兔 homeVideo 失败: %s' % e)
            Diag.home_n = 0
            Diag.log('首页失败 %s' % str(e)[:40])
            return {'list': []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        pg = int(pg) if str(pg).isdigit() else 1
        # 站方若改了 filter 参数，用精简参数再试（「有分类没资源」常见原因）
        urls = [
            '%s/filter?channel=%s&type=&area=&year=&sort=hot&page=%d' % (HOST, tid, pg),
            '%s/filter?channel=%s&page=%d' % (HOST, tid, pg),
        ]
        html = ''
        for u in urls:
            try:
                html = self._fetch_text(u)
                if html:
                    break
            except Exception as e:
                self.log('追剧兔 category 失败: %s' % e)
        if not html:
            Diag.cat_n = 0
            Diag.log('分类%s 无响应' % tid)
            return {'list': [], 'page': pg, 'pagecount': 1,
                    'limit': 0, 'total': 0}
        vods = self._parse_cards(html)
        if not vods and len(urls) > 1:
            try:
                h2 = self._fetch_text(urls[1])
                vods = self._parse_cards(h2)
                if vods:
                    html = h2
                    Diag.log('分类备用参数命中')
            except Exception:
                pass
        Diag.cat_n = len(vods)
        Diag.log('分类%s 返回%d条' % (tid, len(vods)))
        pagecount = pg
        for m in re.finditer(r'[?&]page=(\d+)', html.replace('&amp;', '&')):
            pagecount = max(pagecount, int(m.group(1)))
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': len(vods), 'total': pagecount * max(len(vods), 1)}

    # ---------- 详情 ----------
    def _meta_field(self, html, label):
        m = re.search(r'<span class="meta-label">' + re.escape(label)
                      + r'[:：]</span>\s*<span class="meta-value">(.*?)'
                      r'</span>', html, re.S)
        return _strip(m.group(1)) if m else ''

    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "追剧兔检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        vid = str(ids[0])
        url = HOST + '/detail/' + vid + '.html'
        try:
            html = self._fetch_text(url)
        except Exception as e:
            self.log('追剧兔 detail 失败: %s' % e)
            return {'list': []}
        name = ''
        m = re.search(r'<h1 class="detail-title">([^<]*)</h1>', html)
        if not m:
            m = re.search(r'《([^》]+)》', html)
        if m:
            name = m.group(1).strip()
        pic = ''
        m = re.search(r'<meta property="og:image" content="([^"]*)"', html)
        if not m:
            m = re.search(r'class="detail-poster-wrapper">\s*<img[^>]+'
                          r'src="([^"]+)"', html, re.S)
        if m:
            pic = m.group(1)
        actor = self._meta_field(html, '主演')
        director = self._meta_field(html, '导演')
        year = self._meta_field(html, '年份')
        remarks = self._meta_field(html, '备注')
        content = ''
        m = re.search(r'<div class="synopsis-content[^"]*">(.*?)</div>',
                      html, re.S)
        if m:
            content = _strip(m.group(1))
        if not content:
            m = re.search(r'<meta name="description" content="([^"]*)"',
                          html)
            if m:
                content = m.group(1).strip()

        # 线路标签 (与面板同序): data-target="source-N" + 标签文案
        tabs = {}
        for m in re.finditer(
                r'data-target="(source-\d+)"[^>]*>([^<]+)</button>', html):
            tabs[m.group(1)] = m.group(2).strip()

        # 线路面板: 按 class="source-panel" 切块, 每块里抠分集锚点
        lines = []  # (from标识, 集列表[(序号, 集名)])
        starts = [m.start() for m in
                  re.finditer(r'class="source-panel"', html)]
        panel_ids = re.findall(
            r'class="source-panel"\s+id="(source-\d+)"', html)
        ep_pat = re.compile(
            r'<a href="/vodplay/%s-([A-Za-z0-9]+)-(\d+)\.html"[^>]*>'
            r'([^<]*)</a>' % re.escape(vid))
        for i, s in enumerate(starts):
            end = starts[i + 1] if i + 1 < len(starts) else len(html)
            chunk = html[s:end]
            eps = {}
            frm = ''
            for m in ep_pat.finditer(chunk):
                frm = frm or m.group(1)
                idx = int(m.group(2))
                ep_name = m.group(3).strip()
                if not ep_name:
                    ep_name = '第%d集' % idx
                elif ep_name.isdigit():
                    ep_name = '第%s集' % ep_name
                eps[idx] = ep_name
            if frm and eps:
                pid = panel_ids[i] if i < len(panel_ids) else ''
                label = tabs.get(pid, '')
                lines.append((frm, label, sorted(eps.items())))

        # 兜底：站方改了 source-panel 的 class / 换了播放页路径时，
        # 全页扫 /vodplay|/play 锚点按线路标识分组，保证不丢集数。
        if not lines:
            grouped = {}
            ep_any = re.compile(
                r'/(?:vodplay|play)/%s-([A-Za-z0-9]+)-(\d+)\.html[^>]*>([^<]*)</a>'
                % re.escape(vid), re.S)
            for m in ep_any.finditer(html):
                frm, idx, nm = m.group(1), int(m.group(2)), m.group(3).strip()
                if not nm:
                    nm = '第%d集' % idx
                elif nm.isdigit():
                    nm = '第%s集' % nm
                grouped.setdefault(frm, {})[idx] = nm
            for frm, eps in grouped.items():
                lines.append((frm, '', sorted(eps.items())))
            if lines:
                Diag.log('线路用全局兜底抠出%d条' % len(lines))
        Diag.add_lines(len(lines))
        Diag.log('详情%s 线路%d条' % (vid, len(lines)))

        # 按既定顺序排线: 极速 > 腾讯 > 自建 > 暴风 > 其余(站方原序)
        order = sorted(range(len(lines)),
                       key=lambda i: (FROM_ORDER.get(lines[i][0], 99), i))
        play_from = []
        play_url = []
        for i in order:
            frm, label, eps = lines[i]
            disp = FROM_NAME.get(frm) or label or frm
            play_from.append(disp)
            play_url.append('#'.join(
                '%s$%s|%s|%d' % (nm, vid, frm, idx) for idx, nm in eps))
        if not play_url:
            play_from = ['默认线路']
            play_url = ['']
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_year': year,
            'vod_actor': actor,
            'vod_director': director,
            'vod_remarks': remarks,
            'vod_content': ((content + '\n\n') if content else '') + Diag.summary(),
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_url),
        }
        return {'list': [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg=1):
        url = HOST + '/search?keyword=' + urllib.parse.quote(str(key))
        vods = []
        try:
            html = self._fetch_text(url)
            vods = self._parse_search(html)
            if not vods:
                vods = self._parse_cards(html)
        except Exception as e:
            self.log('追剧兔 search 失败: %s' % e)
        Diag.search_n = len(vods)
        Diag.log('搜索「%s」返回%d条' % (str(key)[:10], len(vods)))
        return {'list': vods, 'page': int(pg) if str(pg).isdigit() else 1}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        if str(id or '').startswith('jc'):
            return {'parse': 0, 'url': '', 'header': HEADER,
                    'msg': '这是检测结果，不是播放地址'}
        vid = frm = ''
        idx = 0
        s = str(id)
        m = re.search(r'/(?:vodplay|play)/(\d+)-([A-Za-z0-9]+)-(\d+)\.html', s)
        if m:
            vid, frm, idx = m.group(1), m.group(2), int(m.group(3))
        else:
            parts = s.split('|')
            if len(parts) == 3 and parts[2].isdigit():
                vid, frm, idx = parts[0], parts[1], int(parts[2])
        if not vid:
            Diag.sniff += 1
            Diag.log('认不出id 回退嗅探')
            return {'parse': 1, 'jx': 1, 'url': s, 'header': HEADER}

        # 站方可能改了接口路径或参数名，按常见变体依次试
        q = urllib.parse.quote(frm)
        apis = [
            '%s/api/play-url?vodId=%s&playFrom=%s&index=%d' % (HOST, vid, q, idx),
            '%s/api/play-url?id=%s&from=%s&index=%d' % (HOST, vid, q, idx),
            '%s/api/playurl?vodId=%s&playFrom=%s&index=%d' % (HOST, vid, q, idx),
        ]
        data = None
        for api in apis:
            try:
                d = self._fetch_json(api)
            except Exception as e:
                self.log('追剧兔 play-url 失败: %s' % e)
                continue
            if d and d.get('url') and d.get('code') in (200, 0, '200', None):
                data = d
                Diag.api_path = self._short(api).split('?')[0]
                break
        if data:
            u = str(data['url'])
            if data.get('mode') == 'iframe':
                Diag.add_parse(True)
                Diag.sniff += 1
                Diag.log('iframe 线路 -> 嗅探')
                return {'parse': 1, 'jx': 1, 'url': u,
                        'header': {'User-Agent': UA}}
            # native 直链只带 UA, 不带站点 Referer (柠檬 v1.3 教训)
            header = {'User-Agent': UA}
            extra = data.get('headers')
            if isinstance(extra, dict):
                for k, v in extra.items():
                    header[str(k)] = str(v)
            Diag.add_parse(True)
            Diag.log('播放命中「%s」' % frm)
            return {'parse': 0, 'url': u, 'header': header}

        # 全失败 -> 回退播放页嗅探, 不白屏; 域名跟随当前可用站
        Diag.add_parse(False)
        Diag.sniff += 1
        Diag.log('接口全失败 回退嗅探')
        play_page = '%s/vodplay/%s-%s-%d.html' % (self.host, vid, frm, idx)
        return {'parse': 1, 'jx': 1, 'url': play_page, 'header': HEADER}


# ==================== 离线自检（不联网） ====================
if __name__ == '__main__':
    sp = Spider()          # 不调 init，不联网
    fake_old = ('<a href="/detail/1001.html" class="text-decoration-none">'
                '<div class="vod-card"><img src="/a.jpg">'
                '<p class="vod-title mb-0">旧模板剧</p></div></a>')
    fake_new = ('<a href="/detail/2002.html"><div class="card-new">'
                '<img data-src="/b.jpg" alt="新模板剧">'
                '<span class="movie-name">新模板剧</span></div></a>')
    print('原模板解析:', sp._parse_cards(fake_old))
    print('改版兜底解析:', sp._parse_cards(fake_new))
    Diag.home_n, Diag.cat_n, Diag.search_n = 12, 0, 8
    Diag.set_conn(True, host='https://zhuijutu.com', http='200 GET /')
    Diag.add_lines(4)
    Diag.add_parse(True)
    Diag.log('分类2 返回0条')
    print('--- 诊断示例 ---')
    print(Diag.summary())
