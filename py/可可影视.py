# -*- coding: utf-8 -*-
"""
可可影视 (88yc) TVBox Python 爬虫 (type=3)
站点: https://88yc.cc

标准 MacCMS v10 网页模板站, 没有用采集接口, 靠抓网页干活:
  - 首页/分类: /vodshow/<分类>--------<页>---.html (stui 模板列表)
  - 详情:     /voddetail/<id>.html, 每条线路是一个带
              stui-content__playlist 的面板, 线路名在面板 h3 里,
              分集是 /vodplay/<id>-<源>-<集>.html 链接
  - 播放:     播放页里有 player_aaaa={...} 的 JSON, url 字段就是
              m3u8 直链 (实测 from=bfzym3u8 暴风线), parse=0 直播
  - 搜索:     /vodsearch/<关键词>-------------.html

传输层 (2026-11-29 电视实测修正):
  这站的域名在 TLS 握手层被按 SNI 拦截: 只要握手里带 88yc.cc
  这个名字, 连接就被重置 (Errno 104), 浏览器能过、程序默认
  握手过不去。本文件改走: 先把域名解析成 IP, 直连 IP 做
  【不带 SNI】的 TLS 握手, 再用 Host 头点名要本站内容 ——
  电视实测 HTTP 200 通过。IP 有缓存, 失效时自动重解析。
  另: 这站对不带 gzip 的响应会中途掐断 (详情页只回 24KB
  就断), 请求必须带 Accept-Encoding: gzip 并解压。
  m3u8 直链返回只带 UA 不带 Referer (带站点 Referer 会被
  分片 CDN 按防盗链拒绝)。

协议/域名变了只改下面 CONFIG 即可。
"""
import base64
import gzip
import http.client
import json
import re
import socket
import ssl
import sys
import time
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
HOST = 'https://88yc.cc'
UA = ('Mozilla/5.0 (Linux; Android 11; M2007J3SC Build/RKQ1.200826.002; wv) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 '
      'Chrome/77.0.3865.120 MQQBrowser/6.2 TBS/045714 Mobile Safari/537.36')
HEADER = {'User-Agent': UA, 'Referer': HOST + '/',
          'Accept-Encoding': 'gzip'}

CLASSES = [
    ('1', '电影'), ('2', '电视剧'), ('3', '综艺'), ('4', '动漫'),
    ('20', '短剧'), ('36', '动画片'), ('46', '漫剧'),
]
# ===========================================================


_SITE_HOST = urllib.parse.urlparse(HOST).hostname
_SITE_PORT = 443
_IP_CACHE = {'ips': [], 'ts': 0.0}
_COOKIE = {'v': ''}  # antispider 验证 cookie (2026-12-31 分类页新增)


def _resolve_ips(force=False):
    now = time.time()
    if not force and _IP_CACHE['ips'] and now - _IP_CACHE['ts'] < 300:
        return _IP_CACHE['ips']
    try:
        infos = socket.getaddrinfo(_SITE_HOST, _SITE_PORT,
                                   socket.AF_INET, socket.SOCK_STREAM)
        ips = sorted({i[4][0] for i in infos})
        if ips:
            _IP_CACHE['ips'] = ips
            _IP_CACHE['ts'] = now
    except Exception:
        pass
    return _IP_CACHE['ips']


class _NoSNIConn(http.client.HTTPSConnection):
    """直连 IP、握手不带 SNI 的 HTTPS 连接 (Host 头在请求里点名)。"""

    def connect(self):
        raw = socket.create_connection(
            (self.host, self.port), self.timeout, self.source_address)
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = self._context.wrap_socket(raw, server_hostname=None)


def _fetch_via_ip(ip, path, data):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    conn = _NoSNIConn(ip, _SITE_PORT, timeout=5, context=ctx)
    headers = dict(HEADER)
    headers['Host'] = _SITE_HOST
    if _COOKIE['v']:
        headers['Cookie'] = _COOKIE['v']
    method = 'POST' if data is not None else 'GET'
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    body = resp.read()
    enc = resp.headers.get('Content-Encoding') or ''
    status = resp.status
    conn.close()
    if 'gzip' in enc:
        try:
            body = gzip.decompress(body)
        except Exception:
            pass
    text = body.decode('utf-8', 'ignore')
    if status >= 400 and '_antispider=' not in text:
        raise IOError('HTTP %d' % status)
    return text


class Spider(BaseSpider):
    def getName(self):
        return '可可影视'

    def init(self, extend=''):
        _resolve_ips()
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return ('.m3u8' in u or '.mp4' in u or '.mkv' in u
                or '.ts' in u or '.flv' in u)

    def manualVideoCheck(self):
        return False

    # ---------- 基础请求 ----------
    def _fetch_text(self, url, data=None, tries=2):
        # 2026-12-31: 分类页新增 antispider 验证, 先回一页 JS 让浏览器
        # 设 _antispider cookie 再刷新; 程序照做: 记下 cookie 重拉一次。
        html = self._fetch_text_once(url, data=data, tries=tries)
        m = re.search(r"document\.cookie='(_antispider=[^;']+)", html)
        if m:
            # 同值重发也要重拉一次: 已存 cookie 被拒时服务器重发同值,
            # 旧逻辑不重试直接把验证页当分类页返回 (2027-01-01 修)
            _COOKIE['v'] = m.group(1)
            html = self._fetch_text_once(url, data=data, tries=tries)
        return html

    def _fetch_text_once(self, url, data=None, tries=2):
        """本站走 无SNI 直连 IP 通道; 其它地址退回普通请求。
        IP 失效 (站点换 IP) 时自动重解析再试。"""
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname != _SITE_HOST:
            req = urllib.request.Request(url, data=data, headers=HEADER)
            with urllib.request.urlopen(req, timeout=12) as resp:
                body = resp.read()
                if resp.headers.get('Content-Encoding') == 'gzip':
                    body = gzip.decompress(body)
                return body.decode('utf-8', 'ignore')
        path = parsed.path or '/'
        if parsed.query:
            path += '?' + parsed.query
        last = None
        for attempt in range(tries):
            ips = _resolve_ips(force=(attempt > 0))
            if not ips:
                raise IOError('域名解析失败: %s' % _SITE_HOST)
            for ip in ips:
                try:
                    return _fetch_via_ip(ip, path, data)
                except Exception as e:
                    last = e
            if attempt < tries - 1:
                time.sleep(0.6)
        # 无SNI通道全失败时普通HTTPS兜底一次 (2026-12-29: 站点已上Akamai,
        # 海外/云端无SNI直连IP拿不到本站; 家里无SNI能通时不会走到这里)
        # www 同 IP 同内容: 家里若只拦裸域名 SNI, www 这条能活 (2027-01-01)
        for fb_url in (url.replace('://88yc.cc', '://www.88yc.cc', 1), url):
            try:
                headers = dict(HEADER)
                if _COOKIE['v']:
                    headers['Cookie'] = _COOKIE['v']
                req = urllib.request.Request(fb_url, data=data, headers=headers)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    body = resp.read()
                    if resp.headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    return body.decode('utf-8', 'ignore')
            except urllib.error.HTTPError as e:
                try:
                    body = e.read()
                    if e.headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    text = body.decode('utf-8', 'ignore')
                    if '_antispider=' in text:
                        return text
                except Exception:
                    pass
            except Exception:
                pass
        raise last

    def _parse_list(self, html):
        """解析 stui 模板的条目 (首页/分类/搜索页共用)。
        条目是带 data-original 的拇指图锚点:
        <a ... href="/voddetail/<id>.html" title="片名"
           data-original="海报">...<span class="pic-text ...">备注</span></a>
        """
        vods = []
        seen = set()
        pat = re.compile(
            r'<a\b([^>]*href="/voddetail/(\d+)\.html"[^>]*)>(.*?)</a>',
            re.S)
        for m in pat.finditer(html):
            attrs, vid, inner = m.group(1), m.group(2), m.group(3)
            if 'data-original' not in attrs and \
                    'stui-vodlist__thumb' not in attrs:
                continue
            if vid in seen:
                continue
            seen.add(vid)
            t = re.search(r'title="([^"]*)"', attrs)
            p = re.search(r'data-original="([^"]+)"', attrs)
            if not p:
                p = re.search(r'<img[^>]+src="([^"]+)"', inner)
            r = re.search(r'class="pic-text[^"]*">([^<]*)<', inner)
            name = t.group(1) if t else ''
            remarks = r.group(1).strip() if r else ''
            if remarks == name:
                # 首页轮播位的 pic-text 是片名本身, 不是备注
                remarks = ''
            vods.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': p.group(1) if p else '',
                'vod_remarks': remarks,
            })
        return vods

    # ---------- 首页 ----------
    def homeContent(self, filter):
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in CLASSES]
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        try:
            html = self._fetch_text(HOST + '/')
            return {'list': self._parse_list(html)}
        except Exception as e:
            self.log('可可 homeVideo 失败: %s' % e)
            return {'list': []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        url = '%s/vodshow/%s--------%d---.html' % (HOST, tid, pg)
        try:
            html = self._fetch_text(url)
        except Exception as e:
            self.log('可可 category 失败: %s' % e)
            return {'list': [], 'page': pg, 'pagecount': 1,
                    'limit': 0, 'total': 0}
        vods = self._parse_list(html)
        pagecount = pg
        # 尾页链接 /vodshow/<分类>--------<尾页>---.html
        for m in re.finditer(
                r'href="/vodshow/%s--------(\d+)---\.html"' % re.escape(
                    str(tid)), html):
            pagecount = max(pagecount, int(m.group(1)))
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': len(vods), 'total': pagecount * max(len(vods), 1)}

    # ---------- 详情 ----------
    def _data_field(self, html, label):
        """取 <p class="data"> 里 <span class="text-muted">标签：</span> 后
        的纯文本 (主演/导演等, 值里混着 vodsearch 链接, 剥标签取字)"""
        m = re.search(r'<span class="text-muted">' + label
                      + r'：</span>(.*?)</p>', html, re.S)
        if not m:
            return ''
        txt = re.sub(r'<[^>]+>', ' ', m.group(1))
        txt = txt.replace('&nbsp;', ' ')
        return re.sub(r'\s+', ' ', txt).strip()

    def detailContent(self, ids):
        vid = str(ids[0])
        url = HOST + '/voddetail/' + vid + '.html'
        try:
            html = self._fetch_text(url)
        except Exception as e:
            self.log('可可 detail 失败: %s' % e)
            return {'list': []}
        name = ''
        m = re.search(r'class="stui-content__thumb[^"]*"[^>]*href='
                      r'"/vodplay/[^"]+"[^>]*title="([^"]*)"', html)
        if not m:
            m = re.search(r'《([^》]+)》', html)
        if m:
            name = m.group(1)
        pic = ''
        m = re.search(r'class="stui-content__thumb.*?<img[^>]+'
                      r'data-original="([^"]+)"', html, re.S)
        if m:
            pic = m.group(1)
        remarks = ''
        m = re.search(r'class="stui-content__thumb.*?class="pic-text[^"]*">'
                      r'([^<]*)<', html, re.S)
        if m:
            remarks = m.group(1).strip()
        actor = self._data_field(html, '主演')
        director = self._data_field(html, '导演')
        year = ''
        m = re.search(r'/vodsearch/-{13}(\d{4})\.html', html)
        if m:
            year = m.group(1)
        content = ''
        m = re.search(r'<p class="desc hidden-xs">(.*?)</p>', html, re.S)
        if m:
            txt = re.sub(r'<[^>]+>', '', m.group(1))
            txt = txt.replace('&nbsp;', ' ')
            content = re.sub(r'\s+', ' ', txt)
            content = re.sub(r'^\s*简介[:：]\s*', '', content).strip()

        # 线路: 每条线是一个面板 —— h3 里是线路名, 紧跟的
        # ul.stui-content__playlist 里是分集; 按站方顺序全保留。
        play_from = []
        play_url = []
        pat = re.compile(
            r'<h3 class="title"><img[^>]*/>([^<]*)</h3>(.*?)'
            r'<ul class="stui-content__playlist[^"]*">(.*?)</ul>', re.S)
        for m in pat.finditer(html):
            eps = []
            for href, txt in re.findall(
                    r'<a href="(/vodplay/[^"]+)"[^>]*>([^<]*)</a>',
                    m.group(3)):
                ep_name = txt.strip()
                if ep_name:
                    eps.append(ep_name + '$' + href)
            if eps:
                play_from.append(m.group(1).strip())
                play_url.append('#'.join(eps))
        if not play_url:
            play_from = ['高清云播']
            play_url = ['']
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_year': year,
            'vod_actor': actor,
            'vod_director': director,
            'vod_remarks': remarks,
            'vod_content': content,
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_url),
        }
        return {'list': [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg=1):
        url = (HOST + '/vodsearch/' + urllib.parse.quote(str(key))
               + '-------------.html')
        vods = []
        try:
            html = self._fetch_text(url)
            vods = self._parse_list(html)
        except Exception as e:
            self.log('可可 search 失败: %s' % e)
        return {'list': vods, 'page': int(pg) if str(pg).isdigit() else 1}

    # ---------- 播放 ----------
    def _clean_url(self, u):
        u = u.strip()
        if not u.isascii():  # 地址带中文时转成百分号编码, 播放器才认
            u = urllib.parse.quote(u, safe=':/?#[]@!$&\'()*+,;=%')
        return u

    def playerContent(self, flag, id, vipFlags):
        url = id if str(id).startswith('http') else HOST + str(id)
        found = ''
        try:
            html = self._fetch_text(url)
            m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>',
                          html, re.S)
            if m:
                try:
                    d = json.loads(m.group(1))
                    u = d.get('url') or ''
                    enc = d.get('encrypt')
                    if enc == 1:
                        u = urllib.parse.unquote(u)
                    elif enc == 2:
                        try:
                            u = urllib.parse.unquote(
                                base64.b64decode(u).decode('utf-8'))
                        except Exception:
                            pass
                    if u:
                        found = u
                except Exception:
                    pass
            if not found:
                m = re.search(r'"url"\s*:\s*"(https?://[^"]+?\.m3u8[^"]*)"',
                              html)
                if m:
                    found = m.group(1).replace('\\/', '/')
        except Exception as e:
            self.log('可可 player 失败: %s' % e)
        if found:
            # 直链只带 UA, 不带站点 Referer (柠檬 v1.3 教训)
            return {'parse': 0, 'url': self._clean_url(found),
                    'header': {'User-Agent': UA}}
        # 抠不到直链时回退到播放页嗅探, 不白屏
        return {'parse': 1, 'jx': 1, 'url': url, 'header': HEADER}
