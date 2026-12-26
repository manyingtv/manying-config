# -*- coding: utf-8 -*-
"""回放探针7：东南/湖南/北京卫视回放版真播试。2026-12-26用户令单独探针。
bkliveinfo playbacktime=now-20取票（慢约75秒），清单+分片都本机中转（照ysp-live网关），uid头带但只取uid键、UA固定qqlive不被http_header覆盖，
本机中转拼清单（主备入口都试，票缓存110秒、75秒后台提前换票、子清单滚动重拉、清单窗口新鲜窗内复用、分片快过期提前换票、失败停签60秒，照正式直签），分片走本机中转带uid+Range转发、主备host互换重试，
player头qqlive+Referer。签名核心抄直签模块。点东南/湖南/北京回放版真播，报告一页。"""
from __future__ import annotations
import base64, http.server, json, os, re, struct, threading, time, urllib.error, urllib.parse, urllib.request, uuid
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass
HEADERS = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
CHANNELS = {'dnws': ('东南卫视', '2024061503', '600002484'),
            'hnws': ('湖南卫视', '2024054803', '600002475'),
            'bjws': ('北京卫视', '2024052703', '600002309')}
_state = {'note': '没播：点东南/湖南/北京回放版开始'}
_lock = threading.Lock()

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


def _sign(cid):
    name, channel_id, live_pid = CHANNELS[cid]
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
        'playbacktime':str(max(1, int(time.time()) - 20)),
    }
    url = 'https://bkliveinfo.ysp.cctv.cn/?' + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={'User-Agent':'qqlive','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read().decode())
    if int(data.get('iretcode', -1)) != 0:
        raise RuntimeError('iretcode=%s %s' % (data.get('iretcode'), data.get('errinfo','')))
    urls = []
    if data.get('playurl'):
        urls.append(data['playurl'])
    bu = data.get('backurl_list') or data.get('backurlList') or data.get('backurl')
    if isinstance(bu, list):
        for it in bu:
            urls.append(it if isinstance(it, str) else (it.get('url') or it.get('playurl') or ''))
    elif isinstance(bu, str):
        urls += [x for x in re.split(r'[;,]', bu) if x.strip()]
    urls = [u for u in dict.fromkeys(urls) if u and u.startswith('http')]
    hdrs = {}
    hh = data.get('http_header') or data.get('httpHeader') or {}
    if isinstance(hh, dict):
        for k, v in hh.items():
            if str(k).lower() == 'uid' and v:
                hdrs['uid'] = str(v)  # 只带uid，丢弃返回的user-agent等，UA固定qqlive
    if not urls:
        raise RuntimeError('no playurl')
    return urls, hdrs

TTL = 110.0
RENEW_AGE = 75.0
PENALTY = 60.0
_tickets = {}
_uid_by_gen = {}
_gen = [0]
_renewing = set()
_penalty = {}
_force_at = {}
def _in_penalty(cid):
    return time.time() < _penalty.get(cid, 0)
def _penalize(cid, secs=PENALTY):
    _penalty[cid] = time.time() + secs
def _renew(cid):
    try:
        _ticket(cid, renew=True)
    finally:
        with _lock:
            _renewing.discard(cid)
def _ticket(cid, force=False, renew=False):
    with _lock:
        hit = _tickets.get(cid)
        if hit and not force and not renew:
            age = time.time() - hit[2]
            if age < TTL:
                if age > RENEW_AGE and cid not in _renewing:
                    _renewing.add(cid)
                    threading.Thread(target=_renew, args=(cid,), daemon=True).start()
                return hit[0], hit[1], hit[3]
    try:
        urls, hdrs = _sign(cid)
    except Exception:
        _penalize(cid)
        with _lock:
            hit = _tickets.get(cid)
        if hit:
            return hit[0], hit[1], hit[3]
        raise
    with _lock:
        _gen[0] += 1
        gen = _gen[0]
        _tickets[cid] = (urls, hdrs, time.time(), gen)
        _uid_by_gen[gen] = hdrs.get('uid', '')
        _state['note'] = '%s回放取票通 入口%d %s 票%d' % (
            CHANNELS[cid][0], len(urls), '带uid' if hdrs.get('uid') else '无uid', gen)
    return urls, hdrs, gen

def _fetch(url, hdrs=None, timeout=8):
    # 照正式直签手动跟跳转；UA固定qqlive，不合并取票返回头
    current = url
    for _hop in range(4):
        h = dict(HEADERS)
        if hdrs and hdrs.get('uid'):
            h['uid'] = hdrs['uid']
        h['Accept'] = 'application/vnd.apple.mpegurl,application/json,*/*'
        h['Accept-Encoding'] = 'identity'
        req = urllib.request.Request(current, headers=h)
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(req, timeout=timeout) as r:
                status, location = r.status, r.headers.get('Location')
                body = r.read()
        except urllib.error.HTTPError as e:
            status = e.code
            location = e.headers.get('Location') if e.headers else None
            body = e.read()
        if status in (301, 302, 303, 307, 308) and location:
            current = urllib.parse.urljoin(current, location)
            continue
        return status, body, current
    return 0, b'', current

def _seg_url(cid, gen, port, url):
    enc = base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')
    return 'http://127.0.0.1:%d/seg/%s/%d/%s' % (port, cid, gen, enc)

def _rewrite(text, base, cid='', gen=0, port=0):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                lambda m: 'URI="%s"' % _seg_url(cid, gen, port, urllib.parse.urljoin(base, m.group(2))), line))
        else:
            out.append(_seg_url(cid, gen, port, urllib.parse.urljoin(base, line)))
    return re.sub(r'(?m)^#EXT-X-ENDLIST\s*$', '', '\n'.join(out) + '\n')

def _seg_expiring(st):
    txt = st.get('list_text') or ''
    now = time.time(); best = 0.0
    for m in re.finditer(r'(?<!\d)(1[6-9]\d{8}|20\d{8})(?!\d)', txt):
        v = int(m.group(1))
        if now < v < now + 86400 and (not best or v < best):
            best = v
    return bool(best and best - now < 25.0)

_state_by_cid = {}
_locks_by_cid = {}
def _st_of(cid):
    with _lock:
        st = _state_by_cid.get(cid)
        if st is None:
            st = {'cid': cid, 'list_text': '', 'list_at': 0.0, 'target': 6.0,
                  'media': '', 'cooldown': 0.0, 'gen': 0}
            _state_by_cid[cid] = st
            _locks_by_cid[cid] = threading.Lock()
        return st

def _save_list(st, text, final, gen=None):
    if gen:
        st['gen'] = gen
    m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
    st['target'] = max(2.0, float(m.group(1))) if m else 6.0
    st['list_text'] = _rewrite(text, final, st['cid'], st.get('gen', 0), _PORT)
    st['list_at'] = time.time()
    st['media'] = final
    with _lock:
        _state['note'] = '%s回放清单通 %s 分片中转带uid 续票版' % (
            CHANNELS[st['cid']][0], urllib.parse.urlparse(final).hostname)

def _fetch_once_raw(st, force=False):
    cid = st['cid']
    # 子清单滚动优先：同一子清单地址反复拉新窗口，不重签
    if not force and st.get('media'):
        try:
            _u = _uid_by_gen.get(st.get('gen', 0), '')
            status, body, final = _fetch(st['media'], {'uid': _u} if _u else None)
            text = body.decode('utf-8', 'replace')
            if 200 <= status < 300 and '#EXTM3U' in text \
                    and '#EXT-X-STREAM-INF' not in text:
                _save_list(st, text, final)
                return True
        except Exception:
            pass
    if not force and time.time() < st.get('cooldown', 0):
        err = RuntimeError('direct cooldown'); err.status = 403; raise err
    urls, hdrs, gen = _ticket(cid, force=force)
    last = ''
    for entry in urls:
        try:
            status, body, final = _fetch(entry, hdrs)
        except Exception as e:
            last = type(e).__name__; continue
        text = body.decode('utf-8', 'replace')
        if not 200 <= status < 300 or '#EXTM3U' not in text:
            last = '清单%d %s' % (status, urllib.parse.urlparse(entry).hostname); continue
        if '#EXT-X-STREAM-INF' in text:
            sub = ''
            lines = text.splitlines()
            for i, ln in enumerate(lines):
                if ln.startswith('#EXT-X-STREAM-INF') and i + 1 < len(lines):
                    cand = lines[i+1].strip()
                    if cand and not cand.startswith('#'):
                        sub = cand; break
            if not sub:
                last = '主清单无子清单'; continue
            try:
                status, body, final = _fetch(urllib.parse.urljoin(final, sub), hdrs)
            except Exception as e:
                last = type(e).__name__; continue
            text = body.decode('utf-8', 'replace')
            if not 200 <= status < 300 or '#EXTM3U' not in text \
                    or '#EXT-X-STREAM-INF' in text:
                last = '子清单%d' % status; continue
        _save_list(st, text, final, gen)
        return True
    err = RuntimeError(last or 'list failed'); raise err

def _fetch_once(st, force=False):
    cid = st['cid']
    if not force:
        bad = _seg_expiring(st)
        media = st.get('media')
        if media and not bad:
            try:
                _s, _b, _f = _fetch(media)
                if _s in (401, 403, 404):
                    bad = True
            except Exception:
                pass
        if bad and not _in_penalty(cid) \
                and time.time() - _force_at.get(cid, 0) >= 3.0:
            _force_at[cid] = time.time()
            with _lock:
                _tickets.pop(cid, None)
            st['cooldown'] = 0.0; st['media'] = ''
            force = True
    try:
        return _fetch_once_raw(st, force=force)
    except Exception:
        if force:
            _penalize(cid); raise
        if not _in_penalty(cid) and time.time() - _force_at.get(cid, 0) >= 3.0:
            _force_at[cid] = time.time()
            st['cooldown'] = 0.0; st['media'] = ''
            with _lock:
                _tickets.pop(cid, None)
            try:
                return _fetch_once_raw(st, force=True)
            except Exception:
                _penalize(cid); raise
        raise

def _playlist(cid, port):
    st = _st_of(cid)
    with _locks_by_cid[cid]:
        # 清单窗口拼：新鲜窗内复用上一份窗口，窗外滚动重拉子清单
        if st['list_text'] and time.time() - st['list_at'] < max(4.0, st['target'] * 0.8):
            return st['list_text']
        age = time.time() - st['list_at'] if st['list_at'] else 999.0
        if st['list_text'] and age > max(45.0, st['target'] * 6):
            st['cooldown'] = 0.0
            if not _in_penalty(cid) and age < 90.0:
                with _lock:
                    _tickets.pop(cid, None)
                st['media'] = ''
                try:
                    _fetch_once(st, force=True)
                    _penalty.pop(cid, None)
                    return st['list_text']
                except Exception:
                    _penalize(cid)
            elif age >= 90.0:
                raise RuntimeError('ticket expired')
        try:
            _fetch_once(st)
            _penalty.pop(cid, None)
            return st['list_text']
        except Exception:
            pass
        st['cooldown'] = 0.0
        if not _in_penalty(cid) and time.time() - _force_at.get(cid, 0) >= 3.0:
            _force_at[cid] = time.time()
            with _lock:
                _tickets.pop(cid, None)
            st['media'] = ''
            try:
                _fetch_once(st, force=True)
                _penalty.pop(cid, None)
                return st['list_text']
            except Exception:
                _penalize(cid)
        st['cooldown'] = time.time() + 3.0
        if st['list_text']:
            return st['list_text']
        with _lock:
            _state['note'] = '%s回放清单失败 续票版' % CHANNELS[cid][0]
        raise RuntimeError('list failed')


def _swap_host(url):
    if 'bktlivecloud' in url:
        return url.replace('bktlivecloud', 'tlivecloud', 1)
    if 'tlivecloud' in url:
        return url.replace('tlivecloud', 'bktlivecloud', 1)
    return ''

def _open_seg(url, uid, range_hdr):
    current = url
    for _hop in range(4):
        h = dict(HEADERS)
        h['Accept'] = '*/*'
        h['Accept-Encoding'] = 'identity'
        h['Connection'] = 'keep-alive'
        if uid:
            h['uid'] = uid
        if range_hdr:
            h['Range'] = range_hdr
        req = urllib.request.Request(current, headers=h)
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            r = opener.open(req, timeout=10)
        except urllib.error.HTTPError as e:
            loc = e.headers.get('Location') if e.headers else None
            if e.code in (301, 302, 303, 307, 308) and loc:
                current = urllib.parse.urljoin(current, loc)
                continue
            return e.code, e.headers, e
        loc = r.headers.get('Location')
        if r.status in (301, 302, 303, 307, 308) and loc:
            r.close()
            current = urllib.parse.urljoin(current, loc)
            continue
        return r.status, r.headers, r
    return 0, {}, None

def _serve_seg(handler, cid, gen, enc):
    pad = '=' * (-len(enc) % 4)
    url = base64.urlsafe_b64decode((enc + pad).encode()).decode()
    uid = _uid_by_gen.get(gen, '')
    range_hdr = handler.headers.get('Range')
    swapped = _swap_host(url)
    targets = [(url, uid, '主host')]
    if swapped:
        targets.append((swapped, uid, '备host救回'))
    if uid:
        targets.append((url, '', '主host无uid'))
        if swapped:
            targets.append((swapped, '', '备host无uid'))
    last = ''
    for turl, tuid, tag in targets:
        try:
            status, headers, resp = _open_seg(turl, tuid, range_hdr)
        except Exception as e:
            last = '%s %s' % (tag, type(e).__name__)
            continue
        if status not in (200, 206) or resp is None:
            last = '%s %d' % (tag, status)
            try:
                resp.close()
            except Exception:
                pass
            continue
        with _lock:
            _state['note'] = '%s回放分片通 %s %s %s' % (
                CHANNELS[cid][0], urllib.parse.urlparse(turl).hostname,
                tag, '带uid' if tuid else '无uid')
        handler.send_response(status)
        handler.send_header('Content-Type',
            headers.get('Content-Type', 'video/mp2t') if headers else 'video/mp2t')
        if headers:
            for k in ('Content-Length', 'Content-Range', 'Accept-Ranges'):
                v = headers.get(k)
                if v:
                    handler.send_header(k, v)
        handler.send_header('Cache-Control', 'no-cache')
        handler.end_headers()
        if handler.command != 'HEAD':
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                handler.wfile.write(chunk)
        resp.close()
        return
    with _lock:
        _state['note'] = '%s回放分片失败 %s 主备都试' % (CHANNELS[cid][0], last)
    handler._send(502, 'seg failed %s' % last)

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
        u = urllib.parse.urlparse(self.path)
        parts = [urllib.parse.unquote(x) for x in u.path.split('/') if x]
        if len(parts) == 3 and parts[0] == 'relay' and parts[1] in CHANNELS \
                and parts[2] == 'index.m3u8':
            try:
                return self._send(200, _playlist(parts[1], _PORT),
                                  'application/vnd.apple.mpegurl')
            except Exception as e:
                return self._send(502, 'relay failed %s' % e)
        if len(parts) == 4 and parts[0] == 'seg' and parts[1] in CHANNELS:
            try:
                return _serve_seg(self, parts[1], int(parts[2]), parts[3])
            except Exception as e:
                return self._send(502, 'seg relay failed %s' % e)
        return self._send(404, 'not found')
    do_HEAD = do_GET

def _start_relay():
    global _PORT, _started
    with _lock:
        if _started:
            return _PORT
        for port in range(18965, 18958, -1):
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
    with _lock:
        note = _state['note']
    return [
        {'vod_id': 'dnws', 'vod_name': '播放东南回放版', 'vod_pic': '',
         'vod_remarks': '慢约75秒 分片中转带uid 续票版'},
        {'vod_id': 'hnws', 'vod_name': '播放湖南回放版', 'vod_pic': '',
         'vod_remarks': '慢约75秒 分片中转带uid 续票版'},
        {'vod_id': 'bjws', 'vod_name': '播放北京回放版', 'vod_pic': '',
         'vod_remarks': '慢约75秒 分片中转带uid 续票版'},
        {'vod_id': 'report', 'vod_name': '报告', 'vod_pic': '',
         'vod_remarks': note},
    ]

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_start_relay, daemon=True).start()
    def getName(self):
        return '回放探针7'
    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'replay', 'type_name': '回放'}],
                'list': _cards()}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}
    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        with _lock:
            note = _state['note']
        name = CHANNELS.get(vid, ('回放报告',))[0]
        return {'list': [{'vod_id': vid, 'vod_name': name + '回放版',
                          'vod_pic': '', 'vod_remarks': note,
                          'vod_content': note, 'vod_play_from': '探针',
                          'vod_play_url': '东南回放版$dnws#湖南回放版$hnws#北京回放版$bjws#报告$report'}]}
    def playerContent(self, flag, id, vipFlags=None):
        if id in CHANNELS:
            port = _start_relay()
            return {'parse': 0, 'format': 'm3u8',
                    'url': 'http://127.0.0.1:%d/relay/%s/index.m3u8' % (port, id),
                    'header': dict(HEADERS)}
        with _lock:
            note = _state['note']
        return {'parse': 0, 'format': 'm3u8', 'url': '',
                'header': dict(HEADERS)}
    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
