# -*- coding: utf-8 -*-
"""直签模块：15台央视线真现签+续票+本机清单中转，照豆瓣93走法。
签名核心与台表与93嵌入底子逐字一致；续票层照93 direct15（票缓存110秒、
75秒后台提前换票、分片签名快过期提前换、失败停签60秒、子清单滚动重拉
不重签、清单本机中转固定地址、分片播放器直连官方）。
resolve(台名) 回本模块中转固定地址；调度主页的通用缓存会把清单分片
改走本机分片中转（93证本机拉直签分片会被拒），故调度服务端拉取
（UA=qqlive）时回非清单文本，调度据此302到中转地址，播放器直连
中转清单、分片直连官方，与93名单直达relay一致。"""
import base64, http.server, json, os, re, struct, threading, time, urllib.error, urllib.parse, urllib.request, uuid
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
                if age > RENEW_AGE and cid not in _ysp_entry_renewing:
                    _ysp_entry_renewing.add(cid)
                    threading.Thread(target=_ysp_entry_renew, args=(cid,),
                                     daemon=True).start()
                return list(hit[0])
    try:
        defn = row[4] if len(row) > 4 and row[4] else 'fhd'
        data = _ysp_play_url(row[2], row[3], defn)
        _u0 = _ysp_pick_playurl(data)
        if _u0:
            urls = [_u0] + [u for u in _ysp_backurls(data) if u != _u0]
            with _ysp_entry_lock:
                _ysp_entry_cache[cid] = (urls, time.time())
            return urls
    except Exception:
        pass
    _ysp15_penalize(cid)
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
    return list(hit[0]) if hit else []


# ---- 93 direct15 中转层（原在93嵌入底子relay+direct15安装层，拆模块时漏带）----
_ysp15_force_at = {}
_RELAY_PORT = 0
_relay_state = {}
_relay_locks = {}
_relay_mlock = threading.Lock()
_relay_started = False

def _ysp15_seg_expiring(st):
    """清单里官方分片签名快到期（<25秒）就提前换票，别等403才转圈。照93。"""
    txt = st.get('list_text') or ''
    now = time.time()
    best = 0.0
    for m in re.finditer(r'(?<!\d)(1[6-9]\d{8}|20\d{8})(?!\d)', txt):
        try:
            v = int(m.group(1))
        except Exception:
            continue
        if now < v < now + 86400 and (not best or v < best):
            best = v
    return bool(best and best - now < 25.0)

def _relay_state_of(cid):
    with _relay_mlock:
        st = _relay_state.get(cid)
        if st is None:
            st = {'local': cid, 'mode': 'direct', 'list_text': '',
                  'list_at': 0.0, 'target': 6.0, 'media': '',
                  'cooldown': 0.0, 'access': time.time()}
            _relay_state[cid] = st
            _relay_locks[cid] = threading.Lock()
        st['access'] = time.time()
        return st

def _relay_fetch_list(url, headers):
    """拉清单跟随跳转，返回(status,text,final)。照93。"""
    current = url
    for _hop in range(4):
        h = {'Accept': 'application/vnd.apple.mpegurl,application/json,*/*',
             'Accept-Encoding': 'identity'}
        h.update(headers or {})
        req = urllib.request.Request(current, headers=h)
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(req, timeout=8) as r:
                status, location = r.status, r.headers.get('Location')
                text = r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            status = e.code
            location = e.headers.get('Location') if e.headers else None
            try:
                text = e.read().decode('utf-8', 'replace')
            except Exception:
                text = ''
        if status in (301, 302, 303, 307, 308) and location:
            current = urllib.parse.urljoin(current, location)
            continue
        return status, text, current
    return 0, '', current

def _relay_rewrite_direct(text, base_url):
    """清单中转改写：分片/密钥补官方绝对地址直连（direct_segs）。照93。"""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % urllib.parse.urljoin(
                                  base_url, m.group(2)), line))
        else:
            out.append(urllib.parse.urljoin(base_url, line))
    return '\n'.join(out) + '\n'

def _relay_target_dur(st, text):
    m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
    st['target'] = max(2.0, float(m.group(1))) if m else 6.0

def _relay_fetch_once_raw(st, force=False):
    """93 direct分支：子清单滚动优先，拉不到才现签；主清单取第一子清单；
    入口主+备逐个试。"""
    headers = HEADERS
    if not force and st.get('media'):
        try:
            status, text, final = _relay_fetch_list(st['media'], headers)
            if 200 <= status < 300 and '#EXTM3U' in text \
                    and '#EXT-X-STREAM-INF' not in text:
                _relay_target_dur(st, text)
                st['list_text'] = re.sub(
                    r'(?m)^#EXT-X-ENDLIST\s*$', '',
                    _relay_rewrite_direct(text, final))
                st['list_at'] = time.time()
                st['media'] = final
                return True
        except Exception:
            pass
    if not force and time.time() < st.get('cooldown', 0):
        err = RuntimeError('direct cooldown'); err.status = 403; raise err
    urls = _ysp_sign_entries(st['local'], force=force)
    if not urls:
        raise RuntimeError('direct sign failed')
    last_status = 0
    for entry_url in urls:
        try:
            status, text, final = _relay_fetch_list(entry_url, headers)
        except Exception:
            continue
        last_status = status
        if not 200 <= status < 300 or '#EXTM3U' not in text:
            continue
        if '#EXT-X-STREAM-INF' in text:
            sub_uri = ''
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if line.startswith('#EXT-X-STREAM-INF') and i + 1 < len(lines):
                    cand = lines[i + 1].strip()
                    if cand and not cand.startswith('#'):
                        sub_uri = cand
                        break
            if not sub_uri:
                continue
            try:
                status, text, final = _relay_fetch_list(
                    urllib.parse.urljoin(final, sub_uri), headers)
            except Exception:
                continue
            last_status = status
            if not 200 <= status < 300 or '#EXTM3U' not in text \
                    or '#EXT-X-STREAM-INF' in text:
                continue
        st['media'] = final
        _relay_target_dur(st, text)
        st['list_text'] = re.sub(r'(?m)^#EXT-X-ENDLIST\s*$', '',
                                 _relay_rewrite_direct(text, final))
        st['list_at'] = time.time()
        return True
    err = RuntimeError('direct upstream m3u8 HTTP %s' % last_status)
    err.status = last_status
    raise err

def _relay_fetch_once(st, force=False):
    """93 direct15包装：分片快过期/子清单失效提前换票，失败停签60秒。"""
    local = st.get('local')
    if not force:
        bad = _ysp15_seg_expiring(st)
        media = st.get('media')
        if media and not bad:
            try:
                _s, _t, _f = _relay_fetch_list(media, HEADERS)
                if _s in (401, 403, 404):
                    bad = True
            except Exception:
                pass
        if bad and not _ysp15_in_penalty(local) \
                and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
            _ysp15_force_at[local] = time.time()
            with _ysp_entry_lock:
                _ysp_entry_cache.pop(local, None)
            st['cooldown'] = 0.0
            force = True
    try:
        return _relay_fetch_once_raw(st, force=force)
    except Exception:
        if force:
            _ysp15_penalize(local)
            raise
        if not _ysp15_in_penalty(local) \
                and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
            _ysp15_force_at[local] = time.time()
            st['cooldown'] = 0.0
            with _ysp_entry_lock:
                _ysp_entry_cache.pop(local, None)
            try:
                return _relay_fetch_once_raw(st, force=True)
            except Exception:
                _ysp15_penalize(local)
                raise
        raise

def _relay_refresh(st, force=False):
    """93 direct15包装版refresh：新鲜窗内不重拉，失败短退避强制换一次。"""
    with _relay_locks[st['local']]:
        if not force and st['list_text'] \
                and time.time() - st['list_at'] < max(4.0, st['target'] * 0.8):
            return True
        try:
            _relay_fetch_once(st, force=force)
            _ysp15_penalty.pop(st['local'], None)
            return True
        except Exception:
            pass
        st['cooldown'] = 0.0
        local = st['local']
        if not _ysp15_in_penalty(local) \
                and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
            _ysp15_force_at[local] = time.time()
            with _ysp_entry_lock:
                _ysp_entry_cache.pop(local, None)
            try:
                _relay_fetch_once(st, force=True)
                _ysp15_penalty.pop(local, None)
                return True
            except Exception:
                _ysp15_penalize(local)
        st['cooldown'] = time.time() + 3.0
        return False

class _RelayHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def _send(self, status, body, ctype='text/plain'):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        parts = [urllib.parse.unquote(x)
                 for x in urllib.parse.urlparse(self.path).path.split('/') if x]
        if len(parts) != 3 or parts[0] != 'relay' or parts[2] != 'index.m3u8' \
                or parts[1] not in CHANNELS.values():
            return self._send(404, 'not found')
        # 调度服务端拉取(UA=qqlive)：回非清单文本，调度302到本地址，
        # 播放器直连中转清单，避免调度通用层把分片改走本机分片中转。
        if (self.headers.get('User-Agent') or '') == 'qqlive':
            return self._send(200, 'relay')
        st = _relay_state_of(parts[1])
        age = time.time() - st['list_at']
        if st['list_text'] and age > max(45.0, st['target'] * 6):
            st['cooldown'] = 0.0
            if not _ysp15_in_penalty(parts[1]) and age < 90.0:
                with _ysp_entry_lock:
                    _ysp_entry_cache.pop(parts[1], None)
                try:
                    _relay_fetch_once(st, force=True)
                except Exception:
                    _ysp15_penalize(parts[1])
            elif age >= 90.0:
                return self._send(502, 'ticket expired')
        ok = _relay_refresh(st)
        if not st['list_text']:
            return self._send(502, 'relay sign failed')
        return self._send(200, st['list_text'],
                          'application/vnd.apple.mpegurl')

def _relay_start():
    global _RELAY_PORT, _relay_started
    with _relay_mlock:
        if _relay_started:
            return _RELAY_PORT
        for port in range(18976, 18969, -1):
            try:
                srv = http.server.ThreadingHTTPServer(
                    ('127.0.0.1', port), _RelayHandler)
            except OSError:
                continue
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _RELAY_PORT = port
            _relay_started = True
            return port
        return 0


CHANNELS = {r[1]: r[0] for r in _ysp_CHANNELS}
def channels(): return list(CHANNELS)
def resolve(name):
    cid = CHANNELS.get((name or '').replace(' -15', ''))
    if not cid:
        return ''
    port = _relay_start()
    if port:
        return 'http://127.0.0.1:%d/relay/%s/index.m3u8' % (port, cid)
    urls = _ysp_sign_entries(cid)
    return urls[0] if urls else ''

def resolve_sid(sid):
    cid = sid.split(':', 1)[1] if ':' in (sid or '') else sid
    name = next((r[1] for r in _ysp_CHANNELS if r[0] == cid), '')
    return resolve(name), HEADERS
