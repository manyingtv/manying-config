# -*- coding: utf-8 -*-
"""天津模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_tianjinCHANNELS = [
    ('satellite', '天津卫视', '天津', '30001110000000000000000000000698'),
    ('news', '天津新闻', '天津', '30001110000000000000000000000699'),
    ('arts', '天津文艺', '天津', '30001110000000000000000000000700'),
    ('film', '天津影视', '天津', '30001110000000000000000000000701'),
    ('city', '天津都市', '天津', '30001110000000000000000000000702'),
    ('sports', '天津体育', '天津', '30001110000000000000000000000692'),
    ('education', '天津教育', '天津', '30001110000000000000000000000693'),
]

_tianjin_API = 'https://jyapi2.wisetv.com.cn:8684/v3'

_tianjin_UA = 'okhttp/4.9.3'

_tianjin_AK = 'HyQuy347BBv9En+0VZ8ToA=='

_tianjin_SK = 'CQNRW8hsdrKKwHr1ofFgdw=='

_tianjin_3DES_KEY = b'298826ae269c0ba92bc6b7fb'

_tianjin_BUNDLE = 'cn.com.enorth.jinyun'

_tianjin_pk_cache = [0, '']

_tianjin_DES_IP = (58,50,42,34,26,18,10,2,60,52,44,36,28,20,12,4,62,54,46,38,30,22,14,6,64,56,48,40,32,24,16,8,57,49,41,33,25,17,9,1,59,51,43,35,27,19,11,3,61,53,45,37,29,21,13,5,63,55,47,39,31,23,15,7)

_tianjin_DES_FP = (40,8,48,16,56,24,64,32,39,7,47,15,55,23,63,31,38,6,46,14,54,22,62,30,37,5,45,13,53,21,61,29,36,4,44,12,52,20,60,28,35,3,43,11,51,19,59,27,34,2,42,10,50,18,58,26,33,1,41,9,49,17,57,25)

_tianjin_DES_E = (32,1,2,3,4,5,4,5,6,7,8,9,8,9,10,11,12,13,12,13,14,15,16,17,16,17,18,19,20,21,20,21,22,23,24,25,24,25,26,27,28,29,28,29,30,31,32,1)

_tianjin_DES_P = (16,7,20,21,29,12,28,17,1,15,23,26,5,18,31,10,2,8,24,14,32,27,3,9,19,13,30,6,22,11,4,25)

_tianjin_DES_PC1 = (57,49,41,33,25,17,9,1,58,50,42,34,26,18,10,2,59,51,43,35,27,19,11,3,60,52,44,36,63,55,47,39,31,23,15,7,62,54,46,38,30,22,14,6,61,53,45,37,29,21,13,5,28,20,12,4)

_tianjin_DES_PC2 = (14,17,11,24,1,5,3,28,15,6,21,10,23,19,12,4,26,8,16,7,27,20,13,2,41,52,31,37,47,55,30,40,51,45,33,48,44,49,39,56,34,53,46,42,50,36,29,32)

_tianjin_DES_SHIFTS = (1,1,2,2,2,2,2,2,1,2,2,2,2,2,2,1)

_tianjin_DES_S = (
    (14,4,13,1,2,15,11,8,3,10,6,12,5,9,0,7,0,15,7,4,14,2,13,1,10,6,12,11,9,5,3,8,4,1,14,8,13,6,2,11,15,12,9,7,3,10,5,0,15,12,8,2,4,9,1,7,5,11,3,14,10,0,6,13),
    (15,1,8,14,6,11,3,4,9,7,2,13,12,0,5,10,3,13,4,7,15,2,8,14,12,0,1,10,6,9,11,5,0,14,7,11,10,4,13,1,5,8,12,6,9,3,2,15,13,8,10,1,3,15,4,2,11,6,7,12,0,5,14,9),
    (10,0,9,14,6,3,15,5,1,13,12,7,11,4,2,8,13,7,0,9,3,4,6,10,2,8,5,14,12,11,15,1,13,6,4,9,8,15,3,0,11,1,2,12,5,10,14,7,1,10,13,0,6,9,8,7,4,15,14,3,11,5,2,12),
    (7,13,14,3,0,6,9,10,1,2,8,5,11,12,4,15,13,8,11,5,6,15,0,3,4,7,2,12,1,10,14,9,10,6,9,0,12,11,7,13,15,1,3,14,5,2,8,4,3,15,0,6,10,1,13,8,9,4,5,11,12,7,2,14),
    (2,12,4,1,7,10,11,6,8,5,3,15,13,0,14,9,14,11,2,12,4,7,13,1,5,0,15,10,3,9,8,6,4,2,1,11,10,13,7,8,15,9,12,5,6,3,0,14,11,8,12,7,1,14,2,13,6,15,0,9,10,4,5,3),
    (12,1,10,15,9,2,6,8,0,13,3,4,14,7,5,11,10,15,4,2,7,12,9,5,6,1,13,14,0,11,3,8,9,14,15,5,2,8,12,3,7,0,4,10,1,13,11,6,4,3,2,12,9,5,15,10,11,14,1,7,6,0,8,13),
    (4,11,2,14,15,0,8,13,3,12,9,7,5,10,6,1,13,0,11,7,4,9,1,10,14,3,5,12,2,15,8,6,1,4,11,13,12,3,7,14,10,15,6,8,0,5,9,2,6,11,13,8,1,4,10,7,9,5,0,15,14,2,3,12),
    (13,2,8,4,6,15,11,1,10,9,3,14,5,0,12,7,1,15,13,8,10,3,7,4,12,5,6,11,0,14,9,2,7,11,4,1,9,12,14,2,0,6,10,13,15,3,5,8,2,1,14,7,4,10,8,13,15,12,9,0,3,5,6,11),
)

def _tianjin_permute(value, table, inbits):
    out = 0
    for pos in table:
        out = (out << 1) | ((value >> (inbits - pos)) & 1)
    return out

def _tianjin_des_block(block, key, decrypt):
    k = int.from_bytes(key, 'big')
    cd = _tianjin_permute(k, _tianjin_DES_PC1, 64)
    c, d = cd >> 28, cd & 0x0FFFFFFF
    subkeys = []
    for shift in _tianjin_DES_SHIFTS:
        c = ((c << shift) | (c >> (28 - shift))) & 0x0FFFFFFF
        d = ((d << shift) | (d >> (28 - shift))) & 0x0FFFFFFF
        subkeys.append(_tianjin_permute((c << 28) | d, _tianjin_DES_PC2, 56))
    if decrypt:
        subkeys.reverse()
    v = _tianjin_permute(int.from_bytes(block, 'big'), _tianjin_DES_IP, 64)
    left, right = v >> 32, v & 0xFFFFFFFF
    for sub in subkeys:
        e = _tianjin_permute(right, _tianjin_DES_E, 32) ^ sub
        s_out = 0
        for i in range(8):
            chunk = (e >> (42 - 6 * i)) & 0x3F
            row = ((chunk & 0x20) >> 4) | (chunk & 1)
            col = (chunk >> 1) & 0xF
            s_out = (s_out << 4) | _tianjin_DES_S[i][row * 16 + col]
        f = _tianjin_permute(s_out, _tianjin_DES_P, 32)
        left, right = right, left ^ f
    return _tianjin_permute((right << 32) | left, _tianjin_DES_FP, 64).to_bytes(8, 'big')

def _tianjin_3des(data, key24, decrypt):
    if decrypt:
        if not data or len(data) % 8:
            raise ValueError('len')
        out = b''.join(
            _tianjin_des_block(_tianjin_des_block(_tianjin_des_block(
                data[i:i + 8], key24[16:24], True), key24[8:16], False), key24[0:8], True)
            for i in range(0, len(data), 8))
        pad = out[-1]
        if pad < 1 or pad > 8 or out[-pad:] != bytes([pad]) * pad:
            raise ValueError('pad')
        return out[:-pad]
    pad = 8 - (len(data) % 8)
    data = data + bytes([pad]) * pad
    return b''.join(
        _tianjin_des_block(_tianjin_des_block(_tianjin_des_block(
            data[i:i + 8], key24[0:8], False), key24[8:16], True), key24[16:24], False)
        for i in range(0, len(data), 8))

def _tianjin_der_ints(data):
    # 递归收集 DER 里的 INTEGER（公钥 SPKI / PKCS#1 两种形态通用）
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
            elif tag == 0x03:  # BIT STRING：跳过未用位字节后继续解析内层
                pos[0] = start + 1
                walk(start + length)
            else:
                pos[0] = start + length

    walk(len(data))
    return ints

def _tianjin_rsa_encrypt(plain, pem):
    import base64 as _b64
    import os as _os
    body = ''.join(line.strip() for line in pem.splitlines() if line.strip() and '---' not in line)
    ints = _tianjin_der_ints(_b64.b64decode(body))
    if len(ints) < 2:
        raise ValueError('pk')
    n, e = ints[0], ints[1]
    k = (n.bit_length() + 7) // 8
    out = b''
    for off in range(0, len(plain), 64):
        chunk = plain[off:off + 64]
        ps_len = k - len(chunk) - 3
        if ps_len < 8:
            raise ValueError('pk size')
        ps = b''
        while len(ps) < ps_len:
            ps += bytes(b for b in _os.urandom(ps_len) if b)
        block = b'\x00\x02' + ps[:ps_len] + b'\x00' + chunk
        out += pow(int.from_bytes(block, 'big'), e, n).to_bytes(k, 'big')
    return out

def _tianjin_post(path, form, deadline):
    import json as _json
    import os as _os
    import time as _time
    import urllib.parse as _up
    import urllib.request as _ur
    device = _os.urandom(8).hex()
    headers = {
        'ak': _tianjin_AK, 'sk': _tianjin_SK, 'authorization': '', 'imei': device,
        'x-appcode': '1', 'x-appversion': '1.0', 'x-bindarea': '', 'x-bindcp': '',
        'x-bindid': '', 'x-deviceid': device, 'x-phoneno': '',
        'x-phonever': 'sdk_gphone_arm64', 'x-platform': 'Android', 'x-sysver': '11',
        'x-userid': '', 'User-Agent': _tianjin_UA,
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    data = _up.urlencode(form).encode() if form else None
    req = _ur.Request(_tianjin_API + path, data=data, headers=headers, method='POST')
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        payload = _json.loads(resp.read(262144).decode('utf-8', 'replace'))
    if int(payload.get('code') or 0) != 200:
        raise ValueError('api code')
    return payload

def _tianjinresolve(local_id):
    import base64 as _b64
    import os as _os
    import re as _re
    import time as _time
    try:
        param = None
        for row in _tianjinCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        now = _time.time()
        if _tianjin_pk_cache[1] and now - _tianjin_pk_cache[0] < 3600:
            pem = _tianjin_pk_cache[1]
        else:
            payload = _tianjin_post('/fdl/crypt/getWise4PK', None, deadline)
            pem = payload.get('data') or ''
            if 'BEGIN PUBLIC KEY' not in pem:
                return ('', {})
            _tianjin_pk_cache[0] = now
            _tianjin_pk_cache[1] = pem
        session = ''.join('0123456789abcdef'[b & 0x0F] for b in _os.urandom(8))
        plain = ('%s|%s|%s' % (_tianjin_BUNDLE, session, param)).encode()
        rsa_b64 = _b64.b64encode(_tianjin_rsa_encrypt(plain, pem))
        cipher_hex = _tianjin_3des(rsa_b64, _tianjin_3DES_KEY, False).hex()
        body = cipher_hex[4:] + cipher_hex[:4]
        payload = _tianjin_post('/fdl/crypt/getWise4Url', {'wise4ParaBody': body}, deadline)
        enc = ((payload.get('data') or {}).get('url') or '')
        if not _re.fullmatch(r'[0-9a-fA-F]+', enc) or len(enc) % 16:
            return ('', {})
        rotated = enc[-4:] + enc[:-4]
        inner_hex = _tianjin_3des(bytes.fromhex(rotated), _tianjin_3DES_KEY, True).decode()
        session_key = (session * 3).encode()
        url = _tianjin_3des(bytes.fromhex(inner_hex), session_key, True).decode().strip()
        if not _re.match(r'https?://live(?:\d{1,2}|-[a-z0-9]{1,16})?\.wisetv\.com\.cn/', url):
            return ('', {})
        if '.m3u8' not in url:
            return ('', {})
        # 网宿一路的会话绑定取清单的 UA 且不带 Referer，播放器须全程用同一 UA
        return (url, {'User-Agent': _tianjin_UA})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '天津卫视', 'tianjin:satellite'), ('天津', '天津新闻', 'tianjin:news'), ('天津', '天津文艺', 'tianjin:arts'), ('天津', '天津影视', 'tianjin:film'), ('天津', '天津都市', 'tianjin:city'), ('天津', '天津体育', 'tianjin:sports'), ('天津', '天津教育', 'tianjin:education')]
_DISPATCH = {'tianjin': _tianjinresolve}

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
