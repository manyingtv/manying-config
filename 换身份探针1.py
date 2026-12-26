# -*- coding: utf-8 -*-
"""换身份探针1：湖南卫视直签换guid试。2026-12-26用户令单独探针。
点「测换身份」：现身份取票测清单+分片，换新guid重签再测，
403自动换身份重试一次。点「播放换身份版」真播新票。
2026-12-26加回放卡：playbacktime=当前-20秒取票真播（实际慢约75秒），报告带回放一行。"""
from __future__ import annotations
import base64, json, os, re, struct, threading, time, urllib.error, urllib.parse, urllib.request, uuid
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass
HEADERS = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
CID, PID = '2024054803', '600002475'   # 湖南卫视
BJ_CID, BJ_PID = '2024052703', '600002309'   # 北京卫视
_lock = threading.Lock()
_state = {'running': False, 'report': '没测：点「测换身份」开始', 'play_url': '', 'replay_url': '', 'bj_replay_url': ''}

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

def _ysp_play_url(channel_id, live_pid, defn='fhd', playbacktime='0'):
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
        'cKey':ck,'guid':guid,'fntick':str(ts),'flowid':flow,'playbacktime':str(playbacktime),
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



def _fetch(url, timeout=10, max_bytes=262144):
    req = urllib.request.Request(url, headers=dict(HEADERS))
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(max_bytes), r.geturl(), time.time() - t0, ''
    except urllib.error.HTTPError as e:
        return e.code, b'', url, time.time() - t0, 'HTTP%d' % e.code
    except Exception as e:
        return 0, b'', url, time.time() - t0, type(e).__name__


def _test_url(url):
    """清单+首分片，子清单跟一层。回(状态码, 说明)"""
    st, body, final, dt, err = _fetch(url)
    if st != 200:
        return st, '清单%s %.1fs' % (err or st, dt)
    txt = body.decode('utf-8', 'ignore')
    if '#EXTM3U' not in txt:
        return st, '清单200非m3u8 %.1fs' % dt
    lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith('#')]
    if not lines:
        return st, '清单200无分片 %.1fs' % dt
    seg = urllib.parse.urljoin(final, lines[0])
    if '.m3u8' in seg:
        return _test_url(seg)
    st2, b2, _f, dt2, err2 = _fetch(seg, max_bytes=65536)
    if st2 == 200 and len(b2) > 1000:
        return 200, '清单+分片200 %.1fs+%.1fs %d字节' % (dt, dt2, len(b2))
    return st2, '清单200 分片%s %.1fs' % (err2 or st2, dt2)


def _sign_and_test(label, lines, playbacktime='0'):
    t0 = time.time()
    try:
        data = _ysp_play_url(CID, PID, playbacktime=playbacktime)
    except Exception as e:
        lines.append('%s 取票失败 %s %.1fs' % (label, type(e).__name__, time.time() - t0))
        return 0, ''
    url = _ysp_pick_playurl(data)
    if not url:
        lines.append('%s 取票无地址 %.1fs' % (label, time.time() - t0))
        return 0, ''
    host = urllib.parse.urlparse(url).hostname or ''
    st, desc = _test_url(url)
    lines.append('%s %s %s' % (label, host, desc))
    return st, url


def _run():
    lines = ['湖南卫视换身份探针 %s' % time.strftime('%H:%M:%S')]
    try:
        st1, url1 = _sign_and_test('现身份', lines)
        st2, url2 = _sign_and_test('换新guid', lines)
        if st1 == 403 or st2 == 403:
            st3, url3 = _sign_and_test('403自动换重试', lines)
            lines.append('结论：403触发自动换，重试%s' % ('通' if st3 == 200 else '仍不通'))
            if url3:
                _state['play_url'] = url3
        else:
            lines.append('结论：没碰到403，现身份%s 换身份%s' % (
                '通' if st1 == 200 else '不通', '通' if st2 == 200 else '不通'))
        if url2:
            _state['play_url'] = url2
        _str, urlr = _sign_and_test('回放now-20', lines, playbacktime=str(int(time.time()) - 20))
        if urlr:
            _state['replay_url'] = urlr
    except Exception as e:
        lines.append('探针异常 %s: %s' % (type(e).__name__, e))
    with _lock:
        _state['report'] = '\n'.join(lines)
        _state['running'] = False


def _start():
    with _lock:
        if _state['running']:
            return
        _state['running'] = True
        _state['report'] = '测中…等几秒重进详情'
    threading.Thread(target=_run, daemon=True).start()


def _cards():
    return [{'vod_id': 'test', 'vod_name': '测换身份', 'vod_pic': '',
             'vod_remarks': '湖南卫视现身份/换guid/403重试'},
            {'vod_id': 'play', 'vod_name': '播放换身份版', 'vod_pic': '',
             'vod_remarks': '新票真播湖南卫视'},
            {'vod_id': 'replay', 'vod_name': '播放回放版', 'vod_pic': '',
             'vod_remarks': '慢约75秒回放真播湖南卫视'},
            {'vod_id': 'bjreplay', 'vod_name': '播放北京回放版', 'vod_pic': '',
             'vod_remarks': '慢约75秒回放真播北京卫视'},
            {'vod_id': 'report', 'vod_name': '报告', 'vod_pic': '',
             'vod_remarks': '看结果'}]


class Spider(_BaseSpider):
    def init(self, extend=''):
        pass

    def getName(self):
        return '换身份探针1'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'idprobe', 'type_name': '换身份探针'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        if vid == 'test':
            _start()
        txt = _state['report']
        return {'list': [{'vod_id': vid, 'vod_name': '湖南卫视换身份',
                          'vod_pic': '', 'vod_remarks': txt.splitlines()[0],
                          'vod_content': txt, 'vod_play_from': '探针',
                          'vod_play_url': '湖南卫视换身份版$play#湖南卫视回放版$replay#北京卫视回放版$bjreplay'}]}

    def playerContent(self, flag, id, vipFlags=None):
        if id == 'bjreplay':
            url = _state.get('bj_replay_url') or ''
            if not url:
                try:
                    url = _ysp_pick_playurl(_ysp_play_url(
                        BJ_CID, BJ_PID, playbacktime=str(int(time.time()) - 20)))
                    _state['bj_replay_url'] = url
                except Exception:
                    url = ''
            return {'parse': 0, 'format': 'm3u8', 'url': url,
                    'header': dict(HEADERS)}
        if id == 'replay':
            url = _state.get('replay_url') or ''
            if not url:
                try:
                    url = _ysp_pick_playurl(_ysp_play_url(
                        CID, PID, playbacktime=str(int(time.time()) - 20)))
                    _state['replay_url'] = url
                except Exception:
                    url = ''
            return {'parse': 0, 'format': 'm3u8', 'url': url,
                    'header': dict(HEADERS)}
        url = _state.get('play_url') or ''
        if not url:
            try:
                url = _ysp_pick_playurl(_ysp_play_url(CID, PID))
                _state['play_url'] = url
            except Exception:
                url = ''
        return {'parse': 0, 'format': 'm3u8', 'url': url,
                'header': dict(HEADERS)}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
