# -*- coding: utf-8 -*-
"""
@header({
  searchable: 1,
  filterable: 0,
  quickSearch: 1,
  title: '可可2站网页',
  lang: 'hipy',
})
================================================================================
可可影视 (kkys01.com) 网页版源 — 纯 Python / 标准库, hipy 字典返回。

页面结构 (本站网页):
  首页/频道页/片库页是普通 HTML, 片单卡片 class=v-item;
  片库翻页: /show/{分类}------.html 为第 1 页, /show/{分类}-----3-{页}.html 为后续页;
  详情页: 线路名 class=source-item-label 与选集表 class=episode-list 按顺序一一对应,
          选集链接形如 /play/{id}-{线路}-{集}.html;
  播放页: 播放地址明文写在页面脚本 playSource.src, 为直链 m3u8;
  搜索: /search?k={关键词}&t={令牌}, 令牌从任意已抓页面里的搜索链接提取, 分页加 &page={页}。
站点入口有 cdndefend 校验页: 题面是一个 40 位十六进制串 c, 找 i 使
  SHA1(c+i) 的摘要第 int(c[0],16) 与下一字节为 0xB0 0x0B, 答案 c+i 写入
  cookie cdndefend_js_cookie 即放行; 本文件用 hashlib 自行求解, 无需浏览器。
海报: 页面里是 /vod1/... 相对路径, 拼图片域名即为完整地址; 图片域名会轮换,
  写死现行域名兜底, 并从页面静态域名下 resourceDomainChecker.js 后台自动学现行域名。
每步请求带超时, 失败即返回已有结果, 不无限等待。
================================================================================
"""

# ---------------------------------------------------------------------------
# 域名表 (改域名只改这里)
# ---------------------------------------------------------------------------
HOSTS = [
    'https://www.kkys01.com',
    'https://www.kkys25.com',
    'https://www.kkys26.com',
    'https://kkys25.com',
    'https://kkys26.com',
]
PIC_HOST = 'https://vres.crw279.com'  # 2026-12-29 实拉: 旧 vres.qbhxzmv.cn 已断, 现行此域名裸地址出图
# 海报域名会轮换: 页面静态域名下 resourceDomainChecker.js 里写着现行图片域名,
# 拉到页面后后台学一次 (见 _learn_pic_host), 学到就换, 学不到用上面写死的。

# 不收的线路 (网页端打开是应用专属提示, 拿不到播放地址)
DROP_SOURCES = {'4K'}

import hashlib
import http.client
import re
import threading
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0 Safari/537.36')

CLASSES = [
    {'type_id': '1', 'type_name': '电影'},
    {'type_id': '2', 'type_name': '连续剧'},
    {'type_id': '3', 'type_name': '动漫'},
    {'type_id': '4', 'type_name': '综艺纪录'},
    {'type_id': '6', 'type_name': '短剧'},
]

_TIMEOUT = 18          # 单次请求超时 (秒)
_SOLVE_BUDGET = 8.0    # cdndefend 求解最长耗时 (秒)
_MAX_HOSTS_TRY = 2     # 一次调用最多试几个入口域名


def _strip_tags(html):
    txt = re.sub(r'<[^>]+>', '', html or '')
    return re.sub(r'\s+', ' ', txt).strip()


def _pic(path):
    if not path:
        return ''
    if path.startswith('http'):
        # 旧图片域名 (vres.*) 的绝对地址改拼现行域名, 路径不变
        m = re.match(r'https?://vres\.[^/]+(/.*)', path)
        return PIC_HOST + m.group(1) if m else path
    if path.startswith('/'):
        return PIC_HOST + path
    return PIC_HOST + '/' + path


_pic_learn_started = False


def _learn_pic_host(html):
    """从页面静态域名后台学现行图片域名, 只学一次, 不挡前台。"""
    global _pic_learn_started
    if _pic_learn_started or not html:
        return
    m = re.search(r'https://([A-Za-z0-9.-]+)/vod_pc_static_kkdy/', html)
    if not m:
        return
    _pic_learn_started = True
    static_host = 'https://' + m.group(1)

    def _run():
        global PIC_HOST
        try:
            req = urllib.request.Request(
                static_host + '/vod_pc_static_kkdy/js/resourceDomainChecker.js',
                headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=10) as resp:
                js = resp.read().decode('utf-8', 'ignore')
            dm = re.search(r'domains:\s*\[\s*"(https://[^"]+)"', js)
            if dm:
                PIC_HOST = dm.group(1).rstrip('/')
        except Exception:
            pass

    try:
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass


def _parse_cards(html):
    """v-item 卡片 -> vod 字典列表 (按 id 去重, 保序)。"""
    out, seen = [], set()
    if not html:
        return out
    for m in re.finditer(r'<a href="/detail/(\d+)\.html" class="v-item">(.*?)</a>', html, re.S):
        vid, block = m.group(1), m.group(2)
        if vid in seen:
            continue
        seen.add(vid)
        titles = [t.strip() for t in re.findall(r'v-item-title"[^>]*>([^<]+)</div>', block)]
        titles = [t for t in titles if t and '可可影视' not in t and 'kekys' not in t.lower()]
        pm = re.search(r'data-original="(/vod1/[^"]+)"', block) or \
            re.search(r'data-original="(https?://[^"]+)"', block)
        rm = re.search(r'v-item-bottom">\s*<span>\s*([^<]*?)\s*</span>', block)
        out.append({
            'vod_id': vid,
            'vod_name': titles[0] if titles else '',
            'vod_pic': _pic(pm.group(1)) if pm else '',
            'vod_remarks': rm.group(1) if rm else '',
        })
    return out


class Spider(_BaseSpider):

    def __init__(self):
        self.host = HOSTS[0]
        self._cookies = {}      # host -> cdndefend_js_cookie 值
        self._t_token = ''      # 搜索令牌 (页面链接里提取)
        self._conns = {}        # host -> 长连接 (校验 cookie 与出口地址绑定, 复用同一连接)
        self._lock = threading.Lock()
        self._home_cache = None
        self._home_cache_ts = 0.0
        self._warm_started = False

    # ------------------------------------------------------------------
    # 基础
    # ------------------------------------------------------------------
    def getName(self):
        return '可可2站网页'

    def init(self, extend=''):
        # 前台零网络立即返回; 后台线程预热: 提前解校验题并缓存首页,
        # 免得第一次点分类/首页时现解现拉, 被壳的耐心等穿。
        try:
            if extend and 'http' in str(extend):
                m = re.search(r'https?://[^\s"\',\]]+', str(extend))
                if m:
                    self.host = m.group(0).rstrip('/')
        except Exception:
            pass
        if not self._warm_started:
            self._warm_started = True
            try:
                threading.Thread(target=self._warmup, daemon=True).start()
            except Exception:
                pass
        return None

    def _warmup(self):
        try:
            html, _ = self._fetch('/')
            if html:
                self._home_cache = html
                self._home_cache_ts = time.time()
        except Exception:
            pass

    def destroy(self):
        return None

    # ------------------------------------------------------------------
    # 网络层: 取页 (自带 cdndefend 求解 + 入口回退)
    # ------------------------------------------------------------------
    def _solve_challenge(self, body):
        for c in re.findall(r'[0-9A-F]{32,48}', body or ''):
            try:
                n1 = int(c[0], 16)
            except Exception:
                continue
            start = time.time()
            i = 0
            while time.time() - start < _SOLVE_BUDGET:
                for _ in range(20000):
                    d = hashlib.sha1((c + str(i)).encode()).digest()
                    if d[n1] == 0xB0 and d[n1 + 1] == 0x0B:
                        return c + str(i)
                    i += 1
            # 本串超时未解出则试下一个候选串
        return None

    def _conn_for(self, host, timeout):
        conn = self._conns.get(host)
        if conn is None:
            parts = urllib.parse.urlparse(host)
            if parts.scheme == 'http':
                conn = http.client.HTTPConnection(parts.netloc, timeout=timeout)
            else:
                conn = http.client.HTTPSConnection(parts.netloc, timeout=timeout)
            self._conns[host] = conn
        return conn

    def _drop_conn(self, host):
        conn = self._conns.pop(host, None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    def _raw_get(self, url, host, timeout, depth=0):
        parts = urllib.parse.urlparse(url)
        path = parts.path or '/'
        if parts.query:
            path += '?' + parts.query
        headers = {
            'User-Agent': UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Accept-Encoding': 'identity',
            'Host': parts.netloc,
            'Connection': 'keep-alive',
        }
        ck = self._cookies.get(host)
        if ck:
            headers['Cookie'] = 'cdndefend_js_cookie=' + ck
        try:
            conn = self._conn_for(host, timeout)
            conn.request('GET', path, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
        except Exception:
            self._drop_conn(host)
            raise
        if resp.status in (301, 302, 303, 307, 308) and depth < 3:
            loc = resp.headers.get('Location')
            if loc:
                if loc.startswith('http'):
                    new_url = loc
                elif loc.startswith('/'):
                    new_url = host + loc
                else:
                    new_url = host + '/' + loc
                np = urllib.parse.urlparse(new_url)
                new_host = '%s://%s' % (np.scheme, np.netloc)
                return self._raw_get(new_url, new_host, timeout, depth + 1)
        return data.decode('utf-8', 'ignore')

    def _fetch(self, path, timeout=_TIMEOUT):
        with self._lock:
            return self._fetch_locked(path, timeout)

    def _fetch_locked(self, path, timeout=_TIMEOUT):
        """path 以 / 开头; 返回 (html, host) 或 (None, host)。"""
        if path == '/' and self._home_cache and time.time() - self._home_cache_ts < 120:
            return self._home_cache, self.host
        if path.startswith('http'):
            url, host = path, self.host
            hosts = [host]
        else:
            hosts = [self.host] + [h for h in HOSTS if h != self.host]
            hosts = hosts[:_MAX_HOSTS_TRY]
            url = None
        for host in hosts:
            u = path if path.startswith('http') else host + path
            try:
                body = self._raw_get(u, host, timeout)
            except Exception:
                continue
            if body and 'Protected by cdndefend' in body:
                sol = self._solve_challenge(body)
                if not sol:
                    continue
                self._cookies[host] = sol
                try:
                    body = self._raw_get(u, host, timeout)
                except Exception:
                    continue
                if not body or 'Protected by cdndefend' in body:
                    continue
            if body:
                self._learn_token(body)
                return body, host
        # raw直连全失败时普通HTTPS兜底 (2026-12-29: 云端/代理环境raw socket
        # 绕不过去时靠这条; 家里raw能通时不会走到这里)
        for host in hosts:
            u = path if path.startswith('http') else host + path
            try:
                body = self._urllib_get(u, host, timeout)
            except Exception:
                continue
            if body and 'Protected by cdndefend' in body:
                sol = self._solve_challenge(body)
                if not sol:
                    continue
                self._cookies[host] = sol
                try:
                    body = self._urllib_get(u, host, timeout)
                except Exception:
                    continue
                if not body or 'Protected by cdndefend' in body:
                    continue
            if body:
                self._learn_token(body)
                return body, host
        return None, self.host

    def _urllib_get(self, url, host, timeout):
        headers = {'User-Agent': UA,
                   'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                   'Accept-Language': 'zh-CN,zh;q=0.9'}
        ck = self._cookies.get(host)
        if ck:
            headers['Cookie'] = 'cdndefend_js_cookie=' + ck
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode('utf-8', 'ignore')

    def _learn_token(self, html):
        m = re.search(r'/search\?k=[^"\']*?(?:&amp;|&)t=([A-Za-z0-9%+/=]+)', html or '')
        if m:
            self._t_token = m.group(1)
        _learn_pic_host(html)

    # ------------------------------------------------------------------
    # 首页
    # ------------------------------------------------------------------
    def homeContent(self, filter):
        return {'class': CLASSES, 'filters': {}}

    def homeVideoContent(self):
        html = None
        if self._home_cache and time.time() - self._home_cache_ts < 120:
            html = self._home_cache
        if not html:
            html, _ = self._fetch('/')
            if html:
                self._home_cache = html
                self._home_cache_ts = time.time()
        return {'list': _parse_cards(html)[:30]}

    # ------------------------------------------------------------------
    # 分类 (片库页)
    # ------------------------------------------------------------------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg <= 1:
            path = '/show/%s------.html' % tid
        else:
            path = '/show/%s-----3-%d.html' % (tid, pg)
        html, _ = self._fetch(path)
        lst = _parse_cards(html)
        has_next = bool(html) and 'page-item-next' in html
        return {
            'list': lst,
            'page': pg,
            'pagecount': pg + 1 if has_next else pg,
            'limit': 18,
            'total': 9999 if has_next else len(lst),
        }

    # ------------------------------------------------------------------
    # 详情
    # ------------------------------------------------------------------
    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        html, _ = self._fetch('/detail/%s.html' % vid)
        if not html:
            return {'list': []}
        name_m = re.search(r'detail-pic">\s*<img[^>]+alt="([^"]*)"', html)
        title_m = re.search(r'<title>([^<]+)</title>', html)
        name = name_m.group(1) if name_m else (title_m.group(1).split('-')[0] if title_m else '')
        pic_m = re.search(r'detail-pic">\s*<img[^>]+data-original="([^"]+)"', html)
        info = {}
        for k, v in re.findall(r'detail-info-row-side">([^<]+)</div>\s*'
                                r'<div class="detail-info-row-main">(.*?)</div>', html, re.S):
            info[k.replace(':', '').replace('：', '').strip()] = _strip_tags(v)
        tags = [_strip_tags(x) for x in re.findall(r'class="detail-tags-item">([^<]+)</a>', html)]
        year = ''
        for t in tags:
            if re.fullmatch(r'(19|20)\d{2}', t):
                year = t
                break
        if not year and info.get('首映'):
            ym = re.search(r'(19|20)\d{2}', info['首映'])
            year = ym.group(0) if ym else ''
        desc = ''
        dm = re.search(r'<meta name="description" content="([^"]+)"', html)
        if dm:
            desc = dm.group(1)
            if name and desc.startswith(name + '：'):
                desc = desc[len(name) + 1:]
        labels = re.findall(r'source-item-label">([^<]+)</span>', html)
        lists = re.findall(r'<div class="episode-list"[^>]*>(.*?)</div>', html, re.S)
        play_from, play_url = [], []
        for idx, block in enumerate(lists):
            eps = re.findall(r'href="(/play/[^"]+)"[^>]*>\s*<span>([^<]*)</span>', block)
            if not eps:
                eps = [(h, '') for h in re.findall(r'href="(/play/[^"]+)"', block)]
            if not eps:
                continue
            label = labels[idx] if idx < len(labels) else '线路%d' % (idx + 1)
            if label.strip() in DROP_SOURCES:
                continue
            parts = []
            for j, (href, ep_name) in enumerate(eps):
                ep_name = ep_name.strip() or ('第%d集' % (j + 1))
                parts.append('%s$%s' % (ep_name, href))
            play_from.append(label)
            play_url.append('#'.join(parts))
        # 线路置顶: 大陆专用 (用户实测最快) 固定排第一, 其余保持页面原序
        for i, lb in enumerate(play_from):
            if lb.strip() == '大陆专用' and i > 0:
                play_from.insert(0, play_from.pop(i))
                play_url.insert(0, play_url.pop(i))
                break
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': _pic(pic_m.group(1)) if pic_m else '',
            'vod_year': year,
            'vod_area': '',
            'vod_class': ','.join(tags),
            'vod_actor': info.get('演员', ''),
            'vod_director': info.get('导演', ''),
            'vod_remarks': info.get('备注', ''),
            'vod_content': desc,
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_url),
        }
        return {'list': [vod]}

    # ------------------------------------------------------------------
    # 播放: 播放页脚本里 playSource.src 即直链
    # ------------------------------------------------------------------
    def playerContent(self, flag, id, vipFlags):
        path = str(id)
        html, host = self._fetch(path)
        url = ''
        if html:
            m = re.search(r'playSource\s*=\s*\{\s*src:\s*"([^"]+)"', html)
            if m and m.group(1):
                url = m.group(1)
            else:
                m2 = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
                if m2:
                    url = m2.group(1)
        full = path if path.startswith('http') else host + path
        if url:
            return {'parse': 0, 'url': url,
                    'header': {'User-Agent': UA, 'Referer': full}}
        return {'parse': 1, 'url': full,
                'header': {'User-Agent': UA, 'Referer': full}}

    # ------------------------------------------------------------------
    # 搜索
    # ------------------------------------------------------------------
    def searchContent(self, key, quick, pg='1'):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if not self._t_token:
            self._fetch('/')
        path = '/search?k=' + urllib.parse.quote(str(key))
        if pg > 1:
            path += '&page=%d' % pg
        if self._t_token:
            path += '&t=' + self._t_token
        html, _ = self._fetch(path)
        lst = []
        if html:
            for m in re.finditer(r'<a href="/detail/(\d+)\.html" class="search-result-item">(.*?)</a>',
                                  html, re.S):
                vid, block = m.group(1), m.group(2)
                tm = re.search(r'class="title">([^<]+)</div>', block)
                if not tm:
                    tm = re.search(r'<img[^>]+alt="([^"]+)"', block)
                pm = re.search(r'data-original="(/vod1/[^"]+)"', block) or \
                    re.search(r'data-original="(https?://[^"]+)"', block)
                tags = [_strip_tags(x) for x in
                        re.findall(r'<div class="tags">(.*?)</div>', block, re.S)]
                lst.append({
                    'vod_id': vid,
                    'vod_name': tm.group(1).strip() if tm else '',
                    'vod_pic': _pic(pm.group(1)) if pm else '',
                    'vod_remarks': tags[0] if tags else '',
                })
        has_next = bool(html) and ('page-item-next' in html or ('&page=%d' % (pg + 1)) in html)
        return {
            'list': lst,
            'page': pg,
            'pagecount': pg + 1 if has_next else pg,
            'limit': 18,
            'total': 9999 if has_next else len(lst),
        }

    def searchContentPage(self, key, quick, pg='1'):
        return self.searchContent(key, quick, pg)
