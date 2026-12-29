# -*- coding: utf-8 -*-
# CLIFF
# 后端：https://watchcliff.com（官方网页版接口）
# 试验上站，成品下站。免费集现取签名 m3u8，付费集后端锁只标金币。
import json
import re
import sys
import time

sys.path.append('..')
from base.spider import Spider  # noqa: E402


class Spider(Spider):
    host = 'https://watchcliff.com'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36',
        'Origin': 'https://watchcliff.com',
        'Referer': 'https://watchcliff.com/',
        'Accept': 'application/json',
        'Accept-Encoding': 'gzip',
    }
    _cache = None
    _cache_at = 0

    def init(self, extend=''):
        pass

    def getName(self):
        return 'CLIFF'

    def _req(self, path, method='GET'):
        url = self.host + path
        last = None
        for _ in range(5):
            try:
                if method == 'POST':
                    resp = self.post(url, data='{}', headers=dict(
                        self.headers, **{'Content-Type': 'application/json'}), timeout=15)
                else:
                    resp = self.fetch(url, headers=self.headers, timeout=15)
                return resp.json()
            except Exception as e:  # 连接偶断，重试
                last = e
                time.sleep(1)
        raise last

    def _catalog(self):
        if self._cache and time.time() - self._cache_at < 600:
            return self._cache
        data = self._req('/api/catalog?locale=zh-Hans').get('data') or {}
        works = data.get('works') or data.get('recentWorks') or []
        seen, uniq = set(), []
        for w in works:
            if w.get('slug') and w['slug'] not in seen:
                seen.add(w['slug'])
                uniq.append(w)
        self._cache = (data, uniq)
        self._cache_at = time.time()
        return self._cache

    def _vod(self, w):
        pic = w.get('posterUrl') or w.get('heroUrl') or ''
        if pic.startswith('/'):
            pic = self.host + pic
        ch = (w.get('channel') or {}).get('name') or ''
        remarks = '%s集' % w.get('episodeCount') if w.get('episodeCount') else ''
        if ch:
            remarks = (remarks + ' ' + ch).strip()
        return {'vod_id': w.get('slug'), 'vod_name': (w.get('title') or '').strip(),
                'vod_pic': pic, 'vod_remarks': remarks, 'vod_year': w.get('year')}

    def homeContent(self, filter):
        classes = [{'type_id': 'all', 'type_name': '全部'},
                   {'type_id': 'recent', 'type_name': '最新更新'}]
        try:
            _, works = self._catalog()
            genres = []
            for w in works:
                for g in w.get('genres') or []:
                    if g not in genres:
                        genres.append(g)
            classes += [{'type_id': 'genre:' + g, 'type_name': g} for g in genres]
        except Exception:
            pass
        return {'class': classes}

    def homeVideoContent(self):
        return self.categoryContent('recent', 1, {}, {})

    def categoryContent(self, tid, pg, filter, extend):
        try:
            data, works = self._catalog()
            if tid == 'recent':
                works = data.get('recentWorks') or works
            elif str(tid).startswith('genre:'):
                g = str(tid)[6:]
                works = [w for w in works if g in (w.get('genres') or [])]
            pg = int(pg or 1)
            per = 30
            page = works[(pg - 1) * per: pg * per]
            return {'list': [self._vod(w) for w in page], 'page': pg,
                    'pagecount': max(1, (len(works) + per - 1) // per),
                    'total': len(works)}
        except Exception:
            return {'list': [], 'page': pg, 'pagecount': 1}

    def searchContent(self, key, quick, pg='1'):
        try:
            _, works = self._catalog()
            k = str(key).lower()
            hit = [w for w in works if k in (w.get('title') or '').lower()
                   or k in ((w.get('channel') or {}).get('name') or '').lower()]
            return {'list': [self._vod(w) for w in hit], 'page': pg}
        except Exception:
            return {'list': [], 'page': pg}

    def detailContent(self, ids):
        try:
            data = self._req('/api/works/%s?locale=zh-Hans' % ids[0]).get('data') or {}
        except Exception:
            return {'list': []}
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
        pic = w.get('posterUrl') or w.get('heroUrl') or ''
        if pic.startswith('/'):
            pic = self.host + pic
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

    def playerContent(self, flag, vid, vip_flags):
        if str(vid).startswith('locked:'):
            return {'jx': 0, 'parse': 0, 'url': ''}
        try:
            data = self._req('/api/episodes/%s/playback?locale=zh-Hans' % vid,
                             method='POST')
            url = self._find_url(data)
        except Exception:
            url = ''
        return {'jx': 0, 'parse': 0, 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'],
                           'Origin': self.host, 'Referer': self.host + '/'}}

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4)(\?|$)', str(url), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return None
