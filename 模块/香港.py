# -*- coding: utf-8 -*-
"""香港模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_fengshowsCHANNELS = [
    ('fengshows-info', '凤凰资讯', '香港', '7c96b084-60e1-40a9-89c5-682b994fb680'),
    ('fengshows-chinese', '凤凰中文', '香港', 'f7f48462-9b13-485b-8101-7b54716411ec'),
    ('fengshows-hongkong', '凤凰香港', '香港', '15e02d92-1698-416c-af2f-3e9a872b4d78'),
]

_hkstvCHANNELS = [
    ('hkstv-live', '香港卫视', '香港', 'live'),
]

_batch8UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

def _batch8get(url, headers, timeout=6):
    import gzip
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(1048576)
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    return raw.decode('utf-8', 'replace')

def _batch8param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None

def _fengshowsresolve(local_id):
    import json
    import urllib.parse
    param = _batch8param(_fengshowsCHANNELS, local_id)
    if not param:
        return ('', {})
    headers = {'Accept': 'application/json', 'fengshows-client': 'app(fs-web,1000000);',
               'User-Agent': _batch8UA}
    try:
        detail = json.loads(_batch8get(
            'https://api.fengshows.cn/hub/resource/live/%s?platform=web' % param,
            headers, timeout=6))
        if 'status' in detail and str(detail.get('status')) != '0':
            return ('', {})
        info = detail.get('data') or detail
        if info.get('available') == 0 or info.get('region_unauthorized') \
                or info.get('live_type') != 'tv':
            return ('', {})
        # 游客档 hd（480p），无需登录；登录档需账号凭证，不在本片段范围。
        ticket = json.loads(_batch8get(
            'https://api.fengshows.cn/hub/live/auth-url?' + urllib.parse.urlencode(
                {'live_qa': 'hd', 'live_id': param}), headers, timeout=6))
        if str(ticket.get('status')) != '0':
            return ('', {})
        url = str((ticket.get('data') or {}).get('live_url') or '')
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ('http', 'https') \
                or not (parts.hostname or '').endswith(('fengshows.cn', 'fengshows.com')) \
                or not parts.path.lower().endswith('.flv'):
            return ('', {})
        return (url, {'User-Agent': _batch8UA})
    except Exception:
        return ('', {})

def _hkstvresolve(local_id):
    import json
    import re
    import urllib.parse
    if not _batch8param(_hkstvCHANNELS, local_id):
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Referer': 'https://hkstv.tv/',
               'Accept': 'application/json, text/plain, */*'}
    try:
        channel = json.loads(_batch8get(
            'https://hkstv.tv/services/live/default', headers, timeout=6))
        source_id = str((channel.get('data') or {}).get('sourceid') or '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', source_id):
            return ('', {})
        player = json.loads(_batch8get(
            'https://hkstv.tv/lives/api/player/%s?mode=live&protocal=hls'
            % urllib.parse.quote(source_id), headers, timeout=6))
        raw = str(player.get('url') or (player.get('data') or {}).get('url') or '').strip()
        if raw.lower().startswith('http:'):
            raw = 'https:' + raw[5:]
        parts = urllib.parse.urlsplit(raw)
        if parts.scheme != 'https' or parts.hostname != 'webcast.hkstv.tv' \
                or parts.path != '/livestream/%s/playlist.m3u8' % source_id:
            return ('', {})
        # 官方 CDN 拒绝部分播放器标识，须带浏览器标识与来源头直连。
        return (raw, {'User-Agent': _batch8UA, 'Referer': 'https://hkstv.tv/'})
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('卫视频道', '香港卫视', 'hkstv:hkstv-live'), ('香港', '凤凰资讯', 'fengshows:fengshows-info'), ('香港', '凤凰中文', 'fengshows:fengshows-chinese'), ('香港', '凤凰香港', 'fengshows:fengshows-hongkong')]
_DISPATCH = {'fengshows': _fengshowsresolve, 'hkstv': _hkstvresolve}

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
