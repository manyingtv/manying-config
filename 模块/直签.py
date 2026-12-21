# -*- coding: utf-8 -*-
"""直签模块94：15台央视线真现签+续票。提取自豆瓣93嵌入模块ysp签法
与93 direct15续票层（票缓存110秒、75秒后台提前换票、失败停签60秒）。
接口 resolve(台名)->官方清单地址，channels()->台名表。清单中转固定地址
由调度探针做，分片播放器直连官方。"""
import base64, json, os, re, struct, threading, time, urllib.parse, urllib.request, uuid
HEADERS = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
TTL = 110.0
RENEW_AGE = 75.0
PENALTY = 60.0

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



def _ysp_pick_playurl(data):
    """央视频返回体里播放地址可能不叫 playurl，兼容多字段名。"""
    if not isinstance(data, dict):
        return ''
    for k in ('playurl', 'playUrl', 'play_url', 'url', 'm3u8', 'hls', 'streamurl'):
        v = data.get(k)
        if isinstance(v, str) and v.startswith('http'):
            return v
    return _ysp_backurls(data)[0] if _ysp_backurls(data) else ''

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


_ysp_entry_cache = {}
_ysp_entry_lock = threading.Lock()


_ysp_CHANNELS = [('cctv6', 'CCTV6电影', '2013693901', '600108442', ''), ('cctvfyjc', 'CCTV风云剧场', '2025637103', '600099658', 'shd'), ('cctvdyjc', 'CCTV第一剧场', '2026874203', '600099655', 'shd'), ('cctvhjjc', 'CCTV怀旧剧场', '2026874303', '600099620', 'shd'), ('bjws', '北京卫视', '2024052703', '600002309', ''), ('hnws', '湖南卫视', '2024054803', '600002475', ''), ('hbws', '湖北卫视', '2024171203', '600002508', ''), ('cqws', '重庆卫视', '2024061103', '600002531', ''), ('scws', '四川卫视', '2024061403', '600002516', ''), ('fjdnhz', '东南卫视', '2024061503', '600002484', ''), ('lnws', '辽宁卫视', '2024171303', '600002505', ''), ('hbws2', '河北卫视', '2024171503', '600002493', ''), ('nxws', '宁夏卫视', '2025608503', '600190737', ''), ('cetv1', 'CETV1', '2022823801', '600171827', ''), ('xjws', '新疆卫视', '2019927403', '600152138', '')]

_ysp_entry_cache = {}
_ysp_entry_lock = threading.Lock()
_ysp_entry_renewing = set()
_ysp15_penalty = {}

def _ysp15_in_penalty(cid):
    return time.time() < _ysp15_penalty.get(cid, 0)

def _ysp15_penalize(cid, secs=PENALTY):
    _ysp15_penalty[cid] = time.time() + secs

def _ysp_entry_renew(cid):
    try:
        _ysp_sign_entries(cid, _renew=True)
    finally:
        with _ysp_entry_lock:
            _ysp_entry_renewing.discard(cid)

def _ysp_sign_entries(cid, force=False, _renew=False):
    row = next((r for r in _ysp_CHANNELS if r[0] == cid), None)
    if not row:
        return []
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
        if hit and not force and not _renew:
            age = time.time() - hit[1]
            if age < TTL:
                if age > RENEW_AGE and cid not in _ysp_entry_renewing \
                        and not _ysp15_in_penalty(cid):
                    _ysp_entry_renewing.add(cid)
                    threading.Thread(target=_ysp_entry_renew, args=(cid,),
                                     daemon=True).start()
                return list(hit[0])
    if _ysp15_in_penalty(cid) and not _renew:
        with _ysp_entry_lock:
            hit = _ysp_entry_cache.get(cid)
        return list(hit[0]) if hit else []
    try:
        defn = row[4] if len(row) > 4 and row[4] else 'fhd'
        data = _ysp_play_url(row[2], row[3], defn)
        _u0 = _ysp_pick_playurl(data)
        if _u0:
            urls = [_u0] + [u for u in _ysp_backurls(data) if u != _u0]
            with _ysp_entry_lock:
                _ysp_entry_cache[cid] = (urls, time.time())
            _ysp15_penalty.pop(cid, None)
            return urls
    except Exception:
        pass
    _ysp15_penalize(cid)
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
    return list(hit[0]) if hit else []

CHANNELS = {r[1]: r[0] for r in _ysp_CHANNELS}
def channels(): return list(CHANNELS)
def resolve(name):
    cid = CHANNELS.get(name)
    if not cid:
        return ''
    urls = _ysp_sign_entries(cid)
    return urls[0] if urls else ''
