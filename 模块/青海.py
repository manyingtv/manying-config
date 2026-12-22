# -*- coding: utf-8 -*-
"""青海模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_qinghaiCHANNELS = [
    ('qhws', '青海卫视', '青海', ('qhbtv', '786181204964564992', 'qhws')),
    ('amdo', '安多卫视', '青海', ('qhtb', '824587377543962624', 'qhzyds')),
    ('qhsh', '青海经济生活', '青海', ('qhbtv', '786227316454875136', 'qhsh')),
    ('qhds', '青海都市', '青海', ('qhbtv', '786227009616371712', 'qhds')),
    ('geermu', '格尔木新闻综合', '青海', ('local', 'https://grmapp.geermurmt.cn/tenma01ds_tvradio/Apphome/home?channel_id=&channel_type=1',
        '新闻综合', 'xwzh', 'miku-live-hls-gemwkl-tv.geermurmt.cn', '/gemwkl-tv/xwzh.m3u8',
        'https://miku-live-hls-gemwkl-tv.geermurmt.cn/gemwkl-tv/xwzh.m3u8?sign=bd290c67d513b07aa49842b8aedd02c2&t=1876791311')),
    ('haidong', '海东综合频道', '青海', ('local', 'https://hdapp.hdhhy.cn/tenma01ds_tvradio/Apphome/home?channel_id=&channel_type=1',
        '海东综合频道', 'zhds', 'hls-hdapp.hdhhy.cn', '/ashh-tv/zhds.m3u8',
        'https://hls-hdapp.hdhhy.cn/ashh-tv/zhds.m3u8?sign=26c873e6e3d94ba02aa78c0fbf326dfd&t=1886228277')),
]

def _qinghairesolve(local_id):
    import hashlib as _h, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urlencode as _ue
    _row = next((r for r in _qinghaiCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _ua = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    def _getj(_url, _headers):
        _hd = {'Accept': 'application/json, text/html, */*', 'User-Agent': _ua}
        _hd.update(_headers)
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=6) as _r:
            return _j.loads(_r.read(1048576).decode('utf-8', 'replace'))
    try:
        _p = _row[3]
        if _p[0] == 'local':
            try:
                _d = _getj(_p[1], {})
                _hits = [x for x in ((_d.get('data') or {}).get('channel_info') or [])
                         if int(x.get('id') or 0) == 1 and int(x.get('channel_type') or 0) == 1
                         and x.get('name') == _p[2] and x.get('stream_key') == _p[3]]
                if _d.get('code') != 200 or len(_hits) != 1:
                    raise ValueError('local')
                _url = str(_hits[0].get('m3u8') or '')
                _up2 = _up(_url)
                if _up2.scheme != 'https' or _up2.hostname != _p[4] or _up2.path != _p[5]:
                    raise ValueError('local url')
                # 海东官方HLS主机https握手坏（清单502），同主机http清单分片正常
                if _up2.hostname == 'hls-hdapp.hdhhy.cn':
                    _url = 'http://' + _url[len('https://'):]
                return (_url, {})
            except Exception:
                _fb = _p[6]
                if _fb.startswith('https://hls-hdapp.hdhhy.cn/'):
                    _fb = 'http://' + _fb[len('https://'):]
                return (_fb, {})
        _api = 'https://mapi.qhbtv.com.cn/cloudlive-manage-mapi/api/topic/detail'
        if _p[0] == 'qhbtv':
            _sec = str(int(_t.time()))
            _sign = list(_h.md5(('1075' + _sec).encode()).hexdigest())
            for _at, _from in ((0, 0), (7, 2), (14, 4), (21, 6), (30, 8)):
                _sign[_at:_at + 2] = list(_sec[_from:_from + 2])
            _url = _api + '?' + _ue({'id': _p[1], 'company_id': '1075', 'signature': ''.join(_sign)})
            _hd = {'Referer': 'https://h5.qhbtv.com.cn/front-cloudlive-manage-h5/index.html',
                   'Origin': 'https://h5.qhbtv.com.cn'}
        else:
            _url = _api + '?' + _ue({'id': _p[1], 'tenant_id': '0', 'app_secret': '069486993db4acc22c846557c8880d9a'})
            _hd = {'Referer': 'https://www.qhtb.cn/zy/onlin/onlin_tv/', 'Origin': 'https://www.qhtb.cn'}
        _d = _getj(_url, _hd)
        if _d.get('error_code') is not None and int(_d.get('error_code') or 0) != 200:
            return ('', {})
        for _cam in (_d.get('topic_camera') or []):
            for _st in (_cam.get('streams') or []):
                _raw = str(_st.get('hls') or '')
                _up2 = _up(_raw)
                _m = _re.match(r'^/([a-z0-9]{1,32})/[a-z0-9]{1,16}/live\.m3u8$', _up2.path)
                _q = dict(x.split('=', 1) for x in _up2.query.split('&') if '=' in x)
                if _up2.scheme == 'https' and _up2.hostname == 'live.qhbtv.com.cn' and _m \
                        and _m.group(1) == _p[2] \
                        and _re.match(r'^[0-9a-f]{32}$', _q.get('encrypt') or '', _re.I) \
                        and _re.match(r'^\d{9,11}$', _q.get('timestamp') or ''):
                    return (_raw, {})
        return ('', {})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '青海卫视', 'qinghai:qhws'), ('卫视频道', '安多卫视', 'qinghai:amdo'), ('青海', '青海经济生活', 'qinghai:qhsh'), ('青海', '青海都市', 'qinghai:qhds'), ('青海', '格尔木新闻综合', 'qinghai:geermu'), ('青海', '海东综合频道', 'qinghai:haidong')]
_DISPATCH = {'qinghai': _qinghairesolve}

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
