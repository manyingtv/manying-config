# -*- coding: utf-8 -*-
"""上海模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_songjiang_CHANNELS = [
    ('songjiang-slow-live', '松江融媒慢直播', '上海', '1964'),
]

_songjiang_SCENE_URL = 'https://media.sjmedia.net/json/live/1964/scene.json'

_songjiang_SITE_ID = '570a50fba2c146ca9efa552ed8300ec4'

_songjiang_UA = ('Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 '
                 '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')

_songjiang_HEADERS = {
    'Referer': 'https://media.sjmedia.net/statics/xhmm-live-h5/index.html'
               '#/?liveId=1964&siteId=' + _songjiang_SITE_ID,
    'User-Agent': _songjiang_UA,
}

def _songjiang_resolve(local_id):
    try:
        if local_id != 'songjiang-slow-live':
            return ('', {})
        req = urllib.request.Request(_songjiang_SCENE_URL, headers=dict(
            _songjiang_HEADERS, Accept='application/json'))
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
        for item in payload.get('data') or []:
            resource = item.get('resource') or {}
            if str(item.get('liveId')) != '1964' \
                    or str(item.get('title') or '').strip() != '松江慢直播' \
                    or int(item.get('displayState') or 0) != 1 \
                    or int(item.get('streamType') or 0) != 3 \
                    or str(resource.get('liveId')) != '1964' \
                    or str(resource.get('siteId') or '') != _songjiang_SITE_ID \
                    or int(resource.get('type') or 0) != 3 \
                    or int(resource.get('useState') or 0) != 1:
                continue
            url = str(resource.get('hlsUrl') or '')
            u = urllib.parse.urlparse(url)
            auth = re.match(r'^(\d{10})-[a-f0-9]{32}-0-[a-f0-9]{32}$',
                            urllib.parse.parse_qs(u.query).get('auth_key', [''])[0],
                            re.I)
            if u.scheme == 'https' \
                    and u.hostname == 'xhmm-new-live.media.xinhuamm.net' \
                    and re.match(r'^/liveExtendRecord/%s_[a-f0-9]{32}\.m3u8$'
                                 % _songjiang_SITE_ID, u.path, re.I) \
                    and auth and int(auth.group(1)) > time.time() + 60:
                return (url, dict(_songjiang_HEADERS))
        return ('', {})
    except Exception:
        return ('', {})

_kankanews_CHANNELS = [
    ('kankanews-1', '东方卫视', '上海', '1'),
    ('kankanews-2', '上海新闻综合', '上海', '2'),
    ('kankanews-11', '魔都眼', '上海', '11'),
    ('kankanews-5', '第一财经', '上海', '5'),
    ('kankanews-12', '新纪实', '上海', '12'),
    ('kankanews-10', '五星体育', '上海', '10'),
    ('kankanews-4', '上海都市', '上海', '4'),
    ('kankanews-9', '哈哈炫动', '上海', '9'),
]

_kankanews_DETAIL_URL = 'https://kapi.kankanews.com/content/pc/tv/channel/detail'

_kankanews_PROGRAMS_URL = 'https://kapi.kankanews.com/content/pc/tv/programs'

_kankanews_PROGRAM_DETAIL_URL = 'https://kapi.kankanews.com/content/pc/tv/program/detail'

_kankanews_SALT = '28c8edde3d61a0411511d3b1866f0636'

_kankanews_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                 '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_kankanews_HEADERS = {'User-Agent': _kankanews_UA,
                      'Origin': 'https://live.kankanews.com',
                      'Referer': 'https://live.kankanews.com/huikan'}

_kankanews_PUBLIC_KEY = (
    '-----BEGIN PUBLIC KEY-----\n'
    'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDP5hzPUW5RFeE2xBT1ERB3hHZI\n'
    'Votn/qatWhgc1eZof09qKjElFN6Nma461ZAwGpX4aezKP8Adh4WJj4u2O54xCXDt\n'
    'wzKRqZO2oNZkuNmF2Va8kLgiEQAAcxYc8JgTN+uQQNpsep4n/o1sArTJooZIF17E\n'
    'tSqSgXDcJ7yDj5rc7wIDAQAB\n'
    '-----END PUBLIC KEY-----')

def _kankanews_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()

def _kankanews_request(url, params):
    common = {
        'platform': 'pc', 'version': '2.48.0',
        'nonce': ''.join(random.choice('0123456789abcdefghijklmnopqrstuvwxyz')
                         for _ in range(8)),
        'timestamp': int(time.time()), 'Api-Version': 'v1',
    }
    all_params = dict(params)
    all_params.update(common)
    canonical = ''.join('%s=%s&' % (k, all_params[k]) for k in sorted(all_params)
                        if all_params[k] is not None) + _kankanews_SALT
    headers = dict(common)
    headers.update({
        'sign': _kankanews_md5(_kankanews_md5(canonical)),
        'm-uuid': ''.join(random.choice(
            'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_')
            for _ in range(21)),
        'Accept': 'application/json',
    })
    headers.update(_kankanews_HEADERS)
    headers = {k: str(v) for k, v in headers.items()}
    target = url + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(target, headers=headers)
    with urllib.request.urlopen(req, timeout=8) as resp:
        payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
    if str(payload.get('code')) != '1000':
        raise ValueError('bad code')
    return payload.get('result') or {}

def _kankanews_rsa_params():
    # 解析 SubjectPublicKeyInfo DER，取出模数与指数
    der = base64.b64decode(''.join(_kankanews_PUBLIC_KEY.splitlines()[1:-1]))

    def read_len(buf, i):
        n = buf[i]
        i += 1
        if n & 0x80:
            cnt = n & 0x7f
            n = int.from_bytes(buf[i:i + cnt], 'big')
            i += cnt
        return n, i

    def read_tlv(buf, i):
        tag = buf[i]
        length, j = read_len(buf, i + 1)
        return tag, buf[j:j + length], j + length

    _, outer, _ = read_tlv(der, 0)
    _, _, pos = read_tlv(outer, 0)              # 算法标识
    _, bitstr, _ = read_tlv(outer, pos)         # 公钥位串
    _, seq, _ = read_tlv(bitstr[1:], 0)
    _, n_bytes, pos = read_tlv(seq, 0)
    _, e_bytes, _ = read_tlv(seq, pos)
    return int.from_bytes(n_bytes, 'big'), int.from_bytes(e_bytes, 'big')

def _kankanews_decrypt_address(value):
    # 接口返回私钥分块处理后的 PKCS#1 v1.5 数据，用公钥运算还原
    encrypted = base64.b64decode(str(value or '').strip())
    n, e = _kankanews_rsa_params()
    block_size = (n.bit_length() + 7) // 8
    if not encrypted or len(encrypted) % block_size:
        raise ValueError('bad cipher')
    out = bytearray()
    for off in range(0, len(encrypted), block_size):
        m = pow(int.from_bytes(encrypted[off:off + block_size], 'big'), e, n)
        block = m.to_bytes(block_size, 'big')
        if len(block) < 12 or block[0] != 0 or block[1] != 1:
            raise ValueError('bad block head')
        sep = 2
        while sep < len(block) and block[sep] == 0xff:
            sep += 1
        if sep < 10 or sep >= len(block) or block[sep] != 0:
            raise ValueError('bad padding')
        out.extend(block[sep + 1:])
    return out.decode('utf-8')

def _kankanews_resolve(local_id):
    try:
        chan_id = None
        for c in _kankanews_CHANNELS:
            if c[0] == local_id:
                chan_id = c[3]
                break
        if not chan_id:
            return ('', {})
        result = _kankanews_request(_kankanews_DETAIL_URL, {'channel_id': chan_id})
        address = result.get('live_address')
        if int(result.get('is_exist_program') or 0) == 1:
            now = time.time()
            date = time.strftime('%Y-%m-%d', time.gmtime(now + 8 * 3600))
            schedule = _kankanews_request(_kankanews_PROGRAMS_URL,
                                          {'channel_id': chan_id, 'date': date})
            program = None
            for r in schedule.get('programs') or []:
                if r.get('id') and int(r.get('start_time') or 0) <= now \
                        < int(r.get('end_time') or 0):
                    program = r
                    break
            if not program or int(program.get('is_shield') or 0) == 1:
                return ('', {})
            detail = _kankanews_request(_kankanews_PROGRAM_DETAIL_URL,
                                        {'channel_program_id': str(program['id'])})
            if int(detail.get('is_shield') or 0) == 1 \
                    or str(detail.get('channel_id')) != chan_id \
                    or str((detail.get('channel_info') or {}).get('id')) != chan_id:
                return ('', {})
            address = (detail.get('channel_info') or {}).get('live_address')
        if not str(address or '').strip():
            return ('', {})
        url = _kankanews_decrypt_address(address)
        u = urllib.parse.urlparse(url)
        if u.scheme != 'https' or not (u.hostname == 'kksmg.com'
                                       or (u.hostname or '').endswith('.kksmg.com')) \
                or not u.path.lower().endswith('.m3u8') or not u.query:
            return ('', {})
        # token 绑定取址时的出口 IP 与 UA，播放头必须原样带上
        return (url, dict(_kankanews_HEADERS))
    except Exception:
        return ('', {})


CHANNELS = [('卫视频道', '东方卫视', 'kankanews:kankanews-1'), ('上海', '松江融媒慢直播', 'songjiang:songjiang-slow-live'), ('上海', '上海新闻综合', 'kankanews:kankanews-2'), ('上海', '魔都眼', 'kankanews:kankanews-11'), ('上海', '第一财经', 'kankanews:kankanews-5'), ('上海', '新纪实', 'kankanews:kankanews-12'), ('上海', '五星体育', 'kankanews:kankanews-10'), ('上海', '上海都市', 'kankanews:kankanews-4'), ('上海', '哈哈炫动', 'kankanews:kankanews-9')]
_DISPATCH = {'songjiang': _songjiang_resolve, 'kankanews': _kankanews_resolve}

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
