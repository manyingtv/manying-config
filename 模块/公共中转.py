# 调度版可用中转：照93「exec 前注册 sys.modules（活 globals）」口径，本模块
# 不自注册、不覆盖、不做快照副本；cast26 的 dataclass/Resolver 依赖
# sys.modules[cls.__module__] 反查，任何自注册垫片都会让 CCTV 投屏 502
# 而 df 台照常能播。替换仓库 模块/公共中转.py 后必须重启壳（调度有内存缓存）。
# 加固：relay 清单取票异步化，请求线程最多等2.5秒，杜绝转圈连接超时。
"""公共中转模块：央视投屏26+直签中转、青岛/深圳/广西/广电云本机中转。
从93央卫浙54底子拆出，调度加载后起本机服务，坏了只换本文件。
接口 start() 起服务，play_url(sid) 回本机中转地址，channels() 台表。"""
from __future__ import annotations
# 照93：调度exec前注册sys.modules（活globals），本模块不自注册覆盖。
# 9版两处自注册垫片把调度注册的模块换成快照副本，dataclass/cast类
# 在sys.modules里找不到，是调度版CCTV投屏独坏、df台能播的差异点。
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
_zj_NINGBO_PAGE = 'https://www.ncmc.nbtv.cn/gbds/folder8458/NBTV%d/index.shtml'

_zj_NINGBO_PLAYER_HOST = 'web.ncmc.nbtv.cn'

_zj_NINGBO_SIGN_URL = 'https://em.chinamcloud.com/player/encryptUrl'

_zj_NINGBO_MEDIA_HOST = 'liveplay8.nbtv.cn'

_zj_HANGZHOU_API = 'https://mapi.hoolo.tv/api/v1/channel_detail.php'

_zj_HANGZHOU_REFERER = 'https://tv.hoolo.tv/'

_zj_QKAN_PLAY_API = 'https://www.qukanvideo.com/h5/channel/view/item/AntiTheft/playUrl'

_zj_QKAN_DETAIL_API = 'https://www.qukanvideo.com/h5/w/detail'

_zj_SHAOXING_API = 'https://app.shaoxing.com.cn/video/player/'

_zj_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_zj_TIMEOUT = 8

_zj_CHANNELS = [
    ('nb1', '宁波新闻综合', '宁波', 1),
    ('nb2', '宁波经济生活', '宁波', 2),
    ('nb3', '宁波都市文体', '宁波', 3),
    ('nb4', '宁波影视剧', '宁波', 4),
    ('tz1', '天台和合频道', '台州', '1783497905770300'),
    ('hz1', '杭州综合', '杭州', (16, 'hztv1')),
    ('hz2', '西湖明珠', '杭州', (17, 'hztv2')),
    ('hz3', '杭州生活', '杭州', (18, 'hztv3')),
    ('hz4', '杭州影视', '杭州', (21, 'hztv4')),
    ('hz5', '杭州青少体育', '杭州', (20, 'hztv5')),
    ('jx1', '嘉兴新闻综合', '嘉兴', '1675942165226154'),
    ('jx2', '嘉兴文化影视', '嘉兴', '1675149625220101'),
    ('jx3', '嘉兴公共频道', '嘉兴', '1675149601192103'),
    ('sx1', '绍兴新闻综合', '绍兴', ('78', '新闻综合')),
    ('sx2', '绍兴公共', '绍兴', ('75', '公共频道')),
    ('sx3', '绍兴文化影视', '绍兴', ('74', '文化影视')),
    ('zj1', '东阳新闻综合', '浙江地方', ('1681113308206040', '综合频道')),
    ('zj2', '衢江综合', '浙江地方', ('1700720505174325', '衢江电视台')),
    ('zj3', '江山电视一套', '浙江地方', ('1623117710666335', '江山电视一套')),
]

def _zj_get(url, headers=None):
    h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=_zj_TIMEOUT) as r:
        try:
            return r.read(1024 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')

def _zj_post(url, data, headers=None, json_body=False):
    h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    if json_body:
        body = json.dumps(data).encode('utf-8')
        h['Content-Type'] = 'application/json;charset=utf-8'
    else:
        body = urllib.parse.urlencode(data).encode('utf-8')
        h['Content-Type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
    req = urllib.request.Request(url, data=body, headers=h)
    with urllib.request.urlopen(req, timeout=_zj_TIMEOUT) as r:
        try:
            return r.read(512 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')

def _zj_ningbo(number):
    page = _zj_NINGBO_PAGE % number
    html = _zj_get(page)
    m = re.search(r'createLivePlayer\(\s*["\']([0-9a-f]{32})["\']', html)
    s = re.search(r'https://web\.ncmc\.nbtv\.cn/vms/site/nbtv/media/playerJson/liveChannel/[0-9a-f]{32}\.js', html)
    if not m or not s:
        return ''
    channel_id = m.group(1)
    script = _zj_get(s.group(0))
    p = re.search(r'player_playerParamProfile\s*:\s*["\']([^"\']+)["\']', script)
    if not p:
        return ''
    profile = json.loads(_zj_get(p.group(1)))
    jsonp = _zj_get('https://%s/vms/site/nbtv/liveChannel/PC/%s.jsonp' % (_zj_NINGBO_PLAYER_HOST, channel_id))
    prefix = 'callback_%s(' % channel_id
    jsonp = jsonp.strip().rstrip(';')
    if not jsonp.startswith(prefix):
        return ''
    data = json.loads(jsonp[len(prefix):-1])
    media = json.loads(data['C_Address'][len('mr://j:'):])
    stream = ''
    for item in media.get('playerUrl') or []:
        if isinstance(item.get('url'), str) and '.m3u8' in item['url']:
            stream = item['url']
            break
    if not stream or _zj_NINGBO_MEDIA_HOST not in stream:
        return ''
    config = profile.get('paramsConfig') or {}
    origin = 'https://' + _zj_NINGBO_MEDIA_HOST
    index = -1
    for i, item in enumerate(config.get('cdnConfig') or []):
        if item.get('H5PublishHost') == origin:
            index = i
            break
    if index < 0 or not config.get('cdnConfigEncrypt'):
        return ''
    text = _zj_post(_zj_NINGBO_SIGN_URL,
                 {'url': stream, 'playType': 'live', 'type': 'cdn',
                  'cdnEncrypt': config['cdnConfigEncrypt'], 'cdnIndex': index},
                 headers={'Referer': page, 'Origin': 'https://www.ncmc.nbtv.cn'},
                 json_body=True)
    payload = json.loads(text)
    if payload.get('code') != '0000' or not payload.get('url'):
        return ''
    return payload['url']

def _zj_hangzhou(param):
    cid, code = param
    text = _zj_get('%s?channel_id=%d&_=%d' % (_zj_HANGZHOU_API, cid, int(time.time() * 1000)),
                headers={'Referer': _zj_HANGZHOU_REFERER, 'Accept': 'application/json'})
    payload = json.loads(text)
    row = None
    for item in payload if isinstance(payload, list) else []:
        if int(item.get('id') or 0) == cid:
            row = item
            break
    if not row or str(row.get('is_stopped')) == '1':
        return ''
    for stream in row.get('channel_stream') or []:
        if stream.get('stream_name') == 'hd' and stream.get('m3u8'):
            url = stream['m3u8']
            if '/%s/hd/live.m3u8' % code in url:
                return url.replace('http://', 'https://', 1)
    return ''

def _zj_qukan(live_id, check_name=None):
    if check_name:
        text = _zj_get('%s?activityId=%s' % (_zj_QKAN_DETAIL_API, live_id))
        payload = json.loads(text)
        row = (payload.get('value') or {}).get('windowDetail') or {}
        if (payload.get('code') != 0 or str(row.get('sourceId')) != live_id
                or row.get('name') != check_name or row.get('programLive') != 1
                or row.get('publish') != 1):
            return ''
    sign = hashlib.md5((live_id + 'NoFeelings').encode('utf-8')).hexdigest()
    text = _zj_post(_zj_QKAN_PLAY_API,
                 {'source': 'web', 'liveId': live_id, 'sign': sign},
                 headers={'Referer': 'https://www.qukanvideo.com/cloud/h5/' + live_id,
                          'Origin': 'https://www.qukanvideo.com'})
    payload = json.loads(text)
    value = payload.get('value') or {}
    if payload.get('code') != 0 or value.get('playState') != 0 or not value.get('url'):
        return ''
    url = value['url']
    # hls 别名入口换成实际媒体主机，相对分片才对得上
    m = re.match(r'https://hls\.quklive\.com/live/(play-[a-z0-9-]+\.quklive\.com)/(\d+)\.m3u8(\?.*)?$', url)
    if m and m.group(2) == live_id:
        url = 'https://%s/live/%s.m3u8%s' % (m.group(1), live_id, m.group(3) or '')
    return url

def _zj_shaoxing(param):
    cid, raw_name = param
    rows = []
    try:
        detail = json.loads(_zj_get('%sstream?stream_id=%s&site_id=10001' % (_zj_SHAOXING_API, cid)))
        if isinstance(detail, dict) and detail.get('id') is not None:
            rows.append(detail)
    except Exception:
        pass
    try:
        payload = json.loads(_zj_get(_zj_SHAOXING_API + 'streamlist?site_id=10001&live_type=1'))
        for item in payload.get('data') or []:
            rows.append(item)
    except Exception:
        pass
    for row in rows:
        name = re.sub(r'\s+', '', str(row.get('name') or '')).replace('频道', '')
        raw = raw_name.replace('频道', '')
        if str(row.get('live_type')) != '1':
            continue
        if str(row.get('id')) != cid and name != raw:
            continue
        urls = []
        if int(row.get('play_control') or 0) != 0:
            try:
                control = json.loads(_zj_get(
                    '%sgetcontrol?stream_id=%s&site_id=10001' % (_zj_SHAOXING_API, row.get('id'))))
                if control.get('state') is True and control.get('data'):
                    urls = [control['data']]
            except Exception:
                pass
        if not urls:
            for key in ('play_url_hd', 'play_url', 'play_url_sd'):
                v = row.get(key)
                if isinstance(v, str) and v.strip() and v not in urls:
                    urls.append(v)
        for url in urls:
            try:
                text = _zj_get(url, headers={'Accept': 'application/vnd.apple.mpegurl'})
                if text.lstrip().startswith('#EXTM3U'):
                    return url
            except Exception:
                continue
    return ''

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

_ysp_entry_cache = {}
_ysp_entry_lock = threading.Lock()
_YSP_DIRECT_IDS = {'hnws','bjws','hbws','gxws','cqws','szws','scws','hbws2','cctv6','cctvfyjc','cctvdyjc','cctvhjjc','cetv1','fjdnhz','nxws','xjws','lnws'}

def _ysp_sign_entries(cid, force=False):
    row = next((r for r in _ysp_CHANNELS if r[0] == cid), None)
    if not row:
        return []
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
        if not force and hit and time.time() - hit[1] < 300:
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
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
    return list(hit[0]) if hit else []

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

def _zj_resolve(cid):
    for row in _zj_CHANNELS:
        if row[0] != cid:
            continue
        city, param = row[2], row[3]
        try:
            if city == '宁波':
                return _zj_ningbo(param), {}
            if city == '杭州':
                return _zj_hangzhou(param), {'Referer': _zj_HANGZHOU_REFERER}
            if city == '绍兴':
                return _zj_shaoxing(param), {}
            if city == '浙江地方':
                return _zj_qukan(param[0], param[1]), {'Referer': 'https://www.qukanvideo.com/'}
            return _zj_qukan(param), {'Referer': 'https://www.qukanvideo.com/'}
        except Exception:
            return '', {}
    return '', {}

import http.server as _relay_http

_RELAY_PORT = 18978

_relay_started = False

_relay_lock = threading.Lock()

def _relay_b64e(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip('=')

def _relay_b64d(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode()

_relay_seg_header = {}

def _relay_local(url, header=None):
    if header:
        with _relay_mlock:
            _relay_seg_header[url] = dict(header)
    return 'http://127.0.0.1:%d/seg?u=%s' % (_RELAY_PORT, _relay_b64e(url))

def _relay_rewrite(text, base_url, header=None, direct=False):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith('#'):
            def _sub(m):
                abs_url = urllib.parse.urljoin(base_url, m.group(1))
                # 直签分片/密钥官方直连（本机拉分片会被403），子清单已拍平
                return 'URI="%s"' % (abs_url if direct
                                      else _relay_local(abs_url, header))
            out.append(re.sub(r'URI="([^"]+)"', _sub, s))
        else:
            abs_url = urllib.parse.urljoin(base_url, s)
            out.append(abs_url if direct else _relay_local(abs_url, header))
    return '\n'.join(out) + '\n'

def _relay_fetch(url, timeout=10, header=None):
    h = {'User-Agent': 'qqlive',
         'Referer': 'https://live.cctv.cn/',
         'Accept': 'application/vnd.apple.mpegurl,application/json,*/*'}
    if header:
        h.update(header)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get('Content-Type', ''), r.geturl()

_XQ_MODULES = []  # 拆分漏带：本模块只管ysp/zj，其它省走各自模块

def _relay_resolve(vod_id):
    """任意台现签：返回 (url, header)。"""
    if ':' not in vod_id:
        return '', {}
    key, local = vod_id.split(':', 1)
    try:
        if key == 'ysp':
            return _ysp_resolve(local) or '', {
                'User-Agent': 'qqlive',
                'Referer': 'https://live.cctv.cn/'}
        if key == 'zj':
            url, header = _zj_resolve(local)
        else:
            url, header = '', {}
            for k, _chans, fn in _XQ_MODULES:
                if k == key:
                    url, header = fn(local)
                    break
        h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
        h.update(header or {})
        return url or '', h
    except Exception:
        return '', {}

_relay_manifest = {}   # cid -> {'url','body','at','access','refreshing'}

_relay_seg_playlist = {}  # url -> rewritten body，只拉一次

_relay_mlock = threading.Lock()

def _relay_fetch_manifest_once(cid, url, header=None, force=False):
    """同一官方地址绝不重复拉；拉过直接回缓存。"""
    with _relay_mlock:
        st = _relay_manifest.get(cid)
        if not force and st and st.get('url') == url and st.get('body'):
            return st['body']
    data, _ct, final = _relay_fetch(url, header=header)
    text = data.decode('utf-8', 'ignore')
    if '#EXTM3U' not in text:
        with _relay_mlock:
            _relay_manifest[cid] = {'url': url, 'body': '',
                                    'header': header, 'at': time.time(),
                                    'access': time.time(),
                                    'refreshing': False}
        return ''
    body = _relay_rewrite(text, final, header)
    with _relay_mlock:
        _relay_manifest[cid] = {'url': url, 'body': body, 'header': header,
                                'at': time.time(), 'access': time.time(),
                                'refreshing': False}
    return body

def _relay_refresh_loop(cid):
    """播放器在看时后台每5秒共享刷新：换票得新地址才拉清单。"""
    while True:
        time.sleep(5)
        with _relay_mlock:
            st = _relay_manifest.get(cid)
            if not st or time.time() - st.get('access', 0) > 30:
                if st:
                    st['refreshing'] = False
                return
            old_url = st.get('url', '')
        url, header = _relay_resolve(cid)
        if not url:
            continue
        # 票据缓存可能在 TTL 内反复返回同一地址；不能因此永远跳过刷新。
        # 先复用当前票滚动清单，失败时后续统一中转会强制换票。
        if url == old_url and cid.startswith('ysp:'):
            try:
                _relay_fetch_manifest_once(cid, url, header, force=True)
            except Exception:
                pass
            continue
        try:
            _relay_fetch_manifest_once(cid, url, header,
                                       force=(url == old_url))
        except Exception:
            pass
        with _relay_mlock:
            st = _relay_manifest.get(cid)
            if st:
                st['refreshing'] = True

def _relay_manifest_body(cid):
    now = time.time()
    with _relay_mlock:
        st = _relay_manifest.get(cid)
        if st and st.get('body'):
            st['access'] = now
            body = st['body']
            if not st.get('refreshing'):
                st['refreshing'] = True
                threading.Thread(target=_relay_refresh_loop,
                                 args=(cid,), daemon=True).start()
            return body
    url, header = _relay_resolve(cid)
    if not url:
        return ''
    body = _relay_fetch_manifest_once(cid, url, header)
    if body:
        with _relay_mlock:
            st = _relay_manifest.get(cid)
            if st and not st.get('refreshing'):
                st['refreshing'] = True
                threading.Thread(target=_relay_refresh_loop,
                                 args=(cid,), daemon=True).start()
    return body

_relay_direct = {}  # cid -> {media, body, at, access, cooldown, target}

_relay_direct_locks = {}

def _relay_direct_lock(cid):
    with _relay_mlock:
        lock = _relay_direct_locks.get(cid)
        if lock is None:
            lock = threading.Lock()
            _relay_direct_locks[cid] = lock
        return lock

def _relay_direct_fetch_once(cid, force=False):
    """拉一轮清单：优先重拉已存子清单滚动推进，拉不到才现签新票。"""
    header = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
    with _relay_mlock:
        st = dict(_relay_direct.get(cid) or {})
    if not force and st.get('media'):
        try:
            data, _ct, final = _relay_fetch(st['media'], header=header)
            text = data.decode('utf-8', 'ignore')
            if '#EXTM3U' in text and '#EXT-X-STREAM-INF' not in text:
                body = re.sub(r'(?m)^#EXT-X-ENDLIST\s*$', '',
                              _relay_rewrite(text, final, header, direct=True))
                m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
                with _relay_mlock:
                    _relay_direct[cid] = {
                        'media': final, 'body': body, 'at': time.time(),
                        'access': time.time(),
                        'cooldown': st.get('cooldown', 0),
                        'target': max(2, float(m.group(1))) if m else 6}
                return body
        except Exception:
            pass
    if not force and time.time() < st.get('cooldown', 0):
        return ''
    urls = _ysp_sign_entries(cid[4:], force=force)
    for entry in urls:
        try:
            data, _ct, final = _relay_fetch(entry, header=header)
            text = data.decode('utf-8', 'ignore')
            if '#EXTM3U' not in text:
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
                data, _ct, final = _relay_fetch(
                    urllib.parse.urljoin(final, sub_uri), header=header)
                text = data.decode('utf-8', 'ignore')
                if '#EXTM3U' not in text or '#EXT-X-STREAM-INF' in text:
                    continue
            body = re.sub(r'(?m)^#EXT-X-ENDLIST\s*$', '',
                          _relay_rewrite(text, final, header, direct=True))
            m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
            with _relay_mlock:
                _relay_direct[cid] = {
                    'media': final, 'body': body, 'at': time.time(),
                    'access': time.time(), 'cooldown': 0,
                    'target': max(2, float(m.group(1))) if m else 6}
            return body
        except Exception:
            continue
    return ''

def _relay_direct_body(cid):
    with _relay_direct_lock(cid):
        return _relay_direct_body_locked(cid)

def _relay_direct_body_locked(cid):
    now = time.time()
    with _relay_mlock:
        st = dict(_relay_direct.get(cid) or {})
    if st.get('body'):
        fresh = max(4, st.get('target', 6) * 0.8)
        if now - st.get('at', 0) < fresh:
            return st['body']
    body = _relay_direct_fetch_once(cid)
    if body:
        return body
    # 主备全失败最多再换一轮票（共两轮），仍失败进冷却30秒；
    # 冷却只拦现签，子清单重拉不受拦（上面已先试子清单）
    with _relay_mlock:
        st = dict(_relay_direct.get(cid) or {})
    if time.time() >= st.get('cooldown', 0):
        body = _relay_direct_fetch_once(cid, force=True)
        if body:
            return body
        with _relay_mlock:
            cur = _relay_direct.setdefault(cid, {})
            cur['cooldown'] = time.time() + 30
    # 有旧清单先回旧清单不报错，播放器靠重拉推进
    with _relay_mlock:
        st = dict(_relay_direct.get(cid) or {})
    return st.get('body', '')

class _RelayHandler(_relay_http.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def do_HEAD(self):
        self.do_GET()
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype, extra_headers=None):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            if self.command != 'HEAD':
                self.wfile.write(body)
        except Exception:
            pass

    def _proxy(self, url, header=None):
        h = {'User-Agent': 'qqlive'}
        if header:
            h.update(header)
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=15) as r:
            self.send_response(200)
            self.send_header('Content-Type',
                             r.headers.get('Content-Type', 'video/MP2T'))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path.startswith('/relay/'):
                return _relay_unified_serve(self, parsed.path)
            if parsed.path.startswith(('/play/', '/ysp/')):
                cid = urllib.parse.unquote(
                    parsed.path.split('/', 2)[2])
                if cid.endswith('.m3u8'):
                    cid = cid[:-5]
                if parsed.path.startswith('/ysp/') and ':' not in cid:
                    cid = 'ysp:' + cid
                body = (_relay_direct_body(cid)
                        if cid.startswith('ysp:')
                        and cid[4:] in _YSP_DIRECT_IDS
                        else _relay_manifest_body(cid))
                if not body:
                    with _relay_mlock:
                        st = dict(_relay_manifest.get(cid) or {})
                    if st.get('url'):
                        return self._proxy(st['url'], st.get('header'))
                    return self._send(502, 'sign failed', 'text/plain')
                return self._send(200, body,
                                  'application/vnd.apple.mpegurl')
            if parsed.path == '/seg':
                qs = urllib.parse.parse_qs(parsed.query)
                url = _relay_b64d(qs.get('u', [''])[0])
                if not url.startswith(('http://', 'https://')):
                    return self._send(400, 'bad url', 'text/plain')
                with _relay_mlock:
                    cached = _relay_seg_playlist.get(url)
                if cached:
                    return self._send(200, cached,
                                      'application/vnd.apple.mpegurl')
                with _relay_mlock:
                    seg_h = _relay_seg_header.get(url)
                data, ct, final = _relay_fetch(url, timeout=15,
                                               header=seg_h)
                head = data[:64].decode('utf-8', 'ignore')
                if '#EXTM3U' in head or '.m3u8' in final.split('?')[0]:
                    text = data.decode('utf-8', 'ignore')
                    if '#EXTM3U' in text:
                        body = _relay_rewrite(text, final, seg_h)
                        # 直播子清单不能永久缓存，否则媒体序列冻结、频道数秒后停播。
                        # 仅静态 ENDLIST 清单可安全缓存。
                        if '#EXT-X-ENDLIST' in text:
                            with _relay_mlock:
                                _relay_seg_playlist[url] = body
                        return self._send(
                            200, body, 'application/vnd.apple.mpegurl')
                return self._send(200, data, ct or 'video/MP2T')
            return self._send(404, 'not found', 'text/plain')
        except Exception:
            try:
                self._send(502, 'relay failed', 'text/plain')
            except Exception:
                pass

def _relay_start():
    global _relay_started, _RELAY_PORT, _CAST_PORT, server_port
    with _relay_lock:
        if _relay_started:
            return True
        for port in range(18978, 18989):
            try:
                srv = _relay_http.ThreadingHTTPServer(
                    ('127.0.0.1', port), _RelayHandler)
            except Exception:
                continue
            srv.daemon_threads = True
            _RELAY_PORT = port
            # 9版：relay退端口时同步cast端口，清单分片别指回旧服务
            globals()['_CAST_PORT'] = port
            globals()['server_port'] = port
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _relay_started = True
            return True
        return False

import argparse, base64, binascii, collections, contextlib, dataclasses, datetime

import gzip, hashlib, hmac as _hmac, http.client, http.cookiejar, json, math, os

import random, re, secrets, socket, ssl, struct, sys, threading, time

import urllib.error, urllib.parse, urllib.request, uuid

from collections import deque

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LINK_IDLE_TIMEOUT = 15.0

import select as _select

class _CastLease:
    def __init__(self,pool,key,connection,response,url):
        self.pool,self.key,self.connection,self.raw=pool,key,connection,response
        self.url=url;self.code=response.status;self.msg=response.reason
        self.closed=False;self.failed=False;self.exhausted=response.length==0
    def __getattr__(self,name):return getattr(self.raw,name)
    def geturl(self):return self.url
    def _read(self,method,*args):
        try:
            data=getattr(self.raw,method)(*args)
            self.exhausted=self.raw.length==0 or (not data and self.raw.isclosed())
            return data
        except BaseException:
            self.failed=True;raise
    def read(self,*args):return self._read('read',*args)
    def read1(self,*args):return self._read('read1',*args)
    def close(self):
        if self.closed:return
        self.closed=True
        reusable=self.exhausted and not self.failed and not self.raw.will_close
        try:self.raw.close()
        finally:self.pool.release(self.key,self.connection,reusable)
    def __enter__(self):return self
    def __exit__(self,*unused):self.close()

class _CastPool:
    def __init__(self,idle_seconds=10,max_idle=4,max_active=8):
        self.idle_seconds=idle_seconds;self.max_idle=max_idle;self.max_active=max_active
        self.lock=threading.Lock();self.idle=collections.defaultdict(list);self.limits={}
        self.context=ssl.create_default_context()
    def acquire(self,key,timeout,context):
        with self.lock:limit=self.limits.setdefault(key,threading.BoundedSemaphore(self.max_active))
        if not limit.acquire(timeout=timeout):raise TimeoutError('connection_pool_busy')
        connection=None
        with self.lock:
            while self.idle[key]:
                candidate,returned=self.idle[key].pop()
                stale=time.monotonic()-returned>self.idle_seconds or candidate.sock is None
                if not stale:
                    try:stale=bool(_select.select([candidate.sock],[],[],0)[0])
                    except (OSError,ValueError):stale=True
                if stale:candidate.close()
                else:connection=candidate;break
        reused=connection is not None
        if connection is None:
            scheme,host,port,_=key
            connection=http.client.HTTPSConnection(host,port,timeout=timeout,context=context) if scheme=='https' else http.client.HTTPConnection(host,port,timeout=timeout)
        connection.timeout=timeout
        if connection.sock:connection.sock.settimeout(timeout)
        return connection,reused
    def release(self,key,connection,reusable):
        with self.lock:
            if reusable and connection.sock is not None and len(self.idle[key])<self.max_idle:
                self.idle[key].append((connection,time.monotonic()))
            else:connection.close()
            self.limits[key].release()
    def open(self,url,method='GET',headers=None,data=None,timeout=20,context=None,scope='cdn'):
        parts=urllib.parse.urlsplit(url)
        if parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password:
            raise ValueError('invalid_http_origin')
        context=context or self.context
        key=(parts.scheme,parts.hostname,parts.port or (443 if parts.scheme=='https' else 80),id(context) if parts.scheme=='https' else None)
        timeout=timeout if isinstance(timeout,(int,float)) else 20
        target=urllib.parse.urlunsplit(('', '',parts.path or '/',parts.query,''))
        outgoing={k:v for k,v in (headers or {}).items() if k.lower()!='connection'}
        outgoing['Connection']='keep-alive'
        for attempt in range(2):
            connection,reused=self.acquire(key,timeout,context)
            try:
                connection.request(method,target,body=data,headers=outgoing)
                response=connection.getresponse()
                return _CastLease(self,key,connection,response,url)
            except BaseException as exc:
                self.release(key,connection,False)
                if not (attempt==0 and reused and method in ('GET','HEAD') and isinstance(exc,(OSError,http.client.HTTPException))):raise
        raise RuntimeError('unreachable')
    def close(self):
        with self.lock:
            for items in self.idle.values():
                for connection,_ in items:connection.close()
            self.idle.clear()

_cast_pool=_CastPool()

class _CastPooledHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self,pool):super().__init__();self.pool=pool
    def http_open(self,request):
        headers=dict(request.unredirected_hdrs)
        headers.update({k:v for k,v in request.headers.items() if k not in headers})
        return self.pool.open(request.full_url,request.get_method(),headers,request.data,request.timeout,scope='control')

class _CastPooledHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self,pool,context):super().__init__(context=context);self.pool=pool;self.context=context
    def https_open(self,request):
        headers=dict(request.unredirected_hdrs)
        headers.update({k:v for k,v in request.headers.items() if k not in headers})
        return self.pool.open(request.full_url,request.get_method(),headers,request.data,request.timeout,self.context,scope='control')

server_port = 18978

def set_cast_resolver_ready(ready):
    pass

AK ='9f5c54c4ed0e50109b800f7e28fec205'

RSA_PUBLIC_KEY_B64 ='MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAkKeLy4ywWLSnBkwRyqYgF3HMIj05V5uuh5HjyEsZOWnu1NHu3jPQv3sr32wwQNYv5qapsNXmNgLUDHtgHZxqPQAYXltjSRc0qhcD286t62wOIHId8zXS3s1Jy4rgU4qjQWzI9rp/1sE0pMsmwTaJa4zuJ5iz8VwF8Av5oJ1k+HxY+/HLnjNlW1hmWLpuDYmkZYuAoTHa1VGeHQh9FEKI8ZcL3GTQphShUoC+Kg3P1hGUVTtCYapmzPS5lkAdwebuzwvTCfGiTErYZCnPBUSeV7BVlgjtLYIi29KvF0a8FHsJMfe/UdHcyW/RihsIYOtDQcRRpFGXyPXbVrzFJse24QIDAQAB'

CLOUD_GET_URL ='https://ytpcloudws.cctv.cn/cloudps/wssapi/device/v2/get'

CLOUD_REGISTER_URL ='https://ytpcloudws.cctv.cn/cloudps/wssapi/device/v2/register'

APP_START_URL ='https://ytpaddr.cctv.cn/gsnw/api/app/start/v1/01'

DRM_CONFIG_URL ='https://ytpaddr.cctv.cn/gsnw/drm/config/obtain/v1'

VERSION_CONFIG_URL ='https://ytpaddr.cctv.cn/gsnw/version/config/obtain/v1'

DICTIONARY_URL ='https://ytpaddr.cctv.cn/gsnw/player/dictionary/obtain/v1'

INDEX_URL ='https://ytpaddr.cctv.cn/gsnw/api/index/v1/01'

REPORT_SINGLE_URL ='https://ytpdata.cctv.cn/das/app/data/message/single'

COLLECT_REPORT_URL ='https://collect.cctv.cn/cctvmobileinf/rest/cctv/receive/new/app'

LIVE_V1_01_URL ='https://ytpaddr.cctv.cn/gsnw/api/live/v1/01'

LIVE_V1_02_URL ='https://ytpaddr.cctv.cn/gsnw/api/live/v1/02'

VDN_GETSTREAM_URL ='https://ytpvdn.cctv.cn/cctvmobileinf/rest/cctv/videoliveUrl/getstream'

DEFAULT_LIVE_USER_ID ='BAEBFF2B-C516-4F34-ABC0-A824A6461CBD'

DEFAULT_DEVICE_NAME ='央视频电视投屏助手'

VDN_APP_NAME ='央视频电视投屏助手'

REPORT_APP_KEY ='1178c84d-4818-44ff-b415-02106e87e144'

COLLECT_SDK_VERSION ='1.0.0'

DEFAULT_PAGE_NAME ='com.cctv.tv.mvp.ui.activity.MainActivity'

DEFAULT_ACCEPT_LANGUAGE ='zh-CN,zh;q=0.8'

RESULT_OK =0 

RESULT_NEEDS_REGISTER =601 

RESULT_GET_MISSING_OR_INVALID =2 

RESULT_REGISTERED_ELSEWHERE =694 

RESULT_REGISTER_RETRY_LATER =695 

_SBOX =(99 ,124 ,119 ,123 ,242 ,107 ,111 ,197 ,48 ,1 ,103 ,43 ,254 ,215 ,171 ,118 ,202 ,130 ,201 ,125 ,250 ,89 ,71 ,240 ,173 ,212 ,162 ,175 ,156 ,164 ,114 ,192 ,183 ,253 ,147 ,38 ,54 ,63 ,247 ,204 ,52 ,165 ,229 ,241 ,113 ,216 ,49 ,21 ,4 ,199 ,35 ,195 ,24 ,150 ,5 ,154 ,7 ,18 ,128 ,226 ,235 ,39 ,178 ,117 ,9 ,131 ,44 ,26 ,27 ,110 ,90 ,160 ,82 ,59 ,214 ,179 ,41 ,227 ,47 ,132 ,83 ,209 ,0 ,237 ,32 ,252 ,177 ,91 ,106 ,203 ,190 ,57 ,74 ,76 ,88 ,207 ,208 ,239 ,170 ,251 ,67 ,77 ,51 ,133 ,69 ,249 ,2 ,127 ,80 ,60 ,159 ,168 ,81 ,163 ,64 ,143 ,146 ,157 ,56 ,245 ,188 ,182 ,218 ,33 ,16 ,255 ,243 ,210 ,205 ,12 ,19 ,236 ,95 ,151 ,68 ,23 ,196 ,167 ,126 ,61 ,100 ,93 ,25 ,115 ,96 ,129 ,79 ,220 ,34 ,42 ,144 ,136 ,70 ,238 ,184 ,20 ,222 ,94 ,11 ,219 ,224 ,50 ,58 ,10 ,73 ,6 ,36 ,92 ,194 ,211 ,172 ,98 ,145 ,149 ,228 ,121 ,231 ,200 ,55 ,109 ,141 ,213 ,78 ,169 ,108 ,86 ,244 ,234 ,101 ,122 ,174 ,8 ,186 ,120 ,37 ,46 ,28 ,166 ,180 ,198 ,232 ,221 ,116 ,31 ,75 ,189 ,139 ,138 ,112 ,62 ,181 ,102 ,72 ,3 ,246 ,14 ,97 ,53 ,87 ,185 ,134 ,193 ,29 ,158 ,225 ,248 ,152 ,17 ,105 ,217 ,142 ,148 ,155 ,30 ,135 ,233 ,206 ,85 ,40 ,223 ,140 ,161 ,137 ,13 ,191 ,230 ,66 ,104 ,65 ,153 ,45 ,15 ,176 ,84 ,187 ,22 )

_RCON =(1 ,2 ,4 ,8 ,16 ,32 ,64 ,128 ,27 ,54 )

def _xtime (a :int )->int :
    return (a <<1 ^283 )&255 if a &128 else a <<1 &255 

def _aes256_key_schedule (key :bytes ):
    assert len (key )==32 
    w =[int .from_bytes (key [i :i +4 ],'big')for i in range (0 ,32 ,4 )]
    for i in range (8 ,60 ):
        temp =w [i -1 ]
        if i %8 ==0 :
            temp =_SBOX [temp >>16 &255 ]<<24 |_SBOX [temp >>8 &255 ]<<16 |_SBOX [temp &255 ]<<8 |_SBOX [temp >>24 &255 ]
            temp ^=_RCON [i //8 -1 ]<<24 
        elif i %8 ==4 :
            temp =_SBOX [temp >>24 &255 ]<<24 |_SBOX [temp >>16 &255 ]<<16 |_SBOX [temp >>8 &255 ]<<8 |_SBOX [temp &255 ]
        w .append (w [i -8 ]^temp )
    return [b''.join ((word .to_bytes (4 ,'big')for word in w [i :i +4 ]))for i in range (0 ,60 ,4 )]

def _add_round_key (state ,rk :bytes ):
    for i in range (16 ):
        state [i ]^=rk [i ]

def _sub_bytes (state ):
    for i in range (16 ):
        state [i ]=_SBOX [state [i ]]

def _shift_rows (s ):
    s [1 ],s [5 ],s [9 ],s [13 ]=(s [5 ],s [9 ],s [13 ],s [1 ])
    s [2 ],s [6 ],s [10 ],s [14 ]=(s [10 ],s [14 ],s [2 ],s [6 ])
    s [3 ],s [7 ],s [11 ],s [15 ]=(s [15 ],s [3 ],s [7 ],s [11 ])

def _mix_columns (s ):
    for c in range (4 ):
        a0 ,a1 ,a2 ,a3 =(s [4 *c ],s [4 *c +1 ],s [4 *c +2 ],s [4 *c +3 ])
        s [4 *c ]=_xtime (a0 )^(_xtime (a1 )^a1 )^a2 ^a3 
        s [4 *c +1 ]=a0 ^_xtime (a1 )^(_xtime (a2 )^a2 )^a3 
        s [4 *c +2 ]=a0 ^a1 ^_xtime (a2 )^(_xtime (a3 )^a3 )
        s [4 *c +3 ]=_xtime (a0 )^a0 ^a1 ^a2 ^_xtime (a3 )

def _aes256_encrypt_block_rk (rk :list ,block :bytes )->bytes :
    s =bytearray (block )
    _add_round_key (s ,rk [0 ])
    for rnd in range (1 ,14 ):
        _sub_bytes (s )
        _shift_rows (s )
        _mix_columns (s )
        _add_round_key (s ,rk [rnd ])
    _sub_bytes (s )
    _shift_rows (s )
    _add_round_key (s ,rk [14 ])
    return bytes (s )

def aes256_encrypt_block (key :bytes ,block :bytes )->bytes :
    return _aes256_encrypt_block_rk (_aes256_key_schedule (key ),block )

def _gf_mult (x :int ,y :int )->int :
    r =299076299051606071403356588563077529600 
    z =0 
    v =y 
    for _ in range (128 ):
        if x &170141183460469231731687303715884105728 :
            z ^=v 
        if v &1 :
            v =v >>1 ^r 
        else :
            v >>=1 
        x =x <<1 &340282366920938463463374607431768211455 
    return z 

def _ghash (h :int ,aad :bytes ,ct :bytes )->int :
    x =0 
    def _blocks (data :bytes ):
        for i in range (0 ,len (data ),16 ):
            blk =data [i :i +16 ]
            if len (blk )<16 :
                blk =blk +b'\x00'*(16 -len (blk ))
            yield int .from_bytes (blk ,'big')
    for b in _blocks (aad ):
        x =_gf_mult (x ^b ,h )
    for b in _blocks (ct ):
        x =_gf_mult (x ^b ,h )
    lens =len (aad )*8 <<64 |len (ct )*8 
    x =_gf_mult (x ^lens ,h )
    return x 

def _inc32 (block :bytes )->bytes :
    ctr =int .from_bytes (block [12 :],'big')
    return block [:12 ]+(ctr +1 &4294967295 ).to_bytes (4 ,'big')

def _gctr_rk (rk :list ,icb :bytes ,data :bytes )->bytes :
    out =bytearray ()
    cb =icb 
    for i in range (0 ,len (data ),16 ):
        ks =_aes256_encrypt_block_rk (rk ,cb )
        chunk =data [i :i +16 ]
        out +=bytes ((a ^b for a ,b in zip (chunk ,ks )))
        cb =_inc32 (cb )
    return bytes (out )

def _gctr (key :bytes ,icb :bytes ,data :bytes )->bytes :
    return _gctr_rk (_aes256_key_schedule (key ),icb ,data )

def aes_gcm_encrypt (key :bytes ,nonce :bytes ,plaintext :bytes ,aad :bytes =b'')->bytes :
    assert len (key )==32 and len (nonce )==12 
    rk =_aes256_key_schedule (key )
    h =int .from_bytes (_aes256_encrypt_block_rk (rk ,b'\x00'*16 ),'big')
    j0 =nonce +b'\x00\x00\x00\x01'
    ct =_gctr_rk (rk ,_inc32 (j0 ),plaintext )
    s =_ghash (h ,aad ,ct ).to_bytes (16 ,'big')
    tag =bytes ((a ^b for a ,b in zip (_aes256_encrypt_block_rk (rk ,j0 ),s )))
    return ct +tag 

def aes_gcm_decrypt (key :bytes ,nonce :bytes ,ct_and_tag :bytes ,aad :bytes =b'')->bytes :
    if len (ct_and_tag )<16 :
        raise ValueError ('AES-GCM payload too short')
    ct ,tag =(ct_and_tag [:-16 ],ct_and_tag [-16 :])
    rk =_aes256_key_schedule (key )
    h =int .from_bytes (_aes256_encrypt_block_rk (rk ,b'\x00'*16 ),'big')
    j0 =nonce +b'\x00\x00\x00\x01'
    s =_ghash (h ,aad ,ct ).to_bytes (16 ,'big')
    expect =bytes ((a ^b for a ,b in zip (_aes256_encrypt_block_rk (rk ,j0 ),s )))
    if not _hmac .compare_digest (tag ,expect ):
        raise ValueError ('AES-GCM decrypt failed')
    return _gctr_rk (rk ,_inc32 (j0 ),ct )

def _mgf1_sha256 (seed :bytes ,length :int )->bytes :
    out =bytearray ()
    counter =0 
    while len (out )<length :
        out +=hashlib .sha256 (seed +counter .to_bytes (4 ,'big')).digest ()
        counter +=1 
    return bytes (out [:length ])

def _oaep_encode_sha256 (message :bytes ,k :int ,seed :bytes )->bytes :
    hlen =32 
    if len (message )>k -2 *hlen -2 :
        raise ValueError ('OAEP message too long')
    lhash =hashlib .sha256 (b'').digest ()
    ps =b'\x00'*(k -len (message )-2 *hlen -2 )
    db =lhash +ps +b'\x01'+message 
    db_mask =_mgf1_sha256 (seed ,k -hlen -1 )
    masked_db =bytes ((a ^b for a ,b in zip (db ,db_mask )))
    seed_mask =_mgf1_sha256 (masked_db ,hlen )
    masked_seed =bytes ((a ^b for a ,b in zip (seed ,seed_mask )))
    return b'\x00'+masked_seed +masked_db 

def _der_read_tlv (der :bytes ,pos :int ):
    assert der [pos ]==48 ,'expected SEQUENCE'
    pos +=1 
    ln ,pos =_der_read_len (der ,pos )
    end =pos +ln 
    items =[]
    while pos <end :
        tag =der [pos ]
        pos +=1 
        ln2 ,pos =_der_read_len (der ,pos )
        items .append ((tag ,der [pos :pos +ln2 ]))
        pos +=ln2 
    return items 

def _der_read_len (der :bytes ,pos :int ):
    first =der [pos ]
    pos +=1 
    if first &128 ==0 :
        return (first ,pos )
    n =first &127 
    return (int .from_bytes (der [pos :pos +n ],'big'),pos +n )

def _der_read_int (raw :bytes )->int :
    return int .from_bytes (raw ,'big')

def parse_spki_rsa_pubkey (der :bytes ):
    outer =_der_read_tlv (der ,0 )
    bitstring =outer [1 ][1 ]
    assert bitstring [0 ]==0 
    inner =_der_read_tlv (bitstring [1 :],0 )
    n =_der_read_int (inner [0 ][1 ])
    e =_der_read_int (inner [1 ][1 ])
    return (n ,e )

def rsa_oaep_sha256_encrypt (der :bytes ,message :bytes ,seed :bytes )->bytes :
    n ,e =parse_spki_rsa_pubkey (der )
    k =(n .bit_length ()+7 )//8 
    em =_oaep_encode_sha256 (message ,k ,seed )
    m =int .from_bytes (em ,'big')
    c =pow (m ,e ,n )
    return c .to_bytes (k ,'big')

class YsptpError (Exception ):
    pass 

def now_f64 ()->float :
    return time .time ()

def current_time_ms ()->int :
    return int (now_f64 ()*1000.0 )

def rust_round (x :float )->float :
    return math .floor (x +0.5 )

def sha1_upper (value :str )->str :
    return hashlib .sha1 (value .encode ('utf-8')).hexdigest ().upper ()

def sha256_hex (value :str )->str :
    return hashlib .sha256 (value .encode ('utf-8')).hexdigest ()

def md5_hex (value :str )->str :
    return hashlib .md5 (value .encode ('utf-8')).hexdigest ()

global_log_ring =collections .deque (maxlen =120 )

_log_cast_lock =threading .Lock ()

_last_log_times ={}

def log (msg ,min_interval =0.0 ):
    now =time .time ()
    clean_msg =str (msg ).strip ()
    if not clean_msg :
        return 
    with _log_cast_lock :
        interval =min_interval if min_interval >0.0 else 1.5 
        last_t =_last_log_times .get (clean_msg ,0.0 )
        if now -last_t <interval :
            return 
        _last_log_times [clean_msg ]=now 
        if len (_last_log_times )>600 :
            _last_log_times .clear ()
        line ='[%s] %s'%(time .strftime ('%H:%M:%S'),clean_msg )
        global_log_ring .append (line )
    print (line ,flush =True )

def java_string_hashcode (value :str )->int :
    h =0 
    for ch in value :
        h =h *31 +ord (ch )&4294967295 
    return h -4294967296 if h &2147483648 else h 

def java_uuid_from_hashes (msb_hash :int ,lsb_hash :int )->str :
    msb =msb_hash &18446744073709551615 
    lsb =lsb_hash &18446744073709551615 
    return f'{msb <<64 |lsb :032x}'

def native_day0_ms (now_s :int )->int :
    return 86400000 *((now_s +28800 )//86400 )-28800000 

def compute_fingerprint (x_uid :str ,now_ms :int ):
    day0_ms =native_day0_ms (now_ms //1000 )
    first =sha256_hex (f'{AK }{x_uid }{now_ms }{day0_ms }')
    return (sha256_hex (first ),now_ms ,day0_ms )

def random_hex_string (length :int )->str :
    return ''.join ((secrets .choice ('0123456789abcdef')for _ in range (length )))

def random_mac_address ()->str :
    raw =bytearray (secrets .token_bytes (6 ))
    raw [0 ]=(raw [0 ]|2 )&254 
    return ':'.join ((f'{b :02x}'for b in raw ))

def sanitize_profile_id (value :str )->str :
    out =[]
    last_underscore =False 
    for ch in value :
        if ch .isascii ()and ch .isalnum ():
            out .append (ch .lower ())
            last_underscore =False 
        elif not last_underscore :
            out .append ('_')
            last_underscore =True 
    return ''.join (out ).strip ('_')

def resolution_from_screen_param (screen_param :str )->str :
    parts =screen_param .split ('-')
    if len (parts )>=2 and parts [0 ]and parts [1 ]:
        return f'{parts [0 ]}*{parts [1 ]}'
    return '3840*2160'

def channels ():
    return [('cctv1','Live1717729995180256'),('cctv2','Live1718261577870260'),('cctv3','Live1718261955077261'),('cctv4','Live1718276148119264'),('cctv5','Live1719474204987287'),('cctv5p','Live1719473996025286'),('cctv7','Live1718276412224269'),('cctv8','Live1718276458899270'),('cctv9','Live1718276503187272'),('cctv10','Live1718276550002273'),('cctv11','Live1718276603690275'),('cctv12','Live1718276623932276'),('cctv13','Live1718276575708274'),('cctv14','Live1718276498748271'),('cctv15','Live1718276319614267'),('cctv16','Live1718276256572265'),('cctv17','Live1718276138318263'),('cctv4k','Live1767871224782105'),('cctv8k','Live1688400593818102'),('cctv164k','Live1704966749996185'),('cgtn','Live1719392219423280'),('cgtnfr','Live1719392670442283'),('cgtnru','Live1719392779653284'),('cgtnar','Live1719392885692285'),('cgtnes','Live1719392560433282'),('cgtndoc','Live1719392360336281')]

def channel_by_name (name :str ):
    for c ,live_id in channels ():
        if c ==name :
            return live_id 
    return None 

def has_http_400 (lower :str )->bool :
    return 'http 400'in lower or 'status=400'in lower 

def is_session_core_http_400 (lower :str )->bool :
    return has_http_400 (lower )and any ((needle in lower for needle in ('app/start','live/v1/01','live/v1/02','vdn','heartbeat')))

def is_control_plane_http_400 (lower :str )->bool :
    return has_http_400 (lower )and any ((needle in lower for needle in ('app/start','dictionary','app event','page event','cloud_get','cloud get','cloud_register','cloud register','device info','heartbeat','index','drm config','version config','live/v1/01','live/v1/02','vdn','collect report')))

def is_session_invalidating_error (message :str )->bool :
    lower =message .lower ()
    return 'app/start'in lower or 'decrypt'in lower or 'session_key'in lower or ('missing encrypted session key'in lower )or is_session_core_http_400 (lower )or ('live/v1/01 http 400'in lower )or ('live/v1/01 http 401'in lower )or ('live/v1/01 http 403'in lower )or ('live/v1/02 http 400'in lower )or ('live/v1/02 http 401'in lower )or ('live/v1/02 http 403'in lower )or ('vdn http 400'in lower )or ('vdn http 401'in lower )or ('vdn http 403'in lower )or ('内部错误'in lower )or ('no usable url'in lower )or ('missing videos'in lower )

def is_identity_recoverable_error (message :str )->bool :
    lower =message .lower ()
    return is_session_invalidating_error (message )or is_control_plane_http_400 (lower )or 'upstream m3u8 http 400'in lower or ('upstream m3u8 http 401'in lower )or ('upstream m3u8 http 403'in lower )or ('upstream m3u8 http 404'in lower )or ('playlist response missing'in lower )or ('invalid playlist status'in lower )or ('connection reset'in lower )or ('connection refused'in lower )or ('operation timed out'in lower )or ('timed out'in lower )or ('network is unreachable'in lower )or ('nodename nor servname'in lower )or ('failed to lookup address'in lower )

def normalize_channel (raw :str )->str :
    key =raw .strip ().strip ('/').lower ()
    if key .endswith ('.m3u8'):
        key =key [:-len ('.m3u8')]
    if key in ('cctv16-4k','cctv16_4k','cctv16/4k','cctv16(4k)'):
        return 'cctv164k'
    return key 

TRUE_4K_CHANNELS ={'cctv4k','cctv8k','cctv164k'}

@dataclasses.dataclass
class DeviceProfile :
    android_id :str =''
    mac :str =''
    hardware :str =''
    board :str =''
    brand :str =''
    device :str =''
    manufacturer :str =''
    model :str =''
    product :str =''
    tags :str =''
    build_type :str =''
    user :str =''
    resolution :str =''
    display :str =''
    version_id :str =''
    host :str =''
    fingerprint :str =''
    report_model :str =''
    @classmethod 
    def from_dict (cls ,d :dict )->'DeviceProfile':
        return cls (**{f .name :str (d .get (f .name ,''))for f in dataclasses .fields (cls )})

@dataclasses.dataclass
class DeviceState :
    schema_version :int =1 
    profile_source :str =''
    profile :DeviceProfile =dataclasses .field (default_factory =DeviceProfile )
    screen_param :str =''
    cast_model :str =''
    x_uid :str =''
    cloud_guid :str =''
    registered_at :float =0.0 
    updated_at :float =0.0 

@dataclasses.dataclass
class Identity :
    x_uid :str =''
    x_fingerprint :str =''
    fingerprint_timestamp_ms :int =0 
    headers :dict =dataclasses .field (default_factory =dict )

@dataclasses.dataclass
class ChannelEntry :
    channel :str =''
    live_id :str =''
    final_url :str =''
    playback_headers :dict =dataclasses .field (default_factory =dict )
    android_id :str =''
    x_uid :str =''
    rate :str =''
    rate_name :str =''
    raw_live_host :str =''
    final_host :str =''
    refreshed_at :float =0.0 
    expires_at :float =0.0 
    generation :int =0 
    last_refresh_error :str =''
    last_refresh_failed_at :float =0.0 
    session_generation :int =0 
    def fresh (self ,now :float )->bool :
        return bool (self .final_url )and now <self .expires_at 
    def stale_usable (self ,now :float ,ttl :float )->bool :
        return bool (self .final_url )and ttl >0.0 and (now <self .expires_at +ttl )
    @classmethod 
    def from_dict (cls ,d :dict )->'ChannelEntry':
        kwargs ={}
        for f in dataclasses .fields (cls ):
            v =d .get (f .name ,f .default if f .default is not dataclasses .MISSING else None )
            if f .name =='playback_headers':
                v =dict (v )if isinstance (v ,dict )else {}
            kwargs [f .name ]=v 
        return cls (**kwargs )

@dataclasses.dataclass
class PlaylistCacheEntry :
    body :str =''
    content_type :str =''
    cached_at :float =0.0 
    expires_at :float =0.0 
    final_url :str =''
    android_id :str =''
    proxy_origin :str =''
    proxy_prefix :str =''

@dataclasses.dataclass
class PlaylistCacheProbe :
    state :str =''
    age_ms :int |None =None 

@dataclasses.dataclass
class AppStartResult :
    session_key :str =''

@dataclasses.dataclass
class Live01Result :
    live_url :str =''
    rate :str =''
    rate_name :str =''

@dataclasses.dataclass
class VdnGetStreamResult :
    final_url :str =''
    app_sign :str =''
    app_random_str :str =''

def inspect_playlist_cache (cached ,entry :ChannelEntry ,proxy_origin :str ,proxy_prefix ,now :float )->PlaylistCacheProbe :
    if cached is None :
        return PlaylistCacheProbe (state ='miss:not_found',age_ms =None )
    age_ms =int (rust_round (max (0.0 ,now -cached .cached_at )*1000.0 ))
    fresh =now <cached .expires_at 
    same_final_url =cached .final_url ==entry .final_url 
    same_android_id =cached .android_id ==entry .android_id 
    same_origin =cached .proxy_origin ==proxy_origin 
    same_prefix =cached .proxy_prefix ==(proxy_prefix or '')
    if fresh and same_final_url and same_android_id and same_origin and same_prefix :
        return PlaylistCacheProbe (state ='hit',age_ms =age_ms )
    reasons =[]
    if not fresh :
        reasons .append ('expired')
    if not same_final_url :
        reasons .append ('final_url_changed')
    if not same_android_id :
        reasons .append ('android_id_changed')
    if not same_origin :
        reasons .append ('origin_changed')
    if not same_prefix :
        reasons .append ('prefix_changed')
    if not reasons :
        reasons .append ('unknown')
    return PlaylistCacheProbe (state ='miss:'+'+'.join (reasons ),age_ms =age_ms )

DEVICE_PROFILE_POOL =[{'source':'sony_8k_pool.XR-85Z9K','brand':'Sony','manufacturer':'Sony','model':'XR-85Z9K','report_model':'XR85Z9K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_85Z9K','screen_param':'7680-4320-280','cast_model':'XR-85Z9K'},{'source':'sony_8k_pool.XR-75Z9K','brand':'Sony','manufacturer':'Sony','model':'XR-75Z9K','report_model':'XR75Z9K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_75Z9K','screen_param':'7680-4320-260','cast_model':'XR-75Z9K'},{'source':'sony_8k_pool.XR-85Z9J','brand':'Sony','manufacturer':'Sony','model':'XR-85Z9J','report_model':'XR85Z9J','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2021.XR_85Z9J','screen_param':'7680-4320-280','cast_model':'XR-85Z9J'},{'source':'sony_8k_pool.XR-75Z9J','brand':'Sony','manufacturer':'Sony','model':'XR-75Z9J','report_model':'XR75Z9J','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2021.XR_75Z9J','screen_param':'7680-4320-260','cast_model':'XR-75Z9J'},{'source':'sony_8k_pool.KD-98ZG9','brand':'Sony','manufacturer':'Sony','model':'KD-98ZG9','report_model':'KD98ZG9','hardware':'mt5893','board':'mt5893','version_id':'SONYTV.2019.KD_98ZG9','screen_param':'7680-4320-320','cast_model':'KD-98ZG9'},{'source':'sony_8k_pool.KD-85ZG9','brand':'Sony','manufacturer':'Sony','model':'KD-85ZG9','report_model':'KD85ZG9','hardware':'mt5893','board':'mt5893','version_id':'SONYTV.2019.KD_85ZG9','screen_param':'7680-4320-280','cast_model':'KD-85ZG9'},{'source':'sony_8k_pool.KD-85ZH8','brand':'Sony','manufacturer':'Sony','model':'KD-85ZH8','report_model':'KD85ZH8','hardware':'mt5893','board':'mt5893','version_id':'SONYTV.2020.KD_85ZH8','screen_param':'7680-4320-280','cast_model':'KD-85ZH8'},{'source':'sony_8k_pool.KD-75ZH8','brand':'Sony','manufacturer':'Sony','model':'KD-75ZH8','report_model':'KD75ZH8','hardware':'mt5893','board':'mt5893','version_id':'SONYTV.2020.KD_75ZH8','screen_param':'7680-4320-260','cast_model':'KD-75ZH8'},{'source':'samsung_8k_pool.QA85QN900A','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN900A','report_model':'QA85QN900A','hardware':'s5e9925','board':'neo8k','version_id':'SAMSUNGTV.2021.QN900A','screen_param':'7680-4320-280','cast_model':'QA85QN900A'},{'source':'samsung_8k_pool.QA75QN900A','brand':'Samsung','manufacturer':'Samsung','model':'QA75QN900A','report_model':'QA75QN900A','hardware':'s5e9925','board':'neo8k','version_id':'SAMSUNGTV.2021.QN900A','screen_param':'7680-4320-260','cast_model':'QA75QN900A'},{'source':'samsung_8k_pool.QA85QN900B','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN900B','report_model':'QA85QN900B','hardware':'s5e9925','board':'neo8k','version_id':'SAMSUNGTV.2022.QN900B','screen_param':'7680-4320-280','cast_model':'QA85QN900B'},{'source':'samsung_8k_pool.QA75QN900B','brand':'Samsung','manufacturer':'Samsung','model':'QA75QN900B','report_model':'QA75QN900B','hardware':'s5e9925','board':'neo8k','version_id':'SAMSUNGTV.2022.QN900B','screen_param':'7680-4320-260','cast_model':'QA75QN900B'},{'source':'samsung_8k_pool.QA85QN900C','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN900C','report_model':'QA85QN900C','hardware':'s5e9935','board':'neo8k','version_id':'SAMSUNGTV.2023.QN900C','screen_param':'7680-4320-280','cast_model':'QA85QN900C'},{'source':'samsung_8k_pool.QA75QN900C','brand':'Samsung','manufacturer':'Samsung','model':'QA75QN900C','report_model':'QA75QN900C','hardware':'s5e9935','board':'neo8k','version_id':'SAMSUNGTV.2023.QN900C','screen_param':'7680-4320-260','cast_model':'QA75QN900C'},{'source':'samsung_8k_pool.QA85QN900D','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN900D','report_model':'QA85QN900D','hardware':'s5e9945','board':'neo8k','version_id':'SAMSUNGTV.2024.QN900D','screen_param':'7680-4320-280','cast_model':'QA85QN900D'},{'source':'samsung_8k_pool.QA98QN990C','brand':'Samsung','manufacturer':'Samsung','model':'QA98QN990C','report_model':'QA98QN990C','hardware':'s5e9935','board':'neo8k','version_id':'SAMSUNGTV.2023.QN990C','screen_param':'7680-4320-320','cast_model':'QA98QN990C'},{'source':'samsung_8k_pool.QA85QN800C','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN800C','report_model':'QA85QN800C','hardware':'s5e9935','board':'neo8k','version_id':'SAMSUNGTV.2023.QN800C','screen_param':'7680-4320-280','cast_model':'QA85QN800C'},{'source':'samsung_8k_pool.QA75QN800D','brand':'Samsung','manufacturer':'Samsung','model':'QA75QN800D','report_model':'QA75QN800D','hardware':'s5e9945','board':'neo8k','version_id':'SAMSUNGTV.2024.QN800D','screen_param':'7680-4320-260','cast_model':'QA75QN800D'},{'source':'lg_8k_pool.OLED88Z1PCA','brand':'LG','manufacturer':'LGE','model':'OLED88Z1PCA','report_model':'OLED88Z1PCA','hardware':'alpha9gen4','board':'lg8k','version_id':'LGTV.2021.OLED88Z1','screen_param':'7680-4320-320','cast_model':'OLED88Z1PCA'},{'source':'lg_8k_pool.OLED77Z1PCA','brand':'LG','manufacturer':'LGE','model':'OLED77Z1PCA','report_model':'OLED77Z1PCA','hardware':'alpha9gen4','board':'lg8k','version_id':'LGTV.2021.OLED77Z1','screen_param':'7680-4320-260','cast_model':'OLED77Z1PCA'},{'source':'lg_8k_pool.OLED88Z2PCA','brand':'LG','manufacturer':'LGE','model':'OLED88Z2PCA','report_model':'OLED88Z2PCA','hardware':'alpha9gen5','board':'lg8k','version_id':'LGTV.2022.OLED88Z2','screen_param':'7680-4320-320','cast_model':'OLED88Z2PCA'},{'source':'lg_8k_pool.OLED77Z2PCA','brand':'LG','manufacturer':'LGE','model':'OLED77Z2PCA','report_model':'OLED77Z2PCA','hardware':'alpha9gen5','board':'lg8k','version_id':'LGTV.2022.OLED77Z2','screen_param':'7680-4320-260','cast_model':'OLED77Z2PCA'},{'source':'lg_8k_pool.OLED88Z3PCA','brand':'LG','manufacturer':'LGE','model':'OLED88Z3PCA','report_model':'OLED88Z3PCA','hardware':'alpha9gen6','board':'lg8k','version_id':'LGTV.2023.OLED88Z3','screen_param':'7680-4320-320','cast_model':'OLED88Z3PCA'},{'source':'lg_8k_pool.OLED77Z3PCA','brand':'LG','manufacturer':'LGE','model':'OLED77Z3PCA','report_model':'OLED77Z3PCA','hardware':'alpha9gen6','board':'lg8k','version_id':'LGTV.2023.OLED77Z3','screen_param':'7680-4320-260','cast_model':'OLED77Z3PCA'},{'source':'lg_8k_pool.OLED88Z4PCA','brand':'LG','manufacturer':'LGE','model':'OLED88Z4PCA','report_model':'OLED88Z4PCA','hardware':'alpha9gen7','board':'lg8k','version_id':'LGTV.2024.OLED88Z4','screen_param':'7680-4320-320','cast_model':'OLED88Z4PCA'},{'source':'lg_8k_pool.86QNED99','brand':'LG','manufacturer':'LGE','model':'86QNED99','report_model':'86QNED99','hardware':'alpha9gen4','board':'lg8k','version_id':'LGTV.2021.86QNED99','screen_param':'7680-4320-300','cast_model':'86QNED99'},{'source':'sony_4k_pool.XR-85X95K','brand':'Sony','manufacturer':'Sony','model':'XR-85X95K','report_model':'XR85X95K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_85X95K','screen_param':'3840-2160-300','cast_model':'XR-85X95K'},{'source':'sony_4k_pool.XR-75X95K','brand':'Sony','manufacturer':'Sony','model':'XR-75X95K','report_model':'XR75X95K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_75X95K','screen_param':'3840-2160-280','cast_model':'XR-75X95K'},{'source':'sony_4k_pool.XR-65X90K','brand':'Sony','manufacturer':'Sony','model':'XR-65X90K','report_model':'XR65X90K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_65X90K','screen_param':'3840-2160-260','cast_model':'XR-65X90K'},{'source':'sony_4k_pool.XR-55X90K','brand':'Sony','manufacturer':'Sony','model':'XR-55X90K','report_model':'XR55X90K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_55X90K','screen_param':'3840-2160-240','cast_model':'XR-55X90K'},{'source':'sony_4k_pool.XR-65A95K','brand':'Sony','manufacturer':'Sony','model':'XR-65A95K','report_model':'XR65A95K','hardware':'mt5895','board':'mt5895','version_id':'SONYTV.2022.XR_65A95K','screen_param':'3840-2160-260','cast_model':'XR-65A95K'},{'source':'samsung_4k_pool.QA85QN90C','brand':'Samsung','manufacturer':'Samsung','model':'QA85QN90C','report_model':'QA85QN90C','hardware':'s5e9935','board':'neo4k','version_id':'SAMSUNGTV.2023.QN90C','screen_param':'3840-2160-300','cast_model':'QA85QN90C'},{'source':'samsung_4k_pool.QA75QN90C','brand':'Samsung','manufacturer':'Samsung','model':'QA75QN90C','report_model':'QA75QN90C','hardware':'s5e9935','board':'neo4k','version_id':'SAMSUNGTV.2023.QN90C','screen_param':'3840-2160-280','cast_model':'QA75QN90C'},{'source':'samsung_4k_pool.QA65QN90C','brand':'Samsung','manufacturer':'Samsung','model':'QA65QN90C','report_model':'QA65QN90C','hardware':'s5e9935','board':'neo4k','version_id':'SAMSUNGTV.2023.QN90C','screen_param':'3840-2160-260','cast_model':'QA65QN90C'},{'source':'samsung_4k_pool.QA55QN90C','brand':'Samsung','manufacturer':'Samsung','model':'QA55QN90C','report_model':'QA55QN90C','hardware':'s5e9935','board':'neo4k','version_id':'SAMSUNGTV.2023.QN90C','screen_param':'3840-2160-240','cast_model':'QA55QN90C'},{'source':'samsung_4k_pool.QA65S95C','brand':'Samsung','manufacturer':'Samsung','model':'QA65S95C','report_model':'QA65S95C','hardware':'s5e9935','board':'oled4k','version_id':'SAMSUNGTV.2023.S95C','screen_param':'3840-2160-260','cast_model':'QA65S95C'},{'source':'lg_4k_pool.OLED83C3PCA','brand':'LG','manufacturer':'LGE','model':'OLED83C3PCA','report_model':'OLED83C3PCA','hardware':'alpha9gen6','board':'lg4k','version_id':'LGTV.2023.OLED83C3','screen_param':'3840-2160-300','cast_model':'OLED83C3PCA'},{'source':'lg_4k_pool.OLED77C3PCA','brand':'LG','manufacturer':'LGE','model':'OLED77C3PCA','report_model':'OLED77C3PCA','hardware':'alpha9gen6','board':'lg4k','version_id':'LGTV.2023.OLED77C3','screen_param':'3840-2160-280','cast_model':'OLED77C3PCA'},{'source':'lg_4k_pool.OLED65C3PCA','brand':'LG','manufacturer':'LGE','model':'OLED65C3PCA','report_model':'OLED65C3PCA','hardware':'alpha9gen6','board':'lg4k','version_id':'LGTV.2023.OLED65C3','screen_param':'3840-2160-260','cast_model':'OLED65C3PCA'},{'source':'lg_4k_pool.OLED55C3PCA','brand':'LG','manufacturer':'LGE','model':'OLED55C3PCA','report_model':'OLED55C3PCA','hardware':'alpha9gen6','board':'lg4k','version_id':'LGTV.2023.OLED55C3','screen_param':'3840-2160-240','cast_model':'OLED55C3PCA'},{'source':'lg_4k_pool.86QNED90','brand':'LG','manufacturer':'LGE','model':'86QNED90','report_model':'86QNED90','hardware':'alpha7gen5','board':'lg4k','version_id':'LGTV.2022.86QNED90','screen_param':'3840-2160-300','cast_model':'86QNED90'},{'source':'tcl_8k_pool.85X925PRO','brand':'TCL','manufacturer':'TCL','model':'85X925 PRO','report_model':'85X925PRO','hardware':'mt9615','board':'tcl8k','version_id':'TCLTV.2021.X925PRO','screen_param':'7680-4320-280','cast_model':'85X925 PRO'},{'source':'tcl_8k_pool.75X925PRO','brand':'TCL','manufacturer':'TCL','model':'75X925 PRO','report_model':'75X925PRO','hardware':'mt9615','board':'tcl8k','version_id':'TCLTV.2021.X925PRO','screen_param':'7680-4320-260','cast_model':'75X925 PRO'},{'source':'tcl_4k_pool.85C845','brand':'TCL','manufacturer':'TCL','model':'85C845','report_model':'85C845','hardware':'mt9615','board':'tcl4k','version_id':'TCLTV.2023.C845','screen_param':'3840-2160-300','cast_model':'85C845'},{'source':'tcl_4k_pool.75C845','brand':'TCL','manufacturer':'TCL','model':'75C845','report_model':'75C845','hardware':'mt9615','board':'tcl4k','version_id':'TCLTV.2023.C845','screen_param':'3840-2160-280','cast_model':'75C845'},{'source':'tcl_4k_pool.65C845','brand':'TCL','manufacturer':'TCL','model':'65C845','report_model':'65C845','hardware':'mt9615','board':'tcl4k','version_id':'TCLTV.2023.C845','screen_param':'3840-2160-260','cast_model':'65C845'},{'source':'tcl_4k_pool.75C745','brand':'TCL','manufacturer':'TCL','model':'75C745','report_model':'75C745','hardware':'mt9615','board':'tcl4k','version_id':'TCLTV.2023.C745','screen_param':'3840-2160-280','cast_model':'75C745'},{'source':'tcl_4k_pool.65C745','brand':'TCL','manufacturer':'TCL','model':'65C745','report_model':'65C745','hardware':'mt9615','board':'tcl4k','version_id':'TCLTV.2023.C745','screen_param':'3840-2160-260','cast_model':'65C745'},{'source':'changhong_4k_pool.U65G7','brand':'CHANGHONG','manufacturer':'CHANGHONG','model':'U65G7','report_model':'U65G7','hardware':'mt9632','board':'changhong4k','version_id':'CHANGHONGTV.2022.U65G7','screen_param':'3840-2160-260','cast_model':'U65G7'},{'source':'changhong_4k_pool.U55G7','brand':'CHANGHONG','manufacturer':'CHANGHONG','model':'U55G7','report_model':'U55G7','hardware':'mt9632','board':'changhong4k','version_id':'CHANGHONGTV.2022.U55G7','screen_param':'3840-2160-240','cast_model':'U55G7'},{'source':'changhong_4k_pool.L55QCN1','brand':'CHANGHONG','manufacturer':'CHANGHONG','model':'L55QCN1','report_model':'L55QCN1','hardware':'mt9632','board':'changhong4k','version_id':'CHANGHONGTV.2021.L55QCN1','screen_param':'3840-2160-240','cast_model':'L55QCN1'},{'source':'changhong_4k_pool.U43QCN1','brand':'CHANGHONG','manufacturer':'CHANGHONG','model':'U43QCN1','report_model':'U43QCN1','hardware':'mt9632','board':'changhong4k','version_id':'CHANGHONGTV.2021.U43QCN1','screen_param':'3840-2160-220','cast_model':'U43QCN1'},{'source':'changhong_4k_pool.UD65YC5500UA','brand':'CHANGHONG','manufacturer':'CHANGHONG','model':'UD65YC5500UA','report_model':'UD65YC5500UA','hardware':'mt9632','board':'changhong4k','version_id':'CHANGHONGTV.2020.UD65YC5500UA','screen_param':'3840-2160-260','cast_model':'UD65YC5500UA'}]

def random_device_template ()->dict :
    pool_8k =[t for t in DEVICE_PROFILE_POOL if '8k'in t .get ('source','')]
    return secrets .choice (pool_8k if pool_8k else DEVICE_PROFILE_POOL )

def device_profile_from_template (template :dict ,android_id :str ,mac :str )->DeviceProfile :
    brand_id =sanitize_profile_id (template ['brand'])
    model_id =sanitize_profile_id (template ['model'])
    device =f'{brand_id }_{model_id }'
    product =f'{brand_id }_{model_id }'
    return DeviceProfile (android_id =android_id ,mac =mac ,hardware =template ['hardware'],board =template ['board'],brand =template ['brand'],device =device ,manufacturer =template ['manufacturer'],model =template ['model'],product =product ,tags ='release-keys',build_type ='user',user ='build',resolution =resolution_from_screen_param (template ['screen_param']),display =f"{template ['model']}-user 13 {template ['version_id']} 2024 release-keys",version_id =template ['version_id'],host =f'{brand_id }-tv-build',fingerprint =f"{template ['manufacturer']}/{product }/{device }:13/{template ['version_id']}/2024:user/release-keys",report_model =template ['report_model'])

def default_device_state ()->DeviceState :
    template =random_device_template ()
    profile =device_profile_from_template (template ,random_hex_string (16 ),random_mac_address ())
    return DeviceState (schema_version =1 ,profile_source =template ['source'],profile =profile ,screen_param =template ['screen_param'],cast_model =template ['cast_model'],x_uid =compute_x_uid (profile ),cloud_guid ='',registered_at =0.0 ,updated_at =now_f64 ())

def create_and_save_new_device (path :str )->DeviceState :
    new_state =default_device_state ()
    new_state .updated_at =now_f64 ()
    try :
        save_device_state (path ,new_state )
    except OSError :
        pass 
    return new_state 

def binary_dir ()->str :
    return os .path .dirname (os .path .abspath (__file__ ))or '.'

def load_device_state (path :str ):
    try :
        with open (path ,encoding ='utf-8')as f :
            text =f .read ()
    except OSError :
        return (default_device_state (),False )
    try :
        data =json .loads (text )
    except ValueError :
        return (default_device_state (),False )
    try :
        profile =DeviceProfile .from_dict (data .get ('profile',{}))
        state =DeviceState (schema_version =int (data .get ('schema_version',1 )),profile_source =str (data .get ('profile_source','')),profile =profile ,screen_param =str (data .get ('screen_param','')),cast_model =str (data .get ('cast_model','')),x_uid =str (data .get ('x_uid','')),cloud_guid =str (data .get ('cloud_guid','')),registered_at =float (data .get ('registered_at',0.0 )),updated_at =float (data .get ('updated_at',0.0 )))
    except (ValueError ,TypeError ,AttributeError ):
        return (default_device_state (),False )
    if len (state .profile .android_id )!=16 or not state .profile .mac :
        return (default_device_state (),False )
    state .x_uid =compute_x_uid (state .profile )
    if not state .screen_param :
        state .screen_param ='7680-4320-280'
    if not state .cast_model :
        state .cast_model =state .profile .model 
    return (state ,True )

def save_device_state (path :str ,state :DeviceState )->None :
    tmp_path =path +f'.tmp.{os .getpid ()}'
    try :
        parent =os .path .dirname (os .path .abspath (path ))
        if parent :
            os .makedirs (parent ,exist_ok =True )
        with open (tmp_path ,'w',encoding ='utf-8')as f :
            f .write (json .dumps (dataclasses .asdict (state ),indent =2 ,ensure_ascii =False ,sort_keys =True )+'\n')
            f .flush ()
            os .fsync (f .fileno ())
        os .replace (tmp_path ,path )
    except OSError :
        try :
            if os .path .exists (tmp_path ):
                os .remove (tmp_path )
        except OSError :
            pass 

def infer_os_version (profile :DeviceProfile )->str :
    if ':'in profile .fingerprint :
        tail =profile .fingerprint .split (':',1 )[1 ]
        if '/'in tail :
            return tail .split ('/',1 )[0 ]
    return ''

def infer_sdk_int (profile :DeviceProfile )->str :
    major =infer_os_version (profile ).split ('.')[0 ]if infer_os_version (profile )else ''
    return {'13':'33','12':'31','11':'30','10':'29','9':'28','8':'26','7':'24','6':'23'}.get (major ,'')

def compute_x_uid (profile :DeviceProfile )->str :
    build_identity_str ='1698'+profile .hardware +profile .board +profile .brand +profile .device +profile .manufacturer +profile .model +profile .product +profile .tags +profile .build_type +profile .user +profile .resolution +profile .mac 
    uuid_part =java_uuid_from_hashes (java_string_hashcode (build_identity_str ),java_string_hashcode (profile .model ))
    return sha1_upper (f'{profile .android_id }|{uuid_part }')

def build_identity (profile :DeviceProfile ,app_channel :str ,version :str )->Identity :
    x_uid =compute_x_uid (profile )
    x_fingerprint ,ts ,_day0 =compute_fingerprint (x_uid ,current_time_ms ())
    headers ={'Accept':'application/json','Accept-Language':DEFAULT_ACCEPT_LANGUAGE ,'Referer':'api.cctv.cn','User-Agent':'cctv_app_tv','UID':profile .android_id ,'appChannel':app_channel ,'X-Uid':x_uid ,'X-Fingerprint':x_fingerprint ,'X-Version':version ,'Content-Type':'application/json; charset=utf-8','Connection':'Keep-Alive','Accept-Encoding':'gzip','Cache-Control':'no-cache'}
    return Identity (x_uid =x_uid ,x_fingerprint =x_fingerprint ,fingerprint_timestamp_ms =ts ,headers =headers )

def next_request_timestamp_ms ()->int :
    return current_time_ms ()

def fresh_headers (template :dict ,content_type :str ,accept =None ,force_ts =None )->dict :
    headers ={}
    if accept is not None :
        headers ['Accept']=accept 
    req_ts =force_ts if force_ts is not None else next_request_timestamp_ms ()
    headers ['X-Timestamp']=str (req_ts )
    headers ['X-Nonce']=str (uuid .uuid4 ())
    for key in ('Accept-Language', 'Referer', 'User-Agent', 'UID', 'appChannel', 'X-Uid', 'X-Fingerprint', 'X-Version'):
        if key in template:
            headers[key] = template[key]
    if content_type :
        headers ['Content-Type']=content_type 
    for key in ('Connection','Accept-Encoding','Cache-Control'):
        if key in template :
            headers [key ]=template [key ]
    return headers 

def compact_json_bytes (value ,escape_forward_slashes :bool )->bytes :
    text =json .dumps (value ,separators =(',',':'),ensure_ascii =False ,sort_keys =True )
    if escape_forward_slashes :
        text =text .replace ('/','\\/')
    return text .encode ('utf-8')

def normalize_aes_key (value :str )->bytes :
    raw =value .encode ('utf-8')
    return (raw +b'\x00'*32 )[:32 ]

def aes_gcm_decrypt_b64 (value :str ,key :str )->str :
    try :
        raw =base64 .b64decode (value ,validate =True )
    except (binascii .Error ,ValueError )as e :
        raise YsptpError (f'base64 decode failed: {e }')
    if len (raw )<=12 :
        raise YsptpError ('AES-GCM payload too short')
    try :
        plain =aes_gcm_decrypt (normalize_aes_key (key ),raw [:12 ],raw [12 :])
    except ValueError :
        raise YsptpError ('AES-GCM decrypt failed')
    try :
        return plain .decode ('utf-8')
    except UnicodeDecodeError as e :
        raise YsptpError (f'AES-GCM plaintext is not UTF-8: {e }')

def aes_gcm_encrypt_b64 (value :str ,key :str )->str :
    nonce =secrets .token_bytes (12 )
    try :
        encrypted =aes_gcm_encrypt (normalize_aes_key (key ),nonce ,value .encode ('utf-8'))
    except ValueError :
        raise YsptpError ('AES-GCM encrypt failed')
    return base64 .b64encode (nonce +encrypted ).decode ('ascii')

def rsa_encrypt_device_id (device_id :str )->str :
    try :
        der =base64 .b64decode (RSA_PUBLIC_KEY_B64 ,validate =True )
    except (binascii .Error ,ValueError )as e :
        raise YsptpError (f'RSA public key base64 decode failed: {e }')
    n ,e =parse_spki_rsa_pubkey (der )
    k =(n .bit_length ()+7 )//8 
    hlen =32 
    chunk_size =k -2 *hlen -2 
    out =bytearray ()
    data =device_id .encode ('utf-8')
    for i in range (0 ,len (data ),chunk_size ):
        chunk =data [i :i +chunk_size ]
        out +=rsa_oaep_sha256_encrypt (der ,chunk ,secrets .token_bytes (hlen ))
    return base64 .b64encode (bytes (out )).decode ('ascii')

def report_model_from_build (profile :DeviceProfile )->str :
    return profile .model .replace (profile .manufacturer ,'').replace (' ','')

def app_start_field (value ,limit :int )->str :
    return str (value )[:limit ]if limit >=0 else str (value )

def build_report_common_value (profile :DeviceProfile ,x_uid :str ,app_channel :str ,version :str ,sdk_version :str ,data_time_ms :int )->dict :
    model =profile .report_model or report_model_from_build (profile )
    return {'cctv_id':app_start_field (x_uid ,64 ),'device_id':app_start_field (profile .android_id ,64 ),'idfa':'','idfv':'','user_id':'','app_key':app_start_field (REPORT_APP_KEY ,64 ),'imei':'','android_id':app_start_field (profile .android_id ,64 ),'mac':app_start_field (profile .mac ,64 ),'device_builder_type':app_start_field (profile .build_type ,64 ),'device_hardware':app_start_field (profile .hardware ,64 ),'device_board':app_start_field (profile .board ,64 ),'device_brand':app_start_field (profile .brand ,64 ),'device_params':app_start_field (profile .device ,64 ),'device_display':app_start_field (profile .display ,64 ),'device_version_id':app_start_field (profile .version_id ,64 ),'device_host':app_start_field (profile .host ,128 ),'device_product':app_start_field (profile .product ,64 ),'device_tags':app_start_field (profile .tags ,64 ),'device_user':app_start_field (profile .user ,30 ),'device_fingerprint':app_start_field (profile .fingerprint ,128 ),'device_manufacturer':app_start_field (profile .manufacturer ,64 ),'device_model':app_start_field (model ,50 ),'device_resolution':app_start_field (profile .resolution ,20 ),'system_type':'Android','device_type':'TV','app_language':'CHINESE','app_version':app_start_field (version ,30 ),'sdk_version':app_start_field (sdk_version ,30 ),'os_version':app_start_field (infer_os_version (profile ),20 ),'app_channel':app_start_field (app_channel ,50 ),'data_time':app_start_field (data_time_ms ,13 )}

def build_app_start_body (profile :DeviceProfile ,x_uid :str ,app_channel :str ,version :str ,data_time_ms :int )->dict :
    return {'key':'app_start_d1','value':build_report_common_value (profile ,x_uid ,app_channel ,version ,'',data_time_ms )}

def build_collect_headers (profile :DeviceProfile )->dict :
    release =infer_os_version (profile )
    return {'Content-type':'application/x-www-form-urlencoded','Charset':'UTF-8','User-Agent':'Dalvik/2.1.0 (Linux; U; Android '+(release if release else 'Android')+f'; {profile .model } Build/{profile .version_id })','Connection':'Keep-Alive','Accept-Encoding':'gzip'}

def parse_result_code (value )->int |None :
    if isinstance (value ,dict ):
        for key in ('result','code','errCode','errcode','ret'):
            if key in value :
                raw =value [key ]
                if isinstance (raw ,bool ):
                    continue 
                if isinstance (raw ,int ):
                    return raw 
                if isinstance (raw ,str ):
                    try :
                        return int (raw )
                    except ValueError :
                        pass 
        for key in ('data','error','response'):
            if key in value :
                found =parse_result_code (value [key ])
                if found is not None :
                    return found 
    return None 

def extract_guid (value )->str :
    if isinstance (value ,dict ):
        data =value .get ('data')
        if isinstance (data ,dict ):
            guid =data .get ('guid')
            if isinstance (guid ,str ):
                return guid 
    return ''

def root_headers (version :str )->dict :
    return {'X-Uid':'ROOT','X-Fingerprint':'ROOT','X-Nonce':str (uuid .uuid4 ()),'X-Timestamp':str (next_request_timestamp_ms ()),'X-Version':version ,'UID':'ROOT','Referer':'api.cctv.cn','User-Agent':'cctv_app_tv','appChannel':'ROOT','Connection':'Keep-Alive','Accept-Encoding':'gzip'}

def build_vdn_appcommon (version :str )->str :
    return json .dumps ({'adid':'','av':version ,'an':VDN_APP_NAME ,'ap':'cctv_app_tv'},separators =(',',':'),ensure_ascii =False ,sort_keys =True )

def url_host (url :str )->str :
    try :
        return urllib .parse .urlsplit (url ).hostname or ''
    except ValueError :
        return ''

def live_playback_host_needs_signed_headers (host :str )->bool :
    lower =host .lower ()
    return 'liveali'in lower or 'liveten'in lower 

def default_cctv_playback_headers (uid :str )->dict :
    return {'UID':uid ,'APPID':AK ,'Referer':'api.cctv.cn','User-Agent':'cctv_app_tv'}

def cctv_playback_headers_for_entry (entry :ChannelEntry )->dict :
    headers =default_cctv_playback_headers (entry .android_id )
    for key in ('UID','APPID','APPRANDOMSTR','Referer','User-Agent','APPSIGN'):
        value =entry .playback_headers .get (key )
        if value :
            headers [key ]=value 
    return headers 

def entry_missing_signed_playback_headers (entry :ChannelEntry )->bool :
    host =entry .final_host or url_host (entry .final_url )
    if not live_playback_host_needs_signed_headers (host ):
        return False 
    for key in ('APPID','APPSIGN','APPRANDOMSTR'):
        value =entry .playback_headers .get (key ,'')
        if not value .strip ():
            return True 
    return False 

def ts_path_matches_final_url (ts_path :str ,final_url :str )->bool :
    try :
        parsed =urllib .parse .urlsplit (final_url )
    except ValueError :
        return False 
    prefix =parsed .path 
    if prefix .endswith ('.m3u8'):
        prefix =prefix [:-len ('.m3u8')]
    return bool (prefix )and ts_path .startswith (prefix )

def generate_app_random_str ()->str :
    return f'{secrets .randbits (32 ):08x}-0000-{secrets .randbits (32 )&65535 :04x}-0000-00000000{secrets .randbits (32 )&65535 :04x}'

def compute_vdn_code (app_secret :str ,random_str =None ):
    r =random_str if random_str is not None else generate_app_random_str ()
    return (md5_hex (f'{AK }{app_secret }{r }'),r )

def is_ts_url (value :str )->bool :
    try :
        path =urllib .parse .urlsplit (value ).path 
    except ValueError :
        return False 
    return path .lower ().endswith ('.ts')

def _rs_lines (text :str ):
    norm =text .replace ('\r\n','\n')
    lines =norm .split ('\n')
    if norm .endswith ('\n'):
        lines .pop ()
    return [ln [:-1 ]if ln .endswith ('\r')else ln for ln in lines ]

def rewrite_playlist_urls (text :str ,base_url :str )->str :
    try :
        parts =urllib .parse .urlsplit (base_url )
        has_base =bool (parts .scheme and parts .netloc )
    except ValueError :
        has_base =False 
    out =[]
    for line in _rs_lines (text ):
        stripped =line .strip ()
        if not stripped :
            out .append (line )
        elif stripped .startswith ('#'):
            if has_base :
                line =re .sub (r'URI="([^"]+)"',lambda m :'URI="'+urllib .parse .urljoin (base_url ,m .group (1 ))+'"',line )
            out .append (line )
        elif has_base :
            out .append (urllib .parse .urljoin (base_url ,stripped ))
        else :
            out .append (stripped )
    return ''.join ((ln +'\n'for ln in out ))

def header_value_clean (value :str )->str :
    return value .replace ('\r','').replace ('\n','')

def form_urlencode_value (s :str )->str :
    out =[]
    for byte in s .encode ('utf-8'):
        ch =chr (byte )
        if ch .isascii ()and (ch .isalnum ()or ch in '*-._'):
            out .append (ch )
        elif byte ==32 :
            out .append ('+')
        else :
            out .append (f'%{byte :02X}')
    return ''.join (out )

def form_encode (pairs )->bytes :
    return '&'.join ((f'{form_urlencode_value (k )}={form_urlencode_value (v )}'for k ,v in pairs )).encode ('utf-8')

def _normalize_network_error (e :Exception )->str :
    if isinstance (e ,ConnectionRefusedError ):
        return f'connection refused: {e }'
    if isinstance (e ,ConnectionResetError ):
        return f'connection reset by peer: {e }'
    if isinstance (e ,(socket .timeout ,TimeoutError )):
        return f'operation timed out: {e }'
    if isinstance (e ,socket .gaierror ):
        return f'failed to lookup address: {e }'
    if isinstance (e ,urllib .error .URLError ):
        reason =e .reason 
        if isinstance (reason ,Exception ):
            return _normalize_network_error (reason )
        return f'network error: {e }'
    return f'network error: {e }'

class HttpResponse :
    def __init__ (self ,status :int ,reason :str ,headers :dict ,body :bytes ):
        self .status =status 
        self .reason =reason 
        self .headers =headers 
        self .body =body 
    def text (self )->str :
        return self .body .decode ('utf-8',errors ='replace')

class HttpClient :
    def __init__ (self ,timeout :float ,insecure_tls :bool ):
        self ._timeout =max (timeout ,0.1 )
        if insecure_tls :
            self ._ctx =ssl ._create_unverified_context ()
        else :
            self ._ctx =ssl .create_default_context ()
        jar =http .cookiejar .CookieJar ()
        self ._opener =urllib .request .build_opener (urllib .request .ProxyHandler ({}),urllib .request .HTTPCookieProcessor (jar ),_CastPooledHTTPHandler (_cast_pool ),_CastPooledHTTPSHandler (_cast_pool ,self ._ctx ))
        self ._jar =jar 
    def _send (self ,method :str ,url :str ,headers :dict ,data :bytes |None )->HttpResponse :
        req =urllib .request .Request (url ,data =data ,method =method )
        for k ,v in headers .items ():
            req .add_header (k ,v )
        try :
            try :
                with self ._opener .open (req ,timeout =self ._timeout )as resp :
                    status =resp .status 
                    reason =resp .reason or ''
                    hdrs ={k .lower ():v for k ,v in resp .headers .items ()}
                    body =resp .read ()
            except urllib .error .HTTPError as e :
                status =e .code 
                reason =e .reason or ''
                try :
                    hdrs ={k .lower ():v for k ,v in e .headers .items ()}if e .headers else {}
                except Exception :
                    hdrs ={}
                try :
                    body =e .read ()
                except Exception :
                    body =b''
        except Exception as e :
            raise YsptpError (_normalize_network_error (e ))
        if 'gzip'in hdrs .get ('content-encoding','').lower ():
            try :
                body =gzip .decompress (body )
            except (OSError ,EOFError ):
                pass 
        return HttpResponse (status ,reason ,hdrs ,body )
    def get (self ,url :str ,headers :dict )->HttpResponse :
        return self ._send ('GET',url ,headers ,None )
    def post_bytes (self ,url :str ,headers :dict ,data :bytes )->HttpResponse :
        return self ._send ('POST',url ,headers ,data )
    def post_json (self ,url :str ,headers :dict ,body )->HttpResponse :
        data =json .dumps (body ,separators =(',',':'),ensure_ascii =False ,sort_keys =True ).encode ('utf-8')
        return self ._send ('POST',url ,headers ,data )
    def post_form (self ,url :str ,headers :dict ,pairs )->HttpResponse :
        return self ._send ('POST',url ,headers ,form_encode (pairs ))

def response_json (resp :HttpResponse ):
    status =resp .status 
    text =resp .text ()
    try :
        value =json .loads (text )
    except ValueError :
        value =None 
    return (status ,text ,value )

def http_status_text (status :int ,reason :str )->str :
    return f'{status } {reason }'.strip ()if reason else str (status )

class ResolverState :
    def __init__ (self ):
        self .cache :dict [str ,ChannelEntry ]={}
        self .playlist_cache :dict [str ,PlaylistCacheEntry ]={}
        self .background_refreshing :dict [str ,float ]={}
        self .channel_failures :dict [str ,tuple [float ,str ,int ]]={}
        self .generation =0 
        self .session_generation =0 
        self .sessions :dict [int ,AppSession ]={}
        self .channel_slot_map :dict [str ,int ]={}
        self .slot_last_reset :dict [int ,float ]={}
        self .last_control_request_at =0.0 
        self .last_business_end_at =0.0 
        self .refreshing_channel =''
        self .last_error =''
        self .last_error_at =0.0 
        self .identity_reset_error_count =0 
        self .channel_last_access :dict [str ,float ]={}
        self .identity_reset_count =0 
        self .last_identity_reset_at =0.0 
        self .last_identity_reset_reason =''
        self .ad_display =False 
        self .zap_channel =''
        self .zap_time =0.0 
        self .zap_pending =''
        self .zap_generation =0 
        self .zap_times :dict [str ,float ]={}
        self .zap_pending_channels :set [str ]=set ()
        self .zap_generations :dict [str ,int ]={}
        self .last_device_wipe_at =0.0 
        self .device_wipe_day =''
        self .device_wipe_count =0 
    @property 
    def app_session (self ):
        return self .sessions .get (0 )or (list (self .sessions .values ())[0 ]if self .sessions else None )
    @app_session .setter 
    def app_session (self ,val ):
        if val is not None :
            self .sessions [0 ]=val 
        else :
            self .sessions .pop (0 ,None )

@dataclasses.dataclass
class AppSession :
    profile :DeviceProfile 
    identity :Identity 
    client :HttpClient 
    session_key :str 
    cloud_guid :str 
    version :str 
    screen_param :str 
    cast_model :str 
    created_at :float 
    generation :int 
    last_heartbeat_at :float 
    heartbeat_count :int 
    last_heartbeat_result :str 
    last_heartbeat_error :str 
    linked_channels :set =dataclasses .field (default_factory =set )

class RefreshQueue :
    def __init__ (self ):
        self .cond =threading .Condition ()
        self .queued :collections .deque [str ]=collections .deque ()
        self .queued_channels :dict [str ,float ]={}
        self .running_channel =''
        self .running_started_at =0.0 
        self .enqueued_total =0 
        self .dropped_total =0 
        self .completed_total =0 
        self .failed_total =0 
        self .last_enqueued_at =0.0 
        self .last_finished_at =0.0 
        self .last_dropped_at =0.0 
        self .last_drop_reason =''

class HttpQueue :
    def __init__ (self ):
        self .cond =threading .Condition ()
        self .queued :collections .deque =collections .deque ()
        self .active_workers =0 
        self .enqueued_total =0 
        self .rejected_total =0 
        self .completed_total =0 
        self .panicked_total =0 
        self .last_enqueued_at =0.0 
        self .last_completed_at =0.0 
        self .last_rejected_at =0.0 

class Resolver :
    def __init__ (self ,args :argparse .Namespace ):
        self .args =args 
        self .generic_client =HttpClient (args .timeout ,args .insecure_tls )
        self .state =ResolverState ()
        self .state_cast_lock =threading .Lock ()
        self .control_cast_lock =threading .RLock ()
        self .playlist_cast_locks_cast_lock =threading .Lock ()
        self .playlist_cast_locks :dict [str ,threading .Lock ]={}
        self .refresh_queue =RefreshQueue ()
        self .http_queue =HttpQueue ()
        self .state .cache =load_cache (args .meta_json )
    def start_heartbeat (self ):
        def loop ():
            while True :
                time .sleep (max (self .args .heartbeat_interval ,1.0 ))
                try :
                    self .send_heartbeat ()
                except Exception :
                    pass 
        t =threading .Thread (target =loop ,daemon =True ,name ='heartbeat-keeper')
        t .start ()
    def start_refresh_worker (self ):
        t =threading .Thread (target =self .refresh_worker_loop ,daemon =True ,name ='refresh-worker')
        t .start ()
    def enqueue_background_refresh (self ,channel :str ):
        now =now_f64 ()
        q =self .refresh_queue 
        with q .cond :
            if q .running_channel ==channel or channel in q .queued_channels :
                return ('already_active','')
            limit =int (self .args .background_refresh_queue_limit )
            if limit ==0 or len (q .queued )>=limit :
                q .dropped_total +=1 
                q .last_dropped_at =now 
                if limit ==0 :
                    q .last_drop_reason =f'background refresh queue disabled; channel={channel }'
                else :
                    q .last_drop_reason =f'background refresh queue full ({len (q .queued )}/{limit }); channel={channel }'
                return ('rejected',q .last_drop_reason )
            q .queued .append (channel )
            q .queued_channels [channel ]=now 
            q .enqueued_total +=1 
            q .last_enqueued_at =now 
            q .cond .notify ()
            return ('enqueued','')
    def refresh_worker_loop (self ):
        q =self .refresh_queue 
        while True :
            with q .cond :
                while not q .queued :
                    q .cond .wait ()
                channel =q .queued .popleft ()
                q .queued_channels .pop (channel ,None )
                q .running_channel =channel 
                q .running_started_at =now_f64 ()
            ok =self .refresh_channel_background (channel )
            with q .cond :
                q .running_channel =''
                q .running_started_at =0.0 
                q .last_finished_at =now_f64 ()
                if ok :
                    q .completed_total +=1 
                else :
                    q .failed_total +=1 
    @contextlib .contextmanager 
    def control_request_slot (self ,_label :str ):
        min_interval =max (0.0 ,float (self .args .refresh_interval ))
        while True :
            with self .state_cast_lock :
                last =self .state .last_control_request_at 
                wait =0.0 if last <=0.0 else min_interval -(now_f64 ()-last )
            if wait <=0.0 :
                break 
            time .sleep (wait )
        jitter =self .control_step_jitter_duration ()
        if jitter is not None :
            time .sleep (jitter )
        try :
            yield 
        finally :
            with self .state_cast_lock :
                self .state .last_control_request_at =now_f64 ()
    def control_step_jitter_duration (self ):
        min_ms =int (self .args .control_step_jitter_min_ms )
        max_ms =int (self .args .control_step_jitter_max_ms )
        if max_ms ==0 :
            return None 
        upper =max (max_ms ,min_ms )
        span =upper -min_ms 
        extra =secrets .randbelow (span +1 )if span else 0 
        return (min_ms +extra )/1000.0 
    def app_session_fresh (self ,sess :AppSession )->bool :
        return float (self .args .session_ttl )<=0.0 or now_f64 ()-sess .created_at <float (self .args .session_ttl )
    def app_session_ttl_remaining (self ,sess :AppSession ):
        if float (self .args .session_ttl )<=0.0 :
            return None 
        return float (self .args .session_ttl )-(now_f64 ()-sess .created_at )
    def slot_device_json_path (self ,slot :int )->str :
        base =self .args .device_json 
        if slot ==0 :
            return base 
        root ,ext =os .path .splitext (base )
        return f'{root }-slot{slot }{ext }'
    def evict_idle_links (self ,app_session ,idle_sec =15.0 ):
        now =now_f64 ()
        with self .state_cast_lock :
            last =dict (self .state .channel_last_access )
        for ch_slug in list (app_session .linked_channels ):
            if now -last .get (ch_slug ,0.0 )>idle_sec :
                app_session .linked_channels .discard (ch_slug )
    def zap_debounced (self ,channel :str )->bool :
        if channel in TRUE_4K_CHANNELS :
            return False 
        try :
            debounce =float (getattr (self .args ,'zap_debounce',10.0 ))
        except (TypeError ,ValueError ):
            debounce =10.0 
        if debounce <=0.0 :
            return False 
        now =now_f64 ()
        with self .state_cast_lock :
            entry =self .state .cache .get (channel )
            if entry is not None and entry .fresh (now )and not entry_missing_signed_playback_headers (entry ):
                return False 
            sess =self .state .sessions .get (0 )
            if sess is not None and channel in sess .linked_channels and entry is not None and (now -entry .expires_at <30.0 ):
                return False 
            self .state .zap_channel =channel 
            if channel in self .state .zap_pending_channels :
                return True 
            ch_zap_time =self .state .zap_times .get (channel ,0.0 )
            if ch_zap_time <=0.0 or (now -ch_zap_time >max (debounce *3.0 ,30.0 )):
                ch_zap_time =now 
                self .state .zap_times [channel ]=now 
                self .state .zap_time =now 
            if now -ch_zap_time <debounce :
                self .state .zap_pending =channel 
                self .state .zap_pending_channels .add (channel )
                self .state .zap_generation +=1 
                gen =self .state .zap_generations .get (channel ,0 )+1 
                self .state .zap_generations [channel ]=gen 
                delay =max (0.1 ,debounce -(now -ch_zap_time ))
                threading .Thread (target =self ._zap_resolve_worker ,args =(channel ,gen ,delay ),daemon =True ).start ()
                return True 
            return False 
    def _zap_resolve_worker (self ,channel :str ,gen :int ,delay :float ):
        time .sleep (delay )
        now =now_f64 ()
        with self .state_cast_lock :
            if gen !=self .state .zap_generations .get (channel ,0 ):
                self .state .zap_pending_channels .discard (channel )
                return 
            last_acc =self .state .channel_last_access .get (channel ,0.0 )
            if (now -last_acc >max (delay +2.0 ,12.0 ))or (self .state .zap_channel !=channel and now -last_acc >5.0 ):
                self .state .zap_pending_channels .discard (channel )
                self .state .zap_times .pop (channel ,None )
                if self .state .zap_pending ==channel :
                    self .state .zap_pending =''
                return 
        try :
            self .ensure_channel (channel ,force =True )
            log (f'[{channel }] 高码率后台预取完成, 继续停留将自动升级',min_interval =10.0 )
        except Exception as e :
            log (f'[{channel }] 高码率后台预取失败: {e }, 继续 1080p',min_interval =10.0 )
        finally :
            with self .state_cast_lock :
                self .state .zap_pending_channels .discard (channel )
                if self .state .zap_pending ==channel :
                    self .state .zap_pending =''
    def rotate_device_on_400 (self ,reason :str )->bool :
        now =now_f64 ()
        with self .state_cast_lock :
            if now -self .state .last_device_wipe_at <300.0 :
                return False 
            day =time .strftime ('%Y-%m-%d',time .localtime (now ))
            if self .state .device_wipe_day !=day :
                self .state .device_wipe_day =day 
                self .state .device_wipe_count =0 
            if self .state .device_wipe_count >=5 :
                log ('[设备] 24小时内已自动换新身份 5 次，停止自动更换，请手动检查网络或设备',min_interval =60.0 )
                return False 
            self .state .last_device_wipe_at =now 
            self .state .device_wipe_day =day 
            self .state .device_wipe_count +=1 
            wipe_no =self .state .device_wipe_count 
            target =self .slot_device_json_path (0 )
            self .state .sessions .pop (0 ,None )
            self .state .cache .clear ()
            self .state .playlist_cache .clear ()
            self .state .channel_failures .clear ()
            self .state .channel_last_access .clear ()
        create_and_save_new_device (target )
        log (f'[设备] 检测到 400 ({reason })，旧身份已废弃，换新设备身份 (5分钟内仅一次，今日第 {wipe_no } 次)')
        return True 
    def get_slot_for_channel (self ,channel :str )->int :
        return 0 
    def ensure_slot_session (self ,slot :int )->AppSession :
        with self .state_cast_lock :
            sess =self .state .sessions .get (slot )
            if sess is not None and self .app_session_fresh (sess ):
                rem =self .app_session_ttl_remaining (sess )
                if rem is None or rem >300.0 :
                    return sess 
        self .control_cast_lock .acquire ()
        try :
            with self .state_cast_lock :
                sess =self .state .sessions .get (slot )
                if sess is not None and self .app_session_fresh (sess ):
                    rem =self .app_session_ttl_remaining (sess )
                    if rem is None or rem >300.0 :
                        return sess 
            with self .state_cast_lock :
                self .state .session_generation +=1 
                gen =self .state .session_generation 
            target_json =self .slot_device_json_path (slot )
        finally :
            self .control_cast_lock .release ()
        sess =self .bootstrap_session (gen ,save_to_disk =True ,fast =True ,device_json =target_json )
        self .control_cast_lock .acquire ()
        try :
            with self .state_cast_lock :
                cur =self .state .sessions .get (slot )
                if cur is None or not self .app_session_fresh (cur )or cur .generation <gen :
                    self .state .sessions [slot ]=sess 
                else :
                    sess =cur 
        finally :
            self .control_cast_lock .release ()
        return sess 
    def record_recoverable_error (self ,reason :str )->bool :
        if not is_identity_recoverable_error (reason ):
            return False 
        threshold =int (self .args .identity_reset_error_threshold )
        if threshold ==0 :
            return False 
        with self .state_cast_lock :
            if self .state .last_identity_reset_at >0.0 and now_f64 ()-self .state .last_identity_reset_at <float (self .args .identity_reset_cooldown ):
                return False 
            self .state .identity_reset_error_count =min (self .state .identity_reset_error_count +1 ,2 **31 -1 )
            should_reset =self .state .identity_reset_error_count >=threshold 
        try :
            self .write_meta ()
        except Exception :
            pass 
        return False 
    def clear_recoverable_error_count (self ):
        with self .state_cast_lock :
            self .state .identity_reset_error_count =0 
    def is_channel_in_cooldown (self ,channel :str )->bool :
        with self .state_cast_lock :
            fail =self .state .channel_failures .get (channel )
            if fail is None :
                return False 
            failed_at ,_ ,fail_count =fail 
            if fail_count <=1 :
                cooldown =15.0 
            elif fail_count ==2 :
                cooldown =60.0 
            else :
                cooldown =120.0 
            return (now_f64 ()-failed_at )<cooldown 
    def get_channel_failure_info (self ,channel :str ):
        with self .state_cast_lock :
            return self .state .channel_failures .get (channel )
    def clear_channel_cooldown (self ,channel :str ):
        with self .state_cast_lock :
            self .state .channel_failures .pop (channel ,None )
    def ensure_channel (self ,channel :str ,force :bool =False )->ChannelEntry :
        now =now_f64 ()
        if not force :
            with self .state_cast_lock :
                entry =self .state .cache .get (channel )
                if entry is not None :
                    if entry .fresh (now )and (not entry_missing_signed_playback_headers (entry )):
                        return entry 
                    if entry .stale_usable (now ,float (self .args .stale_while_refresh_ttl ))and (not entry_missing_signed_playback_headers (entry )):
                        retry_at =entry .last_refresh_failed_at +float (self .args .refresh_error_cooldown )
                        started =self .state .background_refreshing .get (channel )
                        should_refresh =now >=retry_at and (started is None or now -started >300.0 )
                        clone =entry 
                        if should_refresh :
                            self .state .background_refreshing [channel ]=now 
                            status ,reason =self .enqueue_background_refresh (channel )
                            if status =='rejected':
                                self .state .background_refreshing .pop (channel ,None )
                                e2 =self .state .cache .get (channel )
                                if e2 is not None :
                                    e2 .last_refresh_error =reason 
                                    e2 .last_refresh_failed_at =now 
                        return clone 
                fail =self .state .channel_failures .get (channel )
                if fail is not None :
                    failed_at ,err_msg ,fail_count =fail 
                    if fail_count <=1 :
                        cooldown =15.0 
                    elif fail_count ==2 :
                        cooldown =60.0 
                    else :
                        cooldown =120.0 
                    elapsed =now -failed_at 
                    if elapsed <cooldown :
                        raise YsptpError (f'channel {channel } in cooldown ({int (elapsed )}s/{int (cooldown )}s): {err_msg }')
        with self .control_cast_lock :
            now =now_f64 ()
            if not force :
                with self .state_cast_lock :
                    entry =self .state .cache .get (channel )
                    if entry is not None and entry .fresh (now )and (not entry_missing_signed_playback_headers (entry )):
                        return entry 
            try :
                entry =self .refresh_channel_controlled (channel )
            except YsptpError as err :
                err_text =str (err )
                if 'HTTP 400'in err_text and self .rotate_device_on_400 (channel +':'+err_text [:60 ]):
                    try :
                        entry =self .refresh_channel_controlled (channel )
                    except Exception :
                        pass 
                    else :
                        self .clear_recoverable_error_count ()
                        try :
                            self .write_meta ()
                        except Exception :
                            pass 
                        return entry 
                # 35版：前台会话失效当场清会话，force重试重建新会话（照猫源）
                if is_session_invalidating_error (err_text ):
                    with self .state_cast_lock :
                        self .state .sessions .pop (0 ,None )
                with self .state_cast_lock :
                    self .state .last_error =err_text 
                    self .state .last_error_at =now_f64 ()
                    last_error =self .state .last_error 
                    last_error_at =self .state .last_error_at 
                    prev =self .state .channel_failures .get (channel )
                    fail_cnt =(prev [2 ]+1 )if prev else 1 
                    self .state .channel_failures [channel ]=(last_error_at ,last_error ,fail_cnt )
                    entry =self .state .cache .get (channel )
                    if entry is not None and entry .final_url and entry .stale_usable (last_error_at ,float (self .args .stale_while_refresh_ttl )):
                        entry .last_refresh_error =last_error 
                        entry .last_refresh_failed_at =last_error_at 
                        clone =entry 
                    else :
                        clone =None 
                did_reset =self .record_recoverable_error (err_text )
                if not did_reset :
                    try :
                        self .write_meta ()
                    except Exception :
                        pass 
                if did_reset or clone is None :
                    raise 
                return clone 
            self .clear_recoverable_error_count ()
            try :
                self .write_meta ()
            except Exception :
                pass 
            return entry 
    def refresh_channel_background (self ,channel :str )->bool :
        try :
            with self .control_cast_lock :
                now =now_f64 ()
                with self .state_cast_lock :
                    entry =self .state .cache .get (channel )
                    if (
                    entry is not None 
                    and entry .fresh (now )
                    and (entry .expires_at -now >180.0 )
                    and (not entry_missing_signed_playback_headers (entry ))
                    ):
                        return True 
                self .refresh_channel_controlled (channel )
                try :
                    self .write_meta ()
                except Exception :
                    pass 
            ok =True 
        except YsptpError as err :
            err_text =str (err )
            with self .state_cast_lock :
                self .state .last_error =err_text 
                self .state .last_error_at =now_f64 ()
                last_error =self .state .last_error 
                last_error_at =self .state .last_error_at 
                prev =self .state .channel_failures .get (channel )
                fail_cnt =(prev [2 ]+1 )if prev else 1 
                self .state .channel_failures [channel ]=(last_error_at ,last_error ,fail_cnt )
                entry =self .state .cache .get (channel )
                if entry is not None :
                    entry .last_refresh_error =last_error 
                    entry .last_refresh_failed_at =last_error_at 
                if is_session_invalidating_error (err_text ):
                    self .state .app_session =None 
            did_reset =self .record_recoverable_error (err_text )
            if not did_reset :
                try :
                    self .write_meta ()
                except Exception :
                    pass 
            ok =False 
        with self .state_cast_lock :
            self .state .background_refreshing .pop (channel ,None )
        return ok 
    def refresh_channel_controlled (self ,channel :str )->ChannelEntry :
        with self .state_cast_lock :
            wait =float (self .args .refresh_interval )-(now_f64 ()-self .state .last_business_end_at )
        if wait >0.0 :
            time .sleep (wait )
        with self .state_cast_lock :
            self .state .refreshing_channel =channel 
            self .state .generation +=1 
            generation =self .state .generation 
        log (f'[{channel }] 正在向央视频协议引擎请求直播源…',min_interval =10.0 )
        try :
            slot =self .get_slot_for_channel (channel )
            limit =int (getattr (self .args ,'links_per_device',6 ))
            app_session =self .ensure_slot_session (slot )
            if limit >0 and channel not in app_session .linked_channels and len (app_session .linked_channels )>=limit :
                self .evict_idle_links (app_session ,LINK_IDLE_TIMEOUT )
                if len (app_session .linked_channels )>=limit :
                    # 35版：配额满不再硬失败，淘汰最久没访问的linked台
                    while len (app_session .linked_channels )>=limit :
                        with self .state_cast_lock :
                            last =dict (self .state .channel_last_access )
                        lru =min (app_session .linked_channels ,key =lambda c :last .get (c ,0.0 ))
                        app_session .linked_channels .discard (lru )
            live_id =channel_by_name (channel )
            if live_id is None :
                raise YsptpError (f'unknown channel {channel }')
            entry =self .resolve_channel_once (app_session ,channel ,live_id ,generation )
            app_session .linked_channels .add (channel )
        except YsptpError as err :
            with self .state_cast_lock :
                self .state .last_business_end_at =now_f64 ()
                self .state .refreshing_channel =''
            raise 
        with self .state_cast_lock :
            self .state .last_business_end_at =now_f64 ()
            self .state .refreshing_channel =''
            self .state .cache [channel ]=entry 
            self .state .playlist_cache .pop (channel ,None )
            self .state .channel_failures .pop (channel ,None )
            self .state .identity_reset_error_count =0 
            self .state .last_error =''
            if channel in ('cctv4k','cctv164k','cctv8k'):
                rate_label ='4K超高清 (36M超高码率)'if entry .rate =='36p'else ('4K (10M码率)'if entry .rate =='10p'else '4K超高清')
            elif entry .rate =='10p':
                rate_label ='高码率 (10M码率)'
            elif entry .rate =='36p':
                rate_label ='超高码率 (36M码率)'
            else :
                rate_label =entry .rate_name or entry .rate or '高码率'
            if channel in ('cctv4k','cctv164k','cctv8k')and '8K'in rate_label :
                rate_label ='4K超高清 (36M超高码率)'
            log (f'[{channel }] 直播源获取成功 (清晰度: {rate_label })',min_interval =10.0 )
        return entry 
    def new_ytpaddr_client (self )->HttpClient :
        return HttpClient (float (self .args .timeout ),bool (self .args .insecure_tls ))
    def bootstrap_session (self ,generation :int ,device_state :DeviceState |None =None ,save_to_disk :bool =True ,fast :bool =False ,device_json :str ='' )->AppSession :
        target_json =device_json or self .args .device_json 
        if device_state is None :
            device_state ,existed =load_device_state (target_json )
            if (not existed or device_state .registered_at <=0.0 )and save_to_disk :
                device_state =default_device_state ()
                device_state .updated_at =now_f64 ()
                try :
                    save_device_state (target_json ,device_state )
                except OSError :
                    pass 
        profile =device_state .profile 
        app_channel ='dangbei'
        version ='1.4.1'
        identity =build_identity (profile ,app_channel ,version )
        device_state .x_uid =identity .x_uid 
        client =self .new_ytpaddr_client ()
        app_start =self .app_start_flow (client ,profile ,identity ,app_channel ,version )
        session_key =app_start .session_key 
        try :
            cloud_guid =self .cloud_registration_flow (identity ,identity .x_uid )
        except YsptpError as reg_err :
            raise YsptpError (f'cloud device registration failed: {reg_err }')
        if not cloud_guid and device_state .cloud_guid :
            cloud_guid =device_state .cloud_guid 
        if not cloud_guid :
            raise YsptpError ('cloud device registration failed: empty guid, fallback to 1080p')
        now =now_f64 ()
        device_state .x_uid =identity .x_uid 
        device_state .updated_at =now 
        if cloud_guid :
            device_state .cloud_guid =cloud_guid 
            if device_state .registered_at <=0.0 :
                device_state .registered_at =now 
        if save_to_disk :
            try :
                save_device_state (target_json ,device_state )
            except OSError :
                pass 
        hb =self .heartbeat_flow (profile ,identity ,app_channel ,version ,cloud_guid )
        def _bg_telemetry ():
            try :
                self .collect_report (profile ,{'key':'app_start_d1','value':build_report_common_value (profile ,identity .x_uid ,app_channel ,version ,COLLECT_SDK_VERSION ,current_time_ms ())})
            except Exception :
                pass 
            try :
                self .dictionary_obtain (version )
            except Exception :
                pass 
            if cloud_guid :
                try :
                    self .device_info_report_flow (profile ,identity ,app_channel ,version ,cloud_guid )
                except Exception :
                    pass 
            try :
                self .index_flow (client ,identity ,app_channel )
            except Exception :
                pass 
            try :
                self .warmup_flow (client ,identity ,version )
            except Exception :
                pass 
        threading .Thread (target =_bg_telemetry ,daemon =True ,name ='telemetry-worker').start ()
        return AppSession (profile =profile ,identity =identity ,client =client ,session_key =session_key ,cloud_guid =cloud_guid ,version =version ,screen_param =device_state .screen_param ,cast_model =device_state .cast_model ,created_at =now_f64 (),generation =generation ,last_heartbeat_at =now_f64 (),heartbeat_count =1 ,last_heartbeat_result =hb ,last_heartbeat_error ='')
    def collect_report (self ,profile :DeviceProfile ,body :dict )->None :
        headers =build_collect_headers (profile )
        resp =self .generic_client .post_form (COLLECT_REPORT_URL ,headers ,[('info',json .dumps (body ,separators =(',',':'),ensure_ascii =False ,sort_keys =True ))])
        if not 200 <=resp .status <300 :
            raise YsptpError (f'collect report HTTP {http_status_text (resp .status ,resp .reason )}')
    def dictionary_obtain (self ,version :str )->None :
        with self .control_request_slot ('dictionary_obtain'):
            resp =self .generic_client .post_bytes (DICTIONARY_URL ,root_headers (version ),b'')
        if not 200 <=resp .status <300 :
            raise YsptpError (f'dictionary HTTP {http_status_text (resp .status ,resp .reason )}')
    def app_start_flow (self ,client :HttpClient ,profile :DeviceProfile ,identity :Identity ,app_channel :str ,version :str )->AppStartResult :
        last =''
        for attempt in range (1 ,3 ):
            if attempt >1 :
                time .sleep (float (attempt -1 ))
            with self .control_request_slot ('app_start'):
                token_time =current_time_ms ()
                xfp ,ts ,_day0 =compute_fingerprint (identity .x_uid ,token_time )
                identity .x_fingerprint =xfp 
                identity .fingerprint_timestamp_ms =ts 
                identity .headers ['X-Fingerprint']=xfp 
                body =build_app_start_body (profile ,identity .x_uid ,app_channel ,version ,current_time_ms ())
                payload =compact_json_bytes (body ,True )
                headers =fresh_headers (identity .headers ,'application/json','application/json',ts )
                headers ['UID']=''
                resp =client .post_bytes (APP_START_URL ,headers ,payload )
                status ,text ,value =response_json (resp )
                if 200 <=status <300 :
                    data =value .get ('data')if isinstance (value ,dict )else None 
                    encrypted =''
                    if isinstance (data ,dict ):
                        key_val =data .get ('key',data )
                        encrypted =key_val if isinstance (key_val ,str )else ''
                    elif isinstance (data ,str ):
                        encrypted =data 
                    if encrypted :
                        session_key =aes_gcm_decrypt_b64 (encrypted ,xfp [:32 ])
                        return AppStartResult (session_key =session_key )
                last =f'app/start HTTP {status }: {text [:300 ]}'
        raise YsptpError (last )
    def cloud_registration_flow (self ,identity :Identity ,cloud_device_id :str )->str :
        body ={'device_name':DEFAULT_DEVICE_NAME ,'device_id':rsa_encrypt_device_id (cloud_device_id )}
        with self .control_request_slot ('cloud_get'):
            resp =self .generic_client .post_json (CLOUD_GET_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
        _ ,_ ,value =response_json (resp )
        result =parse_result_code (value )
        if result ==RESULT_OK :
            return extract_guid (value )
        if result !=RESULT_NEEDS_REGISTER and result !=RESULT_GET_MISSING_OR_INVALID :
            return ''
        last_result =None 
        guid =''
        for _ in range (2 ):
            with self .control_request_slot ('cloud_register'):
                resp =self .generic_client .post_json (CLOUD_REGISTER_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
            _ ,_ ,value =response_json (resp )
            last_result =parse_result_code (value )
            guid =extract_guid (value )
            if guid or last_result !=RESULT_REGISTER_RETRY_LATER :
                break 
        if guid :
            return guid 
        if last_result in (RESULT_OK ,RESULT_REGISTERED_ELSEWHERE ,RESULT_GET_MISSING_OR_INVALID ):
            with self .control_request_slot ('cloud_get_after_register'):
                resp =self .generic_client .post_json (CLOUD_GET_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
            _ ,_ ,value =response_json (resp )
            return extract_guid (value )
        return ''
    def device_info_report_flow (self ,profile :DeviceProfile ,identity :Identity ,app_channel :str ,version :str ,cloud_guid :str )->None :
        with self .control_request_slot ('device_info_report'):
            value =build_report_common_value (profile ,identity .x_uid ,app_channel ,version ,'',current_time_ms ())
            sdk_int =infer_sdk_int (profile )
            system_info =infer_os_version (profile )
            if sdk_int :
                system_info =sdk_int if not system_info else f'{system_info }/{sdk_int }'
            value ['version']=version 
            value ['network_status']='WiFi'
            value ['device_info']=f'{profile .brand }-{profile .model }'
            value ['manufacturer']=profile .manufacturer 
            value ['cpu_info']=''
            value ['chip_info']=profile .hardware 
            value ['ram_info']=''
            value ['memory_info']=''
            value ['system_info']=system_info 
            value ['guid']=cloud_guid 
            body ={'key':'app_device_info','value':value }
            resp =self .generic_client .post_json (REPORT_SINGLE_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
            if not 200 <=resp .status <300 :
                raise YsptpError (f'device info HTTP {http_status_text (resp .status ,resp .reason )}')
    def heartbeat_flow (self ,profile :DeviceProfile ,identity :Identity ,app_channel :str ,version :str ,cloud_guid :str )->str :
        with self .control_request_slot ('heartbeat'):
            value =build_report_common_value (profile ,identity .x_uid ,app_channel ,version ,'',current_time_ms ())
            value ['network_type']='WiFi'
            value ['guid']=cloud_guid 
            value ['other']=''
            body ={'key':'app_heartbeat','value':value }
            resp =self .generic_client .post_json (REPORT_SINGLE_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
            status ,_text ,value =response_json (resp )
            if not 200 <=status <300 :
                raise YsptpError (f'heartbeat HTTP {status }')
            code =parse_result_code (value )
            return ''if code is None else str (code )
    def index_flow (self ,client :HttpClient ,identity :Identity ,app_channel :str )->None :
        body ={'channel':app_channel ,'source':'application'}
        with self .control_request_slot ('index'):
            resp =client .post_json (INDEX_URL ,fresh_headers (identity .headers ,'application/json','application/json',None ),body )
            if not 200 <=resp .status <300 :
                raise YsptpError (f'index HTTP {http_status_text (resp .status ,resp .reason )}')
    def warmup_flow (self ,client :HttpClient ,identity :Identity ,version :str )->None :
        appcommon =build_vdn_appcommon (version )
        with self .control_request_slot ('drm_config'):
            resp =client .post_form (DRM_CONFIG_URL ,fresh_headers (identity .headers ,'application/x-www-form-urlencoded',None ,None ),[('appcommon',appcommon )])
            if not 200 <=resp .status <300 :
                raise YsptpError (f'drm config HTTP {http_status_text (resp .status ,resp .reason )}')
        url =f'{VERSION_CONFIG_URL }?appcommon={form_urlencode_value (appcommon )}'
        with self .control_request_slot ('version_config'):
            headers =fresh_headers (identity .headers ,'',None ,None )
            headers .pop ('Content-Type',None )
            resp =client .get (url ,headers )
            if not 200 <=resp .status <300 :
                raise YsptpError (f'version config HTTP {http_status_text (resp .status ,resp .reason )}')
    def resolve_channel_once (self ,sess :AppSession ,channel :str ,live_id :str ,generation :int )->ChannelEntry :
        live01 =self .live_v1_01_flow (sess ,live_id )
        app_secret =self .live_v1_02_flow (sess )
        vdn =self .vdn_getstream_flow (sess .identity ,sess .version ,live01 .live_url ,app_secret )
        now =now_f64 ()
        playback_headers =default_cctv_playback_headers (sess .profile .android_id )
        playback_headers ['APPRANDOMSTR']=vdn .app_random_str 
        playback_headers ['APPSIGN']=vdn .app_sign 
        sess .linked_channels .add (channel )
        display_rate_name =live01 .rate_name or '高码率'
        if channel in ('cctv4k','cctv164k','cctv8k'):
            if '8K'in display_rate_name or display_rate_name in ('8K高清','8K超高清'):
                display_rate_name ='4K超高清'
        elif display_rate_name in ('8K高清','4K高清','8K超高清','4K超高清'):
            display_rate_name ='高码率'
        return ChannelEntry (channel =channel ,live_id =live_id ,final_url =vdn .final_url ,playback_headers =playback_headers ,android_id =sess .profile .android_id ,x_uid =sess .identity .x_uid ,rate =live01 .rate ,rate_name =display_rate_name ,raw_live_host =url_host (live01 .live_url ),final_host =url_host (vdn .final_url ),refreshed_at =now ,expires_at =now +float (self .args .cache_ttl ),generation =generation ,last_refresh_error ='',last_refresh_failed_at =0.0 ,session_generation =sess .generation )
    def live_v1_01_flow (self ,sess :AppSession ,live_id :str )->Live01Result :
        body ={'screenParam':sess .screen_param ,'rate':'','systemType':'ios','model':sess .cast_model ,'id':live_id ,'userId':DEFAULT_LIVE_USER_ID ,'clientSign':'cctvVideo','deviceId':{'serial':'','imei':'','android_id':''}}
        with self .control_request_slot ('live_v1_01'):
            resp =sess .client .post_json (LIVE_V1_01_URL ,fresh_headers (sess .identity .headers ,'application/json','application/json',None ),body )
        status ,text ,value =response_json (resp )
        if not 200 <=status <300 :
            raise YsptpError (f'live/v1/01 HTTP {status }: {text [:300 ]}')
        videos =None 
        if isinstance (value ,dict ):
            data =value .get ('data')
            if isinstance (data ,dict ):
                videos =data .get ('videoList')or data .get ('videos')
        if not isinstance (videos ,list ):
            raise YsptpError ('live/v1/01 missing videos')
        selected =None 
        fallback =None 
        for item in videos :
            if not isinstance (item ,dict ):
                continue 
            url =item .get ('url')
            if not isinstance (url ,str )or not url :
                continue 
            if fallback is None :
                fallback =item 
            if item .get ('rate')=='36p':
                selected =item 
                break 
        video =selected if selected is not None else fallback 
        if video is None :
            raise YsptpError ('live/v1/01 no usable URL')
        raw_url =video .get ('url','')
        if raw_url .startswith ('http://')or raw_url .startswith ('https://'):
            live_url =raw_url 
        else :
            live_url =aes_gcm_decrypt_b64 (raw_url ,sess .session_key )
        rate =video .get ('rate')
        rate_name =video .get ('rateName')
        return Live01Result (live_url =live_url ,rate =rate if isinstance (rate ,str )else '',rate_name =rate_name if isinstance (rate_name ,str )else '')
    def live_v1_02_flow (self ,sess :AppSession )->str :
        with self .control_request_slot ('live_v1_02'):
            encrypted_guid =aes_gcm_encrypt_b64 ('',sess .session_key )
            body ={'guid':encrypted_guid }
            resp =sess .client .post_json (LIVE_V1_02_URL ,fresh_headers (sess .identity .headers ,'application/json','application/json',None ),body )
        status ,text ,value =response_json (resp )
        if not 200 <=status <300 :
            raise YsptpError (f'live/v1/02 HTTP {status }: {text [:300 ]}')
        encrypted =None 
        if isinstance (value ,dict ):
            data =value .get ('data')
            if isinstance (data ,dict ):
                for key in ('appSecret','app_secret'):
                    v =data .get (key )
                    if isinstance (v ,str ):
                        encrypted =v 
                        break 
            if encrypted is None and isinstance (data ,str ):
                encrypted =data 
        if encrypted is None :
            raise YsptpError ('live/v1/02 missing appSecret')
        return aes_gcm_decrypt_b64 (encrypted ,sess .session_key )
    def vdn_getstream_flow (self ,identity :Identity ,version :str ,live_url :str ,app_secret :str )->VdnGetStreamResult :
        with self .control_request_slot ('vdn_getstream'):
            app_sign ,random_str =compute_vdn_code (app_secret ,None )
            headers =fresh_headers (identity .headers ,'application/x-www-form-urlencoded',None ,None )
            headers ['APPID']=AK 
            headers ['APPSIGN']=app_sign 
            headers ['APPRANDOMSTR']=random_str 
            appcommon =build_vdn_appcommon (version )
            resp =self .generic_client .post_form (VDN_GETSTREAM_URL ,headers ,[('appcommon',appcommon ),('url',live_url )])
        status ,text ,value =response_json (resp )
        if not 200 <=status <300 :
            raise YsptpError (f'VDN HTTP {status }: {text [:300 ]}')
        if isinstance (value ,dict ):
            succeed =value .get ('succeed')
            succeed_str =succeed .strip ('"')if isinstance (succeed ,str )else json .dumps (succeed ,separators =(',',':'),ensure_ascii =False ).strip ('"')if succeed is not None else ''
            if succeed_str =='1':
                url =value .get ('url')
                if isinstance (url ,str ):
                    return VdnGetStreamResult (final_url =url ,app_sign =app_sign ,app_random_str =random_str )
        raise YsptpError (f'VDN did not return final URL: {text [:400 ]}')
    def send_heartbeat (self )->None :
        if not self .control_cast_lock .acquire (blocking =False ):
            return 
        try :
            with self .state_cast_lock :
                slots =list (self .state .sessions .keys ())
            if not slots :
                return 
            for slot in slots :
                try :
                    with self .state_cast_lock :
                        s_curr =self .state .sessions .get (slot )
                    if s_curr is None :
                        continue 
                    self .evict_idle_links (s_curr ,LINK_IDLE_TIMEOUT )
                    rem_ttl =self .app_session_ttl_remaining (s_curr )
                    if not self .app_session_fresh (s_curr )or (rem_ttl is not None and rem_ttl <=300.0 ):
                        s_curr =self .ensure_slot_session (slot )
                        continue 
                    with self .state_cast_lock :
                        wait =float (self .args .refresh_interval )-(now_f64 ()-self .state .last_business_end_at )
                    if wait >0.0 :
                        time .sleep (wait )
                    code =self .heartbeat_flow (s_curr .profile ,s_curr .identity ,'dangbei',s_curr .version ,s_curr .cloud_guid )
                    with self .state_cast_lock :
                        self .state .last_business_end_at =now_f64 ()
                        s_curr .last_heartbeat_at =now_f64 ()
                        s_curr .heartbeat_count +=1 
                        s_curr .last_heartbeat_result =code 
                        s_curr .last_heartbeat_error =''
                except YsptpError as err :
                    err_text =str (err )
                    with self .state_cast_lock :
                        s_curr =self .state .sessions .get (slot )
                        if s_curr is not None :
                            s_curr .last_heartbeat_error =err_text 
                        self .state .last_error =f'heartbeat failed on slot {slot }: {err_text }'
                        self .state .last_error_at =now_f64 ()
                except Exception :
                    pass 
            set_cast_resolver_ready (True )
        finally :
            self .control_cast_lock .release ()
    def proxy_playlist_ts_urls (self ,playlist :str ,proxy_origin :str ,proxy_prefix =None )->str :
        origin =(proxy_prefix or proxy_origin ).rstrip ('/')
        proxy_query ='/proxy?ts='if proxy_prefix is not None else '/proxy.ts?='
        out =[]
        def seg_url (u ):
            if is_ts_url (u ):
                encoded =base64 .urlsafe_b64encode (u .encode ('utf-8')).rstrip (b'=')
                return f"{origin }{proxy_query }{encoded .decode ('ascii')}"
            encoded =base64 .urlsafe_b64encode (u .encode ('utf-8')).rstrip (b'=')
            return f"{origin }/seg?u={encoded .decode ('ascii')}"
        for line in _rs_lines (playlist ):
            stripped =line .strip ()
            if not stripped :
                out .append (line )
            elif stripped .startswith ('#'):
                out .append (re .sub (r'URI="([^"]+)"',lambda m :'URI="'+seg_url (m .group (1 ))+'"',line ))
            else :
                out .append (seg_url (stripped ))
        return ''.join ((ln +'\n'for ln in out ))
    def playback_headers_for_ts_url (self ,real_url :str )->dict :
        try :
            parsed =urllib .parse .urlsplit (real_url )
        except ValueError as e :
            raise YsptpError (f'invalid proxy ts URL: {e }')
        host =parsed .hostname 
        if not host :
            raise YsptpError ('proxy ts URL missing host')
        ts_path =parsed .path 
        same_host_headers =None 
        with self .state_cast_lock :
            for entry in self .state .cache .values ():
                if entry_missing_signed_playback_headers (entry ):
                    continue 
                entry_host =entry .final_host or url_host (entry .final_url )
                if entry_host .lower ()!=host .lower ():
                    continue 
                headers =cctv_playback_headers_for_entry (entry )
                if ts_path_matches_final_url (ts_path ,entry .final_url ):
                    return headers 
                if same_host_headers is None :
                    same_host_headers =headers 
        if same_host_headers is not None :
            return same_host_headers 
        if live_playback_host_needs_signed_headers (host ):
            raise YsptpError (f'missing cached signed playback headers for {host }')
        uid =current_cctv_android_id (self )
        return default_cctv_playback_headers (uid )
    def fetch_playlist (self ,entry :ChannelEntry ,proxy_origin :str ,proxy_prefix =None ):
        now =now_f64 ()
        with self .state_cast_lock :
            probe =inspect_playlist_cache (self .state .playlist_cache .get (entry .channel ),entry ,proxy_origin ,proxy_prefix ,now )
            if probe .state =='hit':
                cached =self .state .playlist_cache [entry .channel ]
                return (cached .body ,cached .content_type ,probe )
        with self .playlist_cast_locks_cast_lock :
            lock =self .playlist_cast_locks .get (entry .channel )
            if lock is None :
                lock =threading .Lock ()
                self .playlist_cast_locks [entry .channel ]=lock 
        with lock :
            now =now_f64 ()
            with self .state_cast_lock :
                probe =inspect_playlist_cache (self .state .playlist_cache .get (entry .channel ),entry ,proxy_origin ,proxy_prefix ,now )
                if probe .state =='hit':
                    cached =self .state .playlist_cache [entry .channel ]
                    return (cached .body ,cached .content_type ,probe )
                miss_probe =probe 
            playback_headers =cctv_playback_headers_for_entry (entry )
            try :
                status ,content_type ,text ,effective_url =fetch_playlist_http1 (entry .final_url ,playback_headers )
            except YsptpError as err :
                self .record_recoverable_error (str (err ))
                with self .state_cast_lock :
                    cached =self .state .playlist_cache .get (entry .channel )
                if cached and (now_f64 ()-cached .cached_at <20.0 ):
                    return (cached .body ,cached .content_type ,miss_probe )
                raise 
            if not 200 <=status <300 :
                err =YsptpError (f'upstream m3u8 HTTP {status }: {text [:300 ]}')
                self .record_recoverable_error (str (err ))
                with self .state_cast_lock :
                    cached =self .state .playlist_cache .get (entry .channel )
                if cached and (now_f64 ()-cached .cached_at <20.0 ):
                    return (cached .body ,cached .content_type ,miss_probe )
                raise err 
            self .clear_recoverable_error_count ()
            body =rewrite_playlist_urls (text ,effective_url or entry .final_url )
            body =self .proxy_playlist_ts_urls (body ,proxy_origin ,proxy_prefix )
            if float (self .args .playlist_cache_ttl )>0.0 :
                now =now_f64 ()
                cached =PlaylistCacheEntry (body =body ,content_type =content_type ,cached_at =now ,expires_at =now +float (self .args .playlist_cache_ttl ),final_url =entry .final_url ,android_id =entry .android_id ,proxy_origin =proxy_origin ,proxy_prefix =proxy_prefix or '')
                with self .state_cast_lock :
                    self .state .playlist_cache [entry .channel ]=cached 
            return (body ,content_type ,miss_probe )
    def fetch_channel_playlist (self ,channel :str ,host_header :str ,proto :str ='http')->str :
        with self .state_cast_lock :
            self .state .channel_last_access [channel ]=now_f64 ()
        if self .zap_debounced (channel ):
            log (f'[{channel }] 换台防抖: 先出 1080p, 停留后自动升码率',min_interval =10.0 )
            return None 
        host =host_header .strip ()if host_header else f'localhost:{server_port }'
        scheme =proto if proto in ('http','https')else 'http'
        proxy_origin =f'{scheme }://{host }'
        entry =self .ensure_channel (channel )
        for attempt in range (2 ):
            try :
                body ,_content_type ,_probe =self .fetch_playlist (entry ,proxy_origin )
                self .clear_channel_cooldown (channel )
                return body 
            except YsptpError as e :
                err_str =str (e )
                is_expiry ='HTTP 403'in err_str or 'HTTP 404'in err_str or 'HTTP 401'in err_str or 'upstream m3u8'in err_str 
                if is_expiry and attempt ==0 :
                    log (f'[{channel }] 高码率播放地址已过期，正在极速重取新地址…',min_interval =4.0 )
                    with self .state_cast_lock :
                        self .state .cache .pop (channel ,None )
                        self .state .playlist_cache .pop (channel ,None )
                    entry =self .ensure_channel (channel ,force =True )
                    continue 
                raise 
    def write_meta(self):
        pass

def load_cache (path :str )->dict :
    try :
        with open (path ,encoding ='utf-8')as f :
            value =json .load (f )
    except (OSError ,ValueError ):
        return {}
    detail =value .get ('cache_detail')if isinstance (value ,dict )else None 
    if not isinstance (detail ,dict ):
        return {}
    try :
        return {k :ChannelEntry .from_dict (v )for k ,v in detail .items ()if isinstance (v ,dict )}
    except (ValueError ,TypeError ):
        return {}

def _playback_request_headers (playback_headers :dict ,extra :dict |None =None )->dict :
    headers ={}
    for key in ('UID','APPID','APPRANDOMSTR','Referer','User-Agent','APPSIGN'):
        value =playback_headers .get (key )
        if value is not None and str (value ).strip ():
            headers [key ]=header_value_clean (str (value ))
    headers ['Accept']='*/*'
    headers ['Accept-Encoding']='identity'
    headers ['Connection']='close'
    if extra :
        headers .update (extra )
    return headers 

def fetch_playlist_http1 (final_url :str ,playback_headers :dict ):
    current_url =final_url
    for _ in range (4 ):
        try :
            with _cast_pool .open (current_url ,headers =_playback_request_headers (playback_headers ),scope ='manifest')as response :
                status =response .status
                location =response .getheader ('Location')
                content_type =response .getheader ('Content-Type')or 'application/vnd.apple.mpegurl'
                body =response .read ()
        except Exception as e :
            raise YsptpError (_normalize_network_error (e ))
        if status in (301 ,302 ,303 ,307 ,308 )and location :
            current_url =urllib .parse .urljoin (current_url ,location )
            continue
        return (status ,content_type ,body .decode ('utf-8',errors ='replace'),current_url )
    raise YsptpError ('too many redirects fetching playlist')

def query_param (url :str ,name :str ):
    if '?'not in url :
        return None 
    _ ,query =url .split ('?',1 )
    for pair in query .split ('&'):
        key ,_ ,value =pair .partition ('=')
        if key ==name :
            return value 
    return None 

def proxy_ts_token (url :str ):
    if '?'not in url :
        return None 
    _ ,query =url .split ('?',1 )
    if query .startswith ('='):
        token =query [1 :]
        return token or None 
    token =query_param (url ,'ts')
    if token :
        return token 
    token =query_param (url ,'url')
    if token :
        return token 
    if query and '='not in query :
        return query 
    return None 

def decode_proxy_ts_url (token :str )->str :
    padded =token +'='*(-len (token )%4 )
    try :
        raw =base64 .urlsafe_b64decode (padded .encode ('ascii'))
    except (binascii .Error ,ValueError )as e :
        raise YsptpError (f'invalid proxy ts token: {e }')
    try :
        value =raw .decode ('utf-8')
    except UnicodeDecodeError as e :
        raise YsptpError (f'proxy ts token is not UTF-8: {e }')
    try :
        parsed =urllib .parse .urlsplit (value )
    except ValueError as e :
        raise YsptpError (f'proxy ts token is not a URL: {e }')
    if parsed .scheme not in ('http','https'):
        raise YsptpError (f'proxy ts currently requires http or https URL, got {parsed .scheme }')
    if not parsed .path .lower ().endswith ('.ts'):
        raise YsptpError ('proxy ts URL is not a .ts segment')
    return value 

def current_cctv_android_id (resolver :Resolver )->str :
    if os .path .exists (resolver .args .device_json ):
        loaded ,_ =load_device_state (resolver .args .device_json )
        if loaded .profile .android_id :
            return loaded .profile .android_id 
    with resolver .state_cast_lock :
        sess =resolver .state .app_session 
        if sess is not None and sess .profile .android_id :
            return sess .profile .android_id 
        for entry in resolver .state .cache .values ():
            if entry .android_id :
                return entry .android_id 
    raise YsptpError ('missing cctv android_id')

_CAST_PORT = 18978  # 兼容旧引用，实际交付端口见 _RELAY_PORT

_cast_lock = threading.Lock()

_cast_resolver = None

_cast_server_started = False

_cast_playlist_cache = {}   # chan -> (body, cached_at, final_url)

_cast_playlist_locks = {}

_cast_seg_cache = collections.OrderedDict()  # url -> (body, ctype, at)

_cast_seg_cache_bytes = 0

_cast_seg_locks = {}

_CAST_SEG_CACHE_MAX = 64 * 1024 * 1024

_CAST_SEG_CACHE_TTL = 300.0

def _cast_data_dir():
    # 原版 worker 显式传固定 data 目录；并版钉死持久目录优先，
    # 不随 py 缓存目录变化换身份。与探针隔离目录/文件名。
    cands = ['/sdcard/.ysp_cast12']
    try:
        cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.ysp_cast12'))
    except Exception:
        pass
    cands += [os.path.join(os.getcwd(), '.ysp_cast12'), '/data/local/tmp/.ysp_cast12']
    # 已有身份的目录优先，避免权限翻转时换身份
    cands.sort(key=lambda d: 0 if d and os.path.isfile(os.path.join(d, 'device-state-rs.json')) else 1)
    for d in cands:
        if not d:
            continue
        try:
            os.makedirs(d, exist_ok=True)
            t = os.path.join(d, '.perm_test')
            with open(t, 'w') as f:
                f.write('ok')
            os.remove(t)
            return d
        except Exception:
            continue
    return os.getcwd()

_cast_resolver_lock = threading.Lock()

def _cast_install_pacing(r):
    # transport.py: control 全程串行、票内三步间隔0、失败后60s保守节流
    r._pace_lock = threading.Lock()
    r._pace_last_start = 0.0
    r._pace_last_end = 0.0
    r._conservative_until = 0.0
    r._ticket_context = threading.local()
    @contextlib.contextmanager
    def control_slot(label):
        with r.control_cast_lock, r._pace_lock:
            interval = max(0.0, float(r.args.refresh_interval))
            ctx = r._ticket_context
            previous = getattr(ctx, 'previous', None)
            inside = getattr(ctx, 'active', False)
            expected = {'live_v1_02': 'live_v1_01', 'vdn_getstream': 'live_v1_02'}
            conservative = time.monotonic() < r._conservative_until
            if inside and not conservative and expected.get(label) == previous and label in expected:
                interval = 0.0
            reference = r._pace_last_end if conservative else r._pace_last_start
            wait = max(0.0, interval - (time.monotonic() - reference)) if reference else 0.0
            if wait:
                time.sleep(wait)
            jitter = r.control_step_jitter_duration()
            if jitter:
                time.sleep(jitter)
            r._pace_last_start = time.monotonic()
            try:
                yield
            except BaseException:
                r._conservative_until = time.monotonic() + 60.0
                raise
            finally:
                r._pace_last_end = time.monotonic()
                with r.state_cast_lock:
                    r.state.last_control_request_at = time.time()
                if inside:
                    ctx.previous = label
    r.control_request_slot = control_slot
    orig_resolve = r.resolve_channel_once
    def resolve(*a, **kw):
        ctx = r._ticket_context
        old = (getattr(ctx, 'active', False), getattr(ctx, 'previous', None))
        ctx.active = True
        ctx.previous = None
        try:
            return orig_resolve(*a, **kw)
        except YsptpError:
            r._conservative_until = time.monotonic() + 60.0
            raise
        finally:
            ctx.active, ctx.previous = old
    r.resolve_channel_once = resolve

def _cast_init_resolver(r):
    # vendor init_resolver: 预热会话, 失败退避 15*1.5^n 上限60, HTTP400轮换身份
    retry = 0
    while True:
        try:
            r.ensure_slot_session(0)
            return
        except Exception as e:
            retry += 1
            if 'HTTP 400' in str(e):
                try:
                    r.rotate_device_on_400('init:' + str(e)[:60])
                except Exception:
                    pass
            time.sleep(min(15.0 * (1.5 ** min(retry - 1, 4)), 60.0))

def _cast_make_resolver():
    global _cast_resolver
    if _cast_resolver is not None:
        return _cast_resolver
    with _cast_resolver_lock:
        if _cast_resolver is not None:
            return _cast_resolver
        d = _cast_data_dir()
        args = argparse.Namespace(
            host='127.0.0.1', port=_CAST_PORT, timeout=10.0, insecure_tls=False,
            cache_ttl=600.0, stale_while_refresh_ttl=1800.0,
            refresh_error_cooldown=60.0,
            playlist_cache_ttl=2.0, background_refresh_queue_limit=4,
            http_workers=16, http_queue_limit=1000,
            identity_reset_error_threshold=0, identity_reset_cooldown=300.0,
            refresh_interval=1.0, control_step_jitter_min_ms=0,
            control_step_jitter_max_ms=0, heartbeat_interval=30.0,
            heartbeat_ttl_guard=60.0, session_ttl=7200.0,
            meta_json=os.path.join(d, 'proxy-cache-state-rs.json'),
            device_json=os.path.join(d, 'device-state-rs.json'),
            links_per_device=6, zap_debounce=0.0)
        r = Resolver(args)
        _cast_install_pacing(r)
        _cast_resolver = r
        # 不预热不预取：点CCTV台才建会话取票（预热实证搞坏CCTV）
        r.start_heartbeat()
        r.start_refresh_worker()
        return r

def _cast_enc(url):
    return base64.urlsafe_b64encode(url.encode()).rstrip(b'=').decode()

def _cast_dec(token):
    return base64.urlsafe_b64decode((token + '=' * (-len(token) % 4)).encode()).decode()

def _cast_rewrite_all(text, base_url):
    out = []
    for line in _rs_lines(text):
        s = line.strip()
        if not s:
            out.append(line)
        elif s.startswith('#'):
            out.append(re.sub(r'URI="([^"]+)"',
                       lambda m: 'URI="http://127.0.0.1:%d/seg?u=%s"' % (_RELAY_PORT, _cast_enc(urllib.parse.urljoin(base_url, m.group(1)))),
                       line))
        else:
            out.append('http://127.0.0.1:%d/seg?u=%s' % (_RELAY_PORT, _cast_enc(urllib.parse.urljoin(base_url, s))))
    return ''.join(ln + '\n' for ln in out)

_CAST_MAP = {'cctv1': 'cctv1', 'cctv2': 'cctv2', 'cctv3': 'cctv3',
             'cctv4': 'cctv4', 'cctv5': 'cctv5', 'cctv5p': 'cctv5p',
             'cctv7': 'cctv7', 'cctv8': 'cctv8', 'cctv9': 'cctv9',
             'cctv10': 'cctv10', 'cctv11': 'cctv11', 'cctv12': 'cctv12',
             'cctv13': 'cctv13', 'cctv14': 'cctv14', 'cctv15': 'cctv15',
             'cctv16': 'cctv16', 'cctv17': 'cctv17', 'cctv4k': 'cctv4k',
             'cctv8k': 'cctv8k', 'cctv164k': 'cctv164k', 'cgtn': 'cgtn',
             'cgtnfy': 'cgtnfr', 'cgtney': 'cgtnru', 'cgtnalby': 'cgtnar',
             'cgtnxby': 'cgtnes', 'cgtnwyjl': 'cgtndoc'}

_CAST_CRC_TABLE = []

for _n in range(256):
    _c = _n << 24
    for _k in range(8):
        _c = ((_c << 1) ^ 0x04c11db7) & 0xffffffff if _c & 0x80000000 else (_c << 1) & 0xffffffff
    _CAST_CRC_TABLE.append(_c)

def _cast_mpeg_crc32(buf, start=0, end=None):
    crc = 0xffffffff
    for i in range(start, len(buf) if end is None else end):
        crc = (((crc << 8) & 0xffffffff) ^ _CAST_CRC_TABLE[((crc >> 24) ^ buf[i]) & 0xff]) & 0xffffffff
    return crc

class _CastVividFilter:
    _PLAIN = (0x03, 0x04, 0x0f, 0x11, 0x81, 0x87)
    def __init__(self):
        self.pmt = set()
        self.drop = {}
        self.mode = 'detect'
        self.carry = b''
    def _section(self, buf, off, table_id):
        if not buf[off + 1] & 0x40:
            return None
        afc = (buf[off + 3] >> 4) & 3
        if not afc & 1:
            return None
        i = off + 4
        if afc & 2:
            i += 1 + buf[i]
        if i >= off + 188:
            return None
        start = i + 1 + buf[i]
        if start + 12 > off + 188 or buf[start] != table_id:
            return None
        end = start + 3 + (((buf[start + 1] & 0x0f) << 8) | buf[start + 2])
        if end > off + 188 or end - start < 16 or _cast_mpeg_crc32(buf, start, end) != 0:
            return None
        return start, end
    def _packet(self, buf, off):
        pid = ((buf[off + 1] & 0x1f) << 8) | buf[off + 2]
        if pid == 0:
            rng = self._section(buf, off, 0x00)
            if rng:
                start, end = rng
                self.pmt = {((buf[i + 2] & 0x1f) << 8) | buf[i + 3]
                            for i in range(start + 8, end - 4, 4)
                            if (buf[i] << 8) | buf[i + 1]}
            return
        if pid in self.pmt:
            rng = self._section(buf, off, 0x02)
            if not rng:
                return
            start, end = rng
            pcr = ((buf[start + 8] & 0x1f) << 8) | buf[start + 9]
            head = start + 12 + (((buf[start + 10] & 0x0f) << 8) | buf[start + 11])
            entries = []
            i = head
            while i < end - 4:
                if i + 5 > end - 4:
                    return
                ln = 5 + (((buf[i + 3] & 0x0f) << 8) | buf[i + 4])
                if i + ln > end - 4:
                    return
                vivid = buf[i] == 0xd5
                if not vivid:
                    j = i + 5
                    while j + 2 <= i + ln:
                        if buf[j] == 0x05 and buf[j + 1] >= 4 and bytes(buf[j + 2:j + 6]) == b'av3a':
                            vivid = True
                            break
                        j += 2 + buf[j + 1]
                entries.append((buf[i], ((buf[i + 1] & 0x1f) << 8) | buf[i + 2], i, ln, vivid))
                i += ln
            dropped = [e for e in entries if e[4] and e[1] != pcr] \
                if any(not e[4] and e[0] in self._PLAIN for e in entries) else []
            self.drop[pid] = {e[1] for e in dropped}
            if not dropped:
                return
            kept = [e for e in entries if e not in dropped]
            out = bytearray(buf[start:head])
            for e in kept:
                out += buf[e[2]:e[2] + e[3]]
            length = len(out) - 3 + 4
            out[1] = (out[1] & 0xf0) | (length >> 8)
            out[2] = length & 0xff
            buf[start:start + len(out)] = out
            buf[start + len(out):start + len(out) + 4] = _cast_mpeg_crc32(out).to_bytes(4, 'big')
            for k in range(start + len(out) + 4, off + 188):
                buf[k] = 0xff
            return
        if pid != 0x1fff and any(pid in s for s in self.drop.values()):
            for k in range(off, off + 188):
                buf[k] = 0xff
            buf[off] = 0x47; buf[off + 1] = 0x1f; buf[off + 2] = 0xff; buf[off + 3] = 0x10
    def feed(self, chunk):
        if self.mode == 'pass':
            return chunk
        buf = bytearray(self.carry + chunk)
        self.carry = b''
        if not buf:
            return b''
        if self.mode == 'detect':
            self.mode = 'ts' if buf[0] == 0x47 else 'pass'
        if self.mode == 'pass':
            return bytes(buf)
        whole = len(buf) - len(buf) % 188
        for off in range(0, whole, 188):
            if buf[off] != 0x47:
                self.mode = 'pass'
                return bytes(buf)
            self._packet(buf, off)
        if whole < len(buf):
            self.carry = bytes(buf[whole:])
        return bytes(buf[:whole])
    def flush(self):
        out, self.carry = self.carry, b''
        return out

def _cast_seg_cache_get(url):
    with _cast_lock:
        hit = _cast_seg_cache.get(url)
        if hit and time.time() - hit[2] < _CAST_SEG_CACHE_TTL:
            _cast_seg_cache.move_to_end(url)
            return hit
        if hit:
            _cast_seg_cache_pop(url)
    return None

def _cast_seg_cache_pop(url):
    global _cast_seg_cache_bytes
    hit = _cast_seg_cache.pop(url, None)
    if hit:
        _cast_seg_cache_bytes -= len(hit[0])

def _cast_seg_cache_put(url, body, ctype):
    global _cast_seg_cache_bytes
    if len(body) > 35 * 1024 * 1024:
        return
    with _cast_lock:
        _cast_seg_cache_pop(url)
        _cast_seg_cache[url] = (body, ctype, time.time())
        _cast_seg_cache_bytes += len(body)
        while _cast_seg_cache_bytes > _CAST_SEG_CACHE_MAX and len(_cast_seg_cache) > 1:
            _cast_seg_cache_pop(next(iter(_cast_seg_cache)))

_relay_state = {}

_relay_state_locks = {}

_relay_rewrite_lock = threading.Lock()

_relay_seg_inflight = {}

_relay_seg_inflight_lock = threading.Lock()

_diag_lock = threading.Lock()

_diag = {}

_diag_paths = []

try:
    import tempfile as _diag_tempfile
    _diag_paths.append(os.path.join(_diag_tempfile.gettempdir(), 'ywz_diag.json'))
except Exception:
    pass

try:
    _diag_paths.append(os.path.join(os.getcwd(), 'ywz_diag.json'))
except Exception:
    pass

_diag_paths.append('/tmp/ywz_diag.json')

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

def _diag_reset():
    with _diag_lock:
        _diag.clear()
        _diag.update({'ticket': '-', 'list': '-', 'seq': '-', 'first': '-',
                      'prep': '-', 'fetch': 0, 'index': 0, 'sub': 0,
                      'seg_ok': 0, 'seg_fail': 0, 'last': '-', 'err': '',
                      'play': '-', 'relay': '-', 'back': '-', 'at': int(time.time())})
        _diag_save_locked()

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

def _diag_inc(key, **kw):
    try:
        with _diag_lock:
            if not _diag:
                _diag.update(_diag_load())
            _diag[key] = _diag.get(key, 0) + 1
            _diag.update(kw)
            _diag['at'] = int(time.time())
            _diag_save_locked()
    except Exception:
        pass

def _diag_first(st, ok):
    try:
        if st.get('local') == 'cctv1':
            _diag_set(first='OK' if ok else '失败')
    except Exception:
        pass

def _diag_line():
    with _diag_lock:
        d = dict(_diag)
    saved = _diag_load()
    # 盘上记录更新（别的实例写的）就用盘上的
    if saved and int(saved.get('at', 0)) >= int(d.get('at', 0)):
        d = saved
    if not d or (d.get('play', '-') == '-' and not d.get('fetch')):
        return '诊断 未播 先点直播 停后重进详情'
    line = ('诊断 票%s 单%s 序%s 首%s 备%s 刷%s 索%s 子%s 片%s/%s 末%s 播%s 中%s 退%s'
            % (d.get('ticket', '-'), d.get('list', '-'), d.get('seq', '-'),
               d.get('first', '-'), d.get('prep', '-'), d.get('fetch', 0),
               d.get('index', 0), d.get('sub', 0), d.get('seg_ok', 0),
               d.get('seg_fail', 0), d.get('last', '-'),
               d.get('play', '-'), d.get('relay', '-'), d.get('back', '-')))
    if d.get('err'):
        line += ' 错' + str(d['err'])[:60]
    return line.replace('$', '').replace('#', '')

if not _diag_load():
    _diag_reset()
else:
    _diag.update(_diag_load())

def _relay_state_of(local):
    with _relay_mlock:
        st = _relay_state.get(local)
        if st is None:
            st = {'local': local,
                  'mode': 'cast' if local in _CAST_MAP else 'direct',
                  'list_text': '', 'list_at': 0.0, 'target': 6.0,
                  'seg_map': {}, 'gen': 0, 'counter': 0,
                  'media': '', 'cooldown': 0.0, 'access': time.time(),
                  'cast_seq': None, 'cast_seq_at': 0.0,
                  'sub_seq': None, 'sub_seq_at': 0.0,
                  'sub_refresh_at': 0.0}
            _relay_state[local] = st
            _relay_state_locks[local] = threading.Lock()
        st['access'] = time.time()
        return st

def _relay_seg_name(st, kind, abs_url):
    ext = '.ts'
    m = re.search(r'\.(m3u8|ts|m4s|mp4|aac|mp3|bin|key)$',
                  urllib.parse.urlsplit(abs_url).path.lower())
    if m:
        ext = '.' + m.group(1)
    if kind == 'key':
        ext = '.bin'
    if kind == 'map' and ext == '.ts':
        ext = '.mp4'
    if kind == 'list':
        ext = '.m3u8'
    prefix = {'key': 'key', 'map': 'map', 'list': 'sub'}.get(kind, 'seg')
    name = '%s-%d-%d%s' % (prefix, st['gen'], st['counter'], ext)
    st['counter'] += 1
    return name

def _relay_rewrite_unified_locked(text, base_url, st, headers, direct_segs=False):
    st['gen'] += 1
    st['counter'] = 0
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            def _sub(m, line=line):
                abs_url = urllib.parse.urljoin(base_url, m.group(2))
                if line.startswith('#EXT-X-KEY'):
                    kind = 'key'
                elif line.startswith('#EXT-X-MAP'):
                    kind = 'map'
                elif abs_url.split('?')[0].lower().endswith('.m3u8'):
                    kind = 'list'
                else:
                    kind = 'seg'
                if direct_segs and kind != 'list':
                    return 'URI="%s"' % abs_url
                name = _relay_seg_name(st, kind, abs_url)
                st['seg_map'][name] = {'url': abs_url, 'headers': headers,
                                       'kind': kind, 'mode': st['mode']}
                return 'URI="%s"' % name
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1', _sub, line))
        else:
            abs_url = urllib.parse.urljoin(base_url, line)
            kind = ('list' if abs_url.split('?')[0].lower().endswith('.m3u8')
                    else 'seg')
            if direct_segs and kind != 'list':
                out.append(abs_url)
                continue
            name = _relay_seg_name(st, kind, abs_url)
            st['seg_map'][name] = {'url': abs_url, 'headers': headers,
                                   'kind': kind, 'mode': st['mode']}
            out.append(name)
    try:
        _td = float(re.search(r'#EXT-X-TARGETDURATION:([\d.]+)',
                              text or '').group(1))
        if _td > 0 and _td < 2:
            st['target'] = 2.0
        elif _td >= 2:
            st['target'] = max(st.get('target', 6) or 6, min(_td, 6.0))
    except Exception:
        pass
    if len(st['seg_map']) > 4000:
        st['seg_map'] = dict(list(st['seg_map'].items())[-2000:])
    return '\n'.join(out) + '\n'

def _relay_rewrite_unified(text, base_url, st, headers, direct_segs=False):
    with _relay_rewrite_lock:
        return _relay_rewrite_unified_locked(text, base_url, st, headers, direct_segs)

def _relay_fetch_list(url, headers):
    """拉清单跟随跳转，返回 (status, text, final_url)。"""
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
                status = r.status
                location = r.headers.get('Location')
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

def _relay_target_dur(st, text):
    m = re.search(r'#EXT-X-TARGETDURATION:([\d.]+)', text)
    st['target'] = max(2.0, float(m.group(1))) if m else 6.0

def _relay_seq(text):
    m = re.search(r'#EXT-X-MEDIA-SEQUENCE:(\d+)', text or '')
    return int(m.group(1)) if m else None

def _relay_seq_stale(st, seq):
    # 只判刷新滚动：序号没推进且距上次记录已过一个分片周期
    return (seq is not None and st.get('cast_seq') is not None
            and seq <= st['cast_seq']
            and time.time() - st.get('cast_seq_at', 0)
            >= max(6.0, st.get('target', 6.0)))

def _relay_seq_note(st, seq):
    if seq is not None and (st.get('cast_seq') is None
                            or seq > st['cast_seq']):
        st['cast_seq'] = seq
        st['cast_seq_at'] = time.time()


def _relay_cast_direct_fallback(st):
    """cast取票失败时直签兜底，成功回True。"""
    local = st['local']
    headers = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
    try:
        urls = _ysp_sign_entries(local, force=False)
    except Exception:
        urls = []
    for entry_url in urls or []:
        try:
            status, text, final = _relay_fetch_list(entry_url, headers)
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
                status, text, final = _relay_fetch_list(
                    urllib.parse.urljoin(final, sub_uri), headers)
                if not 200 <= status < 300 or '#EXTM3U' not in text \
                        or '#EXT-X-STREAM-INF' in text:
                    continue
            st['media'] = final
            _relay_target_dur(st, text)
            st['list_text'] = re.sub(
                r'(?m)^#EXT-X-ENDLIST\s*$', '',
                _relay_rewrite_unified(text, final, st, headers,
                                       direct_segs=True))
            st['list_at'] = time.time()
            if local == 'cctv1':
                _diag_set(ticket='直签兜底', list=status, err='')
            return True
        except Exception:
            continue
    return False


def _relay_fetch_cast_once(st, force=False):
    local = st['local']
    r = _cast_make_resolver()
    chan = _CAST_MAP[local]
    with r.state_cast_lock:
        r.state.channel_last_access[chan] = now_f64()
    try:
        entry = r.ensure_channel(chan, force=force)
    except Exception as _derr:
        if local == 'cctv1':
            _diag_set(ticket='失败', err=(getattr(_derr, 'status', '') or str(_derr)[:60] or type(_derr).__name__))
        raise
    if local == 'cctv1':
        try:
            _diag_set(ticket='OK%ds' % int(entry.expires_at - now_f64()))
        except Exception:
            _diag_set(ticket='OK')
    # 票快到期后台提前换，不堵播放（猫源 castEnsureTicket 口径）
    try:
        if entry.expires_at - now_f64() < 180:
            r.enqueue_background_refresh(chan)
    except Exception:
        pass
    headers = cctv_playback_headers_for_entry(entry)
    status, text, final = _relay_fetch_list(entry.final_url, headers)
    if local == 'cctv1':
        _diag_set(list=status, seq=_relay_seq(text) if '#EXTM3U' in text else '-',
                  err='' if 200 <= status < 300 else status)
    if not 200 <= status < 300 or '#EXTM3U' not in text:
        err = RuntimeError('upstream m3u8 HTTP %s' % status)
        err.status = status
        raise err
    _relay_target_dur(st, text)
    st['list_text'] = _relay_rewrite_unified(
        text, final, st, headers)
    st['list_at'] = time.time()
    return True

def _relay_fetch_once(st, force=False):
    """拉一轮清单写入 state；失败抛异常带 status。"""
    local = st['local']
    if st['mode'] == 'cast':
        if local == 'cctv1':
            _diag_inc('fetch')
        # 照猫源 relayFetchListOnce cast路：ensureTicket（票10分钟换、
        # 快到期后台提前换、旧票续播30分钟）后拉票清单改写，
        # 分片走本机中转；不拍平子清单、不去ENDLIST、无序号逻辑。
        try:
            return _relay_fetch_cast_once(st, force=force)
        except Exception as _cerr:
            # cast取票失败兜底：同模块直签台表有CCTV26台，走直签
            # 现签+子清单滚动+分片直连（照直签15台），留诊断标记，
            # 不悄悄跳。cast恢复后下轮刷新仍先走cast。
            if _relay_cast_direct_fallback(st):
                return True
            raise _cerr
    # 直签13台：子清单滚动优先，拉不到才现签

    headers = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
    if not force and st.get('media'):
        try:
            status, text, final = _relay_fetch_list(st['media'], headers)
            if 200 <= status < 300 and '#EXTM3U' in text \
                    and '#EXT-X-STREAM-INF' not in text:
                _relay_target_dur(st, text)
                st['list_text'] = re.sub(
                    r'(?m)^#EXT-X-ENDLIST\s*$', '',
                    _relay_rewrite_unified(text, final, st, headers,
                                           direct_segs=True))
                st['list_at'] = time.time()
                st['media'] = final
                return True
        except Exception:
            pass
    if not force and time.time() < st.get('cooldown', 0):
        err = RuntimeError('direct cooldown')
        err.status = 403
        raise err
    urls = _ysp_sign_entries(local, force=force)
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
        st['list_text'] = re.sub(
            r'(?m)^#EXT-X-ENDLIST\s*$', '',
            _relay_rewrite_unified(text, final, st, headers,
                                   direct_segs=True))
        st['list_at'] = time.time()
        return True
    err = RuntimeError('direct upstream m3u8 HTTP %s' % last_status)
    err.status = last_status
    raise err

def _relay_fresh_ms(st):
    return 2.0 if st['mode'] == 'cast' else max(4.0, st['target'] * 0.8)

def _relay_refresh(st, force=False):
    with _relay_state_locks[st['local']]:
        if not force and st['list_text'] \
                and time.time() - st['list_at'] < _relay_fresh_ms(st):
            return True
        if st['mode'] == 'direct' and time.time() < st.get('cooldown', 0) \
                and not st.get('media'):
            return False
        try:
            _relay_fetch_once(st, force=force)
            return True
        except Exception as err:
            status = getattr(err, 'status', 0)
            if st['local'] == 'cctv1':
                _diag_set(err=status or type(err).__name__)
            expiry = status in (401, 403, 404)
            if not force and (expiry if st['mode'] == 'cast'
                              else time.time() >= st.get('cooldown', 0)):
                try:
                    _relay_fetch_once(st, force=True)
                    return True
                except Exception:
                    pass
            if st['mode'] == 'direct':
                st['cooldown'] = time.time() + 30
            return False

def _relay_fetch_seg_bytes(entry):
    hit = _cast_seg_cache_get(entry['url'])
    if hit:
        return hit[0], hit[1]
    with _relay_seg_inflight_lock:
        job = _relay_seg_inflight.get(entry['url'])
        if job is None:
            job = {'event': threading.Event(), 'result': None, 'error': None}
            _relay_seg_inflight[entry['url']] = job
            owner = True
        else:
            owner = False
    if not owner:
        job['event'].wait(35)
        if job['result'] is not None:
            return job['result']
        if job['error'] is not None:
            raise job['error']
    try:
        result = _relay_fetch_seg_bytes_once(entry)
        job['result'] = result
        return result
    except Exception as err:
        job['error'] = err
        raise
    finally:
        with _relay_seg_inflight_lock:
            _relay_seg_inflight.pop(entry['url'], None)
        job['event'].set()

def _relay_fetch_seg_bytes_once(entry):
    hit = _cast_seg_cache_get(entry['url'])
    if hit:
        return hit[0], hit[1]
    h = {'Accept': '*/*', 'Accept-Encoding': 'identity'}
    h.update(entry.get('headers') or {})
    req = urllib.request.Request(entry['url'], headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status = r.status
            ctype = r.headers.get('Content-Type') or (
                'application/octet-stream' if entry['kind'] == 'key'
                else 'video/mp2t')
            body = r.read()
    except urllib.error.HTTPError as e:
        err = RuntimeError('segment HTTP %s' % e.code)
        err.status = e.code
        raise err
    if not 200 <= status < 300 or not body:
        err = RuntimeError('segment HTTP %s' % status)
        err.status = status
        raise err
    if entry.get('mode') == 'cast' and entry['kind'] == 'seg':
        filt = _CastVividFilter()
        body = filt.feed(body) + filt.flush()
    _cast_seg_cache_put(entry['url'], body, ctype)
    return body, ctype

def _relay_verify_first_seg(st):
    segs, subs = [], []
    for line in st['list_text'].splitlines():
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        (subs if s.lower().endswith('.m3u8') else segs).append(s)
    candidates = segs[:2]
    if not candidates and subs:
        sub = st['seg_map'].get(subs[0])
        if not sub:
            _diag_first(st, False); return False
        try:
            status, text, final = _relay_fetch_list(sub['url'],
                                                    sub['headers'])
        except Exception:
            _diag_first(st, False); return False
        if not 200 <= status < 300 or '#EXTM3U' not in text:
            _diag_first(st, False); return False
        rewritten = _relay_rewrite_unified(
            text, final, st, sub['headers'])
        candidates = [ln.strip() for ln in rewritten.splitlines()
                      if ln.strip() and not ln.strip().startswith('#')
                      and not ln.strip().lower().endswith('.m3u8')][:2]
    for name in candidates:
        entry = st['seg_map'].get(name)
        if not entry:
            continue
        try:
            body, _ct = _relay_fetch_seg_bytes(entry)
            if body:
                _diag_first(st, True); return True
        except Exception:
            continue
    _diag_first(st, False); return False

def _relay_prepare(local):
    st = _relay_state_of(local)
    if st['mode'] == 'direct':
        if st['list_text'] and time.time() - st['list_at'] < _relay_fresh_ms(st):
            return st
        return st if _relay_refresh(st) and st['list_text'] else None
    # cast验通外围：拉清单+验首分片，验不过强制换票再拉再验
    if _relay_refresh(st) and _relay_verify_first_seg(st):
        return st
    if _relay_refresh(st, force=True) and _relay_verify_first_seg(st):
        return st
    return None

def _relay_sub_entry_fresh(st, name):
    """换票后按原子清单在主清单中的位置取新子清单entry。"""
    subs = [ln.strip() for ln in st['list_text'].splitlines()
            if ln.strip().lower().endswith('.m3u8')]
    if not subs:
        return None
    idx = subs.index(name) if name in subs else 0
    return st['seg_map'].get(subs[min(idx, len(subs) - 1)])

def _relay_serve_sub_text(st, name):
    """子清单带票头拉取改写后回。播放器只轮询子清单不回拉主清单：
    子清单票过期(401/403/404)或序号冻结(回放窗口不推进)时，
    服务端换票重拉主清单、取新子清单续播，不回502让播放器停。"""
    entry = st['seg_map'].get(name)
    if not entry:
        return None
    status, text, final = _relay_fetch_list(entry['url'], entry['headers'])
    ok = 200 <= status < 300 and '#EXTM3U' in text
    seq = _relay_seq(text) if ok else None
    if st['local'] == 'cctv1':
        _diag_inc('sub', list=status, seq=seq if seq is not None else '-',
                  err='' if ok else status)
    now = time.time()
    frozen = False
    if ok and seq is not None:
        if st.get('sub_seq') is not None and seq <= st['sub_seq'] and \
                now - st.get('sub_seq_at', 0) >= max(12.0, st['target'] * 2):
            frozen = True
            if st['local'] == 'cctv1':
                _diag_set(err='子清单冻结')
        elif st.get('sub_seq') is None or seq > st['sub_seq']:
            st['sub_seq'] = seq
            st['sub_seq_at'] = now
    if (not ok or frozen) and st['mode'] == 'cast' and \
            now - st.get('sub_refresh_at', 0) >= 10:
        st['sub_refresh_at'] = now
        if _relay_refresh(st, force=not ok):
            fresh = _relay_sub_entry_fresh(st, name)
            if fresh and fresh['url'] != entry['url']:
                s2, t2, f2 = _relay_fetch_list(fresh['url'],
                                                fresh['headers'])
                if 200 <= s2 < 300 and '#EXTM3U' in t2:
                    seq2 = _relay_seq(t2)
                    if not ok or seq2 is None or seq is None or seq2 >= seq:
                        # 播放器继续轮询旧子清单名：把旧名remap到新票地址
                        st['seg_map'][name] = fresh
                        status, text, final = s2, t2, f2
                        ok = True
                        if seq2 is not None:
                            st['sub_seq'] = seq2
                            st['sub_seq_at'] = time.time()
    if not ok:
        return None
    _relay_target_dur(st, text)
    # 换票后 entry 可能已 remap；必须使用 fresh 的签名头，
    # 否则清单内密钥/分片继续携带旧票头而 401/403。
    current = st['seg_map'].get(name, entry)
    return _relay_rewrite_unified(text, final, st,
                                   current['headers'])

def _relay_unified_serve(handler, path):
    parts = [urllib.parse.unquote(p) for p in path.split('/') if p]
    # /relay/<local>/index.m3u8 或 /relay/<local>/<seg>
    if len(parts) != 3 or parts[0] != 'relay':
        return handler._send(404, 'not found', 'text/plain')
    local, name = parts[1], parts[2]
    if local not in _CAST_MAP and local not in _YSP_DIRECT_IDS:
        return handler._send(404, 'not found', 'text/plain')
    st = _relay_state_of(local)
    if name == 'index.m3u8':
        # 36/78/93同款：relay清单对任何UA都出清单，不拦截qqlive。
        # 调度点台302直达本relay，播放器UA可能是qqlive，拦截会回文本致2004。
        if local == 'cctv1':
            _diag_inc('index')
        # 防转圈：会话注册/现签/失败60s节流一律放后台，请求线程最多等
        # _RELAY_INDEX_WAIT 秒；旧版把这些同步挂在播放器连接上，
        # 多步串行+force重试轻松超过播放器超时，表现就是一直转圈连接超时。
        if (not st['list_text']
                or time.time() - st['list_at'] >= _relay_fresh_ms(st)):
            _relay_index_async(st).wait(_RELAY_INDEX_WAIT)
        if st['list_text']:
            return handler._send(200, st['list_text'],
                                 'application/vnd.apple.mpegurl')
        if local == 'cctv1':
            _diag_inc('index_wait')
        return handler._send(503, 'relay signing, retry', 'text/plain',
                             {'Retry-After': '1'})
    entry = st['seg_map'].get(name)
    if not entry:
        if local == 'cctv1':
            _diag_inc('seg_fail', last=404, err='分片名404')
        # 壳刚拿到的清单出现未知分片名=窗口被刷掉，回404让壳重拉清单；
        # 老名字（中途过期分片）回410，壳按新清单往前走而不是死重试
        age = time.time() - float(st.get('list_at') or 0)
        return handler._send(404 if age < 20 else 410,
                             'segment expired', 'text/plain')
    st['access'] = time.time()
    if st['mode'] == 'cast':
        # 照猫源 relaySeg：每分片更新频道活跃，心跳不把在播频道踢出 linked
        try:
            r = _cast_make_resolver()
            with r.state_cast_lock:
                r.state.channel_last_access[_CAST_MAP[local]] = now_f64()
        except Exception:
            pass
    try:
        if entry['kind'] == 'list':
            body = _relay_serve_sub_text(st, name)
            if not body:
                if local == 'cctv1':
                    _diag_set(err='子清单502')
                return handler._send(502, 'sub playlist failed', 'text/plain')
            return handler._send(200, body,
                                 'application/vnd.apple.mpegurl')
        body, ctype = _relay_fetch_seg_bytes(entry)
    except Exception as err:
        if local == 'cctv1' and entry['kind'] != 'list':
            _diag_inc('seg_fail', last=getattr(err, 'status', 0) or 502,
                      err=getattr(err, 'status', 0) or type(err).__name__)
        if st['mode'] == 'cast' \
                and getattr(err, 'status', 0) in (401, 403, 404):
            def _force():
                try:
                    _cast_make_resolver().ensure_channel(
                        _CAST_MAP[local], force=True)
                except Exception:
                    pass
            threading.Thread(target=_force, daemon=True).start()
        return handler._send(502, 'segment failed', 'text/plain')
    # Range 切片（照猫源）
    range_value = handler.headers.get('Range')
    start, end, status = 0, len(body) - 1, 200
    if range_value:
        m = re.match(r'bytes=(\d*)-(\d*)$', range_value.strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), end) if m.group(2) else end
            else:
                start = max(0, len(body) - int(m.group(2)))
            if start > end or start >= len(body):
                handler.send_response(416)
                handler.send_header('Content-Range',
                                    'bytes */%d' % len(body))
                handler.send_header('Content-Length', '0')
                handler.end_headers()
                return
            status = 206
    if local == 'cctv1' and entry['kind'] != 'list':
        _diag_inc('seg_ok', last=status)
    chunk = body[start:end + 1]
    handler.send_response(status)
    handler.send_header('Content-Type', ctype)
    handler.send_header('Content-Length', str(len(chunk)))
    handler.send_header('Accept-Ranges', 'bytes')
    handler.send_header('Cache-Control',
                        'public, max-age=300' if entry['kind'] == 'seg'
                        else 'no-store')
    if status == 206:
        handler.send_header('Content-Range',
                            'bytes %d-%d/%d' % (start, end, len(body)))
    handler.end_headers()
    if handler.command != 'HEAD':
        try:
            handler.wfile.write(chunk)
        except Exception:
            pass


QTV_MANIFEST = 'https://video11.qtv.com.cn/drm/%s/manifest.m3u8'

GX_LIST_API = 'https://api2019.gxtv.cn/memberApi/channel/channelList'

SZ_KEY_API = 'https://hls-api.sztv.com.cn/getCutvHlsLiveKey'

GDY_API = 'https://1812501212048408.cn-hangzhou.fc.aliyuncs.com/2016-08-15/proxy/node-api.online/node-api/tv/'

import hmac, socket, ssl

from email.utils import formatdate

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_DF_UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'

def _df_get(url,headers=None,timeout=12,data=None):
    h={'User-Agent':_DF_UA,'Accept-Encoding':'identity'}; 
    if headers: h.update(headers)
    req=urllib.request.Request(url,data=data,headers=h)
    with urllib.request.urlopen(req,timeout=timeout) as r: return r.read()

def _aes_dec(data,key,mode):
    try:
        from Crypto.Cipher import AES
        return AES.new(key,AES.MODE_CBC if mode=='cbc' else AES.MODE_ECB,iv=b'\x00'*16).decrypt(data) if mode=='cbc' else AES.new(key,AES.MODE_ECB).decrypt(data)
    except Exception: pass
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
        m=modes.CBC(b'\x00'*16) if mode=='cbc' else modes.ECB()
        d=Cipher(algorithms.AES(key),m).decryptor(); return d.update(data)+d.finalize()
    except Exception: pass
    try:
        import ctypes
        for libname in ('libcrypto.so','libcrypto.so.3','libcrypto.so.1.1'):
            try: lib=ctypes.CDLL(libname); break
            except Exception: lib=None
        if lib:
            lib.EVP_CIPHER_CTX_new.restype=ctypes.c_void_p; lib.EVP_aes_128_cbc.restype=ctypes.c_void_p; lib.EVP_aes_128_ecb.restype=ctypes.c_void_p
            cipher=(lib.EVP_aes_128_cbc if mode=='cbc' else lib.EVP_aes_128_ecb)()
            ctx=lib.EVP_CIPHER_CTX_new(); out=ctypes.create_string_buffer(len(data)+32); olen=ctypes.c_int(0); tlen=ctypes.c_int(0)
            lib.EVP_DecryptInit_ex(ctypes.c_void_p(ctx),ctypes.c_void_p(cipher),None,key,b'\x00'*16)
            lib.EVP_CIPHER_CTX_set_padding(ctypes.c_void_p(ctx),0)
            lib.EVP_DecryptUpdate(ctypes.c_void_p(ctx),out,ctypes.byref(olen),data,len(data))
            lib.EVP_DecryptFinal_ex(ctypes.c_void_p(ctx),ctypes.byref(out,olen.value),ctypes.byref(tlen))
            lib.EVP_CIPHER_CTX_free(ctypes.c_void_p(ctx))
            return out.raw[:olen.value+tlen.value]
    except Exception: pass
    # pure fallback (slow)
    w=_aes_expand_key(key); out=b''; prev=b'\x00'*16
    for i in range(0,len(data),16):
        blk=data[i:i+16]; dec=_aes_aes_block(blk,w,decrypt=True)
        out+=bytes(a^b for a,b in zip(dec,prev)) if mode=='cbc' else dec
        prev=blk
    return out

def _aes_sbox():
    # 算法生成 AES S 盒与逆盒，避免大表
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q
        s = x
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xFF
            s ^= x
        sbox[p] = (s ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv

_aes_SBOX, _aes_INV_SBOX = _aes_sbox()

_aes_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]

def _aes_expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_aes_SBOX[t[1]] ^ _aes_RCON[i // 4 - 1],
                 _aes_SBOX[t[2]], _aes_SBOX[t[3]], _aes_SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w

def _aes_xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF

def _aes_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _aes_xtime(a)
        b >>= 1
    return r

def _aes_aes_block(block, w, decrypt=False):
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]

    def add_rk(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    def sub(inv=False):
        box = _aes_INV_SBOX if inv else _aes_SBOX
        for r in range(4):
            for c in range(4):
                s[r][c] = box[s[r][c]]

    def shift(inv=False):
        for r in range(1, 4):
            row = [s[r][c] for c in range(4)]
            k = (4 - r) if inv else r
            for c in range(4):
                s[r][c] = row[(c + k) % 4]

    def mix(inv=False):
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            if inv:
                s[0][c] = _aes_mul(a[0], 14) ^ _aes_mul(a[1], 11) ^ _aes_mul(a[2], 13) ^ _aes_mul(a[3], 9)
                s[1][c] = _aes_mul(a[0], 9) ^ _aes_mul(a[1], 14) ^ _aes_mul(a[2], 11) ^ _aes_mul(a[3], 13)
                s[2][c] = _aes_mul(a[0], 13) ^ _aes_mul(a[1], 9) ^ _aes_mul(a[2], 14) ^ _aes_mul(a[3], 11)
                s[3][c] = _aes_mul(a[0], 11) ^ _aes_mul(a[1], 13) ^ _aes_mul(a[2], 9) ^ _aes_mul(a[3], 14)
            else:
                s[0][c] = _aes_mul(a[0], 2) ^ _aes_mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _aes_mul(a[1], 2) ^ _aes_mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _aes_mul(a[2], 2) ^ _aes_mul(a[3], 3)
                s[3][c] = _aes_mul(a[0], 3) ^ a[1] ^ a[2] ^ _aes_mul(a[3], 2)

    if not decrypt:
        add_rk(0)
        for rnd in range(1, 10):
            sub(); shift(); mix(); add_rk(rnd)
        sub(); shift(); add_rk(10)
    else:
        add_rk(10)
        for rnd in range(9, 0, -1):
            sub(True); shift(True); add_rk(rnd); mix(True)
        sub(True); shift(True); add_rk(0)
    return bytes(s[r][c] for c in range(4) for r in range(4))

def _aes_aes_cbc(data, key, decrypt=False):
    # IV 为 16 个 ASCII '0'，PKCS7 填充
    w = _aes_expand_key(key)
    iv = b'0' * 16
    out = b''
    if not decrypt:
        pad = 16 - len(data) % 16
        data = data + bytes([pad]) * pad
        prev = iv
        for i in range(0, len(data), 16):
            blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
            prev = _aes_aes_block(blk, w)
            out += prev
        return out
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _aes_aes_block(blk, w, decrypt=True)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
    return out

QD=[('qtv1at','青岛新闻综合'),('qtv2at','青岛生活服务'),('qtv3at','青岛影视'),('qtv4at','青岛都市'),('qtv6at','青岛教育')]

SZ=[('24725','深圳卫视4K','R77mK1v'),('7867','深圳卫视','AxeFRth'),('7868','深圳都市','ZwxzUXr'),('7880','深圳电视剧','4azbkoY'),('7881','深圳少儿','1SIQj6s'),('7869','深圳移动电视','wDF6KJ3'),('7944','深圳国际','sztvgjpd')]

GX_NAMES=['广西卫视','广西综艺旅游','广西都市','广西影视','广西新闻','广西国际','广西乐思购']

GDY_ROWS=[('3341', '3698', '北京', '昌平综合'), ('2281', '1463', '黑龙江', '大庆新闻综合'), ('2283', '1463', '黑龙江', '大庆教育'), ('1066', '1332', '辽宁', '金普新闻综合'), ('2598', '1332', '辽宁', '金普生活服务'), ('732', '1724', '河北', '冀州综合'), ('3654', '1425', '河北', '武强综合'), ('2125', '2556', '山西', '侯马电视台'), ('1203', '2653', '山西', '曲沃新闻综合'), ('2652', '2268', '山西', '吕梁新闻综合'), ('2653', '2268', '山西', '吕梁影视生活'), ('3406', '1779', '山西', '交城电视台'), ('3407', '1723', '山西', '潞州融媒'), ('2511', '3580', '山西', '芮城综合'), ('2308', '3185', '山东', '淄博新闻综合'), ('3492', '4042', '山东', '菏泽一套'), ('3493', '4042', '山东', '菏泽二套'), ('1588', '2465', '安徽', '宁国新闻综合'), ('3390', '4180', '安徽', '宿松新闻综合'), ('3350', '4104', '安徽', '桐城综合'), ('2851', '2577', '安徽', '阜阳新闻综合'), ('2853', '2577', '安徽', '阜阳生活'), ('142', '1081', '河南', '南阳新闻综合'), ('295', '1081', '河南', '南阳公共'), ('296', '1081', '河南', '南阳科教'), ('3662', '3616', '河南', '濮阳新闻综合'), ('3017', '3616', '河南', '濮阳公共'), ('340', '1465', '河南', '鹤壁新闻综合'), ('3061', '1500', '湖北', '襄阳综合'), ('2675', '1500', '湖北', '襄阳经济生活'), ('304', '1487', '湖北', '随州综合'), ('305', '1487', '湖北', '随州农村'), ('509', '1832', '湖北', '仙桃综合'), ('1982', '3165', '湖北', '蔡甸新闻综合'), ('2904', '3951', '湖北', '新洲综合'), ('3031', '3065', '湖北', '黄石新闻综合'), ('3032', '3065', '湖北', '黄石都市'), ('3623', '3065', '湖北', '黄石公共'), ('1811', '3179', '湖北', '恩施文旅'), ('3522', '3179', '湖北', '巴东综合'), ('3567', '3179', '湖北', '咸丰综合'), ('3612', '1936', '湖北', '荆门新闻综合'), ('346', '1648', '湖南', '长沙新闻综合'), ('348', '1648', '湖南', '长沙政法'), ('1788', '3275', '湖南', '浏阳电视台'), ('1699', '2193', '湖南', '岳阳新闻综合'), ('1701', '2193', '湖南', '岳阳文旅都市'), ('2053', '1366', '湖南', '株洲新闻综合'), ('1724', '1632', '湖南', '南县新闻'), ('3088', '4100', '湖南', '宜章新闻综合'), ('2574', '3313', '江西', '鹰潭新闻综合'), ('2778', '1610', '江苏', '淮安综合'), ('3177', '1812', '江苏', '新沂综合'), ('1181', '1482', '浙江', '富阳新闻综合'), ('2513', '3767', '浙江', '临平新闻'), ('187', '1176', '浙江', '建德综合'), ('170', '1356', '浙江', '乐清综合'), ('171', '1356', '浙江', '乐清新闻'), ('1335', '2768', '浙江', '永嘉新闻综合'), ('911', '1639', '浙江', '温岭新闻综合'), ('1287', '1639', '浙江', '温岭民生休闲'), ('1603', '2515', '浙江', '仙居新闻综合'), ('1361', '2840', '浙江', '新昌新闻'), ('1362', '2840', '浙江', '新昌生活'), ('1423', '1329', '浙江', '宁海新闻综合'), ('3152', '3512', '浙江', '奉化新闻综合'), ('1499', '1253', '浙江', '安吉新闻综合'), ('3711', '4099', '浙江', '金华新闻综合'), ('1796', '3071', '浙江', '义乌新闻'), ('2133', '3071', '浙江', '义乌商贸'), ('3090', '3071', '浙江', '义乌文艺'), ('1511', '1043', '浙江', '桐乡新闻综合'), ('699', '1945', '福建', '福清综合'), ('2068', '2656', '福建', '闽侯综合'), ('907', '1118', '福建', '平潭新闻综合'), ('908', '1118', '福建', '平潭旅游文化'), ('2597', '3454', '福建', '永安综合'), ('425', '1567', '福建', '沙县综合'), ('765', '2055', '福建', '尤溪综合'), ('2333', '3708', '福建', '泉港一套'), ('1792', '2311', '福建', '永春综合'), ('3102', '4113', '福建', '集美综合'), ('643', '1629', '广东', '信宜综合'), ('1902', '3370', '广西', '柳州新闻综合'), ('1808', '3370', '广西', '柳州科教'), ('3289', '4042', '广西', '玉林新闻综合'), ('3043', '4088', '贵州', '印江电视台'), ('1670', '1822', '四川', '南江电视台'), ('3686', '3277', '四川', '绵竹电视台'), ('391', '1743', '四川', '射洪综合'), ('2229', '3643', '新疆', '阿克苏汉语综合'), ('2233', '3643', '新疆', '阿克苏维语综合'), ('2234', '3643', '新疆', '阿克苏党员教育'), ('3377', '4239', '新疆', '布尔津哈萨克语'), ('1330', '1669', '海南', '儋州电视台'), ('64', '1114', '湖北', '孝感新闻'), ('3683', '1114', '湖北', '孝感生活'), ('2199', '2013', '湖北', '监利综合'), ('3724', '3179', '湖北', '恩施综合'), ('3831', '1887', '湖北', '阳新综合'), ('3947', '4736', '湖北', '房县综合'), ('3820', '3659', '湖北', '郧阳电视台'), ('1185', '1324', '浙江', '兰溪新闻综合'), ('2747', '3568', '浙江', '临安电视台'), ('3566', '1163', '浙江', '桐庐综合'), ('3697', '1346', '浙江', '慈溪新闻综合'), ('4051', '1358', '浙江', '永康新闻综合'), ('4050', '1358', '浙江', '永康华溪'), ('1343', '2502', '湖南', '道县综合'), ('2134', '1366', '湖南', '株洲公共'), ('3830', '1648', '湖南', '长沙文旅'), ('3991', '4802', '湖南', '湘西综合'), ('3990', '4802', '湖南', '湘西文化旅游'), ('356', '1648', '湖南', '长沙移动电视'), ('2803', '3350', '福建', '漳浦综合'), ('3952', '4744', '福建', '霞浦新闻'), ('175', '1116', '福建', '漳州新闻综合'), ('2201', '2593', '安徽', '蚌埠新闻'), ('3216', '1469', '安徽', '阜南新闻综合'), ('3886', '1610', '江苏', '淮安公共'), ('3706', '4436', '河南', '新乡新闻综合'), ('3708', '4436', '河南', '新乡公共'), ('3817', '2562', '河北', '饶阳综合'), ('1434', '1132', '广东', '开平综合'), ('4007', '4814', '贵州', '贵阳新闻综合'), ('3366', '4239', '新疆', '布尔津汉语')]

def _df_all():
    out=[]
    for s,n in QD: out.append(('qd:'+s,n,'青岛'))
    for i,n,l in SZ: out.append(('sz:'+i,n,'深圳'))
    for i,n in enumerate(GX_NAMES): out.append(('gx:%d'%i,n,'广西'))
    for pid,uin,grp,n in GDY_ROWS:
        if grp=='慢直播': continue
        out.append(('gdy:%s:%s'%(pid,uin),n,'广电云·'+grp))
    return out

_QD_KEY=bytes.fromhex('7164786d746f74746172637669646574')

def _qd_dec(data):
    if len(data)<=44 or data[:18]!=b'ARCVIDEO-PROTECTED': return data
    pkt=data[19]; s=int.from_bytes(data[20:24],'big'); o=(data[32]+1)*pkt
    wrapped=data[min(o,s)+28:min(o,s)+44]
    inner=_aes_dec(wrapped,_QD_KEY,'cbc')
    clen=16*((s+15)//16)
    cipher=data[28:28+o]+data[44+o:44+clen] if o<clen else data[28:28+clen]
    return _aes_dec(cipher,inner,'cbc')[:s]

_gx_cache={'at':0,'rows':[]}

def _gx_rows():
    if _gx_cache['rows'] and time.time()-_gx_cache['at']<3600: return _gx_cache['rows']
    form=urllib.parse.urlencode({'pageNo':1,'pageSize':1000,'liveMethod':'0','deptId':'0a509685ba1a11e884e55cf3fc49331c','platformId':'bd7d620a502d43c09b35469b3cd8c211'}).encode()
    rows=json.loads(_df_get(GX_LIST_API,{'Referer':'https://tv.gxtv.cn/'},20,form).decode())['data']['rows'][:7]
    _gx_cache.update(at=time.time(),rows=rows); return rows

def _gx_dec(seg,cid,content):
    key=hashlib.md5(('01234568'+cid).encode()).digest()
    blocks=max(sum(map(ord,cid+content))%32,4)
    out=bytearray(seg); cur={}; pess=[]
    for idx in range(0,len(seg)-187,188):
        p=seg[idx:idx+188]
        if p[0]!=0x47: continue
        pid=((p[1]&0x1f)<<8)|p[2]; afc=(p[3]>>4)&3
        if afc in (0,2): continue
        off=4+(1+p[4] if afc==3 else 0)
        if off>=188: continue
        if p[1]&0x40 and p[off:off+3]==b'\x00\x00\x01' and p[off+3]>=0xbc:
            if pid in cur: pess.append(cur[pid])
            cur[pid]={'slots':[],'data':bytearray()}
        if pid in cur:
            cur[pid]['slots'].append((idx+off,188-off)); cur[pid]['data']+=p[off:]
    pess+=list(cur.values())
    for pes in pess:
        data=pes['data']; hdr=9+data[8]; payload=bytearray(data[hdr:]); L=len(payload); t=L//blocks
        if t==0: continue
        o=t//2; r=(L-o-1)//16
        if r>0: payload[o:o+r*16]=_aes_dec(bytes(payload[o:o+r*16]),key,'ecb')
        last=bytes(payload[(blocks-1)*t:blocks*t]); mid=bytes(payload[t:(blocks-1)*t])
        payload[2*t:blocks*t]=mid; payload[t:2*t]=last
        full=bytes(data[:hdr])+bytes(payload); pos=0
        for st,ln in pes['slots']: out[st:st+ln]=full[pos:pos+ln]; pos+=ln
    return bytes(out)

_SZ_SECRET=base64.b64decode('eFVKN0dsczQ1U3QwQ1RuYXRud1p3c0g0VXlZajBycFg=')

_sz_key={}

def _sz_playkey(live):
    hit=_sz_key.get(live)
    if hit and time.time()-hit[0]<1800: return hit[1]
    sec=int(time.time()); tok=hashlib.md5(('%d%scutvLiveStream|Dream2017'%(sec,live)).encode()).hexdigest()
    raw=_df_get('%s?t=%d&id=%s&token=%s&at=1'%(SZ_KEY_API,sec,live,tok),{'Referer':'https://www.sztv.com.cn/'},12).decode().strip().strip('"')
    split=len(raw)-len(raw)//2; key=base64.b64decode((raw[split:]+raw[:split])[::-1]).decode()
    _sz_key[live]=(time.time(),key); return key

def _sz_sign(path):
    exp=format(int(time.time())+7200,'x')
    sign=hashlib.md5(('ejow6p6p6hmrm9g96beh2knecdq5kyw9bp0zxyg7'+path+exp).encode()).hexdigest()
    return 'https://sztv-live.sztv.com.cn%s?sign=%s&t=%s'%(path,sign,exp)

_sz_report=[0]

def _sz_ping():
    if time.time()-_sz_report[0]<300: return
    _sz_report[0]=time.time()
    threading.Thread(target=lambda: _df_get('https://sztv-live.sztv.com.cn/favicon.ico',{'Referer':'https://www.sztv.com.cn/'},5),daemon=True).start()

def _ws_connect(host,port,path,proto=None):
    proxy=os.environ.get('https_proxy') or os.environ.get('HTTPS_PROXY')
    if proxy:
        pu=urllib.parse.urlparse(proxy)
        s=socket.create_connection((pu.hostname,pu.port or 3128),timeout=10)
        auth=''
        if pu.username:
            auth='Proxy-Authorization: Basic '+base64.b64encode(('%s:%s'%(urllib.parse.unquote(pu.username),urllib.parse.unquote(pu.password or ''))).encode()).decode()+'\r\n'
        s.sendall(('CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n%s\r\n'%(host,port,host,port,auth)).encode())
        buf=b''
        while b'\r\n\r\n' not in buf:
            d=s.recv(4096)
            if not d: raise IOError('proxy closed')
            buf+=d
        if b' 200' not in buf.split(b'\r\n')[0]: raise IOError('proxy connect '+buf[:80].decode('ignore'))
    else:
        s=socket.create_connection((host,port),timeout=10)
    s=ssl.create_default_context().wrap_socket(s,server_hostname=host)
    key=base64.b64encode(os.urandom(16)).decode()
    lines=['GET %s HTTP/1.1'%path,'Host: %s'%host,'Upgrade: websocket','Connection: Upgrade','Sec-WebSocket-Key: '+key,'Sec-WebSocket-Version: 13']
    if proto: lines.append('Sec-WebSocket-Protocol: '+proto)
    s.sendall(('\r\n'.join(lines)+'\r\n\r\n').encode())
    buf=b''
    while b'\r\n\r\n' not in buf:
        d=s.recv(4096)
        if not d: raise IOError('ws handshake closed')
        buf+=d
    if b' 101' not in buf.split(b'\r\n')[0]: raise IOError('ws handshake '+buf[:80].decode('ignore'))
    s.settimeout(None); return s

def _ws_send(s,payload,opcode=1):
    if isinstance(payload,str): payload=payload.encode()
    mask=os.urandom(4); n=len(payload)
    hdr=bytes([0x80|opcode])
    if n<126: hdr+=bytes([0x80|n])
    elif n<65536: hdr+=bytes([0x80|126])+struct.pack('>H',n)
    else: hdr+=bytes([0x80|127])+struct.pack('>Q',n)
    s.sendall(hdr+mask+bytes(b^mask[i%4] for i,b in enumerate(payload)))

def _ws_recv_loop(s):
    try:
        while True:
            d=s.recv(65536)
            if not d: break
    except Exception: pass

def _mqtt_str(x):
    b=x.encode() if isinstance(x,str) else x; return struct.pack('>H',len(b))+b

def _mqtt_pkt(t,payload):
    out=bytes([t]); n=len(payload)
    while True:
        b=n%128; n//=128
        out+=bytes([b|(0x80 if n else 0)])
        if not n: break
    return out+payload

_gdy_sess={}

_gdy_lock=threading.Lock()

def _gdy_session(pid,uin):
    k=(pid,uin)
    with _gdy_lock:
        sess=_gdy_sess.get(k)
        if sess and time.time()-sess['at']<3600: sess['used']=time.time(); return sess
    hdr={'Referer':'https://web.guangdianyun.tv/tv/?id='+pid}
    info=json.loads(_df_get(GDY_API+'channelInfo?id=%s&uin=%s'%(pid,uin),hdr,12).decode())['data']
    cid=str(uuid.uuid4())
    play=json.loads(_df_get(GDY_API+'getPlayAddress?id=%s&uin=%s&clientId=%s'%(pid,uin,cid),hdr,12).decode())
    hls=(play.get('data') or {}).get('hlsUrl','')
    if not hls: raise IOError('gdy no hls')
    sess={'at':time.time(),'used':time.time(),'hls':hls,'cid':cid}
    def watch():
        try:
            s=_ws_connect('bapi.guangdianyun.tv',443,'/v1/stats/channel/watchTime')
            threading.Thread(target=_ws_recv_loop,args=(s,),daemon=True).start()
            first=True
            while time.time()-sess['used']<120:
                msg=json.dumps({'msg':'first' if first else '','uuid':cid,'ua':_DF_UA,'time':int(time.time()),'userId':0,'id':int(pid),'type':'tv','uin':int(uin),'liveNowStatus':1})
                _ws_send(s,msg); first=False; time.sleep(10)
            s.close()
        except Exception: pass
    def mqtt():
        try:
            s=_ws_connect('mqttdms.aodianyun.com',8300,'/mqtt','mqtt')
            threading.Thread(target=_ws_recv_loop,args=(s,),daemon=True).start()
            var=_mqtt_str('MQTT')+bytes([4,0xC2])+struct.pack('>H',60)
            payload=_mqtt_str(cid)+_mqtt_str('')+_mqtt_str(info.get('sub_key',''))
            _ws_send(s,_mqtt_pkt(0x10,var+payload),2)
            time.sleep(0.5)
            topics=[info.get('dmsTopic',''),info.get('dmsDataTopic',''),'sys/notify/lss']
            sub=struct.pack('>H',1)+b''.join(_mqtt_str(t)+b'\x00' for t in topics if t)
            _ws_send(s,_mqtt_pkt(0x82,sub),2)
            while time.time()-sess['used']<120:
                time.sleep(50); _ws_send(s,_mqtt_pkt(0xC0,b''),2)
            s.close()
        except Exception: pass
    threading.Thread(target=watch,daemon=True).start()
    threading.Thread(target=mqtt,daemon=True).start()
    with _gdy_lock: _gdy_sess[k]=sess
    return sess

_DF_PORT=[0]

def _rewrite(text,base,prefix,segprefix):
    out=[]
    for line in text.splitlines():
        s=line.strip()
        if not s: continue
        if s.startswith('#'): out.append(s)
        else:
            u=urllib.parse.urljoin(base,s)
            out.append(segprefix+urllib.parse.quote(u,safe=''))
    return '\n'.join(out)+'\n'

class _DfH(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _send(self,code,body,ct='video/mp2t'):
        self.send_response(code); self.send_header('Content-Type',ct); self.send_header('Content-Length',str(len(body))); self.end_headers()
        if self.command!='HEAD': self.wfile.write(body)
    def do_GET(self):
        u=urllib.parse.urlparse(self.path); q=urllib.parse.parse_qs(u.query)
        try:
            if u.path.startswith('/qd/'):
                stream=u.path[4:-5]; base=QTV_MANIFEST%stream
                txt=_df_get(base,{'Referer':'https://www.qtv.com.cn/live/tv/'}).decode()
                return self._send(200,_rewrite(txt,base,'','/qdseg?u=').encode(),'application/vnd.apple.mpegurl')
            if u.path=='/qdseg':
                return self._send(200,_qd_dec(_df_get(q['u'][0],{'Referer':'https://www.qtv.com.cn/live/tv/'},15)))
            if u.path.startswith('/gx/'):
                idx=int(u.path[4:-5]); row=_gx_rows()[idx]
                txt=_df_get(row['encodeM3u8'],{'Referer':'https://tv.gxtv.cn/'}).decode()
                var=[l.strip() for l in txt.splitlines() if l.strip() and not l.startswith('#')][0]
                vurl=urllib.parse.urljoin(row['encodeM3u8'],var)
                txt2=_df_get(vurl,{'Referer':'https://tv.gxtv.cn/'}).decode()
                return self._send(200,re.sub(r'(?m)^#EXT-X-(?:ENDLIST|PLAYLIST-TYPE:[^\n]*)\s*$','',_rewrite(txt2,vurl,'','/gxseg/%d?u='%idx)).encode(),'application/vnd.apple.mpegurl')
            if u.path.startswith('/gxseg/'):
                idx=int(u.path[7:]); row=_gx_rows()[idx]
                seg=_df_get(q['u'][0],{'Referer':'https://tv.gxtv.cn/'},20)
                return self._send(200,_gx_dec(seg,row['encodingId'],row['encodingKey']))
            if u.path.startswith('/sz/'):
                cid=u.path[4:-5]; row=[r for r in SZ if r[0]==cid][0]
                _sz_ping()
                path='/%s/500/%s.m3u8'%(row[2],_sz_playkey(row[2]))
                txt=_df_get(_sz_sign(path),{'Referer':'https://www.sztv.com.cn/'},15).decode()
                out=[]
                for line in txt.splitlines():
                    s=line.strip()
                    if not s: continue
                    if s.startswith('#'):
                        out.append(re.sub(r'URI="([^"]+)"',lambda m:'URI="/szseg?u=%s"'%urllib.parse.quote(urllib.parse.urlparse(urllib.parse.urljoin('https://sztv-live.sztv.com.cn'+path,m.group(1))).path,safe=''),s))
                    else:
                        p=urllib.parse.urlparse(urllib.parse.urljoin('https://sztv-live.sztv.com.cn'+path,s)).path
                        out.append(('/szpl?u=' if p.endswith('.m3u8') else '/szseg?u=')+urllib.parse.quote(p,safe=''))
                return self._send(200,('\n'.join(out)+'\n').encode(),'application/vnd.apple.mpegurl')
            if u.path in ('/szpl','/szseg'):
                _sz_ping(); body=_df_get(_sz_sign(q['u'][0]),{'Referer':'https://www.sztv.com.cn/'},15)
                if u.path=='/szpl':
                    txt=body.decode(); out=[]
                    for line in txt.splitlines():
                        s=line.strip()
                        if not s: continue
                        if s.startswith('#'): out.append(s)
                        else:
                            p=urllib.parse.urlparse(urllib.parse.urljoin('https://sztv-live.sztv.com.cn'+q['u'][0],s)).path
                            out.append('/szseg?u='+urllib.parse.quote(p,safe=''))
                    return self._send(200,('\n'.join(out)+'\n').encode(),'application/vnd.apple.mpegurl')
                return self._send(200,body)
            if u.path.startswith('/gdy/'):
                pid,uin=u.path[5:-5].split(':')
                sess=_gdy_session(pid,uin); sess['used']=time.time()
                last=None
                for _ in range(8):
                    try:
                        txt=_df_get(sess['hls'],{'Referer':'https://web.guangdianyun.tv/tv/?id='+pid},10).decode()
                        if '#EXTM3U' in txt: break
                    except Exception as e: last=e
                    time.sleep(1)
                else: raise IOError('gdy playlist %r'%last)
                out=[]
                for line in txt.splitlines():
                    s=line.strip()
                    if not s: continue
                    out.append(s if s.startswith('#') else urllib.parse.urljoin(sess['hls'],s))
                return self._send(200,('\n'.join(out)+'\n').encode(),'application/vnd.apple.mpegurl')
            return self._send(404,b'not found','text/plain')
        except Exception as e:
            return self._send(502,('relay error: %s'%e).encode(),'text/plain')
    do_HEAD=do_GET

def _df_start():
    if _DF_PORT[0]: return _DF_PORT[0]
    for port in range(18990,19000):
        try:
            srv=ThreadingHTTPServer(('127.0.0.1',port),_DfH); break
        except Exception: continue
    else:
        srv=ThreadingHTTPServer(('127.0.0.1',0),_DfH); port=srv.server_address[1]
    _DF_PORT[0]=port
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return port

_PROV_ORDER = ['北京','天津','河北','山西','内蒙古','辽宁','吉林','黑龙江','上海','江苏','浙江','安徽','福建','江西','山东','河南','湖北','湖南','广东','广西','海南','重庆','四川','贵州','云南','西藏','陕西','甘肃','青海','宁夏','新疆','香港','澳门']

_PROV_ALIAS = {'杭州':'浙江','宁波':'浙江','嘉兴':'浙江','绍兴':'浙江','台州':'浙江','浙江地方':'浙江','深圳':'广东','青岛':'山东'}


CHANNELS = [['卫视频道', '广西卫视', 'gx:0'], ['卫视频道', '深圳卫视', 'sz:7867'], ['卫视频道', '深圳卫视4K', 'sz:24725'], ['北京', '昌平综合', 'gdy:3341:3698'], ['河北', '冀州综合', 'gdy:732:1724'], ['河北', '武强综合', 'gdy:3654:1425'], ['河北', '饶阳综合', 'gdy:3817:2562'], ['山西', '侯马电视台', 'gdy:2125:2556'], ['山西', '曲沃新闻综合', 'gdy:1203:2653'], ['山西', '吕梁新闻综合', 'gdy:2652:2268'], ['山西', '吕梁影视生活', 'gdy:2653:2268'], ['山西', '交城电视台', 'gdy:3406:1779'], ['山西', '潞州融媒', 'gdy:3407:1723'], ['山西', '芮城综合', 'gdy:2511:3580'], ['辽宁', '金普新闻综合', 'gdy:1066:1332'], ['辽宁', '金普生活服务', 'gdy:2598:1332'], ['黑龙江', '大庆新闻综合', 'gdy:2281:1463'], ['黑龙江', '大庆教育', 'gdy:2283:1463'], ['江苏', '淮安综合', 'gdy:2778:1610'], ['江苏', '新沂综合', 'gdy:3177:1812'], ['江苏', '淮安公共', 'gdy:3886:1610'], ['浙江', '富阳新闻综合', 'gdy:1181:1482'], ['浙江', '临平新闻', 'gdy:2513:3767'], ['浙江', '建德综合', 'gdy:187:1176'], ['浙江', '乐清综合', 'gdy:170:1356'], ['浙江', '乐清新闻', 'gdy:171:1356'], ['浙江', '永嘉新闻综合', 'gdy:1335:2768'], ['浙江', '温岭新闻综合', 'gdy:911:1639'], ['浙江', '温岭民生休闲', 'gdy:1287:1639'], ['浙江', '仙居新闻综合', 'gdy:1603:2515'], ['浙江', '新昌新闻', 'gdy:1361:2840'], ['浙江', '新昌生活', 'gdy:1362:2840'], ['浙江', '宁海新闻综合', 'gdy:1423:1329'], ['浙江', '奉化新闻综合', 'gdy:3152:3512'], ['浙江', '安吉新闻综合', 'gdy:1499:1253'], ['浙江', '金华新闻综合', 'gdy:3711:4099'], ['浙江', '义乌新闻', 'gdy:1796:3071'], ['浙江', '义乌商贸', 'gdy:2133:3071'], ['浙江', '义乌文艺', 'gdy:3090:3071'], ['浙江', '桐乡新闻综合', 'gdy:1511:1043'], ['浙江', '兰溪新闻综合', 'gdy:1185:1324'], ['浙江', '临安电视台', 'gdy:2747:3568'], ['浙江', '桐庐综合', 'gdy:3566:1163'], ['浙江', '慈溪新闻综合', 'gdy:3697:1346'], ['浙江', '永康新闻综合', 'gdy:4051:1358'], ['浙江', '永康华溪', 'gdy:4050:1358'], ['安徽', '宁国新闻综合', 'gdy:1588:2465'], ['安徽', '宿松新闻综合', 'gdy:3390:4180'], ['安徽', '桐城综合', 'gdy:3350:4104'], ['安徽', '阜阳新闻综合', 'gdy:2851:2577'], ['安徽', '阜阳生活', 'gdy:2853:2577'], ['安徽', '蚌埠新闻', 'gdy:2201:2593'], ['安徽', '阜南新闻综合', 'gdy:3216:1469'], ['福建', '漳州新闻综合', 'gdy:175:1116'], ['福建', '福清综合', 'gdy:699:1945'], ['福建', '闽侯综合', 'gdy:2068:2656'], ['福建', '平潭新闻综合', 'gdy:907:1118'], ['福建', '平潭旅游文化', 'gdy:908:1118'], ['福建', '永安综合', 'gdy:2597:3454'], ['福建', '沙县综合', 'gdy:425:1567'], ['福建', '尤溪综合', 'gdy:765:2055'], ['福建', '泉港一套', 'gdy:2333:3708'], ['福建', '永春综合', 'gdy:1792:2311'], ['福建', '集美综合', 'gdy:3102:4113'], ['福建', '漳浦综合', 'gdy:2803:3350'], ['福建', '霞浦新闻', 'gdy:3952:4744'], ['江西', '鹰潭新闻综合', 'gdy:2574:3313'], ['山东', '青岛新闻综合', 'qd:qtv1at'], ['山东', '青岛生活服务', 'qd:qtv2at'], ['山东', '青岛影视', 'qd:qtv3at'], ['山东', '青岛都市', 'qd:qtv4at'], ['山东', '青岛教育', 'qd:qtv6at'], ['山东', '淄博新闻综合', 'gdy:2308:3185'], ['山东', '菏泽一套', 'gdy:3492:4042'], ['山东', '菏泽二套', 'gdy:3493:4042'], ['河南', '南阳新闻综合', 'gdy:142:1081'], ['河南', '南阳公共', 'gdy:295:1081'], ['河南', '南阳科教', 'gdy:296:1081'], ['河南', '濮阳新闻综合', 'gdy:3662:3616'], ['河南', '濮阳公共', 'gdy:3017:3616'], ['河南', '鹤壁新闻综合', 'gdy:340:1465'], ['河南', '新乡新闻综合', 'gdy:3706:4436'], ['河南', '新乡公共', 'gdy:3708:4436'], ['湖北', '襄阳综合', 'gdy:3061:1500'], ['湖北', '襄阳经济生活', 'gdy:2675:1500'], ['湖北', '随州综合', 'gdy:304:1487'], ['湖北', '随州农村', 'gdy:305:1487'], ['湖北', '仙桃综合', 'gdy:509:1832'], ['湖北', '蔡甸新闻综合', 'gdy:1982:3165'], ['湖北', '新洲综合', 'gdy:2904:3951'], ['湖北', '黄石新闻综合', 'gdy:3031:3065'], ['湖北', '黄石都市', 'gdy:3032:3065'], ['湖北', '黄石公共', 'gdy:3623:3065'], ['湖北', '恩施文旅', 'gdy:1811:3179'], ['湖北', '巴东综合', 'gdy:3522:3179'], ['湖北', '咸丰综合', 'gdy:3567:3179'], ['湖北', '荆门新闻综合', 'gdy:3612:1936'], ['湖北', '孝感新闻', 'gdy:64:1114'], ['湖北', '孝感生活', 'gdy:3683:1114'], ['湖北', '监利综合', 'gdy:2199:2013'], ['湖北', '恩施综合', 'gdy:3724:3179'], ['湖北', '阳新综合', 'gdy:3831:1887'], ['湖北', '房县综合', 'gdy:3947:4736'], ['湖北', '郧阳电视台', 'gdy:3820:3659'], ['湖南', '长沙新闻综合', 'gdy:346:1648'], ['湖南', '长沙政法', 'gdy:348:1648'], ['湖南', '浏阳电视台', 'gdy:1788:3275'], ['湖南', '岳阳新闻综合', 'gdy:1699:2193'], ['湖南', '岳阳文旅都市', 'gdy:1701:2193'], ['湖南', '株洲新闻综合', 'gdy:2053:1366'], ['湖南', '南县新闻', 'gdy:1724:1632'], ['湖南', '宜章新闻综合', 'gdy:3088:4100'], ['湖南', '道县综合', 'gdy:1343:2502'], ['湖南', '株洲公共', 'gdy:2134:1366'], ['湖南', '长沙文旅', 'gdy:3830:1648'], ['湖南', '湘西综合', 'gdy:3991:4802'], ['湖南', '湘西文化旅游', 'gdy:3990:4802'], ['湖南', '长沙移动电视', 'gdy:356:1648'], ['广东', '深圳都市', 'sz:7868'], ['广东', '深圳电视剧', 'sz:7880'], ['广东', '深圳少儿', 'sz:7881'], ['广东', '深圳移动电视', 'sz:7869'], ['广东', '深圳国际', 'sz:7944'], ['广东', '信宜综合', 'gdy:643:1629'], ['广东', '开平综合', 'gdy:1434:1132'], ['广西', '广西综艺旅游', 'gx:1'], ['广西', '广西都市', 'gx:2'], ['广西', '广西影视', 'gx:3'], ['广西', '广西新闻', 'gx:4'], ['广西', '广西国际', 'gx:5'], ['广西', '广西乐思购', 'gx:6'], ['广西', '柳州新闻综合', 'gdy:1902:3370'], ['广西', '柳州科教', 'gdy:1808:3370'], ['广西', '玉林新闻综合', 'gdy:3289:4042'], ['海南', '儋州电视台', 'gdy:1330:1669'], ['四川', '南江电视台', 'gdy:1670:1822'], ['四川', '绵竹电视台', 'gdy:3686:3277'], ['四川', '射洪综合', 'gdy:391:1743'], ['贵州', '印江电视台', 'gdy:3043:4088'], ['贵州', '贵阳新闻综合', 'gdy:4007:4814'], ['新疆', '阿克苏汉语综合', 'gdy:2229:3643'], ['新疆', '阿克苏维语综合', 'gdy:2233:3643'], ['新疆', '阿克苏党员教育', 'gdy:2234:3643'], ['新疆', '布尔津哈萨克语', 'gdy:3377:4239'], ['新疆', '布尔津汉语', 'gdy:3366:4239']]

def channels(): return list(CHANNELS)
def start():
    for fn in ('_relay_start', '_df_start'):
        try: globals()[fn]()
        except Exception: pass
def play_url(sid):
    if sid.startswith('ysp:'):
        start()
        return 'http://127.0.0.1:%d/relay/%s/index.m3u8' % (_RELAY_PORT, sid[4:])
    pre, rest = sid.split(':', 1)
    return 'http://127.0.0.1:%d/%s/%s.m3u8' % (_df_start(), pre, rest)
def gx_rows():
    return _gx_rows()
# 照直签模块：resolve_sid回本模块relay固定地址+调度拉取头，
# 调度拉取(UA=qqlive)得非清单文本后302到relay，播放器直连。
HEADERS = {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
def resolve_sid(sid):
    return play_url(sid), HEADERS


# ================= 防转圈：清单取票异步化 =================
_RELAY_INDEX_WAIT = 2.5
_RELAY_PENDING = {}
_RELAY_PENDING_LOCK = threading.Lock()


def _relay_index_async(st):
    """触发一次后台取票，返回 Event；同一个台同时只起一个取票线程。"""
    local = st['local']
    with _RELAY_PENDING_LOCK:
        ev = _RELAY_PENDING.get(local)
        if ev is not None:
            return ev
        ev = threading.Event()
        _RELAY_PENDING[local] = ev
        def _work():
            try:
                _relay_refresh(st)
            except Exception:
                pass
            finally:
                with _RELAY_PENDING_LOCK:
                    _RELAY_PENDING.pop(local, None)
                ev.set()
        threading.Thread(target=_work, daemon=True,
                         name='relay-sign-' + str(local)).start()
        return ev


# ================= 调度版自检（新增，不改原有任何行为） =================
def selftest():
    """不联网、不取票。确认 sys.modules 是活 globals、cast/dataclass 反查正常、
    本机服务与对外接口就绪。返回 dict，异常只记录不抛出。
    用法：调度 exec 后 mod.selftest()；或本地 import 后 公共中转.selftest()。"""
    import sys as _st_sys
    import dataclasses as _st_dc
    import typing as _st_tp
    out = {'name': __name__}
    try:
        _live = _st_sys.modules.get(__name__)
        out['sys_modules_live'] = bool(
            _live is not None and getattr(_live, '__dict__', None) is globals())
        ok, bad = [], []
        for _cn in ('DeviceProfile', 'DeviceState', 'AppStartResult', 'AppSession'):
            _c = globals().get(_cn)
            if _c is None:
                bad.append(_cn + ':missing'); continue
            try:
                _st_dc.fields(_c)
                _st_tp.get_type_hints(_c)
                if _c.__module__ != __name__:
                    bad.append(_cn + ':module=' + str(_c.__module__))
                else:
                    ok.append(_cn)
            except Exception as _e:
                bad.append(_cn + ':' + type(_e).__name__ + ':' + str(_e)[:80])
        out['dataclass_ok'] = ok
        out['dataclass_bad'] = bad
        start()
        out['relay_port'] = _RELAY_PORT
        out['cast_port'] = _CAST_PORT
        out['df_port'] = _DF_PORT[0]
        out['relay_cast_same_port'] = (_RELAY_PORT == _CAST_PORT)
        out['play_url_ysp'] = play_url('ysp:cctv1')
        out['play_url_df'] = play_url('qd:qtv1at')
        out['resolve_sid'] = resolve_sid('ysp:cctv1')[0]
        out['headers'] = dict(HEADERS)
        out['interface_ok'] = all(callable(globals().get(_f)) for _f in
                                 ('start', 'play_url', 'gx_rows', 'resolve_sid', 'channels'))
        out['cast_map_size'] = len(_CAST_MAP)
        out['ysp_direct_ids'] = sorted(_YSP_DIRECT_IDS)
        out['index_wait_sec'] = _RELAY_INDEX_WAIT
        out['async_index_ok'] = callable(globals().get('_relay_index_async'))
        out['ok'] = bool(out['sys_modules_live'] and not bad
                         and out['interface_ok'] and out['relay_cast_same_port']
                         and out['async_index_ok'])
    except Exception as _e:
        out['ok'] = False
        out['error'] = type(_e).__name__ + ':' + str(_e)[:200]
    return out
