# -*- coding: utf-8 -*-
"""
现签探针：卫视6台同名条目逐条现签+拉清单。
"""
YSP_API = 'https://bkliveinfo.ysp.cctv.cn/'
import base64, json, os, re, struct, threading, time, urllib.parse, urllib.request, uuid
import http.server as _relay_http
_ysp_PLATFORM = 4330403
_ysp_APP_VERSION = 'V8.22.1035.3031'
_ysp_CKEY_TEA_KEY = bytes.fromhex('59b2f7cf725ef43c34fdd7c123411ed3')
_ysp_GUARD_TEA_KEY = bytes.fromhex('110DBEC10C23E7D2E56A1CAD6914EF1B')
_ysp_CKEY_XOR = bytes([0x84,0x2e,0xed,0x08,0xf0,0x66,0xe6,0xea,0x48,0xb4,0xca,0xa9,0x91,0xed,0x6f,0xf3])
_ysp_GUARD_XOR = bytes([0xb3,0xc9,0x53,0xa0,0x69,0x13,0xad,0x4d])
_ysp_H264 = base64.b64encode(b'H(30:1080,60:1080|30:1080,60:1080)').decode()

def _ysp_u32(v): return v & 0xffffffff

def _ysp_tea_block(block, key):
    y, z = struct.unpack('>II', block)
    k = struct.unpack('>IIII', key)
    s = 0
    for _ in range(16):
        s = _ysp_u32(s + 0x9e3779b9)
        y = _ysp_u32(y + _ysp_u32(_ysp_u32((z << 4) + k[0]) ^ _ysp_u32(z + s) ^ _ysp_u32((z >> 5) + k[1])))
        z = _ysp_u32(z + _ysp_u32(_ysp_u32((y << 4) + k[2]) ^ _ysp_u32(y + s) ^ _ysp_u32((y >> 5) + k[3])))
    return struct.pack('>II', y, z)

def _ysp_checksum(buf):
    v = 0
    for b in buf:
        v = ((0x83 * v) + b) & 0x7fffffff
    return v

def _ysp_tea_packet(inp, key):
    pad = (8 - ((len(inp) + 10) % 8)) % 8
    plain = bytes([(os.urandom(1)[0] & 0xf8) | pad]) + os.urandom(pad) + os.urandom(2) + inp + b'\x00' * 7
    out = b''; pp = b'\x00' * 8; pc = b'\x00' * 8
    for off in range(0, len(plain), 8):
        src = plain[off:off+8]
        mixed = bytes(a ^ b for a, b in zip(src, pc))
        enc = _ysp_tea_block(mixed, key)
        cipher = bytes(a ^ b for a, b in zip(enc, pp))
        out += cipher; pp = mixed; pc = cipher
    return out

def _ysp_lp(v):
    d = v if isinstance(v, bytes) else str(v).encode()
    return struct.pack('>H', len(d)) + d

def _ysp_guard(ts, guid):
    body = struct.pack('>I', ts) + _ysp_lp(guid[-5:]) + _ysp_lp('') + _ysp_lp('') + _ysp_lp('-1')
    plain = _ysp_lp(body)
    enc = bytearray(_ysp_tea_packet(plain, _ysp_GUARD_TEA_KEY) + struct.pack('>I', _ysp_checksum(plain)))
    for i in range(len(enc)): enc[i] ^= _ysp_GUARD_XOR[i & 7]
    return bytes(enc).hex().upper()

def _ysp_ckey(channel_id):
    ts = int(time.time())
    guid = os.urandom(16).hex()
    uid = os.urandom(4).hex().upper()
    body = (bytes.fromhex('0000004200000004000004d2') + struct.pack('>I', _ysp_PLATFORM)
            + struct.pack('>I', 0) + struct.pack('>I', ts)
            + _ysp_lp('dcgh') + _ysp_lp('_zj1A5Gh6QYcxWjIUGos2w==') + _ysp_lp(_ysp_APP_VERSION)
            + _ysp_lp(channel_id) + _ysp_lp(guid) + struct.pack('>I', 1) + struct.pack('>I', 1)
            + _ysp_lp(uid) + _ysp_lp('nil') + _ysp_lp('57eab0c4-2c58-44c6-8ae9-dd2757525dc5')
            + _ysp_lp('nil') + _ysp_lp('v0.1.000') + _ysp_lp('com.cctv.yangshipin.app.iphone')
            + _ysp_lp(str(_ysp_PLATFORM)) + _ysp_lp('ex_json_bus') + _ysp_lp('ex_json_vs') + _ysp_lp(_ysp_guard(ts, guid)))
    packet = bytearray(struct.pack('>H', len(body)) + body)
    struct.pack_into('>I', packet, 18, _ysp_checksum(bytes(packet)))
    enc = bytearray(_ysp_tea_packet(bytes(packet), _ysp_CKEY_TEA_KEY) + struct.pack('>I', _ysp_checksum(bytes(packet))))
    for i in range(len(enc)): enc[i] ^= _ysp_CKEY_XOR[i & 15]
    b64 = base64.b64encode(bytes(enc)).decode().replace('+', '_').replace('/', '-').rstrip('=')
    return '--01' + b64, guid, ts, str(uuid.uuid4()).upper() + '_' + str(_ysp_PLATFORM)

def _ysp_play_url(channel_id, live_pid, defn='fhd'):
    ck, guid, ts, flow = _ysp_ckey(channel_id)
    q = {
        'atime':'120','livepid':live_pid,'cnlid':channel_id,'appVer':_ysp_APP_VERSION,
        'app_version':'300090','caplv':'1','cmd':'2','defn':defn,'device':'iPhone',
        'encryptVer':'4.2','getpreviewinfo':'0','hevclv':'0','lang':'zh-Hans_CN',
        'livequeue':'0','logintype':'1','nettype':'1','newnettype':'1',
        'newplatform':str(_ysp_PLATFORM),'platform':str(_ysp_PLATFORM),'sdtfrom':'v3021',
        'spacode':'23','spaudio':'1','spdemuxer':'6','spdrm':'2','spdynamicrange':'1',
        'spflv':'1','spflvaudio':'1','sphdrfps':'60','sphttps':'1','spvcode':_ysp_H264,
        'spvideo':'4','stream':'1','system':'1','sysver':'ios18.2.1','uhd_flag':'0',
        'cKey':ck,'guid':guid,'fntick':str(ts),'flowid':flow,'playbacktime':'0',
    }
    url = 'https://bkliveinfo.ysp.cctv.cn/?' + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={'User-Agent':'qqlive','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read().decode())
    return data


_ysp_CHANNELS = [('cctv1', 'CCTV1综合', '2024078201', '600001859', ''), ('cctv2', 'CCTV2财经', '2024075401', '600001800', ''), ('cctv3', 'CCTV3综艺', '2024068501', '600001801', ''), ('cctv4', 'CCTV4中文国际', '2029797101', '600001814', ''), ('cctv5', 'CCTV5体育', '2024078401', '600001818', ''), ('cctv5p', 'CCTV5+体育赛事', '2024078001', '600001817', ''), ('cctv6', 'CCTV6电影', '2013693901', '600108442', ''), ('cctv7', 'CCTV7国防军事', '2024072001', '600004092', ''), ('cctv8', 'CCTV8电视剧', '2029793001', '600001803', ''), ('cctv9', 'CCTV9纪录', '2024078601', '600004078', ''), ('cctv10', 'CCTV10科教', '2024078701', '600001805', ''), ('cctv11', 'CCTV11戏曲', '2027248701', '600001806', ''), ('cctv12', 'CCTV12社会与法', '2027248801', '600001807', ''), ('cctv13', 'CCTV13新闻', '2029797201', '600001811', ''), ('cctv14', 'CCTV14少儿', '2027248901', '600001809', ''), ('cctv15', 'CCTV15音乐', '2027249001', '600001815', ''), ('cctv16', 'CCTV16奥林匹克', '2027249101', '600098637', ''), ('cctv164k', 'CCTV16 4K', '2027249301', '600099502', ''), ('cctv17', 'CCTV17农业农村', '2027249401', '600001810', ''), ('cctv4k', 'CCTV4K超高清', '2029810301', '600002264', ''), ('cctv8k', 'CCTV8K超高清', '2026774101', '600156816', ''), ('cgtn', 'CGTN', '2024181701', '600014550', ''), ('cgtnfy', 'CGTN法语', '2024181801', '600084704', ''), ('cgtney', 'CGTN俄语', '2024181901', '600084758', ''), ('cgtnalby', 'CGTN阿拉伯语', '2024182001', '600084782', ''), ('cgtnxby', 'CGTN西班牙语', '2024182101', '600084744', ''), ('cgtnwyjl', 'CGTN纪录', '2024182301', '600084781', ''), ('cctvfyjc', 'CCTV风云剧场', '2025637103', '600099658', 'shd'), ('cctvdyjc', 'CCTV第一剧场', '2026874203', '600099655', 'shd'), ('cctvhjjc', 'CCTV怀旧剧场', '2026874303', '600099620', 'shd'), ('bjws', '北京卫视', '2024052703', '600002309', ''), ('jsws', '江苏卫视', '2024171103', '600002521', ''), ('dfws', '东方卫视', '2024054503', '600002483', ''), ('zjws', '浙江卫视', '2024054703', '600002520', ''), ('hnws', '湖南卫视', '2024054803', '600002475', ''), ('hbws', '湖北卫视', '2024171203', '600002508', ''), ('gdws', '广东卫视', '2024060903', '600002485', ''), ('gxws', '广西卫视', '2024060703', '600002509', ''), ('hljws', '黑龙江卫视', '2029797003', '600002498', ''), ('hnws2', '海南卫视', '2024055603', '600002506', ''), ('cqws', '重庆卫视', '2024061103', '600002531', ''), ('szws', '深圳卫视', '2024061303', '600002481', ''), ('scws', '四川卫视', '2024061403', '600002516', ''), ('henanws', '河南卫视', '2029797303', '600002525', ''), ('fjdnhz', '东南卫视', '2024061503', '600002484', ''), ('gzhws', '贵州卫视', '2024061603', '600002490', ''), ('jxws', '江西卫视', '2024061703', '600002503', ''), ('lnws', '辽宁卫视', '2024171303', '600002505', ''), ('ahws', '安徽卫视', '2024171403', '600002532', ''), ('hbws2', '河北卫视', '2024171503', '600002493', ''), ('sdws', '山东卫视', '2029787903', '600002513', ''), ('tjws', '天津卫视', '2019927003', '600152137', ''), ('jlws', '吉林卫视', '2025561503', '600190405', ''), ('shanxiws', '陕西卫视', '2029795103', '600190400', ''), ('nxws', '宁夏卫视', '2025608503', '600190737', ''), ('nmgws', '内蒙古卫视', '2025561203', '600190401', ''), ('ynws', '云南卫视', '2025561303', '600190402', ''), ('shanxiws2', '山西卫视', '2025560803', '600190407', ''), ('qhws', '青海卫视', '2025559103', '600190406', ''), ('xzws', '西藏卫视', '2025558003', '600190403', ''), ('cetv1', 'CETV1', '2022823801', '600171827', ''), ('gxpd', '国学频道', '2029360403', '600213139', ''), ('xjws', '新疆卫视', '2019927403', '600152138', '')]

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



# ================= 江苏（荔枝网） =================
_jstv_CHANNELS = [
    ('jstv-1', '江苏卫视', '江苏', '江苏卫视'),
    ('jstv-2', '江苏卫视4K', '江苏', '江苏卫视4K'),
    ('jstv-3', '江苏城市', '江苏', '江苏城市'),
    ('jstv-4', '江苏综艺', '江苏', '江苏综艺'),
    ('jstv-5', '江苏影视', '江苏', '江苏影视'),
    ('jstv-6', '江苏新闻', '江苏', '江苏新闻'),
    ('jstv-7', '江苏教育', '江苏', '江苏教育'),
    ('jstv-8', '江苏体育休闲', '江苏', '江苏体育休闲'),
    ('jstv-9', '优漫卡通', '江苏', '优漫卡通'),
    ('jstv-10', '江苏国际', '江苏', '江苏国际'),
]
_jstv_NAME_MAP = {
    '江苏卫视': '江苏卫视', '江苏卫视4K超高清': '江苏卫视4K',
    '江苏城市': '江苏城市', '江苏综艺': '江苏综艺', '江苏影视': '江苏影视',
    '江苏新闻': '江苏新闻', '江苏教育': '江苏教育',
    '体育休闲': '江苏体育休闲', '优漫卡通': '优漫卡通', '江苏国际': '江苏国际',
}
_jstv_AUTH_URL = 'https://api-auth-lizhi.jstv.com/JwtAuth/GetWebToken'
_jstv_LIST_URL = 'https://publish-lizhi.jstv.com/nav/8385'
_jstv_APP_ID = '3b93c452b851431c8b3a076789ab1e14'
_jstv_APP_KEY = '9dd4b0400f6e4d558f2b3497d734c2b4'
_jstv_STREAM_KEY = 'enxG6z6eEWFWKHeTFNQ8'
_jstv_STREAM_HOST = 'litchi-play-encrypted-site.jstv.com'
_jstv_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _jstv_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _jstv_encode_ts(seconds):
    b = [seconds & 255, (seconds >> 8) & 255,
         (seconds >> 16) & 255, (seconds >> 24) & 255]
    b = [((x & 0xf0) ^ 0xf0) | (((x & 0x0f) + 1) & 0x0f) for x in b]
    v = b[3] | (b[2] << 8) | (b[1] << 16) | (b[0] << 24)
    return v - 0x100000000 if v >= 0x80000000 else v


def _jstv_resolve(local_id):
    try:
        name = None
        for c in _jstv_CHANNELS:
            if c[0] == local_id:
                name = c[3]
                break
        if not name:
            return ('', {})
        seconds = int(time.time())
        uuid = ''.join(random.choice('0123456789abcdef') for _ in range(32))
        body = {'platform': 41, 'uuid': uuid, 'appId': _jstv_APP_ID}
        flat = ''.join(k + str(body[k]) for k in sorted(body))
        path = '/JwtAuth/GetWebToken?AppID=' + _jstv_APP_ID
        sign = _jstv_md5(_jstv_APP_KEY + path + flat + str(seconds))
        auth_url = '%s?AppID=%s&TT=%s&Sign=%s' % (
            _jstv_AUTH_URL, _jstv_APP_ID, _jstv_encode_ts(seconds), sign)
        req = urllib.request.Request(
            auth_url, data=json.dumps(body).encode('utf-8'), method='POST',
            headers={'User-Agent': _jstv_UA, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
        token = str((payload.get('data') or {}).get('accessToken') or '')
        if not token:
            return ('', {})
        req = urllib.request.Request(_jstv_LIST_URL, headers={
            'User-Agent': _jstv_UA, 'Accept': 'application/json',
            'Authorization': 'Bearer ' + token})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
        articles = (payload.get('data') or {}).get('articles') or []
        raw_url = ''
        for a in articles:
            raw_name = str(a.get('title')
                           or (a.get('extraJson') or {}).get('name') or '').strip()
            if _jstv_NAME_MAP.get(raw_name) == name:
                raw_url = str((a.get('extraJson') or {}).get('url') or '').strip()
                break
        u = urllib.parse.urlparse(raw_url)
        if u.scheme != 'https' or not (u.hostname == 'jstv.com'
                                       or (u.hostname or '').endswith('.jstv.com')) \
                or not u.path.lower().endswith('.m3u8'):
            return ('', {})
        stream = u.path.rsplit('/', 1)[-1][:-5]
        tx_time = format(int(time.time()) + 180, 'x')
        tx_secret = _jstv_md5(_jstv_STREAM_KEY + stream + tx_time)
        url = urllib.parse.urlunparse((
            'https', _jstv_STREAM_HOST, u.path, '',
            'txSecret=%s&txTime=%s' % (tx_secret, tx_time), ''))
        return (url, {'User-Agent': _jstv_UA,
                      'Origin': 'https://live.jstv.com',
                      'Referer': 'https://live.jstv.com/'})
    except Exception:
        return ('', {})



# ================= 上海（看看新闻） =================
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


# 福建地区官方直播取流片段：省级/地市、专业频道与各市台，点台时现取官方地址。

import hashlib as _b2_hashlib
import hmac as _b2_hmac
import json as _b2_json
import re as _b2_re
import time as _b2_time
import urllib.error as _b2_uerr
import urllib.parse as _b2_uparse
import urllib.request as _b2_ureq
import uuid as _b2_uuid

_b2_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


class _b2_NoRedirect(_b2_ureq.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_b2_opener_follow = _b2_ureq.build_opener()
_b2_opener_manual = _b2_ureq.build_opener(_b2_NoRedirect)


def _b2_http(url, headers=None, data=None, timeout=8, follow=True):
    """返回 (status, text)；网络异常向上抛，由各 resolve 兜底。"""
    req = _b2_ureq.Request(url, data=data, headers=headers or {},
                           method='POST' if data is not None else 'GET')
    opener = _b2_opener_follow if follow else _b2_opener_manual
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(1024 * 1024).decode('utf-8', 'replace')
    except _b2_uerr.HTTPError as e:
        try:
            body = e.read(512 * 1024).decode('utf-8', 'replace')
        except Exception:
            body = ''
        return e.code, body


def _b2_param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None



# ================= 百视通（福建版目录） =================
# 匿名设备报备拿 clientID（按出口地区下发目录），再取当前播放地址；
# 只收官方明确免费/live 的。param = 平台频道 id。
_bestvfj_CHANNELS = [
    ('165', 'CCTV1', '福建', '165'),
    ('166', 'CCTV2', '福建', '166'),
    ('167', 'CCTV4', '福建', '167'),
    ('168', 'CCTV7', '福建', '168'),
    ('169', 'CCTV9', '福建', '169'),
    ('170', 'CCTV10', '福建', '170'),
    ('171', 'CCTV11', '福建', '171'),
    ('172', 'CCTV12', '福建', '172'),
    ('173', 'CCTV新闻', '福建', '173'),
    ('174', 'CCTV少儿', '福建', '174'),
    ('175', 'CCTV音乐', '福建', '175'),
    ('176', 'CCTV17', '福建', '176'),
    ('220', '都市剧场', '福建', '220'),
    ('219', '多彩文体4K', '福建', '219'),
    ('222', '动漫秀场', '福建', '222'),
    ('223', '嘉佳卡通', '福建', '223'),
    ('225', '乐游', '福建', '225'),
    ('226', '法治天地', '福建', '226'),
    ('227', '东方财经', '福建', '227'),
    ('229', '快乐垂钓', '福建', '229'),
    ('230', '生活时尚', '福建', '230'),
    ('154', '福建综合', '福建', '154'),
    ('155', '东南卫视', '福建', '155'),
    ('157', '福建新闻', '福建', '157'),
    ('159', '福建文旅·体育', '福建', '159'),
    ('162', '福建少儿', '福建', '162'),
    ('163', '海峡卫视', '福建', '163'),
    ('164', '厦门卫视', '福建', '164'),
    ('180', '湖南卫视', '福建', '180'),
    ('181', '江苏卫视', '福建', '181'),
    ('182', '浙江卫视', '福建', '182'),
    ('183', '河北卫视', '福建', '183'),
    ('184', '广东卫视', '福建', '184'),
    ('185', '山东卫视', '福建', '185'),
    ('186', '湖北卫视', '福建', '186'),
    ('187', '深圳卫视', '福建', '187'),
    ('188', '黑龙江卫视', '福建', '188'),
    ('190', '安徽卫视', '福建', '190'),
    ('191', '天津卫视', '福建', '191'),
    ('192', '四川卫视', '福建', '192'),
    ('193', '江西卫视', '福建', '193'),
    ('194', '辽宁卫视', '福建', '194'),
    ('195', '重庆卫视', '福建', '195'),
    ('196', '北京卫视', '福建', '196'),
    ('197', '云南卫视', '福建', '197'),
    ('198', '河南卫视', '福建', '198'),
    ('200', '广西卫视', '福建', '200'),
    ('201', '陕西卫视', '福建', '201'),
    ('202', '青海卫视', '福建', '202'),
    ('203', '宁夏卫视', '福建', '203'),
    ('204', '中国教育-1', '福建', '204'),
    ('206', '中国教育-2', '福建', '206'),
    ('218', '中国教育-4', '福建', '218'),
    ('208', '金鹰卡通', '福建', '208'),
    ('209', '卡酷少儿', '福建', '209'),
    ('210', '吉林卫视', '福建', '210'),
    ('211', '山西卫视', '福建', '211'),
    ('212', '甘肃卫视', '福建', '212'),
    ('213', '内蒙古卫视', '福建', '213'),
    ('214', '新疆卫视', '福建', '214'),
    ('215', '兵团卫视', '福建', '215'),
    ('216', '西藏卫视', '福建', '216'),
    ('217', '三沙卫视', '福建', '217'),
    ('199', '海南卫视', '福建', '199'),
]

_bestvfj_SALT = '557f1d838112de4fc349b8558781fe17'
_bestvfj_VERSION = '1.2305.0713'
_bestvfj_client = {'id': '', 'exp': 0}


def _bestvfj_client_id():
    if _bestvfj_client['id'] and _bestvfj_client['exp'] > _b2_time.time():
        return _bestvfj_client['id']
    ts = int(_b2_time.time())
    device = 'COOCAA_' + str(_b2_uuid.uuid4()).upper()
    param = 'deviceid=%s&market=coocaa&timestamp=%d&version=%s' % (
        device, ts, _bestvfj_VERSION)
    sig = _b2_hmac.new(_bestvfj_SALT.encode(), param.encode(),
                       _b2_hashlib.md5).hexdigest()
    url = ('https://kylinapi.bbtv.cn/5g/v1/client-id-by-region?'
           + param + '&signature=' + sig)
    status, text = _b2_http(url, headers={
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'SDK/1.0.0/coocaa//'}, follow=False)
    if status != 200:
        return ''
    cid = _b2_json.loads(text).get('clientID')
    if not isinstance(cid, str) or not cid:
        return ''
    _bestvfj_client['id'] = cid
    _bestvfj_client['exp'] = _b2_time.time() + 420
    return cid


def _bestvfj_resolve(local_id):
    try:
        row = None
        for r in _bestvfj_CHANNELS:
            if r[0] == local_id:
                row = r
                break
        if not row:
            return ('', {})
        cid = row[3]
        for attempt in range(2):
            client = _bestvfj_client_id()
            if not client:
                return ('', {})
            ts = str(int(_b2_time.time()))
            url = ('https://kylinapi.bbtv.cn/5g/v1/tv/now/' + cid
                   + '?client=' + _b2_uparse.quote(client, safe=''))
            status, text = _b2_http(url, headers={
                'Content-Type': 'application/x-www-form-urlencoded',
                'User-Agent': 'SDK/1.0.0/coocaa//', 'app': 'android',
                'release': '1', 'channel': 'standard',
                'version': _bestvfj_VERSION, 'timestamp': ts,
                'sign': _b2_hashlib.md5((ts + _bestvfj_SALT).encode()).hexdigest()},
                follow=False)
            if status in (401, 403) and attempt == 0:
                _bestvfj_client['id'] = ''
                _bestvfj_client['exp'] = 0
                continue
            if status != 200:
                return ('', {})
            data = _b2_json.loads(text)
            playable = data.get('paid') is False or data.get('contentIsFree') is True
            if (str(data.get('tvid')) != cid or data.get('tv_name') != row[1]
                    or data.get('state') != 'live' or not playable
                    or not data.get('playUrl')):
                return ('', {})
            try:
                if float(data.get('validSeconds')) <= 30:
                    return ('', {})
            except Exception:
                return ('', {})
            raw = str(data['playUrl'])
            u = _b2_uparse.urlparse(raw)
            if u.scheme not in ('http', 'https'):
                return ('', {})
            if not _b2_re.match(r'^(?:fjnetv\d+\.live|dongfang5g-pc-v\d+-live)'
                                r'\.bestvcdn\.com\.cn$', u.hostname or ''):
                return ('', {})
            if not _b2_re.match(r'^/[A-Za-z0-9=_-]{32,2048}/live/program/live/'
                                r'[a-zA-Z0-9_-]+/\d+/mnf\.m3u8$', u.path):
                return ('', {})
            return (raw, {})
        return ('', {})
    except Exception:
        return ('', {})



_cztvCHANNELS = [
    ('cztv-101', '浙江卫视', '浙江地方', '101'),
    ('cztv-102', '钱江都市', '浙江地方', '102'),
    ('cztv-103', '浙江经济生活', '浙江地方', '103'),
    ('cztv-104', '浙江教科影视', '浙江地方', '104'),
    ('cztv-106', '浙江民生休闲', '浙江地方', '106'),
    ('cztv-107', '浙江新闻', '浙江地方', '107'),
    ('cztv-108', '浙江少儿', '浙江地方', '108'),
    ('cztv-110', '浙江国际', '浙江地方', '110'),
    ('cztv-112', '之江纪录', '浙江地方', '112'),
]

_guangdianyunCHANNELS = []


_cztvUA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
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


def _cztvresolve(local_id):
    import hashlib
    import json
    import time
    import urllib.parse
    param = _batch8param(_cztvCHANNELS, local_id)
    if not param:
        return ('', {})
    try:
        text = _batch8get(
            'https://zlive-das.cztv.com/zapp/live/tv/channel/playInfo?channelId=%s&platform=WEB' % param,
            {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/',
             'Accept': 'application/json'}, timeout=6)
        payload = json.loads(text)
        if payload.get('success') is not True or int(payload.get('code') or 0) != 200:
            return ('', {})
        streams = (payload.get('data') or {}).get('multiBitrateStreamList') or []
        by_code = {}
        for stream in streams:
            by_code.setdefault(str(stream.get('bitrateCode') or '').upper(), stream)
        ordered = [by_code[c] for c in ('1080P', '720P') if c in by_code]
        ordered += [s for s in streams
                    if str(s.get('bitrateCode') or '').upper() not in ('AUDIO', '1080P', '720P')]
        for stream in ordered:
            for raw in stream.get('urlList') or []:
                url = str(raw or '').strip()
                parts = urllib.parse.urlsplit(url)
                if parts.scheme not in ('http', 'https') or not parts.path.lower().endswith('.m3u8'):
                    continue
                ts = str(int(time.time() * 1000))
                digest = hashlib.md5(
                    ('%s-%s-0-0-CHWr9VybUeBZE1VB' % (parts.path, ts)).encode()).hexdigest()
                query = urllib.parse.parse_qsl(parts.query)
                query.append(('auth_key', '%s-0-0-%s' % (ts, digest)))
                signed = urllib.parse.urlunsplit(
                    (parts.scheme, parts.netloc, parts.path,
                     urllib.parse.urlencode(query), ''))
                return (signed, {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/'})
    except Exception:
        pass
    return ('', {})


def _guangdianyunresolve(local_id):
    # 需在线会话保活加中继刷新清单，直连拿不到，见文件头说明。
    return ('', {})


_results=[];_done=False;_lock=threading.Lock()
def _add(n,t):
    with _lock:_results.append((n,t))
def _ecode(e):return str(getattr(e,'code',type(e).__name__))
def _fetch(url,headers):
    h={'User-Agent':'Mozilla/5.0','Accept':'application/vnd.apple.mpegurl,*/*'}
    h.update(headers or {})
    req=urllib.request.Request(url,headers=h)
    with urllib.request.urlopen(req,timeout=10) as r:
        raw=r.read();return r.status,len([l for l in raw.decode('utf-8','ignore').splitlines() if l.strip()])
def _ysp_url(cid):
    row=[r for r in _ysp_CHANNELS if r[0]==cid][0]
    data=_ysp_play_url(row[2],row[3],row[4] or 'fhd')
    if int(data.get('iretcode',-1))!=0:raise Exception('iret%s'%data.get('iretcode'))
    return data.get('playurl',''),{'User-Agent':'qqlive','Referer':'https://live.cctv.cn/'}
_TESTS=[('江苏','ysp',lambda:_ysp_url('jsws')),('江苏','jstv',lambda:_jstv_resolve('jstv-1')),('江苏','bestvfj',lambda:_bestvfj_resolve('181')),
('东方','ysp',lambda:_ysp_url('dfws')),('东方','kankanews',lambda:_kankanews_resolve('kankanews-1')),
('浙江','ysp',lambda:_ysp_url('zjws')),('浙江','bestvfj',lambda:_bestvfj_resolve('182')),('浙江','cztv',lambda:_cztvresolve('cztv-101')),
('湖南','ysp',lambda:_ysp_url('hnws')),('湖南','bestvfj',lambda:_bestvfj_resolve('180')),
('河北','ysp',lambda:_ysp_url('hbws2')),('河北','bestvfj',lambda:_bestvfj_resolve('183')),
('重庆','ysp',lambda:_ysp_url('cqws')),('重庆','bestvfj',lambda:_bestvfj_resolve('195'))]
def _run():
    global _done
    for name,src,fn in _TESTS:
        try:
            url,header=fn()
            if not url:_add('%s %s'%(name,src),'0 %s %s 无地址'%(name,src));continue
            st,n=_fetch(url,header)
            _add('%s %s'%(name,src),'%s %s %s %d行'%(st,name,src,n))
        except Exception as e:
            _add('%s %s'%(name,src),'%s %s %s'%(_ecode(e),name,src))
    _done=True
def _cards():
    with _lock:items=list(_results)
    cards=[{'vod_id':'r%d'%i,'vod_name':n,'vod_pic':'','vod_remarks':t} for i,(n,t) in enumerate(items)]
    if not cards:cards=[{'vod_id':'wait','vod_name':'探针测试中','vod_pic':'','vod_remarks':'等刷新'}]
    if _done:cards.append({'vod_id':'done','vod_name':'测完','vod_pic':'','vod_remarks':'完 截图'})
    return cards
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):pass
class Spider(_BaseSpider):
    def init(self,extend=''):
        threading.Thread(target=_run,daemon=True).start()
    def getName(self):return '现签探针'
    def homeContent(self,filter=False):
        return {'class':[{'type_id':'probe','type_name':'探针结果'}],'list':_cards()}
    def categoryContent(self,tid,pg=1,filter=False,extend=None):
        lst=_cards();return {'list':lst,'page':1,'pagecount':1,'limit':len(lst),'total':len(lst)}
    def detailContent(self,ids):
        cid=ids[0] if ids else ''
        return {'list':[{'vod_id':cid,'vod_name':'探针','vod_pic':'','vod_play_from':'探针','vod_play_url':'播放$'+str(cid)}]}
    def playerContent(self,flag,id,vipFlags=None):
        return {'parse':0,'url':'','header':{}}
    def searchContent(self,key,quick=False,pg=1):
        return {'list':_cards()}
