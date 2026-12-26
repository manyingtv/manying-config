# -*- coding: utf-8 -*-
"""回放探针3：东南/湖南/北京卫视回放版真播试。2026-12-26用户令单独探针。
bkliveinfo playbacktime=now-20取票（慢约75秒），带取票返回http_header的uid头，
本机中转拼清单（主备入口都试），分片走中转带同票uid头，失败换备host重试，播放器连中转。
签名核心抄直签模块。点东南/湖南/北京回放版真播，报告看取票/清单/分片状态一页。"""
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
    supplied = data.get('http_header')
    if isinstance(supplied, dict):
        for k, v in supplied.items():
            if k.lower() in ('uid', 'user-agent') and isinstance(v, str) and v and v.isascii():
                hdrs[k] = v
    if not urls:
        raise RuntimeError('no playurl')
    return urls, hdrs

_tickets = {}
_ticket_hdrs = {}   # gen -> (cid, hdrs)：分片uid绑清单同票，不随重签漂移
_gen = [0]
def _ticket(cid, force=False):
    with _lock:
        hit = _tickets.get(cid)
        if hit and not force and time.time() - hit[2] < 100:
            return hit[0], hit[1], hit[3]
    urls, hdrs = _sign(cid)
    with _lock:
        _gen[0] += 1
        gen = _gen[0]
        _tickets[cid] = (urls, hdrs, time.time(), gen)
        _ticket_hdrs[gen] = (cid, dict(hdrs))
        while len(_ticket_hdrs) > 32:
            _ticket_hdrs.pop(min(_ticket_hdrs))
        _state['note'] = '%s回放取票通 入口%d uid头%s 票%d' % (
            CHANNELS[cid][0], len(urls),
            '有' if any(k.lower()=='uid' for k in hdrs) else '无', gen)
    return urls, hdrs, gen

def _bound_hdrs(cid, gen):
    # 按清单里带的票号取uid；票号缺失/已淘汰才回落现票
    try:
        gen = int(gen)
    except Exception:
        gen = 0
    with _lock:
        hit = _ticket_hdrs.get(gen)
        if hit and hit[0] == cid:
            return dict(hit[1]), gen
    return _ticket(cid)[1], 0

def _swap_host(url):
    # tlivecloud <-> bktlivecloud 备host互换，其余原样
    u = urllib.parse.urlparse(url)
    host = u.hostname or ''
    if host.startswith('tlivecloud'):
        host = 'bktlivecloud' + host[len('tlivecloud'):]
    elif host.startswith('bktlivecloud'):
        host = 'tlivecloud' + host[len('bktlivecloud'):]
    else:
        return url
    netloc = host + ((':%d' % u.port) if u.port else '')
    return urllib.parse.urlunparse(u._replace(netloc=netloc))

def _fetch(url, hdrs, timeout=8):
    h = dict(HEADERS); h.update(hdrs or {})
    h['Accept'] = 'application/vnd.apple.mpegurl,*/*'
    h['Accept-Encoding'] = 'identity'
    h['Connection'] = 'keep-alive'
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.read(2048), url

_list_cache = {}
def _playlist(cid, port):
    with _lock:
        hit = _list_cache.get(cid)
        if hit and time.time() - hit[1] < 3:
            return hit[0]
    last = ''
    for attempt in range(2):
        urls, hdrs, gen = _ticket(cid, force=bool(attempt))
        for entry in urls:
            try:
                status, body, final = _fetch(entry, hdrs)
            except Exception as e:
                last = type(e).__name__; continue
            text = body.decode('utf-8', 'replace')
            if status != 200 or '#EXTM3U' not in text:
                last = '清单%d %s' % (status, urllib.parse.urlparse(entry).hostname); continue
            if '#EXT-X-STREAM-INF' in text:
                lines = text.splitlines(); sub = ''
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
                if status != 200 or '#EXTM3U' not in text:
                    last = '子清单%d' % status; continue
            out = []
            for raw in text.splitlines():
                line = raw.strip()
                if not line:
                    continue
                if line.startswith('#'):
                    out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                        lambda m: 'URI="http://127.0.0.1:%d/seg/%s?g=%d&u=%s"' % (
                            port, cid, gen, urllib.parse.quote(
                                urllib.parse.urljoin(final, m.group(2)), safe='')), line))
                else:
                    out.append('http://127.0.0.1:%d/seg/%s?g=%d&u=%s' % (
                        port, cid, gen, urllib.parse.quote(
                            urllib.parse.urljoin(final, line), safe='')))
            text = '\n'.join(out) + '\n'
            with _lock:
                _list_cache[cid] = (text, time.time())
                _state['note'] = '%s回放清单通 %s 分片带同票uid票%d' % (
                    CHANNELS[cid][0], urllib.parse.urlparse(final).hostname, gen)
            return text
    with _lock:
        _state['note'] = '%s回放清单失败 %s' % (CHANNELS[cid][0], last)
    raise RuntimeError(last or 'list failed')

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
        if len(parts) == 2 and parts[0] == 'seg' and parts[1] in CHANNELS:
            target = (urllib.parse.parse_qs(u.query).get('u') or [''])[0]
            if not target.startswith('http'):
                return self._send(404, 'bad seg')
            qs = urllib.parse.parse_qs(u.query)
            try:
                hdrs, gen = _bound_hdrs(parts[1], (qs.get('g') or [''])[0])
                h = dict(HEADERS); h.update(hdrs or {})
                h['Accept'] = '*/*'
                h['Accept-Encoding'] = 'identity'
                h['Connection'] = 'keep-alive'
                alt = _swap_host(target)
                tries = [target] + ([alt] if alt != target else [])
                last = None
                for i, cand in enumerate(tries):
                    try:
                        req = urllib.request.Request(cand, headers=h)
                        with urllib.request.urlopen(req, timeout=15) as r:
                            data = r.read()
                        with _lock:
                            _state['note'] = '%s回放分片通 %d字节 %s%s 同票uid票%s' % (
                                CHANNELS[parts[1]][0], len(data),
                                urllib.parse.urlparse(cand).hostname,
                                ' 备host救回' if i else '', gen or '回落')
                        return self._send(200, data, 'video/MP2T')
                    except Exception as e:
                        last = e
                raise last
            except Exception as e:
                code = getattr(e, 'code', 0)
                with _lock:
                    _state['note'] = '%s回放分片失败 %s %s 主备都试' % (
                        CHANNELS[parts[1]][0], code or type(e).__name__,
                        urllib.parse.urlparse(target).hostname)
                return self._send(502, 'seg failed')
        return self._send(404, 'not found')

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
         'vod_remarks': '慢约75秒 带uid中转'},
        {'vod_id': 'hnws', 'vod_name': '播放湖南回放版', 'vod_pic': '',
         'vod_remarks': '慢约75秒 带uid中转'},
        {'vod_id': 'bjws', 'vod_name': '播放北京回放版', 'vod_pic': '',
         'vod_remarks': '慢约75秒 带uid中转'},
        {'vod_id': 'report', 'vod_name': '报告', 'vod_pic': '',
         'vod_remarks': note},
    ]

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_start_relay, daemon=True).start()
    def getName(self):
        return '回放探针3'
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
