# -*- coding: utf-8 -*-
"""
现签探针：央视频现签/清单/本地中转/分片四步一次测全。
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


def _ysp_resolve(cid):
    global _playurl
    if _playurl:
        return _playurl
    try:
        data=_ysp_play_url('2024078201','600001859','fhd')
        if int(data.get('iretcode',-1))==0:
            _playurl=data.get('playurl','')
            return _playurl
    except Exception:
        pass
    return ''

_RELAY_PORT = 18978
_relay_started = False
_relay_lock = threading.Lock()


def _relay_b64e(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip('=')


def _relay_b64d(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode()


def _relay_local(url):
    return 'http://127.0.0.1:%d/seg?u=%s' % (_RELAY_PORT, _relay_b64e(url))


def _relay_rewrite(text, base_url):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith('#'):
            def _sub(m):
                return 'URI="%s"' % _relay_local(
                    urllib.parse.urljoin(base_url, m.group(1)))
            out.append(re.sub(r'URI="([^"]+)"', _sub, s))
        else:
            out.append(_relay_local(urllib.parse.urljoin(base_url, s)))
    return '\n'.join(out) + '\n'


def _relay_fetch(url, timeout=10):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'qqlive',
        'Referer': 'https://live.cctv.cn/',
        'Accept': 'application/vnd.apple.mpegurl,application/json,*/*'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get('Content-Type', ''), r.geturl()


class _RelayHandler(_relay_http.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path.startswith('/ysp/'):
                cid = parsed.path[5:].split('.')[0]
                url = _ysp_resolve(cid)
                if not url:
                    return self._send(502, 'sign failed', 'text/plain')
                data, _ct, final = _relay_fetch(url)
                text = data.decode('utf-8', 'ignore')
                if '#EXTM3U' not in text:
                    return self._send(502, 'not playlist', 'text/plain')
                return self._send(200, _relay_rewrite(text, final),
                                  'application/vnd.apple.mpegurl')
            if parsed.path == '/seg':
                qs = urllib.parse.parse_qs(parsed.query)
                url = _relay_b64d(qs.get('u', [''])[0])
                if not url.startswith(('http://', 'https://')):
                    return self._send(400, 'bad url', 'text/plain')
                data, ct, final = _relay_fetch(url, timeout=15)
                head = data[:64].decode('utf-8', 'ignore')
                if '#EXTM3U' in head or '.m3u8' in final.split('?')[0]:
                    text = data.decode('utf-8', 'ignore')
                    if '#EXTM3U' in text:
                        return self._send(
                            200, _relay_rewrite(text, final),
                            'application/vnd.apple.mpegurl')
                return self._send(200, data, ct or 'video/MP2T')
            return self._send(404, 'not found', 'text/plain')
        except Exception:
            try:
                self._send(502, 'relay failed', 'text/plain')
            except Exception:
                pass


def _relay_start():
    global _relay_started
    with _relay_lock:
        if _relay_started:
            return
        _relay_started = True
    try:
        srv = _relay_http.ThreadingHTTPServer(
            ('127.0.0.1', _RELAY_PORT), _RelayHandler)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except Exception:
        pass


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


_results = []
_done = False
_lock = threading.Lock()
_playurl = ''

def _add(name, text):
    with _lock:
        _results.append((name, text))

def _fetch(url, timeout=10, headers=None):
    h=headers or {'User-Agent':'qqlive','Referer':'https://live.cctv.cn/','Accept':'application/vnd.apple.mpegurl,application/json,*/*'}
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(), r.geturl()

def _ecode(e):
    return str(getattr(e,'code',type(e).__name__))

_BROWSER_UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'

def _host_head(url):
    try:
        return (urllib.parse.urlparse(url).hostname or '?').split('.')[0]
    except Exception:
        return '?'

def _run():
    global _done, _playurl
    t0=time.time(); urls=[]
    try:
        data=_ysp_play_url('2024078201','600001859','fhd')
        if int(data.get('iretcode',-1))==0 and data.get('playurl'):
            _playurl=data['playurl']; urls=[('主',_playurl)]
            backs=data.get('backurl_list') or data.get('backurlList') or data.get('backurl') or []
            if isinstance(backs,str): backs=backs.replace(';',',').split(',')
            for i,b in enumerate(backs,1):
                u=b if isinstance(b,str) else (b.get('url') or b.get('playurl') or '')
                if u and u not in [x[1] for x in urls]: urls.append(('备%d'%i,u))
            _add('1现签','200 %.1fs 共%d线'%(time.time()-t0,len(urls)))
        else:
            _add('1现签','%s 现签'%data.get('iretcode'))
    except Exception as e:
        _add('1现签','%s 现签'%_ecode(e))
    seg_url=''
    for label,url in urls:
        name='%s %s'%(label,_host_head(url))
        try:
            st,raw,final=_fetch(url)
            text=raw.decode('utf-8','ignore')
            lines=[l.strip() for l in text.splitlines() if l.strip()]
            segs=[l for l in lines if not l.startswith('#')]
            if segs and not seg_url: seg_url=urllib.parse.urljoin(final,segs[0])
            _add(name,'%s %s %d行'%(st,label,len(lines)))
        except Exception as e:
            _add(name,'%s %s'%(_ecode(e),label))
    _relay_start(); time.sleep(0.5)
    try:
        st,raw,final=_fetch('http://127.0.0.1:18978/ysp/cctv1.m3u8',timeout=20)
        segs=[l.strip() for l in raw.decode('utf-8','ignore').splitlines() if l.strip() and not l.strip().startswith('#')]
        _add('3中转','%s %d分片'%(st,len(segs)))
    except Exception as e:
        _add('3中转','%s 中转'%_ecode(e))
    if seg_url:
        try:
            st,raw,final=_fetch(seg_url,timeout=15)
            _add('4分片','%s %d字节'%(st,len(raw)))
        except Exception as e:
            _add('4分片','%s 分片'%_ecode(e))
    else:
        _add('4分片','0 无分片')
    _done=True

def _cards():
    with _lock:
        items=list(_results)
    cards=[]
    if not items:
        cards.append({'vod_id':'wait','vod_name':'探针测试中','vod_pic':'','vod_remarks':'等刷新'})
    for i,(n,t) in enumerate(items):
        cards.append({'vod_id':'r%d'%i,'vod_name':n,'vod_pic':'','vod_remarks':t})
    if _done:
        cards.append({'vod_id':'done','vod_name':'测完','vod_pic':'','vod_remarks':'完 截图'})
    return cards

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object): pass

class Spider(_BaseSpider):
    def init(self, extend=''):
        _relay_start()
        threading.Thread(target=_run,daemon=True).start()
    def getName(self):
        return '现签探针'
    def homeContent(self, filter=False):
        return {'class':[{'type_id':'probe','type_name':'探针结果'}],'list':_cards()}
    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        lst=_cards()
        return {'list':lst,'page':1,'pagecount':1,'limit':len(lst),'total':len(lst)}
    def detailContent(self, ids):
        cid=ids[0] if ids else ''
        return {'list':[{'vod_id':cid,'vod_name':'探针','vod_pic':'','vod_play_from':'探针','vod_play_url':'播放$'+str(cid)}]}
    def playerContent(self, flag, id, vipFlags=None):
        return {'parse':0,'url':'http://127.0.0.1:18978/ysp/cctv1.m3u8','header':{'User-Agent':'qqlive'}}
    def searchContent(self, key, quick=False, pg=1):
        return {'list':_cards()}
