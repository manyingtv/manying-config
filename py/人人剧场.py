# -*- coding: utf-8 -*-
# 人人剧场
# 后端：https://rrsp-api.kejiqianxian.com:60425（源头现成 py 同后端）
# 海外沙箱该端口空回复/超时，家里电视为准。电视开VPN走海外节点也会被封，须直连。
# 2026-12-29 电视有分类没资源：超时8秒放宽20秒+重试一次，分类失败出诊断卡写明错误。
# 2026-12-29 电视诊断卡 HTTPSConnectionPool 连不上：多路回退
# https:60425→http:60425→https:443→http:80→rrsp.wang 同四路，每路6秒，
# 通的那路记住后续直用；全失败诊断卡逐路写错误。
# 2026-12-29 自己挖app包resources.arsc：3个domain.json配置地址明文，
# 现返回https://duoduoshipin.vip。运行时拉配置拿现行域名排前，旧后端垫底。
import json
import re
import sys

sys.path.append('..')
from base.spider import Spider  # noqa: E402

ADULT_WORDS = ('成人', '情色', '伦理', '福利', '写真', '19禁', '18禁', 'AV', '三级')
CAIJI_WORDS = ('360资源', '极速m3u8', '暴风', '红牛', '卧龙', '量子资源', '采集', '磁力', '网盘')
PARSE_HOSTS = ('iqiyi.com', 'v.qq.com', 'youku.com', 'mgtv.com', 'bilibili.com')


class Spider(Spider):
    host = 'https://duoduoshipin.vip'
    domain_urls = [
        'http://api.renren.fan/domain.json',
        'http://118.89.209.131/domain.json',
        'http://q1qfxuqzr.sabkt.gdipper.com/domain.json',
    ]
    hosts = [
        'https://duoduoshipin.vip',
        'https://api.duoduoshipin.vip',
        'http://duoduoshipin.vip',
        'https://duoduoshipin.vip:60425',
        'https://rrsp-api.kejiqianxian.com:60425',
        'http://rrsp-api.kejiqianxian.com:60425',
        'https://rrsp-api.kejiqianxian.com',
        'http://rrsp-api.kejiqianxian.com',
        'https://rrsp.wang:60425',
        'http://rrsp.wang:60425',
        'https://rrsp.wang',
        'http://rrsp.wang',
    ]
    _ok_host = None
    _route_errs = []
    headers = {
        'User-Agent': 'rrsp.wang',
        'Accept': 'application/json, text/plain, */*',
        'Content-Type': 'application/json',
        'accept-language': 'zh-CN',
        'origin': '*',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'cross-site',
        'sec-ch-ua': '"Not_A Brand";v="8", "Chromium";v="120"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }
    classes = [
        ('1', '电影'), ('2', '电视剧'), ('3', '综艺'), ('5', '动漫'),
        ('4', '纪录片'), ('6', '短剧'), ('7', '特别节目'), ('8', '少儿内容'),
    ]

    def init(self, extend=''):
        pass

    def getName(self):
        return '人人剧场'

    def _refresh_domain(self):
        if getattr(self, '_domain_done', False):
            return
        self._domain_done = True
        for url in self.domain_urls:
            try:
                resp = self.get(url, headers={'User-Agent': 'rrsp.wang'}, timeout=4)
                cfg = resp.json()
                item = cfg[0] if isinstance(cfg, list) and cfg else cfg
                domain = str(item.get('domain') or '').strip()
                scheme = str(item.get('scheme') or 'https://')
                if domain:
                    new = [scheme + domain, 'https://api.' + domain,
                           'http://' + domain, scheme + domain + ':60425']
                    self.hosts = new + [h for h in self.hosts if h not in new]
                    return
            except Exception:
                continue

    def _post(self, path, payload):
        self._refresh_domain()
        routes = ([self._ok_host] if self._ok_host else []) + \
            [h for h in self.hosts if h != self._ok_host]
        errs = []
        for host in routes:
            try:
                resp = self.post(host + path, data=json.dumps(payload),
                                 headers=self.headers, timeout=6, verify=False)
                data = resp.json()
                if not isinstance(data, dict) or 'data' not in data and 'detailData' not in data:
                    raise ValueError('回包无data: %s' % str(data)[:60])
                self._ok_host = host
                self.host = host
                return data
            except Exception as e:
                errs.append('%s=%s' % (host.replace('https://', 's://').replace('http://', '://'),
                                       type(e).__name__))
        self._route_errs = errs
        raise RuntimeError(' | '.join(errs))

    @staticmethod
    def _bad_text(text):
        t = str(text or '')
        return any(w in t for w in ADULT_WORDS + CAIJI_WORDS)

    def homeContent(self, filter):
        return {'class': [{'type_id': i, 'type_name': n} for i, n in self.classes]}

    def homeVideoContent(self):
        return self.categoryContent('', 1, {}, {})

    def categoryContent(self, tid, pg, filter, extend):
        try:
            data = self._post('/api.php/main_program/moviesAll/', {
                'type': str(tid), 'sort': 'vod_time', 'area': '', 'style': '',
                'time': '', 'pay': '', 'page': pg, 'limit': '60',
            })['data']
            vods = self._vods(data.get('list') or [])
            if not vods:
                vods = [self._diag('后端回了空列表')]
            return {'list': vods,
                    'pagecount': data.get('pagecount', 1), 'page': pg}
        except Exception as e:
            return {'list': [self._diag(str(e)[:220])],
                    'pagecount': 1, 'page': pg}

    def _diag(self, msg):
        return {'vod_id': 'diag', 'vod_name': '诊断:' + msg,
                'vod_pic': '', 'vod_remarks': '8路全试 开VPN会被封,关VPN直连试',
                'vod_year': ''}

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
