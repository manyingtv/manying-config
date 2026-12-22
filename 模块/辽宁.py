# -*- coding: utf-8 -*-
"""辽宁模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_liaoningCHANNELS = [
    ('c077b260424404846285cba1e1759280', '辽宁卫视', '辽宁', 'liaoning|c077b260424404846285cba1e1759280'),
    ('10d3de0d03c62e85a1a281bbde8b6952', '辽宁都市', '辽宁', 'liaoning|10d3de0d03c62e85a1a281bbde8b6952'),
    ('918510749a0f319ec12ff695b1c95230', '辽宁影视剧', '辽宁', 'liaoning|918510749a0f319ec12ff695b1c95230'),
    ('854e7044de9fef5163ae36fabb72de56', '辽宁教育青少', '辽宁', 'liaoning|854e7044de9fef5163ae36fabb72de56'),
    ('078ce87dcf5384d51e4655cb962fda18', '辽宁生活', '辽宁', 'liaoning|078ce87dcf5384d51e4655cb962fda18'),
    ('e0bb9a7fd9afa954658bc50d0681cd49', '辽宁体育休闲', '辽宁', 'liaoning|e0bb9a7fd9afa954658bc50d0681cd49'),
    ('8e95535378bd3e5f7494bc23ab1cb117', '辽宁北方', '辽宁', 'liaoning|8e95535378bd3e5f7494bc23ab1cb117'),
    ('7ff8ce0d226f2eb92e332be0cb13b406', '新动漫', '辽宁', 'liaoning|7ff8ce0d226f2eb92e332be0cb13b406'),
    ('fb3cf5af7cd3bcbde56c280cad2e64cb', '辽宁移动电视', '辽宁', 'liaoning|fb3cf5af7cd3bcbde56c280cad2e64cb'),
    ('7e29bde4f41ca08642b7fc3ce4eb1ae4', '家庭理财', '辽宁', 'liaoning|7e29bde4f41ca08642b7fc3ce4eb1ae4'),
    ('d447fcc472f14c7f14872d4e26b12d8f', '沈阳新闻综合', '辽宁', 'shenyang|d447fcc472f14c7f14872d4e26b12d8f'),
    ('eaecc3f39a6e94f2ac6197c229b4cd6b', '沈阳经济', '辽宁', 'shenyang|eaecc3f39a6e94f2ac6197c229b4cd6b'),
    ('acb1a5713531ac7feb7836b1b4db442c', '沈阳公共', '辽宁', 'shenyang|acb1a5713531ac7feb7836b1b4db442c'),
]

_liaoning_TENANTS = {
    'liaoning': ('bdrm.bdy.lnyun.com.cn', 'bdrmtvzb.lnyun.com.cn'),
    'shenyang': ('sygbdst.bdy.lnyun.com.cn', 'sygbdsttvzb.lnyun.com.cn'),
}

# 沈阳3台走云盛京官方接口现取：北斗沈阳租户未配直播（playableType=none），
# 2026-12-22 自拆云盛京 H5 天马接口，无签名无登录。sid 不变。
# 点台时拉官方 Apphome/home 拿最新 m3u8，不写死直链，官方换域名/路径自动跟。
_YUNSHENGJING_HOME = 'https://app.yunshengjing.com/tenma01ds_tvradio/Apphome/home'
_YUNSHENGJING_CHANNELS = {
    # sid: (stream_key, 官方台名)
    'd447fcc472f14c7f14872d4e26b12d8f': ('xwzh', '新闻综合'),
    'eaecc3f39a6e94f2ac6197c229b4cd6b': ('jjpd', '经济频道'),
    'acb1a5713531ac7feb7836b1b4db442c': ('ggpd', '公共频道'),
}

def _yunshengjing_resolve(local_id):
    import json as _json
    import urllib.parse as _up
    import urllib.request as _ur
    stream_key, official_name = _YUNSHENGJING_CHANNELS[local_id]
    req = _ur.Request(_YUNSHENGJING_HOME, headers={
        'User-Agent': 'Mozilla/5.0',
        'Referer': 'https://app.yunshengjing.com/',
        'Accept': 'application/json',
    })
    with _ur.urlopen(req, timeout=6) as resp:
        payload = _json.loads(resp.read(1048576).decode('utf-8', 'replace'))
    if int(payload.get('code') or 0) != 200:
        return ('', {})
    rows = ((payload.get('data') or {}).get('channel_info') or [])
    row = None
    for item in rows:
        if str(item.get('stream_key') or '') == stream_key:
            row = item
            break
    if row is None:
        for item in rows:
            if str(item.get('name') or '') == official_name:
                row = item
                break
    if row is None:
        return ('', {})
    url = str(row.get('m3u8') or '').strip()
    parts = _up.urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname \
            or '.m3u8' not in parts.path.lower():
        return ('', {})
    return (url, {})

_liaoning_UA = 'okhttp/4.12.0'

_liaoning_auth_cache = {}

_liaoning_CLIENT_KEY_B64 = (
    'MIIEogIBAAKCAQEApmgjiZZk4bgwp6CVh+OOSWbYp5IcIsK6pnSvzm2KAfLDD1Zo'
    'yw52xCjiT4rPfWJ2AUHETdnBhLziDFbnhy6ZoSOBfZm4XyXGYZ5URq0HJaMTbTxG'
    'NsZiCuxTxTJYF1UDConxKaZuOGLHFqvK68DJDBFzcjiyksNlcCViYGVgIXFgGqQ6'
    '3uQtPCdsT4VCtwhrqafjpiDMp7R2lDs/sn9uBE6eHOuEAS3Etn8C4vZARX+vLPa1'
    'bOjKyt7wo/wDWxVQFoRQqEdq1HTP08TME9/US3/FT3QWx9g+/LO4QxsgqNjC2iUL'
    'zfCGrKsQpXMrgdUQ6QkywEFWtM4LheE0l/O5ZwIDAQABAoIBADCcPjlcgha/8BKf'
    'od7C1hdSIFr/HxH2cYDbmFnEfOqpyFpsIwuiK4aM7ONQiOE3SIKAfEBDqrjEVoJF'
    'RrgiIEXGsfaHV6kPx15P2o2U0QApHa0szNQGarCHLcdut/YE4vEKr7S7hfoZvM++'
    'GnZ46CIK3P8SWfPueWzjttOy+Xx7ARb844d7FJlPHukaWlXfF2BMhDKeKidjZ4kq'
    'VEwLpuo3dRMnCnftCumC0Duzj/DLYG3TGGHmMYoZcaAQafdLuJfUPCwSdf03P3kh'
    'BK+BrClG19tVcmRs0QkRyf+uxqs86/vAqCIba1kWfitouZ/y4cz/t1CepsRhZ7zP'
    'UXisgL0CgYEA6YBjHGuClbAThCuSN5edF2jBA1mlF16RLE5jG9sqGxWlvJK00FXX'
    'rB9Ez9wTym4jrfH5PfkNxPMOZLZLnUx10H4RcJ7MZE0r3TixenfeLnQOFOAiHdgH'
    'UdN+/z2nqH5NIfFWlfckVcFjNMSvY18p217oMx9oCzTyZBneV5ZKQZ0CgYEAtnDG'
    'Vk6nUbM4qCHmYz9wgDIBxGxNwG43tBdTMIT7i4LKIhybz/+PQ3J90XU/EOy+X3Je'
    'r1PV141OX72aVaB4Ay6O6osWNpkv1tjfzItfoyQgLbAYw5dIugBSzVckvmptyu20'
    'l/6IIoz/OATbb7X5eNelZabu+qbommovZtF7qdMCgYATcGzP4ONuMsptJnN1zVl2'
    'qXHoJX5pA6ZyWdRGbWiD+LljiZMkBQF/gtrnsxqyr5io0ow9bI6I5vM7zzFcVxE3'
    '2kb5aT762rHcKOwdlf0ZQPArLL2qXmG9ni3kce2TSXCCcuUSdxC/Uuo/amBvlWyW'
    'psAOAX9X74B+dOjdwdVMwQKBgGZ2af35CKGq/Uv4VhMxgvaMn0944CYOALzlSLR8'
    'S2YsG2gTFzM3PXfM6nrj1Xqk67phWmovtG7uDrFYpEAo8p4e3Oc/HEenuyV4AiE3'
    'uYu/c08VkqLu6UqFefuXUKycy3LoE8A1lLGK7J/CopdX5XeH7X1sxtUBPqvSrTKa'
    'vlA/AoGAYcljmW/KxmvoRvpUIB5y0l0ZKsKWQgBkZAph3943jtEiSedcPJksd4Mw'
    'sBdsQ7OTfXitIV0ERx/xM1gXxsMAiDKTCSynqCLHcTF7vYRvapoSrxmgEbxnnyss'
    'EikDUpm6pBwpZ4S53AdfrGsvQFxKz8aLIkOYzVTCGKs/4WlW1/c='
)

def _liaoning_der_ints(data):
    ints = []
    pos = [0]

    def read_len():
        first = data[pos[0]]
        pos[0] += 1
        if first < 0x80:
            return first
        n = first & 0x7F
        val = int.from_bytes(data[pos[0]:pos[0] + n], 'big')
        pos[0] += n
        return val

    def walk(end):
        while pos[0] < end:
            tag = data[pos[0]]
            pos[0] += 1
            length = read_len()
            start = pos[0]
            if tag == 0x02:
                ints.append(int.from_bytes(data[start:start + length], 'big'))
                pos[0] = start + length
            elif tag in (0x30, 0x31):
                walk(start + length)
            else:
                pos[0] = start + length

    walk(len(data))
    return ints

def _liaoning_rsa_decrypt(value):
    import base64 as _b64
    ints = _liaoning_der_ints(_b64.b64decode(_liaoning_CLIENT_KEY_B64))
    # PKCS#1 私钥：version, n, e, d, ...
    n, d = ints[1], ints[3]
    k = (n.bit_length() + 7) // 8
    cipher = _b64.b64decode(value)
    if len(cipher) != k:
        raise ValueError('cipher len')
    block = pow(int.from_bytes(cipher, 'big'), d, n).to_bytes(k, 'big')
    if block[0] != 0 or block[1] != 2:
        raise ValueError('padding')
    sep = block.find(b'\x00', 2)
    if sep < 10 or sep == len(block) - 1:
        raise ValueError('padding sep')
    return block[sep + 1:].decode('utf-8')

def _liaoning_oauth_sign(channel_id):
    import base64 as _b64
    import hashlib as _hashlib
    import random as _random
    import time as _time
    seconds = int(_time.time())
    digit = _random.randrange(10)
    a = _random.randrange(1, 3)
    b = _random.randrange(a + 1, 5)
    c = _random.randrange(b + 1, 7)
    d = _random.randrange(c + 1, 10)
    text = ''
    last = 0
    for position in (a, b, c, d):
        text += channel_id[last:position] + str(digit)
        last = position
    text += channel_id[last:]
    digest = _hashlib.md5(
        (_hashlib.sha256(text.encode()).hexdigest() + str(seconds)).encode()
    ).hexdigest().upper()
    prefix = _b64.b64encode(('%d%d%d%d%d%d' % (digit, a, b, c, d, seconds)).encode()).decode()
    return prefix + digest

def _liaoning_request_json(url, host, deadline, method='GET'):
    import json as _json
    import time as _time
    import urllib.request as _ur
    # 官方北斗接口间歇断连（RemoteDisconnected），2026-12-22 实测约半数首拉失败、
    # 重试即通；不重试会把 live 台误报 502。最多3次，仍在 deadline 内。
    last_err = None
    for attempt in range(3):
        req = _ur.Request(url, headers={
            'User-Agent': _liaoning_UA, 'backos': 'phone',
            'Referer': 'https://' + host, 'Accept': 'application/json',
        }, method=method, data=b'' if method == 'POST' else None)
        timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
        try:
            with _ur.urlopen(req, timeout=timeout) as resp:
                payload = _json.loads(resp.read(1048576).decode('utf-8', 'replace'))
            break
        except Exception as err:
            last_err = err
            if attempt == 2 or _time.monotonic() >= deadline:
                raise
            _time.sleep(0.4)
    if int(payload.get('code') or 0) != 200:
        raise ValueError('api code')
    return payload

def _liaoning_auth(tenant_id, channel_id, deadline):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    now = _time.time()
    cached = _liaoning_auth_cache.get(tenant_id)
    if cached and cached[0] > now:
        return cached[1], cached[2]
    host, stream_host = _liaoning_TENANTS[tenant_id]
    params = _up.urlencode({'domainId': channel_id, 'version': '6',
                             'sign': _liaoning_oauth_sign(channel_id)})
    payload = _liaoning_request_json(
        'https://%s/cloud/apis/live/api/domain/getOauth?%s' % (host, params),
        host, deadline, method='POST')
    data = payload.get('data')
    if isinstance(data, str):
        data = _json.loads(data)
    if not data or data.get('domain') != stream_host:
        raise ValueError('domain')
    remaining = float(data.get('referTimeOut') or 0)
    if remaining <= 0:
        raise ValueError('expired')
    pull_key = _liaoning_rsa_decrypt(data.get('pullKey') or '')
    refer = _liaoning_rsa_decrypt(data.get('refer') or '')
    if not _re.fullmatch(r'[A-Za-z0-9]{1,64}', pull_key):
        raise ValueError('pullKey')
    referer = refer if _re.match(r'https?://', refer) else 'http://' + refer
    if not _re.fullmatch(r'https?://[a-z0-9-]+\.bdy\.lnyun\.com\.cn/?', referer):
        raise ValueError('referer')
    ttl = max(0.0, min(600.0, remaining - 30))
    _liaoning_auth_cache[tenant_id] = (now + ttl, pull_key, referer)
    return pull_key, referer

def _liaoningresolve(local_id):
    import hashlib as _hashlib
    import json as _json
    import time as _time
    import urllib.parse as _up
    if local_id in _YUNSHENGJING_CHANNELS:
        try:
            return _yunshengjing_resolve(local_id)
        except Exception:
            return ('', {})
    try:
        param = None
        for row in _liaoningCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        tenant_id, channel_id = param.split('|', 1)
        host, stream_host = _liaoning_TENANTS[tenant_id]
        deadline = _time.monotonic() + 7.5
        payload = _liaoning_request_json(
            'https://%s/cloud/apis/live/api/program/getPlayableUrl?domainId=%s' % (host, channel_id),
            host, deadline)
        data = payload.get('data') or {}
        if str(data.get('playableType') or '') != 'live':
            return ('', {})  # 官方当前只给回看的频道不列直播地址
        playable = data.get('playableUrl')
        if isinstance(playable, str):
            playable = _json.loads(playable)
        raw = str((playable or {}).get('m3u8') or '')
        parts = _up.urlsplit(raw)
        if parts.scheme != 'https' or parts.hostname != stream_host \
                or not parts.path.lower().endswith('.m3u8'):
            return ('', {})
        pull_key, referer = _liaoning_auth(tenant_id, channel_id, deadline)
        expires = int(_time.time()) + 1800
        digest = _hashlib.md5(
            ('%s-%d-0-0-%s' % (parts.path, expires, pull_key)).encode()).hexdigest()
        query = _up.parse_qsl(parts.query)
        query.append(('auth_key', '%d-0-0-%s' % (expires, digest)))
        url = _up.urlunsplit((parts.scheme, parts.netloc, parts.path,
                               _up.urlencode(query), ''))
        return (url, {'Referer': referer, 'User-Agent': _liaoning_UA})
    except Exception:
        return ('', {})

_dalianCHANNELS = [
    ('7', '大连新闻综合', '辽宁', '新闻综合频道'),
    ('8', '大连生活', '辽宁', '生活频道'),
    ('9', '大连文体', '辽宁', '文体频道'),
]

_dalian_API_ORIGIN = 'https://wan-dlrm.dlrm.cn'

_dalian_UA = 'DalianCloud/5.7.0 (Android; MediaX)'

_dalian_SERVER_PK = ('04195D1F93F950DDCC8C8384DD47DEBBD19B2897753686DE6B2EC87B583578325DF'
                     '9191865258EB22A08AEFE4AA5E0EAD59D0EFB0187B0649EEF9008222BD3DA22')

_dalian_APP_KEY = 'mediax-dev-app'

_dalian_APP_SECRET = '367bde41-4eae-4c59-b151-47fc1ce83153'

_dalian_auth_cache = [0, '']

_dalian_SM2_P = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF

_dalian_SM2_A = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFC

_dalian_SM2_B = 0x28E9FA9E9D9F5E344D5A9E4BCF6509A7F39789F515AB8F92DDBCBD414D940E93

_dalian_SM2_N = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFF7203DF6B21C6052B53BBF40939D54123

_dalian_SM2_G = (0x32C4AE2C1F1981195F9904466A39C9948FE30BBFF2660BE1715A4589334C74C7,
                 0xBC3736A2F4F6779C59BDCEE36B692153D0A9877CC62A474002DF32E52139F0A0)

_dalian_SM3_IV = (0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
                  0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E)

def _dalian_sm3(data):
    def rotl(x, n):
        n %= 32
        return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF if n else x & 0xFFFFFFFF

    length = len(data)
    padded = bytearray(data)
    padded.append(0x80)
    while len(padded) % 64 != 56:
        padded.append(0)
    padded += (length * 8).to_bytes(8, 'big')
    v = list(_dalian_SM3_IV)
    for off in range(0, len(padded), 64):
        block = padded[off:off + 64]
        w = [int.from_bytes(block[i:i + 4], 'big') for i in range(0, 64, 4)]
        for j in range(16, 68):
            x = w[j - 16] ^ w[j - 9] ^ rotl(w[j - 3], 15)
            p1 = x ^ rotl(x, 15) ^ rotl(x, 23)
            w.append((p1 ^ rotl(w[j - 13], 7) ^ w[j - 6]) & 0xFFFFFFFF)
        w2 = [w[j] ^ w[j + 4] for j in range(64)]
        a, b, c, d, e, f, g, h = v
        for j in range(64):
            t = 0x79CC4519 if j < 16 else 0x7A879D8A
            ss1 = rotl((rotl(a, 12) + e + rotl(t, j)) & 0xFFFFFFFF, 7)
            ss2 = ss1 ^ rotl(a, 12)
            if j < 16:
                tt1 = (a ^ b ^ c) + d + ss2 + w2[j]
                tt2 = (e ^ f ^ g) + h + ss1 + w[j]
            else:
                tt1 = ((a & b) | (a & c) | (b & c)) + d + ss2 + w2[j]
                tt2 = ((e & f) | ((~e) & g)) + h + ss1 + w[j]
            d, c, b, a = c, rotl(b, 9), a, tt1 & 0xFFFFFFFF
            h, g, f, e = g, rotl(f, 19), e, (rotl(tt2 & 0xFFFFFFFF, 9)
                                              ^ rotl(tt2 & 0xFFFFFFFF, 17)
                                              ^ (tt2 & 0xFFFFFFFF)) & 0xFFFFFFFF
        v = [(x ^ y) & 0xFFFFFFFF for x, y in zip(v, (a, b, c, d, e, f, g, h))]
    return b''.join(x.to_bytes(4, 'big') for x in v)

def _dalian_sm2_double(point):
    if point is None:
        return None
    x, y, z = point
    if y == 0:
        return None
    p = _dalian_SM2_P
    yy = y * y % p
    yyyy = yy * yy % p
    zz = z * z % p
    s = 4 * x * yy % p
    m = (3 * x * x + _dalian_SM2_A * zz % p * zz) % p
    nx = (m * m - 2 * s) % p
    ny = (m * (s - nx) - 8 * yyyy) % p
    nz = 2 * y * z % p
    return (nx, ny, nz)

def _dalian_sm2_add_mixed(point, affine):
    if point is None:
        return (affine[0], affine[1], 1)
    x, y, z = point
    p = _dalian_SM2_P
    zz = z * z % p
    u2 = affine[0] * zz % p
    s2 = affine[1] * z % p * zz % p
    h = (u2 - x) % p
    dy = (s2 - y) % p
    if h == 0:
        return None if dy else _dalian_sm2_double(point)
    hh = h * h % p
    i = 4 * hh % p
    j = h * i % p
    r = 2 * dy % p
    vv = x * i % p
    nx = (r * r - j - 2 * vv) % p
    ny = (r * (vv - nx) - 2 * y * j) % p
    nz = ((z + h) * (z + h) - zz - hh) % p
    return (nx, ny, nz)

def _dalian_sm2_mul(scalar, affine):
    if scalar <= 0 or scalar >= _dalian_SM2_N:
        raise ValueError('scalar')
    result = None
    for bit in bin(scalar)[2:]:
        if result is not None:
            result = _dalian_sm2_double(result)
        if bit == '1':
            result = _dalian_sm2_add_mixed(result, affine)
    if result is None:
        raise ValueError('infinity')
    x, y, z = result
    zinv = pow(z, _dalian_SM2_P - 2, _dalian_SM2_P)
    z2 = zinv * zinv % _dalian_SM2_P
    return (x * z2 % _dalian_SM2_P, y * z2 % _dalian_SM2_P * zinv % _dalian_SM2_P)

def _dalian_sm2_parse_point(raw):
    text = str(raw or '')
    if text[:2].lower() == '04':
        text = text[2:]
    if len(text) != 128:
        raise ValueError('point')
    point = (int(text[:64], 16), int(text[64:], 16))
    p = _dalian_SM2_P
    if point[0] >= p or point[1] >= p or (point[1] * point[1] - point[0] ** 3
                                           - _dalian_SM2_A * point[0] - _dalian_SM2_B) % p:
        raise ValueError('curve')
    return point

def _dalian_sm2_random_scalar():
    import os as _os
    while True:
        value = int.from_bytes(_os.urandom(32), 'big')
        if 0 < value < _dalian_SM2_N:
            return value

def _dalian_sm2_kdf(shared_xy, length):
    out = b''
    counter = 1
    while len(out) < length:
        out += _dalian_sm3(shared_xy + counter.to_bytes(4, 'big'))
        counter += 1
    return out[:length]

def _dalian_sm2_encrypt(public_key, plaintext):
    target = _dalian_sm2_parse_point(public_key)
    message = plaintext if isinstance(plaintext, bytes) else str(plaintext).encode()
    while True:
        ephemeral = _dalian_sm2_random_scalar()
        c1 = _dalian_sm2_mul(ephemeral, _dalian_SM2_G)
        shared = _dalian_sm2_mul(ephemeral, target)
        xy = shared[0].to_bytes(32, 'big') + shared[1].to_bytes(32, 'big')
        mask = _dalian_sm2_kdf(xy, len(message))
        if message and not any(mask):
            continue
        c2 = bytes(m ^ k for m, k in zip(message, mask))
        c3 = _dalian_sm3(shared[0].to_bytes(32, 'big') + message
                         + shared[1].to_bytes(32, 'big'))
        return ('%064x%064x' % c1) + c2.hex() + c3.hex()

def _dalian_sm2_decrypt(private_scalar, ciphertext):
    text = str(ciphertext or '')
    if text[:2].lower() == '04':
        text = text[2:]
    if len(text) < 192 or len(text) % 2:
        raise ValueError('cipher')
    c1 = _dalian_sm2_parse_point('04' + text[:128])
    c2 = bytes.fromhex(text[128:-64])
    c3 = text[-64:].lower()
    shared = _dalian_sm2_mul(private_scalar, c1)
    xy = shared[0].to_bytes(32, 'big') + shared[1].to_bytes(32, 'big')
    mask = _dalian_sm2_kdf(xy, len(c2))
    message = bytes(m ^ k for m, k in zip(c2, mask))
    digest = _dalian_sm3(shared[0].to_bytes(32, 'big') + message
                         + shared[1].to_bytes(32, 'big')).hex()
    if digest != c3:
        raise ValueError('integrity')
    return message

def _dalian_get_json(url, headers, deadline):
    import json as _json
    import time as _time
    import urllib.request as _ur
    req = _ur.Request(url, headers=headers)
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        return _json.loads(resp.read(1048576).decode('utf-8', 'replace'))

def _dalian_token(deadline):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    now_ms = int(_time.time() * 1000)
    if _dalian_auth_cache[1] and _dalian_auth_cache[0] > now_ms + 30000:
        return _dalian_auth_cache[1]
    private_scalar = _dalian_sm2_random_scalar()
    public_point = _dalian_sm2_mul(private_scalar, _dalian_SM2_G)
    public_key = '04%064x%064x' % public_point
    query = _up.urlencode({
        'type': _dalian_sm2_encrypt(_dalian_SERVER_PK, 'app'),
        'key': _dalian_sm2_encrypt(_dalian_SERVER_PK, _dalian_APP_KEY),
        'secret': _dalian_sm2_encrypt(_dalian_SERVER_PK, _dalian_APP_SECRET),
        'publicKey': _dalian_sm2_encrypt(_dalian_SERVER_PK, public_key),
    })
    payload = _dalian_get_json(
        _dalian_API_ORIGIN + '/app/security/token?' + query,
        {'Accept': 'application/json', 'User-Agent': _dalian_UA}, deadline)
    if int(payload.get('status') if payload.get('status') is not None else -1) != 0 \
            or not isinstance(payload.get('data'), str):
        raise ValueError('token status')
    decoded = _json.loads(_dalian_sm2_decrypt(private_scalar, payload['data']).decode('utf-8'))
    token = str(decoded.get('token') or '')
    timeout = int(decoded.get('timeout') or 0)
    if not _re.fullmatch(r'app\.[A-Za-z0-9.]+', token) or timeout <= now_ms:
        raise ValueError('token content')
    _dalian_auth_cache[0] = timeout
    _dalian_auth_cache[1] = token
    return token

def _dalianresolve(local_id):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    try:
        param = None
        for row in _dalianCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        token = _dalian_token(deadline)
        now_ms = int(_time.time() * 1000)
        ticket_plain = _json.dumps(
            {'token': token, 'timestamp': now_ms + 3 * 3600 * 1000,
             'secret': _dalian_APP_SECRET}, separators=(',', ':'))
        ticket = _dalian_sm2_encrypt(_dalian_SERVER_PK, ticket_plain)
        query = _up.urlencode({
            'siteID': '1', 'type': '1', 'appID': '1', 'siteId': '1',
            'curVersions': '2', 'appVersion': '5.7.0', 'longitude': '0',
            'latitude': '0', 'location': '', 'deviceId': 'iptv-dalian-extractor',
        })
        payload = _dalian_get_json(
            _dalian_API_ORIGIN + '/app/tv/channels?' + query,
            {'Accept': 'application/json', 'User-Agent': _dalian_UA,
             'ticket': ticket, 'source': 'APP'}, deadline)
        if int(payload.get('status') if payload.get('status') is not None else -1) != 0:
            return ('', {})
        channels = (payload.get('data') or {}).get('channels') or []
        for channel in channels:
            if int(channel.get('id') or 0) != int(local_id):
                continue
            if int(channel.get('siteID') or 0) != 1 or int(channel.get('type') or 0) != 1:
                return ('', {})
            if str(channel.get('name') or '').strip() != param:
                return ('', {})
            url = str(channel.get('liveUrl') or '')
            parts = _up.urlsplit(url)
            if parts.scheme != 'https' or parts.hostname != 'livepull.dlrm.cn' \
                    or not _re.fullmatch(r'/dlrm/[0-9a-f-]{36}\.m3u8', parts.path, _re.I):
                return ('', {})
            qs = dict(_up.parse_qsl(parts.query))
            if set(qs) != {'txSecret', 'txTime'} \
                    or not _re.fullmatch(r'[0-9a-f]{64}', qs.get('txSecret', ''), _re.I) \
                    or not _re.fullmatch(r'[0-9a-f]{8}', qs.get('txTime', ''), _re.I):
                return ('', {})
            if int(qs['txTime'], 16) <= int(_time.time()) + 60:
                return ('', {})
            return (url, {'Referer': _dalian_API_ORIGIN + '/', 'User-Agent': _dalian_UA})
        return ('', {})
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]


CHANNELS = [('卫视频道', '辽宁卫视 -15', 'liaoning:c077b260424404846285cba1e1759280'), ('辽宁', '辽宁都市', 'liaoning:10d3de0d03c62e85a1a281bbde8b6952'), ('辽宁', '辽宁影视剧', 'liaoning:918510749a0f319ec12ff695b1c95230'), ('辽宁', '辽宁教育青少', 'liaoning:854e7044de9fef5163ae36fabb72de56'), ('辽宁', '辽宁生活', 'liaoning:078ce87dcf5384d51e4655cb962fda18'), ('辽宁', '辽宁体育休闲', 'liaoning:e0bb9a7fd9afa954658bc50d0681cd49'), ('辽宁', '辽宁北方', 'liaoning:8e95535378bd3e5f7494bc23ab1cb117'), ('辽宁', '新动漫', 'liaoning:7ff8ce0d226f2eb92e332be0cb13b406'), ('辽宁', '辽宁移动电视', 'liaoning:fb3cf5af7cd3bcbde56c280cad2e64cb'), ('辽宁', '家庭理财', 'liaoning:7e29bde4f41ca08642b7fc3ce4eb1ae4'), ('辽宁', '沈阳新闻综合', 'liaoning:d447fcc472f14c7f14872d4e26b12d8f'), ('辽宁', '沈阳经济', 'liaoning:eaecc3f39a6e94f2ac6197c229b4cd6b'), ('辽宁', '沈阳公共', 'liaoning:acb1a5713531ac7feb7836b1b4db442c'), ('辽宁', '大连新闻综合', 'dalian:7'), ('辽宁', '大连生活', 'dalian:8'), ('辽宁', '大连文体', 'dalian:9')]
_DISPATCH = {'liaoning': _liaoningresolve, 'dalian': _dalianresolve}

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

# ---- 大连78新动态鉴权（93外层拆入） ----


# ---- 大连78新动态鉴权（93外层拆入） ----
# ---------------- 大连新动态鉴权 ----------------
_dalian_session_cache = [0, '', '', '', 0]  # timeout_ms,token,key,secret,offset_ms


def _dalian_request_json(url, headers, deadline, method='GET', data=None):
    import json as _json
    import time as _time
    import urllib.request as _ur
    req = _ur.Request(url, headers=headers, method=method, data=data)
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        return _json.loads(resp.read(262144).decode('utf-8', 'replace'))


def _dalian_enc04(key, plaintext):
    return '04' + _dalian_sm2_encrypt(key, plaintext)


def _dalian_decode(payload, private_scalar):
    import json as _json
    if int(payload.get('status') if payload.get('status') is not None
           else -1) != 0 or not isinstance(payload.get('data'), str):
        raise ValueError('status')
    return _json.loads(
        _dalian_sm2_decrypt(private_scalar, payload['data']).decode('utf-8'))


def _dalian_session(deadline, force=False):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    now_ms = int(_time.time() * 1000)
    if not force and _dalian_session_cache[1] \
            and _dalian_session_cache[0] > now_ms + 30000:
        return tuple(_dalian_session_cache)
    private_scalar = _dalian_sm2_random_scalar()
    public_point = _dalian_sm2_mul(private_scalar, _dalian_SM2_G)
    public_key = '04%064x%064x' % public_point
    base_headers = {'Accept': 'application/json',
                    'User-Agent': _dalian_UA,
                    'Content-Type': 'application/json'}
    time_payload = _dalian_request_json(
        _dalian_API_ORIGIN + '/app/time', base_headers, deadline)
    if int(time_payload.get('status') if time_payload.get('status')
           is not None else -1) != 0 \
            or not isinstance(time_payload.get('data'), int):
        raise ValueError('time')
    offset_ms = time_payload['data'] - int(_time.time() * 1000)
    meta_payload = _dalian_request_json(
        _dalian_API_ORIGIN + '/app/security/keySecret', base_headers,
        deadline, method='POST',
        data=_json.dumps({'publicKey': public_key}).encode())
    meta = _dalian_decode(meta_payload, private_scalar)
    key = str(meta.get('key') or '')
    secret = str(meta.get('secret') or '')
    if not _re.fullmatch(r'04[0-9a-f]{128}', key, _re.I) or not secret:
        raise ValueError('dynamic key')
    received_ms = int(_time.time() * 1000)
    query = _up.urlencode({
        'type': _dalian_enc04(key, 'app'),
        'publicKey': _dalian_enc04(key, public_key),
        'key': _dalian_enc04(key, _dalian_APP_KEY),
        'secret': _dalian_enc04(key, secret),
    })
    token_payload = _dalian_request_json(
        _dalian_API_ORIGIN + '/app/security/token?' + query,
        {'Accept': 'application/json', 'User-Agent': _dalian_UA,
         'ticketV2': 'no',
         'Content-Type': 'application/x-www-form-urlencoded'}, deadline)
    decoded = _dalian_decode(token_payload, private_scalar)
    token = str(decoded.get('token') or '')
    timeout = int(decoded.get('timeout') or 0) - offset_ms
    expire = meta.get('expire')
    if isinstance(expire, (int, float)) and expire > 0:
        key_timeout = int(expire - offset_ms) if expire > 1e12 \
            else received_ms + int(expire * 1000)
        timeout = min(timeout, key_timeout)
    if not _re.fullmatch(r'app\.[A-Za-z0-9.]+', token) \
            or timeout <= int(_time.time() * 1000):
        raise ValueError('token content')
    _dalian_session_cache[:] = [timeout, token, key, secret, offset_ms]
    return tuple(_dalian_session_cache)


def _dalianresolve(local_id):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    try:
        param = None
        for row in _dalianCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 12.0
        for attempt in (0, 1):
            _timeout, token, key, secret, offset_ms = _dalian_session(
                deadline, force=bool(attempt))
            timestamp = int(_time.time() * 1000) + offset_ms
            ticket = _dalian_enc04(key, _json.dumps(
                {'token': token, 'secret': secret,
                 'timestamp': timestamp}, separators=(',', ':')))
            query = _up.urlencode({
                'type': '1', 'siteId': '1', 'siteID': '1',
                'siteid': '1', 'appID': '1', 'timestamp': timestamp})
            payload = _dalian_request_json(
                _dalian_API_ORIGIN + '/app/tv/channels?' + query,
                {'Accept': 'application/json', 'User-Agent': _dalian_UA,
                 'Content-Type': 'application/json',
                 'ticketV2': ticket, 'source': 'APP'}, deadline)
            status = int(payload.get('status')
                         if payload.get('status') is not None else -1)
            if status == 401 and attempt == 0:
                continue
            if status != 0:
                return ('', {})
            channels = (payload.get('data') or {}).get('channels') or []
            for channel in channels:
                if int(channel.get('id') or 0) != int(local_id):
                    continue
                if int(channel.get('siteID') or 0) != 1 \
                        or int(channel.get('type') or 0) != 1:
                    return ('', {})
                if str(channel.get('name') or '').strip() != param:
                    return ('', {})
                url = str(channel.get('liveUrl') or '')
                parts = _up.urlsplit(url)
                if parts.scheme != 'https' \
                        or parts.hostname != 'livepull.dlrm.cn' \
                        or not _re.fullmatch(
                            r'/dlrm/[0-9a-f-]{36}\.m3u8', parts.path, _re.I):
                    return ('', {})
                qs = dict(_up.parse_qsl(parts.query))
                if set(qs) != {'txSecret', 'txTime'} \
                        or not _re.fullmatch(r'[0-9a-f]{64}',
                                             qs.get('txSecret', ''), _re.I) \
                        or not _re.fullmatch(r'[0-9a-f]{8}',
                                             qs.get('txTime', ''), _re.I):
                    return ('', {})
                if int(qs['txTime'], 16) <= int(_time.time()) + 60:
                    return ('', {})
                return (url, {'Referer': _dalian_API_ORIGIN + '/',
                              'User-Agent': _dalian_UA})
            return ('', {})
        return ('', {})
    except Exception:
        return ('', {})

_DISPATCH["dalian"]=_dalianresolve
