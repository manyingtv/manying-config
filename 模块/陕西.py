# -*- coding: utf-8 -*-
"""陕西模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_shaanxiCHANNELS = [
    ('satellite', '陕西卫视', '陕西', 'star'),
    ('news', '陕西新闻资讯频道', '陕西', '1'),
    ('urban', '陕西都市青春频道', '陕西', '2'),
    ('silver', '陕西银龄频道', '陕西', '3'),
    ('qinqiang', '陕西秦腔频道', '陕西', '5'),
    ('sports', '陕西体育休闲频道', '陕西', '7'),
    ('nonglin', '农林卫视', '陕西', 'nl'),
    ('mobile', '陕西移动电视', '陕西', '11'),
]

def _shaanxi_aes128_cbc_decrypt(_data, _key, _iv):
    def _mul(_a, _b):
        _r = 0
        while _b:
            if _b & 1:
                _r ^= _a
            _a = ((_a << 1) ^ (0x1b if _a & 0x80 else 0)) & 0xff
            _b >>= 1
        return _r
    _exp, _log, _x = [0] * 512, [0] * 256, 1
    for _i in range(255):
        _exp[_i] = _x; _log[_x] = _i
        _x = _mul(_x, 3)
    for _i in range(255, 512):
        _exp[_i] = _exp[_i - 255]
    def _inv(_a):
        return 0 if _a == 0 else _exp[255 - _log[_a]]
    _sbox, _isbox = [0] * 256, [0] * 256
    for _i in range(256):
        _v = _inv(_i)
        _s = _v ^ ((_v << 1 | _v >> 7) & 0xff) ^ ((_v << 2 | _v >> 6) & 0xff) \
            ^ ((_v << 3 | _v >> 5) & 0xff) ^ ((_v << 4 | _v >> 4) & 0xff) ^ 0x63
        _sbox[_i] = _s & 0xff
        _isbox[_s & 0xff] = _i
    _w = list(_key)
    _rcon = 1
    while len(_w) < 176:
        _t = _w[-4:]
        if len(_w) % 16 == 0:
            _t = [_sbox[_t[1]] ^ _rcon, _sbox[_t[2]], _sbox[_t[3]], _sbox[_t[0]]]
            _rcon = _mul(_rcon, 2)
        for _b in _t:
            _w.append(_w[-16] ^ _b)
    def _block(_blk):
        _s = list(_blk)
        def _addrk(_rnd):
            for _i in range(16):
                _s[_i] ^= _w[_rnd * 16 + _i]
        def _invshift():
            _o = _s[:]
            for _r in range(4):
                for _c in range(4):
                    _s[_c * 4 + _r] = _o[((_c - _r) % 4) * 4 + _r]
        def _invmix():
            for _c in range(4):
                _a = _s[_c * 4:_c * 4 + 4]
                _s[_c * 4 + 0] = _mul(_a[0], 14) ^ _mul(_a[1], 11) ^ _mul(_a[2], 13) ^ _mul(_a[3], 9)
                _s[_c * 4 + 1] = _mul(_a[0], 9) ^ _mul(_a[1], 14) ^ _mul(_a[2], 11) ^ _mul(_a[3], 13)
                _s[_c * 4 + 2] = _mul(_a[0], 13) ^ _mul(_a[1], 9) ^ _mul(_a[2], 14) ^ _mul(_a[3], 11)
                _s[_c * 4 + 3] = _mul(_a[0], 11) ^ _mul(_a[1], 13) ^ _mul(_a[2], 9) ^ _mul(_a[3], 14)
        _addrk(10)
        for _rnd in range(9, 0, -1):
            _invshift()
            for _i in range(16):
                _s[_i] = _isbox[_s[_i]]
            _addrk(_rnd)
            _invmix()
        _invshift()
        for _i in range(16):
            _s[_i] = _isbox[_s[_i]]
        _addrk(0)
        return bytes(_s)
    _out, _prev = b'', bytes(_iv)
    for _i in range(0, len(_data) - 15, 16):
        _blk = _data[_i:_i + 16]
        _dec = _block(_blk)
        _out += bytes(_dec[_k] ^ _prev[_k] for _k in range(16))
        _prev = _blk
    return _out

_shaanxi_table_cache = [0, None]

def _shaanxiresolve(local_id):
    import base64 as _b64, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _shaanxiCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    # 频道表缓存5分钟；现抓失败回旧表，绝不挂死
    if _shaanxi_table_cache[1] is not None and _t.time() - _shaanxi_table_cache[0] < 300:
        _d = _shaanxi_table_cache[1]
        _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
        _p = _up(_url)
        if _p.scheme in ('http', 'https') and _p.hostname == 'stream.snrtv.com' \
                and _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
            return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
    try:
        _req = _u.Request('https://toutiao.cnwest.com/static/v1/group/stream.js',
                          headers={'Accept': '*/*', 'Referer': 'http://live.snrtv.com/',
                                   'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'})
        with _u.urlopen(_req, timeout=6) as _r:
            _txt = _r.read(1048576).decode('utf-8', 'replace')
        _tv = _re.search(r'\bvar\s+sTV\s*=\s*"([A-Za-z0-9+/=]+)"', _txt)
        _radio = _re.search(r'\bvar\s+sRadio\s*=\s*"([A-Za-z0-9+/=]+)"', _txt)
        if not _tv or not _radio or len(_tv.group(1)) < 32 or len(_radio.group(1)) < 16:
            return ('', {})
        _plain = _shaanxi_aes128_cbc_decrypt(_b64.b64decode(_tv.group(1)[16:]),
                                             _tv.group(1)[:16].encode(), _radio.group(1)[:16].encode())
        _d = _j.loads(_plain.rstrip(b'\x00').decode('utf-8'))
        _shaanxi_table_cache[0] = _t.time()
        _shaanxi_table_cache[1] = _d
        _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
        _p = _up(_url)
        if _p.scheme not in ('http', 'https') or _p.hostname != 'stream.snrtv.com' \
                or not _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
            return ('', {})
        # 清单地址带秒级参数，避开 CDN 个别卡住的节点分配
        return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
    except Exception:
        _d = _shaanxi_table_cache[1]
        if _d is not None:
            _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
            _p = _up(_url)
            if _p.scheme in ('http', 'https') and _p.hostname == 'stream.snrtv.com' \
                    and _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
                return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
        return ('', {})


CHANNELS = [('卫视频道', '陕西卫视', 'shaanxi:satellite'), ('卫视频道', '农林卫视', 'shaanxi:nonglin'), ('陕西', '陕西新闻资讯频道', 'shaanxi:news'), ('陕西', '陕西都市青春频道', 'shaanxi:urban'), ('陕西', '陕西银龄频道', 'shaanxi:silver'), ('陕西', '陕西秦腔频道', 'shaanxi:qinqiang'), ('陕西', '陕西体育休闲频道', 'shaanxi:sports'), ('陕西', '陕西移动电视', 'shaanxi:mobile')]
_DISPATCH = {'shaanxi': _shaanxiresolve}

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
