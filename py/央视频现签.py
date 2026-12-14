# -*- coding: utf-8 -*-
"""
央视频现签探针：63 台公开频道，点台现签官方地址。
"""
import base64, hashlib, json, os, struct, time, urllib.parse, urllib.request, uuid

PLATFORM = 4330403
APP_VERSION = 'V8.22.1035.3031'
CKEY_TEA_KEY = bytes.fromhex('59b2f7cf725ef43c34fdd7c123411ed3')
GUARD_TEA_KEY = bytes.fromhex('110DBEC10C23E7D2E56A1CAD6914EF1B')
CKEY_XOR = bytes([0x84,0x2e,0xed,0x08,0xf0,0x66,0xe6,0xea,0x48,0xb4,0xca,0xa9,0x91,0xed,0x6f,0xf3])
GUARD_XOR = bytes([0xb3,0xc9,0x53,0xa0,0x69,0x13,0xad,0x4d])
H264 = base64.b64encode(b'H(30:1080,60:1080|30:1080,60:1080)').decode()

def u32(v): return v & 0xffffffff

def tea_block(block, key):
    y, z = struct.unpack('>II', block)
    k = struct.unpack('>IIII', key)
    s = 0
    for _ in range(16):
        s = u32(s + 0x9e3779b9)
        y = u32(y + u32(u32((z << 4) + k[0]) ^ u32(z + s) ^ u32((z >> 5) + k[1])))
        z = u32(z + u32(u32((y << 4) + k[2]) ^ u32(y + s) ^ u32((y >> 5) + k[3])))
    return struct.pack('>II', y, z)

def checksum(buf):
    v = 0
    for b in buf:
        v = ((0x83 * v) + b) & 0x7fffffff
    return v

def tea_packet(inp, key):
    pad = (8 - ((len(inp) + 10) % 8)) % 8
    plain = bytes([(os.urandom(1)[0] & 0xf8) | pad]) + os.urandom(pad) + os.urandom(2) + inp + b'\x00' * 7
    out = b''; pp = b'\x00' * 8; pc = b'\x00' * 8
    for off in range(0, len(plain), 8):
        src = plain[off:off+8]
        mixed = bytes(a ^ b for a, b in zip(src, pc))
        enc = tea_block(mixed, key)
        cipher = bytes(a ^ b for a, b in zip(enc, pp))
        out += cipher; pp = mixed; pc = cipher
    return out

def lp(v):
    d = v if isinstance(v, bytes) else str(v).encode()
    return struct.pack('>H', len(d)) + d

def guard(ts, guid):
    body = struct.pack('>I', ts) + lp(guid[-5:]) + lp('null'[-5:]) + lp('null'[-5:]) + lp('-1')
    plain = lp(body)
    enc = bytearray(tea_packet(plain, GUARD_TEA_KEY) + struct.pack('>I', checksum(plain)))
    for i in range(len(enc)): enc[i] ^= GUARD_XOR[i & 7]
    return bytes(enc).hex().upper()

def ckey(channel_id):
    ts = int(time.time())
    guid = os.urandom(16).hex()
    uid = os.urandom(4).hex().upper()
    body = (bytes.fromhex('0000004200000004000004d2') + struct.pack('>I', PLATFORM)
            + struct.pack('>I', 0) + struct.pack('>I', ts)
            + lp('dcgh') + lp('_zj1A5Gh6QYcxWjIUGos2w==') + lp(APP_VERSION)
            + lp(channel_id) + lp(guid) + struct.pack('>I', 1) + struct.pack('>I', 1)
            + lp(uid) + lp('nil') + lp('57eab0c4-2c58-44c6-8ae9-dd2757525dc5')
            + lp('nil') + lp('v0.1.000') + lp('com.cctv.yangshipin.app.iphone')
            + lp(str(PLATFORM)) + lp('ex_json_bus') + lp('ex_json_vs') + lp(guard(ts, guid)))
    packet = bytearray(struct.pack('>H', len(body)) + body)
    struct.pack_into('>I', packet, 18, checksum(bytes(packet)))
    enc = bytearray(tea_packet(bytes(packet), CKEY_TEA_KEY) + struct.pack('>I', checksum(bytes(packet))))
    for i in range(len(enc)): enc[i] ^= CKEY_XOR[i & 15]
    b64 = base64.b64encode(bytes(enc)).decode().replace('+', '_').replace('/', '-').rstrip('=')
    return '--01' + b64, guid, ts, str(uuid.uuid4()).upper() + '_' + str(PLATFORM)

def play_url(channel_id, live_pid, defn='fhd'):
    ck, guid, ts, flow = ckey(channel_id)
    q = {
        'atime':'120','livepid':live_pid,'cnlid':channel_id,'appVer':APP_VERSION,
        'app_version':'300090','caplv':'1','cmd':'2','defn':defn,'device':'iPhone',
        'encryptVer':'4.2','getpreviewinfo':'0','hevclv':'0','lang':'zh-Hans_CN',
        'livequeue':'0','logintype':'1','nettype':'1','newnettype':'1',
        'newplatform':str(PLATFORM),'platform':str(PLATFORM),'sdtfrom':'v3021',
        'spacode':'23','spaudio':'1','spdemuxer':'6','spdrm':'2','spdynamicrange':'1',
        'spflv':'1','spflvaudio':'1','sphdrfps':'60','sphttps':'1','spvcode':H264,
        'spvideo':'4','stream':'1','system':'1','sysver':'ios18.2.1','uhd_flag':'0',
        'cKey':ck,'guid':guid,'fntick':str(ts),'flowid':flow,'playbacktime':'0',
    }
    url = 'https://bkliveinfo.ysp.cctv.cn/?' + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={'User-Agent':'qqlive','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read().decode())
    return data


CHANNELS = [('cctv1', 'CCTV1综合', '2024078201', '600001859', ''), ('cctv2', 'CCTV2财经', '2024075401', '600001800', ''), ('cctv3', 'CCTV3综艺', '2024068501', '600001801', ''), ('cctv4', 'CCTV4中文国际', '2029797101', '600001814', ''), ('cctv5', 'CCTV5体育', '2024078401', '600001818', ''), ('cctv5p', 'CCTV5+体育赛事', '2024078001', '600001817', ''), ('cctv6', 'CCTV6电影', '2013693901', '600108442', ''), ('cctv7', 'CCTV7国防军事', '2024072001', '600004092', ''), ('cctv8', 'CCTV8电视剧', '2029793001', '600001803', ''), ('cctv9', 'CCTV9纪录', '2024078601', '600004078', ''), ('cctv10', 'CCTV10科教', '2024078701', '600001805', ''), ('cctv11', 'CCTV11戏曲', '2027248701', '600001806', ''), ('cctv12', 'CCTV12社会与法', '2027248801', '600001807', ''), ('cctv13', 'CCTV13新闻', '2029797201', '600001811', ''), ('cctv14', 'CCTV14少儿', '2027248901', '600001809', ''), ('cctv15', 'CCTV15音乐', '2027249001', '600001815', ''), ('cctv16', 'CCTV16奥林匹克', '2027249101', '600098637', ''), ('cctv164k', 'CCTV16 4K', '2027249301', '600099502', ''), ('cctv17', 'CCTV17农业农村', '2027249401', '600001810', ''), ('cctv4k', 'CCTV4K超高清', '2029810301', '600002264', ''), ('cctv8k', 'CCTV8K超高清', '2026774101', '600156816', ''), ('cgtn', 'CGTN', '2024181701', '600014550', ''), ('cgtnfy', 'CGTN法语', '2024181801', '600084704', ''), ('cgtney', 'CGTN俄语', '2024181901', '600084758', ''), ('cgtnalby', 'CGTN阿拉伯语', '2024182001', '600084782', ''), ('cgtnxby', 'CGTN西班牙语', '2024182101', '600084744', ''), ('cgtnwyjl', 'CGTN纪录', '2024182301', '600084781', ''), ('cctvfyjc', 'CCTV风云剧场', '2025637103', '600099658', 'shd'), ('cctvdyjc', 'CCTV第一剧场', '2026874203', '600099655', 'shd'), ('cctvhjjc', 'CCTV怀旧剧场', '2026874303', '600099620', 'shd'), ('bjws', '北京卫视', '2024052703', '600002309', ''), ('jsws', '江苏卫视', '2024171103', '600002521', ''), ('dfws', '东方卫视', '2024054503', '600002483', ''), ('zjws', '浙江卫视', '2024054703', '600002520', ''), ('hnws', '湖南卫视', '2024054803', '600002475', ''), ('hbws', '湖北卫视', '2024171203', '600002508', ''), ('gdws', '广东卫视', '2024060903', '600002485', ''), ('gxws', '广西卫视', '2024060703', '600002509', ''), ('hljws', '黑龙江卫视', '2029797003', '600002498', ''), ('hnws2', '海南卫视', '2024055603', '600002506', ''), ('cqws', '重庆卫视', '2024061103', '600002531', ''), ('szws', '深圳卫视', '2024061303', '600002481', ''), ('scws', '四川卫视', '2024061403', '600002516', ''), ('henanws', '河南卫视', '2029797303', '600002525', ''), ('fjdnhz', '东南卫视', '2024061503', '600002484', ''), ('gzhws', '贵州卫视', '2024061603', '600002490', ''), ('jxws', '江西卫视', '2024061703', '600002503', ''), ('lnws', '辽宁卫视', '2024171303', '600002505', ''), ('ahws', '安徽卫视', '2024171403', '600002532', ''), ('hbws2', '河北卫视', '2024171503', '600002493', ''), ('sdws', '山东卫视', '2029787903', '600002513', ''), ('tjws', '天津卫视', '2019927003', '600152137', ''), ('jlws', '吉林卫视', '2025561503', '600190405', ''), ('shanxiws', '陕西卫视', '2029795103', '600190400', ''), ('nxws', '宁夏卫视', '2025608503', '600190737', ''), ('nmgws', '内蒙古卫视', '2025561203', '600190401', ''), ('ynws', '云南卫视', '2025561303', '600190402', ''), ('shanxiws2', '山西卫视', '2025560803', '600190407', ''), ('qhws', '青海卫视', '2025559103', '600190406', ''), ('xzws', '西藏卫视', '2025558003', '600190403', ''), ('cetv1', 'CETV1', '2022823801', '600171827', ''), ('gxpd', '国学频道', '2029360403', '600213139', ''), ('xjws', '新疆卫视', '2019927403', '600152138', '')]

def _resolve(cid):
    for row in CHANNELS:
        if row[0] == cid:
            defn = row[4] if len(row) > 4 and row[4] else 'fhd'
            data = play_url(row[2], row[3], defn)
            if int(data.get('iretcode', -1)) == 0 and data.get('playurl'):
                return data['playurl']
            return ''
    return ''

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

class Spider(_BaseSpider):
    def init(self, extend=''):
        pass

    def getName(self):
        return '央视频现签'

    def homeContent(self, filter=False):
        classes = [{'type_id': 'ysp', 'type_name': '央视频'}]
        lst = [{'vod_id': r[0], 'vod_name': r[1], 'vod_pic': '', 'vod_remarks': '现签'} for r in CHANNELS]
        return {'class': classes, 'list': lst}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = [{'vod_id': r[0], 'vod_name': r[1], 'vod_pic': '', 'vod_remarks': '现签'} for r in CHANNELS]
        return {'list': lst, 'page': 1, 'pagecount': 1, 'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        cid = ids[0] if ids else ''
        name = cid
        for r in CHANNELS:
            if r[0] == cid:
                name = r[1]
        return {'list': [{'vod_id': cid, 'vod_name': name, 'vod_pic': '',
                          'vod_play_from': '央视频', 'vod_play_url': '播放$' + cid}]}

    def playerContent(self, flag, id, vipFlags=None):
        url = _resolve(id)
        return {'parse': 0, 'url': url, 'header': {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}}

    def searchContent(self, key, quick=False, pg=1):
        lst = [{'vod_id': r[0], 'vod_name': r[1], 'vod_pic': '', 'vod_remarks': '现签'}
               for r in CHANNELS if key in r[1]]
        return {'list': lst}
