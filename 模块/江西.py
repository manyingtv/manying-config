# -*- coding: utf-8 -*-
"""江西模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_jxntvCHANNELS = [
    ('satellite', '江西卫视', '江西', 'tv_jxtv1.m3u8'),
    ('city', '江西都市', '江西', 'tv_jxtv2.m3u8'),
    ('economy-life', '江西经济生活', '江西', 'tv_jxtv3_hd.m3u8'),
    ('public-agriculture', '江西公共农业', '江西', 'tv_jxtv5.m3u8'),
    ('kids', '江西少儿', '江西', 'tv_jxtv6.m3u8'),
    ('news', '江西新闻', '江西', 'tv_jxtv7.m3u8'),
    ('mobile', '江西移动电视', '江西', 'tv_jxtv8.m3u8'),
    ('ceramics', '江西陶瓷', '江西', 'tv_taoci.m3u8'),
]

_jxntvSTREAMS = {row[0]: row[3] for row in _jxntvCHANNELS}

_jxntvUUID = _xq4hashlib.md5(('jxntv:' + _xq4UA).encode()).hexdigest()[:12]

_jxntvETAGCHARS = 'ABCDEFGHJKMNPQRSTWXYZabcdefhijkmnprstwxyz2345678oOLl9gqVvUuI1'

def _jxntvresolve(local_id):
    key = _xq4local(local_id, 'jxntv')
    stream = _jxntvSTREAMS.get(key)
    if not stream:
        return ('', {})
    try:
        import os as _xq4os
        etag = ''.join(_jxntvETAGCHARS[b % len(_jxntvETAGCHARS)]
                       for b in _xq4os.urandom(8))
        ts = str(int(_xq4time.time()))
        auth = _xq4hashlib.md5(
            (ts + stream + etag + 'gXmNaQROStYfd').encode()).hexdigest()
        body = _xq4json.dumps(
            {'t': ts, 'stream': stream, 'uuid': _jxntvUUID}).encode()
        text = _xq4fetch(
            'https://cdnauth.jxgdw.com/liveauth/pc',
            headers={
                'User-Agent': _xq4UA,
                'Accept': 'application/json, text/plain, */*',
                'Content-Type': 'application/json',
                'Origin': 'https://www.jxntv.cn',
                'Referer': 'https://www.jxntv.cn/live/',
                'Authorization': auth,
                'ETag': etag,
                'GPU': 'Apple, Apple M1',
            }, timeout=6, data=body)
        data = _xq4json.loads(text)
        t = str(data.get('t') or '')
        token = str(data.get('token') or '')
        if not _xq4re.fullmatch(r'\d+', t) \
                or not _xq4re.fullmatch(r'[a-f0-9]{32}', token, _xq4re.I):
            return ('', {})
        url = ('https://yun-live.jxtvcn.com.cn/live-jxtv/' + stream
               + '?source=pc&t=' + t + '&token=' + token
               + '&uuid=' + _jxntvUUID)
        return (url, {'Origin': 'https://www.jxntv.cn',
                      'Referer': 'https://www.jxntv.cn/live/',
                      'User-Agent': _xq4UA})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '江西卫视', 'jxntv:satellite'), ('江西', '江西都市', 'jxntv:city'), ('江西', '江西经济生活', 'jxntv:economy-life'), ('江西', '江西公共农业', 'jxntv:public-agriculture'), ('江西', '江西少儿', 'jxntv:kids'), ('江西', '江西新闻', 'jxntv:news'), ('江西', '江西移动电视', 'jxntv:mobile'), ('江西', '江西陶瓷', 'jxntv:ceramics')]
_DISPATCH = {'jxntv': _jxntvresolve}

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
