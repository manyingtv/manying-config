# -*- coding: utf-8 -*-
"""贵州模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_xq4UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

def _xq4fetch(url, headers=None, timeout=8, data=None, opener=None):
    req = _xq4request.Request(url, data=data, headers=headers or {})
    open_fn = opener.open if opener is not None else _xq4request.urlopen
    with open_fn(req, timeout=timeout) as resp:
        return resp.read().decode('utf-8', 'replace')

def _xq4local(local_id, prefix):
    text = str(local_id or '').strip()
    if text.startswith(prefix + '-'):
        text = text[len(prefix) + 1:]
    return text

_gzstvCHANNELS = [
    ('satellite', '贵州卫视', '贵州', 'ch01'),
    ('public', '贵州公共', '贵州', 'ch02'),
    ('film-arts', '贵州影视文艺', '贵州', 'ch03'),
    ('life', '贵州大众生活', '贵州', 'ch04'),
    ('eco-rural', '贵州生态乡村', '贵州', 'ch05'),
    ('science-health', '贵州科教健康', '贵州', 'ch06'),
    ('economy', '贵州经济', '贵州', 'ch09'),
    ('mobile', '贵州移动电视', '贵州', 'ch13'),
]

_gzstvINFO = {
    'ch01': ('贵州卫视', 'CH01_lo.m3u8'),
    'ch02': ('公共频道', 'CH02_lo.m3u8'),
    'ch03': ('影视文艺频道', 'CH03_lo.m3u8'),
    'ch04': ('大众生活频道', 'CH04_lo.m3u8'),
    'ch05': ('生态·乡村频道', 'CH05_lo.m3u8'),
    'ch06': ('科教健康频道', 'CH06_lo.m3u8'),
    'ch09': ('贵州经济频道', 'CH09_lo.m3u8'),
    'ch13': ('贵州移动电视', 'CH13_lo.m3u8'),
}

_gzstvSLUGS = {row[0]: row[3] for row in _gzstvCHANNELS}

def _gzstvresolve(local_id):
    key = _xq4local(local_id, 'gzstv')
    slug = _gzstvSLUGS.get(key, key)
    info = _gzstvINFO.get(slug)
    if not info:
        return ('', {})
    raw_name, stream_name = info
    try:
        text = _xq4fetch(
            'https://api.gzstv.com/v1/tv/' + slug + '/?fields=title,stream_url',
            headers={
                'Accept': 'application/json, text/plain, */*',
                'Origin': 'https://www.gzstv.com',
                'Referer': 'https://www.gzstv.com/tv/' + slug,
                'User-Agent': _xq4UA,
            }, timeout=6)
        data = _xq4json.loads(text)
        if str(data.get('title') or '').strip() != raw_name:
            return ('', {})
        url = str(data.get('stream_url') or '').strip()
        parts = _xq4parse.urlparse(url)
        query = _xq4parse.parse_qs(parts.query)
        if parts.scheme != 'https' or parts.hostname != '9bwaz8y2.gzstv.com' \
                or parts.path != '/live/' + stream_name \
                or not _xq4re.fullmatch(r'[a-f0-9]{32}',
                                        (query.get('txSecret') or [''])[0],
                                        _xq4re.I) \
                or not _xq4re.fullmatch(r'[a-f0-9]{8,16}',
                                        (query.get('txTime') or [''])[0],
                                        _xq4re.I):
            return ('', {})
        return (url, {'Origin': 'https://www.gzstv.com',
                      'Referer': 'https://www.gzstv.com/',
                      'User-Agent': _xq4UA})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '贵州卫视', 'gzstv:satellite'), ('贵州', '贵州公共', 'gzstv:public'), ('贵州', '贵州影视文艺', 'gzstv:film-arts'), ('贵州', '贵州大众生活', 'gzstv:life'), ('贵州', '贵州生态乡村', 'gzstv:eco-rural'), ('贵州', '贵州科教健康', 'gzstv:science-health'), ('贵州', '贵州经济', 'gzstv:economy'), ('贵州', '贵州移动电视', 'gzstv:mobile')]
_DISPATCH = {'gzstv': _gzstvresolve}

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
