"""
@header({
  searchable: 0,
  filterable: 0,
  quickSearch: 0,
  title: '豆瓣',
  lang: 'hipy',
})
================================================================================
豆瓣推荐 — 纯 Python / 标准库 hipy 源。
数据走豆瓣公开网页接口 (movie.douban.com/j/search_subjects)，无 key、无签名；
首页与分类只出片单海报，每条 vod_id 为 msearch:片名，点开后由壳按片名
全网搜索其它站播放，本站自身不提供播放地址。
首页/分类结果带 30 分钟内存缓存，回首页直接命中缓存，不重复请求。
所有请求单次超时 8 秒，失败返回空表或旧缓存，绝不挂死。
================================================================================
"""

# 接口域名表（改域名只改这里）
HOST = 'https://movie.douban.com'

import json
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


# 分类表：tid -> (type, tag)
CATE = {
    'movie_hot':   ('all', '热门'),
    'movie_top':   ('movie', '豆瓣高分'),
    'movie_hot2':  ('movie', '热门'),
    'tv_hot':      ('tv', '热门'),
    'tv_show':     ('tv', '综艺'),
    'tv_cn':       ('tv', '国产剧'),
    'tv_kr':       ('tv', '韩剧'),
    'tv_us':       ('tv', '美剧'),
}
CATE_NAME = {
    'movie_hot':  '热门推荐',
    'movie_hot2': '热门电影',
    'movie_top':  '豆瓣高分',
    'tv_hot':     '热播剧集',
    'tv_show':    '热播综艺',
    'tv_cn':      '国产剧',
    'tv_kr':      '韩剧',
    'tv_us':      '美剧',
}
# 首页默认分类顺序（第一个即首页片单来源）
CATE_ORDER = ['movie_hot', 'movie_hot2', 'movie_top', 'tv_hot',
              'tv_show', 'tv_cn', 'tv_kr', 'tv_us']

PAGE_SIZE = 20
CACHE_TTL = 1800  # 秒


class Spider(_BaseSpider):

    def __init__(self):
        self._cache = {}

    def getName(self):
        return '豆瓣'

    def init(self, extend=''):
        pass

    def destroy(self):
        pass

    # ---------------- 基础请求 ----------------

    def _fetch(self, url):
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/120.0 Safari/537.36',
            'Referer': HOST + '/',
            'Accept': 'application/json, text/plain, */*',
        })
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.read().decode('utf-8', errors='replace')

    def _subjects(self, tid, pg):
        """拉一页片单，带缓存；失败时回旧缓存，再不行回空表。"""
        key = '%s|%s' % (tid, pg)
        now = time.time()
        hit = self._cache.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        typ, tag = CATE[tid]
        start = (int(pg) - 1) * PAGE_SIZE
        url = (HOST + '/j/search_subjects?type=%s&tag=%s&page_limit=%d&page_start=%d'
               % (typ, urllib.parse.quote(tag), PAGE_SIZE, start))
        for attempt in range(2):  # 豆瓣偶发限流，空表/失败时隔 1 秒重试一次
            try:
                data = json.loads(self._fetch(url))
            except Exception:
                data = None
            if data is None or not data.get('subjects'):
                if attempt == 0:
                    time.sleep(1)
                    continue
                if hit:
                    return hit[1]
                return []
            videos = []
            for s in data.get('subjects', []):
                title = (s.get('title') or '').strip()
                if not title:
                    continue
                rate = (s.get('rate') or '').strip()
                videos.append({
                    'vod_id': 'msearch:' + title,
                    'vod_name': title,
                    'vod_pic': s.get('cover', ''),
                    'vod_remarks': ('豆瓣 ' + rate) if rate else '',
                })
            self._cache[key] = (now, videos)
            return videos
        return hit[1] if hit else []

    # ---------------- 壳接口 ----------------

    def homeContent(self, filter=True):
        classes = [{'type_id': tid, 'type_name': CATE_NAME[tid]}
                   for tid in CATE_ORDER]
        return {'class': classes, 'list': self._subjects('movie_hot', 1)}

    def homeVideoContent(self):
        return {'list': self._subjects('movie_hot', 1)}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        if tid not in CATE:
            tid = 'movie_hot'
        videos = self._subjects(tid, pg)
        return {
            'list': videos,
            'page': int(pg),
            'pagecount': 9999 if len(videos) >= PAGE_SIZE else int(pg),
            'limit': PAGE_SIZE,
            'total': 999999,
        }

    def detailContent(self, ids):
        # vod_id 是 msearch:片名，壳在点击时直接转全网搜索，不走详情
        return {'list': []}

    def searchContent(self, key, quick=False, pg='1'):
        return {'list': []}

    def playerContent(self, flag, id, vipFlags=None):
        return {}

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False
