# -*- coding: utf-8 -*-
"""山东模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_iqilu_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_iqilu_CHANNELS = [
    ('sdtv', '山东卫视', '山东', ('sdtv', '山东卫视')),
    ('qlpd', '齐鲁频道', '山东', ('qlpd', '齐鲁频道')),
    ('ggpd', '山东新闻', '山东', ('ggpd', '新闻频道')),
    ('typd', '山东体育休闲', '山东', ('typd', '体育休闲频道')),
    ('shpd', '山东生活', '山东', ('shpd', '生活频道')),
    ('zypd', '山东综艺', '山东', ('zypd', '综艺频道')),
    ('nkpd', '山东农科', '山东', ('nkpd', '农科频道')),
    ('yspd', '山东文旅', '山东', ('yspd', '文旅频道')),
    ('sepd', '山东少儿', '山东', ('sepd', '少儿频道')),
]

_iqilu_cache = {}

_iqilu_SBOX =(99 ,124 ,119 ,123 ,242 ,107 ,111 ,197 ,48 ,1 ,103 ,43 ,254 ,215 ,171 ,118 ,202 ,130 ,201 ,125 ,250 ,89 ,71 ,240 ,173 ,212 ,162 ,175 ,156 ,164 ,114 ,192 ,183 ,253 ,147 ,38 ,54 ,63 ,247 ,204 ,52 ,165 ,229 ,241 ,113 ,216 ,49 ,21 ,4 ,199 ,35 ,195 ,24 ,150 ,5 ,154 ,7 ,18 ,128 ,226 ,235 ,39 ,178 ,117 ,9 ,131 ,44 ,26 ,27 ,110 ,90 ,160 ,82 ,59 ,214 ,179 ,41 ,227 ,47 ,132 ,83 ,209 ,0 ,237 ,32 ,252 ,177 ,91 ,106 ,203 ,190 ,57 ,74 ,76 ,88 ,207 ,208 ,239 ,170 ,251 ,67 ,77 ,51 ,133 ,69 ,249 ,2 ,127 ,80 ,60 ,159 ,168 ,81 ,163 ,64 ,143 ,146 ,157 ,56 ,245 ,188 ,182 ,218 ,33 ,16 ,255 ,243 ,210 ,205 ,12 ,19 ,236 ,95 ,151 ,68 ,23 ,196 ,167 ,126 ,61 ,100 ,93 ,25 ,115 ,96 ,129 ,79 ,220 ,34 ,42 ,144 ,136 ,70 ,238 ,184 ,20 ,222 ,94 ,11 ,219 ,224 ,50 ,58 ,10 ,73 ,6 ,36 ,92 ,194 ,211 ,172 ,98 ,145 ,149 ,228 ,121 ,231 ,200 ,55 ,109 ,141 ,213 ,78 ,169 ,108 ,86 ,244 ,234 ,101 ,122 ,174 ,8 ,186 ,120 ,37 ,46 ,28 ,166 ,180 ,198 ,232 ,221 ,116 ,31 ,75 ,189 ,139 ,138 ,112 ,62 ,181 ,102 ,72 ,3 ,246 ,14 ,97 ,53 ,87 ,185 ,134 ,193 ,29 ,158 ,225 ,248 ,152 ,17 ,105 ,217 ,142 ,148 ,155 ,30 ,135 ,233 ,206 ,85 ,40 ,223 ,140 ,161 ,137 ,13 ,191 ,230 ,66 ,104 ,65 ,153 ,45 ,15 ,176 ,84 ,187 ,22 )
_iqilu_INV_SBOX = tuple(sorted(range(256), key=lambda i: _iqilu_SBOX[i]))
_iqilu_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]

def _iqilu_expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_iqilu_SBOX[t[1]] ^ _iqilu_RCON[i // 4 - 1],
                 _iqilu_SBOX[t[2]], _iqilu_SBOX[t[3]], _iqilu_SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w

def _iqilu_xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF

def _iqilu_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _iqilu_xtime(a)
        b >>= 1
    return r

def _iqilu_aes_block(block, w, decrypt=False):
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]

    def add_rk(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    def sub(inv=False):
        box = _iqilu_INV_SBOX if inv else _iqilu_SBOX
        for r in range(4):
            for c in range(4):
                s[r][c] = box[s[r][c]]

    def shift(inv=False):
        for r in range(1, 4):
            row = [s[r][c] for c in range(4)]
            k = (4 - r) if inv else r
            for c in range(4):
                s[r][c] = row[(c + k) % 4]

    def mix(inv=False):
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            if inv:
                s[0][c] = _iqilu_mul(a[0], 14) ^ _iqilu_mul(a[1], 11) ^ _iqilu_mul(a[2], 13) ^ _iqilu_mul(a[3], 9)
                s[1][c] = _iqilu_mul(a[0], 9) ^ _iqilu_mul(a[1], 14) ^ _iqilu_mul(a[2], 11) ^ _iqilu_mul(a[3], 13)
                s[2][c] = _iqilu_mul(a[0], 13) ^ _iqilu_mul(a[1], 9) ^ _iqilu_mul(a[2], 14) ^ _iqilu_mul(a[3], 11)
                s[3][c] = _iqilu_mul(a[0], 11) ^ _iqilu_mul(a[1], 13) ^ _iqilu_mul(a[2], 9) ^ _iqilu_mul(a[3], 14)
            else:
                s[0][c] = _iqilu_mul(a[0], 2) ^ _iqilu_mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _iqilu_mul(a[1], 2) ^ _iqilu_mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _iqilu_mul(a[2], 2) ^ _iqilu_mul(a[3], 3)
                s[3][c] = _iqilu_mul(a[0], 3) ^ a[1] ^ a[2] ^ _iqilu_mul(a[3], 2)

    if not decrypt:
        add_rk(0)
        for rnd in range(1, 10):
            sub(); shift(); mix(); add_rk(rnd)
        sub(); shift(); add_rk(10)
    else:
        add_rk(10)
        for rnd in range(9, 0, -1):
            sub(True); shift(True); add_rk(rnd); mix(True)
        sub(True); shift(True); add_rk(0)
    return bytes(s[r][c] for c in range(4) for r in range(4))

def _iqilu_aes_cbc(data, key, decrypt=False):
    # IV 为 16 个 ASCII '0'，PKCS7 填充
    w = _iqilu_expand_key(key)
    iv = b'0' * 16
    out = b''
    if not decrypt:
        pad = 16 - len(data) % 16
        data = data + bytes([pad]) * pad
        prev = iv
        for i in range(0, len(data), 16):
            blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
            prev = _iqilu_aes_block(blk, w)
            out += prev
        return out
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _iqilu_aes_block(blk, w, decrypt=True)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
    return out

def _iqilu_http(url, headers, timeout, data=None):
    req = _iqilu_urlreq.Request(url, data=data, headers=headers)
    with _iqilu_urlreq.urlopen(req, timeout=max(0.5, timeout)) as resp:
        return resp.read(1048576).decode('utf-8', 'replace')

def _iqilu_capture(html, name):
    m = _iqilu_re.search(r'\bvar\s+' + name + r"\s*=\s*[\"']([^\"']+)[\"']", html or '')
    return m.group(1).strip() if m else ''

def _iqilu_channel_info(slug, page_name, deadline):
    hit = _iqilu_cache.get(slug)
    if hit and hit[0] > _iqilu_time.time():
        return hit[1]
    page = 'https://v.iqilu.com/live/%s/' % slug
    html = _iqilu_http(page, {'User-Agent': _iqilu_UA,
                              'Accept': 'text/html,application/xhtml+xml'},
                       deadline - _iqilu_time.time())
    cid = _iqilu_capture(html, '_pdCid')
    endpoint = _iqilu_capture(html, 'dF') + _iqilu_capture(html, 'aF')
    sign_secret = _iqilu_capture(html, 'mxpx')
    aes_key = _iqilu_capture(html, 'aly')
    if not _iqilu_re.match(r'^\d{1,8}$', cid):
        return None
    if _iqilu_capture(html, '_pdName') != page_name:
        return None
    if endpoint != 'https://feiying.litenews.cn/api/v1/auth/exchange':
        return None
    if len(sign_secret.encode()) != 16 or len(aes_key.encode()) != 16:
        # 页面不再写死密钥时向官网密钥接口现取
        text = _iqilu_http('https://feiying.litenews.cn/api/v1/auth/pulse',
                           {'User-Agent': _iqilu_UA, 'Origin': 'https://v.iqilu.com',
                            'Referer': 'https://v.iqilu.com/', 'Accept': '*/*'},
                           deadline - _iqilu_time.time())
        payload = _iqilu_json.loads(text)
        data = payload.get('data') or {}
        aes_key = str(data.get('a') or '')
        sign_secret = str(data.get('b') or '')
        if int(payload.get('code') or 0) != 1:
            return None
        if len(sign_secret.encode()) != 16 or len(aes_key.encode()) != 16:
            return None
    info = (cid, endpoint, sign_secret, aes_key)
    _iqilu_cache[slug] = (_iqilu_time.time() + 3600, info)
    return info

def _iqilu_resolve(local_id):
    try:
        row = None
        for item in _iqilu_CHANNELS:
            if item[0] == local_id:
                row = item
                break
        if row is None:
            return ('', {})
        slug, page_name = row[3]
        deadline = _iqilu_time.time() + 8
        info = _iqilu_channel_info(slug, page_name, deadline)
        if not info:
            return ('', {})
        cid, endpoint, sign_secret, aes_key = info
        ts = str(int(_iqilu_time.time() * 1000))
        sign = _iqilu_hashlib.md5((cid + ts + sign_secret).encode()).hexdigest()
        body_plain = _iqilu_json.dumps({'channelMark': cid}).encode()
        body = _iqilu_base64.b64encode(
            _iqilu_aes_cbc(body_plain, aes_key.encode())).decode()
        page = 'https://v.iqilu.com/live/%s/' % slug
        text = _iqilu_http('%s?t=%s&s=%s' % (endpoint, ts, sign),
                           {'Content-Type': 'text/plain', 'User-Agent': _iqilu_UA,
                            'Origin': 'https://v.iqilu.com', 'Referer': page,
                            'Accept': '*/*'},
                           deadline - _iqilu_time.time(),
                           data=body.encode())
        plain = _iqilu_aes_cbc(_iqilu_base64.b64decode(text.strip()),
                               aes_key.encode(), decrypt=True)
        payload = _iqilu_json.loads(plain.decode('utf-8'))
        url = str(payload.get('data') or '').strip()
        if int(payload.get('code') or 0) != 1:
            _iqilu_cache.pop(slug, None)
            return ('', {})
        if not _iqilu_re.match(r'^https://([a-z0-9-]+\.)*iqilu\.com/\S+\.m3u8(\?\S*)?$', url):
            return ('', {})
        return (url, {'User-Agent': _iqilu_UA, 'Referer': page})
    except Exception:
        return ('', {})

_qingdao_CHANNELS = []

def _qingdao_resolve(local_id):
    return ('', {})

_qtv_UA = ('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')

_qtv_CHANNELS = [
    ('014282221', '五四广场', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/28/014282221.shtml',
      'https://video10.qtv.com.cn/aqdwsgc2022/manifest.m3u8')),
    ('014282223', '奥帆中心', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/28/014282223.shtml',
      'https://video10.qtv.com.cn/aqdafzx2022/manifest.m3u8')),
    ('014283886', '快速路大润发方向', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283886.shtml',
      'https://video10.qtv.com.cn/sxt1/manifest.m3u8')),
    ('014283895', '胶宁高架福州路口', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283895.shtml',
      'https://video10.qtv.com.cn/sxt3/manifest.m3u8')),
    ('014283894', '胶宁高架银川西路口', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283894.shtml',
      'https://video10.qtv.com.cn/sxt2/manifest.m3u8')),
]

def _qtv_resolve(local_id):
    row = None
    for item in _qtv_CHANNELS:
        if item[0] == local_id:
            row = item
            break
    if row is None:
        return ('', {})
    page_url, fallback_url = row[3]
    try:
        req = _qtv_urlreq.Request(page_url, headers={
            'Accept': 'text/html,*/*',
            'Referer': 'https://www.qtv.com.cn/live/citylive/',
            'User-Agent': _qtv_UA})
        with _qtv_urlreq.urlopen(req, timeout=8) as resp:
            html = resp.read(1048576).decode('utf-8', 'replace')
        m = _qtv_re.search(r"\bvideoUrl\s*:\s*[\"']([^\"']+)[\"']", html, _qtv_re.I)
        url = (m.group(1).strip() if m else '')
        url = _qtv_re.sub(r'^http:', 'https:', url, flags=_qtv_re.I)
        if _qtv_re.match(r'^https://video10\.qtv\.com\.cn/[A-Za-z0-9_-]+/manifest\.m3u8$', url):
            return (url, {'User-Agent': _qtv_UA})
    except Exception:
        pass
    # 页面本轮取不到时用已核验的固定地址
    return (fallback_url, {'User-Agent': _qtv_UA})

_shandongcounties_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                        '(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36')

_shandongcounties_cache = {}

_shandongcounties_CHANNELS = [
    ('171-2', '长清综合', '山东', (171, 2)),
    ('171-20', '长清生活', '山东', (171, 20)),
    ('303-1', '济铁频道', '山东', (303, 1)),
    ('85-1', '济阳综合', '山东', (85, 1)),
    ('85-2', '济阳影视', '山东', (85, 2)),
    ('261-1', '历城新闻综合', '山东', (261, 1)),
    ('257-1', '平阴综合', '山东', (257, 1)),
    ('97-1', '商河综合', '山东', (97, 1)),
    ('97-2', '商河影视', '山东', (97, 2)),
    ('195-1', '章丘综合', '山东', (195, 1)),
    ('195-2', '章丘二套', '山东', (195, 2)),
    ('403-5', '城阳电视台', '山东', (403, 5)),
    ('227-1', '黄岛综合', '山东', (227, 1)),
    ('227-3', '黄岛生活', '山东', (227, 3)),
    ('221-2', '即墨综合', '山东', (221, 2)),
    ('221-3', '即墨生活服务', '山东', (221, 3)),
    ('305-1', '胶州综合', '山东', (305, 1)),
    ('305-3', '胶州生活', '山东', (305, 3)),
    ('173-1', '李沧频道', '山东', (173, 1)),
    ('295-1', '崂山频道', '山东', (295, 1)),
    ('253-1', '莱西综合', '山东', (253, 1)),
    ('253-3', '莱西生活', '山东', (253, 3)),
    ('45-4', '平度综合', '山东', (45, 4)),
    ('45-5', '平度生活服务', '山东', (45, 5)),
    ('101-1', '张店一套', '山东', (101, 1)),
    ('101-6', '张店二套', '山东', (101, 6)),
    ('75-1', '淄川新闻', '山东', (75, 1)),
    ('75-2', '淄川生活', '山东', (75, 2)),
    ('17-8', '博山新闻', '山东', (17, 8)),
    ('17-9', '博山图文', '山东', (17, 9)),
    ('151-6', '临淄新闻综合', '山东', (151, 6)),
    ('151-7', '临淄生活服务', '山东', (151, 7)),
    ('259-1', '周村新闻', '山东', (259, 1)),
    ('259-3', '周村生活', '山东', (259, 3)),
    ('23-15', '桓台一套', '山东', (23, 15)),
    ('23-16', '桓台二套', '山东', (23, 16)),
    ('61-1', '高青一套', '山东', (61, 1)),
    ('61-2', '高青二套', '山东', (61, 2)),
    ('203-6', '沂源综合', '山东', (203, 6)),
    ('203-7', '沂源生活', '山东', (203, 7)),
    ('401-1', '淄博高新', '山东', (401, 1)),
    ('233-1', '枣庄市中', '山东', (233, 1)),
    ('37-8', '薛城新闻综合', '山东', (37, 8)),
    ('209-1', '峄城综合', '山东', (209, 1)),
    ('185-2', '台儿庄新闻综合', '山东', (185, 2)),
    ('243-1', '山亭综合', '山东', (243, 1)),
    ('103-2', '滕州新闻综合', '山东', (103, 2)),
    ('537-1', '东营新闻综合', '山东', (537, 1)),
    ('537-3', '东营公共', '山东', (537, 3)),
    ('537-7', '东营科教', '山东', (537, 7)),
    ('163-5', '东营区新闻综合', '山东', (163, 5)),
    ('163-7', '东营区科教影视', '山东', (163, 7)),
    ('269-3', '垦利新闻综合', '山东', (269, 3)),
    ('153-1', '利津综合', '山东', (153, 1)),
    ('153-3', '利津文化生活', '山东', (153, 3)),
    ('237-1', '广饶新闻综合', '山东', (237, 1)),
    ('237-5', '广饶科教文艺', '山东', (237, 5)),
    ('281-1', '牟平综合', '山东', (281, 1)),
    ('245-4', '莱山综合', '山东', (245, 4)),
    ('245-6', '莱山影视', '山东', (245, 6)),
    ('189-4', '福山综合', '山东', (189, 4)),
    ('189-5', '福山生活', '山东', (189, 5)),
    ('109-1', '蓬莱综合', '山东', (109, 1)),
    ('109-2', '蓬莱综艺', '山东', (109, 2)),
    ('175-1', '长岛电视台', '山东', (175, 1)),
    ('57-1', '龙口综合', '山东', (57, 1)),
    ('57-2', '龙口生活', '山东', (57, 2)),
    ('241-4', '莱阳新闻综合', '山东', (241, 4)),
    ('241-7', '莱阳民生综艺', '山东', (241, 7)),
    ('239-1', '莱州综合', '山东', (239, 1)),
    ('55-2', '招远综合', '山东', (55, 2)),
    ('55-4', '招远综艺', '山东', (55, 4)),
    ('165-12', '栖霞综合', '山东', (165, 12)),
    ('165-14', '栖霞苹果', '山东', (165, 14)),
    ('255-1', '海阳综合', '山东', (255, 1)),
    ('635-1', '潍坊新闻综合', '山东', (635, 1)),
    ('635-5', '潍坊经济生活', '山东', (635, 5)),
    ('635-7', '潍坊影视综艺', '山东', (635, 7)),
    ('635-9', '潍坊科教文旅', '山东', (635, 9)),
    ('15-3', '潍城电视台', '山东', (15, 3)),
    ('133-1', '寒亭新闻', '山东', (133, 1)),
    ('285-1', '坊子新闻综合', '山东', (285, 1)),
    ('127-17', '奎文电视台', '山东', (127, 17)),
    ('421-14', '潍坊高新区', '山东', (421, 14)),
    ('199-1', '潍坊滨海新闻综合', '山东', (199, 1)),
    ('125-2', '青州综合', '山东', (125, 2)),
    ('125-3', '青州文化旅游', '山东', (125, 3)),
    ('115-23', '诸城新闻综合', '山东', (115, 23)),
    ('115-25', '诸城生活娱乐', '山东', (115, 25)),
    ('279-1', '寿光综合', '山东', (279, 1)),
    ('279-3', '寿光蔬菜', '山东', (279, 3)),
    ('137-3', '安丘新闻综合', '山东', (137, 3)),
    ('137-4', '安丘民生', '山东', (137, 4)),
    ('71-24', '高密新闻综合', '山东', (71, 24)),
    ('71-38', '高密党建农科', '山东', (71, 38)),
    ('47-1', '昌邑新闻综合', '山东', (47, 1)),
    ('47-2', '昌邑经济生活', '山东', (47, 2)),
    ('205-39', '临朐新闻', '山东', (205, 39)),
    ('1-3', '昌乐电视台', '山东', (1, 3)),
    ('73-8', '任城新闻综合', '山东', (73, 8)),
    ('73-9', '任城影视娱乐', '山东', (73, 9)),
    ('231-1', '兖州综合', '山东', (231, 1)),
    ('231-3', '兖州生活', '山东', (231, 3)),
    ('13-1', '曲阜综合', '山东', (13, 1)),
    ('181-1', '邹城综合', '山东', (181, 1)),
    ('181-4', '邹城文化生活', '山东', (181, 4)),
    ('53-4', '微山综合', '山东', (53, 4)),
    ('53-5', '微山二套', '山东', (53, 5)),
    ('63-5', '鱼台综合', '山东', (63, 5)),
    ('63-15', '鱼台生活', '山东', (63, 15)),
    ('129-2', '金乡综合', '山东', (129, 2)),
    ('129-4', '金乡生活', '山东', (129, 4)),
    ('273-1', '嘉祥新闻综合', '山东', (273, 1)),
    ('273-3', '嘉祥生活', '山东', (273, 3)),
    ('301-1', '汶上综合', '山东', (301, 1)),
    ('117-5', '泗水综合', '山东', (117, 5)),
    ('117-6', '泗水生活', '山东', (117, 6)),
    ('89-1', '梁山综合', '山东', (89, 1)),
    ('263-1', '泰山频道', '山东', (263, 1)),
    ('293-1', '岱岳电视台', '山东', (293, 1)),
    ('59-2', '新泰综合', '山东', (59, 2)),
    ('59-3', '新泰乡村', '山东', (59, 3)),
    ('51-18', '肥城综合', '山东', (51, 18)),
    ('51-6', '肥城生活', '山东', (51, 6)),
    ('123-1', '宁阳综合', '山东', (123, 1)),
    ('123-7', '宁阳二套', '山东', (123, 7)),
    ('187-9', '东平综合', '山东', (187, 9)),
    ('187-11', '东平民生', '山东', (187, 11)),
    ('157-1', '威海新闻综合', '山东', (157, 1)),
    ('157-3', '威海都市生活', '山东', (157, 3)),
    ('157-12', '威海海洋', '山东', (157, 12)),
    ('213-5', '环翠综合', '山东', (213, 5)),
    ('91-7', '文登一台', '山东', (91, 7)),
    ('91-8', '文登二台', '山东', (91, 8)),
    ('77-10', '荣成综合', '山东', (77, 10)),
    ('77-11', '荣成生活', '山东', (77, 11)),
    ('143-8', '乳山综合', '山东', (143, 8)),
    ('143-9', '乳山生活', '山东', (143, 9)),
    ('289-1', '岚山电视台', '山东', (289, 1)),
    ('159-23', '莒县综合', '山东', (159, 23)),
    ('159-27', '莒县生活', '山东', (159, 27)),
    ('299-10', '五莲综合', '山东', (299, 10)),
    ('299-12', '五莲文化旅游', '山东', (299, 12)),
    ('201-1', '兰山电视台', '山东', (201, 1)),
    ('147-1', '罗庄综合', '山东', (147, 1)),
    ('147-17', '罗庄影视', '山东', (147, 17)),
    ('191-1', '河东综合', '山东', (191, 1)),
    ('191-2', '河东影视', '山东', (191, 2)),
    ('145-1', '沂水综合', '山东', (145, 1)),
    ('145-2', '沂水生活', '山东', (145, 2)),
    ('113-131', '兰陵综合', '山东', (113, 131)),
    ('113-133', '兰陵公共', '山东', (113, 133)),
    ('83-1', '郯城一套', '山东', (83, 1)),
    ('83-2', '郯城二套', '山东', (83, 2)),
    ('177-6', '沂南综合', '山东', (177, 6)),
    ('177-7', '沂南红色影视', '山东', (177, 7)),
    ('345-4', '平邑综合', '山东', (345, 4)),
    ('345-14', '平邑生活', '山东', (345, 14)),
    ('41-119', '费县综合', '山东', (41, 119)),
    ('41-117', '费县生活', '山东', (41, 117)),
    ('161-13', '蒙阴综合', '山东', (161, 13)),
    ('161-15', '蒙阴二套', '山东', (161, 15)),
    ('105-4', '莒南综合', '山东', (105, 4)),
    ('105-5', '莒南影视', '山东', (105, 5)),
    ('167-3', '临沭一套', '山东', (167, 3)),
    ('167-4', '临沭二套', '山东', (167, 4)),
    ('179-1', '德州新闻综合', '山东', (179, 1)),
    ('179-2', '德州经济生活', '山东', (179, 2)),
    ('215-6', '陵城综合', '山东', (215, 6)),
    ('267-1', '乐陵新闻综合', '山东', (267, 1)),
    ('267-5', '乐陵城市生活', '山东', (267, 5)),
    ('49-3', '临邑一套', '山东', (49, 3)),
    ('193-1', '宁津综合', '山东', (193, 1)),
    ('19-2', '平原综合', '山东', (19, 2)),
    ('251-8', '齐河综合', '山东', (251, 8)),
    ('5-9', '庆云综合', '山东', (5, 9)),
    ('5-7', '庆云生活', '山东', (5, 7)),
    ('33-4', '武城综合', '山东', (33, 4)),
    ('33-6', '武城综艺影视', '山东', (33, 6)),
    ('223-1', '夏津综合', '山东', (223, 1)),
    ('223-2', '夏津公共', '山东', (223, 2)),
    ('235-1', '禹城综合', '山东', (235, 1)),
    ('235-3', '禹城综艺', '山东', (235, 3)),
    ('265-1', '东昌综合', '山东', (265, 1)),
    ('31-6', '茌平综合', '山东', (31, 6)),
    ('31-8', '茌平生活', '山东', (31, 8)),
    ('65-2', '临清综合', '山东', (65, 2)),
    ('65-5', '临清经济信息', '山东', (65, 5)),
    ('183-1', '莘县综合', '山东', (183, 1)),
    ('183-5', '莘县二台', '山东', (183, 5)),
    ('81-1', '阳谷综合', '山东', (81, 1)),
    ('81-10', '阳谷影视', '山东', (81, 10)),
    ('95-22', '东阿新闻综合', '山东', (95, 22)),
    ('95-29', '东阿综合信息', '山东', (95, 29)),
    ('79-1', '冠县综合', '山东', (79, 1)),
    ('43-1', '高唐综合', '山东', (43, 1)),
    ('43-5', '高唐综艺', '山东', (43, 5)),
    ('249-35', '滨城电视台', '山东', (249, 35)),
    ('11-15', '邹平综合', '山东', (11, 15)),
    ('11-16', '邹平民生', '山东', (11, 16)),
    ('211-2', '惠民综合', '山东', (211, 2)),
    ('211-3', '惠民公共文化', '山东', (211, 3)),
    ('217-1', '阳信新闻', '山东', (217, 1)),
    ('169-1', '无棣综合', '山东', (169, 1)),
    ('169-21', '无棣综艺', '山东', (169, 21)),
    ('277-1', '沾化综合', '山东', (277, 1)),
    ('277-9', '沾化综艺', '山东', (277, 9)),
    ('207-3', '博兴综合', '山东', (207, 3)),
    ('207-4', '博兴生活', '山东', (207, 4)),
    ('219-6', '牡丹区新闻综合', '山东', (219, 6)),
    ('219-17', '牡丹区综艺', '山东', (219, 17)),
    ('27-7', '定陶综合', '山东', (27, 7)),
    ('27-8', '定陶综艺', '山东', (27, 8)),
    ('87-2', '曹县综合', '山东', (87, 2)),
    ('155-2', '单县新闻综合', '山东', (155, 2)),
    ('155-13', '单县经典剧场', '山东', (155, 13)),
    ('131-1', '成武综合', '山东', (131, 1)),
    ('131-2', '成武综艺', '山东', (131, 2)),
    ('139-1', '巨野综合', '山东', (139, 1)),
    ('135-3', '郓城综合', '山东', (135, 3)),
    ('135-2', '郓城民生综艺', '山东', (135, 2)),
    ('141-186', '鄄城综合', '山东', (141, 186)),
    ('141-274', '鄄城综艺', '山东', (141, 274)),
    ('111-2', '东明新闻综合', '山东', (111, 2)),
]

_shandongcounties_lock = threading.Lock()

def _shandongcounties_fetch(org):
    # 官方接口间歇断连（IncompleteRead/RemoteDisconnected），重试3次；
    # 流地址带现签票，缓存300秒不超过调度半程续签，不拿旧票冒充新票。
    url = 'https://app.litenews.cn/v1/app/play/tv/live?orgid=%d' % org
    for attempt in range(3):
        try:
            req = _shandongcounties_urlreq.Request(
                url, headers={'User-Agent': _shandongcounties_UA})
            with _shandongcounties_urlreq.urlopen(req, timeout=8) as resp:
                payload = _shandongcounties_json.loads(
                    resp.read(524288).decode('utf-8', 'replace'))
            if int(payload.get('code') or 0) != 1 or not isinstance(payload.get('data'), list):
                continue
            streams = {}
            for entry in payload['data']:
                try:
                    eid = int(entry.get('id'))
                except Exception:
                    continue
                stream = str(entry.get('stream') or '').strip()
                if stream.startswith(('http://', 'https://')) and ' ' not in stream:
                    streams[eid] = stream
            if streams:
                return streams
        except Exception:
            pass
        if attempt < 2:
            _shandongcounties_time.sleep(0.4)
    return {}

def _shandongcounties_resolve(local_id):
    try:
        row = None
        for item in _shandongcounties_CHANNELS:
            if item[0] == local_id:
                row = item
                break
        if row is None:
            return ('', {})
        org, cid = row[3]
        hit = _shandongcounties_cache.get(org)
        if hit and hit[0] > _shandongcounties_time.time():
            streams = hit[1]
        else:
            with _shandongcounties_lock:
                hit = _shandongcounties_cache.get(org)
                if hit and hit[0] > _shandongcounties_time.time():
                    streams = hit[1]
                else:
                    streams = _shandongcounties_fetch(org)
                    if not streams:
                        return ('', {})
                    _shandongcounties_cache[org] = (
                        _shandongcounties_time.time() + 300, streams)
        stream = streams.get(cid, '')
        if not stream:
            return ('', {})
        return (stream, {'User-Agent': _shandongcounties_UA})
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '山东卫视', 'iqilu:sdtv'), ('山东', '齐鲁频道', 'iqilu:qlpd'), ('山东', '山东新闻', 'iqilu:ggpd'), ('山东', '山东体育休闲', 'iqilu:typd'), ('山东', '山东生活', 'iqilu:shpd'), ('山东', '山东综艺', 'iqilu:zypd'), ('山东', '山东农科', 'iqilu:nkpd'), ('山东', '山东文旅', 'iqilu:yspd'), ('山东', '山东少儿', 'iqilu:sepd'), ('山东', '五四广场', 'qtv:014282221'), ('山东', '奥帆中心', 'qtv:014282223'), ('山东', '快速路大润发方向', 'qtv:014283886'), ('山东', '胶宁高架福州路口', 'qtv:014283895'), ('山东', '胶宁高架银川西路口', 'qtv:014283894'), ('山东', '长清综合', 'shandongcounties:171-2'), ('山东', '长清生活', 'shandongcounties:171-20'), ('山东', '济铁频道', 'shandongcounties:303-1'), ('山东', '济阳综合', 'shandongcounties:85-1'), ('山东', '济阳影视', 'shandongcounties:85-2'), ('山东', '历城新闻综合', 'shandongcounties:261-1'), ('山东', '平阴综合', 'shandongcounties:257-1'), ('山东', '商河综合', 'shandongcounties:97-1'), ('山东', '商河影视', 'shandongcounties:97-2'), ('山东', '章丘综合', 'shandongcounties:195-1'), ('山东', '章丘二套', 'shandongcounties:195-2'), ('山东', '城阳电视台', 'shandongcounties:403-5'), ('山东', '黄岛综合', 'shandongcounties:227-1'), ('山东', '黄岛生活', 'shandongcounties:227-3'), ('山东', '即墨综合', 'shandongcounties:221-2'), ('山东', '即墨生活服务', 'shandongcounties:221-3'), ('山东', '胶州综合', 'shandongcounties:305-1'), ('山东', '胶州生活', 'shandongcounties:305-3'), ('山东', '李沧频道', 'shandongcounties:173-1'), ('山东', '崂山频道', 'shandongcounties:295-1'), ('山东', '莱西综合', 'shandongcounties:253-1'), ('山东', '莱西生活', 'shandongcounties:253-3'), ('山东', '平度综合', 'shandongcounties:45-4'), ('山东', '平度生活服务', 'shandongcounties:45-5'), ('山东', '张店一套', 'shandongcounties:101-1'), ('山东', '张店二套', 'shandongcounties:101-6'), ('山东', '淄川新闻', 'shandongcounties:75-1'), ('山东', '淄川生活', 'shandongcounties:75-2'), ('山东', '博山新闻', 'shandongcounties:17-8'), ('山东', '博山图文', 'shandongcounties:17-9'), ('山东', '临淄新闻综合', 'shandongcounties:151-6'), ('山东', '临淄生活服务', 'shandongcounties:151-7'), ('山东', '周村新闻', 'shandongcounties:259-1'), ('山东', '周村生活', 'shandongcounties:259-3'), ('山东', '桓台一套', 'shandongcounties:23-15'), ('山东', '桓台二套', 'shandongcounties:23-16'), ('山东', '高青一套', 'shandongcounties:61-1'), ('山东', '高青二套', 'shandongcounties:61-2'), ('山东', '沂源综合', 'shandongcounties:203-6'), ('山东', '沂源生活', 'shandongcounties:203-7'), ('山东', '淄博高新', 'shandongcounties:401-1'), ('山东', '枣庄市中', 'shandongcounties:233-1'), ('山东', '薛城新闻综合', 'shandongcounties:37-8'), ('山东', '峄城综合', 'shandongcounties:209-1'), ('山东', '台儿庄新闻综合', 'shandongcounties:185-2'), ('山东', '山亭综合', 'shandongcounties:243-1'), ('山东', '滕州新闻综合', 'shandongcounties:103-2'), ('山东', '东营新闻综合', 'shandongcounties:537-1'), ('山东', '东营公共', 'shandongcounties:537-3'), ('山东', '东营科教', 'shandongcounties:537-7'), ('山东', '东营区新闻综合', 'shandongcounties:163-5'), ('山东', '东营区科教影视', 'shandongcounties:163-7'), ('山东', '垦利新闻综合', 'shandongcounties:269-3'), ('山东', '利津综合', 'shandongcounties:153-1'), ('山东', '利津文化生活', 'shandongcounties:153-3'), ('山东', '广饶新闻综合', 'shandongcounties:237-1'), ('山东', '广饶科教文艺', 'shandongcounties:237-5'), ('山东', '牟平综合', 'shandongcounties:281-1'), ('山东', '莱山综合', 'shandongcounties:245-4'), ('山东', '莱山影视', 'shandongcounties:245-6'), ('山东', '福山综合', 'shandongcounties:189-4'), ('山东', '福山生活', 'shandongcounties:189-5'), ('山东', '蓬莱综合', 'shandongcounties:109-1'), ('山东', '蓬莱综艺', 'shandongcounties:109-2'), ('山东', '长岛电视台', 'shandongcounties:175-1'), ('山东', '龙口综合', 'shandongcounties:57-1'), ('山东', '龙口生活', 'shandongcounties:57-2'), ('山东', '莱阳新闻综合', 'shandongcounties:241-4'), ('山东', '莱阳民生综艺', 'shandongcounties:241-7'), ('山东', '莱州综合', 'shandongcounties:239-1'), ('山东', '招远综合', 'shandongcounties:55-2'), ('山东', '招远综艺', 'shandongcounties:55-4'), ('山东', '栖霞综合', 'shandongcounties:165-12'), ('山东', '栖霞苹果', 'shandongcounties:165-14'), ('山东', '海阳综合', 'shandongcounties:255-1'), ('山东', '潍坊新闻综合', 'shandongcounties:635-1'), ('山东', '潍坊经济生活', 'shandongcounties:635-5'), ('山东', '潍坊影视综艺', 'shandongcounties:635-7'), ('山东', '潍坊科教文旅', 'shandongcounties:635-9'), ('山东', '潍城电视台', 'shandongcounties:15-3'), ('山东', '寒亭新闻', 'shandongcounties:133-1'), ('山东', '坊子新闻综合', 'shandongcounties:285-1'), ('山东', '奎文电视台', 'shandongcounties:127-17'), ('山东', '潍坊高新区', 'shandongcounties:421-14'), ('山东', '潍坊滨海新闻综合', 'shandongcounties:199-1'), ('山东', '青州综合', 'shandongcounties:125-2'), ('山东', '青州文化旅游', 'shandongcounties:125-3'), ('山东', '诸城新闻综合', 'shandongcounties:115-23'), ('山东', '诸城生活娱乐', 'shandongcounties:115-25'), ('山东', '寿光综合', 'shandongcounties:279-1'), ('山东', '寿光蔬菜', 'shandongcounties:279-3'), ('山东', '安丘新闻综合', 'shandongcounties:137-3'), ('山东', '安丘民生', 'shandongcounties:137-4'), ('山东', '高密新闻综合', 'shandongcounties:71-24'), ('山东', '高密党建农科', 'shandongcounties:71-38'), ('山东', '昌邑新闻综合', 'shandongcounties:47-1'), ('山东', '昌邑经济生活', 'shandongcounties:47-2'), ('山东', '临朐新闻', 'shandongcounties:205-39'), ('山东', '昌乐电视台', 'shandongcounties:1-3'), ('山东', '任城新闻综合', 'shandongcounties:73-8'), ('山东', '任城影视娱乐', 'shandongcounties:73-9'), ('山东', '兖州综合', 'shandongcounties:231-1'), ('山东', '兖州生活', 'shandongcounties:231-3'), ('山东', '曲阜综合', 'shandongcounties:13-1'), ('山东', '邹城综合', 'shandongcounties:181-1'), ('山东', '邹城文化生活', 'shandongcounties:181-4'), ('山东', '微山综合', 'shandongcounties:53-4'), ('山东', '微山二套', 'shandongcounties:53-5'), ('山东', '鱼台综合', 'shandongcounties:63-5'), ('山东', '鱼台生活', 'shandongcounties:63-15'), ('山东', '金乡综合', 'shandongcounties:129-2'), ('山东', '金乡生活', 'shandongcounties:129-4'), ('山东', '嘉祥新闻综合', 'shandongcounties:273-1'), ('山东', '嘉祥生活', 'shandongcounties:273-3'), ('山东', '汶上综合', 'shandongcounties:301-1'), ('山东', '泗水综合', 'shandongcounties:117-5'), ('山东', '泗水生活', 'shandongcounties:117-6'), ('山东', '梁山综合', 'shandongcounties:89-1'), ('山东', '泰山频道', 'shandongcounties:263-1'), ('山东', '岱岳电视台', 'shandongcounties:293-1'), ('山东', '新泰综合', 'shandongcounties:59-2'), ('山东', '新泰乡村', 'shandongcounties:59-3'), ('山东', '肥城综合', 'shandongcounties:51-18'), ('山东', '肥城生活', 'shandongcounties:51-6'), ('山东', '宁阳综合', 'shandongcounties:123-1'), ('山东', '宁阳二套', 'shandongcounties:123-7'), ('山东', '东平综合', 'shandongcounties:187-9'), ('山东', '东平民生', 'shandongcounties:187-11'), ('山东', '威海新闻综合', 'shandongcounties:157-1'), ('山东', '威海都市生活', 'shandongcounties:157-3'), ('山东', '威海海洋', 'shandongcounties:157-12'), ('山东', '环翠综合', 'shandongcounties:213-5'), ('山东', '文登一台', 'shandongcounties:91-7'), ('山东', '文登二台', 'shandongcounties:91-8'), ('山东', '荣成综合', 'shandongcounties:77-10'), ('山东', '荣成生活', 'shandongcounties:77-11'), ('山东', '乳山综合', 'shandongcounties:143-8'), ('山东', '乳山生活', 'shandongcounties:143-9'), ('山东', '岚山电视台', 'shandongcounties:289-1'), ('山东', '莒县综合', 'shandongcounties:159-23'), ('山东', '莒县生活', 'shandongcounties:159-27'), ('山东', '五莲综合', 'shandongcounties:299-10'), ('山东', '五莲文化旅游', 'shandongcounties:299-12'), ('山东', '兰山电视台', 'shandongcounties:201-1'), ('山东', '罗庄综合', 'shandongcounties:147-1'), ('山东', '罗庄影视', 'shandongcounties:147-17'), ('山东', '河东综合', 'shandongcounties:191-1'), ('山东', '河东影视', 'shandongcounties:191-2'), ('山东', '沂水综合', 'shandongcounties:145-1'), ('山东', '沂水生活', 'shandongcounties:145-2'), ('山东', '兰陵综合', 'shandongcounties:113-131'), ('山东', '兰陵公共', 'shandongcounties:113-133'), ('山东', '郯城一套', 'shandongcounties:83-1'), ('山东', '郯城二套', 'shandongcounties:83-2'), ('山东', '沂南综合', 'shandongcounties:177-6'), ('山东', '沂南红色影视', 'shandongcounties:177-7'), ('山东', '平邑综合', 'shandongcounties:345-4'), ('山东', '平邑生活', 'shandongcounties:345-14'), ('山东', '费县综合', 'shandongcounties:41-119'), ('山东', '费县生活', 'shandongcounties:41-117'), ('山东', '蒙阴综合', 'shandongcounties:161-13'), ('山东', '蒙阴二套', 'shandongcounties:161-15'), ('山东', '莒南综合', 'shandongcounties:105-4'), ('山东', '莒南影视', 'shandongcounties:105-5'), ('山东', '临沭一套', 'shandongcounties:167-3'), ('山东', '临沭二套', 'shandongcounties:167-4'), ('山东', '德州新闻综合', 'shandongcounties:179-1'), ('山东', '德州经济生活', 'shandongcounties:179-2'), ('山东', '陵城综合', 'shandongcounties:215-6'), ('山东', '乐陵新闻综合', 'shandongcounties:267-1'), ('山东', '乐陵城市生活', 'shandongcounties:267-5'), ('山东', '临邑一套', 'shandongcounties:49-3'), ('山东', '宁津综合', 'shandongcounties:193-1'), ('山东', '平原综合', 'shandongcounties:19-2'), ('山东', '齐河综合', 'shandongcounties:251-8'), ('山东', '庆云综合', 'shandongcounties:5-9'), ('山东', '庆云生活', 'shandongcounties:5-7'), ('山东', '武城综合', 'shandongcounties:33-4'), ('山东', '武城综艺影视', 'shandongcounties:33-6'), ('山东', '夏津综合', 'shandongcounties:223-1'), ('山东', '夏津公共', 'shandongcounties:223-2'), ('山东', '禹城综合', 'shandongcounties:235-1'), ('山东', '禹城综艺', 'shandongcounties:235-3'), ('山东', '东昌综合', 'shandongcounties:265-1'), ('山东', '茌平综合', 'shandongcounties:31-6'), ('山东', '茌平生活', 'shandongcounties:31-8'), ('山东', '临清综合', 'shandongcounties:65-2'), ('山东', '临清经济信息', 'shandongcounties:65-5'), ('山东', '莘县综合', 'shandongcounties:183-1'), ('山东', '莘县二台', 'shandongcounties:183-5'), ('山东', '阳谷综合', 'shandongcounties:81-1'), ('山东', '阳谷影视', 'shandongcounties:81-10'), ('山东', '东阿新闻综合', 'shandongcounties:95-22'), ('山东', '东阿综合信息', 'shandongcounties:95-29'), ('山东', '冠县综合', 'shandongcounties:79-1'), ('山东', '高唐综合', 'shandongcounties:43-1'), ('山东', '高唐综艺', 'shandongcounties:43-5'), ('山东', '滨城电视台', 'shandongcounties:249-35'), ('山东', '邹平综合', 'shandongcounties:11-15'), ('山东', '邹平民生', 'shandongcounties:11-16'), ('山东', '惠民综合', 'shandongcounties:211-2'), ('山东', '惠民公共文化', 'shandongcounties:211-3'), ('山东', '阳信新闻', 'shandongcounties:217-1'), ('山东', '无棣综合', 'shandongcounties:169-1'), ('山东', '无棣综艺', 'shandongcounties:169-21'), ('山东', '沾化综合', 'shandongcounties:277-1'), ('山东', '沾化综艺', 'shandongcounties:277-9'), ('山东', '博兴综合', 'shandongcounties:207-3'), ('山东', '博兴生活', 'shandongcounties:207-4'), ('山东', '牡丹区新闻综合', 'shandongcounties:219-6'), ('山东', '牡丹区综艺', 'shandongcounties:219-17'), ('山东', '定陶综合', 'shandongcounties:27-7'), ('山东', '定陶综艺', 'shandongcounties:27-8'), ('山东', '曹县综合', 'shandongcounties:87-2'), ('山东', '单县新闻综合', 'shandongcounties:155-2'), ('山东', '单县经典剧场', 'shandongcounties:155-13'), ('山东', '成武综合', 'shandongcounties:131-1'), ('山东', '成武综艺', 'shandongcounties:131-2'), ('山东', '巨野综合', 'shandongcounties:139-1'), ('山东', '郓城综合', 'shandongcounties:135-3'), ('山东', '郓城民生综艺', 'shandongcounties:135-2'), ('山东', '鄄城综合', 'shandongcounties:141-186'), ('山东', '鄄城综艺', 'shandongcounties:141-274'), ('山东', '东明新闻综合', 'shandongcounties:111-2')]
_DISPATCH = {'iqilu': _iqilu_resolve, 'qingdao': _qingdao_resolve, 'qtv': _qtv_resolve, 'shandongcounties': _shandongcounties_resolve}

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
