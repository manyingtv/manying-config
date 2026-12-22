# -*- coding: utf-8 -*-
"""江苏模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_jstv_CHANNELS = [
    ('jstv-1', '江苏卫视', '江苏', '江苏卫视'),
    ('jstv-2', '江苏卫视4K', '江苏', '江苏卫视4K'),
    ('jstv-3', '江苏城市', '江苏', '江苏城市'),
    ('jstv-4', '江苏综艺', '江苏', '江苏综艺'),
    ('jstv-5', '江苏影视', '江苏', '江苏影视'),
    ('jstv-6', '江苏新闻', '江苏', '江苏新闻'),
    ('jstv-7', '江苏教育', '江苏', '江苏教育'),
    ('jstv-8', '江苏体育休闲', '江苏', '江苏体育休闲'),
    ('jstv-9', '优漫卡通', '江苏', '优漫卡通'),
    ('jstv-10', '江苏国际', '江苏', '江苏国际'),
]

_jstv_NAME_MAP = {
    '江苏卫视': '江苏卫视', '江苏卫视4K超高清': '江苏卫视4K',
    '江苏城市': '江苏城市', '江苏综艺': '江苏综艺', '江苏影视': '江苏影视',
    '江苏新闻': '江苏新闻', '江苏教育': '江苏教育',
    '体育休闲': '江苏体育休闲', '优漫卡通': '优漫卡通', '江苏国际': '江苏国际',
}

_jstv_AUTH_URL = 'https://api-auth-lizhi.jstv.com/JwtAuth/GetWebToken'

_jstv_LIST_URL = 'https://publish-lizhi.jstv.com/nav/8385'

_jstv_APP_ID = '3b93c452b851431c8b3a076789ab1e14'

_jstv_APP_KEY = '9dd4b0400f6e4d558f2b3497d734c2b4'

_jstv_STREAM_KEY = 'enxG6z6eEWFWKHeTFNQ8'

_jstv_STREAM_HOST = 'litchi-play-encrypted-site.jstv.com'

_jstv_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

def _jstv_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()

def _jstv_encode_ts(seconds):
    b = [seconds & 255, (seconds >> 8) & 255,
         (seconds >> 16) & 255, (seconds >> 24) & 255]
    b = [((x & 0xf0) ^ 0xf0) | (((x & 0x0f) + 1) & 0x0f) for x in b]
    v = b[3] | (b[2] << 8) | (b[1] << 16) | (b[0] << 24)
    return v - 0x100000000 if v >= 0x80000000 else v

def _jstv_resolve(local_id):
    try:
        name = None
        for c in _jstv_CHANNELS:
            if c[0] == local_id:
                name = c[3]
                break
        if not name:
            return ('', {})
        seconds = int(time.time())
        uuid = ''.join(random.choice('0123456789abcdef') for _ in range(32))
        body = {'platform': 41, 'uuid': uuid, 'appId': _jstv_APP_ID}
        flat = ''.join(k + str(body[k]) for k in sorted(body))
        path = '/JwtAuth/GetWebToken?AppID=' + _jstv_APP_ID
        sign = _jstv_md5(_jstv_APP_KEY + path + flat + str(seconds))
        auth_url = '%s?AppID=%s&TT=%s&Sign=%s' % (
            _jstv_AUTH_URL, _jstv_APP_ID, _jstv_encode_ts(seconds), sign)
        req = urllib.request.Request(
            auth_url, data=json.dumps(body).encode('utf-8'), method='POST',
            headers={'User-Agent': _jstv_UA, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
        token = str((payload.get('data') or {}).get('accessToken') or '')
        if not token:
            return ('', {})
        req = urllib.request.Request(_jstv_LIST_URL, headers={
            'User-Agent': _jstv_UA, 'Accept': 'application/json',
            'Authorization': 'Bearer ' + token})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
        articles = (payload.get('data') or {}).get('articles') or []
        raw_url = ''
        for a in articles:
            raw_name = str(a.get('title')
                           or (a.get('extraJson') or {}).get('name') or '').strip()
            if _jstv_NAME_MAP.get(raw_name) == name:
                raw_url = str((a.get('extraJson') or {}).get('url') or '').strip()
                break
        u = urllib.parse.urlparse(raw_url)
        if u.scheme != 'https' or not (u.hostname == 'jstv.com'
                                       or (u.hostname or '').endswith('.jstv.com')) \
                or not u.path.lower().endswith('.m3u8'):
            return ('', {})
        stream = u.path.rsplit('/', 1)[-1][:-5]
        tx_time = format(int(time.time()) + 180, 'x')
        tx_secret = _jstv_md5(_jstv_STREAM_KEY + stream + tx_time)
        url = urllib.parse.urlunparse((
            'https', _jstv_STREAM_HOST, u.path, '',
            'txSecret=%s&txTime=%s' % (tx_secret, tx_time), ''))
        return (url, {'User-Agent': _jstv_UA,
                      'Origin': 'https://live.jstv.com',
                      'Referer': 'https://live.jstv.com/'})
    except Exception:
        return ('', {})

_njtv_CHANNELS = [
    ('njtv-1', '南京新闻综合', '江苏',
     (0, 'https://nklive.nbs.cn/hls/d511bc9d-a694-4453-b3a2-4fc842cc97a1/index.m3u8')),
    ('njtv-2', '南京教育科技', '江苏',
     (1, 'https://nklive.nbs.cn/hls/75b3c462-b831-4de7-a34b-5d3221db2069/index.m3u8')),
    ('njtv-3', '南京十八·生活', '江苏',
     (2, 'https://nklive.nbs.cn/hls/1173a815-bfdb-4c3c-9f73-89ec37ae7716/index.m3u8')),
    ('njtv-4', '南京文旅纪录', '江苏',
     (3, 'https://nklive.nbs.cn/hls/9b2005c4-046c-422f-ba45-e6adc4f4de07/index.m3u8')),
]

_njtv_SCRIPT_URL = 'https://www.nbs.cn/js/tv.js?v=18'

_njtv_HOSTS = ('nklive.nbs.cn', 'nklive1.nbs.cn', 'nklive2.nbs.cn', 'yunlive.nbs.cn')

_njtv_UA = ('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')

def _njtv_resolve(local_id):
    row = None
    for c in _njtv_CHANNELS:
        if c[0] == local_id:
            row = c
            break
    if not row:
        return ('', {})
    idx, fallback = row[3]
    headers = {'User-Agent': _njtv_UA, 'Referer': 'https://www.nbs.cn/'}
    try:
        req = urllib.request.Request(_njtv_SCRIPT_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            script = resp.read(2 * 1024 * 1024).decode('utf-8', 'replace')
        urls = []
        for m in re.finditer(r"(?:https?:)?//[^'\"\s]+\.m3u8", script, re.I):
            raw = m.group(0).strip()
            if raw.startswith('//'):
                raw = 'https:' + raw
            raw = re.sub(r'^http:', 'https:', raw, flags=re.I)
            host = urllib.parse.urlparse(raw).hostname
            if host in _njtv_HOSTS and raw not in urls:
                urls.append(raw)
        if len(urls) == len(_njtv_CHANNELS):
            return (urls[idx], headers)
    except Exception:
        pass
    return (fallback, headers)

_nantong_CHANNELS = [
    ('nantong-1', '南通新闻综合', '江苏',
     ('ff8081818bcbe7c2018bcc9bf4f20015', '4f1')),
    ('nantong-2', '南通社教', '江苏',
     ('ff8081818bcbe7c2018bcc9cb7390018', '4f3')),
    ('nantong-3', '南通公共', '江苏',
     ('ff8081818bcbe7c2018bcc9d12f0001b', '4f5')),
]

_nantong_PAGE = 'https://www.ntjoy.com/ntw/broadcastTvs.html?menuCode=ntw005'

_nantong_API = 'https://web.ntjoy.com/website/external/externalService'

_nantong_APP_API = 'https://web.ntjoy.com/nmg/external/externalService'

_nantong_PUBLIC_KEY = '131ee42fcf4a4ab0981d3035a74d1cee'

_nantong_SID = ''.join(random.choice('0123456789abcdef') for _ in range(32))
_nantong_TICKET = {'value': '', 'expire_at': 0, 'next_try': 0}
_nantong_TICKET_LOCK = threading.Lock()

def _nantong_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()

def _nantong_nonce():
    def b36(n):
        digits = '0123456789abcdefghijklmnopqrstuvwxyz'
        out = ''
        while n:
            n, r = divmod(n, 36)
            out = digits[r] + out
        return out or '0'
    return b36(int(time.time() * 1000)) + b36(
        int(random.random() * 36 ** 8)).rjust(8, '0')[:8]

def _nantong_post(url, service, params, ticket='', add_nonce=True):
    values = {'service': service,
              'params': json.dumps(params, ensure_ascii=False, separators=(',', ':')),
              'apiVersion': '1.0', 'terminalType': 'website',
              'ticketSid': _nantong_SID}
    if ticket:
        values['ticket'] = ticket
    if add_nonce:
        values['nonce'] = _nantong_nonce()
    valid = '&'.join(
        '%s=%s' % (k.lower(), re.sub(r'[^a-z0-9A-Z\u4e00-\u9fa5]', '', str(values[k])))
        for k in sorted(values))
    now_ms = int(time.time() * 1000)
    pathname = urllib.parse.urlparse(url).path
    digest = _nantong_md5(
        'service=%s&securitykey=%s&butelTst=%s&param=%s' % (
            pathname, _nantong_md5(_nantong_PUBLIC_KEY), now_ms,
            _nantong_md5(urllib.parse.quote(valid, safe="-_.!~*'()"))))
    form = dict(values)
    form.update({'butelAppkey': 'webntjoy', 'butelTst': str(now_ms),
                 'butelSign': digest})
    req = urllib.request.Request(
        url, data=urllib.parse.urlencode(form).encode('utf-8'), method='POST',
        headers={'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                 'Referer': _nantong_PAGE,
                 'Origin': 'https://www.ntjoy.com',
                 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                               'AppleWebKit/537.36 (KHTML, like Gecko) '
                               'Chrome/124.0.0.0 Safari/537.36 ButelSign/1.1'})
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))

def _nantong_ticket():
    now = time.time()
    with _nantong_TICKET_LOCK:
        if _nantong_TICKET['value'] and _nantong_TICKET['expire_at'] > now + 30:
            return _nantong_TICKET['value']
        if _nantong_TICKET['next_try'] > now:
            return ''
        try:
            data = _nantong_post(_nantong_API, 'issueTicket', {}, add_nonce=False)
        except Exception:
            _nantong_TICKET['next_try'] = now + 60
            return ''
        if data.get('state') == 1000 and (data.get('data') or {}).get('ticket'):
            _nantong_TICKET['value'] = str(data['data']['ticket'])
            _nantong_TICKET['expire_at'] = now + max(
                60, int(data['data'].get('expiresIn') or 900))
            return _nantong_TICKET['value']
        # 官方票据签发失败时网页仍带 ticketSid/nonce 继续请求，照此口径
        _nantong_TICKET['value'] = ''
        _nantong_TICKET['next_try'] = now + 60
        return ''

def _nantong_request(url, service, params):
    ticket = _nantong_ticket()
    last_err = None
    for attempt in range(3):
        try:
            data = _nantong_post(url, service, params, ticket=ticket)
        except Exception as e:
            # 官方接口间歇 405/断连，重签 nonce 重试
            last_err = e
            if attempt < 2:
                time.sleep(0.8 * (attempt + 1))
                continue
            raise
        if data.get('state') == 1000:
            return data
        if ticket:
            with _nantong_TICKET_LOCK:
                _nantong_TICKET['value'] = ''
                _nantong_TICKET['expire_at'] = 0
                _nantong_TICKET['next_try'] = time.time() + 60
            ticket = ''
            continue
        raise ValueError('bad state %s' % data.get('state'))
    raise last_err or ValueError('bad state')

def _nantong_time(raw):
    m = re.match(r'^(\d{4})-?(\d{2})-?(\d{2})[ T]?(\d{2}):?(\d{2}):?(\d{2})$',
                 str(raw or ''))
    if not m:
        return 0
    t = tuple(int(x) for x in m.groups()) + (0, 0, 0)
    return calendar.timegm(t) - 8 * 3600

def _nantong_resolve(local_id):
    try:
        row = None
        for c in _nantong_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        upstream_id, stream = row[3]
        _nantong_out = {}
        def _nantong_fetch(key, url, service, params):
            try:
                _nantong_out[key] = _nantong_request(url, service, params)
            except Exception as e:
                _nantong_out[key] = e
        _nantong_threads = [
            threading.Thread(target=_nantong_fetch, daemon=True,
                             args=('p', _nantong_API, 'getBroadcastList',
                                   {'id': upstream_id})),
            threading.Thread(target=_nantong_fetch, daemon=True,
                             args=('g', _nantong_APP_API, 'getGasketList',
                                   {'channelId': upstream_id})),
        ]
        for t in _nantong_threads:
            t.start()
        for t in _nantong_threads:
            t.join(9)
        if isinstance(_nantong_out.get('p'), Exception):
            raise _nantong_out['p']
        if isinstance(_nantong_out.get('g'), Exception):
            raise _nantong_out['g']
        programs = _nantong_out['p']
        gasket = _nantong_out['g']
        if (gasket.get('data') or {}).get('rows'):
            return ('', {})          # 官网配置了播出垫片，不提供裸直播
        now = _nantong_time(programs.get('currTime'))
        if not now or abs(now - time.time()) > 120:
            return ('', {})
        rows = [r for r in (programs.get('data') or [])
                if int(r.get('status') or 0) == 2
                and _nantong_time(r.get('startTime')) <= now
                < _nantong_time(r.get('endTime'))]
        if len(rows) != 1:
            return ('', {})
        r = rows[0]
        # 上游现行响应无 programStatus 字段，等价字段为 broadcastFlag
        if int(r.get('isRecord') or 0) != 1 \
                or (int(r.get('programStatus') or 0) != 2
                    and int(r.get('broadcastFlag') or 0) != 2) \
                or str(r.get('programName') or '').strip() in ('电视剧', '动画城堡'):
            return ('', {})          # 当前节目未开放网络直播
        for cand in str(r.get('playUrl') or '').split(','):
            cand = cand.strip()
            u = urllib.parse.urlparse(cand)
            if u.scheme == 'https' and u.hostname == 'nt-hls.ntjoy.com' \
                    and u.path == '/live/%s.m3u8' % stream:
                return (cand, {})
        return ('', {})
    except Exception:
        return ('', {})

_wuxi_CHANNELS = [
    ('wuxi-news', '无锡新闻综合', '江苏', (4, 'wxtv1')),
    ('wuxi-ent', '无锡娱乐', '江苏', (8, 'wxtv2')),
    ('wuxi-city', '无锡都市资讯', '江苏', (9, 'wxtv3')),
    ('wuxi-life', '无锡生活', '江苏', (10, 'wxtv4')),
    ('wuxi-economy', '无锡经济', '江苏', (11, 'wxtv5')),
]

_wuxi_SHARE_PAGE = 'https://bb-share.wifiwx.com/wxbb/share/live/?channel_id=4'

_wuxi_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

def _wuxi_resolve(local_id):
    try:
        row = None
        for c in _wuxi_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        chan_id, stream = row[3]
        req = urllib.request.Request(_wuxi_SHARE_PAGE, headers={
            'User-Agent': _wuxi_UA, 'Accept': 'text/html,application/xhtml+xml'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read(1024 * 1024).decode('utf-8', 'replace')
        m = re.search(r"window\[\s*['\"]LIVE_CHANNELS['\"]\s*\]\s*=", html)
        if not m:
            return ('', {})
        end = html.find('</script>', m.end())
        if end < 0:
            return ('', {})
        rows = json.loads(html[m.end():end].strip().rstrip(';'))
        for item in rows:
            if int(item.get('id') or 0) == chan_id and item.get('m3u8'):
                url = urllib.parse.urljoin('https://bb-share.wifiwx.com/',
                                           str(item['m3u8']))
                u = urllib.parse.urlparse(url)
                if u.hostname != 'bb-live.wifiwx.com' \
                        or u.path != '/%s/playlist.m3u8' % stream \
                        or not re.match(r'^\d{10}-\d+-\d+-[0-9a-f]{32}$',
                                        urllib.parse.parse_qs(u.query)
                                        .get('auth_key', [''])[0]):
                    return ('', {})
                url = urllib.parse.urlunparse(('https',) + u[1:])
                return (url, {'User-Agent': _wuxi_UA})
        return ('', {})
    except Exception:
        return ('', {})

_yangzhou_CHANNELS = [
    ('yangzhou-235', '扬州新闻', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8bb.m3u8'),
    ('yangzhou-291', '扬州民生', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8bd.m3u8'),
    ('yangzhou-290', '江都频道', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8c1.m3u8'),
    ('yangzhou-292', '邗江频道', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8c3.m3u8'),
]

def _yangzhou_resolve(local_id):
    for c in _yangzhou_CHANNELS:
        if c[0] == local_id:
            return (c[3], {})
    return ('', {})

_yancheng_CHANNELS = [
    ('yancheng-1', '盐城电视一套', '江苏',
     ('593799805264744448', '593798174489993216', 'sd/sd')),
    ('yancheng-2', '盐城电视二套', '江苏',
     ('593800300318445568', '593799344231047168', 'hd/sd')),
]

_yancheng_API = 'https://frontendyc.0515yc.cn/cloudlive-manage-mapi/api/topic/'

_yancheng_APP_KEY = 'f3dc7c3fd7023212d427a2dab65b6931'

_yancheng_HEADERS = {'Referer': 'https://www.0515yc.cn/',
                     'Origin': 'https://www.0515yc.cn',
                     'User-Agent': 'Mozilla/5.0'}

def _yancheng_resolve(local_id):
    try:
        row = None
        for c in _yancheng_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        topic_id, stream_id, path = row[3]
        now = time.time()
        date = time.strftime('%Y-%m-%d', time.gmtime(now + 8 * 3600))
        qs = urllib.parse.urlencode({'app_secret': _yancheng_APP_KEY,
                                     'topic_id': topic_id, 'date': date})
        req = urllib.request.Request(_yancheng_API + 'program/list?' + qs,
                                     headers=_yancheng_HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
        if data.get('error_code') != 200 or not isinstance(data.get('result'), list):
            return ('', {})
        current = [r for r in data['result']
                   if r.get('date') == date
                   and str(r.get('stream_id')) == stream_id
                   and int(r.get('time_status') or 0) == 1
                   and int(r.get('playing') or 0) == 1
                   and int(r.get('star_time_timestamp') or 0) <= now
                   < int(r.get('end_time_timestamp') or 0)]
        if len(current) != 1 or int(current[0].get('can_play') or 0) != 1:
            return ('', {})
        url = str(current[0].get('m3u8') or '')
        u = urllib.parse.urlparse(url)
        if u.scheme != 'https' or u.hostname != 'live1yc.0515yc.cn' \
                or u.path != '/%s/live.m3u8' % path:
            return ('', {})
        return (url, dict(_yancheng_HEADERS))
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '江苏卫视', 'jstv:jstv-1'), ('卫视频道', '江苏卫视4K', 'jstv:jstv-2'), ('江苏', '江苏城市', 'jstv:jstv-3'), ('江苏', '江苏综艺', 'jstv:jstv-4'), ('江苏', '江苏影视', 'jstv:jstv-5'), ('江苏', '江苏新闻', 'jstv:jstv-6'), ('江苏', '江苏教育', 'jstv:jstv-7'), ('江苏', '江苏体育休闲', 'jstv:jstv-8'), ('江苏', '优漫卡通', 'jstv:jstv-9'), ('江苏', '江苏国际', 'jstv:jstv-10'), ('江苏', '南京新闻综合', 'njtv:njtv-1'), ('江苏', '南京教育科技', 'njtv:njtv-2'), ('江苏', '南京十八·生活', 'njtv:njtv-3'), ('江苏', '南京文旅纪录', 'njtv:njtv-4'), ('江苏', '南通新闻综合', 'nantong:nantong-1'), ('江苏', '南通社教', 'nantong:nantong-2'), ('江苏', '南通公共', 'nantong:nantong-3'), ('江苏', '无锡新闻综合', 'wuxi:wuxi-news'), ('江苏', '无锡娱乐', 'wuxi:wuxi-ent'), ('江苏', '无锡都市资讯', 'wuxi:wuxi-city'), ('江苏', '无锡生活', 'wuxi:wuxi-life'), ('江苏', '无锡经济', 'wuxi:wuxi-economy'), ('江苏', '扬州新闻', 'yangzhou:yangzhou-235'), ('江苏', '扬州民生', 'yangzhou:yangzhou-291'), ('江苏', '江都频道', 'yangzhou:yangzhou-290'), ('江苏', '邗江频道', 'yangzhou:yangzhou-292'), ('江苏', '盐城电视一套', 'yancheng:yancheng-1'), ('江苏', '盐城电视二套', 'yancheng:yancheng-2')]
_DISPATCH = {'jstv': _jstv_resolve, 'njtv': _njtv_resolve, 'nantong': _nantong_resolve, 'wuxi': _wuxi_resolve, 'yangzhou': _yangzhou_resolve, 'yancheng': _yancheng_resolve}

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
