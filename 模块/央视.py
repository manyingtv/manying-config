# -*- coding: utf-8 -*-
"""央视模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

def _ysp_pick_playurl(data):
    """央视频返回体里播放地址可能不叫 playurl，兼容多字段名。"""
    if not isinstance(data, dict):
        return ''
    for k in ('playurl', 'playUrl', 'play_url', 'url', 'm3u8', 'hls', 'streamurl'):
        v = data.get(k)
        if isinstance(v, str) and v.startswith('http'):
            return v
    return _ysp_backurls(data)[0] if _ysp_backurls(data) else ''

def _ysp_sign_once(cid):
    for row in _ysp_CHANNELS:
        if row[0] == cid:
            defn = row[4] if len(row) > 4 and row[4] else 'fhd'
            last = ''
            for d in [defn]:
                try:
                    data = _ysp_play_url(row[2], row[3], d)
                except Exception as e:
                    last = str(e)
                    continue
                url = _ysp_pick_playurl(data)
                if url:
                    return url
                last = 'iretcode=%s msg=%s' % (data.get('iretcode'),
                                               str(data.get('msg') or data.get('errmsg') or '')[:60])
            if cid == 'cctv1':
                _diag_set(err='签失败' + str(last)[:60])
            return ''
    return ''

def _ysp_backurls(data):
    out, seen = [], set()
    def add(v):
        if isinstance(v, str):
            for u in re.findall(r"https?://[^\s\"',;]+", v):
                if u not in seen:
                    seen.add(u); out.append(u)
        elif isinstance(v, list):
            for x in v: add(x)
        elif isinstance(v, dict):
            for x in v.values(): add(x)
    if isinstance(data, dict):
        for k, v in data.items():
            if re.search(r'back|backup|spare|alternate', k, re.I):
                add(v)
    return out

_ysp_cache = {}

_ysp_inflight = {}

_ysp_lock = threading.Lock()

_ysp_CACHE_TTL = 300

def _ysp_resolve(cid, force=False):
    now = time.time()
    with _ysp_lock:
        hit = _ysp_cache.get(cid)
        if not force and hit and now - hit[1] < _ysp_CACHE_TTL:
            return hit[0]
        ev = _ysp_inflight.get(cid)
        if ev is None:
            ev = threading.Event()
            _ysp_inflight[cid] = ev
            owner = True
        else:
            owner = False
    if not owner:
        ev.wait(12)
        with _ysp_lock:
            hit = _ysp_cache.get(cid)
            if hit and time.time() - hit[1] < _ysp_CACHE_TTL:
                return hit[0]
        # 等待者不可递归强刷：owner 超时/失败时递归会制造惊群并耗尽签名配额。
        # 返回任意仍可用的旧票；没有则失败交由调用端退避。
        with _ysp_lock:
            stale = _ysp_cache.get(cid)
        return stale[0] if stale else ''
    try:
        url = _ysp_sign_once(cid)
        if url:
            with _ysp_lock:
                _ysp_cache[cid] = (url, time.time())
        return url
    finally:
        with _ysp_lock:
            _ysp_inflight.pop(cid, None)
        ev.set()

_ipandaCHANNELS = [
    ('ipanda-chengdu', '成都基地 24小时', '央视频道54', 'dyn|ipanda|https://live.ipanda.com/xmcd/'),
    ('ipanda-chengdu-adult-a', '成都·成年园A', '央视频道54', 'fix|xiongmao01'),
    ('ipanda-chengdu-adult-b', '成都·成年园B', '央视频道54', 'fix|xiongmao02'),
    ('ipanda-chengdu-villa-6-a', '成都·六号别墅A', '央视频道54', 'fix|xiongmao03'),
    ('ipanda-chengdu-villa-6-b', '成都·六号别墅B', '央视频道54', 'fix|xiongmao04'),
    ('ipanda-chengdu-nursery-a', '成都·幼儿园A', '央视频道54', 'fix|xiongmao05'),
    ('ipanda-chengdu-nursery-b', '成都·幼儿园B', '央视频道54', 'fix|xiongmao06'),
    ('ipanda-chengdu-mother-cub-a', '成都·母子园A', '央视频道54', 'fix|xiongmao07'),
    ('ipanda-chengdu-mother-cub-b', '成都·母子园B', '央视频道54', 'fix|xiongmao08'),
    ('ipanda-chengdu-villa-1-a', '成都·一号别墅A', '央视频道54', 'fix|xiongmao09'),
    ('ipanda-chengdu-villa-1-b', '成都·一号别墅B', '央视频道54', 'fix|xiongmao10'),
    ('ipanda-dujiangyan', '都江堰 24小时', '央视频道54', 'dyn|ipanda1000|https://live.ipanda.com/xmwl/index.shtml'),
    ('ipanda-dujiangyan-jifu-a', '都江堰·吉福A', '央视频道54', 'fix|xiongmao11'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-a', '都江堰·瑞喜、乔怡A', '央视频道54', 'fix|xiongmao12'),
    ('ipanda-dujiangyan-xinqiao', '都江堰·新乔', '央视频道54', 'fix|xiongmao13'),
    ('ipanda-dujiangyan-qingling', '都江堰·青灵', '央视频道54', 'fix|xiongmao14'),
    ('ipanda-dujiangyan-youyou', '都江堰·优悠', '央视频道54', 'fix|xiongmao15'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-b', '都江堰·瑞喜、乔怡B', '央视频道54', 'fix|xiongmao16'),
    ('ipanda-dujiangyan-jifu-b', '都江堰·吉福B', '央视频道54', 'fix|xiongmao18'),
    ('ipanda-dujiangyan-chunye-qiuye', '都江堰·春野、秋野', '央视频道54', 'fix|xiongmao20'),
    ('ipanda-jiangsu-dafeng-milu', '江苏大丰麋鹿国家级自然保护区', '央视频道54', 'dyn|xiongmao23|https://live.ipanda.com/zxwz/milu/index.shtml'),
    ('ipanda-yunnan-baima-snow-mountain', '云南白马雪山自然保护区', '央视频道54', 'dyn|xiongmao24|https://live.ipanda.com/zxwz/bmxs/index.shtml'),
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

def _ipandaresolve(local_id):
    import json
    import re
    import urllib.parse
    param = _batch8param(_ipandaCHANNELS, local_id)
    if not param:
        return ('', {})
    parts = param.split('|')
    if parts[0] == 'fix':
        return ('https://gcwbndali.v.myalicdn.com/gcwbnd/%s_2/index.m3u8' % parts[1],
                {'User-Agent': _batch8UA})
    channel, page = parts[1], parts[2]
    headers = {'User-Agent': _batch8UA, 'Referer': page,
               'Origin': 'https://live.ipanda.com'}
    try:
        text = _batch8get(
            'https://vdn.live.cntv.cn/api2/liveHtml5.do?channel=pa://cctv_p2p_hd%s&client=html5'
            % channel, headers, timeout=6)
        m = re.search(r"\bhtml5VideoData\s*=\s*'([\s\S]*?)'\s*;\s*getHtml5VideoData", text)
        if not m:
            return ('', {})
        data = json.loads(m.group(1))
        if data.get('ack') != 'yes' or data.get('status') != '1' \
                or data.get('play') != '1' or data.get('public') != '1':
            return ('', {})
        urls = data.get('hls_url') or {}
        for key in ('hls1', 'hls4', 'hls2'):
            url = str(urls.get(key) or '')
            host = urllib.parse.urlsplit(url).hostname or ''
            if url.startswith('https://') and host in (
                    'gcwbndtxy.liveplay.myqcloud.com', 'gcwbndali.v.myalicdn.com',
                    'gcwbndbd.a.bdydns.com', 'gcwbndks.v.kcdnvip.com',
                    'gcwbndcnc.v.wscdns.com'):
                return (url, headers)
        return ('https://gcwbndali.v.myalicdn.com/gcwbnd/%s_2/index.m3u8' % channel,
                headers)
    except Exception:
        return ('', {})

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]

_diag_lock = threading.Lock()

_diag = {}

_diag_paths = []

def _diag_save_locked():
    try:
        data = json.dumps(_diag, ensure_ascii=False)
    except Exception:
        return
    for path in _diag_paths:
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(data)
            return
        except Exception:
            continue

def _diag_load():
    for path in _diag_paths:
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
            if isinstance(d, dict) and d:
                return d
        except Exception:
            continue
    return {}

def _diag_set(**kw):
    try:
        with _diag_lock:
            if not _diag:
                _diag.update(_diag_load())
            _diag.update(kw)
            _diag['at'] = int(time.time())
            _diag_save_locked()
    except Exception:
        pass


CHANNELS = [('央视频道94', 'CCTV1综合', 'ysp:cctv1'), ('央视频道94', 'CCTV2财经', 'ysp:cctv2'), ('央视频道94', 'CCTV3综艺', 'ysp:cctv3'), ('央视频道94', 'CCTV4中文国际', 'ysp:cctv4'), ('央视频道94', 'CCTV5体育', 'ysp:cctv5'), ('央视频道94', 'CCTV5+体育赛事', 'ysp:cctv5p'), ('央视频道94', 'CCTV6电影 -15', 'ysp:cctv6'), ('央视频道94', 'CCTV7国防军事', 'ysp:cctv7'), ('央视频道94', 'CCTV8电视剧', 'ysp:cctv8'), ('央视频道94', 'CCTV9纪录', 'ysp:cctv9'), ('央视频道94', 'CCTV10科教', 'ysp:cctv10'), ('央视频道94', 'CCTV11戏曲', 'ysp:cctv11'), ('央视频道94', 'CCTV12社会与法', 'ysp:cctv12'), ('央视频道94', 'CCTV13新闻', 'ysp:cctv13'), ('央视频道94', 'CCTV14少儿', 'ysp:cctv14'), ('央视频道94', 'CCTV15音乐', 'ysp:cctv15'), ('央视频道94', 'CCTV16奥林匹克', 'ysp:cctv16'), ('央视频道94', 'CCTV16 4K', 'ysp:cctv164k'), ('央视频道94', 'CCTV17农业农村', 'ysp:cctv17'), ('央视频道94', 'CCTV4K超高清', 'ysp:cctv4k'), ('央视频道94', 'CCTV8K超高清', 'ysp:cctv8k'), ('央视频道94', 'CCTV风云剧场 -15', 'ysp:cctvfyjc'), ('央视频道94', 'CCTV第一剧场 -15', 'ysp:cctvdyjc'), ('央视频道94', 'CCTV怀旧剧场 -15', 'ysp:cctvhjjc'), ('央视频道94', 'CETV1 -15', 'ysp:cetv1'), ('央视频道94', 'CGTN', 'ysp:cgtn'), ('央视频道94', 'CGTN法语', 'ysp:cgtnfy'), ('央视频道94', 'CGTN俄语', 'ysp:cgtney'), ('央视频道94', 'CGTN阿拉伯语', 'ysp:cgtnalby'), ('央视频道94', 'CGTN西班牙语', 'ysp:cgtnxby'), ('央视频道94', 'CGTN纪录', 'ysp:cgtnwyjl'), ('卫视频道', '东南卫视 -15', 'ysp:fjdnhz'), ('卫视频道', '宁夏卫视 -15', 'ysp:nxws'), ('卫视频道', '新疆卫视 -15', 'ysp:xjws'), ('卫视频道', '辽宁卫视 -15', 'ysp:lnws'), ('卫视频道', '湖南卫视 -15', 'ysp:hnws'), ('卫视频道', '北京卫视 -15', 'ysp:bjws'), ('卫视频道', '湖北卫视 -15', 'ysp:hbws'), ('卫视频道', '重庆卫视 -15', 'ysp:cqws'), ('卫视频道', '四川卫视 -15', 'ysp:scws'), ('卫视频道', '河北卫视 -15', 'ysp:hbws2')]
_DISPATCH = {'ipanda': _ipandaresolve, 'ysp': _ysp_resolve}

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
