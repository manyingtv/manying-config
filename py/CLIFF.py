# -*- coding: utf-8 -*-
# CLIFF
# 后端：https://watchcliff.com（官方网页版接口）
# 试验上站，成品下站。免费集现取签名 m3u8，付费集后端锁只标金币。
# v3 首页纯种子零网络秒出+分类种子+海报代理缓存；播放选低码率(<=900k)+清单分片走localProxy同路+CDN竞速+预取防卡；SSLError自带unverified TLS1.2传输。
import json
import re
import sys
import threading
import time

sys.path.append('..')
from base.spider import Spider  # noqa: E402


class Spider(Spider):
    host = 'https://api.watchcliff.com'
    hosts = ['https://api.watchcliff.com', 'https://watchcliff.com',
             'https://www.watchcliff.com', 'http://api.watchcliff.com',
             'http://watchcliff.com']
    headers = {
        'User-Agent': 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36',
        'Origin': 'https://watchcliff.com',
        'Referer': 'https://watchcliff.com/',
        'Accept': 'application/json',
    }
    _cache = {}
    _refreshing = set()
    _lock = threading.Lock()
    _genres = ['BL', 'Drama', 'Historical', 'Mystery', '로맨스']
    _seed = [{"slug": "no-way-out", "title": "NO WAY OUT", "posterUrl": "/api/assets/2fb4b24c-3db0-4c5e-8306-a013e9658b27", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "work-878d8b", "title": "亚当x夏娃", "posterUrl": "/api/assets/531b81aa-d46b-47dc-a33a-51dd223a17b1", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "Black Latte"}}, {"slug": "out-of-line", "title": "OUT OF LINE", "posterUrl": "/api/assets/0df6598e-092e-467a-b546-93a1963484de", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "CLIFF STUDIO"}}, {"slug": "work-5guuvs", "title": "侵蚀2", "posterUrl": "/api/assets/2fd2ebbf-5c66-44d6-a8e0-b64e600133ca", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "love-at-first-lie", "title": "始于初谎的爱恋", "posterUrl": "/api/assets/86685d02-f269-4353-b8e3-7a3b14598796", "episodeCount": 34, "year": 2026, "genres": ["BL"], "channel": {"name": "itsnormalla"}}, {"slug": "bedside-rivals", "title": "枕边对手", "posterUrl": "/api/assets/4b08104e-27d4-40c7-96a3-e996234eef40", "episodeCount": 3, "year": 2026, "genres": ["BL"], "channel": {"name": "WENSI"}}, {"slug": "buddy-bloody-my-buddy", "title": "BUDDY, BLOODY, MY BUDDY", "posterUrl": "/api/assets/3f83b924-6066-4e05-b765-cd3f527e3293", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "PRIME BEFORE DAWN"}}, {"slug": "minhaicore", "title": "Minh Ai Core Exclusive 밍아이코어 익스클루시브", "posterUrl": "/api/assets/d13f8e6d-b9f9-4b3c-b12e-c595448a9711", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "Minh Ai Core 밍아이코어"}}, {"slug": "work-003215", "title": "侵蚀", "posterUrl": "/api/assets/22dbe7d4-b25c-4930-96fa-c47f22f72319", "episodeCount": 7, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "call-my-bluff", "title": "CALL MY BLUFF", "posterUrl": "/api/assets/f076bba5-0547-44c1-b928-7c7e0402a6d1", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "CLIFF STUDIO"}}, {"slug": "last-call", "title": "LAST CALL", "posterUrl": "/api/assets/b6d696f1-fe90-4632-bbdc-1358731edf79", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "FLOTCAT"}}, {"slug": "return-the-favor", "title": "施惠", "posterUrl": "/api/assets/4cf47df6-6e15-4fee-a76b-51781dd6e8da", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "MOONLAN  FILM"}}, {"slug": "bare", "title": "BARE", "posterUrl": "/api/assets/db9b75df-98a1-4198-b5d3-be31cf345669", "episodeCount": 11, "year": 2026, "genres": ["BL"], "channel": {"name": "wuc-dc"}}, {"slug": "physical", "title": "肉体劳动契约关系", "posterUrl": "/api/assets/1cd73e8e-f357-4218-9b35-f4c3bcfa5e9d", "episodeCount": 11, "year": 2026, "genres": ["BL"], "channel": {"name": "D.FAULT in the COZY BIN"}}, {"slug": "xxdd", "title": "DO or DIE（镜外：绯簪）", "posterUrl": "/api/assets/dc12755a-cafb-4cdd-9221-a0e989aa5008", "episodeCount": 30, "year": 2026, "genres": ["BL"], "channel": {"name": "XXDD"}}, {"slug": "my-seat", "title": "MY SEAT", "posterUrl": "/api/assets/17843364-227a-47ac-b926-6eb692308fe0", "episodeCount": 16, "year": 2026, "genres": ["BL"], "channel": {"name": "BELLSCENE(벨씬)"}}, {"slug": "offside", "title": "OFFSIDE", "posterUrl": "/api/assets/8c0af970-cc9a-4cb9-acb5-849b8ac498d0", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "studio kiwi"}}, {"slug": "work-2l9wv2", "title": "CRACK", "posterUrl": "/api/assets/d6863c5f-4aa4-43c4-8063-32631662f4b1", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "NUOYE-ii"}}, {"slug": "work-h1d4n7", "title": "NOCTIS", "posterUrl": "/api/assets/c27b423a-8f95-4918-a3fa-0f221f2f4405", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "AILUB STUDIO"}}, {"slug": "work-qcy47q", "title": "出口EXIT", "posterUrl": "/api/assets/6bec6098-e1c2-4123-98b9-b329fe967557", "episodeCount": 24, "year": 2026, "genres": ["BL"], "channel": {"name": "Maruru"}}]

    _seed_cat = {'popular': [{'slug': 'no-way-out', 'title': 'NO WAY OUT', 'posterUrl': '/api/assets/2fb4b24c-3db0-4c5e-8306-a013e9658b27', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'work-878d8b', 'title': '亚当x夏娃', 'posterUrl': '/api/assets/531b81aa-d46b-47dc-a33a-51dd223a17b1', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Black Latte'}}, {'slug': 'out-of-line', 'title': 'OUT OF LINE', 'posterUrl': '/api/assets/0df6598e-092e-467a-b546-93a1963484de', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CLIFF STUDIO'}}, {'slug': 'work-5guuvs', 'title': '侵蚀2', 'posterUrl': '/api/assets/2fd2ebbf-5c66-44d6-a8e0-b64e600133ca', 'episodeCount': 6, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'love-at-first-lie', 'title': '始于初谎的爱恋', 'posterUrl': '/api/assets/86685d02-f269-4353-b8e3-7a3b14598796', 'episodeCount': 34, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'itsnormalla'}}, {'slug': 'bedside-rivals', 'title': '枕边对手', 'posterUrl': '/api/assets/4b08104e-27d4-40c7-96a3-e996234eef40', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'WENSI'}}, {'slug': 'buddy-bloody-my-buddy', 'title': 'BUDDY, BLOODY, MY BUDDY', 'posterUrl': '/api/assets/3f83b924-6066-4e05-b765-cd3f527e3293', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'PRIME BEFORE DAWN'}}, {'slug': 'minhaicore', 'title': 'Minh Ai Core Exclusive 밍아이코어 익스클루시브', 'posterUrl': '/api/assets/d13f8e6d-b9f9-4b3c-b12e-c595448a9711', 'episodeCount': 9, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Minh Ai Core 밍아이코어'}}, {'slug': 'work-003215', 'title': '侵蚀', 'posterUrl': '/api/assets/22dbe7d4-b25c-4930-96fa-c47f22f72319', 'episodeCount': 7, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'call-my-bluff', 'title': 'CALL MY BLUFF', 'posterUrl': '/api/assets/f076bba5-0547-44c1-b928-7c7e0402a6d1', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CLIFF STUDIO'}}], 'updated': [{'slug': 'work-cpvntr', 'title': '我的搭档是爱神|Arrow & Thread', 'posterUrl': '/api/assets/e8b74bb1-e8a2-4fa7-a625-cb55e9b11f97', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'missdavid'}}, {'slug': 'work-3nooej', 'title': '〈刻印〉 IMPRINT', 'posterUrl': '/api/assets/d29f8b02-0c89-45a6-ba39-74eba3061f85', 'episodeCount': 4, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'KROCKET'}}, {'slug': 'corss-the-line', 'title': 'CROSS THE LINE', 'posterUrl': '/api/assets/e0d06574-e3ee-4de6-98a1-321c75eef306', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CROSS THE LINE|边界之外'}}, {'slug': 'pure-obsession', 'title': '纯粹执念', 'posterUrl': '/api/assets/80652a0e-d232-443f-8249-29855f392674', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '성경김'}}, {'slug': 'side-effect', 'title': 'SIDE EFFECT', 'posterUrl': '/api/assets/b64035bc-bc62-404d-b018-726bcb9a6b0f', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'whatif'}}, {'slug': 'off-guard', 'title': 'Off Guard', 'posterUrl': '/api/assets/ae5e1b15-fb11-4896-8708-7b86c448e084', 'episodeCount': 11, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'IJO'}}, {'slug': 'crunch-the-mint', 'title': 'Crunch the Mint', 'posterUrl': '', 'episodeCount': 24, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Halomarg Studio'}}, {'slug': 'work-24wtmi', 'title': 'BLIND SPOT', 'posterUrl': '/api/assets/a307064d-f2d4-4043-8e28-53d006d507e6', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NOLLE'}}, {'slug': 'work-9ll93i', 'title': '下一句', 'posterUrl': '/api/assets/91e18d1c-fcdf-400a-8dc4-6b885badd35f', 'episodeCount': 19, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '七月安'}}, {'slug': 'work-jms9sm', 'title': '교전 : ENGAGEMENT', 'posterUrl': '/api/assets/fa733eac-9871-47f5-87bd-b770c5c1ffe7', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'MACAfilms'}}], 'BL': [{'slug': 'work-3nooej', 'title': '〈刻印〉 IMPRINT', 'posterUrl': '/api/assets/d29f8b02-0c89-45a6-ba39-74eba3061f85', 'episodeCount': 4, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'KROCKET'}}, {'slug': 'corss-the-line', 'title': 'CROSS THE LINE', 'posterUrl': '/api/assets/e0d06574-e3ee-4de6-98a1-321c75eef306', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CROSS THE LINE|边界之外'}}, {'slug': 'runren', 'title': 'RUN, REN', 'posterUrl': '/api/assets/b671a14b-767c-435a-9705-6c0406dd6eb6', 'episodeCount': 2, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Donhanaa'}}, {'slug': 'work-sdd08c', 'title': 'The Forbidden Touch 唯你可触', 'posterUrl': '/api/assets/56593b30-d21c-4f83-869c-aa112e26fead', 'episodeCount': 17, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'ZH泓'}}, {'slug': 'detour', 'title': 'DETOUR', 'posterUrl': '/api/assets/fd0be941-ba10-4009-a724-5f8bf4d17507', 'episodeCount': 2, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'MUREMUR'}}, {'slug': 'work-24wtmi', 'title': 'BLIND SPOT', 'posterUrl': '/api/assets/a307064d-f2d4-4043-8e28-53d006d507e6', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NOLLE'}}, {'slug': 'byathread', 'title': '一线生机 [By a Thread]', 'posterUrl': '/api/assets/4faeeea0-b27b-4f0a-847c-bc40913d1510', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Corundum Tales'}}, {'slug': 'a-summer-in-blue', 'title': 'A SUMMER IN BLUE', 'posterUrl': '/api/assets/053bf9e3-1ef0-41c6-bcf8-ebe055b5ae54', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'BLUVOID'}}, {'slug': 'work-ce8aac', 'title': '无面之夜 veil', 'posterUrl': '/api/assets/ff66dc2f-6aba-4a31-ad55-8e40c065476b', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '로베'}}, {'slug': 'the-last-prayer', 'title': 'THE LAST PRAYER', 'posterUrl': '/api/assets/45bd9bb4-df8e-4e02-b0ba-f477be0aa5ec', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NORTHFIELD PICTURES'}}], 'Drama': [{'slug': 'debut-or-deleted', 'title': '出道失败，数据将被删除', 'posterUrl': '/api/assets/43188fa8-0d96-41c8-a2d1-eee46a80b384', 'episodeCount': 2, 'year': 2026, 'genres': ['Drama'], 'channel': {'name': '무적함대'}}, {'slug': 'work-97bae1', 'title': '救赎少年', 'posterUrl': '/api/assets/f24c3b82-7479-4d76-a026-ace84e41bdeb', 'episodeCount': 8, 'year': 2026, 'genres': ['Drama'], 'channel': {'name': 'lobeCAT'}}], 'Historical': [{'slug': 'the-assassin-s-last-dance', 'title': '刺客的最后一支舞', 'posterUrl': '/api/assets/039bbcf3-5b7c-427d-9b38-de71aaa9b35f', 'episodeCount': 2, 'year': 2026, 'genres': ['Historical'], 'channel': {'name': 'Afterglow Studios'}}], 'Mystery': [{'slug': 'summererror', 'title': 'SUMMER ERROR', 'posterUrl': '/api/assets/251f3037-e1f0-492e-b57d-29a7b4bdd82d', 'episodeCount': 4, 'year': 2026, 'genres': ['Mystery'], 'channel': {'name': 'CHARNA'}}, {'slug': 'work-752462', 'title': '禁忌男鬼（MY TABOO GHOST）第二季', 'posterUrl': '/api/assets/db2d694d-6218-40c9-9988-d23d55208b46', 'episodeCount': 8, 'year': 2026, 'genres': ['Mystery'], 'channel': {'name': '黑化的老六'}}], '로맨스': [{'slug': 'after-work-us', 'title': '下班后的我们', 'posterUrl': '/api/assets/c9f1d2c6-99bd-43f9-9458-3e69f7b73049', 'episodeCount': 0, 'year': 2026, 'genres': ['BL', '로맨스'], 'channel': {'name': 'GAMBIT STUDIO'}}]}
    _seed_total = {'popular': 142, 'updated': 132, 'BL': 134, 'Drama': 2, 'Historical': 1, 'Mystery': 2, '로맨스': 1}
    _pic_cache = {}
    _plist_cache = {}
    _seg_cache = {}
    _seg_order = {}
    _play_ready = {}
    _prefetching = set()
    _play_locks = {}
    _seg_locks = {}

    def init(self, extend=''):
        pass  # 首页纯种子零网络, 不预拉不占带宽

    def getName(self):
        return 'CLIFF'

    def _ctx(self, tls12=False):
        import ssl
        ctx = ssl._create_unverified_context()
        try:
            ctx.set_ciphers('DEFAULT@SECLEVEL=1')
        except Exception:
            pass
        if tls12:
            try:
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                ctx.maximum_version = ssl.TLSVersion.TLSv1_2
            except Exception:
                pass
        try:
            ctx.set_alpn_protocols(['http/1.1'])
        except Exception:
            pass
        return ctx

    def _raw(self, url, method='GET', timeout=8):
        # 自带传输绕开壳fetch的SSLError: unverified+TLS1.2优先, 再默认TLS
        import gzip as _gz
        import urllib.request
        headers = dict(self.headers)
        if method == 'POST':
            headers['Content-Type'] = 'application/json'
        last = None
        for tls12 in (True, False):
            try:
                req = urllib.request.Request(
                    url, headers=headers,
                    data=b'{}' if method == 'POST' else None, method=method)
                with urllib.request.urlopen(req, timeout=timeout,
                                            context=self._ctx(tls12)) as r:
                    try:
                        body = r.read()
                    except Exception as e:
                        body = getattr(e, 'partial', b'') or b''
                        if not body:
                            raise
                if body[:2] == b'\x1f\x8b':
                    body = _gz.decompress(body)
                return json.loads(body.decode('utf-8', 'ignore'))
            except Exception as e:
                last = e
        raise last or Exception('raw fail')

    def _req(self, path, method='GET', timeout=8, max_hosts=5):
        last = None
        hosts = [self.host] + [h for h in self.hosts if h != self.host]
        for host in hosts[:max_hosts]:
            url = host + path
            try:
                data = self._raw(url, method, timeout)
                if data:
                    if host.startswith('https://'):
                        self.host = host
                    return data
            except Exception as e:
                last = e
            try:  # 壳fetch兜底
                if method == 'POST':
                    resp = self.post(url, data='{}', headers=dict(
                        self.headers, **{'Content-Type': 'application/json'}), timeout=timeout)
                else:
                    resp = self.fetch(url, headers=self.headers, timeout=timeout)
                data = resp.json()
                if data:
                    if host.startswith('https://'):
                        self.host = host
                    return data
            except Exception as e:
                last = e
        raise last or Exception('empty response')

    def _bg_refresh(self, params, offset=0, delay=0):
        key = (tuple(sorted(params.items())), offset)
        with self._lock:
            if key in self._refreshing:
                return
            hit = self._cache.get(key)
            if hit and time.time() - hit[0] < 600:
                return
            self._refreshing.add(key)
        def run():
            if delay:
                time.sleep(delay)
            try:
                self._page(params, offset)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._refreshing.discard(key)
        threading.Thread(target=run, daemon=True).start()

    def _page(self, params, offset=0):
        key = (tuple(sorted(params.items())), offset)
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        from urllib.parse import quote
        q = '&'.join('%s=%s' % (k, quote(str(v))) for k, v in params.items())
        data = self._req('/api/catalog?locale=zh-Hans&%s&offset=%d&limit=10' % (q, offset)).get('data') or {}
        if data.get('genres'):
            self._genres = data['genres']
        self._cache[key] = (time.time(), data)
        return data

    def _pic(self, w):
        pic = w.get('posterUrl') or w.get('heroUrl') or ''
        if pic.startswith('/'):
            pic = 'https://api.watchcliff.com' + pic
        if pic:
            try:  # 海报走本机代理同路(unverified TLS), 壳直连SSL破图
                from urllib.parse import quote
                return self.getProxyUrl() + '&url=' + quote(pic, safe='')
            except Exception:
                pass
        return pic

    def _vod(self, w):
        pic = self._pic(w)
        ch = (w.get('channel') or {}).get('name') or ''
        remarks = '%s集' % w.get('episodeCount') if w.get('episodeCount') else ''
        if ch:
            remarks = (remarks + ' ' + ch).strip()
        return {'vod_id': w.get('slug'), 'vod_name': (w.get('title') or '').strip(),
                'vod_pic': pic, 'vod_remarks': remarks, 'vod_year': w.get('year')}

    def homeContent(self, filter):
        classes = [{'type_id': 'all', 'type_name': '全部'},
                   {'type_id': 'recent', 'type_name': '最新更新'}]
        classes += [{'type_id': 'genre:' + g, 'type_name': g} for g in self._genres]
        return {'class': classes, 'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        works = self._seed_cat.get('updated') or self._seed
        return {'list': [self._vod(w) for w in works]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, int(pg or 1))
        if tid == 'recent':
            params, seed_key = {'sort': 'updated'}, 'updated'
        elif str(tid).startswith('genre:'):
            params, seed_key = {'genre': str(tid)[6:]}, str(tid)[6:]
        else:
            params, seed_key = {'sort': 'popular'}, 'popular'
        key = (tuple(sorted(params.items())), (pg - 1) * 10)
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < 600:
            works = hit[1].get('works') or []
            total = hit[1].get('total') or len(works)
        elif pg == 1:
            # 分类种子秒出, 后台延迟刷新供下次进入, 不堵首屏和海报
            self._bg_refresh(params, 0, delay=3)
            works = self._seed_cat.get(seed_key) or self._seed
            total = self._seed_total.get(seed_key) or len(works)
        else:
            try:
                data = self._page(params, (pg - 1) * 10)
                works = data.get('works') or []
                total = data.get('total') or len(works)
            except Exception:
                works, total = [], self._seed_total.get(seed_key) or 0
        return {'list': [self._vod(w) for w in works], 'page': pg,
                'pagecount': max(1, (total + 9) // 10), 'total': total}

    def searchContent(self, key, quick, pg='1'):
        pg = max(1, int(pg or 1))
        try:
            data = self._page({'q': key}, (pg - 1) * 10)
            works = data.get('works') or []
            total = data.get('total') or len(works)
        except Exception:
            k = str(key).lower()
            works = [w for w in self._seed if k in (w.get('title') or '').lower()]
            total = len(works)
        return {'list': [self._vod(w) for w in works], 'page': pg,
                'pagecount': max(1, (total + 9) // 10), 'total': total}

    def detailContent(self, ids):
        slug = ids[0] if isinstance(ids, (list, tuple)) else ids
        slug = str(slug or '').strip()
        try:
            from urllib.parse import quote
            data = self._req('/api/works/%s?locale=zh-Hans' % quote(slug), timeout=6, max_hosts=2).get('data') or {}
            if not data.get('work'):
                raise Exception('no work')
        except Exception as e:
            seed = next((w for w in self._seed if w.get('slug') == slug), {})
            vod = self._vod(seed) if seed else {'vod_id': slug, 'vod_name': slug,
                                                'vod_pic': '', 'vod_remarks': ''}
            vod.update({'vod_content': '详情接口连不上（%s），开 VPN 再试' % type(e).__name__,
                        'vod_play_from': 'CLIFF', 'vod_play_url': '连不上$locked:x'})
            return {'list': [vod]}
        w = data.get('work') or {}
        eps = []
        for ep in (data.get('episodes') or []) + (data.get('specials') or []):
            name = (ep.get('title') or ('第%s集' % ep.get('number'))).strip()
            name = re.sub(r'[$#]', ' ', name)
            acc = ep.get('access') or {}
            if acc.get('state') == 'FREE':
                eps.append('%s$%s' % (name, ep.get('id')))
            else:
                coins = acc.get('priceCoins')
                label = '%s（%s金币）' % (name, coins) if coins else name + '（需解锁）'
                eps.append('%s$locked:%s' % (label, ep.get('id')))
        pic = self._pic(w)
        free_ids = [ep.get('id') for ep in (data.get('episodes') or []) + (data.get('specials') or [])
                    if (ep.get('access') or {}).get('state') == 'FREE'
                    and '预告' not in (ep.get('title') or '')][:1]
        if free_ids:  # 详情页后台预取前2个免费集, 点播秒出
            def _pre():
                for fid in free_ids:
                    try:
                        self._prepare_play(fid)
                    except Exception:
                        pass
            threading.Thread(target=_pre, daemon=True).start()
        return {'list': [{
            'vod_id': w.get('slug'), 'vod_name': (w.get('title') or '').strip(),
            'vod_pic': pic, 'vod_year': w.get('year'),
            'vod_remarks': '%s集' % w.get('episodeCount') if w.get('episodeCount') else '',
            'type_name': '/'.join(w.get('genres') or []),
            'vod_actor': (data.get('creator') or {}).get('name') or '',
            'vod_content': w.get('synopsis') or '',
            'vod_play_from': 'CLIFF', 'vod_play_url': '#'.join(eps),
        }]}

    @staticmethod
    def _find_url(obj):
        if isinstance(obj, str):
            return obj if '.m3u8' in obj or '.mp4' in obj else ''
        if isinstance(obj, dict):
            for k in ('url', 'playbackUrl', 'hlsUrl', 'source'):
                u = Spider._find_url(obj.get(k))
                if u:
                    return u
            for v in obj.values():
                u = Spider._find_url(v)
                if u:
                    return u
        if isinstance(obj, list):
            for v in obj:
                u = Spider._find_url(v)
                if u:
                    return u
        return ''

    def _fetch_bytes(self, url, timeout=8):
        import gzip as _gz
        import urllib.request
        last, partial = None, b''
        for tls12 in ((True, True) if timeout <= 8 else (True, False)):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=timeout,
                                            context=self._ctx(tls12)) as r:
                    body = r.read()
                if body[:2] == b'\x1f\x8b':
                    body = _gz.decompress(body)
                if body:
                    return body
                last = Exception('empty body')
            except Exception as e:
                last = e
                part = getattr(e, 'partial', b'') or b''
                if len(part) > len(partial):
                    partial = part
        if len(partial) > 1024:
            return partial
        raise last or Exception('fetch fail')

    @staticmethod
    def _allowed(url):
        from urllib.parse import urlparse
        host = (urlparse(str(url)).hostname or '').lower()
        return host.endswith('watchcliff.com') or host.endswith('mux.com')

    def _proxy(self, url, kind):
        from urllib.parse import quote
        u = self.getProxyUrl() + '&kind=' + kind + '&url=' + quote(url, safe='')
        if kind in ('master', 'plist'):
            u += '&name=play.m3u8'
        return u

    @staticmethod
    def _playlist_urls(text, base):
        from urllib.parse import urljoin
        urls = []
        for line in text.splitlines():
            line = line.strip()
            for m in re.finditer(r'URI="([^"]+)"', line):
                urls.append(urljoin(base, m.group(1)))
            if line and not line.startswith('#'):
                urls.append(urljoin(base, line))
        return urls

    def _rewrite_playlist(self, text, base):
        from urllib.parse import urljoin
        self._seg_order[base] = self._playlist_urls(text, base)
        out = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if 'URI="' in line:
                line = re.sub(r'URI="([^"]+)"',
                              lambda m: 'URI="%s"' % self._proxy(urljoin(base, m.group(1)), 'seg'),
                              line)
            elif not line.startswith('#'):
                line = self._proxy(urljoin(base, line), 'seg')
            out.append(line)
        return ('\n'.join(out) + '\n').encode()

    def _get_playlist(self, url):
        hit = self._plist_cache.get(url)
        if hit and time.time() - hit[0] < 1800:
            return hit[1]
        text = self._fetch_bytes(url, timeout=10).decode('utf-8', 'ignore')
        if '#EXTM3U' not in text:
            raise Exception('not playlist')
        body = self._rewrite_playlist(text, url)
        self._plist_cache[url] = (time.time(), body)
        return body

    def _seg_fetch(self, url):
        hit = self._seg_cache.get(url)
        if hit:
            return hit[1]
        with self._lock:
            lock = self._seg_locks.setdefault(url, threading.Lock())
        with lock:  # 预取与播放器请求同一分片只拉一趟
            hit = self._seg_cache.get(url)
            if hit:
                return hit[1]
            return self._seg_fetch_locked(url)

    def _seg_fetch_locked(self, url):
        body = self._fetch_bytes(url, timeout=8)
        with self._lock:
            if len(self._seg_cache) > 160:
                for k in sorted(self._seg_cache, key=lambda k: self._seg_cache[k][0])[:80]:
                    self._seg_cache.pop(k, None)
            self._seg_cache[url] = (time.time(), body)
        return body

    def _prefetch_urls(self, urls):
        todo = []
        with self._lock:
            for u in urls:
                if u not in self._seg_cache and u not in self._prefetching:
                    self._prefetching.add(u)
                    todo.append(u)
        def run(u):
            try:
                self._seg_fetch(u)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._prefetching.discard(u)
        for u in todo:
            threading.Thread(target=run, args=(u,), daemon=True).start()

    def _trigger_next(self, url):
        for order in list(self._seg_order.values()):
            if url in order:
                i = order.index(url)
                self._prefetch_urls(order[i + 1:i + 4])
                return

    def _build_proxy_master(self, master_url):
        # 选低码率档(<=900k最高, 如480p761k), 三家CDN竞速取最快, 清单/分片全走localProxy
        from urllib.parse import urljoin, urlparse, parse_qs
        hit = self._plist_cache.get('master:' + master_url)
        if hit and time.time() - hit[0] < 240:
            return self._proxy(master_url, 'master')
        text = self._fetch_bytes(master_url, timeout=8).decode('utf-8', 'ignore')
        audios, variants, pending = {}, [], None
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('#EXT-X-MEDIA:') and 'TYPE=AUDIO' in line:
                g = re.search(r'GROUP-ID="([^"]+)"', line)
                u = re.search(r'URI="([^"]+)"', line)
                if g and u:
                    audios[g.group(1)] = (line, urljoin(master_url, u.group(1)))
            elif line.startswith('#EXT-X-STREAM-INF'):
                pending = line
            elif line and not line.startswith('#') and pending:
                bw = re.search(r'BANDWIDTH=(\d+)', pending)
                variants.append({'bw': int(bw.group(1)) if bw else 0,
                                 'line': pending, 'url': urljoin(master_url, line)})
                pending = None
        if not variants:
            raise Exception('no variant')
        under = [v for v in variants if 0 < v['bw'] <= 900000]
        target = max(v['bw'] for v in under) if under else min(v['bw'] for v in variants)
        cands, seen = [], set()
        for v in variants:
            if v['bw'] != target:
                continue
            host = urlparse(v['url']).hostname or ''
            fam = next((f for f in ('edgemv', 'fastly', 'cfcdn') if f in host), host)
            cdn = (parse_qs(urlparse(v['url']).query).get('cdn') or [''])[0]
            want = {'edgemv': 'edgemv', 'fastly': 'fastly', 'cfcdn': 'cloudflare'}.get(fam)
            if fam in seen and cdn != want:
                continue
            cands = [c for c in cands if c[0] != fam] + [(fam, v)]
            seen.add(fam)
        results = {}
        def race(fam, v):
            t0 = time.time()
            try:
                rtext = self._fetch_bytes(v['url'], timeout=8).decode('utf-8', 'ignore')
                results[fam] = (time.time() - t0, v, rtext)  # 清单先通先用, 分片后台预取
            except Exception:
                pass
        threads = [threading.Thread(target=race, args=(f, v), daemon=True) for f, v in cands[:3]]
        for t in threads:
            t.start()
        deadline = time.time() + 15
        while not results and time.time() < deadline:
            time.sleep(0.1)  # 首家CDN先通先用, 不等最慢那家
        if not results:
            raise Exception('all cdn fail')
        _, win, rtext = min(results.values(), key=lambda x: x[0])
        self._plist_cache[win['url']] = (time.time(), self._rewrite_playlist(rtext, win['url']))
        self._prefetch_urls(self._seg_order.get(win['url'], [])[:7])
        audio_line = ''
        g = re.search(r'AUDIO="([^"]+)"', win['line'])
        if g and g.group(1) in audios:
            aline, aurl = audios[g.group(1)]
            def _audio_pre():
                try:
                    self._get_playlist(aurl)
                    self._prefetch_urls(self._seg_order.get(aurl, [])[:7])
                except Exception:
                    pass
            threading.Thread(target=_audio_pre, daemon=True).start()
            audio_line = re.sub(r'URI="[^"]+"', 'URI="%s"' % self._proxy(aurl, 'plist'), aline)
        master = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-INDEPENDENT-SEGMENTS\n'
        if audio_line:
            master += audio_line + '\n'
        master += win['line'] + '\n' + self._proxy(win['url'], 'plist') + '\n'
        self._plist_cache['master:' + master_url] = (time.time(), master.encode())
        return self._proxy(master_url, 'master')

    def _prepare_play(self, vid):
        with self._lock:
            lock = self._play_locks.setdefault(str(vid), threading.Lock())
        with lock:  # 详情预取与点播共用一趟, 不重复抢带宽
            return self._prepare_play_locked(vid)

    def _prepare_play_locked(self, vid):
        hit = self._play_ready.get(str(vid))
        if hit and time.time() - hit[0] < 240:
            return hit[1]
        data = self._req('/api/episodes/%s/playback?locale=zh-Hans' % vid,
                         method='POST', timeout=8, max_hosts=2)
        url = self._find_url(data)
        if not url:
            return ''
        if '.m3u8' in url:
            try:
                proxy_url = self._build_proxy_master(url)
                self._play_ready[str(vid)] = (time.time(), proxy_url)
                return proxy_url
            except Exception:
                return url  # 代理构建失败回原主清单, 不缓存
        return url

    def playerContent(self, flag, vid, vip_flags):
        if str(vid).startswith('locked:'):
            return {'jx': 0, 'parse': 0, 'url': ''}
        try:
            url = self._prepare_play(vid)
        except Exception:
            url = ''
        return {'jx': 0, 'parse': 0, 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'],
                           'Origin': self.host, 'Referer': self.host + '/'}}

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4)(\?|$)', str(url), re.I)) or 'kind=master' in str(url) or 'play.m3u8' in str(url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        import urllib.request
        from urllib.parse import unquote
        url = unquote((param or {}).get('url') or '')
        kind = (param or {}).get('kind') or ''
        if kind in ('master', 'plist', 'seg'):
            if not self._allowed(url):
                return None
            try:
                if kind == 'master':
                    hit = self._plist_cache.get('master:' + url)
                    if not hit or time.time() - hit[0] >= 240:
                        self._build_proxy_master(url)
                        hit = self._plist_cache.get('master:' + url)
                    return [200, 'application/vnd.apple.mpegurl', hit[1]]
                if kind == 'plist':
                    return [200, 'application/vnd.apple.mpegurl', self._get_playlist(url)]
                body = self._seg_fetch(url)
                self._trigger_next(url)
                mime = 'video/MP2T' if '.ts' in url else 'audio/aac' if '.aac' in url else 'video/mp4'
                return [200, mime, body]
            except Exception:
                return None
        if 'watchcliff.com' not in url:
            return None
        hit = self._pic_cache.get(url)
        if hit and time.time() - hit[0] < 3600:
            return [200, 'image/jpeg', hit[1]]
        for u in (url, url.replace('api.watchcliff.com', 'watchcliff.com')):
            try:
                req = urllib.request.Request(u, headers=self.headers)
                with urllib.request.urlopen(req, timeout=8,
                                            context=self._ctx(True)) as r:
                    try:
                        body = r.read()
                    except Exception as e:  # IncompleteRead 用已读部分
                        body = getattr(e, 'partial', b'') or b''
                    if body:
                        if len(self._pic_cache) > 200:
                            self._pic_cache.clear()
                        self._pic_cache[url] = (time.time(), body)
                        return [200, 'image/jpeg', body]
            except Exception:
                continue
        return None
