# -*- coding: utf-8 -*-
"""云南模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_yunnanCHANNELS = [
    ('satellite', '云南卫视', '云南', ('yntv', 'yunnanweishi', '')),
    ('urban', '云南都市', '云南', ('yntv', 'yunnandushi', '677b92b1e4b043c7c6a7171b')),
    ('travel', '云南康旅', '云南', ('yntv', 'yunnangonggong', '677b91e5e4b095eadd68df91')),
    ('lancang', '澜湄国际', '云南', ('yntv', 'yunnanguoji', '')),
    ('lincang', '临沧综合', '云南', ('qicai', '临沧综合', '')),
    ('nujiang', '怒江综合', '云南', ('qicai', '怒江综合', '')),
    ('zhaotong', '昭通综合', '云南', ('qicai', '昭通综合', '')),
]

def _yunnanresolve(local_id):
    import json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urlencode as _ue
    _row = next((r for r in _yunnanCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _kind, _key, _room = _row[3]
    _dl = _t.monotonic() + (12 if local_id in ('lincang', 'nujiang') else 8)
    _ua = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    def _get(_url, _headers=None, _cap=None):
        _to = _dl - _t.monotonic()
        if _cap:
            _to = min(_to, _cap)
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': _ua}
        _hd.update(_headers or {})
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= 2097152:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(65536)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    def _catalog(_label, _cap=None):
        _q = _ue({'appCode': 'FABU_YUNSHI', 'companyId': 'ysxw', 'userId': 'anonymous',
                  'productId': '7F9A1B14E41B4259A34223A7D744C0DB', 'serviceCode': 'NEWUGC_YUNSHI',
                  'labelName': _label, 'currentPage': '1', 'pageNum': '100'})
        _d = _j.loads(_get('https://cloudxyapi.yntv.cn/api/xy/toc/v1/queryLivePage?' + _q,
                           {'Accept': 'application/json'}, _cap))
        if _d.get('code') != 0 or not isinstance((_d.get('data') or {}).get('results'), list):
            raise ValueError('catalog')
        return _d['data']['results']
    def _stream_of(_roomobj):
        _lives = (_roomobj or {}).get('lives') or []
        _live = next((x for x in _lives if x.get('isShow') is not False
                      and x.get('cameraPositionStatus') == 'live' and x.get('stream')), None) \
            or next((x for x in _lives if x.get('isShow') is not False and x.get('stream')), None)
        if not _live:
            raise ValueError('no live')
        _p = _up(_live['stream'])
        if _p.scheme != 'https' or _p.hostname != 'hwapi.yntv.cn' \
                or not _re.match(r'^/[A-Za-z0-9]{1,32}/[A-Za-z0-9_.-]{1,128}$', _p.path) \
                or not _p.path.endswith('.m3u8'):
            raise ValueError('bad stream')
        return _live['stream']
    def _programme():
        _d = _j.loads(_get('https://yntv-api.yntv.cn/index/jmd/getRq?name=' + _key,
                           {'Accept': 'application/json, text/javascript, */*; q=0.01',
                            'Referer': 'https://www.yntv.cn/live.html', 'Origin': 'https://www.yntv.cn'}))
        _path = _d.get('url') or ''
        if not _re.match(r'^/live/%s/chunks_dvr_range-\d{1,12}-\d{1,6}\.m3u8$' % _key, _path) \
                or not _re.match(r'^[a-f0-9]{32}$', str(_d.get('string') or ''), _re.I) \
                or not float(_d.get('time') or 0) > 0:
            raise ValueError('programme')
        return ('https://tvlive.yntv.cn%s?wsSecret=%s&wsTime=%d' % (_path, _d['string'], int(float(_d['time']))),
                {'Referer': 'https://www.yntv.cn/live.html', 'Origin': 'https://www.yntv.cn', 'User-Agent': _ua})
    def _city_lincang():
        # 临沧通/临沧融媒官方后端点台现取，无签名无短票，清单分片直连官方
        import json as _jj
        _body = _jj.dumps({'lives': [102618]}).encode()
        _last = None
        for _try in range(2):
            try:
                _to = _dl - _t.monotonic()
                if _to <= 0.1:
                    raise TimeoutError
                _req = _u.Request('https://api.lincangrongmei.cn/cms/public/components',
                                  data=_body,
                                  headers={'User-Agent': _ua,
                                           'Content-Type': 'application/json',
                                           'Accept': 'application/json'})
                with _u.urlopen(_req, timeout=_to) as _r:
                    _d = _jj.loads(_r.read(2097152).decode('utf-8', 'replace'))
                break
            except Exception as _e:
                _last = _e
        else:
            raise _last or ValueError('lincang api')
        _lives = _d.get('lives') if isinstance(_d, dict) else None
        _hit = next((x for x in (_lives or [])
                     if x.get('id') == 102618 and x.get('type') == 1
                     and '临沧' in str(x.get('name') or '')), None)
        _url = (_hit or {}).get('m3u8_url') or ''
        _p = _up(_url)
        if _p.scheme != 'https' or _p.hostname != 'channellive.lincangrongmei.cn' \
                or not _p.path.endswith('.m3u8'):
            raise ValueError('lincang stream')
        return (_url, {})
    def _city_nujiang():
        # 峡谷怒江官方后端点台现取，txSecret/txTime长票(2046)，清单分片直连官方CDN
        _d = _j.loads(_get('https://wan-nujiang.yn.ynurl.com/app/tv/channels?type=1&siteID=1',
                           {'Accept': 'application/json'}))
        _rows = _d.get('data') if isinstance(_d, dict) else None
        if isinstance(_rows, dict):
            _rows = _rows.get('channels') or _rows.get('list') or []
        _hit = next((x for x in (_rows or []) if x.get('id') == 28), None) \
            or next((x for x in (_rows or [])
                     if '新闻综合' in str(x.get('name') or x.get('channelName') or '')), None)
        _url = (_hit or {}).get('liveUrl') or (_hit or {}).get('live_url') or ''
        _p = _up(_url)
        if _p.scheme != 'https' or _p.hostname != 'zb-live.ynurl.com' \
                or not _p.path.endswith('.m3u8') or 'txSecret=' not in _p.query:
            raise ValueError('nujiang stream')
        return (_url, {})
    try:
        if _kind == 'qicai':
            if local_id == 'lincang':
                try:
                    return _city_lincang()
                except Exception:
                    pass
            elif local_id == 'nujiang':
                try:
                    return _city_nujiang()
                except Exception:
                    pass
            _rooms = _catalog('地方台')
            _hit = next((x for x in _rooms if x.get('roomName') == _key and x.get('liveStatus') == 'live'), None)
            return (_stream_of(_hit), {})
        if _room:
            try:
                _rooms = _catalog('电视', 3.5)
                _hit = next((x for x in _rooms if x.get('liveRoomId') == _room and x.get('liveStatus') == 'live'), None)
                _url = _stream_of(_hit)
                if not _get(_url, None, 3.5).lstrip().startswith('#EXTM3U'):
                    raise ValueError('probe')
                return (_url, {})
            except Exception:
                pass
        return _programme()
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '云南卫视', 'yunnan:satellite'), ('云南', '云南都市', 'yunnan:urban'), ('云南', '云南康旅', 'yunnan:travel'), ('云南', '澜湄国际', 'yunnan:lancang'), ('云南', '临沧综合', 'yunnan:lincang'), ('云南', '怒江综合', 'yunnan:nujiang'), ('云南', '昭通综合', 'yunnan:zhaotong')]
_DISPATCH = {'yunnan': _yunnanresolve}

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
