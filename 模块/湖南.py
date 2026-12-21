# -*- coding: utf-8 -*-
"""湖南模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_mgtvCHANNELS = [
    ('mgtv-287', '金鹰卡通', '湖南', '287'),
    ('mgtv-280', '湖南经视', '湖南', '280'),
    ('mgtv-344', '湖南娱乐', '湖南', '344'),
    ('mgtv-221', '湖南电影', '湖南', '221'),
    ('mgtv-346', '湖南都市', '湖南', '346'),
    ('mgtv-484', '湖南电视剧', '湖南', '484'),
    ('mgtv-316', '金鹰纪实', '湖南', '316'),
    ('mgtv-261', '湖南爱晚', '湖南', '261'),
    ('mgtv-229', '湖南国际', '湖南', '229'),
    ('mgtv-218', '快乐垂钓', '湖南', '218'),
    ('mgtv-269', '长沙新闻综合', '湖南', '269'),
    ('mgtv-254', '长沙政法', '湖南', '254'),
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

def _mgtvresolve(local_id):
    import hashlib
    import json
    import re
    import time
    import urllib.parse
    import uuid
    param = _batch8param(_mgtvCHANNELS, local_id)
    if not param:
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Origin': 'https://www.mgtv.com',
               'Referer': 'https://www.mgtv.com/', 'Accept': 'application/json'}
    try:
        did = str(uuid.uuid4())
        params = {
            'cameraId': param, 'activityId': '', 'platform': '4',
            'appVersion': 'imgotv-pch5-1.2.3', 'clientKey': 'pcweb',
            'auth_mode': '1', 'local_definition': '', 'init_definition': '2',
            'did': did, 'uid': '', 'token': '',
            '_t': str(int(time.time() * 1000)), 'deviceId': did,
            'hdts': 'h265,h264', 'lls': '1', 'supportFlv': '1',
        }
        flat = ''.join('%s%s' % (k, params[k]) for k in sorted(params))
        secret = 'LMFwh1k1m@pvt#Pt'
        sign = hashlib.md5((secret + flat + secret).encode()).hexdigest().upper()
        query = dict(params, _support='10000000', sign=sign)
        payload = json.loads(_batch8get(
            'https://pwlp.bz.mgtv.com/v1/live/source?' + urllib.parse.urlencode(query),
            headers, timeout=6))
        if str(payload.get('code')) != '0':
            return ('', {})
        best = None
        for source in (payload.get('data') or {}).get('sources') or []:
            url = str(source.get('url') or '').strip()
            parts = urllib.parse.urlsplit(url)
            host = parts.hostname or ''
            if parts.scheme != 'https' or not parts.path.lower().endswith('.m3u8') \
                    or str(source.get('format') or '').lower() != '.m3u8' \
                    or not (host == 'mgtv.com' or host.endswith(('.mgtv.com', '.hitv.com', '.imgo.tv'))
                            or host in ('hitv.com', 'imgo.tv')):
                continue
            rank = (int(source.get('definition') or 0),
                    1 if re.search(r'h264|avc', str(source.get('videoFormat') or ''), re.I) else 0)
            if best is None or rank > best[0]:
                best = (rank, url)
        if not best:
            return ('', {})
        # 官方 CDN 校验 Origin/Referer，须随地址带上。
        return (best[1], {'User-Agent': _batch8UA, 'Origin': 'https://www.mgtv.com',
                          'Referer': 'https://www.mgtv.com/'})
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('湖南', '金鹰卡通', 'mgtv:mgtv-287'), ('湖南', '湖南经视', 'mgtv:mgtv-280'), ('湖南', '湖南娱乐', 'mgtv:mgtv-344'), ('湖南', '湖南电影', 'mgtv:mgtv-221'), ('湖南', '湖南都市', 'mgtv:mgtv-346'), ('湖南', '湖南电视剧', 'mgtv:mgtv-484'), ('湖南', '金鹰纪实', 'mgtv:mgtv-316'), ('湖南', '湖南爱晚', 'mgtv:mgtv-261'), ('湖南', '湖南国际', 'mgtv:mgtv-229'), ('湖南', '快乐垂钓', 'mgtv:mgtv-218')]
_DISPATCH = {'mgtv': _mgtvresolve}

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
