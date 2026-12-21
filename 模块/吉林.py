# -*- coding: utf-8 -*-
"""吉林模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_jlntvCHANNELS = [
    ('satellite', '吉林卫视', '吉林', 'broadcast|1531|吉林卫视'),
    ('city', '吉林都市', '吉林', 'broadcast|1532|都市频道'),
    ('life', '吉林生活', '吉林', 'broadcast|1534|生活频道'),
    ('movies', '吉林影视', '吉林', 'broadcast|1535|影视频道'),
    ('rural', '吉林乡村', '吉林', 'broadcast|1536|乡村频道'),
    ('variety-culture', '吉林综艺文化', '吉林', 'broadcast|1538|综艺·文化频道'),
    ('changchun', '长春综合', '吉林', 'static|https://stream2.jlntv.cn/jlcc/sd/live.m3u8'),
    ('jilin-city', '吉林新闻综合', '吉林', 'static|https://stream2.jlntv.cn/jilin1/sd/live.m3u8'),
    ('siping', '四平新闻综合', '吉林', 'static|https://stream2.jlntv.cn/sptv/sd/live.m3u8'),
    ('liaoyuan', '辽源新闻综合', '吉林', 'static|https://stream2.jlntv.cn/liaoyuan1/sd/live.m3u8'),
    ('tonghua', '通化新闻综合', '吉林', 'static|https://live-master.jlntv.cn/thhd/sd/live.m3u8'),
    ('baishan', '白山新闻综合', '吉林', 'static|https://stream2.jlntv.cn/baishan1/sd/live.m3u8'),
    ('baicheng', '白城新闻综合', '吉林', 'static|https://stream2.jlntv.cn/baicheng1/sd/live.m3u8'),
    ('songyuan', '松原新闻综合', '吉林', 'static|https://stream2.jlntv.cn/sytv/sd/live.m3u8'),
    ('yanbian', '延边卫视', '吉林', 'static|https://stream2.jlntv.cn/jlyb/sd/live.m3u8'),
]

_jlntv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_jlntv_PAGE = 'https://www.jlntv.cn/tv?id=104'

_jlntv_KEY = b'5b28bae827e651b3'

_jlntv_DELTA = 0x9E3779B9

def _jlntv_xxtea_decrypt(cipher_b64):
    import base64 as _b64
    raw = _b64.b64decode(cipher_b64)
    if not raw or len(raw) % 4:
        raise ValueError('cipher')
    values = [int.from_bytes(raw[i:i + 4], 'little') for i in range(0, len(raw), 4)]
    key_raw = _jlntv_KEY + b'\x00' * max(0, 16 - len(_jlntv_KEY))
    key = [int.from_bytes(key_raw[i:i + 4], 'little') for i in range(0, 16, 4)]

    def mx(total, y, z, pos, e):
        return ((((z >> 5) ^ ((y << 2) & 0xFFFFFFFF)) + ((y >> 3) ^ ((z << 4) & 0xFFFFFFFF)))
                ^ ((total ^ y) + (key[(pos & 3) ^ e] ^ z))) & 0xFFFFFFFF

    last = len(values) - 1
    y = values[0]
    total = ((6 + 52 // len(values)) * _jlntv_DELTA) & 0xFFFFFFFF
    while total:
        e = (total >> 2) & 3
        for pos in range(last, 0, -1):
            z = values[pos - 1]
            y = values[pos] = (values[pos] - mx(total, y, z, pos, e)) & 0xFFFFFFFF
        z = values[last]
        y = values[0] = (values[0] - mx(total, y, z, 0, e)) & 0xFFFFFFFF
        total = (total - _jlntv_DELTA) & 0xFFFFFFFF
    declared = values[-1]
    body = b''.join(v.to_bytes(4, 'little') for v in values[:-1])
    if declared < len(body) - 3 or declared > len(body):
        raise ValueError('declared')
    return body[:declared].decode('utf-8')

def _jlntvresolve(local_id):
    import json as _json
    import re as _re
    import time as _time
    import urllib.request as _ur
    try:
        param = None
        for row in _jlntvCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        headers = {'Origin': 'https://www.jlntv.cn', 'Referer': _jlntv_PAGE,
                   'User-Agent': _jlntv_UA}
        if param.startswith('static|'):
            return (param.split('|', 1)[1], headers)
        _, broadcast_id, raw_name = param.split('|', 2)
        req = _ur.Request(
            'https://clientapi.jlntv.cn/broadcast/list?page=1&size=10000&type=1',
            headers={'Accept': 'application/json, text/plain, */*',
                     'Client-Type': 'web', 'User-Agent': _jlntv_UA})
        with _ur.urlopen(req, timeout=7.5) as resp:
            envelope = _json.loads(resp.read(2097152).decode('utf-8', 'replace'))
        cipher = envelope.get('data') if isinstance(envelope, dict) else envelope
        payload = _json.loads(_jlntv_xxtea_decrypt(cipher))
        if int(payload.get('code') if payload.get('code') is not None else -1) != 0:
            return ('', {})
        for item in payload.get('data') or []:
            if str(item.get('id')) != broadcast_id or item.get('contentType') != 'tv':
                continue
            if item.get('title') != raw_name:
                return ('', {})
            data = item.get('data') or {}
            if str(data.get('indexId')) != broadcast_id:
                return ('', {})
            url = str(data.get('streamUrl') or '')
            if not _re.match(r'https://hls\.avap\.jilintv\.cn/zqvk7vpj/channel/[a-z0-9]+/index\.m3u8\?', url, _re.I):
                return ('', {})
            match = _re.search(r'[?&]txTime=([0-9a-fA-F]{8,16})', url)
            if 'txSecret=' not in url or not match:
                return ('', {})
            if int(match.group(1), 16) <= int(_time.time()) + 60:
                return ('', {})
            return (url, headers)
        return ('', {})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '吉林卫视', 'jlntv:satellite'), ('卫视频道', '延边卫视', 'jlntv:yanbian'), ('吉林', '吉林都市', 'jlntv:city'), ('吉林', '吉林生活', 'jlntv:life'), ('吉林', '吉林影视', 'jlntv:movies'), ('吉林', '吉林乡村', 'jlntv:rural'), ('吉林', '吉林综艺文化', 'jlntv:variety-culture'), ('吉林', '长春综合', 'jlntv:changchun'), ('吉林', '吉林新闻综合', 'jlntv:jilin-city'), ('吉林', '四平新闻综合', 'jlntv:siping'), ('吉林', '辽源新闻综合', 'jlntv:liaoyuan'), ('吉林', '通化新闻综合', 'jlntv:tonghua'), ('吉林', '白山新闻综合', 'jlntv:baishan'), ('吉林', '白城新闻综合', 'jlntv:baicheng'), ('吉林', '松原新闻综合', 'jlntv:songyuan')]
_DISPATCH = {'jlntv': _jlntvresolve}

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
