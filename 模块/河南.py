# -*- coding: utf-8 -*-
"""河南模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_hntvCHANNELS = [
    ('145', '河南卫视', '河南', '145'),
    ('149', '河南新闻', '河南', '149'),
    ('141', '河南都市', '河南', '141'),
    ('146', '河南民生', '河南', '146'),
    ('147', '河南法治', '河南', '147'),
    ('151', '河南公共', '河南', '151'),
    ('152', '河南乡村', '河南', '152'),
    ('148', '河南电视剧', '河南', '148'),
    ('154', '梨园频道', '河南', '154'),
    ('155', '文物宝库', '河南', '155'),
    ('156', '武术世界', '河南', '156'),
    ('157', '睛彩中原', '河南', '157'),
    ('194', '国学频道', '河南', '194'),
]

_hntvRAW = {
    '145': '河南卫视', '149': '新闻频道', '141': '都市频道', '146': '民生频道',
    '147': '法治频道', '151': '公共频道', '152': '河南乡村频道', '148': '电视剧频道',
    '154': '梨园频道', '155': '文物宝库', '156': '武术频道', '157': '睛彩中原',
    '194': '国学频道',
}

_hntvSALT = '6ca114a836ac7d73'

def _hntvresolve(local_id):
    cid = _xq4local(local_id, 'hntv')
    if cid not in _hntvRAW:
        return ('', {})
    try:
        ts = str(int(_xq4time.time()))
        sign = _xq4hashlib.sha256((_hntvSALT + ts).encode()).hexdigest()
        text = _xq4fetch(
            'https://pubmod.hntv.tv/program/getAuth/live/class/program/11/',
            headers={
                'sign': sign,
                'timestamp': ts,
                'User-Agent': ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                               'AppleWebKit/537.36 (KHTML, like Gecko) '
                               'Chrome/124.0.0.0 Safari/537.36'),
                'Origin': 'https://static.hntv.tv',
                'Referer': 'https://static.hntv.tv/kds/',
                'Accept': 'application/json, text/plain, */*',
            }, timeout=6)
        rows = _xq4json.loads(text)
        if not isinstance(rows, list):
            return ('', {})
        names = {row[1] for row in _hntvCHANNELS if row[0] == cid}
        names.add(_hntvRAW[cid])
        for row in rows:
            if not isinstance(row, dict):
                continue
            if str(row.get('cid', row.get('id', ''))).strip() != cid:
                continue
            if str(row.get('name') or '').strip() not in names:
                continue
            url = str(row.get('url') or '').strip()
            if not url:
                streams = row.get('video_streams') or []
                url = str(streams[0]).strip() if streams else ''
            parts = _xq4parse.urlparse(url)
            host = parts.hostname or ''
            official = (host == 'hndt.com' or host.endswith('.hndt.com')
                        or host == 'hntv.tv' or host.endswith('.hntv.tv'))
            if parts.scheme in ('http', 'https') and official \
                    and parts.path.lower().endswith('.m3u8'):
                return (url, {})
        return ('', {})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '河南卫视', 'hntv:145'), ('河南', '国学频道', 'hntv:194'), ('河南', '河南新闻', 'hntv:149'), ('河南', '河南都市', 'hntv:141'), ('河南', '河南民生', 'hntv:146'), ('河南', '河南法治', 'hntv:147'), ('河南', '河南公共', 'hntv:151'), ('河南', '河南乡村', 'hntv:152'), ('河南', '河南电视剧', 'hntv:148'), ('河南', '梨园频道', 'hntv:154'), ('河南', '文物宝库', 'hntv:155'), ('河南', '武术世界', 'hntv:156'), ('河南', '睛彩中原', 'hntv:157')]
_DISPATCH = {'hntv': _hntvresolve}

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
