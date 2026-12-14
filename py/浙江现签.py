# -*- coding: utf-8 -*-
"""
浙江现签：宁波、台州、杭州、嘉兴、绍兴、东阳/衢江/江山共 19 台，
点台时现去各官方接口取签名直播地址。
"""

# ---- 采集/接口地址 ----
NINGBO_PAGE = 'https://www.ncmc.nbtv.cn/gbds/folder8458/NBTV%d/index.shtml'
NINGBO_PLAYER_HOST = 'web.ncmc.nbtv.cn'
NINGBO_SIGN_URL = 'https://em.chinamcloud.com/player/encryptUrl'
NINGBO_MEDIA_HOST = 'liveplay8.nbtv.cn'
HANGZHOU_API = 'https://mapi.hoolo.tv/api/v1/channel_detail.php'
HANGZHOU_REFERER = 'https://tv.hoolo.tv/'
QKAN_PLAY_API = 'https://www.qukanvideo.com/h5/channel/view/item/AntiTheft/playUrl'
QKAN_DETAIL_API = 'https://www.qukanvideo.com/h5/w/detail'
SHAOXING_API = 'https://app.shaoxing.com.cn/video/player/'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
TIMEOUT = 8

import hashlib
import json
import re
import time
import urllib.parse
import http.client
import urllib.request

# ---- 频道表：(id, 台名, 城市, 参数) ----
CHANNELS = [
    ('nb1', '宁波新闻综合', '宁波', 1),
    ('nb2', '宁波经济生活', '宁波', 2),
    ('nb3', '宁波都市文体', '宁波', 3),
    ('nb4', '宁波影视剧', '宁波', 4),
    ('tz1', '天台和合频道', '台州', '1783497905770300'),
    ('hz1', '杭州综合', '杭州', (16, 'hztv1')),
    ('hz2', '西湖明珠', '杭州', (17, 'hztv2')),
    ('hz3', '杭州生活', '杭州', (18, 'hztv3')),
    ('hz4', '杭州影视', '杭州', (21, 'hztv4')),
    ('hz5', '杭州青少体育', '杭州', (20, 'hztv5')),
    ('jx1', '嘉兴新闻综合', '嘉兴', '1675942165226154'),
    ('jx2', '嘉兴文化影视', '嘉兴', '1675149625220101'),
    ('jx3', '嘉兴公共频道', '嘉兴', '1675149601192103'),
    ('sx1', '绍兴新闻综合', '绍兴', ('78', '新闻综合')),
    ('sx2', '绍兴公共', '绍兴', ('75', '公共频道')),
    ('sx3', '绍兴文化影视', '绍兴', ('74', '文化影视')),
    ('zj1', '东阳新闻综合', '浙江地方', ('1681113308206040', '综合频道')),
    ('zj2', '衢江综合', '浙江地方', ('1700720505174325', '衢江电视台')),
    ('zj3', '江山电视一套', '浙江地方', ('1623117710666335', '江山电视一套')),
]
CITIES = ['宁波', '台州', '杭州', '嘉兴', '绍兴', '浙江地方']


def _get(url, headers=None):
    h = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        try:
            return r.read(1024 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')


def _post(url, data, headers=None, json_body=False):
    h = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    if json_body:
        body = json.dumps(data).encode('utf-8')
        h['Content-Type'] = 'application/json;charset=utf-8'
    else:
        body = urllib.parse.urlencode(data).encode('utf-8')
        h['Content-Type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
    req = urllib.request.Request(url, data=body, headers=h)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        try:
            return r.read(512 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')


# ---- 宁波：直播页 -> 播放器配置 -> 频道资料 -> 签名接口 ----
def _ningbo(number):
    page = NINGBO_PAGE % number
    html = _get(page)
    m = re.search(r'createLivePlayer\(\s*["\']([0-9a-f]{32})["\']', html)
    s = re.search(r'https://web\.ncmc\.nbtv\.cn/vms/site/nbtv/media/playerJson/liveChannel/[0-9a-f]{32}\.js', html)
    if not m or not s:
        return ''
    channel_id = m.group(1)
    script = _get(s.group(0))
    p = re.search(r'player_playerParamProfile\s*:\s*["\']([^"\']+)["\']', script)
    if not p:
        return ''
    profile = json.loads(_get(p.group(1)))
    jsonp = _get('https://%s/vms/site/nbtv/liveChannel/PC/%s.jsonp' % (NINGBO_PLAYER_HOST, channel_id))
    prefix = 'callback_%s(' % channel_id
    jsonp = jsonp.strip().rstrip(';')
    if not jsonp.startswith(prefix):
        return ''
    data = json.loads(jsonp[len(prefix):-1])
    media = json.loads(data['C_Address'][len('mr://j:'):])
    stream = ''
    for item in media.get('playerUrl') or []:
        if isinstance(item.get('url'), str) and '.m3u8' in item['url']:
            stream = item['url']
            break
    if not stream or NINGBO_MEDIA_HOST not in stream:
        return ''
    config = profile.get('paramsConfig') or {}
    origin = 'https://' + NINGBO_MEDIA_HOST
    index = -1
    for i, item in enumerate(config.get('cdnConfig') or []):
        if item.get('H5PublishHost') == origin:
            index = i
            break
    if index < 0 or not config.get('cdnConfigEncrypt'):
        return ''
    text = _post(NINGBO_SIGN_URL,
                 {'url': stream, 'playType': 'live', 'type': 'cdn',
                  'cdnEncrypt': config['cdnConfigEncrypt'], 'cdnIndex': index},
                 headers={'Referer': page, 'Origin': 'https://www.ncmc.nbtv.cn'},
                 json_body=True)
    payload = json.loads(text)
    if payload.get('code') != '0000' or not payload.get('url'):
        return ''
    return payload['url']


# ---- 杭州：频道接口取 hd 签名清单 ----
def _hangzhou(param):
    cid, code = param
    text = _get('%s?channel_id=%d&_=%d' % (HANGZHOU_API, cid, int(time.time() * 1000)),
                headers={'Referer': HANGZHOU_REFERER, 'Accept': 'application/json'})
    payload = json.loads(text)
    row = None
    for item in payload if isinstance(payload, list) else []:
        if int(item.get('id') or 0) == cid:
            row = item
            break
    if not row or str(row.get('is_stopped')) == '1':
        return ''
    for stream in row.get('channel_stream') or []:
        if stream.get('stream_name') == 'hd' and stream.get('m3u8'):
            url = stream['m3u8']
            if '/%s/hd/live.m3u8' % code in url:
                return url.replace('http://', 'https://', 1)
    return ''


# ---- 趣看托管（台州/嘉兴/浙江地方）：md5 签名换播放地址 ----
def _qukan(live_id, check_name=None):
    if check_name:
        text = _get('%s?activityId=%s' % (QKAN_DETAIL_API, live_id))
        payload = json.loads(text)
        row = (payload.get('value') or {}).get('windowDetail') or {}
        if (payload.get('code') != 0 or str(row.get('sourceId')) != live_id
                or row.get('name') != check_name or row.get('programLive') != 1
                or row.get('publish') != 1):
            return ''
    sign = hashlib.md5((live_id + 'NoFeelings').encode('utf-8')).hexdigest()
    text = _post(QKAN_PLAY_API,
                 {'source': 'web', 'liveId': live_id, 'sign': sign},
                 headers={'Referer': 'https://www.qukanvideo.com/cloud/h5/' + live_id,
                          'Origin': 'https://www.qukanvideo.com'})
    payload = json.loads(text)
    value = payload.get('value') or {}
    if payload.get('code') != 0 or value.get('playState') != 0 or not value.get('url'):
        return ''
    url = value['url']
    # hls 别名入口换成实际媒体主机，相对分片才对得上
    m = re.match(r'https://hls\.quklive\.com/live/(play-[a-z0-9-]+\.quklive\.com)/(\d+)\.m3u8(\?.*)?$', url)
    if m and m.group(2) == live_id:
        url = 'https://%s/live/%s.m3u8%s' % (m.group(1), live_id, m.group(3) or '')
    return url


# ---- 绍兴：官网接口现发现地址 ----
def _shaoxing(param):
    cid, raw_name = param
    rows = []
    try:
        detail = json.loads(_get('%sstream?stream_id=%s&site_id=10001' % (SHAOXING_API, cid)))
        if isinstance(detail, dict) and detail.get('id') is not None:
            rows.append(detail)
    except Exception:
        pass
    try:
        payload = json.loads(_get(SHAOXING_API + 'streamlist?site_id=10001&live_type=1'))
        for item in payload.get('data') or []:
            rows.append(item)
    except Exception:
        pass
    for row in rows:
        name = re.sub(r'\s+', '', str(row.get('name') or '')).replace('频道', '')
        raw = raw_name.replace('频道', '')
        if str(row.get('live_type')) != '1':
            continue
        if str(row.get('id')) != cid and name != raw:
            continue
        urls = []
        if int(row.get('play_control') or 0) != 0:
            try:
                control = json.loads(_get(
                    '%sgetcontrol?stream_id=%s&site_id=10001' % (SHAOXING_API, row.get('id'))))
                if control.get('state') is True and control.get('data'):
                    urls = [control['data']]
            except Exception:
                pass
        if not urls:
            for key in ('play_url_hd', 'play_url', 'play_url_sd'):
                v = row.get(key)
                if isinstance(v, str) and v.strip() and v not in urls:
                    urls.append(v)
        for url in urls:
            try:
                text = _get(url, headers={'Accept': 'application/vnd.apple.mpegurl'})
                if text.lstrip().startswith('#EXTM3U'):
                    return url
            except Exception:
                continue
    return ''


def _resolve(cid):
    for row in CHANNELS:
        if row[0] != cid:
            continue
        city, param = row[2], row[3]
        try:
            if city == '宁波':
                return _ningbo(param), {}
            if city == '杭州':
                return _hangzhou(param), {'Referer': HANGZHOU_REFERER}
            if city == '绍兴':
                return _shaoxing(param), {}
            if city == '浙江地方':
                return _qukan(param[0], param[1]), {'Referer': 'https://www.qukanvideo.com/'}
            return _qukan(param), {'Referer': 'https://www.qukanvideo.com/'}
        except Exception:
            return '', {}
    return '', {}


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):
    def init(self, extend=''):
        pass

    def getName(self):
        return '浙江现签'

    def _list(self, city=None):
        return [{'vod_id': r[0], 'vod_name': r[1], 'vod_pic': '',
                 'vod_remarks': r[2] + '现签'}
                for r in CHANNELS if city is None or r[2] == city]

    def homeContent(self, filter=False):
        classes = [{'type_id': c, 'type_name': c} for c in CITIES]
        return {'class': classes, 'list': self._list()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = self._list(tid if tid in CITIES else None)
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        cid = ids[0] if ids else ''
        name = cid
        for r in CHANNELS:
            if r[0] == cid:
                name = r[1]
        return {'list': [{'vod_id': cid, 'vod_name': name, 'vod_pic': '',
                          'vod_play_from': '浙江现签',
                          'vod_play_url': '播放$' + cid}]}

    def playerContent(self, flag, id, vipFlags=None):
        url, header = _resolve(id)
        h = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
        h.update(header)
        return {'parse': 0, 'url': url, 'header': h}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': [x for x in self._list() if key in x['vod_name']]}
