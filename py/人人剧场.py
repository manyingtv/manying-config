# -*- coding: utf-8 -*-
# 人人剧场
# 后端：https://rrsp-api.kejiqianxian.com:60425（源头现成 py 同后端）
# 海外沙箱该端口空回复/超时，家里电视为准。
import json
import re
import sys

sys.path.append('..')
from base.spider import Spider  # noqa: E402

ADULT_WORDS = ('成人', '情色', '伦理', '福利', '写真', '19禁', '18禁', 'AV', '三级')
CAIJI_WORDS = ('360资源', '极速m3u8', '暴风', '红牛', '卧龙', '量子资源', '采集', '磁力', '网盘')
PARSE_HOSTS = ('iqiyi.com', 'v.qq.com', 'youku.com', 'mgtv.com', 'bilibili.com')


class Spider(Spider):
    host = 'https://rrsp-api.kejiqianxian.com:60425'
    headers = {
        'User-Agent': 'rrsp.wang',
        'Accept': 'application/json, text/plain, */*',
        'Content-Type': 'application/json',
        'accept-language': 'zh-CN',
        'origin': '*',
    }
    classes = [
        ('1', '电影'), ('2', '电视剧'), ('3', '综艺'), ('5', '动漫'),
        ('4', '纪录片'), ('6', '短剧'), ('7', '特别节目'), ('8', '少儿内容'),
    ]

    def init(self, extend=''):
        pass

    def getName(self):
        return '人人剧场'

    def _post(self, path, payload):
        resp = self.post(self.host + path, data=json.dumps(payload),
                         headers=self.headers, timeout=8, verify=False)
        return resp.json()

    @staticmethod
    def _bad_text(text):
        t = str(text or '')
        return any(w in t for w in ADULT_WORDS + CAIJI_WORDS)

    def homeContent(self, filter):
        return {'class': [{'type_id': i, 'type_name': n} for i, n in self.classes]}

    def homeVideoContent(self):
        return self.categoryContent('6', 1, {}, {})

    def categoryContent(self, tid, pg, filter, extend):
        try:
            data = self._post('/api.php/main_program/moviesAll/', {
                'type': str(tid), 'sort': 'vod_time', 'area': '', 'style': '',
                'time': '', 'pay': '', 'page': pg, 'limit': '60',
            })['data']
            return {'list': self._vods(data.get('list') or []),
                    'pagecount': data.get('pagecount', 1), 'page': pg}
        except Exception:
            return {'list': [], 'pagecount': 1, 'page': pg}

    def searchContent(self, key, quick, pg='1'):
        if str(pg) != '1' or self._bad_text(key):
            return {'list': [], 'page': pg}
        try:
            data = self._post('/api.php/search/syntheticalSearch/', {'keyword': key})['data']
            vods = self._vods(data.get('chasingFanCorrelation') or [])
            vods += self._vods(data.get('moviesCorrelation') or [])
            return {'list': vods, 'page': pg}
        except Exception:
            return {'list': [], 'page': pg}

    def detailContent(self, ids):
        try:
            d = self._post('/api.php/player/details/', {'id': str(ids[0])})['detailData']
        except Exception:
            return {'list': []}
        if self._bad_text(d.get('vod_name')) or self._bad_text(d.get('vod_class')):
            return {'list': []}
        play_from, play_url = self._clean_lines(d.get('vod_play_from'), d.get('vod_play_url'))
        return {'list': [{
            'vod_id': d.get('vod_id'), 'vod_name': d.get('vod_name'),
            'vod_pic': d.get('vod_pic'), 'vod_remarks': d.get('vod_remarks'),
            'vod_year': d.get('vod_year'), 'vod_area': d.get('vod_area'),
            'vod_actor': d.get('vod_actor'), 'vod_director': d.get('vod_director'),
            'vod_content': d.get('vod_content'), 'type_name': d.get('vod_class'),
            'vod_play_from': play_from, 'vod_play_url': play_url,
        }]}

    def _clean_lines(self, play_from, play_url):
        """只留官方直链候选：砍采集线路名、磁力/网盘、需网页解析的平台页。"""
        froms = str(play_from or '').split('$$$')
        groups = str(play_url or '').split('$$$')
        keep_f, keep_g = [], []
        for idx, group in enumerate(groups):
            name = froms[idx] if idx < len(froms) else '线路%d' % (idx + 1)
            if self._bad_text(name):
                continue
            eps = []
            for ep in group.split('#'):
                if '$' not in ep:
                    continue
                ep_name, ep_url = ep.split('$', 1)
                low = ep_url.lower()
                if low.startswith(('magnet:', 'thunder:')):
                    continue
                if any(h in low for h in PARSE_HOSTS):
                    continue
                eps.append(ep_name + '$' + ep_url)
            if eps:
                keep_f.append(name)
                keep_g.append('#'.join(eps))
        # 非 4K 线路排前，第一线路可播优先
        order = sorted(range(len(keep_f)), key=lambda i: ('4k' in keep_f[i].lower(), i))
        return '$$$'.join(keep_f[i] for i in order), '$$$'.join(keep_g[i] for i in order)

    def playerContent(self, flag, vid, vip_flags):
        url = ''
        try:
            data = self._post('/api.php/player/payVideoUrl/', {'url': vid})['data']
            cand = str((data or {}).get('url') or '')
            if cand.startswith('http') and not any(h in cand.lower() for h in PARSE_HOSTS):
                url = cand
        except Exception:
            pass
        if not url and str(vid).startswith('http') and not any(
                h in str(vid).lower() for h in PARSE_HOSTS):
            url = vid
        return {'jx': 0, 'parse': 0, 'url': url,
                'header': {'User-Agent': 'rrsp.wang', 'referer': 'https://docs.qq.com/'}}

    def _vods(self, arr):
        out = []
        for i in arr:
            if self._bad_text(i.get('vod_name')) or self._bad_text(i.get('vod_class')):
                continue
            out.append({
                'vod_id': i.get('vod_id'), 'vod_name': i.get('vod_name'),
                'vod_pic': i.get('vod_pic'),
                'vod_remarks': i.get('vod_remarks') or '',
                'vod_year': i.get('vod_year'),
            })
        return out

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4)(\?|$)', str(url), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return None
