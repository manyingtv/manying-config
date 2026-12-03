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
数据主要走豆瓣公开网页接口 (movie.douban.com/j/)，无 key、无签名；
榜单分类走豆瓣 frodo 接口的官方榜单（需按 frodo 规则签名）。
本站只出片单海报，每条 vod_id 为 msearch:片名，点开后由壳按片名
全网搜索其它站播放，本站自身不提供播放地址。
分类：周榜（一个入口，进去后切换电影 / 华语剧集 / 全球剧集 / 国内综艺 /
国外综艺五个榜）/ 电影Top250 / 近期热门（一个入口，进去后切换电影 /
国产剧 / 综艺 / 英美剧 / 韩剧 / 日剧 / 动画七个榜）/ 热播（一个入口，进去后切换
电影 / 剧集 / 综艺）/
电影筛选 / 电视筛选 / 高分电影 / 高分剧集。
榜单分类带真筛选：Top250 按名次段（全部 / 1-50 / 51-100 / 101-150 / 151-200 /
201-250）；其余分类均可筛选；结果带 30 分钟内存缓存。
封面图须带豆瓣来源页才给图，vod_pic 尾部已按壳的格式附上。
所有请求单次超时 8 秒，失败返回空表或旧缓存，绝不挂死。
================================================================================
"""

# 接口域名表（改域名只改这里）
HOST = 'https://movie.douban.com'
PIC_REFERER = '@Referer=https://movie.douban.com/'

import base64
import datetime
import hashlib
import hmac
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

# 榜单数据走豆瓣 frodo 接口的 subject_collection（官方榜单原数据，
# 网页 j/ 接口没有对应榜单）；请求需按 frodo 规则签名（hmac-sha1）。
FRODO_HOST = 'https://frodo.douban.com'
FRODO_APIKEY = '0dad551ec0f84ed02907ff5c42e8ec70'
FRODO_SECRET = 'bf7dddc7c9cfe6f7'
CHART_COLLECTIONS = {
    'movie_week': 'movie_weekly_best',        # 一周口碑电影榜
    'tv_week':    'tv_chinese_best_weekly',   # 华语口碑剧集榜
    'tv_global_week': 'tv_global_best_weekly',    # 全球口碑剧集榜
    'show_cn_week': 'show_chinese_best_weekly',   # 国内口碑综艺榜
    'show_global_week': 'show_global_best_weekly',  # 国外口碑综艺榜
    'movie_top250': 'movie_top250',           # 豆瓣电影 Top250
    'hot_movie': 'movie_hot',                 # 近期热门电影（官方 30 条）
    'hot_cn_tv': 'tv_domestic',               # 近期热门国产剧（官方 50 条）
    'hot_show': 'show_hot',                   # 近期热门综艺（官方全榜）
    'hot_en_tv': 'tv_american',               # 近期热门英美剧（官方 50 条）
    'hot_kr_tv': 'tv_korean',                 # 近期热门韩剧
    'hot_jp_tv': 'tv_japanese',               # 近期热门日剧
    'hot_anime': 'tv_animation',              # 近期热门动画
}

# 榜单（周榜 + 近期热门）的类型筛选片：只放榜内确实有的类型
# （按榜单实拉分布定的，榜单更新后个别片可能暂时无结果）；过滤是拿
# frodo 条目 card_subtitle 第三段的类型在整榜内真过滤，不是摆设。
CHART_GENRES = {
    'movie_week': ['剧情', '爱情', '历史', '同性', '犯罪', '奇幻', '冒险', '战争'],
    'tv_week': ['剧情', '犯罪', '短片', '历史', '战争', '爱情', '喜剧'],
    'tv_global_week': ['剧情', '动作', '喜剧', '纪录片', '冒险'],
    'show_cn_week': ['真人秀', '脱口秀'],
    'show_global_week': ['真人秀', '冒险', '纪录片', '运动'],
    'hot_cn_tv': ['剧情', '爱情', '犯罪', '悬疑', '古装', '奇幻', '动作'],
    'hot_show': ['真人秀', '纪录片', '爱情', '运动', '脱口秀'],
    'hot_en_tv': ['剧情', '惊悚', '犯罪', '喜剧', '悬疑', '动作', '恐怖', '科幻'],
    'hot_kr_tv': ['剧情', '爱情', '喜剧', '悬疑', '犯罪', '奇幻', '惊悚', '动作'],
    'hot_jp_tv': ['剧情', '喜剧', '爱情', '动作', '悬疑'],
    'hot_anime': ['冒险', '喜剧', '科幻', '动作', '奇幻', '剧情', '恐怖', '爱情'],
}

# Top250 名次段筛选（照豆瓣官方页的分段）：值 -> (起名次, 止名次) 偏移
TOP250_SEGMENTS = {
    '': (0, 250),
    '1-50': (0, 50),
    '51-100': (50, 100),
    '101-150': (100, 150),
    '151-200': (150, 200),
    '201-250': (200, 250),
}

# 周榜五合一：分类行只出一个「周榜」，进去后用筛选行切换五个榜
WEEK_TIDS = ['movie_week', 'tv_week', 'tv_global_week',
             'show_cn_week', 'show_global_week']
WEEK_CHIPS = [('电影周榜', 'movie_week'), ('剧集周榜', 'tv_week'),
              ('全球剧集周榜', 'tv_global_week'),
              ('国内综艺周榜', 'show_cn_week'),
              ('国外综艺周榜', 'show_global_week')]

# 近期热门七合一：分类行只出一个「近期热门」，进去后用筛选行切换七个榜
HOT_TIDS = ['hot_movie', 'hot_cn_tv', 'hot_show', 'hot_en_tv',
            'hot_kr_tv', 'hot_jp_tv', 'hot_anime']
HOT_CHIPS = [('电影', 'hot_movie'), ('国产剧', 'hot_cn_tv'), ('综艺', 'hot_show'),
             ('英美剧', 'hot_en_tv'), ('韩剧', 'hot_kr_tv'),
             ('日剧', 'hot_jp_tv'), ('动画', 'hot_anime')]

# 热播三合一：分类行只出一个「热播」，进去后用筛选行切换电影 / 剧集 / 综艺
HOT3_TIDS = ['movie_hot', 'tv_hot', 'variety']
HOT3_CHIPS = [('电影', 'movie_hot'), ('剧集', 'tv_hot'),
              ('综艺', 'variety')]

# 分类顺序与名称（榜单在前，其余为原有分类、顺序不变）
CATE_ORDER = ['week_all', 'movie_top250', 'hot_all', 'hot3_all',
              'movie_filter', 'tv_filter',
              'movie_chart', 'tv_chart']
CATE_NAME = {
    'week_all':     '周榜',
    'movie_week':   '电影周榜',
    'tv_week':      '剧集周榜',
    'tv_global_week': '全球剧集周榜',
    'show_cn_week': '国内综艺周榜',
    'show_global_week': '国外综艺周榜',
    'movie_top250': '电影Top250',
    'hot_all':      '近期热门',
    'hot_movie':    '近期热门电影',
    'hot_cn_tv':    '近期热门国产剧',
    'hot_show':     '近期热门综艺',
    'hot_en_tv':    '近期热门英美剧',
    'hot_kr_tv':    '近期热门韩剧',
    'hot_jp_tv':    '近期热门日剧',
    'hot_anime':    '近期热门动画',
    'hot3_all':     '热播',
    'movie_hot':    '热门电影',
    'tv_hot':       '热播剧集',
    'variety':      '热播综艺',
    'movie_filter': '电影筛选',
    'tv_filter':    '电视筛选',
    'movie_chart':  '高分电影',
    'tv_chart':     '高分剧集',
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
    for tid, genres in CHART_GENRES.items():
        f[tid] = [{'key': 'genre', 'name': '类型',
                   'value': [{'n': '全部', 'v': ''}] +
                            [{'n': g, 'v': g} for g in genres]}]
    f['week_all'] = [{'key': 'chart', 'name': '榜单',
                      'value': _chips(WEEK_CHIPS)}]
    f['hot_all'] = [{'key': 'chart', 'name': '榜单',
                     'value': _chips(HOT_CHIPS)}]
    f['hot3_all'] = [{'key': 'chart', 'name': '类别',
                      'value': _chips(HOT3_CHIPS)}]
    f['movie_top250'] = [{'key': 'rank', 'name': '名次',
                          'value': [{'n': '全部', 'v': ''}] +
                                   [{'n': k, 'v': k} for k in
                                    ('1-50', '51-100', '101-150',
                                     '151-200', '201-250')]}]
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

    def _chart_fetch(self, cid, start, count):
        """frodo subject_collection 原始拉取（带签名，失败重试一次）"""
        path = '/v2/subject_collection/%s/items' % cid
        ts = str(int(time.time()))
        raw = 'GET&' + urllib.parse.quote('/api' + path, safe='') + '&' + ts
        sig = base64.b64encode(hmac.new(
            FRODO_SECRET.encode(), raw.encode(), hashlib.sha1).digest()
        ).decode()
        url = (FRODO_HOST + '/api' + path + '?' + urllib.parse.urlencode(
            {'apikey': FRODO_APIKEY, '_ts': ts, '_sig': sig,
             'start': start, 'count': count}))
        for attempt in range(2):  # 失败重试一次，绝不挂死
            try:
                req = urllib.request.Request(url, headers={
                    # frodo 接口认客户端 UA，普通 UA 会被判 invalid_apikey
                    'User-Agent': 'api-client/1 com.douban.frodo/'
                                  '7.22.0.beta1(212) Android/29',
                    'Accept': 'application/json, text/plain, */*',
                })
                with urllib.request.urlopen(req, timeout=8) as resp:
                    return json.loads(resp.read().decode('utf-8',
                                                         errors='replace'))
            except Exception:
                if attempt == 0:
                    time.sleep(1)
        return None

    @staticmethod
    def _chart_genres(s):
        """frodo 条目没有 genres 字段，类型写在 card_subtitle 第三段
        （格式：年份 / 地区 / 类型 类型 / 导演 / 演员），从这里解析。"""
        parts = (s.get('card_subtitle') or '').split(' / ')
        if len(parts) >= 3:
            return parts[2].split()
        return []

    def _chart_entry(self, s):
        rating = s.get('rating') or {}
        rate = rating.get('value') if isinstance(rating, dict) else rating
        title = (s.get('title') or '').strip()
        if not title:
            return None
        return (self._vod(title, ('' if rate is None else str(rate)),
                          s.get('cover_url', '')),
                self._chart_genres(s))

    def _chart(self, tid, pg, extend=None):
        """frodo 官方榜单。周榜与近期热门整榜拉回再按类型在整榜内
        过滤、分页；Top250 按名次段定位后分页拉取，段内翻页不越段。
        返回 (本页列表, 当前视图总数)。"""
        extend = extend or {}
        cid = CHART_COLLECTIONS[tid]
        pg = int(pg)
        if tid == 'movie_top250':
            seg = TOP250_SEGMENTS.get(extend.get('rank') or '', (0, 250))
            total_view = seg[1] - seg[0]
            start = seg[0] + (pg - 1) * PAGE_SIZE
            if start >= seg[1]:
                return [], total_view
            count = min(PAGE_SIZE, seg[1] - start)
            cache_key = 'chart250|%s|%s|%s' % (cid, seg, pg)
            now = time.time()
            hit = self._cache.get(cache_key)
            if hit and now - hit[0] < CACHE_TTL:
                return hit[1], total_view
            data = self._chart_fetch(cid, start, count)
            items = (data or {}).get('subject_collection_items') or []
            vods = []
            for it in items:
                e = self._chart_entry(it.get('subject') or it)
                if e:
                    vods.append(e[0])
            if vods:
                self._cache[cache_key] = (now, vods)
                return vods, total_view
            return (hit[1] if hit else []), total_view
        # 周榜 / 近期热门：整榜拉回缓存（frodo 单次最多约 50 条，
        # 分页拉满整榜），类型过滤在整榜内做
        cache_key = 'chartall|%s' % cid
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            entries = hit[1]
        else:
            entries = []
            start = 0
            while start < 300:
                data = self._chart_fetch(cid, start, 50)
                items = (data or {}).get('subject_collection_items') or []
                for it in items:
                    e = self._chart_entry(it.get('subject') or it)
                    if e:
                        entries.append(e)
                total = (data or {}).get('total') or 0
                start += len(items)
                if not items or (total and start >= total):
                    break
            if entries:
                self._cache[cache_key] = (now, entries)
            elif hit:
                entries = hit[1]
        genre = (extend.get('genre') or '').strip()
        if genre:
            picked = [v for v, gs in entries if genre in gs]
        else:
            picked = [v for v, gs in entries]
        total_view = len(picked)
        start = (pg - 1) * PAGE_SIZE
        return picked[start:start + PAGE_SIZE], total_view

    def _home_hot(self, tid, tag):
        """首页专用：search_subjects 按热度（recommend）取一页。
        与分类共用的 _hot 不同，这里失败只回空表、不回退到基础标签，
        免得华语/国产标签拉不到时把国外片顶进首页。"""
        cfg = HOT_FILTERS[tid]
        url = (HOST + '/j/search_subjects?type=%s&tag=%s&sort=recommend'
               '&page_limit=%d&page_start=0'
               % (cfg['type'], urllib.parse.quote(tag), PAGE_SIZE))
        data = self._get_json(url, 'homehot|%s|%s' % (tid, tag))
        subjects = (data or {}).get('subjects') or []
        return [self._vod((s.get('title') or '').strip(),
                          (s.get('rate') or '').strip(),
                          s.get('cover', ''))
                for s in subjects if (s.get('title') or '').strip()]

    # ---------------- 壳接口 ----------------

    def homeContent(self, filter=True):
        classes = [{'type_id': tid, 'type_name': CATE_NAME[tid]}
                   for tid in CATE_ORDER]
        # 首页：电影 15 条、剧集 15 条，共 30 条；
        # 排序按热度（search_subjects 默认 recommend，照豆瓣实时热门的
        # 路子），不按时间排，免得最新冷门片/短剧顶在前面；
        # 只上国内的：电影取华语，剧集取国产剧掺港剧（2:1），
        # 国外片不上首页（分类页不受影响）
        movies = self._home_hot('movie_hot', '华语')
        guo = self._home_hot('tv_hot', '国产剧')
        gang = self._home_hot('tv_hot', '港剧')
        shows, seen = [], set()
        gi = hi = 0
        while len(shows) < 15 and (gi < len(guo) or hi < len(gang)):
            for _ in range(2):
                if gi < len(guo) and len(shows) < 15:
                    v = guo[gi]
                    gi += 1
                    if v['vod_name'] not in seen:
                        seen.add(v['vod_name'])
                        shows.append(v)
            if hi < len(gang) and len(shows) < 15:
                v = gang[hi]
                hi += 1
                if v['vod_name'] not in seen:
                    seen.add(v['vod_name'])
                    shows.append(v)
        return {'class': classes, 'filters': _filters(),
                'list': movies[:15] + shows}

    def homeVideoContent(self):
        return {'list': self.homeContent(False)['list']}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        extend = extend or {}
        if tid in ('week_all', 'hot_all'):
            pool = WEEK_TIDS if tid == 'week_all' else HOT_TIDS
            sub = extend.get('chart') or pool[0]
            if sub not in pool:
                sub = pool[0]
            videos, total_view = self._chart(sub, pg, {})
            return {
                'list': videos,
                'page': int(pg),
                'pagecount': max(1, -(-total_view // PAGE_SIZE)),
                'limit': PAGE_SIZE,
                'total': total_view,
            }
        if tid in CHART_COLLECTIONS:
            videos, total_view = self._chart(tid, pg, extend)
            return {
                'list': videos,
                'page': int(pg),
                'pagecount': max(1, -(-total_view // PAGE_SIZE)),
                'limit': PAGE_SIZE,
                'total': total_view,
            }
        if tid == 'hot3_all':
            sub = extend.get('chart') or 'movie_hot'
            if sub not in HOT3_TIDS:
                sub = 'movie_hot'
            videos = self._hot(sub, pg, {})
        elif tid in HOT_FILTERS:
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
