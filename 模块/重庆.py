# -*- coding: utf-8 -*-
"""重庆模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_chongqingCHANNELS = [
    ('6', 'CQTV新闻', '重庆', '6'),
]

def _chongqingvalid(url):
    parts = _xq4parse.urlparse(str(url or '').strip())
    host = parts.hostname or ''
    return (parts.scheme == 'https' and not parts.username
            and parts.port in (None, 443)
            and _xq4re.fullmatch(r'sjlivecdn[a-z0-9]*\.cbg\.cn', host, _xq4re.I)
            and parts.path.lower().endswith('.m3u8'))

def _chongqingresolve(local_id):
    cid = _xq4local(local_id, 'chongqing')
    if not _xq4re.fullmatch(r'\d{1,10}', cid):
        return ('', {})
    headers = {
        'User-Agent': ('Mozilla/5.0 (Linux; Android 13; Pixel 7) '
                       'AppleWebKit/537.36 (KHTML, like Gecko) '
                       'Chrome/124.0.0.0 Mobile Safari/537.36'),
        'Accept': 'application/json, text/plain, */*',
        'Referer': 'https://sj.cbg.cn/wap/list/4918/1.html',
    }
    try:
        text = _xq4fetch('https://rmtapi.cbg.cn/list/4918/1.html?pagesize=100',
                         headers=headers, timeout=4)
        payload = _xq4json.loads(text)
        if payload.get('code') != 0:
            return ('', {})
        raw_url = ''
        for item in (payload.get('data') or {}).get('lists') or []:
            if not isinstance(item, dict) or item.get('tvorfm') != 'tv':
                continue
            if str(item.get('id', '')).strip() != cid:
                continue
            raw_url = (item.get('ios_HDlive_url') or item.get('android_HDlive_url')
                       or item.get('ios_url') or item.get('android_url') or '')
            break
        if not raw_url or not _chongqingvalid(raw_url):
            return ('', {})
        endpoint = ('https://web.cbg.cn/live/getLiveUrl?url='
                    + _xq4parse.quote(str(raw_url), safe=''))
        text = _xq4fetch(endpoint, headers=headers, timeout=4)
        payload = _xq4json.loads(text)
        url = str((payload.get('data') or {}).get('url') or '')
        if payload.get('code') != 0 or not _chongqingvalid(url):
            return ('', {})
        return (url, {})
    except Exception:
        return ('', {})


CHANNELS = [('重庆', 'CQTV新闻', 'chongqing:6')]
_DISPATCH = {'chongqing': _chongqingresolve}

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
