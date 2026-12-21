# -*- coding: utf-8 -*-
"""海南模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_hnntv_CHANNELS = [
    ('13', '海南卫视', '海南', 'STHaiNan_channel_lywsgq'),
    ('5', '三沙卫视', '海南', 'STHaiNan_channel_ssws'),
    ('1', '海南自贸', '海南', 'jjpd'),
    ('3', '海南新闻', '海南', 'STHaiNan_channel_xwpd'),
    ('4', '海南社会与法', '海南', 'ggpd'),
    ('6', '海南文旅', '海南', 'wlpd'),
    ('7', '海南少儿', '海南', 'sepd'),
]

_hnntv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_hnntv_HEADERS = {'User-Agent': _hnntv_UA,
                  'Origin': 'https://www.hnntv.cn',
                  'Referer': 'https://www.hnntv.cn/'}

def _hnntv_resolve(local_id):
    _code = ''
    for _cid, _name, _group, _param in _hnntv_CHANNELS:
        if str(local_id or '') == _cid:
            _code = _param
            break
    if not _code:
        return ('', {})
    try:
        _url = ('https://ps.hnntv.cn/ps/livePlayUrl?channelCode=%s&appCode=&token='
                % _hnntv_parse.quote(_code))
        _headers = dict(_hnntv_HEADERS)
        _headers['Accept'] = 'application/json, text/plain, */*'
        _req = _hnntv_request.Request(_url, headers=_headers)
        with _hnntv_request.urlopen(_req, timeout=7.5) as _resp:
            _payload = _hnntv_json.loads(_resp.read(262144).decode('utf-8', 'replace'))
        if int(_payload.get('businessCode') or 0) != 200:
            return ('', {})
        _rows = _payload.get('resultSet') or []
        _raw = str((_rows[0] or {}).get('url') or '').strip() if _rows else ''
        _parsed = _hnntv_parse.urlparse(_raw)
        if _parsed.scheme != 'https' or not (
                _parsed.hostname == 'hnntv.cn'
                or (_parsed.hostname or '').endswith('.hnntv.cn')) \
                or not _parsed.path.lower().endswith('.m3u8'):
            return ('', {})
        _token = (_hnntv_parse.parse_qs(_parsed.query).get('_upt') or [''])[0]
        if len(_token) >= 10 and _token[-10:].isdigit() \
                and int(_token[-10:]) <= int(_hnntv_time.time()):
            return ('', {})
        return ('http://' + _raw[len('https://'):], dict(_hnntv_HEADERS))
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '海南卫视', 'hnntv:13'), ('卫视频道', '三沙卫视', 'hnntv:5'), ('海南', '海南自贸', 'hnntv:1'), ('海南', '海南新闻', 'hnntv:3'), ('海南', '海南社会与法', 'hnntv:4'), ('海南', '海南文旅', 'hnntv:6'), ('海南', '海南少儿', 'hnntv:7')]
_DISPATCH = {'hnntv': _hnntv_resolve}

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
