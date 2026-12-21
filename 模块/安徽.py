# -*- coding: utf-8 -*-
"""安徽模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_anhui_CHANNELS = [
    ('anhui-ahwssx', '安徽卫视', '安徽', ('121120', 'ahwssx', '安徽卫视')),
    ('anhui-jjshtv', '安徽经济生活', '安徽', ('7363', 'jjshtv', '经济生活')),
    ('anhui-ystv', '安徽影视', '安徽', ('7364', 'ystv', '影视频道')),
    ('anhui-ggtv', '安徽公共', '安徽', ('327303', 'ggtv', '公共频道')),
    ('anhui-nykjtv', '安徽农业科教', '安徽', ('10270', 'nykjtv', '农业科教')),
    ('anhui-zytytv', '安徽综艺体育', '安徽', ('10266', 'zytytv', '综艺体育')),
    ('anhui-gjtv', '安徽国际', '安徽', ('10157', 'gjtv', '国际频道')),
]

_anhui_CONFIG_API = 'https://console.ahsx.ahtv.cn/api/appapi/api/config-other-encrypt'

_anhui_CATALOG_API = 'https://console.ahsx.ahtv.cn/api/appapi/api/content/list/15'

_anhui_CDN_BASE = 'https://web.ahsx.ahtv.cn/facadestatic/appapi/'

_anhui_TENANT_ID = '771d57f88da621c541053ca5be56cd7a'

_anhui_SEED = 'fa7ecd4f54066ee282b8a3413553c77f'

_anhui_APP_MEDIA_HOSTS = ('seclive.ahsx.ahtv.cn', 'live.ahcartv.dev.geek-zoo.cn',
                          'dlbimve.ahsx.ahtv.cn')

_anhui_MEDIA_HOSTS = ('live.ahsx.ahtv.cn', 'lives.ahsx.ahtv.cn',
                      'nrtapush.ahsx.ahtv.cn') + _anhui_APP_MEDIA_HOSTS

_anhui_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_anhui_LAST_REFERER = 'https://aqlx.ahsx.IIIl.cn'

def _anhui_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()

_anhui_RCON = (1, 2, 4, 8, 16, 32, 64, 128, 27, 54)
_anhui_SBOX =(99 ,124 ,119 ,123 ,242 ,107 ,111 ,197 ,48 ,1 ,103 ,43 ,254 ,215 ,171 ,118 ,202 ,130 ,201 ,125 ,250 ,89 ,71 ,240 ,173 ,212 ,162 ,175 ,156 ,164 ,114 ,192 ,183 ,253 ,147 ,38 ,54 ,63 ,247 ,204 ,52 ,165 ,229 ,241 ,113 ,216 ,49 ,21 ,4 ,199 ,35 ,195 ,24 ,150 ,5 ,154 ,7 ,18 ,128 ,226 ,235 ,39 ,178 ,117 ,9 ,131 ,44 ,26 ,27 ,110 ,90 ,160 ,82 ,59 ,214 ,179 ,41 ,227 ,47 ,132 ,83 ,209 ,0 ,237 ,32 ,252 ,177 ,91 ,106 ,203 ,190 ,57 ,74 ,76 ,88 ,207 ,208 ,239 ,170 ,251 ,67 ,77 ,51 ,133 ,69 ,249 ,2 ,127 ,80 ,60 ,159 ,168 ,81 ,163 ,64 ,143 ,146 ,157 ,56 ,245 ,188 ,182 ,218 ,33 ,16 ,255 ,243 ,210 ,205 ,12 ,19 ,236 ,95 ,151 ,68 ,23 ,196 ,167 ,126 ,61 ,100 ,93 ,25 ,115 ,96 ,129 ,79 ,220 ,34 ,42 ,144 ,136 ,70 ,238 ,184 ,20 ,222 ,94 ,11 ,219 ,224 ,50 ,58 ,10 ,73 ,6 ,36 ,92 ,194 ,211 ,172 ,98 ,145 ,149 ,228 ,121 ,231 ,200 ,55 ,109 ,141 ,213 ,78 ,169 ,108 ,86 ,244 ,234 ,101 ,122 ,174 ,8 ,186 ,120 ,37 ,46 ,28 ,166 ,180 ,198 ,232 ,221 ,116 ,31 ,75 ,189 ,139 ,138 ,112 ,62 ,181 ,102 ,72 ,3 ,246 ,14 ,97 ,53 ,87 ,185 ,134 ,193 ,29 ,158 ,225 ,248 ,152 ,17 ,105 ,217 ,142 ,148 ,155 ,30 ,135 ,233 ,206 ,85 ,40 ,223 ,140 ,161 ,137 ,13 ,191 ,230 ,66 ,104 ,65 ,153 ,45 ,15 ,176 ,84 ,187 ,22 )
_anhui_INV_SBOX = tuple(sorted(range(256), key=lambda i: _anhui_SBOX[i]))

def _anhui_gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1b if a & 0x80 else 0)) & 0xff
        b >>= 1
    return r

def _anhui_aes128_cbc_decrypt(data, key, iv):
    # 纯标准库 AES-128-CBC 解密（仅解密方向）
    w = list(key)
    for i in range(4, 44):
        t = w[(i - 1) * 4:i * 4]
        if i % 4 == 0:
            t = [_anhui_SBOX[t[1]] ^ _anhui_RCON[i // 4 - 1],
                 _anhui_SBOX[t[2]], _anhui_SBOX[t[3]], _anhui_SBOX[t[0]]]
        for j in range(4):
            w.append(w[(i - 4) * 4 + j] ^ t[j])
    out = bytearray()
    prev = list(iv)
    for off in range(0, len(data), 16):
        block = list(data[off:off + 16])
        if len(block) < 16:
            raise ValueError('bad block')
        s = [block[i] ^ w[160 + i] for i in range(16)]
        for rnd in range(9, 0, -1):
            s = [_anhui_INV_SBOX[x] for x in s]                     # InvSubBytes
            s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]            # InvShiftRows
                 for i in range(16)]
            s = [s[i] ^ w[rnd * 16 + i] for i in range(16)]         # AddRoundKey
            t = [0] * 16                                            # InvMixColumns
            for c in range(4):
                a = s[c * 4:c * 4 + 4]
                t[c * 4 + 0] = (_anhui_gmul(a[0], 14) ^ _anhui_gmul(a[1], 11)
                                ^ _anhui_gmul(a[2], 13) ^ _anhui_gmul(a[3], 9))
                t[c * 4 + 1] = (_anhui_gmul(a[0], 9) ^ _anhui_gmul(a[1], 14)
                                ^ _anhui_gmul(a[2], 11) ^ _anhui_gmul(a[3], 13))
                t[c * 4 + 2] = (_anhui_gmul(a[0], 13) ^ _anhui_gmul(a[1], 9)
                                ^ _anhui_gmul(a[2], 14) ^ _anhui_gmul(a[3], 11))
                t[c * 4 + 3] = (_anhui_gmul(a[0], 11) ^ _anhui_gmul(a[1], 13)
                                ^ _anhui_gmul(a[2], 9) ^ _anhui_gmul(a[3], 14))
            s = t
        s = [_anhui_INV_SBOX[x] for x in s]
        s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
        s = [s[i] ^ w[i] for i in range(16)]
        out.extend(s[i] ^ prev[i] for i in range(16))
        prev = block
    pad = out[-1]
    if pad < 1 or pad > 16:
        raise ValueError('bad pad')
    return bytes(out[:-pad])

def _anhui_decrypt_value(value):
    key = _anhui_md5(_anhui_TENANT_ID)[8:24].encode('utf-8')
    iv = _anhui_md5(_anhui_SEED)[8:24].encode('utf-8')
    return _anhui_aes128_cbc_decrypt(base64.b64decode(value), key, iv).decode('utf-8')

def _anhui_cdn_url(url):
    u = urllib.parse.urlparse(url)
    qs = urllib.parse.parse_qsl(u.query)
    transient = ('t', 'sign-timestamp', 'sign-guid', 'sign-re')
    params = ''.join('%s=%s;' % (k, dict(qs)[k])
                     for k in sorted(set(k for k, _ in qs)) if k not in transient)
    path = u.path[len('/api/appapi/'):]
    return _anhui_CDN_BASE + path + '/' + _anhui_md5(params) + '.json'

_anhui_cdn_first = False

def _anhui_get(url):
    # 主接口失败试官方 CDN 备用（CDN 再失败重试一次），主接口被拒后
    # 记住 CDN 优先；identity 防 gzip 体截断
    global _anhui_cdn_first
    last = None
    cdn = _anhui_cdn_url(url)
    targets = (cdn, cdn, url) if _anhui_cdn_first else (url, cdn, cdn)
    for target in targets:
        try:
            req = urllib.request.Request(target, headers={
                'User-Agent': _anhui_UA, 'Accept': 'application/json',
                'Accept-Encoding': 'identity'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                text = resp.read(2 * 1024 * 1024).decode('utf-8', 'replace')
            if target == cdn:
                _anhui_cdn_first = True
            return text
        except Exception as e:
            last = e
    raise last

def _anhui_obj(value):
    if isinstance(value, dict):
        return value
    return json.loads(value)

def _anhui_resolve(local_id):
    try:
        row = None
        for c in _anhui_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        article_id, live_id0, raw_name = row[3]
        q = urllib.parse.urlencode({
            'client': 'android', 'tenantid': _anhui_TENANT_ID,
            'cms_app_id': '1', 'app_id': '1', 'api_version': '4.0.3'})
        # 配置接口与电视栏目并行拉取
        cat_q = q + '&no_content=1&page=1&perPage=50'
        _anhui_texts = {}
        def _anhui_fetch(key, url):
            try:
                _anhui_texts[key] = _anhui_get(url)
            except Exception as e:
                _anhui_texts[key] = e
        _anhui_threads = [
            threading.Thread(target=_anhui_fetch, args=('cfg', _anhui_CONFIG_API + '?' + q), daemon=True),
            threading.Thread(target=_anhui_fetch, args=('cat', _anhui_CATALOG_API + '?' + cat_q), daemon=True),
        ]
        for t in _anhui_threads:
            t.start()
        for t in _anhui_threads:
            t.join(17)
        if isinstance(_anhui_texts.get('cfg'), Exception):
            raise _anhui_texts['cfg']
        if isinstance(_anhui_texts.get('cat'), Exception):
            raise _anhui_texts['cat']
        # 1) 配置接口解出签名密钥与媒体 Referer
        payload = json.loads(_anhui_texts['cfg'])
        data = payload.get('data') if payload.get('state') is True else None
        if not isinstance(data, dict):
            return ('', {})
        encrypted = int(data.get('is_encrypt') or 0) == 1
        key_cfg = _anhui_obj(_anhui_decrypt_value(data['key']) if encrypted else data['key'])
        auth_key = (_anhui_decrypt_value(key_cfg['tx_auth_key'])
                    if encrypted else key_cfg['tx_auth_key'])
        if not isinstance(auth_key, str) or not (16 <= len(auth_key) <= 128):
            return ('', {})
        referer = key_cfg.get('referer') or ''
        if encrypted and referer and not referer.startswith('http'):
            try:
                referer = _anhui_decrypt_value(referer)
            except Exception:
                referer = ''
        if not (isinstance(referer, str) and referer.startswith('http')):
            referer = _anhui_LAST_REFERER
        # 2) 电视栏目组件读当前 liveDomain / liveId
        payload = json.loads(_anhui_texts['cat'])
        components = (payload.get('data') or {}).get('components') \
            if payload.get('state') is True else None
        if not isinstance(components, list):
            return ('', {})
        records = []
        for comp in components:
            if int(comp.get('widget') or 0) != 132:
                continue
            element = comp.get('element')
            if isinstance(element, list):
                records.extend(element)
        matches = [r for r in records if str(r.get('id')) == article_id]

        def rec_live_id(r):
            try:
                return str(_anhui_obj(_anhui_obj(r.get('AppCustomParams'))
                                       .get('movie')).get('liveId') or '')
            except Exception:
                return ''
        if not matches:
            matches = [r for r in records
                       if r.get('title') == raw_name and rec_live_id(r) == live_id0]
        if len(matches) != 1:
            return ('', {})
        meta = matches[0]
        if meta.get('title') != raw_name:
            return ('', {})
        if 'status' in meta and int(meta.get('status') or 0) != 30:
            return ('', {})
        if meta.get('PayType') not in (0, '0'):
            return ('', {})
        movie = _anhui_obj(_anhui_obj(meta.get('AppCustomParams')).get('movie'))
        live_id = str(movie.get('liveId') or '')
        live_domain = str(movie.get('liveDomain') or '')
        if str(movie.get('txFlag')) != '1' or not re.match(r'^[a-z\d_-]{1,96}$', live_id):
            return ('', {})
        host = urllib.parse.urlparse(live_domain).hostname or ''
        if host not in _anhui_MEDIA_HOSTS and not re.match(
                r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ahsx\.ahtv\.cn$', host):
            return ('', {})
        # 3) 腾讯云直播签名，有效期 2 小时
        tx_time = format(int(time.time()) + 2 * 3600, 'x')
        tx_secret = _anhui_md5(auth_key + live_id + tx_time)
        url = '%s/%s.m3u8?txSecret=%s&txTime=%s' % (
            live_domain, live_id, tx_secret, tx_time)
        if host in _anhui_APP_MEDIA_HOSTS or host.endswith('.ahsx.ahtv.cn'):
            headers = {'User-Agent': 'Lavf/58.12.100', 'Referer': referer}
        else:
            headers = {'User-Agent': _anhui_UA}
        return (url, headers)
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '安徽卫视', 'anhui:anhui-ahwssx'), ('安徽', '安徽经济生活', 'anhui:anhui-jjshtv'), ('安徽', '安徽影视', 'anhui:anhui-ystv'), ('安徽', '安徽公共', 'anhui:anhui-ggtv'), ('安徽', '安徽农业科教', 'anhui:anhui-nykjtv'), ('安徽', '安徽综艺体育', 'anhui:anhui-zytytv'), ('安徽', '安徽国际', 'anhui:anhui-gjtv')]
_DISPATCH = {'anhui': _anhui_resolve}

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
