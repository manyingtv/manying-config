# -*- coding: utf-8 -*-
"""
央卫浙现签：央视频道、卫视频道、浙江地方共 82 台，点台现签官方地址。
"""

# ---- 采集/接口地址 ----
YSP_API = 'https://bkliveinfo.ysp.cctv.cn/'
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


# ---- 频道表：(id, 台名, 城市, 参数) ----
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
_zj_CITIES = ['宁波', '台州', '杭州', '嘉兴', '绍兴', '浙江地方']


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


# ---- 宁波：直播页 -> 播放器配置 -> 频道资料 -> 签名接口 ----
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


# ---- 杭州：频道接口取 hd 签名清单 ----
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


# ---- 趣看托管（台州/嘉兴/浙江地方）：md5 签名换播放地址 ----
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


# ---- 绍兴：官网接口现发现地址 ----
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

import base64
import hashlib
import http.client
import json
import os
import re
import struct
import time
import urllib.parse
import urllib.request
import uuid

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
    body = struct.pack('>I', ts) + _ysp_lp(guid[-5:]) + _ysp_lp('null'[-5:]) + _ysp_lp('null'[-5:]) + _ysp_lp('-1')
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
    for row in _ysp_CHANNELS:
        if row[0] == cid:
            defn = row[4] if len(row) > 4 and row[4] else 'fhd'
            for _ in range(3):
                try:
                    data = _ysp_play_url(row[2], row[3], defn)
                except Exception:
                    continue
                if int(data.get('iretcode', -1)) == 0 and data.get('playurl'):
                    return data['playurl']
            return ''
    return ''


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


# 央视组：CCTV/CGTN/剧场/CETV/国学；卫视组：各省卫视
_YSP_CCTV_IDS = set(r[0] for r in _ysp_CHANNELS
                    if '卫视' not in r[1])


def _all_list():
    lst = []
    for r in _ysp_CHANNELS:
        grp = '央视频道' if r[0] in _YSP_CCTV_IDS else '卫视频道'
        lst.append({'vod_id': 'ysp:' + r[0], 'vod_name': r[1], 'vod_pic': '',
                    'vod_remarks': grp + '现签'})
    for r in _zj_CHANNELS:
        lst.append({'vod_id': 'zj:' + r[0], 'vod_name': r[1], 'vod_pic': '',
                    'vod_remarks': r[2] + '现签'})
    return lst


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):
    def init(self, extend=''):
        pass

    def getName(self):
        return '央卫浙现签'

    def homeContent(self, filter=False):
        classes = [{'type_id': 'cctv', 'type_name': '央视频道'},
                   {'type_id': 'ws', 'type_name': '卫视频道'},
                   {'type_id': 'zj', 'type_name': '浙江地方'}]
        classes += [{'type_id': 'zj:' + c,
                     'type_name': '浙县级' if c == '浙江地方' else c}
                    for c in _zj_CITIES]
        return {'class': classes, 'list': _all_list()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        if tid == 'cctv':
            lst = [x for x in _all_list()
                   if x['vod_id'].startswith('ysp:')
                   and x['vod_id'][4:] in _YSP_CCTV_IDS]
        elif tid == 'ws':
            lst = [x for x in _all_list()
                   if x['vod_id'].startswith('ysp:')
                   and x['vod_id'][4:] not in _YSP_CCTV_IDS]
        elif tid == 'zj':
            lst = [x for x in _all_list() if x['vod_id'].startswith('zj:')]
        elif isinstance(tid, str) and tid.startswith('zj:') and tid[3:] in _zj_CITIES:
            city = tid[3:]
            lst = [{'vod_id': 'zj:' + r[0], 'vod_name': r[1], 'vod_pic': '',
                    'vod_remarks': r[2] + '现签'}
                   for r in _zj_CHANNELS if r[2] == city]
        else:
            lst = _all_list()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        cid = ids[0] if ids else ''
        name = cid
        for x in _all_list():
            if x['vod_id'] == cid:
                name = x['vod_name']
        return {'list': [{'vod_id': cid, 'vod_name': name, 'vod_pic': '',
                          'vod_play_from': '央卫浙现签',
                          'vod_play_url': '播放$' + cid}]}

    def playerContent(self, flag, id, vipFlags=None):
        if isinstance(id, str) and id.startswith('zj:'):
            url, header = _zj_resolve(id[3:])
            h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
            h.update(header)
            return {'parse': 0, 'url': url, 'header': h}
        cid = id[4:] if isinstance(id, str) and id.startswith('ysp:') else id
        url = _ysp_resolve(cid)
        return {'parse': 0, 'url': url,
                'header': {'User-Agent': 'qqlive',
                           'Referer': 'https://live.cctv.cn/'}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': [x for x in _all_list() if key in x['vod_name']]}
