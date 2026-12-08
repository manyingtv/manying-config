# 森林影视 v1.0 · 2026-11-30
# -*- coding: utf-8 -*-
"""
森林影视 TVBox Python 爬虫 (type=3)
站点: https://www.imtlink.com

本站是服务端渲染的网页站, 没有可用的采集接口, 靠抓网页干活:
  - 分类/列表: /vodshow/<拼音分类>-....html (分页在第 8 段)
  - 详情:     /voddetail-<id>.html 解析简介和各线路分集
  - 播放:     /vodplay-<id>-<线路>-<集>.html 里有标准 player JSON,
              url 字段就是 m3u8 明文直链, parse=0 直接播
  - 搜索:     /vodsearch.html?wd=<关键词>

请求必须带下面这个手机 UA。协议/域名变了只改下面配置区即可。
"""

# ================= 配置区: 域名/参数变了只改这里 =================
DOMAINS = [
    'https://www.imtlink.com',
    'https://imtlink.com',
]
HOST = DOMAINS[0]
UA = ('Mozilla/5.0 (Linux; Android 11; M2007J3SC Build/RKQ1.200826.002; wv) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 '
      'Chrome/77.0.3865.120 MQQBrowser/6.2 TBS/045714 Mobile Safari/537.36')
HEADER = {'User-Agent': UA}

# 一级分类 (type 拼音, 名称)
CLASSES = [
    ('dianying', '电影'),
    ('dsj', '电视剧'),
    ('zongyi', '综艺'),
    ('remenduanju', '热门短剧'),
    ('dongman', '动漫'),
    ('tiyusaishi', '体育赛事'),
]

# 已实测失效的线路名 (直链文件 404, 不是网络问题), 详情里直接剔除;
# 哪天恢复了把名字从这里删掉即可。
# 注: 量子资源1 曾因沙箱侧两样本 m3u8 404 被列入, 用户 2026-11-30 晚
# 实证其在真实网络可正常播放, 已移出名单恢复。
LINE_DROP = set()

# 线路出场顺序: 排在前面的先播。按实测可靠性定——
# 蓝光极速 / 备用线路① 沙箱全链验通, 量子资源1 用户真实网络实证可播,
# 其余线路保持页面原序垫后。不在名单里的线路排在名单之后。
LINE_FIRST = ['蓝光极速', '备用线路①', '量子资源1']
# ===============================================================

import base64
import html as html_lib
import json
import re
import sys
import urllib.parse
import urllib.request

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:  # 本地调试时没有 TVBox 环境
    class BaseSpider(object):
        def log(self, msg):
            print(msg)


class Spider(BaseSpider):
    def getName(self):
        return '森林影视'

    def init(self, extend=''):
        pass

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return ('.m3u8' in u or '.mp4' in u or '.mkv' in u
                or '.ts' in u or '.flv' in u)

    def manualVideoCheck(self):
        return False

    # ---------- 基础请求 ----------
    # 全站请求走模块级长连接 (keep-alive): 这站冷连接握手+首字节
    # 要 2 秒上下, 复用连接后只要零点几秒。连接按域名缓存, 跨调用
    # 复用; 断线自动重连重试 1 次; SSL 出问题时本会话改走 urllib
    # 兜底。每步超时约 10 秒, 绝不无限挂着。
    _conns = {}
    _lock = None
    _ka_ok = True

    def _conn_for(self, parts):
        import http.client
        port = parts.port or (443 if parts.scheme == 'https' else 80)
        key = (parts.scheme, parts.hostname, port)
        conn = Spider._conns.get(key)
        if conn is None:
            cls = (http.client.HTTPSConnection
                   if parts.scheme == 'https' else http.client.HTTPConnection)
            conn = cls(parts.hostname, port, timeout=10)
            Spider._conns[key] = conn
        return key, conn

    def _fetch_once(self, url, data):
        parts = urllib.parse.urlparse(url)
        key, conn = self._conn_for(parts)
        path = parts.path or '/'
        if parts.query:
            path += '?' + parts.query
        headers = dict(HEADER)
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        try:
            conn.request('POST' if data is not None else 'GET',
                         path, body=data, headers=headers)
            resp = conn.getresponse()
            body = resp.read()
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            Spider._conns.pop(key, None)
            raise
        if resp.status in (301, 302, 303, 307, 308):
            loc = resp.getheader('Location')
            if loc:
                return self._fetch_text(
                    urllib.parse.urljoin(url, loc),
                    None if resp.status == 303 else data)
        return body.decode('utf-8', 'ignore')

    def _fetch_urllib(self, url, data):
        req = urllib.request.Request(url, data=data, headers=HEADER)
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.read().decode('utf-8', 'ignore')

    def _fetch_text(self, url, data=None):
        import ssl
        import threading
        if Spider._ka_ok:
            if Spider._lock is None:
                Spider._lock = threading.Lock()
            try:
                with Spider._lock:
                    try:
                        return self._fetch_once(url, data)
                    except Exception:
                        # 连接可能已被服务器掐断, 换新连接再试一次
                        return self._fetch_once(url, data)
            except ssl.SSLError:
                # 环境里有代理等中间层时直连会 SSL 报错, 本会话
                # 禁用长连接, 后续全走 urllib 兜底保证可用
                Spider._ka_ok = False
            except Exception:
                pass  # 长连接两次都失败, 落到 urllib 兜底
        return self._fetch_urllib(url, data)

    # ---------- 列表解析 (首页/分类/搜索共用) ----------
    def _parse_list(self, page):
        vods = []
        seen = set()
        for chunk in re.split(r'<li class="col-xs-', page):
            m = re.search(r'href="/voddetail/(\d+)\.html"\s+title="([^"]*)"',
                          chunk)
            if not m:
                continue
            vid, name = m.group(1), m.group(2).strip()
            if vid in seen:
                continue
            seen.add(vid)
            pic = re.search(r'data-original="([^"]+)"', chunk)
            rem = re.search(r'class="item-status[^"]*">([^<]*)<', chunk)
            vods.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': pic.group(1) if pic else '',
                'vod_remarks': rem.group(1).strip() if rem else '',
            })
        return vods

    # ---------- 首页 ----------
    def homeContent(self, filter):
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in CLASSES]
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        try:
            page = self._fetch_text(HOST + '/')
            return {'list': self._parse_list(page)}
        except Exception as e:
            self.log('森林影视 homeVideo 失败: %s' % e)
            return {'list': []}

    # ---------- 分类 ----------
    def _show_url(self, tid, pg):
        # /vodshow/<tid>-<11 段>.html, 分页是第 8 段 (1 起)
        fields = [''] * 11
        if pg and int(pg) > 1:
            fields[7] = str(int(pg))
        return HOST + '/vodshow/' + tid + '-' + '-'.join(fields) + '.html'

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            page = self._fetch_text(self._show_url(tid, pg))
        except Exception as e:
            self.log('森林影视 category 失败: %s' % e)
            return {'list': [], 'page': pg, 'pagecount': 1,
                    'limit': 0, 'total': 0}
        vods = self._parse_list(page)
        pagecount = pg
        for m in re.finditer(
                r'href="/vodshow/' + re.escape(str(tid)) +
                r'-{8}(\d+)-{3}\.html"', page):
            pagecount = max(pagecount, int(m.group(1)))
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': len(vods), 'total': pagecount * max(len(vods), 1)}

    # ---------- 详情 ----------
    def _meta(self, page, label):
        m = re.search(re.escape(label) + r'：(.*?)</span>', page, re.S)
        if not m:
            return ''
        txt = re.sub(r'<[^>]+>', ' ', m.group(1))
        txt = html_lib.unescape(txt).replace('\xa0', ' ')
        txt = re.sub(r'&[a-zA-Z#0-9]+;?', ' ', txt)  # 清残留实体碎片
        return re.sub(r'\s+', ' ', txt).strip()

    def detailContent(self, ids):
        vid = str(ids[0])
        url = HOST + '/voddetail/' + vid + '.html'
        try:
            page = self._fetch_text(url)
        except Exception as e:
            self.log('森林影视 detail 失败: %s' % e)
            return {'list': []}
        name = ''
        m = re.search(r'<title>《([^》]*)》', page)
        if m:
            name = m.group(1)
        # 海报: 元信息块之前最后一个 data-original (后面的都是推荐位)
        anchor = page.find('主演：')
        if anchor < 0:
            anchor = page.find('状态：')
        head = page[:anchor] if anchor > 0 else page
        pics = re.findall(r'data-original="([^"]+)"', head)
        pic = pics[-1] if pics else ''
        content = self._meta(page, '简介')
        # 个别片子的简介区后面混着页面按钮文字, 见标记就截断;
        # 再清掉实体残留的孤立分号, 最后限长。
        for mark in ('立即播放', '手机扫码', '播放列表'):
            cut = content.find(mark)
            if cut > 0:
                content = content[:cut]
        content = re.sub(r'(;\s*){2,}', '', content).strip(' ;')
        if len(content) > 300:
            content = content[:300]

        # 线路: 标签顺序就是页面展示顺序, sid 与名称以标签为准
        # (同一条线路在不同片子里 sid 可能不同, 只认名称分组)
        tabs = re.findall(
            r'data-target="#ewave-playlist-(\d+)"[^>]*>([^<]+)<', page)
        play_from = []
        play_url = []
        for sid, tname in tabs:
            if tname.strip() in LINE_DROP:
                continue
            pm = re.search(
                r'id="ewave-playlist-' + sid + r'"(.*?)(?=id="ewave-playlist-'
                r'|id="ewave-downlist-|</body>)', page, re.S)
            if not pm:
                continue
            eps = []
            for mm in re.finditer(
                    r'href="(/vodplay/' + vid + '-' + sid +
                    r'-(\d+)\.html)"[^>]*>([^<]*)</a>', pm.group(1)):
                eps.append((int(mm.group(2)), mm.group(3).strip(),
                            mm.group(1)))
            eps.sort(key=lambda x: x[0])
            parts = [nm + '$' + href for _, nm, href in eps if nm]
            if parts:
                play_from.append(tname.strip())
                play_url.append('#'.join(parts))
        # 可靠的线路排前面 (其余保持页面原序, sorted 是稳定排序)
        def _rank(nm):
            return LINE_FIRST.index(nm) if nm in LINE_FIRST else len(LINE_FIRST)
        _pairs = sorted(zip(play_from, play_url), key=lambda p: _rank(p[0]))
        play_from = [p[0] for p in _pairs]
        play_url = [p[1] for p in _pairs]
        if not play_url:
            play_from = ['默认']
            play_url = ['']
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_year': self._meta(page, '年份'),
            'vod_area': self._meta(page, '地区'),
            'vod_actor': self._meta(page, '主演'),
            'vod_director': self._meta(page, '导演'),
            'vod_remarks': self._meta(page, '状态'),
            'vod_content': content,
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_url),
        }
        return {'list': [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg=1):
        url = HOST + '/vodsearch.html?wd=' + urllib.parse.quote(str(key))
        vods = []
        try:
            page = self._fetch_text(url)
            vods = self._parse_list(page)
        except Exception as e:
            self.log('森林影视 search 失败: %s' % e)
        return {'list': vods, 'page': int(pg) if str(pg).isdigit() else 1}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        url = id if str(id).startswith('http') else HOST + str(id)
        found = ''
        try:
            page = self._fetch_text(url)
            m = re.search(r'var player_\w+\s*=\s*(\{.*?\})\s*</script>',
                          page, re.S)
            if m:
                try:
                    data = json.loads(m.group(1))
                    found = str(data.get('url') or '')
                    enc = data.get('encrypt')
                    if found and enc in (1, '1'):
                        found = urllib.parse.unquote(found)
                    elif found and enc in (2, '2'):
                        try:
                            found = urllib.parse.unquote(
                                base64.b64decode(found).decode('utf-8',
                                                               'ignore'))
                        except Exception:
                            pass
                except Exception:
                    pass
            if not found:
                m = re.search(r'"url"\s*:\s*"(https?://[^"]+?\.m3u8[^"]*)"',
                              page)
                if m:
                    found = m.group(1).replace('\\/', '/')
        except Exception as e:
            self.log('森林影视 player 失败: %s' % e)
        if found:
            if not found.isascii():
                found = urllib.parse.quote(
                    found, safe=':/?#[]@!$&\'()*+,;=%')
            # 直链不要带站点 Referer: 不少分片 CDN 按 Referer 防盗链,
            # 带了反而 403; 只给 UA。
            return {'parse': 0, 'url': found,
                    'header': {'User-Agent': UA}}
        # 抠不到直链时回退到播放页嗅探, 不白屏
        return {'parse': 1, 'jx': 1, 'url': url, 'header': HEADER}
