# -*- coding: utf-8 -*-
"""内蒙古模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_nmtvCHANNELS = [
    ('satellite', '内蒙古卫视', '内蒙古', (3845522, '内蒙古卫视', 'http://play1-qk.nmtv.cn/live/1769652018126032.m3u8')),
    ('mongolian-satellite', '内蒙古蒙古语卫视', '内蒙古', (2315, '内蒙古蒙古语卫视', '')),
    ('news', '内蒙古新闻综合', '内蒙古', (2316, '新闻综合', '')),
    ('economy', '内蒙古经济生活', '内蒙古', (2317, '经济生活', '')),
    ('kids', '内蒙古少儿', '内蒙古', (2318, '少儿频道', '')),
    ('culture', '内蒙古文体娱乐', '内蒙古', (2319, '文体娱乐', '')),
    ('agriculture', '内蒙古农牧', '内蒙古', (2320, '农牧频道', '')),
    ('mongolian-culture', '内蒙古蒙古语文化频道', '内蒙古', (2321, '内蒙古蒙古语文化频道', 'http://play1-qk.nmtv.cn/live/1769652109096027.m3u8')),
    ('hohhot', '呼和浩特', '内蒙古', (2331, '呼和浩特', '')),
    ('baotou', '包头', '内蒙古', (2358, '包头', '')),
    ('wuhai', '乌海', '内蒙古', (2355, '乌海', '')),
    ('chifeng', '赤峰', '内蒙古', (2351, '赤峰', '')),
    ('hulunbuir', '呼伦贝尔', '内蒙古', (2356, '呼伦贝尔', '')),
    ('hinggan', '兴安盟', '内蒙古', (2357, '兴安盟', '')),
    ('tongliao', '通辽', '内蒙古', (2353, '通辽', '')),
    ('xilingol', '锡林郭勒', '内蒙古', (2346, '锡林郭勒', '')),
    ('ulanqab', '乌兰察布', '内蒙古', (2354, '乌兰察布', '')),
    ('ordos', '鄂尔多斯', '内蒙古', (2349, '鄂尔多斯', '')),
    ('bayannur', '巴彦淖尔', '内蒙古', (2348, '巴彦淖尔', '')),
    ('alxa', '阿拉善', '内蒙古', (2347, '阿拉善', '')),
]

def _nmtv_xxtea(_data, _key, _encrypt):
    _M = 0xffffffff
    def _words(_bs, _incl):
        _n = (_bs.__len__() + 3) // 4
        _w = [0] * (_n + 1 if _incl else _n)
        for _i, _b in enumerate(_bs):
            _w[_i >> 2] |= _b << ((_i & 3) << 3)
        if _incl:
            _w[_n] = len(_bs)
        return _w
    def _bytes(_w, _incl):
        _size = len(_w) * 4
        if _incl:
            _exp = _w[-1]
            _size -= 4
            if _exp < _size - 3 or _exp > _size:
                raise ValueError('xxtea')
            _size = _exp
        return bytes((_w[_i >> 2] >> ((_i & 3) << 3)) & 0xff for _i in range(_size))
    if not _data:
        return _data
    _w = _words(_data, _encrypt)
    _k = (_words(_key, False) + [0, 0, 0, 0])[:4]
    _last = len(_w) - 1
    _delta = 0x9e3779b9
    def _mix(_z, _y, _sum, _pos, _e):
        return (((( _z >> 5 ^ (_y << 2) & _M) + (_y >> 3 ^ (_z << 4) & _M)) & _M)
                ^ (((_sum ^ _y) + (_k[(_pos & 3) ^ _e] ^ _z)) & _M)) & _M
    if _encrypt:
        _y, _z, _sum = _w[0], _w[_last], 0
        for _ in range(6 + 52 // len(_w)):
            _sum = (_sum + _delta) & _M
            _e = (_sum >> 2) & 3
            for _pos in range(_last):
                _y = _w[_pos + 1]
                _z = _w[_pos] = (_w[_pos] + _mix(_z, _y, _sum, _pos, _e)) & _M
            _y = _w[0]
            _z = _w[_last] = (_w[_last] + _mix(_z, _y, _sum, _last, _e)) & _M
    else:
        _y, _z = _w[0], _w[_last]
        _sum = ((6 + 52 // len(_w)) * _delta) & _M
        while _sum:
            _e = (_sum >> 2) & 3
            for _pos in range(_last, 0, -1):
                _z = _w[_pos - 1]
                _y = _w[_pos] = (_w[_pos] - _mix(_z, _y, _sum, _pos, _e)) & _M
            _z = _w[_last]
            _y = _w[0] = (_w[0] - _mix(_z, _y, _sum, 0, _e)) & _M
            _sum = (_sum - _delta) & _M
    return _bytes(_w, not _encrypt)

def _nmtvresolve(local_id):
    import base64 as _b64, json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _nmtvCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _uid, _raw_name, _fallback = _row[3]
    _key = '5b28bae827e651b3'.encode()
    try:
        _body = _b64.b64encode(_nmtv_xxtea(_j.dumps({'type': 1, 'size': 100}).encode(), _key, True))
        _req = _u.Request('https://api-bt.nmtv.cn/broadcast/list', data=_body,
                          headers={'Accept': 'application/json', 'Client-Type': 'web',
                                   'Content-Type': 'application/json',
                                   'Origin': 'https://www.nmtv.cn', 'Referer': 'https://www.nmtv.cn/liveTv'})
        with _u.urlopen(_req, timeout=6) as _r:
            _env = _j.loads(_r.read(2097152).decode('utf-8', 'replace'))
        if isinstance(_env, str):
            _env = _j.loads(_nmtv_xxtea(_b64.b64decode(_env), _key, False).decode('utf-8'))
        if not isinstance(_env, dict) or _env.get('code') != 0 or not isinstance(_env.get('data'), list):
            raise ValueError('envelope')
        _hit = next((x for x in _env['data'] if int(x.get('id') or 0) == _uid
                     and str(x.get('title') or '').strip() == _raw_name), None)
        if not _hit:
            _by_name = [x for x in _env['data'] if str(x.get('title') or '').strip() == _raw_name]
            _hit = _by_name[0] if len(_by_name) == 1 else None
        _stream = ''
        if _hit:
            for _v in ((_hit.get('data') or {}).get('streamUrl'), _hit.get('streamUrl'), _hit.get('url')):
                if isinstance(_v, str) and _v.strip():
                    _stream = _v.strip(); break
        if not _stream:
            raise ValueError('no stream')
        _p = _up(_stream)
        _ok = (_p.hostname == 'play1-qk.nmtv.cn' and _p.scheme == 'http') or \
              (_p.hostname in ('play1-qk.nmtv.cn', 'livestream-bt.nmtv.cn') and _p.scheme == 'https')
        if not _ok or _p.port or not _re.match(r'^/(live|nmtv)/[A-Za-z0-9_./-]+$', _p.path) \
                or not _p.path.lower().endswith('.m3u8'):
            raise ValueError('bad url')
        if _p.hostname == 'livestream-bt.nmtv.cn' and _p.path not in ('/nmtv/%dgeneral.m3u8' % _uid, '/nmtv/%sgeneral.m3u8' % (_hit.get('id') if _hit else '')):
            raise ValueError('mismatch')
        return (_stream, {'Referer': 'https://www.nmtv.cn/'})
    except Exception:
        if _fallback:
            return (_fallback, {'Referer': 'https://www.nmtv.cn/'})
        return ('', {})


CHANNELS = [('卫视频道', '内蒙古卫视', 'nmtv:satellite'), ('卫视频道', '内蒙古蒙古语卫视', 'nmtv:mongolian-satellite'), ('内蒙古', '内蒙古新闻综合', 'nmtv:news'), ('内蒙古', '内蒙古经济生活', 'nmtv:economy'), ('内蒙古', '内蒙古少儿', 'nmtv:kids'), ('内蒙古', '内蒙古文体娱乐', 'nmtv:culture'), ('内蒙古', '内蒙古农牧', 'nmtv:agriculture'), ('内蒙古', '内蒙古蒙古语文化频道', 'nmtv:mongolian-culture'), ('内蒙古', '呼和浩特', 'nmtv:hohhot'), ('内蒙古', '包头', 'nmtv:baotou'), ('内蒙古', '乌海', 'nmtv:wuhai'), ('内蒙古', '赤峰', 'nmtv:chifeng'), ('内蒙古', '呼伦贝尔', 'nmtv:hulunbuir'), ('内蒙古', '兴安盟', 'nmtv:hinggan'), ('内蒙古', '通辽', 'nmtv:tongliao'), ('内蒙古', '锡林郭勒', 'nmtv:xilingol'), ('内蒙古', '乌兰察布', 'nmtv:ulanqab'), ('内蒙古', '鄂尔多斯', 'nmtv:ordos'), ('内蒙古', '巴彦淖尔', 'nmtv:bayannur'), ('内蒙古', '阿拉善', 'nmtv:alxa')]
_DISPATCH = {'nmtv': _nmtvresolve}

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
