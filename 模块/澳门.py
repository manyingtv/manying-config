# -*- coding: utf-8 -*-
"""澳门模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_lotustvCHANNELS = [
    ('lotustv-live', '澳门莲花卫视', '澳门', 'live'),
]

_tdmCHANNELS = [
    ('tdm-ctvp', '澳视澳门', '澳门', 'https://live5.tdm.com.mo/ch1/ch1.live/playlist.m3u8'),
    ('tdm-ptvp', '澳视葡文', '澳门', 'https://live5.tdm.com.mo/ch2/ch2.live/playlist.m3u8'),
    ('tdm-sports', '澳门体育', '澳门', 'https://live5.tdm.com.mo/ch4/sport_ch4.live/playlist.m3u8'),
    ('tdm-info', '澳门资讯', '澳门', 'https://live5.tdm.com.mo/ch5/info_ch5.live/playlist.m3u8'),
    ('tdm-variety', '澳门综艺', '澳门', 'https://live5.tdm.com.mo/ch6/hd_ch6.live/playlist.m3u8'),
    ('tdm-satellite', '澳门-Macau', '澳门', 'https://live5.tdm.com.mo/ch3/ch3.live/playlist.m3u8'),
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

_lotustv_cache = [0, '']

def _lotustvresolve(local_id):
    import html
    import json
    import re
    import urllib.parse
    if not _batch8param(_lotustvCHANNELS, local_id):
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Referer': 'https://www.lotustv.mo/',
               'Accept': 'text/html'}
    # 入口缓存5分钟，免每次两步抓官网转圈
    import time as _lt
    if _lotustv_cache[1] and _lt.time() < _lotustv_cache[0]:
        return (_lotustv_cache[1], {'User-Agent': _batch8UA,
                                    'Referer': 'https://www.lotustv.mo/'})
    try:
        home = _batch8get('https://www.lotustv.mo/', headers, timeout=12)
        embed = None
        for tag in re.findall(r'<iframe\b[^>]*>', home, re.I):
            if re.search(r'\bid\s*=\s*["\']onlive["\']', tag, re.I):
                m = re.search(r'\bsrc\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if m:
                    embed = html.unescape(m.group(1)).strip()
                break
        if embed and embed.startswith('//'):
            embed = 'https:' + embed
        m = re.fullmatch(r'https://cloud\.quklive\.com/cloud/a/embed/(\d+)', embed or '')
        if not m:
            return ('', {})
        page = _batch8get(embed, headers, timeout=12)
        m2 = re.search(r'\bvar\s+activity\s*=\s*(\{.*\})\s*;', page)
        if not m2:
            return ('', {})
        activity = json.loads(m2.group(1))
        if str(activity.get('id')) != m.group(1):
            return ('', {})
        url = str((activity.get('urlGroup') or {}).get('hlsUrl') or '')
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != 'https' \
                or not re.fullmatch(r'play-[a-z0-9-]+\.quklive\.com', parts.hostname or '') \
                or parts.path != '/live/%s.m3u8' % m.group(1) \
                or 'auth_key=' not in parts.query:
            return ('', {})
        _lotustv_cache[0] = _lt.time() + 300
        _lotustv_cache[1] = url
        return (url, {'User-Agent': _batch8UA, 'Referer': 'https://www.lotustv.mo/'})
    except Exception:
        return ('', {})

def _tdmresolve(local_id):
    import json
    param = _batch8param(_tdmCHANNELS, local_id)
    if not param:
        return ('', {})
    url = param
    try:
        payload = json.loads(_batch8get(
            'https://www.tdm.com.mo/api/v1/common/get-domain',
            {'User-Agent': _batch8UA,
             'Referer': 'https://www.tdm.com.mo/zh-hans/live?ssr=on',
             'Accept': 'application/json'}, timeout=4))
        route = payload.get('data') or {}
        src = str(route.get('sourceLiveDomain') or '')
        dst = str(route.get('liveDomain') or '')
        if src and dst and url.startswith(src):
            url = dst + url[len(src):]
        # 2026-12-25修：上面先换成本地域名locallive（澳门外403），
        # 必须再按domains表换到全球域名globallive/live5才播得了，
        # 所以domains映射连跑两遍，第二遍接上locallive->globallive
        for _ in range(2):
            for key, value in (route.get('domains') or {}).items():
                if key and value and url.startswith(str(key)):
                    url = str(value) + url[len(str(key)):]
    except Exception:
        url = param  # 路由接口取不到时退回官网写的源地址
    import urllib.parse
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != 'https' or not (parts.hostname or '').endswith('.tdm.com.mo') \
            or not parts.path.endswith('.m3u8'):
        return ('', {})
    return (url, {'User-Agent': _batch8UA,
                  'Referer': 'https://www.tdm.com.mo/zh-hans/live?ssr=on'})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('卫视频道', '澳门莲花卫视', 'lotustv:lotustv-live'), ('澳门', '澳视澳门', 'tdm:tdm-ctvp'), ('澳门', '澳视葡文', 'tdm:tdm-ptvp'), ('澳门', '澳门体育', 'tdm:tdm-sports'), ('澳门', '澳门资讯', 'tdm:tdm-info'), ('澳门', '澳门综艺', 'tdm:tdm-variety'), ('澳门', '澳门-Macau', 'tdm:tdm-satellite')]
_DISPATCH = {'lotustv': _lotustvresolve, 'tdm': _tdmresolve}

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
