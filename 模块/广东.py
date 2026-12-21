# -*- coding: utf-8 -*-
"""广东模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_gdtv_CHANNELS = [
    ('43', '广东卫视', '广东', '43'),
    ('44', '广东珠江', '广东', '44'),
    ('45', '广东新闻', '广东', '45'),
    ('48', '广东民生', '广东', '48'),
    ('47', '广东体育', '广东', '47'),
    ('51', '大湾区卫视', '广东', '51'),
    ('46', '大湾区卫视（海外版）', '广东', '46'),
    ('53', '广东影视', '广东', '53'),
    ('16', '广东4K超高清', '广东', '16'),
    ('54', '广东少儿', '广东', '54'),
    ('66', '嘉佳卡通', '广东', '66'),
    ('15', '岭南戏曲', '广东', '15'),
    ('74', '广东移动', '广东', '74'),
    ('100', '广东台经典剧', '广东', '100'),
    ('94', '广东纪录片', '广东', '94'),
    ('99', '广东健康', '广东', '99'),
    ('102', 'GRTN生活', '广东', '102'),
]

_gdtv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_gdtv_CA_KEY = '89541943007407288657755311868534'

_gdtv_CA_SECRET = 'dfkcY1c3sfuw1Cii9DWj8UO3iQy2hqlDxyvDXd1oVMxwYVDSgeB6phO9eW1dfuwX'

_gdtv_DEVICE_ID = 'WEB_' + str(_gdtv_uuid.uuid4())

def _gdtv_signed_headers(url):
    _ts = str(int(_gdtv_time.time() * 1000))
    _sig = _gdtv_base64.b64encode(_gdtv_hmac.new(
        _gdtv_CA_SECRET.encode(), ('GET\n%s\n%s\n' % (url, _ts)).encode(),
        _gdtv_hashlib.sha256).digest()).decode()
    return {'X-ITOUCHTV-Ca-Key': _gdtv_CA_KEY,
            'X-ITOUCHTV-Ca-Signature': _sig,
            'X-ITOUCHTV-Ca-Timestamp': _ts,
            'X-ITOUCHTV-CLIENT': 'WEB_PC'}

def _gdtv_get_json(url, deadline):
    _headers = _gdtv_signed_headers(url)
    _headers.update({'X-ITOUCHTV-DEVICE-ID': _gdtv_DEVICE_ID,
                     'User-Agent': _gdtv_UA,
                     'Content-Type': 'application/json',
                     'Accept': 'application/json, text/plain, */*',
                     'Origin': 'https://www.gdtv.cn',
                     'Referer': 'https://www.gdtv.cn/'})
    _req = _gdtv_request.Request(url, headers=_headers)
    with _gdtv_request.urlopen(_req, timeout=max(0.1, deadline - _gdtv_time.time())) as _resp:
        return _gdtv_json.loads(_resp.read(1048576).decode('utf-8', 'replace'))

def _gdtv_ws_node(initial_node, deadline):
    # 手写最小 WebSocket 客户端：握手后发 {"route":"getwsparam","message":<node>}，
    # 等 status=201 的应答取 wsnode。只用标准库 socket/ssl。
    _timeout = max(0.1, deadline - _gdtv_time.time())
    _raw = _gdtv_socket.create_connection(('tcdn-ws.itouchtv.cn', 3800), timeout=_timeout)
    try:
        _raw.settimeout(max(0.1, deadline - _gdtv_time.time()))
        _sock = _gdtv_ssl.create_default_context().wrap_socket(
            _raw, server_hostname='tcdn-ws.itouchtv.cn')
        _sock.settimeout(_timeout)
        _key = _gdtv_base64.b64encode(_gdtv_os.urandom(16)).decode()
        _sock.sendall((
            'GET /connect HTTP/1.1\r\nHost: tcdn-ws.itouchtv.cn:3800\r\n'
            'Upgrade: websocket\r\nConnection: Upgrade\r\n'
            'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n'
            'Origin: https://www.gdtv.cn\r\nUser-Agent: %s\r\n\r\n'
            % (_key, _gdtv_UA)).encode())
        _buf = b''
        while b'\r\n\r\n' not in _buf:
            _sock.settimeout(max(0.1, deadline - _gdtv_time.time()))
            _chunk = _sock.recv(4096)
            if not _chunk:
                raise IOError('ws closed')
            _buf += _chunk
        _head, _buf = _buf.split(b'\r\n\r\n', 1)
        if b' 101' not in _head.split(b'\r\n', 1)[0]:
            raise IOError('ws handshake failed')
        _payload = _gdtv_json.dumps(
            {'route': 'getwsparam', 'message': initial_node}).encode()
        _mask = _gdtv_os.urandom(4)
        _masked = bytes(_b ^ _mask[_i % 4] for _i, _b in enumerate(_payload))
        if len(_payload) < 126:
            _frame = bytes([0x81, 0x80 | len(_payload)]) + _mask + _masked
        else:
            _frame = bytes([0x81, 0xFE]) + len(_payload).to_bytes(2, 'big') + _mask + _masked
        _sock.sendall(_frame)

        def _read_exact(n):
            nonlocal _buf
            while len(_buf) < n:
                _sock.settimeout(max(0.1, deadline - _gdtv_time.time()))
                _chunk = _sock.recv(65536)
                if not _chunk:
                    raise IOError('ws closed')
                _buf += _chunk
            _out, _buf = _buf[:n], _buf[n:]
            return _out

        _message = b''
        while _gdtv_time.time() < deadline:
            _b0, _b1 = _read_exact(2)
            _fin, _opcode = _b0 & 0x80, _b0 & 0x0F
            _length = _b1 & 0x7F
            if _length == 126:
                _length = int.from_bytes(_read_exact(2), 'big')
            elif _length == 127:
                _length = int.from_bytes(_read_exact(8), 'big')
            if _b1 & 0x80:
                _read_exact(4)
            _data = _read_exact(_length) if _length else b''
            if _opcode == 8:
                raise IOError('ws closed by peer')
            if _opcode == 9:  # ping -> pong
                _mask = _gdtv_os.urandom(4)
                _sock.sendall(bytes([0x8A, 0x80 | len(_data)]) + _mask
                              + bytes(_b ^ _mask[_i % 4] for _i, _b in enumerate(_data)))
                continue
            if _opcode in (0, 1, 2):
                _message += _data
                if not _fin:
                    continue
                try:
                    _obj = _gdtv_json.loads(_message.decode('utf-8', 'replace'))
                except Exception:
                    _message = b''
                    continue
                _message = b''
                if _obj.get('status') != 201:
                    continue
                _node = _obj.get('wsnode')
                if isinstance(_node, str) and _node and len(_node) <= 8192:
                    return _node
                raise IOError('ws node invalid')
        raise IOError('ws timeout')
    finally:
        try:
            _raw.close()
        except Exception:
            pass

def _gdtv_official_url(raw):
    try:
        _url = _gdtv_parse.urlparse(str(raw or '').strip())
        if _url.scheme != 'https' or not _url.path.startswith('/live/') \
                or not _url.path.lower().endswith('.m3u8'):
            return ''
        _query = _gdtv_parse.parse_qs(_url.query)
        if _url.hostname == 'tcdn.itouchtv.cn' and _query.get('t_token'):
            return raw.strip()
        if _url.hostname == 'lbplay.grtn.cn' and _query.get('auth_key'):
            return raw.strip()
    except Exception:
        pass
    return ''

def _gdtv_resolve(local_id):
    _cid = str(local_id or '')
    if _cid not in dict((c[0], c) for c in _gdtv_CHANNELS):
        return ('', {})
    _deadline = _gdtv_time.time() + 20
    try:
        _initial = _gdtv_get_json('https://tcdn-api.itouchtv.cn/getParam', _deadline)
        _node = _initial.get('node') if isinstance(_initial, dict) else ''
        if not isinstance(_node, str) or not _node or len(_node) > 8192:
            return ('', {})
        if _node.endswith('-1'):
            try:
                _node = _gdtv_ws_node(_node, _deadline)
            except Exception:
                pass  # 换不到正式 node 时退回初始 node 再试频道接口
        _url = ('https://gdtv-api.gdtv.cn/api/tv/v2/tvChannel/%s?tvChannelPk=%s&node=%s'
                % (_cid, _cid,
                   _gdtv_base64.b64encode(_node.encode('latin1')).decode()))
        _preflight = _gdtv_request.Request(_url, method='OPTIONS', headers={
            'User-Agent': _gdtv_UA,
            'Origin': 'https://www.gdtv.cn',
            'Access-Control-Request-Method': 'GET',
            'Access-Control-Request-Headers':
                'content-type,x-itouchtv-ca-key,x-itouchtv-ca-signature,'
                'x-itouchtv-ca-timestamp,x-itouchtv-client,x-itouchtv-device-id'})
        try:
            with _gdtv_request.urlopen(
                    _preflight, timeout=max(0.1, _deadline - _gdtv_time.time())) as _resp:
                _resp.read(65536)
        except Exception:
            # 省预检接口仍回200但下发短令牌致清单403，预检失败直接回空
            return ('', {})
        try:
            _detail = _gdtv_get_json(_url, _deadline)
        except Exception:
            _detail = _gdtv_get_json(_url, _deadline)
        if not isinstance(_detail, dict) or int(_detail.get('pk') or 0) != int(_cid):
            return ('', {})
        _streams = _gdtv_json.loads(_detail.get('playUrl') or '{}')
        _candidates = [_streams.get('hd')] + list(_streams.values()) \
            if isinstance(_streams, dict) else []
        for _candidate in _candidates:
            _stream = _gdtv_official_url(_candidate)
            if _stream:
                return (_stream, {'User-Agent': _gdtv_UA,
                                   'Referer': 'https://www.gdtv.cn/'})
    except Exception:
        pass
    return ('', {})

_jiangmen_CHANNELS = [
    ('1', '江门综合', '广东', '4x3T0dO'),
]

_jiangmen_ORIGIN = 'http://tideweblive.jmtv.cn'

_jiangmen_INFO_PATH = '/lsdream/336E7E6818120C00FA7E8129A9999A10/info.json'

_jiangmen_HEADERS = {'Referer': 'http://www.jmtv.cn/live/jm_live_h5.shtml?pid=1',
                     'Origin': 'http://www.jmtv.cn',
                     'User-Agent': 'Mozilla/5.0'}

def _jiangmen_b36(n):
    _digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    if n == 0:
        return '0'
    _out = ''
    while n:
        n, _r = divmod(n, 36)
        _out = _digits[_r] + _out
    return _out

def _jiangmen_daily_key(cid, now_ms):
    _shanghai = _jiangmen_datetime.datetime.utcfromtimestamp(now_ms / 1000 + 8 * 3600)
    _midnight = int(_jiangmen_datetime.datetime(
        _shanghai.year, _shanghai.month, _shanghai.day,
        tzinfo=_jiangmen_datetime.timezone(
            _jiangmen_datetime.timedelta(hours=8))).timestamp() * 1000)
    _sum = 0
    _previous = -1
    _delta = 0
    for _char in cid:
        _n = ord(_char)
        _sum += _n
        if _previous != -1:
            _delta += _previous - _n
        _previous = _n
    _sum += _delta
    _seed = _jiangmen_b36(_midnight)
    _total = sum(ord(_char) for _char in _seed)
    _difference = abs(_total - _sum)
    _seed = _jiangmen_b36(_sum)[::-1] + _seed[5:] + _seed[:5]
    _head, _tail = _seed[:4], _seed[4:]
    _parity = ((_shanghai.weekday() + 1) % 7) % 2  # 周日=0
    _chars = []
    for _i in range(len(cid)):
        if _i % 2 == _parity:
            _chars.append(_seed[_i % len(_seed)])
        else:
            _prior = cid[_i - 1] if _i > 0 else ''
            if not _prior:
                _chars.append(_head[_i] if _i < len(_head) else '')
            else:
                _index = _head.find(_prior)
                if _index == -1:
                    _chars.append(_prior)
                else:
                    _chars.append(_tail[_index] if _index < len(_tail) else '')
    return (_jiangmen_b36(_difference)[::-1] + ''.join(_chars))[:len(cid)]

def _jiangmen_resolve(local_id):
    if str(local_id or '') != '1':
        return ('', {})
    try:
        _now_ms = int(_jiangmen_time.time() * 1000)
        _token = _jiangmen_hashlib.md5(
            ('%d%sDream' % (_now_ms, _jiangmen_INFO_PATH)).encode()).hexdigest()
        _info_url = '%s%s?t=%x&token=%s' % (
            _jiangmen_ORIGIN, _jiangmen_INFO_PATH, _now_ms, _token)
        _req = _jiangmen_request.Request(_info_url, headers=_jiangmen_HEADERS)
        with _jiangmen_request.urlopen(_req, timeout=7.5) as _resp:
            if _resp.status != 200:
                return ('', {})
            _info = _jiangmen_json.loads(_resp.read(1048576).decode('utf-8', 'replace'))
        _rows = [c for c in (_info.get('channels') or [])
                 if c.get('i') == '4x3T0dO' and c.get('n') == '江门综合频道'
                 and str(c.get('t')) == '1']
        _daily = (_info.get('play') or {}).get('dl')
        if len(_rows) != 1 or _daily not in (0, 1):
            return ('', {})
        _row = _rows[0]
        if str(_row.get('l') or '').rstrip('/') != _jiangmen_ORIGIN \
                or not any(int(r.get('n') or 0) == 993
                           for r in (_row.get('r') or []) if isinstance(r, dict)):
            return ('', {})
        _name = _jiangmen_daily_key('4x3T0dO', _now_ms) if _daily == 1 else 'live'
        _url = '%s/lsdream/4x3T0dO/993/%s.m3u8' % (_jiangmen_ORIGIN, _name)
        return (_url, dict(_jiangmen_HEADERS))
    except Exception:
        return ('', {})

_meizhouhakka_CHANNELS = [
    ('1', '梅州客家生活', '广东', 'https://livepull.hellohakka.cn/live/ch_kejiashenghuo.m3u8'),
]

def _meizhouhakka_resolve(local_id):
    for _cid, _name, _group, _url in _meizhouhakka_CHANNELS:
        if str(local_id or '') == _cid:
            return (_url, {})
    return ('', {})

_sztv_CHANNELS = []

def _sztv_resolve(local_id):
    return ('', {})

_gztvCHANNELS = [
    ('3001', '广州综合', '贵州', ('3001', '综合频道')),
    ('3002', '广州新闻', '贵州', ('3002', '新闻频道')),
    ('3003', '广州南国都市4K', '贵州', ('3003', '4K南国都市频道')),
]

def _gztvresolve(local_id):
    import json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _gztvCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    try:
        _req = _u.Request('https://gzbn.gztv.com:7443/media-cloud-manage-app/liveChannel/queryLiveChannelList?type=1',
                          headers={'Accept': 'application/json, text/plain, */*',
                                   'Origin': 'https://huacheng.gz-cmc.com',
                                   'Referer': 'https://huacheng.gz-cmc.com/',
                                   'User-Agent': 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if _d.get('code') != 200:
            return ('', {})
        for _it in (_d.get('data') or []):
            if str(_it.get('code') or '').strip() != _row[3][0]:
                continue
            if str(_it.get('name') or '').strip() not in (_row[3][1], _row[1]):
                continue
            for _raw in (_it.get('url'), _it.get('httpUrl'), _it.get('httpBackUrl')):
                _p = _up(str(_raw or '').strip())
                _q = dict(x.split('=', 1) for x in _p.query.split('&') if '=' in x)
                if (_p.scheme in ('http', 'https') and _p.hostname == 'tencentplaywebsite.gztv.com'
                        and _re.match(r'^/live/[A-Za-z0-9_-]+\.m3u8$', _p.path, _re.I)
                        and _re.match(r'^[A-Fa-f0-9]+$', _q.get('txSecret') or '')
                        and _re.match(r'^[A-Fa-f0-9]+$', _q.get('txTime') or '')):
                    return ('http://' + str(_raw).strip().split('://', 1)[1], {})
        return ('', {})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '广东卫视', 'gdtv:43'), ('卫视频道', '大湾区卫视', 'gdtv:51'), ('卫视频道', '大湾区卫视（海外版）', 'gdtv:46'), ('广东', '广东珠江', 'gdtv:44'), ('广东', '广东新闻', 'gdtv:45'), ('广东', '广东民生', 'gdtv:48'), ('广东', '广东体育', 'gdtv:47'), ('广东', '广东影视', 'gdtv:53'), ('广东', '广东4K超高清', 'gdtv:16'), ('广东', '广东少儿', 'gdtv:54'), ('广东', '嘉佳卡通', 'gdtv:66'), ('广东', '岭南戏曲', 'gdtv:15'), ('广东', '广东移动', 'gdtv:74'), ('广东', '广东台经典剧', 'gdtv:100'), ('广东', '广东纪录片', 'gdtv:94'), ('广东', '广东健康', 'gdtv:99'), ('广东', 'GRTN生活', 'gdtv:102'), ('广东', '江门综合', 'jiangmen:1'), ('广东', '梅州客家生活', 'meizhouhakka:1'), ('贵州', '广州综合', 'gztv:3001'), ('贵州', '广州新闻', 'gztv:3002'), ('贵州', '广州南国都市4K', 'gztv:3003')]
_DISPATCH = {'gdtv': _gdtv_resolve, 'jiangmen': _jiangmen_resolve, 'meizhouhakka': _meizhouhakka_resolve, 'gztv': _gztvresolve, 'sztv': _sztv_resolve}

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
