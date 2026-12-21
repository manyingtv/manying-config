# -*- coding: utf-8 -*-
"""山西模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_shanxiCHANNELS = [
    ('satellite', '山西卫视', '山西', 'province:q8RVWgs'),
    ('huanghe', '黄河电视台', '山西', 'province:lce1mC4'),
    ('economy-tech', '山西经济与科技', '山西', 'province:4j01KWX'),
    ('film', '山西影视', '山西', 'province:Md571Kv'),
    ('society-law', '山西社会与法治', '山西', 'province:p4y5do9'),
    ('culture-sports-life', '山西文体生活', '山西', 'province:agmpyEk'),
    ('taiyuan-1', '太原-1', '山西', 'city:11'),
    ('shuozhou-1', '朔州-1', '山西', 'city:6'),
    ('xinzhou-general', '忻州综合', '山西', 'city:3'),
    ('yangquan-news', '阳泉新闻综合', '山西', 'city:9'),
    ('lvliang-1', '吕梁-1', '山西', 'city:1'),
    ('jinzhong-general', '晋中综合', '山西', 'city:5'),
    ('changzhi-1', '长治-1', '山西', 'city:8'),
    ('jincheng-news', '晋城新闻综合', '山西', 'city:7'),
    ('linfen-1', '临汾-1', '山西', 'city:2'),
    ('yuncheng-1', '运城-1', '山西', 'city:4'),
]

_shanxi_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')

_shanxi_PAGE = 'https://www.sxrtv.com/tv/index.shtml'

_shanxi_INFO_PATH = '/lsdream/336E7E6818120C00FA7E8129A9999A10/info.json'

_shanxi_info_cache = [0, None]

def _shanxi_get_json(url, timeout):
    import json as _json
    import urllib.request as _ur
    req = _ur.Request(url, headers={
        'Accept': 'application/json, text/plain, */*',
        'Referer': _shanxi_PAGE, 'Origin': 'https://www.sxrtv.com',
        'User-Agent': _shanxi_UA,
    })
    with _ur.urlopen(req, timeout=max(0.5, min(8.0, timeout))) as resp:
        return _json.loads(resp.read(2097152).decode('utf-8', 'replace'))

def _shanxi_base36(num):
    digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    if num == 0:
        return '0'
    out = ''
    while num:
        num, rem = divmod(num, 36)
        out = digits[rem] + out
    return out

def _shanxi_daily_key(code, epoch_ms):
    import datetime as _dt
    shanghai = _dt.datetime.utcfromtimestamp(epoch_ms / 1000.0) + _dt.timedelta(hours=8)
    year, month, day = shanghai.year, shanghai.month, shanghai.day
    midnight_utc = _dt.datetime(year, month, day, tzinfo=_dt.timezone.utc)
    midnight = int(midnight_utc.timestamp() * 1000) - 8 * 3600 * 1000
    weekday = (midnight_utc.weekday() + 1) % 7  # JS getUTCDay：周日为 0
    total = 0
    previous = -1
    delta = 0
    for ch in code:
        cur = ord(ch)
        total += cur
        if previous != -1:
            delta += previous - cur
        previous = cur
    total += delta
    date_code = _shanxi_base36(midnight)
    date_sum = sum(ord(c) for c in date_code)
    date_code = date_code[5:] + date_code[:5]
    checksum = abs(date_sum - total)
    mixed = _shanxi_base36(total)[::-1] + date_code
    head, tail = mixed[:4], mixed[4:]
    parity = weekday % 2
    result = []
    for index in range(len(code)):
        if index % 2 == parity:
            result.append(mixed[index % len(mixed)])
            continue
        prior = code[index - 1] if index else ''
        if not prior:
            result.append(head[index])
        else:
            pos = head.find(prior)
            result.append(prior if pos == -1 else tail[pos])
    return (_shanxi_base36(checksum)[::-1] + ''.join(result))[:len(code)]

def _shanxi_province_url(code, deadline):
    import hashlib as _hashlib
    import time as _time
    now = _time.time()
    info = _shanxi_info_cache[1]
    if not info or now - _shanxi_info_cache[0] > 300:
        ts = int(now * 1000)
        token = _hashlib.md5(('%d%sDream' % (ts, _shanxi_INFO_PATH)).encode()).hexdigest()
        url = 'https://livehhhttps.sxrtv.com%s?t=%x&token=%s' % (_shanxi_INFO_PATH, ts, token)
        data = _shanxi_get_json(url, deadline - _time.monotonic())
        channels = {}
        for item in data.get('channels') or []:
            rates = [int(r.get('n')) for r in (item.get('r') or []) if str(r.get('n')).isdigit()]
            if item.get('i') and rates:
                channels[item['i']] = max(rates)
        if not channels:
            raise ValueError('info')
        info = (channels, bool((data.get('play') or {}).get('dl')))
        _shanxi_info_cache[0] = now
        _shanxi_info_cache[1] = info
    channels, dynamic = info
    if code not in channels:
        return ''
    key = _shanxi_daily_key(code, int(now * 1000)) if dynamic else 'live'
    return 'https://livehhhttps.sxrtv.com/lsdream/%s/%d/%s.m3u8' % (code, channels[code], key)

def _shanxiresolve(local_id):
    import re as _re
    import time as _time
    try:
        param = None
        for row in _shanxiCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        kind, value = param.split(':', 1)
        if kind == 'province':
            url = _shanxi_province_url(value, deadline)
            if not url:
                return ('', {})
            return (url, {'User-Agent': _shanxi_UA, 'Referer': _shanxi_PAGE})
        data = _shanxi_get_json(
            'https://dyhhplus.sxrtv.com/tapi/custom/huawei_live_secret.jsp?itemId=' + value,
            deadline - _time.monotonic())
        if int(data.get('code') or 0) != 200:
            return ('', {})
        url = str((data.get('data') or {}).get('address') or '')
        if not _re.match(r'https://citymlive\.sxrtv\.com/live/[A-Za-z0-9_]+\.m3u8\?', url):
            return ('', {})
        if 'hwSecret=' not in url or 'hwTime=' not in url:
            return ('', {})
        return (url, {'User-Agent': _shanxi_UA, 'Referer': _shanxi_PAGE})
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('卫视频道', '山西卫视', 'shanxi:satellite'), ('山西', '黄河电视台', 'shanxi:huanghe'), ('山西', '山西经济与科技', 'shanxi:economy-tech'), ('山西', '山西影视', 'shanxi:film'), ('山西', '山西社会与法治', 'shanxi:society-law'), ('山西', '山西文体生活', 'shanxi:culture-sports-life'), ('山西', '太原-1', 'shanxi:taiyuan-1'), ('山西', '朔州-1', 'shanxi:shuozhou-1'), ('山西', '忻州综合', 'shanxi:xinzhou-general'), ('山西', '阳泉新闻综合', 'shanxi:yangquan-news'), ('山西', '吕梁-1', 'shanxi:lvliang-1'), ('山西', '晋中综合', 'shanxi:jinzhong-general'), ('山西', '长治-1', 'shanxi:changzhi-1'), ('山西', '晋城新闻综合', 'shanxi:jincheng-news'), ('山西', '临汾-1', 'shanxi:linfen-1'), ('山西', '运城-1', 'shanxi:yuncheng-1')]
_DISPATCH = {'shanxi': _shanxiresolve}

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
