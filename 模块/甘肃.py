# -*- coding: utf-8 -*-
"""甘肃模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_gansuCHANNELS = [
    ('1', '甘肃卫视', '甘肃', ('1', '甘肃卫视')),
    ('2', '甘肃文化影视', '甘肃', ('2', '文化影视')),
    ('3', '甘肃移动电视', '甘肃', ('3', '移动电视')),
    ('4', '甘肃少儿', '甘肃', ('4', '少儿频道')),
    ('5', '甘肃科教', '甘肃', ('5', '科教频道')),
    ('6', '甘肃公共应急', '甘肃', ('6', '公共应急')),
]

def _gansuresolve(local_id):
    import json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _gansuCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    try:
        _req = _u.Request('https://app-api.gstv.com.cn/gs/liveRoomConfig/getTvBroadcastLiveList',
                          data=_j.dumps({'type': 1}).encode(),
                          headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                                   'Accept': 'application/json, text/plain, */*',
                                   'Content-Type': 'application/json',
                                   'Origin': 'https://www.gstv.com.cn', 'Referer': 'https://www.gstv.com.cn/'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if str(_d.get('code')) != '200' or _d.get('success') is False:
            return ('', {})
        _hits = [x for x in (_d.get('data') or []) if str(x.get('id')) == _row[3][0]]
        if len(_hits) != 1:
            return ('', {})
        _it = _hits[0]
        if int(_it.get('type') or 0) != 1 or int(_it.get('shelfStatus') or 0) != 1 \
                or str(_it.get('liveTitle') or '').strip() != _row[3][1]:
            return ('', {})
        _url = str(_it.get('liveUrl') or '')
        _p = _up(_url)
        if _p.scheme != 'https' or _p.hostname != 'live.gstv.com.cn' \
                or not _re.match(r'^/live/[a-z0-9_-]+\.m3u8$', _p.path, _re.I):
            return ('', {})
        return (_url, {'Origin': 'https://www.gstv.com.cn', 'Referer': 'https://www.gstv.com.cn/'})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '甘肃卫视', 'gansu:1'), ('甘肃', '甘肃文化影视', 'gansu:2'), ('甘肃', '甘肃移动电视', 'gansu:3'), ('甘肃', '甘肃少儿', 'gansu:4'), ('甘肃', '甘肃科教', 'gansu:5'), ('甘肃', '甘肃公共应急', 'gansu:6')]
_DISPATCH = {'gansu': _gansuresolve}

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
