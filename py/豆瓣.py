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
数据走豆瓣官方接口：首页为实时热门清单；热门电影、热播剧集、热播综艺、
电影榜单、电视剧榜单走豆瓣 frodo 官方榜单/集合（需按 frodo 规则签名）；
电影筛选、电视筛选走 frodo recommend，筛选名单与顺序是豆瓣接口自带
的官方分类表，选了的条件拼成 tags 一起传，跟着官方自动更新。
本站只出片单海报，每条 vod_id 为 msearch:片名，点开后由壳按片名
全网搜索其它站播放，本站自身不提供播放地址。
角标规则：剧集的集数进度和评分两个都显示（中间用 · 隔开）。
能看到更新进度的照实显示（更新至X集，全集的显示「完结」）；
看不到进度的去详情核对首播日期：超过半年的肯定播完了、
显示「完结」，半年内的显示总集数「共X集」。电影只显示
评分；分数是 0 的（新片或打分人太少）跟豆瓣一致显示
「暂无评分」，完全没评分字段的条目不挂角标。
分类（共 7 个）：热门电影 / 热播剧集 / 热播综艺 / 电影筛选 / 电视筛选 /
电影榜单 / 电视剧榜单，均为豆瓣官方现成榜单与分类，自动更新。
封面图须带豆瓣来源页才给图，vod_pic 尾部已按壳的格式附上。
所有请求单次超时 8 秒，失败重试一次或返回旧缓存，绝不挂死；
结果带 30 分钟内存缓存。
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
import re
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

# 豆瓣 frodo 接口：请求需按 frodo 规则签名（hmac-sha1）
FRODO_HOST = 'https://frodo.douban.com'
FRODO_APIKEY = '0dad551ec0f84ed02907ff5c42e8ec70'
FRODO_SECRET = 'bf7dddc7c9cfe6f7'

# 热播剧集的分类片 -> 豆瓣官方集合（综合就是热播集合本身）
TV_HOT_COLLECTIONS = {
    '热门': 'tv_hot',
    '国产剧': 'tv_domestic',
    '欧美剧': 'tv_american',
    '日剧': 'tv_japanese',
    '韩剧': 'tv_korean',
    '动画': 'tv_animation',
}
# 热播综艺的分类片 -> 豆瓣官方集合
SHOW_HOT_COLLECTIONS = {
    '综合': 'show_hot',
    '国内': 'show_domestic',
    '国外': 'show_foreign',
}
# 榜单分类的切换片 -> 豆瓣官方集合
RANK_MOVIE = [('实时热门电影', 'movie_real_time_hotest'),
              ('一周口碑电影榜', 'movie_weekly_best'),
              ('豆瓣电影Top250', 'movie_top250')]
RANK_TV = [('实时热门电视', 'tv_real_time_hotest'),
           ('华语口碑剧集榜', 'tv_chinese_best_weekly'),
           ('全球口碑剧集榜', 'tv_global_best_weekly'),
           ('国内口碑综艺榜', 'show_chinese_best_weekly'),
           ('国外口碑综艺榜', 'show_global_best_weekly')]

CATE_ORDER = ['hot_gaia', 'tv_hot', 'show_hot', 'movie_filter',
              'tv_filter', 'rank_list_movie', 'rank_list_tv']
CATE_NAME = {
    'hot_gaia': '热门电影',
    'tv_hot': '热播剧集',
    'show_hot': '热播综艺',
    'movie_filter': '电影筛选',
    'tv_filter': '电视筛选',
    'rank_list_movie': '电影榜单',
    'rank_list_tv': '电视剧榜单',
}

# 热门电影的排序片（值是网页接口的 sort）与地区片（值是标签）
GAIA_SORTS = [('热度', 'recommend'), ('最新', 'time'), ('评分', 'rank')]
GAIA_TAGS = [('全部', '热门'), ('华语', '华语'), ('欧美', '欧美'),
             ('韩国', '韩国'), ('日本', '日本')]

# 筛选类（frodo recommend）：类型/地区/平台/年份名单与顺序取自豆瓣
# 接口自带的官方分类表；年份一行是例外，按当天年份现算（见 YEARS）。
MOVIE_GENRES = ['喜剧', '爱情', '动作', '科幻', '动画', '悬疑', '犯罪',
                '惊悚', '冒险', '音乐', '历史', '奇幻', '恐怖', '战争',
                '传记', '歌舞', '武侠', '灾难', '西部', '纪录片', '短片']
MOVIE_AREAS = ['华语', '欧美', '韩国', '日本', '中国大陆', '美国',
               '中国香港', '中国台湾', '英国', '法国', '德国', '意大利',
               '西班牙', '印度', '泰国', '俄罗斯', '加拿大', '澳大利亚',
               '爱尔兰', '瑞典', '巴西', '丹麦']
TV_GENRES = ['喜剧', '爱情', '悬疑', '动画', '武侠', '古装', '家庭',
             '犯罪', '科幻', '恐怖', '历史', '战争', '动作', '冒险',
             '传记', '剧情', '奇幻', '惊悚', '灾难', '歌舞', '音乐']
SHOW_GENRES = ['真人秀', '脱口秀', '音乐', '歌舞']
TV_AREAS = ['华语', '欧美', '国外', '韩国', '日本', '中国大陆',
            '中国香港', '美国', '英国', '泰国', '中国台湾', '意大利',
            '法国', '德国', '西班牙', '俄罗斯', '瑞典', '巴西', '丹麦',
            '印度', '加拿大', '爱尔兰', '澳大利亚']
TV_PLATFORMS = ['腾讯视频', '爱奇艺', '优酷', '湖南卫视', 'Netflix',
                'HBO', 'BBC', 'NHK', 'CBS', 'NBC', 'tvN', '芒果TV',
                '东方卫视', '浙江卫视', '江苏卫视', '北京卫视',
                'Disney+', 'Apple TV+']
FILTER_TIDS = ('movie_filter', 'tv_filter')
# 年份按当天年份现算：到新的一年自动多出最新年份，不用改文件
_THIS_YEAR = datetime.date.today().year
YEARS = [(str(y), str(y)) for y in range(_THIS_YEAR, 2019, -1)]
YEARS += [('2010年代', '2010年代'), ('2000年代', '2000年代'),
          ('90年代', '90年代')]


def _chips(pairs):
    return [{'n': n, 'v': v} for n, v in pairs]


def _filters():
    f = {
        'hot_gaia': [
            {'key': 'sort', 'name': '排序', 'value': _chips(GAIA_SORTS)},
            {'key': 'tag', 'name': '地区', 'value': _chips(GAIA_TAGS)},
        ],
        'tv_hot': [
            {'key': 'tag', 'name': '类型',
             'value': _chips([('综合', '热门')] +
                             [(k, k) for k in TV_HOT_COLLECTIONS
                              if k != '热门'])},
        ],
        'show_hot': [
            {'key': 'tag', 'name': '类型',
             'value': _chips([(k, k) for k in SHOW_HOT_COLLECTIONS])},
        ],
        'rank_list_movie': [
            {'key': '榜单', 'name': '榜单', 'value': _chips(RANK_MOVIE)},
        ],
        'rank_list_tv': [
            {'key': '榜单', 'name': '榜单', 'value': _chips(RANK_TV)},
        ],
    }
    # 筛选的显示照自家排法：排序行在最前（热度/综合/评分，打开默认
    # 热度），每行打头都叫「全部」；名单内容用官方分类表的全套。
    rec_sorts = [('热度', 'U'), ('综合', 'T'), ('评分', 'S')]
    f['movie_filter'] = [
        {'key': 'sort', 'name': '排序', 'value': _chips(rec_sorts)},
        {'key': 'genre', 'name': '类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in MOVIE_GENRES])},
        {'key': 'region', 'name': '地区',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(r, r) for r in MOVIE_AREAS])},
        {'key': 'year', 'name': '年份',
         'value': [{'n': '全部', 'v': ''}] + _chips(YEARS)},
    ]
    f['tv_filter'] = [
        {'key': 'sort', 'name': '排序', 'value': _chips(rec_sorts)},
        {'key': 'form', 'name': '类型',
         'value': [{'n': '全部', 'v': ''},
                   {'n': '电视剧', 'v': '电视剧'},
                   {'n': '综艺', 'v': '综艺'}]},
        {'key': 'genre_tv', 'name': '剧集类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in TV_GENRES])},
        {'key': 'genre_show', 'name': '综艺类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in SHOW_GENRES])},
        {'key': 'region', 'name': '地区',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(r, r) for r in TV_AREAS])},
        {'key': 'year', 'name': '年份',
         'value': [{'n': '全部', 'v': ''}] + _chips(YEARS)},
        {'key': 'platform', 'name': '平台',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(p, p) for p in TV_PLATFORMS])},
    ]
    return f


class Spider(_BaseSpider):

    def __init__(self):
        self._cache = {}
        self._pending = []

    def getName(self):
        return '豆瓣'

    def init(self, extend=''):
        pass

    def destroy(self):
        pass

    # ---------------- 基础请求 ----------------

    def _fetch_j(self, url):
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/120.0 Safari/537.36',
            'Referer': HOST + '/',
            'Accept': 'application/json, text/plain, */*',
        })
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.read().decode('utf-8', errors='replace')

    def _get_j_json(self, url, cache_key):
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(2):
            try:
                data = json.loads(self._fetch_j(url))
            except Exception:
                data = None
            if data:
                self._cache[cache_key] = (now, data)
                return data
            if attempt == 0:
                time.sleep(1)
        return hit[1] if hit else None

    def _frodo(self, path, start, count, extra=None, timeout=8):
        """frodo 通用拉取（带签名，失败重试一次，带缓存）。
        path 例：/v2/subject_collection/tv_hot/items、/v2/movie/hot_gaia；
        extra 是附加参数（如 recommend 的 sort/tags）。"""
        cache_key = 'frodo|%s|%s|%s|%s' % (
            path, start, count,
            sorted((extra or {}).items()))
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(2):
            # 每次尝试都现算签名：签名带时间戳，旧签名重试也没用
            ts = str(int(time.time()))
            raw = 'GET&' + urllib.parse.quote('/api' + path,
                                              safe='') + '&' + ts
            sig = base64.b64encode(hmac.new(
                FRODO_SECRET.encode(), raw.encode(), hashlib.sha1).digest()
            ).decode()
            params = {'apikey': FRODO_APIKEY, '_ts': ts, '_sig': sig,
                      'start': start, 'count': count}
            if extra:
                params.update(extra)
            url = (FRODO_HOST + '/api' + path + '?' +
                   urllib.parse.urlencode(params))
            try:
                req = urllib.request.Request(url, headers={
                    # frodo 接口认客户端 UA，普通 UA 会被判 invalid_apikey
                    'User-Agent': 'api-client/1 com.douban.frodo/'
                                  '7.22.0.beta1(212) Android/29',
                    'Accept': 'application/json, text/plain, */*',
                })
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode('utf-8',
                                                          errors='replace'))
                # 错误应答（无条目字段）不算成功，更不能进缓存毒住半小时；
                # 详情应答的标志字段是 episodes_count
                if data and ('subject_collection_items' in data
                             or 'items' in data
                             or 'episodes_count' in data):
                    self._cache[cache_key] = (now, data)
                    return data
            except Exception:
                pass
            if attempt == 0:
                time.sleep(1)
        return hit[1] if hit else None

    # ---------------- 条目整理 ----------------

    @staticmethod
    def _cover(s):
        """frodo 条目的封面位置不统一：cover_url / pic.large / cover.url
        三处都可能有，挨个取第一个非空的。"""
        c = s.get('cover_url')
        if c:
            return c
        pic = s.get('pic')
        if isinstance(pic, dict):
            c = pic.get('large') or pic.get('normal')
            if c:
                return c
        cover = s.get('cover')
        if isinstance(cover, dict):
            c = cover.get('url')
            if c:
                return c
        elif isinstance(cover, str) and cover:
            return cover
        return ''

    @staticmethod
    def _vod(title, rate, cover, remarks=None):
        if remarks is None:
            remarks = '评分：' + (rate if rate else '0')
        return {
            'vod_id': 'msearch:' + title,
            'vod_name': title,
            'vod_pic': (cover + PIC_REFERER) if cover else '',
            'vod_remarks': remarks,
        }

    @staticmethod
    def _epi_remarks(epi):
        """集数信息 -> 角标：更新中的显示「更新至X集」，全集的显示「完结」"""
        epi = (epi or '').strip()
        if not epi:
            return ''
        if '集全' in epi:
            return '完结'
        return epi

    def _entry(self, s, epi_map=None):
        if not isinstance(s, dict):
            return None
        raw = s
        s = s.get('subject') or s
        title = (s.get('title') or '').strip()
        if not title:
            return None
        # 角标优先集数：条目自带 episodes_info 就用它；实时热门那两个
        # 清单不带集数，就从热播剧集借的对照表里按片名补。
        epi = raw.get('episodes_info') or s.get('episodes_info') or ''
        if not epi and epi_map:
            epi = epi_map.get(title, '')
        prog = self._epi_remarks(epi)
        rating = s.get('rating')
        v = rating.get('value') if isinstance(rating, dict) else rating
        try:
            fv = float(v)
        except (TypeError, ValueError):
            fv = 0.0
        # 有评分字段但分数是 0（新片/打分人太少，豆瓣还没公布分数）
        # 跟豆瓣自己的显示一致，写「暂无评分」；完全没评分字段的
        # （片单卡之类）不显示
        has_rating = rating is not None and v is not None
        if fv > 0:
            rate_part = '评分：' + str(v)
        elif has_rating:
            rate_part = '暂无评分'
        else:
            rate_part = ''
        # 集数进度和评分两个都显示，中间用 · 隔开
        remarks = ' · '.join(p for p in (prog, rate_part) if p)
        vod = self._vod(title, '', self._cover(s), remarks=remarks)
        if not prog:
            # 看不到更新进度的剧集（电影不走这里）：登记下来，
            # 整页建完后统一去详情核对——首播超过半年的肯定播
            # 完了、标「完结」；半年内的说不准，标总集数
            # 「共X集」；补上后仍和评分拼在一起显示。
            typ = (raw.get('type') or s.get('type') or s.get('subtype')
                   or raw.get('subtype'))
            is_tv = (typ == 'tv') or (typ is None and (
                'episodes_info' in raw or 'episodes_info' in s))
            sid = raw.get('id') or s.get('id')
            if is_tv and sid:
                yr = raw.get('year') or s.get('year')
                try:
                    yr = int(str(yr)[:4])
                except (TypeError, ValueError):
                    yr = None
                self._pending.append((str(sid), vod, yr, rate_part))
        return vod

    def _fill_totals(self):
        """给登记过的剧集核对详情：首播日期距今超过半年 -> 「完结」；
        半年内 -> 有总集数就标「共X集」；详情拉不到时退回按年份
        判断（往年的标「完结」），再不行维持原角标。"""
        pend, self._pending = self._pending, []
        if not pend:
            return
        sids, seen = [], set()
        for sid, _vod, _yr, _rp in pend:
            if sid not in seen:
                seen.add(sid)
                sids.append(sid)

        def fetch(sid):
            # 补角标是锦上添花，超时给短一点，别拖住整页出图
            d = self._frodo('/v2/tv/%s' % sid, 0, 1, timeout=4) or {}
            try:
                total = int(d.get('episodes_count') or 0)
            except (TypeError, ValueError):
                total = 0
            start = None
            for p in d.get('pubdate') or []:
                mm = re.search(r'(\d{4})-(\d{2})-(\d{2})', str(p))
                if mm:
                    try:
                        start = datetime.date(int(mm.group(1)),
                                              int(mm.group(2)),
                                              int(mm.group(3)))
                    except ValueError:
                        start = None
                    break
            return sid, (start, total)

        info = {}
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=6) as ex:
                for sid, res in ex.map(fetch, sids):
                    info[sid] = res
        except Exception:
            for sid in sids:
                k, res = fetch(sid)
                info[k] = res
        today = datetime.date.today()
        half_year = datetime.timedelta(days=183)
        for sid, vod, yr, rate_part in pend:
            start, total = info.get(sid) or (None, 0)
            prog = ''
            if start is not None:
                if today - start > half_year:
                    prog = '完结'
                elif total > 0:
                    prog = '共%d集' % total
            elif yr and yr < today.year:
                prog = '完结'
            elif total > 0:
                prog = '共%d集' % total
            if prog:
                # 集数和评分拼在一起，两个都显示
                vod['vod_remarks'] = ' · '.join(
                    p for p in (prog, rate_part) if p)

    def _epi_map(self):
        """片名 -> 集数对照表：从热播剧集前两页借，给不带集数的
        实时热门清单补角标用。带缓存，半小时才拉一次。"""
        now = time.time()
        hit = self._cache.get('epimap')
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        mp = {}

        def grab(pg):
            data = self._frodo('/v2/subject_collection/tv_hot/items',
                               (pg - 1) * PAGE_SIZE, PAGE_SIZE)
            out = {}
            for it in (data or {}).get('subject_collection_items') or []:
                sub = it.get('subject') or it
                epi = it.get('episodes_info') or sub.get('episodes_info')
                t = (sub.get('title') or '').strip()
                if t and epi:
                    out[t] = epi
            return out

        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as ex:
                for part in ex.map(grab, (1, 2)):
                    mp.update(part)
        except Exception:
            for pg in (1, 2):
                mp.update(grab(pg))
        if mp:
            self._cache['epimap'] = (now, mp)
        return mp

    def _collection(self, cid, pg, epi_map=None):
        """frodo 官方集合分页拉取，返回 (本页列表, 总数)"""
        self._pending = []
        start = (int(pg) - 1) * PAGE_SIZE
        data = self._frodo('/v2/subject_collection/%s/items' % cid,
                           start, PAGE_SIZE)
        items = (data or {}).get('subject_collection_items') or []
        total = (data or {}).get('total') or 0
        vods = []
        for it in items:
            e = self._entry(it, epi_map)
            if e:
                vods.append(e)
        self._fill_totals()
        return vods, total

    # ---------------- 各分类数据源 ----------------

    def _hot_gaia(self, pg, extend):
        """热门电影：默认（热度+全部）走 frodo hot_gaia 官方榜；
        切了排序/地区走网页 search_subjects（电影路稳定）。"""
        sort = (extend or {}).get('sort') or 'recommend'
        tag = (extend or {}).get('tag') or '热门'
        if sort == 'recommend' and tag == '热门':
            self._pending = []
            start = (int(pg) - 1) * PAGE_SIZE
            data = self._frodo('/v2/movie/hot_gaia', start, PAGE_SIZE)
            items = (data or {}).get('items') or []
            total = (data or {}).get('total') or 0
            vods = []
            for it in items:
                e = self._entry(it)
                if e:
                    vods.append(e)
            self._pending = []
            return vods, total
        start = (int(pg) - 1) * PAGE_SIZE
        url = (HOST + '/j/search_subjects?type=movie&tag=%s&sort=%s'
               '&page_limit=%d&page_start=%d'
               % (urllib.parse.quote(tag), sort, PAGE_SIZE, start))
        data = self._get_j_json(url, 'gaia|%s|%s|%s' % (tag, sort, pg))
        subjects = (data or {}).get('subjects') or []
        out = []
        for s in subjects:
            t = (s.get('title') or '').strip()
            if not t:
                continue
            rate = (s.get('rate') or '').strip()
            # 分数是 0 的跟豆瓣一致，显示「暂无评分」
            rk = ('评分：' + rate) if rate and rate not in ('0', '0.0') \
                else '暂无评分'
            out.append(self._vod(t, rate, s.get('cover', ''), remarks=rk))
        return out, 0

    def _recommend(self, kind, pg, extend):
        """电影/电视筛选：frodo recommend。选了的条件（类型/地区/平台/
        年份）拼成 tags 一起传；打开默认按热度出热门榜。"""
        extend = extend or {}
        if kind == 'movie':
            keys = ('genre', 'region', 'year')
            path = '/v2/movie/recommend'
        else:
            keys = ('form', 'genre_tv', 'genre_show', 'region',
                    'platform', 'year')
            path = '/v2/tv/recommend'
        tags = [extend[k] for k in keys if extend.get(k)]
        extra = {}
        if tags:
            extra['tags'] = ','.join(tags)
        # 打开默认热度（U）：筛选页一进来就是热门榜，不是综合推荐流；
        # 选了「综合」(T) 又带了别的条件时不传 sort，不然接口会
        # 退回推荐流把条件丢掉。
        sort = extend['sort'] if 'sort' in extend else 'U'
        if sort and not (sort == 'T' and tags):
            extra['sort'] = sort
        self._pending = []
        start = (int(pg) - 1) * PAGE_SIZE
        data = self._frodo(path, start, PAGE_SIZE, extra)
        items = (data or {}).get('items') or []
        total = (data or {}).get('total') or 0
        vods = []
        for it in items:
            e = self._entry(it)
            if e:
                vods.append(e)
        self._fill_totals()
        return vods, total

    # ---------------- 壳接口 ----------------

    def homeContent(self, filter=True):
        classes = [{'type_id': tid, 'type_name': CATE_NAME[tid]}
                   for tid in CATE_ORDER]
        # 首页：豆瓣实时热门清单（官方 20 条，电影/剧集/综艺混排，
        # 按实时热度排，豆瓣更新它就跟着更新）；这个清单不带集数，
        # 剧集的集数角标从热播剧集对照表按片名补。
        videos, _total = self._collection('subject_real_time_hotest', 1,
                                           epi_map=self._epi_map())
        return {'class': classes, 'filters': _filters(), 'list': videos}

    def homeVideoContent(self):
        return {'list': self.homeContent(False)['list']}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        extend = extend or {}
        total = 0
        if tid == 'hot_gaia':
            videos, total = self._hot_gaia(pg, extend)
        elif tid == 'tv_hot':
            tag = extend.get('tag') or '热门'
            cid = TV_HOT_COLLECTIONS.get(tag, 'tv_hot')
            videos, total = self._collection(cid, pg)
        elif tid == 'show_hot':
            tag = extend.get('tag') or '综合'
            cid = SHOW_HOT_COLLECTIONS.get(tag, 'show_hot')
            videos, total = self._collection(cid, pg)
        elif tid in ('rank_list_movie', 'rank_list_tv'):
            pairs = RANK_MOVIE if tid == 'rank_list_movie' else RANK_TV
            sel = extend.get('榜单') or ''
            if sel in dict(pairs):
                cid = dict(pairs)[sel]
            elif sel in [v for _n, v in pairs]:
                cid = sel
            else:
                cid = pairs[0][1]
            if cid == 'tv_real_time_hotest':
                # 实时热门电视清单不带集数，同样按片名补集数角标
                videos, total = self._collection(cid, pg,
                                                  epi_map=self._epi_map())
            else:
                videos, total = self._collection(cid, pg)
        elif tid in FILTER_TIDS:
            kind = 'movie' if tid == 'movie_filter' else 'tv'
            videos, total = self._recommend(kind, pg, extend)
        else:
            videos, total = self._collection('tv_hot', pg)
        if total:
            pagecount = max(1, -(-total // PAGE_SIZE))
        else:
            pagecount = 9999 if len(videos) >= PAGE_SIZE else int(pg)
        return {
            'list': videos,
            'page': int(pg),
            'pagecount': pagecount,
            'limit': PAGE_SIZE,
            'total': total if total else 999999,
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

_CK_NO_DETAIL = True  # 豆瓣点开直接转全网搜索，没有详情页与播放


# ================= 🔧检测分类（站点自检） =================
# 打开站点时后台自跑一轮：域名 / 首页 / 分类 / 详情 / 播放，逐项结论放在
# 分类栏第一个「🔧检测」里，点开卡片看全文。结果只存内存，不落盘；
# 每步走源文件自带的请求与超时，自检失败不影响正常使用。
import threading as _ck_th
import socket as _ck_socket
from urllib.parse import urlsplit as _ck_urlsplit

_CK = {'started': False, 'done': False, 'items': [], 'home': None}


def _ck_start(sp):
    if not _CK['started']:
        _CK['started'] = True
        t = _ck_th.Thread(target=_ck_run, args=(sp,), daemon=True)
        _CK['thread'] = t
        t.start()


def _ck_add(name, ok, info):
    _CK['items'].append({'name': name, 'ok': ok, 'info': str(info)})


def _ck_hosts():
    hosts = []

    def _take(v):
        if isinstance(v, str) and v.startswith('http'):
            hosts.append(v)
        elif isinstance(v, (list, tuple)):
            for x in v:
                _take(x)
        elif isinstance(v, dict):
            for kk in ('host', 'url', 'api'):
                if kk in v:
                    _take(v.get(kk))

    for k, v in list(globals().items()):
        ku = str(k).upper()
        if 'HOST' in ku or 'DOMAIN' in ku or ku in ('BASE', 'BASE_URL'):
            _take(v)
        elif isinstance(v, dict) and isinstance(v.get('host'), str):
            _take(v.get('host'))
    seen = set()
    out = []
    for h in hosts:
        h = h.rstrip('/')
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out[:4]


def _ck_run(sp):
    try:
        hs = _ck_hosts()
        if hs:
            oks = []
            msgs = []
            for h in hs:
                sp2 = _ck_urlsplit(h)
                hn = sp2.hostname or ''
                pt = sp2.port or (443 if sp2.scheme == 'https' else 80)
                try:
                    _ck_socket.create_connection((hn, pt), timeout=6).close()
                    oks.append(True)
                    msgs.append('%s:%s → 通' % (hn, pt))
                except Exception as e:
                    oks.append(False)
                    msgs.append('%s:%s → %s: %s' % (hn, pt, type(e).__name__, e))
            _ck_add('域名检测', any(oks), '；'.join(msgs))
        else:
            _ck_add('域名检测', None, '未取到域名表，跳过（看下面几项）')
        home = None
        for _ in range(25):
            if _CK.get('home') is not None:
                home = _CK['home']
                break
            _ck_th.Event().wait(0.2)
        try:
            if home is None:
                home = _ck_orig_home(sp, False)
            ok = isinstance(home, dict) and bool(home.get('list') or home.get('class'))
            nc = len(home.get('class', [])) if isinstance(home, dict) else 0
            nl = len(home.get('list', [])) if isinstance(home, dict) else 0
            _ck_add('首页检测', ok, '分类 %s 个，首页片单 %s 条' % (nc, nl))
        except Exception as e:
            _ck_add('首页检测', False, '%s: %s' % (type(e).__name__, e))
        vod = None
        classes = []
        if isinstance(home, dict):
            classes = [c for c in home.get('class', [])
                       if str(c.get('type_id')) != '__check__']
        if classes:
            tid = str(classes[0].get('type_id'))
            try:
                cat = _ck_orig_cat(sp, tid, '1', False, {})
                lst = cat.get('list', []) if isinstance(cat, dict) else []
                if lst:
                    vod = lst[0]
                _ck_add('分类检测', bool(lst),
                        '分类「%s」第一页 %s 条' % (classes[0].get('type_name'), len(lst)))
            except Exception as e:
                _ck_add('分类检测', False, '%s: %s' % (type(e).__name__, e))
        else:
            _ck_add('分类检测', False, '首页没拿到分类表')
        det = None
        if globals().get('_CK_NO_DETAIL'):
            _ck_add('详情检测', None, '本站点开直接转全网搜索，没有详情页（设计如此）')
            det = 'skip'
        elif vod:
            try:
                d = _ck_orig_detail(sp, [vod.get('vod_id')])
                dl = d.get('list', []) if isinstance(d, dict) else []
                if dl:
                    det = dl[0]
                ok = bool(det) and bool(det.get('vod_play_url') or det.get('vod_play_from')
                                         or det.get('vod_name'))
                _ck_add('详情检测', ok,
                        '%s：线路 %s' % (vod.get('vod_name'),
                                        (det.get('vod_play_from') or '无') if det else '打不开'))
            except Exception as e:
                _ck_add('详情检测', False, '%s: %s' % (type(e).__name__, e))
        else:
            _ck_add('详情检测', False, '分类没拿到片子，跳过')
        if det == 'skip':
            _ck_add('播放检测', None, '本站不提供播放，跳过')
        elif isinstance(det, dict) and det.get('vod_play_url'):
            try:
                flags = str(det.get('vod_play_from') or '').split('$$$')
                groups = str(det.get('vod_play_url') or '').split('$$$')
                flag = flags[0] if flags else ''
                ep = groups[0].split('#')[0] if groups and groups[0] else ''
                epid = ep.split('$', 1)[1] if '$' in ep else ep
                pr = _ck_orig_player(sp, flag, epid, [])
                url = pr.get('url') if isinstance(pr, dict) else None
                _ck_add('播放检测', bool(url),
                        '线路「%s」取址：%s %s' % (flag, '成功' if url else '空',
                                                   str(url)[:80] if url else ''))
            except Exception as e:
                _ck_add('播放检测', False, '%s: %s' % (type(e).__name__, e))
        elif det:
            _ck_add('播放检测', None, '本站无播放线路（只做推荐/展示），跳过')
        else:
            _ck_add('播放检测', False, '详情没打开，跳过')
    except Exception as e:
        _ck_add('检测异常', False, '%s: %s' % (type(e).__name__, e))
    finally:
        _CK['done'] = True


_ck_orig_home = Spider.homeContent
_ck_orig_cat = Spider.categoryContent
_ck_orig_detail = Spider.detailContent
_ck_orig_player = Spider.playerContent
_ck_orig_init = Spider.init


def _ck_init(self, extend=''):
    res = _ck_orig_init(self, extend)
    _ck_start(self)
    return res


Spider.init = _ck_init


def _ck_home(self, filter=True):
    _ck_start(self)
    res = _ck_orig_home(self, filter)
    if _CK.get('home') is None and isinstance(res, dict):
        _CK['home'] = res
    if isinstance(res, dict) and isinstance(res.get('class'), list):
        cls = [c for c in res['class'] if str(c.get('type_id')) != '__check__']
        res['class'] = [{'type_id': '__check__', 'type_name': '🔧检测'}] + cls
    return res


Spider.homeContent = _ck_home


def _ck_cat(self, tid, pg='1', filter=False, extend=None):
    if str(tid) == '__check__':
        _ck_start(self)
        t = _CK.get('thread')
        if t is not None and t.is_alive():
            t.join(25)
        cards = []
        if not _CK['done']:
            cards.append({'vod_id': '__check_running__',
                          'vod_name': '⏳ 检测进行中…', 'vod_pic': '',
                          'vod_remarks': '还没跑完，稍后再进来看'})
        for i, it in enumerate(_CK['items']):
            mark = '✅' if it['ok'] is True else ('❌' if it['ok'] is False else '⚪')
            cards.append({'vod_id': '__check_%d' % i,
                          'vod_name': '%s %s' % (mark, it['name']),
                          'vod_pic': '', 'vod_remarks': it['info'][:60]})
        if _CK['done'] and not cards:
            cards.append({'vod_id': '__check_none__', 'vod_name': '⚪ 暂无结果',
                          'vod_pic': '', 'vod_remarks': ''})
        return {'list': cards, 'page': 1, 'pagecount': 1,
                'limit': len(cards), 'total': len(cards)}
    return _ck_orig_cat(self, tid, pg, filter, extend)


Spider.categoryContent = _ck_cat


def _ck_detail(self, ids):
    if ids and str(ids[0]).startswith('__check_'):
        idx = str(ids[0])
        if idx == '__check_running__':
            return {'list': [{'vod_id': idx, 'vod_name': '⏳ 检测进行中',
                              'vod_content': '检测还在后台跑，稍等一会儿再进「🔧检测」看。'}]}
        try:
            i = int(idx.rsplit('_', 1)[1])
            it = _CK['items'][i]
            mark = '✅ 通过' if it['ok'] is True else ('❌ 失败' if it['ok'] is False else '⚪ 跳过')
            return {'list': [{'vod_id': idx,
                              'vod_name': '%s：%s' % (it['name'], mark),
                              'vod_content': it['info']}]}
        except Exception:
            return {'list': [{'vod_id': idx, 'vod_name': '检测结果',
                              'vod_content': '结果已过期，重新打开站点再看。'}]}
    return _ck_orig_detail(self, ids)


Spider.detailContent = _ck_detail
