# -*- coding: utf-8 -*-
"""时移探针1：湖南/北京/东南卫视实时与时移对照。
时移画面晚约70～90秒。点台现签，本机只中转清单，分片由播放器直连官方；
时移只认官方时移入口，取不到就如实失败，不自动换实时。报告一页汇总。"""
DOMAINS = {
    'ticket': 'bkliveinfo.ysp.cctv.cn',
    'referer': 'live.cctv.cn',
    'timeshift_suffix': '-playback-cdn.ysp.cctv.cn',
}
import base64, http.server, json, os, re, struct, threading, time
import urllib.error, urllib.parse, urllib.request, uuid
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

HEADERS = {'User-Agent': 'qqlive', 'Referer': 'https://' + DOMAINS['referer'] + '/'}
CHANNELS = {
    'hnws': ('湖南卫视', '2024054803', '600002475'),
    'bjws': ('北京卫视', '2024052703', '600002309'),
    'fjdnhz': ('东南卫视', '2024061503', '600002484'),
}
VARIANTS = [
    ('hnws_ts', 'hnws', True), ('hnws_live', 'hnws', False),
    ('bjws_ts', 'bjws', True), ('bjws_live', 'bjws', False),
    ('fjdnhz_ts', 'fjdnhz', True), ('fjdnhz_live', 'fjdnhz', False),
]
VAR = {v[0]: v for v in VARIANTS}
TTL = 110.0
RENEW_AGE = 75.0
PENALTY = 60.0
_lock = threading.Lock()
_rows = {}
_report_running = [False]
_note = ['没测：进报告开始测6条']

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

def _host(url):
    try:
        return urllib.parse.urlparse(url).hostname or ''
    except Exception:
        return ''

def _official(url):
    h = _host(url)
    return url.startswith('https://') and (
        h in ('cctv.cn', 'ysp.cctv.cn', 'cctv.com')
        or h.endswith('.cctv.cn') or h.endswith('.ysp.cctv.cn')
        or h.endswith('.cctv.com'))

def _is_timeshift(url):
    return _official(url) and _host(url).endswith(DOMAINS['timeshift_suffix'])

def _sign(vid):
    _vid, cid, timeshift = VAR[vid]
    _name, channel_id, live_pid = CHANNELS[cid]
    ck, guid, ts, flow = _ysp_ckey(channel_id)
    q = {
        'atime':'120','livepid':live_pid,'cnlid':channel_id,'appVer':_ysp_APP_VERSION,
        'app_version':'300090','caplv':'1','cmd':'2','defn':'fhd','device':'iPhone',
        'encryptVer':'4.2','getpreviewinfo':'0','hevclv':'0','lang':'zh-Hans_CN',
        'livequeue':'0','logintype':'1','nettype':'1','newnettype':'1',
        'newplatform':str(_ysp_PLATFORM),'platform':str(_ysp_PLATFORM),'sdtfrom':'v3021',
        'spacode':'23','spaudio':'1','spdemuxer':'6','spdrm':'2','spdynamicrange':'1',
        'spflv':'1','spflvaudio':'1','sphdrfps':'60','sphttps':'1','spvcode':_ysp_H264,
        'spvideo':'4','stream':'1','system':'1','sysver':'ios18.2.1','uhd_flag':'0',
        'cKey':ck,'guid':guid,'fntick':str(ts),'flowid':flow,
        'playbacktime':str(max(1, int(time.time()) - 20)) if timeshift else '0',
    }
    url = 'https://' + DOMAINS['ticket'] + '/?' + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={'User-Agent':'qqlive','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read().decode())
    if int(data.get('iretcode', -1)) != 0:
        raise RuntimeError('iretcode=%s %s' % (data.get('iretcode'), data.get('errinfo', '')))
    urls = []
    if data.get('playurl'):
        urls.append(data['playurl'])
    bu = data.get('backurl_list') or data.get('backurlList') or data.get('backurl')
    if isinstance(bu, list):
        for it in bu:
            urls.append(it if isinstance(it, str) else (it.get('url') or it.get('playurl') or ''))
    elif isinstance(bu, str):
        urls += [x.strip() for x in re.split(r'[;,]', bu) if x.strip()]
    urls = [u for u in dict.fromkeys(urls) if _official(u)]
    if timeshift:
        urls = [u for u in urls if _is_timeshift(u)]
        if not urls:
            raise RuntimeError('官方未给时移入口')
    if not urls:
        raise RuntimeError('官方没给播放地址')
    return urls

_tickets = {}
_renewing = set()
_penalty = {}
_force_at = {}

def _in_penalty(vid):
    return time.time() < _penalty.get(vid, 0)

def _penalize(vid, secs=PENALTY):
    _penalty[vid] = time.time() + secs

def _renew(vid):
    try:
        _ticket(vid, renew=True)
    finally:
        with _lock:
            _renewing.discard(vid)

def _ticket(vid, force=False, renew=False):
    with _lock:
        hit = _tickets.get(vid)
        if hit and not force and not renew:
            age = time.time() - hit[1]
            if age < TTL:
                if age > RENEW_AGE and vid not in _renewing:
                    _renewing.add(vid)
                    threading.Thread(target=_renew, args=(vid,), daemon=True).start()
                return list(hit[0])
    try:
        urls = _sign(vid)
    except Exception:
        _penalize(vid)
        with _lock:
            hit = _tickets.get(vid)
        if hit:
            return list(hit[0])
        raise
    with _lock:
        _tickets[vid] = (urls, time.time())
    return urls

def _fetch(url, timeout=5, range_hdr=''):
    current = url
    for _hop in range(4):
        h = dict(HEADERS)
        h['Accept'] = 'application/vnd.apple.mpegurl,application/json,*/*'
        h['Accept-Encoding'] = 'identity'
        if range_hdr:
            h['Range'] = range_hdr
        req = urllib.request.Request(current, headers=h)
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(req, timeout=timeout) as r:
                status, location = r.status, r.headers.get('Location')
                body = r.read(262144)
        except urllib.error.HTTPError as e:
            status = e.code
            location = e.headers.get('Location') if e.headers else None
            try:
                body = e.read(65536)
            except Exception:
                body = b''
        if status in (301, 302, 303, 307, 308) and location:
            current = urllib.parse.urljoin(current, location)
            continue
        return status, body, current
    return 0, b'', current

def _first_variant(text, base):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.strip().startswith('#EXT-X-STREAM-INF'):
            continue
        for cand in lines[i + 1:]:
            cand = cand.strip()
            if cand and not cand.startswith('#'):
                return urllib.parse.urljoin(base, cand)
    return ''

def _segments(text, base):
    return [urllib.parse.urljoin(base, ln.strip()) for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith('#')]

def _select_manifest(vid, urls):
    timeshift = VAR[vid][2]
    errors = []
    for entry in urls:
        try:
            status, body, final = _fetch(entry, timeout=3)
            text = body.decode('utf-8', 'replace')
            if not 200 <= status < 300 or '#EXTM3U' not in text:
                errors.append('%s 清单%d' % (_host(entry), status)); continue
            variant = _first_variant(text, final)
            if variant:
                if timeshift and not _is_timeshift(variant):
                    errors.append('%s 子清单非时移' % _host(entry)); continue
                status, body, final = _fetch(variant, timeout=3)
                text = body.decode('utf-8', 'replace')
                if not 200 <= status < 300 or '#EXTM3U' not in text or '#EXT-X-STREAM-INF' in text:
                    errors.append('%s 子清单%d' % (_host(entry), status)); continue
            if timeshift and not _is_timeshift(final):
                errors.append('%s 清单非时移' % _host(entry)); continue
            segs = _segments(text, final)
            if not segs:
                errors.append('%s 清单无分片' % _host(entry)); continue
            return status, text, final, segs, entry
        except Exception as e:
            errors.append('%s %s' % (_host(entry), type(e).__name__))
    raise RuntimeError('；'.join(errors) or '清单失败')

def _rewrite(text, base):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % urllib.parse.urljoin(base, m.group(2)), line))
        else:
            out.append(urllib.parse.urljoin(base, line))
    return re.sub(r'(?m)^#EXT-X-ENDLIST\s*$', '', '\n'.join(out) + '\n')

def _seg_expiring(text):
    now = time.time(); best = 0.0
    for m in re.finditer(r'(?<!\d)(1[6-9]\d{8}|20\d{8})(?!\d)', text or ''):
        v = int(m.group(1))
        if now < v < now + 86400 and (not best or v < best):
            best = v
    return bool(best and best - now < 25.0)

_states = {}
_state_locks = {}
def _st_of(vid):
    with _lock:
        st = _states.get(vid)
        if st is None:
            st = {'vid': vid, 'list_text': '', 'list_at': 0.0, 'target': 6.0,
                  'media': '', 'cooldown': 0.0}
            _states[vid] = st
            _state_locks[vid] = threading.Lock()
        return st

def _save(st, text, final):
    m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
    st['target'] = max(2.0, float(m.group(1))) if m else 6.0
    st['list_text'] = _rewrite(text, final)
    st['list_at'] = time.time()
    st['media'] = final

def _fetch_once_raw(st, force=False):
    vid = st['vid']
    if not force and st.get('media'):
        try:
            status, body, final = _fetch(st['media'], timeout=5)
            text = body.decode('utf-8', 'replace')
            if 200 <= status < 300 and '#EXTM3U' in text and '#EXT-X-STREAM-INF' not in text:
                if VAR[vid][2] and not _is_timeshift(final):
                    raise RuntimeError('清单非时移')
                _save(st, text, final)
                return True
        except Exception:
            pass
    if not force and time.time() < st.get('cooldown', 0):
        err = RuntimeError('cooldown'); err.status = 403; raise err
    urls = _ticket(vid, force=force)
    _status, text, final, _segs, _entry = _select_manifest(vid, urls)
    _save(st, text, final)
    return True

def _fetch_once(st, force=False):
    vid = st['vid']
    if not force:
        bad = _seg_expiring(st.get('list_text') or '')
        media = st.get('media')
        if media and not bad:
            try:
                status, _body, _final = _fetch(media, timeout=5)
                if status in (401, 403, 404):
                    bad = True
            except Exception:
                pass
        if bad and not _in_penalty(vid) and time.time() - _force_at.get(vid, 0) >= 3.0:
            _force_at[vid] = time.time()
            with _lock:
                _tickets.pop(vid, None)
            st['cooldown'] = 0.0; st['media'] = ''
            force = True
    try:
        return _fetch_once_raw(st, force=force)
    except Exception:
        if force:
            _penalize(vid); raise
        # 时移只签一次，不连打；实时对照照正式线强制换票一次。
        if VAR[vid][2]:
            _penalize(vid); raise
        if not _in_penalty(vid) and time.time() - _force_at.get(vid, 0) >= 3.0:
            _force_at[vid] = time.time()
            st['cooldown'] = 0.0; st['media'] = ''
            with _lock:
                _tickets.pop(vid, None)
            try:
                return _fetch_once_raw(st, force=True)
            except Exception:
                _penalize(vid); raise
        raise

def _playlist(vid):
    st = _st_of(vid)
    with _state_locks[vid]:
        if st['list_text'] and time.time() - st['list_at'] < max(4.0, st['target'] * 0.8):
            return st['list_text']
        age = time.time() - st['list_at'] if st['list_at'] else 999.0
        if st['list_text'] and age > max(45.0, st['target'] * 6):
            st['cooldown'] = 0.0
            if not _in_penalty(vid) and age < 90.0:
                with _lock:
                    _tickets.pop(vid, None)
                st['media'] = ''
                try:
                    _fetch_once(st, force=True)
                    _penalty.pop(vid, None)
                    return st['list_text']
                except Exception:
                    _penalize(vid)
            elif age >= 90.0:
                raise RuntimeError('ticket expired')
        try:
            _fetch_once(st)
            _penalty.pop(vid, None)
            return st['list_text']
        except Exception:
            pass
        st['cooldown'] = time.time() + 3.0
        if st['list_text']:
            return st['list_text']
        raise RuntimeError('list failed')

def _label(vid):
    _vid, cid, timeshift = VAR[vid]
    return CHANNELS[cid][0] + ('时移' if timeshift else '实时')

def _test_one(vid):
    t0 = time.time()
    row = '%s｜取票…' % _label(vid)
    try:
        urls = _sign(vid)
        ticket = '取票通 入口%d %s' % (len(urls), _host(urls[0]))
    except Exception as e:
        return '%s｜取票失败 %s｜清单-｜首分片-｜起播%.1f秒' % (
            _label(vid), str(e)[:80], time.time() - t0)
    try:
        status, _text, final, segs, _entry = _select_manifest(vid, urls)
        manifest = '清单%d %s 分片%d' % (status, _host(final), len(segs))
    except Exception as e:
        return '%s｜%s｜清单失败 %s｜首分片-｜起播%.1f秒' % (
            _label(vid), ticket, str(e)[:100], time.time() - t0)
    try:
        status, body, final = _fetch(segs[0], timeout=8, range_hdr='bytes=0-1023')
        seg = '首分片%d %s %d字节' % (status, _host(final), len(body))
        if status not in (200, 206):
            seg += ' 失败'
    except Exception as e:
        seg = '首分片失败 %s %s' % (_host(segs[0]), type(e).__name__)
    return '%s｜%s｜%s｜%s｜起播%.1f秒' % (
        _label(vid), ticket, manifest, seg, time.time() - t0)

def _run_report():
    try:
        for vid, _cid, _ts in VARIANTS:
            with _lock:
                _rows[vid] = '%s｜测中…' % _label(vid)
            row = _test_one(vid)
            with _lock:
                _rows[vid] = row
        with _lock:
            _note[0] = '测完：200只算取到，持续播放看电视10分钟'
    finally:
        with _lock:
            _report_running[0] = False

def _start_report():
    with _lock:
        if _report_running[0]:
            return
        _report_running[0] = True
        _note[0] = '测中：6条逐条测，稍后重进报告'
    threading.Thread(target=_run_report, daemon=True).start()

def _report_text():
    with _lock:
        note = _note[0]
        rows = [_rows.get(vid, '%s｜未测' % _label(vid)) for vid, _c, _t in VARIANTS]
    return ('时移探针1报告（时移晚约70～90秒）\n' + note + '\n' + '\n'.join(rows)
            + '\n关VPN先播湖南时移10分钟，再北京时移、东南时移对照；实时只作对照。')

_PORT = 0
_started = False
class _Handler(http.server.BaseHTTPRequestHandler):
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
        if len(parts) == 3 and parts[0] == 'relay' and parts[1] in VAR \
                and parts[2] == 'index.m3u8':
            try:
                return self._send(200, _playlist(parts[1]),
                                  'application/vnd.apple.mpegurl')
            except Exception as e:
                return self._send(502, 'relay failed %s' % e)
        return self._send(404, 'not found')
    do_HEAD = do_GET

def _start_relay():
    global _PORT, _started
    with _lock:
        if _started:
            return _PORT
        for port in range(18958, 18950, -1):
            try:
                srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), _Handler)
            except OSError:
                continue
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _PORT = port; _started = True
            return port
        return 0

def _cards():
    cards = []
    for vid, cid, timeshift in VARIANTS:
        name = CHANNELS[cid][0]
        cards.append({
            'vod_id': vid,
            'vod_name': '播放' + name + ('时移' if timeshift else '实时对照'),
            'vod_pic': '',
            'vod_remarks': '晚约70～90秒 先播10分钟' if timeshift else '实时对照',
        })
    cards.append({'vod_id': 'report', 'vod_name': '报告', 'vod_pic': '',
                  'vod_remarks': '测6条 取票/清单/首分片/起播'})
    return cards

_PLAY_URL = ('湖南时移$hnws_ts#湖南实时$hnws_live#北京时移$bjws_ts#北京实时$bjws_live'
             '#东南时移$fjdnhz_ts#东南实时$fjdnhz_live#报告$report')

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_start_relay, daemon=True).start()
    def getName(self):
        return '时移探针1'
    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'timeshift', 'type_name': '时移探针1'}],
                'list': _cards()}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}
    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        if vid == 'report':
            _start_report()
            name = '时移探针1报告'
            remarks = '时移晚约70～90秒'
            content = _report_text()
        else:
            name = _label(vid) if vid in VAR else '时移探针1'
            remarks = '晚约70～90秒 先播10分钟' if vid.endswith('_ts') else '实时对照'
            content = _report_text()
        return {'list': [{'vod_id': vid, 'vod_name': name, 'vod_pic': '',
                          'vod_remarks': remarks, 'vod_content': content,
                          'vod_play_from': '探针', 'vod_play_url': _PLAY_URL}]}
    def playerContent(self, flag, id, vipFlags=None):
        if id in VAR:
            port = _start_relay()
            if not port:
                return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': dict(HEADERS)}
            return {'parse': 0, 'format': 'm3u8',
                    'url': 'http://127.0.0.1:%d/relay/%s/index.m3u8' % (port, id),
                    'header': dict(HEADERS)}
        return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': dict(HEADERS)}
    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
