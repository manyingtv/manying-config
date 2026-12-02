"""
@header({
  searchable: 0,
  filterable: 1,
  quickSearch: 0,
  title: '豆瓣',
  lang: 'hipy',
})
================================================================================
豆瓣推荐 — 纯 Python / 标准库 hipy 源。
数据走豆瓣公开网页接口 (movie.douban.com/j/)，无 key、无签名；
本站只出片单海报，每条 vod_id 为 msearch:片名，点开后由壳按片名
全网搜索其它站播放，本站自身不提供播放地址。
分类：热门电影 / 热播剧集 / 热播综艺 / 电影筛选 / 电视筛选 / 电影榜单 /
电视剧榜单，均可筛选；结果带 30 分钟内存缓存。
封面图须带豆瓣来源页才给图，vod_pic 尾部已按壳的格式附上。
所有请求单次超时 8 秒，失败返回空表或旧缓存，绝不挂死。
================================================================================
"""

# 接口域名表（改域名只改这里）
HOST = 'https://movie.douban.com'
PIC_REFERER = '@Referer=https://movie.douban.com/'

import datetime
import json
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


PAGE_SIZE = 20
CACHE_TTL = 1800  # 秒

# 分类顺序与名称
CATE_ORDER = ['movie_hot', 'tv_hot', 'variety',
              'movie_filter', 'tv_filter',
              'movie_chart', 'tv_chart']
CATE_NAME = {
    'movie_hot':    '热门电影',
    'tv_hot':       '热播剧集',
    'variety':      '热播综艺',
    'movie_filter': '电影筛选',
    'tv_filter':    '电视筛选',
    'movie_chart':  '电影榜单',
    'tv_chart':     '电视剧榜单',
}

# 热播类筛选（key=tag，值是豆瓣标签；个别标签无结果时自动回退到基础标签）
HOT_FILTERS = {
    'movie_hot': {
        'type': 'movie', 'base': '热门',
        'chips': [('综合', '热门'), ('华语', '华语'), ('欧美', '欧美'),
                  ('韩国', '韩国'), ('日本', '日本'), ('动画', '动画')],
    },
    'tv_hot': {
        'type': 'tv', 'base': '热门',
        'chips': [('综合', '热门'), ('国产剧', '国产剧'), ('欧美剧', '美剧'),
                  ('日剧', '日剧'), ('韩剧', '韩剧'), ('动画', '动画')],
    },
    'variety': {
        'type': 'tv', 'base': '综艺', 'sort_key': True,
        'chips': [('综合推荐', 'recommend'), ('最新', 'time'), ('高分', 'rank')],
    },
}

# 筛选类（new_search_subjects）
FILTER_ROWS = {
    'movie_filter': {
        'tags': '电影',
        'genres': ['剧情', '喜剧', '动作', '爱情', '科幻', '悬疑', '犯罪',
                   '动画', '纪录片'],
    },
    'tv_filter': {
        'tags': '电视剧',
        'genres': ['剧情', '喜剧', '爱情', '悬疑', '犯罪', '古装', '都市',
                   '动画', '纪录片'],
    },
}
REGIONS = ['中国大陆', '中国香港', '中国台湾', '美国', '日本', '韩国', '英国']
# 年份自动生成：今年往前到 2020 逐年，之后按年代，不用每年改文件
_THIS_YEAR = datetime.date.today().year
YEARS = [(str(y), '%d,%d' % (y, y)) for y in range(_THIS_YEAR, 2019, -1)]
YEARS += [('2010年代', '2010,2019'), ('2000年代', '2000,2009'),
          ('90年代', '1990,1999')]
SORTS = [('综合', ''), ('热度', 'T'), ('评分', 'S')]
SCORES = [('全部', '0,10'), ('9分以上', '9,10'), ('8分以上', '8,10'),
          ('7分以上', '7,10')]


def _chips(pairs):
    return [{'n': n, 'v': v} for n, v in pairs]


def _filters():
    f = {}
    for tid, cfg in HOT_FILTERS.items():
        key = 'sort' if cfg.get('sort_key') else 'tag'
        name = '排序' if cfg.get('sort_key') else '类型'
        f[tid] = [{'key': key, 'name': name, 'value': _chips(cfg['chips'])}]
    for tid, cfg in FILTER_ROWS.items():
        f[tid] = [
            {'key': 'sort', 'name': '排序', 'value': _chips(SORTS)},
            {'key': 'genre', 'name': '类型',
             'value': [{'n': '全部', 'v': ''}] + _chips([(g, g) for g in cfg['genres']])},
            {'key': 'region', 'name': '地区',
             'value': [{'n': '全部', 'v': ''}] + _chips([(r, r) for r in REGIONS])},
            {'key': 'year', 'name': '年份',
             'value': [{'n': '全部', 'v': ''}] + _chips(YEARS)},
        ]
    for tid in ('movie_chart', 'tv_chart'):
        f[tid] = [{'key': 'score', 'name': '评分', 'value': _chips(SCORES)}]
    return f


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

    def _get_json(self, url, cache_key):
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(2):  # 豆瓣偶发限流，失败隔 1 秒重试一次
            try:
                data = json.loads(self._fetch(url))
            except Exception:
                data = None
            if data:
                self._cache[cache_key] = (now, data)
                return data
            if attempt == 0:
                time.sleep(1)
        return hit[1] if hit else None

    @staticmethod
    def _vod(title, rate, cover):
        return {
            'vod_id': 'msearch:' + title,
            'vod_name': title,
            'vod_pic': (cover + PIC_REFERER) if cover else '',
            'vod_remarks': '评分：' + (rate if rate else '0'),
        }

    # ---------------- 数据源 ----------------

    def _hot(self, tid, pg, extend, force_sort=''):
        """search_subjects：热门电影 / 热播剧集 / 热播综艺"""
        cfg = HOT_FILTERS[tid]
        start = (int(pg) - 1) * PAGE_SIZE
        if cfg.get('sort_key'):
            sort = (extend or {}).get('sort') or 'recommend'
            tag = cfg['base']
        else:
            sort = force_sort or 'recommend'
            tag = (extend or {}).get('tag') or cfg['base']
        url = (HOST + '/j/search_subjects?type=%s&tag=%s&sort=%s'
               '&page_limit=%d&page_start=%d'
               % (cfg['type'], urllib.parse.quote(tag), sort,
                  PAGE_SIZE, start))
        data = self._get_json(url, 'hot|%s|%s|%s|%s'
                              % (tid, tag, sort, pg))
        subjects = (data or {}).get('subjects') or []
        if not subjects and (tag != cfg['base'] or sort != 'recommend'):
            # 该标签/排序暂无结果，回退默认，别给空页
            return self._hot(tid, pg, {})
        return [self._vod((s.get('title') or '').strip(),
                          (s.get('rate') or '').strip(),
                          s.get('cover', ''))
                for s in subjects if (s.get('title') or '').strip()]

    def _search(self, tags, pg, sort='', genre='', region='', year='',
                score='0,10'):
        """new_search_subjects：筛选 / 榜单"""
        start = (int(pg) - 1) * PAGE_SIZE
        qs = {'sort': sort, 'range': score, 'tags': tags, 'start': start}
        if genre:
            qs['genres'] = genre
        if region:
            qs['countries'] = region
        if year:
            qs['year_range'] = year
        url = HOST + '/j/new_search_subjects?' + urllib.parse.urlencode(qs)
        data = self._get_json(url, 'ns|%s|%s|%s|%s|%s|%s|%s'
                              % (tags, sort, genre, region, year, score, pg))
        items = (data or {}).get('data') or []
        return [self._vod((s.get('title') or '').strip(),
                          (s.get('rate') or '').strip(),
                          s.get('cover', ''))
                for s in items if (s.get('title') or '').strip()]

    # ---------------- 壳接口 ----------------

    def homeContent(self, filter=True):
        classes = [{'type_id': tid, 'type_name': CATE_NAME[tid]}
                   for tid in CATE_ORDER]
        # 首页：前 10 条电影、后 10 条剧集，都按时间排（新片在前）；
        # 只上国内的：电影取华语，剧集取国产剧掺港剧（2:1），
        # 国外片不上首页（分类页不受影响）
        movies = self._hot('movie_hot', 1, {'tag': '华语'},
                           force_sort='time')
        guo = self._hot('tv_hot', 1, {'tag': '国产剧'},
                        force_sort='time')
        gang = self._hot('tv_hot', 1, {'tag': '港剧'},
                         force_sort='time')
        shows, seen = [], set()
        gi = hi = 0
        while len(shows) < 10 and (gi < len(guo) or hi < len(gang)):
            for _ in range(2):
                if gi < len(guo) and len(shows) < 10:
                    v = guo[gi]
                    gi += 1
                    if v['vod_name'] not in seen:
                        seen.add(v['vod_name'])
                        shows.append(v)
            if hi < len(gang) and len(shows) < 10:
                v = gang[hi]
                hi += 1
                if v['vod_name'] not in seen:
                    seen.add(v['vod_name'])
                    shows.append(v)
        return {'class': classes, 'filters': _filters(),
                'list': movies[:10] + shows}

    def homeVideoContent(self):
        return {'list': self.homeContent(False)['list']}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        extend = extend or {}
        if tid in HOT_FILTERS:
            videos = self._hot(tid, pg, extend)
        elif tid in FILTER_ROWS:
            videos = self._search(
                FILTER_ROWS[tid]['tags'], pg,
                sort=extend.get('sort', ''), genre=extend.get('genre', ''),
                region=extend.get('region', ''), year=extend.get('year', ''))
        elif tid in ('movie_chart', 'tv_chart'):
            tags = '电影' if tid == 'movie_chart' else '电视剧'
            videos = self._search(tags, pg, sort='S',
                                  score=extend.get('score', '0,10'))
        else:
            videos = self._hot('movie_hot', pg, {})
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
