# -*- coding: utf-8 -*-
"""福建模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
接口 resolve_sid(sid)->(url,headers)，resolve(台名)->url，channels()->台表。
坏了只换本文件，豆瓣调度不动。"""
from __future__ import annotations
import base64
import hashlib
import http.client
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import urllib.request
import uuid
import base64
import calendar
import hashlib
import json
import random
import re
import threading
import time
import urllib.parse
import urllib.request
import hashlib as _b2_hashlib
import hmac as _b2_hmac
import json as _b2_json
import re as _b2_re
import time as _b2_time
import urllib.error as _b2_uerr
import urllib.parse as _b2_uparse
import urllib.request as _b2_ureq
import uuid as _b2_uuid
import base64 as _gdtv_base64
import hashlib as _gdtv_hashlib
import hmac as _gdtv_hmac
import json as _gdtv_json
import os as _gdtv_os
import socket as _gdtv_socket
import ssl as _gdtv_ssl
import time as _gdtv_time
import urllib.parse as _gdtv_parse
import urllib.request as _gdtv_request
import uuid as _gdtv_uuid
import datetime as _jiangmen_datetime
import hashlib as _jiangmen_hashlib
import json as _jiangmen_json
import time as _jiangmen_time
import urllib.request as _jiangmen_request
import json as _hnntv_json
import time as _hnntv_time
import urllib.parse as _hnntv_parse
import urllib.request as _hnntv_request
import hashlib as _xq4hashlib
import http.cookiejar as _xq4cookiejar
import json as _xq4json
import re as _xq4re
import time as _xq4time
import urllib.parse as _xq4parse
import urllib.request as _xq4request
import base64 as _iqilu_base64
import hashlib as _iqilu_hashlib
import json as _iqilu_json
import re as _iqilu_re
import time as _iqilu_time
import urllib.request as _iqilu_urlreq
import json as _shandongcounties_json
import time as _shandongcounties_time
import urllib.request as _shandongcounties_urlreq
import re as _qtv_re
import urllib.request as _qtv_urlreq

_b2_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

class _b2_NoRedirect(_b2_ureq.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

_b2_opener_follow = _b2_ureq.build_opener()

_b2_opener_manual = _b2_ureq.build_opener(_b2_NoRedirect)

def _b2_http(url, headers=None, data=None, timeout=8, follow=True):
    """返回 (status, text)；网络异常向上抛，由各 resolve 兜底。"""
    req = _b2_ureq.Request(url, data=data, headers=headers or {},
                           method='POST' if data is not None else 'GET')
    opener = _b2_opener_follow if follow else _b2_opener_manual
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(1024 * 1024).decode('utf-8', 'replace')
    except _b2_uerr.HTTPError as e:
        try:
            body = e.read(512 * 1024).decode('utf-8', 'replace')
        except Exception:
            body = ''
        return e.code, body

def _b2_param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None

_fjtv_CHANNELS = [
    ('province-665248990102917120', '福建综合', '福建', ('province', '665248990102917120', '综合频道', 'zhpd/hd')),
    ('province-665248966136664064', '东南卫视', '福建', ('province', '665248966136664064', '东南卫视', 'dnpd/hd')),
    ('province-665248914378952704', '福建新闻', '福建', ('province', '665248914378952704', '新闻频道', 'xwpd/hd')),
    ('province-665248752898248704', '福建文旅体育', '福建', ('province', '665248752898248704', '文旅·体育频道', 'dspd/hd')),
    ('province-665248553475870720', '福建少儿', '福建', ('province', '665248553475870720', '少儿频道', 'child/hd')),
    ('province-665248523855695872', '海峡卫视', '福建', ('province', '665248523855695872', '海峡卫视', 'haixiapd/hd')),
    ('xiamen-16', '厦视一套', '福建', ('xiamen', '16', ('厦视一套',), 'xmtjs1')),
    ('xiamen-17', '厦视二套', '福建', ('xiamen', '17', ('厦视二套',), 'xmtjs2')),
    ('xiamen-18', '厦视三套', '福建', ('xiamen', '18', ('直播通道3', '厦视三套'), 'xmtjs3')),
    ('fuzhou-1', '福州综合', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-1/index.m3u8')),
    ('fuzhou-3', '福州生活', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-3/index.m3u8')),
    ('fuzhou-4', '福州少儿', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-4/index.m3u8')),
    ('city-727214415649083392', '漳州新闻综合', '福建', ('city', '727214415649083392', '漳州新闻综合频道')),
    ('city-727216678547394560', '三明综合', '福建', ('city', '727216678547394560', '三明综合频道')),
    ('city-727572738755977216', '泉州新闻综合', '福建', ('city', '727572738755977216', '泉州新闻综合频道')),
    ('city-727216450918322176', '南平综合', '福建', ('city', '727216450918322176', '南平综合频道')),
    ('city-727212352215093248', '龙岩综合', '福建', ('city', '727212352215093248', '龙岩综合频道')),
    ('city-727213694589505536', '莆田新闻综合', '福建', ('city', '727213694589505536', '莆田新闻综合频道')),
    ('city-727574414028103680', '平潭综合', '福建', ('city', '727574414028103680', '平潭综合频道')),
    ('city-727213159174017024', '宁德新闻综合', '福建', ('city', '727213159174017024', '宁德新闻综合频道')),
]

_fjtv_API_KEY = '877a9ba7a98f75b90a9d49f53f15a858'

_fjtv_API_SECRET = '68a04b8177bdc9e5e16a89e6777a7b66'

_fjtv_cache = {}

def _fjtv_province(param):
    _kind, cid, raw_name, path = param
    hit = _fjtv_cache.get(cid)
    if hit and hit[1] > _b2_time.time() + 60:
        return hit[0]
    ts = str(int(_b2_time.time()))
    sig = _b2_hashlib.md5(
        '&'.join([_fjtv_API_KEY, _fjtv_API_SECRET, '1.0.0', ts]).encode()).hexdigest()
    url = 'https://live.fjtv.net/m2o/channel/channel_info.php?channel_id=' + cid
    status, text = _b2_http(url, headers={
        'User-Agent': 'node', 'X-API-TIMESTAMP': ts, 'X-API-KEY': _fjtv_API_KEY,
        'X-AUTH-TYPE': 'md5', 'X-API-VERSION': '1.0.0', 'X-API-SIGNATURE': sig,
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    row = payload[0] if isinstance(payload, list) and payload else None
    if not row or str(row.get('id')) != cid or str(row.get('name') or '').strip() != raw_name:
        return ''
    streams = row.get('channel_stream') or []
    cands = [s.get('m3u8') or s.get('url') for s in streams
             if isinstance(s, dict) and s.get('is_main') == 1]
    cands += [s.get('m3u8') or s.get('url') for s in streams if isinstance(s, dict)]
    cands.append(row.get('m3u8'))
    for raw in cands:
        if not raw:
            continue
        u = _b2_uparse.urlparse(str(raw).strip())
        if u.scheme != 'https' or u.hostname not in ('live1-fuyun.fjtv.net', 'live2-fuyun.fjtv.net'):
            continue
        if u.path != '/' + path + '/live.m3u8':
            continue
        token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
        m = _b2_re.match(r'^[0-9a-f]{8}([0-9]{10})$', token, _b2_re.I)
        if not m or int(m.group(1)) <= _b2_time.time() + 60:
            continue
        _fjtv_cache[cid] = (str(raw).strip(), int(m.group(1)))
        return str(raw).strip()
    return ''

def _fjtv_xiamen(param):
    _kind, cid, raw_names, path = param
    hit = _fjtv_cache.get('xm' + cid)
    if hit and hit[1] > _b2_time.time() + 60:
        return hit[0]
    url = 'https://mapi1.kxm.xmtv.cn/api/v1/channel.php?channel_id=' + cid
    status, text = _b2_http(url, headers={
        'User-Agent': _b2_UA, 'Referer': 'https://www.xmtv.cn/',
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    row = payload[0] if isinstance(payload, list) and payload else None
    if not row or str(row.get('id')) != cid or str(row.get('name') or '').strip() not in raw_names:
        return ''
    streams = row.get('channel_stream') or []
    cands = [s.get('m3u8') or s.get('url') for s in streams
             if isinstance(s, dict) and s.get('is_main') == 1]
    cands += [s.get('m3u8') or s.get('url') for s in streams if isinstance(s, dict)]
    cands.append(row.get('m3u8'))
    for raw in cands:
        if not raw:
            continue
        u = _b2_uparse.urlparse(str(raw).strip())
        if u.scheme != 'https' or not _b2_re.match(r'^live\d+\.kxm\.xmtv\.cn$', u.hostname or ''):
            continue
        if not u.path.startswith('/' + path + '/') or not _b2_re.search(r'/(live|playlist)\.m3u8$', u.path):
            continue
        token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
        m = _b2_re.match(r'^[0-9a-f]+([0-9]{10})$', token, _b2_re.I)
        if not m:
            continue
        _fjtv_cache['xm' + cid] = (str(raw).strip(), int(m.group(1)))
        return str(raw).strip()
    return ''

def _fjtv_city(param):
    _kind, cid, raw_name = param
    url = ('https://mapi-plus.fjtv.net/api/open/haibo8/tv_channel_list.php'
           '?sort_id=665226484646215680')
    status, text = _b2_http(url, headers={
        'User-Agent': _b2_UA, 'Referer': 'https://www.fjtv.net/',
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    if not isinstance(payload, list):
        return ''
    for row in payload:
        if not isinstance(row, dict):
            continue
        if str(row.get('id') or '').strip() != cid:
            continue
        if str(row.get('sort_id') or '') != '665226484646215680':
            continue
        if str(row.get('title') or '').strip() != raw_name:
            continue
        for camera in row.get('topic_camera') or []:
            for stream in (camera.get('streams') or []) if isinstance(camera, dict) else []:
                raw = str((stream or {}).get('hls') or '').strip()
                u = _b2_uparse.urlparse(raw)
                if (u.scheme == 'https' and u.hostname
                        and (u.hostname == 'fjtv.net' or u.hostname.endswith('.fjtv.net'))
                        and u.path.lower().endswith('.m3u8')):
                    return raw
        return ''
    return ''

def _fjtv_resolve(local_id):
    try:
        param = _b2_param(_fjtv_CHANNELS, local_id)
        if not param:
            return ('', {})
        kind = param[0]
        if kind == 'fuzhou':
            return (param[1], {'User-Agent': _b2_UA, 'Referer': 'https://www.zohi.tv/'})
        if kind == 'province':
            url = _fjtv_province(param)
            return (url, {}) if url else ('', {})
        if kind == 'xiamen':
            url = _fjtv_xiamen(param)
            if url:
                return (url, {'User-Agent': _b2_UA, 'Referer': 'https://www.xmtv.cn/'})
            return ('', {})
        if kind == 'city':
            url = _fjtv_city(param)
            return (url, {}) if url else ('', {})
        return ('', {})
    except Exception:
        return ('', {})

_bestvfj_CHANNELS = [
    ('165', 'CCTV1', '福建', '165'),
    ('166', 'CCTV2', '福建', '166'),
    ('167', 'CCTV4', '福建', '167'),
    ('168', 'CCTV7', '福建', '168'),
    ('169', 'CCTV9', '福建', '169'),
    ('170', 'CCTV10', '福建', '170'),
    ('171', 'CCTV11', '福建', '171'),
    ('172', 'CCTV12', '福建', '172'),
    ('173', 'CCTV新闻', '福建', '173'),
    ('174', 'CCTV少儿', '福建', '174'),
    ('175', 'CCTV音乐', '福建', '175'),
    ('176', 'CCTV17', '福建', '176'),
    ('220', '都市剧场', '福建', '220'),
    ('219', '多彩文体4K', '福建', '219'),
    ('222', '动漫秀场', '福建', '222'),
    ('223', '嘉佳卡通', '福建', '223'),
    ('225', '乐游', '福建', '225'),
    ('226', '法治天地', '福建', '226'),
    ('227', '东方财经', '福建', '227'),
    ('229', '快乐垂钓', '福建', '229'),
    ('230', '生活时尚', '福建', '230'),
    ('154', '福建综合', '福建', '154'),
    ('155', '东南卫视', '福建', '155'),
    ('157', '福建新闻', '福建', '157'),
    ('159', '福建文旅·体育', '福建', '159'),
    ('162', '福建少儿', '福建', '162'),
    ('163', '海峡卫视', '福建', '163'),
    ('164', '厦门卫视', '福建', '164'),
    ('180', '湖南卫视', '福建', '180'),
    ('181', '江苏卫视', '福建', '181'),
    ('182', '浙江卫视', '福建', '182'),
    ('183', '河北卫视', '福建', '183'),
    ('184', '广东卫视', '福建', '184'),
    ('185', '山东卫视', '福建', '185'),
    ('186', '湖北卫视', '福建', '186'),
    ('187', '深圳卫视', '福建', '187'),
    ('188', '黑龙江卫视', '福建', '188'),
    ('190', '安徽卫视', '福建', '190'),
    ('191', '天津卫视', '福建', '191'),
    ('192', '四川卫视', '福建', '192'),
    ('193', '江西卫视', '福建', '193'),
    ('194', '辽宁卫视', '福建', '194'),
    ('195', '重庆卫视', '福建', '195'),
    ('196', '北京卫视', '福建', '196'),
    ('197', '云南卫视', '福建', '197'),
    ('198', '河南卫视', '福建', '198'),
    ('200', '广西卫视', '福建', '200'),
    ('201', '陕西卫视', '福建', '201'),
    ('202', '青海卫视', '福建', '202'),
    ('203', '宁夏卫视', '福建', '203'),
    ('204', '中国教育-1', '福建', '204'),
    ('206', '中国教育-2', '福建', '206'),
    ('218', '中国教育-4', '福建', '218'),
    ('208', '金鹰卡通', '福建', '208'),
    ('209', '卡酷少儿', '福建', '209'),
    ('210', '吉林卫视', '福建', '210'),
    ('211', '山西卫视', '福建', '211'),
    ('212', '甘肃卫视', '福建', '212'),
    ('213', '内蒙古卫视', '福建', '213'),
    ('214', '新疆卫视', '福建', '214'),
    ('215', '兵团卫视', '福建', '215'),
    ('216', '西藏卫视', '福建', '216'),
    ('217', '三沙卫视', '福建', '217'),
    ('199', '海南卫视', '福建', '199'),
]

_bestvfj_SALT = '557f1d838112de4fc349b8558781fe17'

_bestvfj_VERSION = '1.2305.0713'

_bestvfj_client = {'id': '', 'exp': 0}

def _bestvfj_client_id():
    if _bestvfj_client['id'] and _bestvfj_client['exp'] > _b2_time.time():
        return _bestvfj_client['id']
    ts = int(_b2_time.time())
    device = 'COOCAA_' + str(_b2_uuid.uuid4()).upper()
    param = 'deviceid=%s&market=coocaa&timestamp=%d&version=%s' % (
        device, ts, _bestvfj_VERSION)
    sig = _b2_hmac.new(_bestvfj_SALT.encode(), param.encode(),
                       _b2_hashlib.md5).hexdigest()
    url = ('https://kylinapi.bbtv.cn/5g/v1/client-id-by-region?'
           + param + '&signature=' + sig)
    status, text = _b2_http(url, headers={
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'SDK/1.0.0/coocaa//'}, follow=False)
    if status != 200:
        return ''
    cid = _b2_json.loads(text).get('clientID')
    if not isinstance(cid, str) or not cid:
        return ''
    _bestvfj_client['id'] = cid
    _bestvfj_client['exp'] = _b2_time.time() + 420
    return cid

def _bestvfj_resolve(local_id):
    try:
        row = None
        for r in _bestvfj_CHANNELS:
            if r[0] == local_id:
                row = r
                break
        if not row:
            return ('', {})
        cid = row[3]
        for attempt in range(2):
            client = _bestvfj_client_id()
            if not client:
                return ('', {})
            ts = str(int(_b2_time.time()))
            url = ('https://kylinapi.bbtv.cn/5g/v1/tv/now/' + cid
                   + '?client=' + _b2_uparse.quote(client, safe=''))
            status, text = _b2_http(url, headers={
                'Content-Type': 'application/x-www-form-urlencoded',
                'User-Agent': 'SDK/1.0.0/coocaa//', 'app': 'android',
                'release': '1', 'channel': 'standard',
                'version': _bestvfj_VERSION, 'timestamp': ts,
                'sign': _b2_hashlib.md5((ts + _bestvfj_SALT).encode()).hexdigest()},
                follow=False)
            if status in (401, 403) and attempt == 0:
                _bestvfj_client['id'] = ''
                _bestvfj_client['exp'] = 0
                continue
            if status != 200:
                return ('', {})
            data = _b2_json.loads(text)
            playable = data.get('paid') is False or data.get('contentIsFree') is True
            if (str(data.get('tvid')) != cid or data.get('tv_name') != row[1]
                    or data.get('state') != 'live' or not playable
                    or not data.get('playUrl')):
                return ('', {})
            try:
                if float(data.get('validSeconds')) <= 30:
                    return ('', {})
            except Exception:
                return ('', {})
            raw = str(data['playUrl'])
            u = _b2_uparse.urlparse(raw)
            if u.scheme not in ('http', 'https'):
                return ('', {})
            if not _b2_re.match(r'^(?:fjnetv\d+\.live|dongfang5g-pc-v\d+-live)'
                                r'\.bestvcdn\.com\.cn$', u.hostname or ''):
                return ('', {})
            if not _b2_re.match(r'^/[A-Za-z0-9=_-]{32,2048}/live/program/live/'
                                r'[a-zA-Z0-9_-]+/\d+/mnf\.m3u8$', u.path):
                return ('', {})
            return (raw, {})
        return ('', {})
    except Exception:
        return ('', {})

_ningde_CHANNELS = [
    ('19', '宁德新闻综合', '福建', '19'),
    ('20', '宁德文化旅游', '福建', '20'),
]

def _ningde_resolve(local_id):
    try:
        lid = _b2_param(_ningde_CHANNELS, local_id)
        if not lid:
            return ('', {})
        body = _b2_uparse.urlencode(
            {'uid': '0', 'device': '', 'nid': '', 'lid': lid, 'siteid': '1'}).encode()
        status, text = _b2_http(
            'https://app.0593tv.cn/jhxtapi/jhxt/Live/detail', data=body,
            headers={'User-Agent': _b2_UA,
                     'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                     'Accept': 'application/json, text/plain, */*',
                     'Accept-Encoding': 'identity',
                     'Origin': 'https://app.0593tv.cn',
                     'Referer': 'https://app.0593tv.cn/jhxtapi/jhxt/Live/newsShow/id/' + lid},
            follow=False)
        if status != 200:
            return ('', {})
        payload = _b2_json.loads(text)
        if int(payload.get('code') or 0) != 200:
            return ('', {})
        data = payload.get('data') or {}
        if int(data.get('id') or 0) != int(lid) or int(data.get('typeId') or 0) != 3:
            return ('', {})
        raw = str(data.get('link') or '')
        u = _b2_uparse.urlparse(raw)
        if (u.hostname != 'live.0593tv.cn' or u.query
                or not _b2_re.match(r'^/live/[0-9a-z]+\.m3u8$', u.path, _b2_re.I)):
            return ('', {})
        return ('https://' + u.hostname + u.path, {})
    except Exception:
        return ('', {})

_putian_CHANNELS = [
    ('4', '莆田新闻综合', '福建', ('4', 'pttv1')),
    ('5', '莆田文旅生活', '福建', ('5', 'pttv2')),
    ('6', '仙游电视台', '福建', ('6', 'xytv')),
]

_putian_cache = {'urls': {}, 'exp': 0}

def _putian_urls():
    if _putian_cache['urls'] and _putian_cache['exp'] > _b2_time.time():
        return _putian_cache['urls']
    status, text = _b2_http(
        'https://mapi.ptbtv.com/api/v1/channel.php',
        headers={'User-Agent': 'node', 'Accept': 'application/json, text/plain, */*'},
        follow=False)
    if status != 200:
        return {}
    payload = _b2_json.loads(text)
    if not isinstance(payload, list):
        return {}
    urls = {}
    earliest = None
    for _lid, _name, _group, (cid, stream) in _putian_CHANNELS:
        row = None
        for item in payload:
            if isinstance(item, dict) and str(item.get('id')) == cid:
                row = item
                break
        if not row:
            continue
        streams = row.get('channel_stream') or []
        cands = [row.get('m3u8')]
        for s in streams:
            if isinstance(s, dict):
                cands += [s.get('m3u8'), s.get('url')]
        for raw in cands:
            if not raw:
                continue
            raw = str(raw).strip()
            u = _b2_uparse.urlparse(raw)
            if u.scheme != 'https' or not _b2_re.match(r'^live\d\.ptbtv\.com$', u.hostname or ''):
                continue
            if u.path != '/' + stream + '/playlist.m3u8':
                continue
            token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
            m = _b2_re.match(r'^[0-9a-f]{8}([0-9]{10})$', token, _b2_re.I)
            if not m:
                continue
            urls[stream] = raw
            exp = int(m.group(1))
            earliest = exp if earliest is None else min(earliest, exp)
            break
    if urls:
        _putian_cache['urls'] = urls
        _putian_cache['exp'] = (earliest or 0) - 1800
    return urls

def _putian_resolve(local_id):
    try:
        param = _b2_param(_putian_CHANNELS, local_id)
        if not param:
            return ('', {})
        url = _putian_urls().get(param[1], '')
        return (url, {}) if url else ('', {})
    except Exception:
        return ('', {})

_quanzhoucounty_CHANNELS = [
    ('jinjiang', '晋江电视台', '福建', 'https://live.ijjnews.com/jjtv/sd/live.m3u8'),
    ('shishi', '石狮新闻综合', '福建', 'https://live-new.chinashishi.net/SSTV/sd/live.m3u8'),
]

def _quanzhoucounty_resolve(local_id):
    url = _b2_param(_quanzhoucounty_CHANNELS, local_id)
    return (url, {}) if url else ('', {})

_quanzhouminnan_CHANNELS = [
    ('news', '泉州新闻综合', '福建',
     ('news', 'wq95wqbDnMKyd8KiwqzChnt0w5nChcKowoHCoQ')),
    ('mny', '泉州闽南语', '福建',
     ('mny', 'wq95wqbDnMKyd8KiwqzChnt0w5nChcKofcKh')),
]

_quanzhouminnan_ORIGINS = ('https://wxqz2.qztv.cn', 'https://www.qztv.cn',
                           'https://control-center.qztv.cn')

_quanzhouminnan_cache = {}

_quanzhouminnan_state = {'entry': 0, 'cooldown': 0, 'strikes': 0}

def _quanzhouminnan_page(param, origin):
    return ('%s/index/Medias/index/media_id/%s/stream_name/%s.html'
            % (origin, param[1], param[0]))

def _quanzhouminnan_valid(raw, param):
    u = _b2_uparse.urlparse(str(raw or ''))
    if u.scheme != 'https' or u.hostname != 'live.qztv.cn':
        return ''
    if not _b2_re.match(r'^/live/' + param[0] + r'[A-Za-z0-9_-]*\.m3u8$', u.path):
        return ''
    token = (_b2_uparse.parse_qs(u.query).get('auth_key') or [''])[0]
    if not _b2_re.match(r'^\d{10}-0-0-[a-f0-9]{32}$', token):
        return ''
    return str(raw)

def _quanzhouminnan_sign(entry, param):
    """返回 (url, waf_blocked)。"""
    if entry < 2:
        origin = _quanzhouminnan_ORIGINS[entry]
        body = _b2_uparse.urlencode({'media_id': param[1]}).encode()
        status, text = _b2_http(
            origin + '/index/medias/getLivepath', data=body,
            headers={'User-Agent': _b2_UA,
                     'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                     'Referer': _quanzhouminnan_page(param, origin),
                     'Origin': origin, 'Accept': 'application/json'},
            follow=False)
        if 'aliyun_waf_aa' in text:
            return ('', True)
        if status != 200:
            return ('', False)
        payload = _b2_json.loads(text)
        if payload.get('error_code') != 0 or not isinstance(payload.get('data'), str):
            return ('', False)
        return (_quanzhouminnan_valid(payload['data'], param), False)
    origin = _quanzhouminnan_ORIGINS[2]
    status, text = _b2_http(
        _quanzhouminnan_page(param, origin),
        headers={'User-Agent': _b2_UA, 'Referer': origin + '/',
                 'Accept': 'text/html'},
        follow=False)
    if 'aliyun_waf_aa' in text:
        return ('', True)
    if status != 200:
        return ('', False)
    m = _b2_re.search(r'\burls\s*=\s*"([^"]+)"', text)
    if not m:
        return ('', False)
    return (_quanzhouminnan_valid(m.group(1), param), False)

def _quanzhouminnan_resolve(local_id):
    try:
        param = _b2_param(_quanzhouminnan_CHANNELS, local_id)
        if not param:
            return ('', {})
        headers = {'User-Agent': _b2_UA,
                   'Referer': _quanzhouminnan_page(param, _quanzhouminnan_ORIGINS[0])}
        hit = _quanzhouminnan_cache.get(param[0])
        if hit and hit[1] > _b2_time.time():
            return (hit[0], headers)
        if _quanzhouminnan_state['cooldown'] > _b2_time.time():
            return ('', {})
        blocked = False
        start = _quanzhouminnan_state['entry']
        for step in range(3):
            entry = (start + step) % 3
            try:
                url, waf = _quanzhouminnan_sign(entry, param)
            except Exception:
                url, waf = '', False
            if waf:
                blocked = True
            if url:
                token = (_b2_uparse.parse_qs(
                    _b2_uparse.urlparse(url).query).get('auth_key') or [''])[0]
                try:
                    stamp = int(token.split('-')[0])
                except Exception:
                    stamp = 0
                now = _b2_time.time()
                if stamp - 60 > now + 60:
                    reuse = min(stamp - 60, now + 1800)
                else:
                    reuse = now + 600
                _quanzhouminnan_cache[param[0]] = (url, reuse)
                _quanzhouminnan_state['entry'] = entry
                _quanzhouminnan_state['strikes'] = 0
                _quanzhouminnan_state['cooldown'] = 0
                return (url, headers)
        if blocked:
            waits = (300, 600, 1200, 1800)
            idx = min(_quanzhouminnan_state['strikes'], 3)
            _quanzhouminnan_state['cooldown'] = _b2_time.time() + waits[idx]
            _quanzhouminnan_state['strikes'] += 1
        return ('', {})
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('卫视频道', '东南卫视 -15', 'fjtv:province-665248966136664064'), ('卫视频道', '海峡卫视', 'fjtv:province-665248523855695872'), ('福建', '福建综合', 'fjtv:province-665248990102917120'), ('福建', '福建新闻', 'fjtv:province-665248914378952704'), ('福建', '福建文旅体育', 'fjtv:province-665248752898248704'), ('福建', '福建少儿', 'fjtv:province-665248553475870720'), ('福建', '厦视一套', 'fjtv:xiamen-16'), ('福建', '厦视二套', 'fjtv:xiamen-17'), ('福建', '厦视三套', 'fjtv:xiamen-18'), ('福建', '福州综合', 'fjtv:fuzhou-1'), ('福建', '福州生活', 'fjtv:fuzhou-3'), ('福建', '福州少儿', 'fjtv:fuzhou-4'), ('福建', '三明综合', 'fjtv:city-727216678547394560'), ('福建', '泉州新闻综合', 'fjtv:city-727572738755977216'), ('福建', '南平综合', 'fjtv:city-727216450918322176'), ('福建', '龙岩综合', 'fjtv:city-727212352215093248'), ('福建', '莆田新闻综合', 'fjtv:city-727213694589505536'), ('福建', '平潭综合', 'fjtv:city-727574414028103680'), ('福建', '宁德新闻综合', 'fjtv:city-727213159174017024'), ('福建', '宁德文化旅游', 'ningde:20'), ('福建', '莆田文旅生活', 'putian:5'), ('福建', '仙游电视台', 'putian:6'), ('福建', '晋江电视台', 'quanzhoucounty:jinjiang'), ('福建', '石狮新闻综合', 'quanzhoucounty:shishi'), ('福建', '泉州闽南语', 'quanzhouminnan:mny')]
_DISPATCH = {'fjtv': _fjtv_resolve, 'bestvfj': _bestvfj_resolve, 'ningde': _ningde_resolve, 'putian': _putian_resolve, 'quanzhoucounty': _quanzhoucounty_resolve, 'quanzhouminnan': _quanzhouminnan_resolve}

def channels(): return list(CHANNELS)
def resolve_sid(sid):
    pref, _, local = sid.partition(':')
    fn = _DISPATCH.get(pref)
    if not fn: return ('', {})
    try:
        r = fn(local)
    except Exception:
        return ('', {})
    if isinstance(r, (list, tuple)):
        return (r[0] if r else '', r[1] if len(r) > 1 else {})
    return (r or '', {})
def resolve(name):
    for grp, nm, sid in CHANNELS:
        if nm == name or nm.replace(' -15','') == name:
            return resolve_sid(sid)[0]
    return ''
