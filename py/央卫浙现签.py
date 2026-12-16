# -*- coding: utf-8 -*-
"""
央卫浙现签（央视频道50）：50版补回47版合并漏带的4个接口地址常量（青岛/广西/深圳/广电云），其它不动；49版删慢直播97路，48版只改分类名（只央视频道带版本号，其它分类不带），47版合并地方现签242台（青岛/深圳/广西/广电云），卫视归卫视、地方台分各省板块，重复台去旧留本省/广电云线，深圳/广西卫视换本省线，央视cast/其余11台直签/浙江不动。46版只把13台直签签空降清晰度（fhd→shd→hd→sd）搬入_ysp_sign_entries，CCTV cast/浙江/起播不动（45版已用过不复用）。44版cast已注册身份形态+cloud_guid占位：先走cloud get取真实guid，注册失败/空guid不挡取票（占位guid只进心跳/设备上报，不进live/VDN取票），心跳失败不挡起播；央视/卫视/省级/地方627台，点台现签官方地址；
43版cast控制面请求头原样发送（绕开urllib改写头名大小写、Accept-Encoding只发一条，注册头大小写与猫源一致）；cast26台照猫源中转交付：清单2秒刷新重拉票清单、分片本机中转带签名头、心跳保活；42版cast身份固定写死一套（固定画像/android_id/mac/registered_at，不再随机生成、400不换身份，注册流程保留兜底，旧随机身份文件自动覆盖为固定身份）；34版加CCTV1诊断线路（只记录状态不改播放）；33版修回放窗口停播（清单裁到直播边缘、子清单过期/序号冻结换票续拉、回format m3u8）；13台直签中转子清单滚动，不预热不预取。
"""
from __future__ import annotations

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
import threading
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


_YSP_DEFN_LADDER = ['fhd', 'shd', 'hd', 'sd']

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
            ladder = [defn] + [d for d in _YSP_DEFN_LADDER if d != defn]
            last = ''
            for d in ladder:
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
_ysp_sign_times = []
_ysp_entry_lock = threading.Lock()


def _ysp_sign_entries(cid, force=False):
    """直签入口主+备：入口缓存5分钟、取票20张/分钟，403不连打。"""
    row = next((r for r in _ysp_CHANNELS if r[0] == cid), None)
    if not row:
        return []
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
        if not force and hit and time.time() - hit[1] < 300:
            return list(hit[0])
        now = time.time()
        while _ysp_sign_times and now - _ysp_sign_times[0] > 60:
            _ysp_sign_times.pop(0)
        if len(_ysp_sign_times) >= 20:
            return list(hit[0]) if hit else []
        _ysp_sign_times.append(now)
    try:
        defn = row[4] if len(row) > 4 and row[4] else 'fhd'
        # 与 _ysp_sign_once 一致降级清晰度；部分卫视不提供 fhd，
        # 只试一次 fhd 会把实际可用的 hd/sd 误判为失效。
        data = {}
        defns = [defn] + [d for d in _YSP_DEFN_LADDER if d != defn]
        for _defn in defns:
            data = _ysp_play_url(row[2], row[3], _defn)
            if _ysp_pick_playurl(data):
                break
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
        return '' if not force else _ysp_resolve(cid, force=True)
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


# -*- coding: utf-8 -*-
# 安徽 / 江苏 / 上海地方台取流片段：点台现抓官方地址。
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


# ================= 安徽 =================
_anhui_CHANNELS = [
    ('anhui-ahwssx', '安徽卫视', '安徽', ('121120', 'ahwssx', '安徽卫视')),
    ('anhui-jjshtv', '安徽经济生活', '安徽', ('7363', 'jjshtv', '经济生活')),
    ('anhui-ystv', '安徽影视', '安徽', ('7364', 'ystv', '影视频道')),
    ('anhui-ggtv', '安徽公共', '安徽', ('327303', 'ggtv', '公共频道')),
    ('anhui-nykjtv', '安徽农业科教', '安徽', ('10270', 'nykjtv', '农业科教')),
    ('anhui-zytytv', '安徽综艺体育', '安徽', ('10266', 'zytytv', '综艺体育')),
    ('anhui-gjtv', '安徽国际', '安徽', ('10157', 'gjtv', '国际频道')),
]
_anhui_CONFIG_API = 'https://console.ahsx.ahtv.cn/api/appapi/api/config-other-encrypt'
_anhui_CATALOG_API = 'https://console.ahsx.ahtv.cn/api/appapi/api/content/list/15'
_anhui_CDN_BASE = 'https://web.ahsx.ahtv.cn/facadestatic/appapi/'
_anhui_TENANT_ID = '771d57f88da621c541053ca5be56cd7a'
_anhui_SEED = 'fa7ecd4f54066ee282b8a3413553c77f'
_anhui_APP_MEDIA_HOSTS = ('seclive.ahsx.ahtv.cn', 'live.ahcartv.dev.geek-zoo.cn',
                          'dlbimve.ahsx.ahtv.cn')
_anhui_MEDIA_HOSTS = ('live.ahsx.ahtv.cn', 'lives.ahsx.ahtv.cn',
                      'nrtapush.ahsx.ahtv.cn') + _anhui_APP_MEDIA_HOSTS
_anhui_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_anhui_LAST_REFERER = 'https://aqlx.ahsx.IIIl.cn'


def _anhui_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _anhui_aes_tables():
    # 生成 AES S 盒与逆 S 盒（GF(2^8) 求逆 + 仿射变换）
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xff) ^ (0x1b if p & 0x80 else 0)
        q ^= (q << 1) & 0xff
        q ^= (q << 2) & 0xff
        q ^= (q << 4) & 0xff
        q &= 0xff
        if q & 0x80:
            q ^= 0x09
        q &= 0xff
        x = q
        s = x
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xff
            s ^= x
        sbox[p] = (s ^ 0x63) & 0xff
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv


_anhui_SBOX, _anhui_INV_SBOX = _anhui_aes_tables()
_anhui_RCON = (1, 2, 4, 8, 16, 32, 64, 128, 27, 54)


def _anhui_gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1b if a & 0x80 else 0)) & 0xff
        b >>= 1
    return r


def _anhui_aes128_cbc_decrypt(data, key, iv):
    # 纯标准库 AES-128-CBC 解密（仅解密方向）
    w = list(key)
    for i in range(4, 44):
        t = w[(i - 1) * 4:i * 4]
        if i % 4 == 0:
            t = [_anhui_SBOX[t[1]] ^ _anhui_RCON[i // 4 - 1],
                 _anhui_SBOX[t[2]], _anhui_SBOX[t[3]], _anhui_SBOX[t[0]]]
        for j in range(4):
            w.append(w[(i - 4) * 4 + j] ^ t[j])
    out = bytearray()
    prev = list(iv)
    for off in range(0, len(data), 16):
        block = list(data[off:off + 16])
        if len(block) < 16:
            raise ValueError('bad block')
        s = [block[i] ^ w[160 + i] for i in range(16)]
        for rnd in range(9, 0, -1):
            s = [_anhui_INV_SBOX[x] for x in s]                     # InvSubBytes
            s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)]            # InvShiftRows
                 for i in range(16)]
            s = [s[i] ^ w[rnd * 16 + i] for i in range(16)]         # AddRoundKey
            t = [0] * 16                                            # InvMixColumns
            for c in range(4):
                a = s[c * 4:c * 4 + 4]
                t[c * 4 + 0] = (_anhui_gmul(a[0], 14) ^ _anhui_gmul(a[1], 11)
                                ^ _anhui_gmul(a[2], 13) ^ _anhui_gmul(a[3], 9))
                t[c * 4 + 1] = (_anhui_gmul(a[0], 9) ^ _anhui_gmul(a[1], 14)
                                ^ _anhui_gmul(a[2], 11) ^ _anhui_gmul(a[3], 13))
                t[c * 4 + 2] = (_anhui_gmul(a[0], 13) ^ _anhui_gmul(a[1], 9)
                                ^ _anhui_gmul(a[2], 14) ^ _anhui_gmul(a[3], 11))
                t[c * 4 + 3] = (_anhui_gmul(a[0], 11) ^ _anhui_gmul(a[1], 13)
                                ^ _anhui_gmul(a[2], 9) ^ _anhui_gmul(a[3], 14))
            s = t
        s = [_anhui_INV_SBOX[x] for x in s]
        s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
        s = [s[i] ^ w[i] for i in range(16)]
        out.extend(s[i] ^ prev[i] for i in range(16))
        prev = block
    pad = out[-1]
    if pad < 1 or pad > 16:
        raise ValueError('bad pad')
    return bytes(out[:-pad])


def _anhui_decrypt_value(value):
    key = _anhui_md5(_anhui_TENANT_ID)[8:24].encode('utf-8')
    iv = _anhui_md5(_anhui_SEED)[8:24].encode('utf-8')
    return _anhui_aes128_cbc_decrypt(base64.b64decode(value), key, iv).decode('utf-8')


def _anhui_cdn_url(url):
    u = urllib.parse.urlparse(url)
    qs = urllib.parse.parse_qsl(u.query)
    transient = ('t', 'sign-timestamp', 'sign-guid', 'sign-re')
    params = ''.join('%s=%s;' % (k, dict(qs)[k])
                     for k in sorted(set(k for k, _ in qs)) if k not in transient)
    path = u.path[len('/api/appapi/'):]
    return _anhui_CDN_BASE + path + '/' + _anhui_md5(params) + '.json'


_anhui_cdn_first = False


def _anhui_get(url):
    # 主接口失败试官方 CDN 备用（CDN 再失败重试一次），主接口被拒后
    # 记住 CDN 优先；identity 防 gzip 体截断
    global _anhui_cdn_first
    last = None
    cdn = _anhui_cdn_url(url)
    targets = (cdn, cdn, url) if _anhui_cdn_first else (url, cdn, cdn)
    for target in targets:
        try:
            req = urllib.request.Request(target, headers={
                'User-Agent': _anhui_UA, 'Accept': 'application/json',
                'Accept-Encoding': 'identity'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                text = resp.read(2 * 1024 * 1024).decode('utf-8', 'replace')
            if target == cdn:
                _anhui_cdn_first = True
            return text
        except Exception as e:
            last = e
    raise last


def _anhui_obj(value):
    if isinstance(value, dict):
        return value
    return json.loads(value)


def _anhui_resolve(local_id):
    try:
        row = None
        for c in _anhui_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        article_id, live_id0, raw_name = row[3]
        q = urllib.parse.urlencode({
            'client': 'android', 'tenantid': _anhui_TENANT_ID,
            'cms_app_id': '1', 'app_id': '1', 'api_version': '4.0.3'})
        # 配置接口与电视栏目并行拉取
        cat_q = q + '&no_content=1&page=1&perPage=50'
        _anhui_texts = {}
        def _anhui_fetch(key, url):
            try:
                _anhui_texts[key] = _anhui_get(url)
            except Exception as e:
                _anhui_texts[key] = e
        _anhui_threads = [
            threading.Thread(target=_anhui_fetch, args=('cfg', _anhui_CONFIG_API + '?' + q), daemon=True),
            threading.Thread(target=_anhui_fetch, args=('cat', _anhui_CATALOG_API + '?' + cat_q), daemon=True),
        ]
        for t in _anhui_threads:
            t.start()
        for t in _anhui_threads:
            t.join(17)
        if isinstance(_anhui_texts.get('cfg'), Exception):
            raise _anhui_texts['cfg']
        if isinstance(_anhui_texts.get('cat'), Exception):
            raise _anhui_texts['cat']
        # 1) 配置接口解出签名密钥与媒体 Referer
        payload = json.loads(_anhui_texts['cfg'])
        data = payload.get('data') if payload.get('state') is True else None
        if not isinstance(data, dict):
            return ('', {})
        encrypted = int(data.get('is_encrypt') or 0) == 1
        key_cfg = _anhui_obj(_anhui_decrypt_value(data['key']) if encrypted else data['key'])
        auth_key = (_anhui_decrypt_value(key_cfg['tx_auth_key'])
                    if encrypted else key_cfg['tx_auth_key'])
        if not isinstance(auth_key, str) or not (16 <= len(auth_key) <= 128):
            return ('', {})
        referer = key_cfg.get('referer') or ''
        if encrypted and referer and not referer.startswith('http'):
            try:
                referer = _anhui_decrypt_value(referer)
            except Exception:
                referer = ''
        if not (isinstance(referer, str) and referer.startswith('http')):
            referer = _anhui_LAST_REFERER
        # 2) 电视栏目组件读当前 liveDomain / liveId
        payload = json.loads(_anhui_texts['cat'])
        components = (payload.get('data') or {}).get('components') \
            if payload.get('state') is True else None
        if not isinstance(components, list):
            return ('', {})
        records = []
        for comp in components:
            if int(comp.get('widget') or 0) != 132:
                continue
            element = comp.get('element')
            if isinstance(element, list):
                records.extend(element)
        matches = [r for r in records if str(r.get('id')) == article_id]

        def rec_live_id(r):
            try:
                return str(_anhui_obj(_anhui_obj(r.get('AppCustomParams'))
                                       .get('movie')).get('liveId') or '')
            except Exception:
                return ''
        if not matches:
            matches = [r for r in records
                       if r.get('title') == raw_name and rec_live_id(r) == live_id0]
        if len(matches) != 1:
            return ('', {})
        meta = matches[0]
        if meta.get('title') != raw_name:
            return ('', {})
        if 'status' in meta and int(meta.get('status') or 0) != 30:
            return ('', {})
        if meta.get('PayType') not in (0, '0'):
            return ('', {})
        movie = _anhui_obj(_anhui_obj(meta.get('AppCustomParams')).get('movie'))
        live_id = str(movie.get('liveId') or '')
        live_domain = str(movie.get('liveDomain') or '')
        if str(movie.get('txFlag')) != '1' or not re.match(r'^[a-z\d_-]{1,96}$', live_id):
            return ('', {})
        host = urllib.parse.urlparse(live_domain).hostname or ''
        if host not in _anhui_MEDIA_HOSTS and not re.match(
                r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ahsx\.ahtv\.cn$', host):
            return ('', {})
        # 3) 腾讯云直播签名，有效期 2 小时
        tx_time = format(int(time.time()) + 2 * 3600, 'x')
        tx_secret = _anhui_md5(auth_key + live_id + tx_time)
        url = '%s/%s.m3u8?txSecret=%s&txTime=%s' % (
            live_domain, live_id, tx_secret, tx_time)
        if host in _anhui_APP_MEDIA_HOSTS or host.endswith('.ahsx.ahtv.cn'):
            headers = {'User-Agent': 'Lavf/58.12.100', 'Referer': referer}
        else:
            headers = {'User-Agent': _anhui_UA}
        return (url, headers)
    except Exception:
        return ('', {})


# ================= 江苏（荔枝网） =================
_jstv_CHANNELS = [
    ('jstv-1', '江苏卫视', '江苏', '江苏卫视'),
    ('jstv-2', '江苏卫视4K', '江苏', '江苏卫视4K'),
    ('jstv-3', '江苏城市', '江苏', '江苏城市'),
    ('jstv-4', '江苏综艺', '江苏', '江苏综艺'),
    ('jstv-5', '江苏影视', '江苏', '江苏影视'),
    ('jstv-6', '江苏新闻', '江苏', '江苏新闻'),
    ('jstv-7', '江苏教育', '江苏', '江苏教育'),
    ('jstv-8', '江苏体育休闲', '江苏', '江苏体育休闲'),
    ('jstv-9', '优漫卡通', '江苏', '优漫卡通'),
    ('jstv-10', '江苏国际', '江苏', '江苏国际'),
]
_jstv_NAME_MAP = {
    '江苏卫视': '江苏卫视', '江苏卫视4K超高清': '江苏卫视4K',
    '江苏城市': '江苏城市', '江苏综艺': '江苏综艺', '江苏影视': '江苏影视',
    '江苏新闻': '江苏新闻', '江苏教育': '江苏教育',
    '体育休闲': '江苏体育休闲', '优漫卡通': '优漫卡通', '江苏国际': '江苏国际',
}
_jstv_AUTH_URL = 'https://api-auth-lizhi.jstv.com/JwtAuth/GetWebToken'
_jstv_LIST_URL = 'https://publish-lizhi.jstv.com/nav/8385'
_jstv_APP_ID = '3b93c452b851431c8b3a076789ab1e14'
_jstv_APP_KEY = '9dd4b0400f6e4d558f2b3497d734c2b4'
_jstv_STREAM_KEY = 'enxG6z6eEWFWKHeTFNQ8'
_jstv_STREAM_HOST = 'litchi-play-encrypted-site.jstv.com'
_jstv_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _jstv_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _jstv_encode_ts(seconds):
    b = [seconds & 255, (seconds >> 8) & 255,
         (seconds >> 16) & 255, (seconds >> 24) & 255]
    b = [((x & 0xf0) ^ 0xf0) | (((x & 0x0f) + 1) & 0x0f) for x in b]
    v = b[3] | (b[2] << 8) | (b[1] << 16) | (b[0] << 24)
    return v - 0x100000000 if v >= 0x80000000 else v


def _jstv_resolve(local_id):
    try:
        name = None
        for c in _jstv_CHANNELS:
            if c[0] == local_id:
                name = c[3]
                break
        if not name:
            return ('', {})
        seconds = int(time.time())
        uuid = ''.join(random.choice('0123456789abcdef') for _ in range(32))
        body = {'platform': 41, 'uuid': uuid, 'appId': _jstv_APP_ID}
        flat = ''.join(k + str(body[k]) for k in sorted(body))
        path = '/JwtAuth/GetWebToken?AppID=' + _jstv_APP_ID
        sign = _jstv_md5(_jstv_APP_KEY + path + flat + str(seconds))
        auth_url = '%s?AppID=%s&TT=%s&Sign=%s' % (
            _jstv_AUTH_URL, _jstv_APP_ID, _jstv_encode_ts(seconds), sign)
        req = urllib.request.Request(
            auth_url, data=json.dumps(body).encode('utf-8'), method='POST',
            headers={'User-Agent': _jstv_UA, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
        token = str((payload.get('data') or {}).get('accessToken') or '')
        if not token:
            return ('', {})
        req = urllib.request.Request(_jstv_LIST_URL, headers={
            'User-Agent': _jstv_UA, 'Accept': 'application/json',
            'Authorization': 'Bearer ' + token})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
        articles = (payload.get('data') or {}).get('articles') or []
        raw_url = ''
        for a in articles:
            raw_name = str(a.get('title')
                           or (a.get('extraJson') or {}).get('name') or '').strip()
            if _jstv_NAME_MAP.get(raw_name) == name:
                raw_url = str((a.get('extraJson') or {}).get('url') or '').strip()
                break
        u = urllib.parse.urlparse(raw_url)
        if u.scheme != 'https' or not (u.hostname == 'jstv.com'
                                       or (u.hostname or '').endswith('.jstv.com')) \
                or not u.path.lower().endswith('.m3u8'):
            return ('', {})
        stream = u.path.rsplit('/', 1)[-1][:-5]
        tx_time = format(int(time.time()) + 180, 'x')
        tx_secret = _jstv_md5(_jstv_STREAM_KEY + stream + tx_time)
        url = urllib.parse.urlunparse((
            'https', _jstv_STREAM_HOST, u.path, '',
            'txSecret=%s&txTime=%s' % (tx_secret, tx_time), ''))
        return (url, {'User-Agent': _jstv_UA,
                      'Origin': 'https://live.jstv.com',
                      'Referer': 'https://live.jstv.com/'})
    except Exception:
        return ('', {})


# ================= 南京 =================
_njtv_CHANNELS = [
    ('njtv-1', '南京新闻综合', '江苏',
     (0, 'https://nklive.nbs.cn/hls/d511bc9d-a694-4453-b3a2-4fc842cc97a1/index.m3u8')),
    ('njtv-2', '南京教育科技', '江苏',
     (1, 'https://nklive.nbs.cn/hls/75b3c462-b831-4de7-a34b-5d3221db2069/index.m3u8')),
    ('njtv-3', '南京十八·生活', '江苏',
     (2, 'https://nklive.nbs.cn/hls/1173a815-bfdb-4c3c-9f73-89ec37ae7716/index.m3u8')),
    ('njtv-4', '南京文旅纪录', '江苏',
     (3, 'https://nklive.nbs.cn/hls/9b2005c4-046c-422f-ba45-e6adc4f4de07/index.m3u8')),
]
_njtv_SCRIPT_URL = 'https://www.nbs.cn/js/tv.js?v=18'
_njtv_HOSTS = ('nklive.nbs.cn', 'nklive1.nbs.cn', 'nklive2.nbs.cn', 'yunlive.nbs.cn')
_njtv_UA = ('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')


def _njtv_resolve(local_id):
    row = None
    for c in _njtv_CHANNELS:
        if c[0] == local_id:
            row = c
            break
    if not row:
        return ('', {})
    idx, fallback = row[3]
    headers = {'User-Agent': _njtv_UA, 'Referer': 'https://www.nbs.cn/'}
    try:
        req = urllib.request.Request(_njtv_SCRIPT_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            script = resp.read(2 * 1024 * 1024).decode('utf-8', 'replace')
        urls = []
        for m in re.finditer(r"(?:https?:)?//[^'\"\s]+\.m3u8", script, re.I):
            raw = m.group(0).strip()
            if raw.startswith('//'):
                raw = 'https:' + raw
            raw = re.sub(r'^http:', 'https:', raw, flags=re.I)
            host = urllib.parse.urlparse(raw).hostname
            if host in _njtv_HOSTS and raw not in urls:
                urls.append(raw)
        if len(urls) == len(_njtv_CHANNELS):
            return (urls[idx], headers)
    except Exception:
        pass
    return (fallback, headers)


# ================= 南通 =================
_nantong_CHANNELS = [
    ('nantong-1', '南通新闻综合', '江苏',
     ('ff8081818bcbe7c2018bcc9bf4f20015', '4f1')),
    ('nantong-2', '南通社教', '江苏',
     ('ff8081818bcbe7c2018bcc9cb7390018', '4f3')),
    ('nantong-3', '南通公共', '江苏',
     ('ff8081818bcbe7c2018bcc9d12f0001b', '4f5')),
]
_nantong_PAGE = 'https://www.ntjoy.com/ntw/broadcastTvs.html?menuCode=ntw005'
_nantong_API = 'https://web.ntjoy.com/website/external/externalService'
_nantong_APP_API = 'https://web.ntjoy.com/nmg/external/externalService'
_nantong_PUBLIC_KEY = 'ae14eda544a85465bcf0ab8800efdc6e'


def _nantong_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _nantong_request(url, service, params):
    values = {'service': service,
              'params': json.dumps(params, ensure_ascii=False, separators=(',', ':')),
              'apiVersion': '1.0', 'terminalType': 'website'}
    valid = '&'.join(
        '%s=%s' % (k.lower(), re.sub(r'[^a-z0-9A-Z\u4e00-\u9fa5]', '', str(values[k])))
        for k in sorted(values))
    now_ms = int(time.time() * 1000)
    pathname = urllib.parse.urlparse(url).path
    digest = _nantong_md5(
        'service=%s&securitykey=%s&butelTst=%s&param=%s' % (
            pathname, _nantong_md5(_nantong_PUBLIC_KEY), now_ms,
            _nantong_md5(urllib.parse.quote(valid, safe="-_.!~*'()"))))
    form = dict(values)
    form.update({'butelAppkey': 'website', 'butelTst': str(now_ms),
                 'butelSign': digest})
    req = urllib.request.Request(
        url, data=urllib.parse.urlencode(form).encode('utf-8'), method='POST',
        headers={'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                 'Referer': _nantong_PAGE,
                 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                               'AppleWebKit/537.36 (KHTML, like Gecko) '
                               'Chrome/124.0.0.0 Safari/537.36'})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
    if data.get('state') != 1000:
        raise ValueError('bad state')
    return data


def _nantong_time(raw):
    m = re.match(r'^(\d{4})-?(\d{2})-?(\d{2})[ T]?(\d{2}):?(\d{2}):?(\d{2})$',
                 str(raw or ''))
    if not m:
        return 0
    t = tuple(int(x) for x in m.groups()) + (0, 0, 0)
    return calendar.timegm(t) - 8 * 3600


def _nantong_resolve(local_id):
    try:
        row = None
        for c in _nantong_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        upstream_id, stream = row[3]
        _nantong_out = {}
        def _nantong_fetch(key, url, service, params):
            try:
                _nantong_out[key] = _nantong_request(url, service, params)
            except Exception as e:
                _nantong_out[key] = e
        _nantong_threads = [
            threading.Thread(target=_nantong_fetch, daemon=True,
                             args=('p', _nantong_API, 'getBroadcastList',
                                   {'id': upstream_id})),
            threading.Thread(target=_nantong_fetch, daemon=True,
                             args=('g', _nantong_APP_API, 'getGasketList',
                                   {'channelId': upstream_id})),
        ]
        for t in _nantong_threads:
            t.start()
        for t in _nantong_threads:
            t.join(9)
        if isinstance(_nantong_out.get('p'), Exception):
            raise _nantong_out['p']
        if isinstance(_nantong_out.get('g'), Exception):
            raise _nantong_out['g']
        programs = _nantong_out['p']
        gasket = _nantong_out['g']
        if (gasket.get('data') or {}).get('rows'):
            return ('', {})          # 官网配置了播出垫片，不提供裸直播
        now = _nantong_time(programs.get('currTime'))
        if not now or abs(now - time.time()) > 120:
            return ('', {})
        rows = [r for r in (programs.get('data') or [])
                if int(r.get('status') or 0) == 2
                and _nantong_time(r.get('startTime')) <= now
                < _nantong_time(r.get('endTime'))]
        if len(rows) != 1:
            return ('', {})
        r = rows[0]
        # 上游现行响应无 programStatus 字段，等价字段为 broadcastFlag
        if int(r.get('isRecord') or 0) != 1 \
                or (int(r.get('programStatus') or 0) != 2
                    and int(r.get('broadcastFlag') or 0) != 2) \
                or str(r.get('programName') or '').strip() in ('电视剧', '动画城堡'):
            return ('', {})          # 当前节目未开放网络直播
        for cand in str(r.get('playUrl') or '').split(','):
            cand = cand.strip()
            u = urllib.parse.urlparse(cand)
            if u.scheme == 'https' and u.hostname == 'nt-hls.ntjoy.com' \
                    and u.path == '/live/%s.m3u8' % stream:
                return (cand, {})
        return ('', {})
    except Exception:
        return ('', {})


# ================= 无锡 =================
_wuxi_CHANNELS = [
    ('wuxi-news', '无锡新闻综合', '江苏', (4, 'wxtv1')),
    ('wuxi-ent', '无锡娱乐', '江苏', (8, 'wxtv2')),
    ('wuxi-city', '无锡都市资讯', '江苏', (9, 'wxtv3')),
    ('wuxi-life', '无锡生活', '江苏', (10, 'wxtv4')),
    ('wuxi-economy', '无锡经济', '江苏', (11, 'wxtv5')),
]
_wuxi_SHARE_PAGE = 'https://bb-share.wifiwx.com/wxbb/share/live/?channel_id=4'
_wuxi_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _wuxi_resolve(local_id):
    try:
        row = None
        for c in _wuxi_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        chan_id, stream = row[3]
        req = urllib.request.Request(_wuxi_SHARE_PAGE, headers={
            'User-Agent': _wuxi_UA, 'Accept': 'text/html,application/xhtml+xml'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read(1024 * 1024).decode('utf-8', 'replace')
        m = re.search(r"window\[\s*['\"]LIVE_CHANNELS['\"]\s*\]\s*=", html)
        if not m:
            return ('', {})
        end = html.find('</script>', m.end())
        if end < 0:
            return ('', {})
        rows = json.loads(html[m.end():end].strip().rstrip(';'))
        for item in rows:
            if int(item.get('id') or 0) == chan_id and item.get('m3u8'):
                url = urllib.parse.urljoin('https://bb-share.wifiwx.com/',
                                           str(item['m3u8']))
                u = urllib.parse.urlparse(url)
                if u.hostname != 'bb-live.wifiwx.com' \
                        or u.path != '/%s/playlist.m3u8' % stream \
                        or not re.match(r'^\d{10}-\d+-\d+-[0-9a-f]{32}$',
                                        urllib.parse.parse_qs(u.query)
                                        .get('auth_key', [''])[0]):
                    return ('', {})
                url = urllib.parse.urlunparse(('https',) + u[1:])
                return (url, {'User-Agent': _wuxi_UA})
        return ('', {})
    except Exception:
        return ('', {})


# ================= 扬州（静态直连） =================
_yangzhou_CHANNELS = [
    ('yangzhou-235', '扬州新闻', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8bb.m3u8'),
    ('yangzhou-291', '扬州民生', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8bd.m3u8'),
    ('yangzhou-290', '江都频道', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8c1.m3u8'),
    ('yangzhou-292', '邗江频道', '江苏', 'https://yztv-wshls.yzbtv.cn/live/8c3.m3u8'),
]


def _yangzhou_resolve(local_id):
    for c in _yangzhou_CHANNELS:
        if c[0] == local_id:
            return (c[3], {})
    return ('', {})


# ================= 盐城 =================
_yancheng_CHANNELS = [
    ('yancheng-1', '盐城电视一套', '江苏',
     ('593799805264744448', '593798174489993216', 'sd/sd')),
    ('yancheng-2', '盐城电视二套', '江苏',
     ('593800300318445568', '593799344231047168', 'hd/sd')),
]
_yancheng_API = 'https://frontendyc.0515yc.cn/cloudlive-manage-mapi/api/topic/'
_yancheng_APP_KEY = 'f3dc7c3fd7023212d427a2dab65b6931'
_yancheng_HEADERS = {'Referer': 'https://www.0515yc.cn/',
                     'Origin': 'https://www.0515yc.cn',
                     'User-Agent': 'Mozilla/5.0'}


def _yancheng_resolve(local_id):
    try:
        row = None
        for c in _yancheng_CHANNELS:
            if c[0] == local_id:
                row = c
                break
        if not row:
            return ('', {})
        topic_id, stream_id, path = row[3]
        now = time.time()
        date = time.strftime('%Y-%m-%d', time.gmtime(now + 8 * 3600))
        qs = urllib.parse.urlencode({'app_secret': _yancheng_APP_KEY,
                                     'topic_id': topic_id, 'date': date})
        req = urllib.request.Request(_yancheng_API + 'program/list?' + qs,
                                     headers=_yancheng_HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read(512 * 1024).decode('utf-8', 'replace'))
        if data.get('error_code') != 200 or not isinstance(data.get('result'), list):
            return ('', {})
        current = [r for r in data['result']
                   if r.get('date') == date
                   and str(r.get('stream_id')) == stream_id
                   and int(r.get('time_status') or 0) == 1
                   and int(r.get('playing') or 0) == 1
                   and int(r.get('star_time_timestamp') or 0) <= now
                   < int(r.get('end_time_timestamp') or 0)]
        if len(current) != 1 or int(current[0].get('can_play') or 0) != 1:
            return ('', {})
        url = str(current[0].get('m3u8') or '')
        u = urllib.parse.urlparse(url)
        if u.scheme != 'https' or u.hostname != 'live1yc.0515yc.cn' \
                or u.path != '/%s/live.m3u8' % path:
            return ('', {})
        return (url, dict(_yancheng_HEADERS))
    except Exception:
        return ('', {})


# ================= 上海松江 =================
_songjiang_CHANNELS = [
    ('songjiang-slow-live', '松江融媒慢直播', '上海', '1964'),
]
_songjiang_SCENE_URL = 'https://media.sjmedia.net/json/live/1964/scene.json'
_songjiang_SITE_ID = '570a50fba2c146ca9efa552ed8300ec4'
_songjiang_UA = ('Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 '
                 '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')
_songjiang_HEADERS = {
    'Referer': 'https://media.sjmedia.net/statics/xhmm-live-h5/index.html'
               '#/?liveId=1964&siteId=' + _songjiang_SITE_ID,
    'User-Agent': _songjiang_UA,
}


def _songjiang_resolve(local_id):
    try:
        if local_id != 'songjiang-slow-live':
            return ('', {})
        req = urllib.request.Request(_songjiang_SCENE_URL, headers=dict(
            _songjiang_HEADERS, Accept='application/json'))
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
        for item in payload.get('data') or []:
            resource = item.get('resource') or {}
            if str(item.get('liveId')) != '1964' \
                    or str(item.get('title') or '').strip() != '松江慢直播' \
                    or int(item.get('displayState') or 0) != 1 \
                    or int(item.get('streamType') or 0) != 3 \
                    or str(resource.get('liveId')) != '1964' \
                    or str(resource.get('siteId') or '') != _songjiang_SITE_ID \
                    or int(resource.get('type') or 0) != 3 \
                    or int(resource.get('useState') or 0) != 1:
                continue
            url = str(resource.get('hlsUrl') or '')
            u = urllib.parse.urlparse(url)
            auth = re.match(r'^(\d{10})-[a-f0-9]{32}-0-[a-f0-9]{32}$',
                            urllib.parse.parse_qs(u.query).get('auth_key', [''])[0],
                            re.I)
            if u.scheme == 'https' \
                    and u.hostname == 'xhmm-new-live.media.xinhuamm.net' \
                    and re.match(r'^/liveExtendRecord/%s_[a-f0-9]{32}\.m3u8$'
                                 % _songjiang_SITE_ID, u.path, re.I) \
                    and auth and int(auth.group(1)) > time.time() + 60:
                return (url, dict(_songjiang_HEADERS))
        return ('', {})
    except Exception:
        return ('', {})


# ================= 上海（看看新闻） =================
_kankanews_CHANNELS = [
    ('kankanews-1', '东方卫视', '上海', '1'),
    ('kankanews-2', '上海新闻综合', '上海', '2'),
    ('kankanews-11', '魔都眼', '上海', '11'),
    ('kankanews-5', '第一财经', '上海', '5'),
    ('kankanews-12', '新纪实', '上海', '12'),
    ('kankanews-10', '五星体育', '上海', '10'),
    ('kankanews-4', '上海都市', '上海', '4'),
    ('kankanews-9', '哈哈炫动', '上海', '9'),
]
_kankanews_DETAIL_URL = 'https://kapi.kankanews.com/content/pc/tv/channel/detail'
_kankanews_PROGRAMS_URL = 'https://kapi.kankanews.com/content/pc/tv/programs'
_kankanews_PROGRAM_DETAIL_URL = 'https://kapi.kankanews.com/content/pc/tv/program/detail'
_kankanews_SALT = '28c8edde3d61a0411511d3b1866f0636'
_kankanews_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                 '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_kankanews_HEADERS = {'User-Agent': _kankanews_UA,
                      'Origin': 'https://live.kankanews.com',
                      'Referer': 'https://live.kankanews.com/huikan'}
_kankanews_PUBLIC_KEY = (
    '-----BEGIN PUBLIC KEY-----\n'
    'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDP5hzPUW5RFeE2xBT1ERB3hHZI\n'
    'Votn/qatWhgc1eZof09qKjElFN6Nma461ZAwGpX4aezKP8Adh4WJj4u2O54xCXDt\n'
    'wzKRqZO2oNZkuNmF2Va8kLgiEQAAcxYc8JgTN+uQQNpsep4n/o1sArTJooZIF17E\n'
    'tSqSgXDcJ7yDj5rc7wIDAQAB\n'
    '-----END PUBLIC KEY-----')


def _kankanews_md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _kankanews_request(url, params):
    common = {
        'platform': 'pc', 'version': '2.48.0',
        'nonce': ''.join(random.choice('0123456789abcdefghijklmnopqrstuvwxyz')
                         for _ in range(8)),
        'timestamp': int(time.time()), 'Api-Version': 'v1',
    }
    all_params = dict(params)
    all_params.update(common)
    canonical = ''.join('%s=%s&' % (k, all_params[k]) for k in sorted(all_params)
                        if all_params[k] is not None) + _kankanews_SALT
    headers = dict(common)
    headers.update({
        'sign': _kankanews_md5(_kankanews_md5(canonical)),
        'm-uuid': ''.join(random.choice(
            'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_')
            for _ in range(21)),
        'Accept': 'application/json',
    })
    headers.update(_kankanews_HEADERS)
    headers = {k: str(v) for k, v in headers.items()}
    target = url + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(target, headers=headers)
    with urllib.request.urlopen(req, timeout=8) as resp:
        payload = json.loads(resp.read(2 * 1024 * 1024).decode('utf-8', 'replace'))
    if str(payload.get('code')) != '1000':
        raise ValueError('bad code')
    return payload.get('result') or {}


def _kankanews_rsa_params():
    # 解析 SubjectPublicKeyInfo DER，取出模数与指数
    der = base64.b64decode(''.join(_kankanews_PUBLIC_KEY.splitlines()[1:-1]))

    def read_len(buf, i):
        n = buf[i]
        i += 1
        if n & 0x80:
            cnt = n & 0x7f
            n = int.from_bytes(buf[i:i + cnt], 'big')
            i += cnt
        return n, i

    def read_tlv(buf, i):
        tag = buf[i]
        length, j = read_len(buf, i + 1)
        return tag, buf[j:j + length], j + length

    _, outer, _ = read_tlv(der, 0)
    _, _, pos = read_tlv(outer, 0)              # 算法标识
    _, bitstr, _ = read_tlv(outer, pos)         # 公钥位串
    _, seq, _ = read_tlv(bitstr[1:], 0)
    _, n_bytes, pos = read_tlv(seq, 0)
    _, e_bytes, _ = read_tlv(seq, pos)
    return int.from_bytes(n_bytes, 'big'), int.from_bytes(e_bytes, 'big')


def _kankanews_decrypt_address(value):
    # 接口返回私钥分块处理后的 PKCS#1 v1.5 数据，用公钥运算还原
    encrypted = base64.b64decode(str(value or '').strip())
    n, e = _kankanews_rsa_params()
    block_size = (n.bit_length() + 7) // 8
    if not encrypted or len(encrypted) % block_size:
        raise ValueError('bad cipher')
    out = bytearray()
    for off in range(0, len(encrypted), block_size):
        m = pow(int.from_bytes(encrypted[off:off + block_size], 'big'), e, n)
        block = m.to_bytes(block_size, 'big')
        if len(block) < 12 or block[0] != 0 or block[1] != 1:
            raise ValueError('bad block head')
        sep = 2
        while sep < len(block) and block[sep] == 0xff:
            sep += 1
        if sep < 10 or sep >= len(block) or block[sep] != 0:
            raise ValueError('bad padding')
        out.extend(block[sep + 1:])
    return out.decode('utf-8')


def _kankanews_resolve(local_id):
    try:
        chan_id = None
        for c in _kankanews_CHANNELS:
            if c[0] == local_id:
                chan_id = c[3]
                break
        if not chan_id:
            return ('', {})
        result = _kankanews_request(_kankanews_DETAIL_URL, {'channel_id': chan_id})
        address = result.get('live_address')
        if int(result.get('is_exist_program') or 0) == 1:
            now = time.time()
            date = time.strftime('%Y-%m-%d', time.gmtime(now + 8 * 3600))
            schedule = _kankanews_request(_kankanews_PROGRAMS_URL,
                                          {'channel_id': chan_id, 'date': date})
            program = None
            for r in schedule.get('programs') or []:
                if r.get('id') and int(r.get('start_time') or 0) <= now \
                        < int(r.get('end_time') or 0):
                    program = r
                    break
            if not program or int(program.get('is_shield') or 0) == 1:
                return ('', {})
            detail = _kankanews_request(_kankanews_PROGRAM_DETAIL_URL,
                                        {'channel_program_id': str(program['id'])})
            if int(detail.get('is_shield') or 0) == 1 \
                    or str(detail.get('channel_id')) != chan_id \
                    or str((detail.get('channel_info') or {}).get('id')) != chan_id:
                return ('', {})
            address = (detail.get('channel_info') or {}).get('live_address')
        if not str(address or '').strip():
            return ('', {})
        url = _kankanews_decrypt_address(address)
        u = urllib.parse.urlparse(url)
        if u.scheme != 'https' or not (u.hostname == 'kksmg.com'
                                       or (u.hostname or '').endswith('.kksmg.com')) \
                or not u.path.lower().endswith('.m3u8') or not u.query:
            return ('', {})
        # token 绑定取址时的出口 IP 与 UA，播放头必须原样带上
        return (url, dict(_kankanews_HEADERS))
    except Exception:
        return ('', {})


# 福建地区官方直播取流片段：省级/地市、专业频道与各市台，点台时现取官方地址。
import hashlib as _b2_hashlib
import hmac as _b2_hmac
import json as _b2_json
import re as _b2_re
import time as _b2_time
import urllib.error as _b2_uerr
import urllib.parse as _b2_uparse
import urllib.request as _b2_ureq
import uuid as _b2_uuid

_b2_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


class _b2_NoRedirect(_b2_ureq.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_b2_opener_follow = _b2_ureq.build_opener()
_b2_opener_manual = _b2_ureq.build_opener(_b2_NoRedirect)


def _b2_http(url, headers=None, data=None, timeout=8, follow=True):
    """返回 (status, text)；网络异常向上抛，由各 resolve 兜底。"""
    req = _b2_ureq.Request(url, data=data, headers=headers or {},
                           method='POST' if data is not None else 'GET')
    opener = _b2_opener_follow if follow else _b2_opener_manual
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(1024 * 1024).decode('utf-8', 'replace')
    except _b2_uerr.HTTPError as e:
        try:
            body = e.read(512 * 1024).decode('utf-8', 'replace')
        except Exception:
            body = ''
        return e.code, body


def _b2_param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None


# ================= 福建省级 / 地市 / 厦门 / 福州 =================
# param 形态：
#   ('province', channel_id, raw_name, path)  官网签名接口现签
#   ('xiamen',   channel_id, raw_names, path) 官网频道接口现签
#   ('fuzhou',   url)                         官网固定 HLS
#   ('city',     channel_id, raw_name)        地市频道表里取 hls
_fjtv_CHANNELS = [
    ('province-665248990102917120', '福建综合', '福建', ('province', '665248990102917120', '综合频道', 'zhpd/hd')),
    ('province-665248966136664064', '东南卫视', '福建', ('province', '665248966136664064', '东南卫视', 'dnpd/hd')),
    ('province-665248914378952704', '福建新闻', '福建', ('province', '665248914378952704', '新闻频道', 'xwpd/hd')),
    ('province-665248752898248704', '福建文旅体育', '福建', ('province', '665248752898248704', '文旅·体育频道', 'dspd/hd')),
    ('province-665248553475870720', '福建少儿', '福建', ('province', '665248553475870720', '少儿频道', 'child/hd')),
    ('province-665248523855695872', '海峡卫视', '福建', ('province', '665248523855695872', '海峡卫视', 'haixiapd/hd')),
    ('xiamen-16', '厦视一套', '福建', ('xiamen', '16', ('厦视一套',), 'xmtjs1')),
    ('xiamen-17', '厦视二套', '福建', ('xiamen', '17', ('厦视二套',), 'xmtjs2')),
    ('xiamen-18', '厦视三套', '福建', ('xiamen', '18', ('直播通道3', '厦视三套'), 'xmtjs3')),
    ('fuzhou-1', '福州综合', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-1/index.m3u8')),
    ('fuzhou-3', '福州生活', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-3/index.m3u8')),
    ('fuzhou-4', '福州少儿', '福建', ('fuzhou', 'https://live.zohi.tv/video/s10001-fztv-4/index.m3u8')),
    ('city-727214415649083392', '漳州新闻综合', '福建', ('city', '727214415649083392', '漳州新闻综合频道')),
    ('city-727216678547394560', '三明综合', '福建', ('city', '727216678547394560', '三明综合频道')),
    ('city-727572738755977216', '泉州新闻综合', '福建', ('city', '727572738755977216', '泉州新闻综合频道')),
    ('city-727216450918322176', '南平综合', '福建', ('city', '727216450918322176', '南平综合频道')),
    ('city-727212352215093248', '龙岩综合', '福建', ('city', '727212352215093248', '龙岩综合频道')),
    ('city-727213694589505536', '莆田新闻综合', '福建', ('city', '727213694589505536', '莆田新闻综合频道')),
    ('city-727574414028103680', '平潭综合', '福建', ('city', '727574414028103680', '平潭综合频道')),
    ('city-727213159174017024', '宁德新闻综合', '福建', ('city', '727213159174017024', '宁德新闻综合频道')),
]

# 官网网页脚本下发给每个浏览器的签名参数（公开参数，非用户凭据）
_fjtv_API_KEY = '877a9ba7a98f75b90a9d49f53f15a858'
_fjtv_API_SECRET = '68a04b8177bdc9e5e16a89e6777a7b66'
_fjtv_cache = {}


def _fjtv_province(param):
    _kind, cid, raw_name, path = param
    hit = _fjtv_cache.get(cid)
    if hit and hit[1] > _b2_time.time() + 60:
        return hit[0]
    ts = str(int(_b2_time.time()))
    sig = _b2_hashlib.md5(
        '&'.join([_fjtv_API_KEY, _fjtv_API_SECRET, '1.0.0', ts]).encode()).hexdigest()
    url = 'https://live.fjtv.net/m2o/channel/channel_info.php?channel_id=' + cid
    status, text = _b2_http(url, headers={
        'User-Agent': 'node', 'X-API-TIMESTAMP': ts, 'X-API-KEY': _fjtv_API_KEY,
        'X-AUTH-TYPE': 'md5', 'X-API-VERSION': '1.0.0', 'X-API-SIGNATURE': sig,
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    row = payload[0] if isinstance(payload, list) and payload else None
    if not row or str(row.get('id')) != cid or str(row.get('name') or '').strip() != raw_name:
        return ''
    streams = row.get('channel_stream') or []
    cands = [s.get('m3u8') or s.get('url') for s in streams
             if isinstance(s, dict) and s.get('is_main') == 1]
    cands += [s.get('m3u8') or s.get('url') for s in streams if isinstance(s, dict)]
    cands.append(row.get('m3u8'))
    for raw in cands:
        if not raw:
            continue
        u = _b2_uparse.urlparse(str(raw).strip())
        if u.scheme != 'https' or u.hostname not in ('live1-fuyun.fjtv.net', 'live2-fuyun.fjtv.net'):
            continue
        if u.path != '/' + path + '/live.m3u8':
            continue
        token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
        m = _b2_re.match(r'^[0-9a-f]{8}([0-9]{10})$', token, _b2_re.I)
        if not m or int(m.group(1)) <= _b2_time.time() + 60:
            continue
        _fjtv_cache[cid] = (str(raw).strip(), int(m.group(1)))
        return str(raw).strip()
    return ''


def _fjtv_xiamen(param):
    _kind, cid, raw_names, path = param
    hit = _fjtv_cache.get('xm' + cid)
    if hit and hit[1] > _b2_time.time() + 60:
        return hit[0]
    url = 'https://mapi1.kxm.xmtv.cn/api/v1/channel.php?channel_id=' + cid
    status, text = _b2_http(url, headers={
        'User-Agent': _b2_UA, 'Referer': 'https://www.xmtv.cn/',
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    row = payload[0] if isinstance(payload, list) and payload else None
    if not row or str(row.get('id')) != cid or str(row.get('name') or '').strip() not in raw_names:
        return ''
    streams = row.get('channel_stream') or []
    cands = [s.get('m3u8') or s.get('url') for s in streams
             if isinstance(s, dict) and s.get('is_main') == 1]
    cands += [s.get('m3u8') or s.get('url') for s in streams if isinstance(s, dict)]
    cands.append(row.get('m3u8'))
    for raw in cands:
        if not raw:
            continue
        u = _b2_uparse.urlparse(str(raw).strip())
        if u.scheme != 'https' or not _b2_re.match(r'^live\d+\.kxm\.xmtv\.cn$', u.hostname or ''):
            continue
        if not u.path.startswith('/' + path + '/') or not _b2_re.search(r'/(live|playlist)\.m3u8$', u.path):
            continue
        token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
        m = _b2_re.match(r'^[0-9a-f]+([0-9]{10})$', token, _b2_re.I)
        if not m:
            continue
        _fjtv_cache['xm' + cid] = (str(raw).strip(), int(m.group(1)))
        return str(raw).strip()
    return ''


def _fjtv_city(param):
    _kind, cid, raw_name = param
    url = ('https://mapi-plus.fjtv.net/api/open/haibo8/tv_channel_list.php'
           '?sort_id=665226484646215680')
    status, text = _b2_http(url, headers={
        'User-Agent': _b2_UA, 'Referer': 'https://www.fjtv.net/',
        'Accept': 'application/json, text/plain, */*'})
    if status != 200:
        return ''
    payload = _b2_json.loads(text)
    if not isinstance(payload, list):
        return ''
    for row in payload:
        if not isinstance(row, dict):
            continue
        if str(row.get('id') or '').strip() != cid:
            continue
        if str(row.get('sort_id') or '') != '665226484646215680':
            continue
        if str(row.get('title') or '').strip() != raw_name:
            continue
        for camera in row.get('topic_camera') or []:
            for stream in (camera.get('streams') or []) if isinstance(camera, dict) else []:
                raw = str((stream or {}).get('hls') or '').strip()
                u = _b2_uparse.urlparse(raw)
                if (u.scheme == 'https' and u.hostname
                        and (u.hostname == 'fjtv.net' or u.hostname.endswith('.fjtv.net'))
                        and u.path.lower().endswith('.m3u8')):
                    return raw
        return ''
    return ''


def _fjtv_resolve(local_id):
    try:
        param = _b2_param(_fjtv_CHANNELS, local_id)
        if not param:
            return ('', {})
        kind = param[0]
        if kind == 'fuzhou':
            return (param[1], {'User-Agent': _b2_UA, 'Referer': 'https://www.zohi.tv/'})
        if kind == 'province':
            url = _fjtv_province(param)
            return (url, {}) if url else ('', {})
        if kind == 'xiamen':
            url = _fjtv_xiamen(param)
            if url:
                return (url, {'User-Agent': _b2_UA, 'Referer': 'https://www.xmtv.cn/'})
            return ('', {})
        if kind == 'city':
            url = _fjtv_city(param)
            return (url, {}) if url else ('', {})
        return ('', {})
    except Exception:
        return ('', {})


# ================= 百视通（福建版目录） =================
# 匿名设备报备拿 clientID（按出口地区下发目录），再取当前播放地址；
# 只收官方明确免费/live 的。param = 平台频道 id。
_bestvfj_CHANNELS = [
    ('165', 'CCTV1', '福建', '165'),
    ('166', 'CCTV2', '福建', '166'),
    ('167', 'CCTV4', '福建', '167'),
    ('168', 'CCTV7', '福建', '168'),
    ('169', 'CCTV9', '福建', '169'),
    ('170', 'CCTV10', '福建', '170'),
    ('171', 'CCTV11', '福建', '171'),
    ('172', 'CCTV12', '福建', '172'),
    ('173', 'CCTV新闻', '福建', '173'),
    ('174', 'CCTV少儿', '福建', '174'),
    ('175', 'CCTV音乐', '福建', '175'),
    ('176', 'CCTV17', '福建', '176'),
    ('220', '都市剧场', '福建', '220'),
    ('219', '多彩文体4K', '福建', '219'),
    ('222', '动漫秀场', '福建', '222'),
    ('223', '嘉佳卡通', '福建', '223'),
    ('225', '乐游', '福建', '225'),
    ('226', '法治天地', '福建', '226'),
    ('227', '东方财经', '福建', '227'),
    ('229', '快乐垂钓', '福建', '229'),
    ('230', '生活时尚', '福建', '230'),
    ('154', '福建综合', '福建', '154'),
    ('155', '东南卫视', '福建', '155'),
    ('157', '福建新闻', '福建', '157'),
    ('159', '福建文旅·体育', '福建', '159'),
    ('162', '福建少儿', '福建', '162'),
    ('163', '海峡卫视', '福建', '163'),
    ('164', '厦门卫视', '福建', '164'),
    ('180', '湖南卫视', '福建', '180'),
    ('181', '江苏卫视', '福建', '181'),
    ('182', '浙江卫视', '福建', '182'),
    ('183', '河北卫视', '福建', '183'),
    ('184', '广东卫视', '福建', '184'),
    ('185', '山东卫视', '福建', '185'),
    ('186', '湖北卫视', '福建', '186'),
    ('187', '深圳卫视', '福建', '187'),
    ('188', '黑龙江卫视', '福建', '188'),
    ('190', '安徽卫视', '福建', '190'),
    ('191', '天津卫视', '福建', '191'),
    ('192', '四川卫视', '福建', '192'),
    ('193', '江西卫视', '福建', '193'),
    ('194', '辽宁卫视', '福建', '194'),
    ('195', '重庆卫视', '福建', '195'),
    ('196', '北京卫视', '福建', '196'),
    ('197', '云南卫视', '福建', '197'),
    ('198', '河南卫视', '福建', '198'),
    ('200', '广西卫视', '福建', '200'),
    ('201', '陕西卫视', '福建', '201'),
    ('202', '青海卫视', '福建', '202'),
    ('203', '宁夏卫视', '福建', '203'),
    ('204', '中国教育-1', '福建', '204'),
    ('206', '中国教育-2', '福建', '206'),
    ('218', '中国教育-4', '福建', '218'),
    ('208', '金鹰卡通', '福建', '208'),
    ('209', '卡酷少儿', '福建', '209'),
    ('210', '吉林卫视', '福建', '210'),
    ('211', '山西卫视', '福建', '211'),
    ('212', '甘肃卫视', '福建', '212'),
    ('213', '内蒙古卫视', '福建', '213'),
    ('214', '新疆卫视', '福建', '214'),
    ('215', '兵团卫视', '福建', '215'),
    ('216', '西藏卫视', '福建', '216'),
    ('217', '三沙卫视', '福建', '217'),
    ('199', '海南卫视', '福建', '199'),
]

_bestvfj_SALT = '557f1d838112de4fc349b8558781fe17'
_bestvfj_VERSION = '1.2305.0713'
_bestvfj_client = {'id': '', 'exp': 0}


def _bestvfj_client_id():
    if _bestvfj_client['id'] and _bestvfj_client['exp'] > _b2_time.time():
        return _bestvfj_client['id']
    ts = int(_b2_time.time())
    device = 'COOCAA_' + str(_b2_uuid.uuid4()).upper()
    param = 'deviceid=%s&market=coocaa&timestamp=%d&version=%s' % (
        device, ts, _bestvfj_VERSION)
    sig = _b2_hmac.new(_bestvfj_SALT.encode(), param.encode(),
                       _b2_hashlib.md5).hexdigest()
    url = ('https://kylinapi.bbtv.cn/5g/v1/client-id-by-region?'
           + param + '&signature=' + sig)
    status, text = _b2_http(url, headers={
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'SDK/1.0.0/coocaa//'}, follow=False)
    if status != 200:
        return ''
    cid = _b2_json.loads(text).get('clientID')
    if not isinstance(cid, str) or not cid:
        return ''
    _bestvfj_client['id'] = cid
    _bestvfj_client['exp'] = _b2_time.time() + 420
    return cid


def _bestvfj_resolve(local_id):
    try:
        row = None
        for r in _bestvfj_CHANNELS:
            if r[0] == local_id:
                row = r
                break
        if not row:
            return ('', {})
        cid = row[3]
        for attempt in range(2):
            client = _bestvfj_client_id()
            if not client:
                return ('', {})
            ts = str(int(_b2_time.time()))
            url = ('https://kylinapi.bbtv.cn/5g/v1/tv/now/' + cid
                   + '?client=' + _b2_uparse.quote(client, safe=''))
            status, text = _b2_http(url, headers={
                'Content-Type': 'application/x-www-form-urlencoded',
                'User-Agent': 'SDK/1.0.0/coocaa//', 'app': 'android',
                'release': '1', 'channel': 'standard',
                'version': _bestvfj_VERSION, 'timestamp': ts,
                'sign': _b2_hashlib.md5((ts + _bestvfj_SALT).encode()).hexdigest()},
                follow=False)
            if status in (401, 403) and attempt == 0:
                _bestvfj_client['id'] = ''
                _bestvfj_client['exp'] = 0
                continue
            if status != 200:
                return ('', {})
            data = _b2_json.loads(text)
            playable = data.get('paid') is False or data.get('contentIsFree') is True
            if (str(data.get('tvid')) != cid or data.get('tv_name') != row[1]
                    or data.get('state') != 'live' or not playable
                    or not data.get('playUrl')):
                return ('', {})
            try:
                if float(data.get('validSeconds')) <= 30:
                    return ('', {})
            except Exception:
                return ('', {})
            raw = str(data['playUrl'])
            u = _b2_uparse.urlparse(raw)
            if u.scheme not in ('http', 'https'):
                return ('', {})
            if not _b2_re.match(r'^(?:fjnetv\d+\.live|dongfang5g-pc-v\d+-live)'
                                r'\.bestvcdn\.com\.cn$', u.hostname or ''):
                return ('', {})
            if not _b2_re.match(r'^/[A-Za-z0-9=_-]{32,2048}/live/program/live/'
                                r'[a-zA-Z0-9_-]+/\d+/mnf\.m3u8$', u.path):
                return ('', {})
            return (raw, {})
        return ('', {})
    except Exception:
        return ('', {})


# ================= 宁德 =================
# param = 接口 lid。详情接口回固定流名 HLS，不带签名。
_ningde_CHANNELS = [
    ('19', '宁德新闻综合', '福建', '19'),
    ('20', '宁德文化旅游', '福建', '20'),
]


def _ningde_resolve(local_id):
    try:
        lid = _b2_param(_ningde_CHANNELS, local_id)
        if not lid:
            return ('', {})
        body = _b2_uparse.urlencode(
            {'uid': '0', 'device': '', 'nid': '', 'lid': lid, 'siteid': '1'}).encode()
        status, text = _b2_http(
            'https://app.0593tv.cn/jhxtapi/jhxt/Live/detail', data=body,
            headers={'User-Agent': _b2_UA,
                     'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                     'Accept': 'application/json, text/plain, */*',
                     'Accept-Encoding': 'identity',
                     'Origin': 'https://app.0593tv.cn',
                     'Referer': 'https://app.0593tv.cn/jhxtapi/jhxt/Live/newsShow/id/' + lid},
            follow=False)
        if status != 200:
            return ('', {})
        payload = _b2_json.loads(text)
        if int(payload.get('code') or 0) != 200:
            return ('', {})
        data = payload.get('data') or {}
        if int(data.get('id') or 0) != int(lid) or int(data.get('typeId') or 0) != 3:
            return ('', {})
        raw = str(data.get('link') or '')
        u = _b2_uparse.urlparse(raw)
        if (u.hostname != 'live.0593tv.cn' or u.query
                or not _b2_re.match(r'^/live/[0-9a-z]+\.m3u8$', u.path, _b2_re.I)):
            return ('', {})
        return ('https://' + u.hostname + u.path, {})
    except Exception:
        return ('', {})


# ================= 莆田 =================
# param = (channel_id, stream)。频道表一次回全部三路签名主清单；
# 接口挂人机验证后面，浏览器 UA 会被拦，必须用程序化 UA。
_putian_CHANNELS = [
    ('4', '莆田新闻综合', '福建', ('4', 'pttv1')),
    ('5', '莆田文旅生活', '福建', ('5', 'pttv2')),
    ('6', '仙游电视台', '福建', ('6', 'xytv')),
]
_putian_cache = {'urls': {}, 'exp': 0}


def _putian_urls():
    if _putian_cache['urls'] and _putian_cache['exp'] > _b2_time.time():
        return _putian_cache['urls']
    status, text = _b2_http(
        'https://mapi.ptbtv.com/api/v1/channel.php',
        headers={'User-Agent': 'node', 'Accept': 'application/json, text/plain, */*'},
        follow=False)
    if status != 200:
        return {}
    payload = _b2_json.loads(text)
    if not isinstance(payload, list):
        return {}
    urls = {}
    earliest = None
    for _lid, _name, _group, (cid, stream) in _putian_CHANNELS:
        row = None
        for item in payload:
            if isinstance(item, dict) and str(item.get('id')) == cid:
                row = item
                break
        if not row:
            continue
        streams = row.get('channel_stream') or []
        cands = [row.get('m3u8')]
        for s in streams:
            if isinstance(s, dict):
                cands += [s.get('m3u8'), s.get('url')]
        for raw in cands:
            if not raw:
                continue
            raw = str(raw).strip()
            u = _b2_uparse.urlparse(raw)
            if u.scheme != 'https' or not _b2_re.match(r'^live\d\.ptbtv\.com$', u.hostname or ''):
                continue
            if u.path != '/' + stream + '/playlist.m3u8':
                continue
            token = (_b2_uparse.parse_qs(u.query).get('_upt') or [''])[0]
            m = _b2_re.match(r'^[0-9a-f]{8}([0-9]{10})$', token, _b2_re.I)
            if not m:
                continue
            urls[stream] = raw
            exp = int(m.group(1))
            earliest = exp if earliest is None else min(earliest, exp)
            break
    if urls:
        _putian_cache['urls'] = urls
        _putian_cache['exp'] = (earliest or 0) - 1800
    return urls


def _putian_resolve(local_id):
    try:
        param = _b2_param(_putian_CHANNELS, local_id)
        if not param:
            return ('', {})
        url = _putian_urls().get(param[1], '')
        return (url, {}) if url else ('', {})
    except Exception:
        return ('', {})


# ================= 晋江 / 石狮 =================
# 官网固定 HLS，不带签名、不看 Referer/UA。param = 直连地址。
_quanzhoucounty_CHANNELS = [
    ('jinjiang', '晋江电视台', '福建', 'https://live.ijjnews.com/jjtv/sd/live.m3u8'),
    ('shishi', '石狮新闻综合', '福建', 'https://live-new.chinashishi.net/SSTV/sd/live.m3u8'),
]


def _quanzhoucounty_resolve(local_id):
    url = _b2_param(_quanzhoucounty_CHANNELS, local_id)
    return (url, {}) if url else ('', {})


# ================= 泉州 =================
# param = (stream_name, media_id)。官网签名接口 POST media_id 回短期
# auth_key 地址；接口挂 WAF 按频率拦，签到的地址缓存复用、被拦冷却。
_quanzhouminnan_CHANNELS = [
    ('news', '泉州新闻综合', '福建',
     ('news', 'wq95wqbDnMKyd8KiwqzChnt0w5nChcKowoHCoQ')),
    ('mny', '泉州闽南语', '福建',
     ('mny', 'wq95wqbDnMKyd8KiwqzChnt0w5nChcKofcKh')),
]
_quanzhouminnan_ORIGINS = ('https://wxqz2.qztv.cn', 'https://www.qztv.cn',
                           'https://control-center.qztv.cn')
_quanzhouminnan_cache = {}
_quanzhouminnan_state = {'entry': 0, 'cooldown': 0, 'strikes': 0}


def _quanzhouminnan_page(param, origin):
    return ('%s/index/Medias/index/media_id/%s/stream_name/%s.html'
            % (origin, param[1], param[0]))


def _quanzhouminnan_valid(raw, param):
    u = _b2_uparse.urlparse(str(raw or ''))
    if u.scheme != 'https' or u.hostname != 'live.qztv.cn':
        return ''
    if not _b2_re.match(r'^/live/' + param[0] + r'[A-Za-z0-9_-]*\.m3u8$', u.path):
        return ''
    token = (_b2_uparse.parse_qs(u.query).get('auth_key') or [''])[0]
    if not _b2_re.match(r'^\d{10}-0-0-[a-f0-9]{32}$', token):
        return ''
    return str(raw)


def _quanzhouminnan_sign(entry, param):
    """返回 (url, waf_blocked)。"""
    if entry < 2:
        origin = _quanzhouminnan_ORIGINS[entry]
        body = _b2_uparse.urlencode({'media_id': param[1]}).encode()
        status, text = _b2_http(
            origin + '/index/medias/getLivepath', data=body,
            headers={'User-Agent': _b2_UA,
                     'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                     'Referer': _quanzhouminnan_page(param, origin),
                     'Origin': origin, 'Accept': 'application/json'},
            follow=False)
        if 'aliyun_waf_aa' in text:
            return ('', True)
        if status != 200:
            return ('', False)
        payload = _b2_json.loads(text)
        if payload.get('error_code') != 0 or not isinstance(payload.get('data'), str):
            return ('', False)
        return (_quanzhouminnan_valid(payload['data'], param), False)
    origin = _quanzhouminnan_ORIGINS[2]
    status, text = _b2_http(
        _quanzhouminnan_page(param, origin),
        headers={'User-Agent': _b2_UA, 'Referer': origin + '/',
                 'Accept': 'text/html'},
        follow=False)
    if 'aliyun_waf_aa' in text:
        return ('', True)
    if status != 200:
        return ('', False)
    m = _b2_re.search(r'\burls\s*=\s*"([^"]+)"', text)
    if not m:
        return ('', False)
    return (_quanzhouminnan_valid(m.group(1), param), False)


def _quanzhouminnan_resolve(local_id):
    try:
        param = _b2_param(_quanzhouminnan_CHANNELS, local_id)
        if not param:
            return ('', {})
        headers = {'User-Agent': _b2_UA,
                   'Referer': _quanzhouminnan_page(param, _quanzhouminnan_ORIGINS[0])}
        hit = _quanzhouminnan_cache.get(param[0])
        if hit and hit[1] > _b2_time.time():
            return (hit[0], headers)
        if _quanzhouminnan_state['cooldown'] > _b2_time.time():
            return ('', {})
        blocked = False
        start = _quanzhouminnan_state['entry']
        for step in range(3):
            entry = (start + step) % 3
            try:
                url, waf = _quanzhouminnan_sign(entry, param)
            except Exception:
                url, waf = '', False
            if waf:
                blocked = True
            if url:
                token = (_b2_uparse.parse_qs(
                    _b2_uparse.urlparse(url).query).get('auth_key') or [''])[0]
                try:
                    stamp = int(token.split('-')[0])
                except Exception:
                    stamp = 0
                now = _b2_time.time()
                if stamp - 60 > now + 60:
                    reuse = min(stamp - 60, now + 1800)
                else:
                    reuse = now + 600
                _quanzhouminnan_cache[param[0]] = (url, reuse)
                _quanzhouminnan_state['entry'] = entry
                _quanzhouminnan_state['strikes'] = 0
                _quanzhouminnan_state['cooldown'] = 0
                return (url, headers)
        if blocked:
            waits = (300, 600, 1200, 1800)
            idx = min(_quanzhouminnan_state['strikes'], 3)
            _quanzhouminnan_state['cooldown'] = _b2_time.time() + waits[idx]
            _quanzhouminnan_state['strikes'] += 1
        return ('', {})
    except Exception:
        return ('', {})


# 广东 / 广西 / 海南官方直播取流片段（现抓现签，只用标准库）
# 约定：_<前缀>CHANNELS=[(local_id, 台名, 分组, param)]；
#       _<前缀>resolve(local_id) -> (url, header_dict)，失败返回 ('', {})，单次总超时不超过 8 秒。
# 跳过说明见深圳、广西两节：两者都拿不到可由播放器直连的地址（需本地中转改写/解密分片），
# 故频道表为空、resolve 恒返回 ('', {})，不编造直连地址。

# ================= 广东（荔枝网，17 台） =================
# 取流链：会话参数接口取 node（node 以 -1 结尾时经 WebSocket 换正式 node）-> 对频道接口
# 做一次 OPTIONS 预检（省略预检时下发的短令牌拉清单会 403）-> 带 HMAC 签名头取频道详情，
# playUrl 里 hd 路即短效 HLS 地址（约两分钟量级失效，点台现取）。分片主机拒绝含 Lavf 的
# 播放器标识，故回给播放器的头里带浏览器 User-Agent。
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

_gdtv_CHANNELS = [
    ('43', '广东卫视', '广东', '43'),
    ('44', '广东珠江', '广东', '44'),
    ('45', '广东新闻', '广东', '45'),
    ('48', '广东民生', '广东', '48'),
    ('47', '广东体育', '广东', '47'),
    ('51', '大湾区卫视', '广东', '51'),
    ('46', '大湾区卫视（海外版）', '广东', '46'),
    ('53', '广东影视', '广东', '53'),
    ('16', '广东4K超高清', '广东', '16'),
    ('54', '广东少儿', '广东', '54'),
    ('66', '嘉佳卡通', '广东', '66'),
    ('15', '岭南戏曲', '广东', '15'),
    ('74', '广东移动', '广东', '74'),
    ('100', '广东台经典剧', '广东', '100'),
    ('94', '广东纪录片', '广东', '94'),
    ('99', '广东健康', '广东', '99'),
    ('102', 'GRTN生活', '广东', '102'),
]
_gdtv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_gdtv_CA_KEY = '89541943007407288657755311868534'
_gdtv_CA_SECRET = 'dfkcY1c3sfuw1Cii9DWj8UO3iQy2hqlDxyvDXd1oVMxwYVDSgeB6phO9eW1dfuwX'
_gdtv_DEVICE_ID = 'WEB_' + str(_gdtv_uuid.uuid4())


def _gdtv_signed_headers(url):
    _ts = str(int(_gdtv_time.time() * 1000))
    _sig = _gdtv_base64.b64encode(_gdtv_hmac.new(
        _gdtv_CA_SECRET.encode(), ('GET\n%s\n%s\n' % (url, _ts)).encode(),
        _gdtv_hashlib.sha256).digest()).decode()
    return {'X-ITOUCHTV-Ca-Key': _gdtv_CA_KEY,
            'X-ITOUCHTV-Ca-Signature': _sig,
            'X-ITOUCHTV-Ca-Timestamp': _ts,
            'X-ITOUCHTV-CLIENT': 'WEB_PC'}


def _gdtv_get_json(url, deadline):
    _headers = _gdtv_signed_headers(url)
    _headers.update({'X-ITOUCHTV-DEVICE-ID': _gdtv_DEVICE_ID,
                     'User-Agent': _gdtv_UA,
                     'Content-Type': 'application/json',
                     'Accept': 'application/json, text/plain, */*',
                     'Origin': 'https://www.gdtv.cn',
                     'Referer': 'https://www.gdtv.cn/'})
    _req = _gdtv_request.Request(url, headers=_headers)
    with _gdtv_request.urlopen(_req, timeout=max(0.1, deadline - _gdtv_time.time())) as _resp:
        return _gdtv_json.loads(_resp.read(1048576).decode('utf-8', 'replace'))


def _gdtv_ws_node(initial_node, deadline):
    # 手写最小 WebSocket 客户端：握手后发 {"route":"getwsparam","message":<node>}，
    # 等 status=201 的应答取 wsnode。只用标准库 socket/ssl。
    _timeout = max(0.1, deadline - _gdtv_time.time())
    _raw = _gdtv_socket.create_connection(('tcdn-ws.itouchtv.cn', 3800), timeout=_timeout)
    try:
        _raw.settimeout(max(0.1, deadline - _gdtv_time.time()))
        _sock = _gdtv_ssl.create_default_context().wrap_socket(
            _raw, server_hostname='tcdn-ws.itouchtv.cn')
        _sock.settimeout(_timeout)
        _key = _gdtv_base64.b64encode(_gdtv_os.urandom(16)).decode()
        _sock.sendall((
            'GET /connect HTTP/1.1\r\nHost: tcdn-ws.itouchtv.cn:3800\r\n'
            'Upgrade: websocket\r\nConnection: Upgrade\r\n'
            'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n'
            'Origin: https://www.gdtv.cn\r\nUser-Agent: %s\r\n\r\n'
            % (_key, _gdtv_UA)).encode())
        _buf = b''
        while b'\r\n\r\n' not in _buf:
            _sock.settimeout(max(0.1, deadline - _gdtv_time.time()))
            _chunk = _sock.recv(4096)
            if not _chunk:
                raise IOError('ws closed')
            _buf += _chunk
        _head, _buf = _buf.split(b'\r\n\r\n', 1)
        if b' 101' not in _head.split(b'\r\n', 1)[0]:
            raise IOError('ws handshake failed')
        _payload = _gdtv_json.dumps(
            {'route': 'getwsparam', 'message': initial_node}).encode()
        _mask = _gdtv_os.urandom(4)
        _masked = bytes(_b ^ _mask[_i % 4] for _i, _b in enumerate(_payload))
        if len(_payload) < 126:
            _frame = bytes([0x81, 0x80 | len(_payload)]) + _mask + _masked
        else:
            _frame = bytes([0x81, 0xFE]) + len(_payload).to_bytes(2, 'big') + _mask + _masked
        _sock.sendall(_frame)

        def _read_exact(n):
            nonlocal _buf
            while len(_buf) < n:
                _sock.settimeout(max(0.1, deadline - _gdtv_time.time()))
                _chunk = _sock.recv(65536)
                if not _chunk:
                    raise IOError('ws closed')
                _buf += _chunk
            _out, _buf = _buf[:n], _buf[n:]
            return _out

        _message = b''
        while _gdtv_time.time() < deadline:
            _b0, _b1 = _read_exact(2)
            _fin, _opcode = _b0 & 0x80, _b0 & 0x0F
            _length = _b1 & 0x7F
            if _length == 126:
                _length = int.from_bytes(_read_exact(2), 'big')
            elif _length == 127:
                _length = int.from_bytes(_read_exact(8), 'big')
            if _b1 & 0x80:
                _read_exact(4)
            _data = _read_exact(_length) if _length else b''
            if _opcode == 8:
                raise IOError('ws closed by peer')
            if _opcode == 9:  # ping -> pong
                _mask = _gdtv_os.urandom(4)
                _sock.sendall(bytes([0x8A, 0x80 | len(_data)]) + _mask
                              + bytes(_b ^ _mask[_i % 4] for _i, _b in enumerate(_data)))
                continue
            if _opcode in (0, 1, 2):
                _message += _data
                if not _fin:
                    continue
                try:
                    _obj = _gdtv_json.loads(_message.decode('utf-8', 'replace'))
                except Exception:
                    _message = b''
                    continue
                _message = b''
                if _obj.get('status') != 201:
                    continue
                _node = _obj.get('wsnode')
                if isinstance(_node, str) and _node and len(_node) <= 8192:
                    return _node
                raise IOError('ws node invalid')
        raise IOError('ws timeout')
    finally:
        try:
            _raw.close()
        except Exception:
            pass


def _gdtv_official_url(raw):
    try:
        _url = _gdtv_parse.urlparse(str(raw or '').strip())
        if _url.scheme != 'https' or not _url.path.startswith('/live/') \
                or not _url.path.lower().endswith('.m3u8'):
            return ''
        _query = _gdtv_parse.parse_qs(_url.query)
        if _url.hostname == 'tcdn.itouchtv.cn' and _query.get('t_token'):
            return raw.strip()
        if _url.hostname == 'lbplay.grtn.cn' and _query.get('auth_key'):
            return raw.strip()
    except Exception:
        pass
    return ''


def _gdtv_resolve(local_id):
    _cid = str(local_id or '')
    if _cid not in dict((c[0], c) for c in _gdtv_CHANNELS):
        return ('', {})
    _deadline = _gdtv_time.time() + 20
    try:
        _initial = _gdtv_get_json('https://tcdn-api.itouchtv.cn/getParam', _deadline)
        _node = _initial.get('node') if isinstance(_initial, dict) else ''
        if not isinstance(_node, str) or not _node or len(_node) > 8192:
            return ('', {})
        if _node.endswith('-1'):
            try:
                _node = _gdtv_ws_node(_node, _deadline)
            except Exception:
                pass  # 换不到正式 node 时退回初始 node 再试频道接口
        _url = ('https://gdtv-api.gdtv.cn/api/tv/v2/tvChannel/%s?tvChannelPk=%s&node=%s'
                % (_cid, _cid,
                   _gdtv_base64.b64encode(_node.encode('latin1')).decode()))
        _preflight = _gdtv_request.Request(_url, method='OPTIONS', headers={
            'User-Agent': _gdtv_UA,
            'Origin': 'https://www.gdtv.cn',
            'Access-Control-Request-Method': 'GET',
            'Access-Control-Request-Headers':
                'content-type,x-itouchtv-ca-key,x-itouchtv-ca-signature,'
                'x-itouchtv-ca-timestamp,x-itouchtv-client,x-itouchtv-device-id'})
        try:
            with _gdtv_request.urlopen(
                    _preflight, timeout=max(0.1, _deadline - _gdtv_time.time())) as _resp:
                _resp.read(65536)
        except Exception:
            # 省预检接口仍回200但下发短令牌致清单403，预检失败直接回空
            return ('', {})
        try:
            _detail = _gdtv_get_json(_url, _deadline)
        except Exception:
            _detail = _gdtv_get_json(_url, _deadline)
        if not isinstance(_detail, dict) or int(_detail.get('pk') or 0) != int(_cid):
            return ('', {})
        _streams = _gdtv_json.loads(_detail.get('playUrl') or '{}')
        _candidates = [_streams.get('hd')] + list(_streams.values()) \
            if isinstance(_streams, dict) else []
        for _candidate in _candidates:
            _stream = _gdtv_official_url(_candidate)
            if _stream:
                return (_stream, {'User-Agent': _gdtv_UA,
                                   'Referer': 'https://www.gdtv.cn/'})
    except Exception:
        pass
    return ('', {})


# ================= 江门综合（1 台） =================
# 官网目录 info.json 带 md5 时间令牌；核对频道行后按上海日期算日切清单名
# （play.dl=1 时用日切名，否则固定 live），清单与分片同域直连。
import datetime as _jiangmen_datetime
import hashlib as _jiangmen_hashlib
import json as _jiangmen_json
import time as _jiangmen_time
import urllib.request as _jiangmen_request

_jiangmen_CHANNELS = [
    ('1', '江门综合', '广东', '4x3T0dO'),
]
_jiangmen_ORIGIN = 'http://tideweblive.jmtv.cn'
_jiangmen_INFO_PATH = '/lsdream/336E7E6818120C00FA7E8129A9999A10/info.json'
_jiangmen_HEADERS = {'Referer': 'http://www.jmtv.cn/live/jm_live_h5.shtml?pid=1',
                     'Origin': 'http://www.jmtv.cn',
                     'User-Agent': 'Mozilla/5.0'}


def _jiangmen_b36(n):
    _digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    if n == 0:
        return '0'
    _out = ''
    while n:
        n, _r = divmod(n, 36)
        _out = _digits[_r] + _out
    return _out


def _jiangmen_daily_key(cid, now_ms):
    _shanghai = _jiangmen_datetime.datetime.utcfromtimestamp(now_ms / 1000 + 8 * 3600)
    _midnight = int(_jiangmen_datetime.datetime(
        _shanghai.year, _shanghai.month, _shanghai.day,
        tzinfo=_jiangmen_datetime.timezone(
            _jiangmen_datetime.timedelta(hours=8))).timestamp() * 1000)
    _sum = 0
    _previous = -1
    _delta = 0
    for _char in cid:
        _n = ord(_char)
        _sum += _n
        if _previous != -1:
            _delta += _previous - _n
        _previous = _n
    _sum += _delta
    _seed = _jiangmen_b36(_midnight)
    _total = sum(ord(_char) for _char in _seed)
    _difference = abs(_total - _sum)
    _seed = _jiangmen_b36(_sum)[::-1] + _seed[5:] + _seed[:5]
    _head, _tail = _seed[:4], _seed[4:]
    _parity = ((_shanghai.weekday() + 1) % 7) % 2  # 周日=0
    _chars = []
    for _i in range(len(cid)):
        if _i % 2 == _parity:
            _chars.append(_seed[_i % len(_seed)])
        else:
            _prior = cid[_i - 1] if _i > 0 else ''
            if not _prior:
                _chars.append(_head[_i] if _i < len(_head) else '')
            else:
                _index = _head.find(_prior)
                if _index == -1:
                    _chars.append(_prior)
                else:
                    _chars.append(_tail[_index] if _index < len(_tail) else '')
    return (_jiangmen_b36(_difference)[::-1] + ''.join(_chars))[:len(cid)]


def _jiangmen_resolve(local_id):
    if str(local_id or '') != '1':
        return ('', {})
    try:
        _now_ms = int(_jiangmen_time.time() * 1000)
        _token = _jiangmen_hashlib.md5(
            ('%d%sDream' % (_now_ms, _jiangmen_INFO_PATH)).encode()).hexdigest()
        _info_url = '%s%s?t=%x&token=%s' % (
            _jiangmen_ORIGIN, _jiangmen_INFO_PATH, _now_ms, _token)
        _req = _jiangmen_request.Request(_info_url, headers=_jiangmen_HEADERS)
        with _jiangmen_request.urlopen(_req, timeout=7.5) as _resp:
            if _resp.status != 200:
                return ('', {})
            _info = _jiangmen_json.loads(_resp.read(1048576).decode('utf-8', 'replace'))
        _rows = [c for c in (_info.get('channels') or [])
                 if c.get('i') == '4x3T0dO' and c.get('n') == '江门综合频道'
                 and str(c.get('t')) == '1']
        _daily = (_info.get('play') or {}).get('dl')
        if len(_rows) != 1 or _daily not in (0, 1):
            return ('', {})
        _row = _rows[0]
        if str(_row.get('l') or '').rstrip('/') != _jiangmen_ORIGIN \
                or not any(int(r.get('n') or 0) == 993
                           for r in (_row.get('r') or []) if isinstance(r, dict)):
            return ('', {})
        _name = _jiangmen_daily_key('4x3T0dO', _now_ms) if _daily == 1 else 'live'
        _url = '%s/lsdream/4x3T0dO/993/%s.m3u8' % (_jiangmen_ORIGIN, _name)
        return (_url, dict(_jiangmen_HEADERS))
    except Exception:
        return ('', {})


# ================= 梅州客家生活（1 台，静态直连） =================
_meizhouhakka_CHANNELS = [
    ('1', '梅州客家生活', '广东', 'https://livepull.hellohakka.cn/live/ch_kejiashenghuo.m3u8'),
]


def _meizhouhakka_resolve(local_id):
    for _cid, _name, _group, _url in _meizhouhakka_CHANNELS:
        if str(local_id or '') == _cid:
            return (_url, {})
    return ('', {})


# ================= 深圳（跳过，0 台） =================
# 跳过原因：官网播放器给清单与每条分片/Key 路径逐条单独签名，顶层清单的签名不能
# 复用到分片，普通播放器直连必然在分片上被拒；必须由本地服务全代理并逐路径重签
# 才能播，不属于直连。原频道共 7 台：深圳卫视4K、深圳卫视、深圳都市、深圳电视剧、
# 深圳少儿、深圳移动电视、深圳国际。待本地服务支持逐路径重签代理后再接入。
_sztv_CHANNELS = []


def _sztv_resolve(local_id):
    return ('', {})


# ================= 广西（跳过，0 台） =================
# 跳过原因：官网只下发 encodeM3u8 一路，其 TS 分片的 PES 负载经平台密钥
# AES-128-ECB 加密并做块交换（非标准 EXT-X-KEY），普通播放器直连只能解出损坏帧；
# 必须由本地服务全代理并逐分片解密才能播，不属于直连。原频道共 7 台：广西卫视、
# 广西综艺旅游、广西都市、广西影视、广西新闻、广西国际、广西移动。
# 待本地服务支持分片解密代理后再接入。
_gxtv_CHANNELS = []


def _gxtv_resolve(local_id):
    return ('', {})


# ================= 海南（7 台） =================
# 按频道代码向官网签名接口现取短效 HLS（_upt 末十位为到期秒），不走慢的频道
# 列表接口。地址交出时换 http：两个 CDN 域名的 http 清单与分片均可取，避免
# 电视播放器不跟 http->https 跨协议跳转。
import json as _hnntv_json
import time as _hnntv_time
import urllib.parse as _hnntv_parse
import urllib.request as _hnntv_request

_hnntv_CHANNELS = [
    ('13', '海南卫视', '海南', 'STHaiNan_channel_lywsgq'),
    ('5', '三沙卫视', '海南', 'STHaiNan_channel_ssws'),
    ('1', '海南自贸', '海南', 'jjpd'),
    ('3', '海南新闻', '海南', 'STHaiNan_channel_xwpd'),
    ('4', '海南社会与法', '海南', 'ggpd'),
    ('6', '海南文旅', '海南', 'wlpd'),
    ('7', '海南少儿', '海南', 'sepd'),
]
_hnntv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_hnntv_HEADERS = {'User-Agent': _hnntv_UA,
                  'Origin': 'https://www.hnntv.cn',
                  'Referer': 'https://www.hnntv.cn/'}


def _hnntv_resolve(local_id):
    _code = ''
    for _cid, _name, _group, _param in _hnntv_CHANNELS:
        if str(local_id or '') == _cid:
            _code = _param
            break
    if not _code:
        return ('', {})
    try:
        _url = ('https://ps.hnntv.cn/ps/livePlayUrl?channelCode=%s&appCode=&token='
                % _hnntv_parse.quote(_code))
        _headers = dict(_hnntv_HEADERS)
        _headers['Accept'] = 'application/json, text/plain, */*'
        _req = _hnntv_request.Request(_url, headers=_headers)
        with _hnntv_request.urlopen(_req, timeout=7.5) as _resp:
            _payload = _hnntv_json.loads(_resp.read(262144).decode('utf-8', 'replace'))
        if int(_payload.get('businessCode') or 0) != 200:
            return ('', {})
        _rows = _payload.get('resultSet') or []
        _raw = str((_rows[0] or {}).get('url') or '').strip() if _rows else ''
        _parsed = _hnntv_parse.urlparse(_raw)
        if _parsed.scheme != 'https' or not (
                _parsed.hostname == 'hnntv.cn'
                or (_parsed.hostname or '').endswith('.hnntv.cn')) \
                or not _parsed.path.lower().endswith('.m3u8'):
            return ('', {})
        _token = (_hnntv_parse.parse_qs(_parsed.query).get('_upt') or [''])[0]
        if len(_token) >= 10 and _token[-10:].isdigit() \
                and int(_token[-10:]) <= int(_hnntv_time.time()):
            return ('', {})
        return ('http://' + _raw[len('https://'):], dict(_hnntv_HEADERS))
    except Exception:
        return ('', {})


# 湖北 / 河南 / 江西 / 重庆 / 贵州省级频道现抓片段（标准库，单次解析超时不超过 8 秒）
# 说明：
# - 湖北 6 套（湖北卫视/经视/综合/影视/教育/垄上）跳过：官网清单有浏览器指纹校验，
#   分片又要求官网 Referer，须浏览器会话取票并全代理清单与分片，播放器直连拿不到，
#   故不列入频道表，解析恒返回空，避免挂死台。实测：匿名会话能换到带 extrakey/aalook
#   的票据地址，但直连取清单连续 403。
# - 河南模块源码为河南广播电视台 13 套（非湖南），分组按源码写「河南」。
# - 重庆官网当前公开目录只有 CQTV新闻 1 套，频道表随官网目录动态增减，
#   这里按现行公开目录列 1 套，解析时现拉目录核对。
# - 江西签名凭证有效期很短（源码缓存 45 秒），解析后须尽快开播。
import hashlib as _xq4hashlib
import http.cookiejar as _xq4cookiejar
import json as _xq4json
import re as _xq4re
import time as _xq4time
import urllib.parse as _xq4parse
import urllib.request as _xq4request

_xq4UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _xq4fetch(url, headers=None, timeout=8, data=None, opener=None):
    req = _xq4request.Request(url, data=data, headers=headers or {})
    open_fn = opener.open if opener is not None else _xq4request.urlopen
    with open_fn(req, timeout=timeout) as resp:
        return resp.read().decode('utf-8', 'replace')


def _xq4local(local_id, prefix):
    text = str(local_id or '').strip()
    if text.startswith(prefix + '-'):
        text = text[len(prefix) + 1:]
    return text


# ---------------- 湖北（跳过，见文件头说明） ----------------
_hbtvCHANNELS = []


def _hbtvresolve(local_id):
    return ('', {})


# ---------------- 河南 ----------------
_hntvCHANNELS = [
    ('145', '河南卫视', '河南', '145'),
    ('149', '河南新闻', '河南', '149'),
    ('141', '河南都市', '河南', '141'),
    ('146', '河南民生', '河南', '146'),
    ('147', '河南法治', '河南', '147'),
    ('151', '河南公共', '河南', '151'),
    ('152', '河南乡村', '河南', '152'),
    ('148', '河南电视剧', '河南', '148'),
    ('154', '梨园频道', '河南', '154'),
    ('155', '文物宝库', '河南', '155'),
    ('156', '武术世界', '河南', '156'),
    ('157', '睛彩中原', '河南', '157'),
    ('194', '国学频道', '河南', '194'),
]
_hntvRAW = {
    '145': '河南卫视', '149': '新闻频道', '141': '都市频道', '146': '民生频道',
    '147': '法治频道', '151': '公共频道', '152': '河南乡村频道', '148': '电视剧频道',
    '154': '梨园频道', '155': '文物宝库', '156': '武术频道', '157': '睛彩中原',
    '194': '国学频道',
}
_hntvSALT = '6ca114a836ac7d73'


def _hntvresolve(local_id):
    cid = _xq4local(local_id, 'hntv')
    if cid not in _hntvRAW:
        return ('', {})
    try:
        ts = str(int(_xq4time.time()))
        sign = _xq4hashlib.sha256((_hntvSALT + ts).encode()).hexdigest()
        text = _xq4fetch(
            'https://pubmod.hntv.tv/program/getAuth/live/class/program/11/',
            headers={
                'sign': sign,
                'timestamp': ts,
                'User-Agent': ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                               'AppleWebKit/537.36 (KHTML, like Gecko) '
                               'Chrome/124.0.0.0 Safari/537.36'),
                'Origin': 'https://static.hntv.tv',
                'Referer': 'https://static.hntv.tv/kds/',
                'Accept': 'application/json, text/plain, */*',
            }, timeout=6)
        rows = _xq4json.loads(text)
        if not isinstance(rows, list):
            return ('', {})
        names = {row[1] for row in _hntvCHANNELS if row[0] == cid}
        names.add(_hntvRAW[cid])
        for row in rows:
            if not isinstance(row, dict):
                continue
            if str(row.get('cid', row.get('id', ''))).strip() != cid:
                continue
            if str(row.get('name') or '').strip() not in names:
                continue
            url = str(row.get('url') or '').strip()
            if not url:
                streams = row.get('video_streams') or []
                url = str(streams[0]).strip() if streams else ''
            parts = _xq4parse.urlparse(url)
            host = parts.hostname or ''
            official = (host == 'hndt.com' or host.endswith('.hndt.com')
                        or host == 'hntv.tv' or host.endswith('.hntv.tv'))
            if parts.scheme in ('http', 'https') and official \
                    and parts.path.lower().endswith('.m3u8'):
                return (url, {})
        return ('', {})
    except Exception:
        return ('', {})


# ---------------- 江西 ----------------
_jxntvCHANNELS = [
    ('satellite', '江西卫视', '江西', 'tv_jxtv1.m3u8'),
    ('city', '江西都市', '江西', 'tv_jxtv2.m3u8'),
    ('economy-life', '江西经济生活', '江西', 'tv_jxtv3_hd.m3u8'),
    ('public-agriculture', '江西公共农业', '江西', 'tv_jxtv5.m3u8'),
    ('kids', '江西少儿', '江西', 'tv_jxtv6.m3u8'),
    ('news', '江西新闻', '江西', 'tv_jxtv7.m3u8'),
    ('mobile', '江西移动电视', '江西', 'tv_jxtv8.m3u8'),
    ('ceramics', '江西陶瓷', '江西', 'tv_taoci.m3u8'),
]
_jxntvSTREAMS = {row[0]: row[3] for row in _jxntvCHANNELS}
_jxntvUUID = _xq4hashlib.md5(('jxntv:' + _xq4UA).encode()).hexdigest()[:12]
_jxntvETAGCHARS = 'ABCDEFGHJKMNPQRSTWXYZabcdefhijkmnprstwxyz2345678oOLl9gqVvUuI1'


def _jxntvresolve(local_id):
    key = _xq4local(local_id, 'jxntv')
    stream = _jxntvSTREAMS.get(key)
    if not stream:
        return ('', {})
    try:
        import os as _xq4os
        etag = ''.join(_jxntvETAGCHARS[b % len(_jxntvETAGCHARS)]
                       for b in _xq4os.urandom(8))
        ts = str(int(_xq4time.time()))
        auth = _xq4hashlib.md5(
            (ts + stream + etag + 'gXmNaQROStYfd').encode()).hexdigest()
        body = _xq4json.dumps(
            {'t': ts, 'stream': stream, 'uuid': _jxntvUUID}).encode()
        text = _xq4fetch(
            'https://cdnauth.jxgdw.com/liveauth/pc',
            headers={
                'User-Agent': _xq4UA,
                'Accept': 'application/json, text/plain, */*',
                'Content-Type': 'application/json',
                'Origin': 'https://www.jxntv.cn',
                'Referer': 'https://www.jxntv.cn/live/',
                'Authorization': auth,
                'ETag': etag,
                'GPU': 'Apple, Apple M1',
            }, timeout=6, data=body)
        data = _xq4json.loads(text)
        t = str(data.get('t') or '')
        token = str(data.get('token') or '')
        if not _xq4re.fullmatch(r'\d+', t) \
                or not _xq4re.fullmatch(r'[a-f0-9]{32}', token, _xq4re.I):
            return ('', {})
        url = ('https://yun-live.jxtvcn.com.cn/live-jxtv/' + stream
               + '?source=pc&t=' + t + '&token=' + token
               + '&uuid=' + _jxntvUUID)
        return (url, {'Origin': 'https://www.jxntv.cn',
                      'Referer': 'https://www.jxntv.cn/live/',
                      'User-Agent': _xq4UA})
    except Exception:
        return ('', {})


# ---------------- 重庆 ----------------
_chongqingCHANNELS = [
    ('6', 'CQTV新闻', '重庆', '6'),
]


def _chongqingvalid(url):
    parts = _xq4parse.urlparse(str(url or '').strip())
    host = parts.hostname or ''
    return (parts.scheme == 'https' and not parts.username
            and parts.port in (None, 443)
            and _xq4re.fullmatch(r'sjlivecdn[a-z0-9]*\.cbg\.cn', host, _xq4re.I)
            and parts.path.lower().endswith('.m3u8'))


def _chongqingresolve(local_id):
    cid = _xq4local(local_id, 'chongqing')
    if not _xq4re.fullmatch(r'\d{1,10}', cid):
        return ('', {})
    headers = {
        'User-Agent': ('Mozilla/5.0 (Linux; Android 13; Pixel 7) '
                       'AppleWebKit/537.36 (KHTML, like Gecko) '
                       'Chrome/124.0.0.0 Mobile Safari/537.36'),
        'Accept': 'application/json, text/plain, */*',
        'Referer': 'https://sj.cbg.cn/wap/list/4918/1.html',
    }
    try:
        text = _xq4fetch('https://rmtapi.cbg.cn/list/4918/1.html?pagesize=100',
                         headers=headers, timeout=4)
        payload = _xq4json.loads(text)
        if payload.get('code') != 0:
            return ('', {})
        raw_url = ''
        for item in (payload.get('data') or {}).get('lists') or []:
            if not isinstance(item, dict) or item.get('tvorfm') != 'tv':
                continue
            if str(item.get('id', '')).strip() != cid:
                continue
            raw_url = (item.get('ios_HDlive_url') or item.get('android_HDlive_url')
                       or item.get('ios_url') or item.get('android_url') or '')
            break
        if not raw_url or not _chongqingvalid(raw_url):
            return ('', {})
        endpoint = ('https://web.cbg.cn/live/getLiveUrl?url='
                    + _xq4parse.quote(str(raw_url), safe=''))
        text = _xq4fetch(endpoint, headers=headers, timeout=4)
        payload = _xq4json.loads(text)
        url = str((payload.get('data') or {}).get('url') or '')
        if payload.get('code') != 0 or not _chongqingvalid(url):
            return ('', {})
        return (url, {})
    except Exception:
        return ('', {})


# ---------------- 贵州 ----------------
_gzstvCHANNELS = [
    ('satellite', '贵州卫视', '贵州', 'ch01'),
    ('public', '贵州公共', '贵州', 'ch02'),
    ('film-arts', '贵州影视文艺', '贵州', 'ch03'),
    ('life', '贵州大众生活', '贵州', 'ch04'),
    ('eco-rural', '贵州生态乡村', '贵州', 'ch05'),
    ('science-health', '贵州科教健康', '贵州', 'ch06'),
    ('economy', '贵州经济', '贵州', 'ch09'),
    ('mobile', '贵州移动电视', '贵州', 'ch13'),
]
_gzstvINFO = {
    'ch01': ('贵州卫视', 'CH01_lo.m3u8'),
    'ch02': ('公共频道', 'CH02_lo.m3u8'),
    'ch03': ('影视文艺频道', 'CH03_lo.m3u8'),
    'ch04': ('大众生活频道', 'CH04_lo.m3u8'),
    'ch05': ('生态·乡村频道', 'CH05_lo.m3u8'),
    'ch06': ('科教健康频道', 'CH06_lo.m3u8'),
    'ch09': ('贵州经济频道', 'CH09_lo.m3u8'),
    'ch13': ('贵州移动电视', 'CH13_lo.m3u8'),
}
_gzstvSLUGS = {row[0]: row[3] for row in _gzstvCHANNELS}


def _gzstvresolve(local_id):
    key = _xq4local(local_id, 'gzstv')
    slug = _gzstvSLUGS.get(key, key)
    info = _gzstvINFO.get(slug)
    if not info:
        return ('', {})
    raw_name, stream_name = info
    try:
        text = _xq4fetch(
            'https://api.gzstv.com/v1/tv/' + slug + '/?fields=title,stream_url',
            headers={
                'Accept': 'application/json, text/plain, */*',
                'Origin': 'https://www.gzstv.com',
                'Referer': 'https://www.gzstv.com/tv/' + slug,
                'User-Agent': _xq4UA,
            }, timeout=6)
        data = _xq4json.loads(text)
        if str(data.get('title') or '').strip() != raw_name:
            return ('', {})
        url = str(data.get('stream_url') or '').strip()
        parts = _xq4parse.urlparse(url)
        query = _xq4parse.parse_qs(parts.query)
        if parts.scheme != 'https' or parts.hostname != '9bwaz8y2.gzstv.com' \
                or parts.path != '/live/' + stream_name \
                or not _xq4re.fullmatch(r'[a-f0-9]{32}',
                                        (query.get('txSecret') or [''])[0],
                                        _xq4re.I) \
                or not _xq4re.fullmatch(r'[a-f0-9]{8,16}',
                                        (query.get('txTime') or [''])[0],
                                        _xq4re.I):
            return ('', {})
        return (url, {'Origin': 'https://www.gzstv.com',
                      'Referer': 'https://www.gzstv.com/',
                      'User-Agent': _xq4UA})
    except Exception:
        return ('', {})


# 西南西北地方台官方直播取址片段：播放时现抓官方接口，只用标准库。
# 每模块 _<前缀>CHANNELS=[(local_id,台名,分组,param)]，_<前缀>resolve(local_id)->(url,header_dict)，
# 总超时不超过 8 秒，失败返回 ('', {})。静态直连直接返回，签名类现抓现签。

# ---- 四川省台：官网无游客版，9 台须本人登录令牌换签，无法直连，整模块跳过 ----
_sichuanCHANNELS = []
def _sichuanresolve(local_id):
    return ('', {})

# ---- 成都：看度官网接口现取签名地址；主频道签名绑取址 IP，电视本机取址本机播正合适 ----
_chengduCHANNELS = [('cdtv1', '成都新闻综合', '四川', (4845, 563, True, ('cdtv1', 'cdtv1high'))), ('cdtv2', '成都经济资讯', '四川', (4845, 562, True, ('cdtv2', 'cdtv2high'))), ('cdtv3', '成都都市生活', '四川', (4845, 561, True, ('cdtv3', 'cdtv3high'))), ('cdtv4', '成都影视文艺', '四川', (4845, 560, True, ('cdtv4', 'cdtv4high'))), ('cdtv5', '成都公共', '四川', (4845, 559, True, ('cdtv5', 'cdtv5high'))), ('cdtv6', '成都少儿', '四川', (4845, 558, True, ('cdtv6', 'cdtv6high'))), ('cdrcxf', '成都蓉城先锋', '四川', (4845, 592, True, ('dangjiao', 'dangjiaohigh'))), ('jy', '简阳新闻综合', '四川', (4844, 578, False, ('jianyang',))), ('pz', '彭州电视台', '四川', (4844, 576, False, ('pengzhou',))), ('qbj', '青白江电视台', '四川', (4844, 584, False, ('qingbaijiang',))), ('pj', '蒲江电视台', '四川', (4844, 571, False, ('pujiang',))), ('dy', '大邑综合', '四川', (4844, 572, False, ('dayi',))), ('jt', '金堂电视台', '四川', (4844, 573, False, ('jintang',))), ('ql', '邛崃综合', '四川', (4844, 575, False, ('qionglai',))), ('pd', '郫都新闻综合', '四川', (4844, 580, False, ('pidu',))), ('sl', '双流综合', '四川', (4844, 581, False, ('shuangliu',))), ('wj', '温江电视台', '四川', (4844, 582, False, ('wenjiang',))), ('xd', '新都电视台', '四川', (4844, 583, False, ('xindu',))), ('ch', '成华有线电视', '四川', (4844, 586, False, ('chenghua',))), ('wh', '武侯电视台', '四川', (4844, 587, False, ('wuhou',))), ('jn', '金牛电视台', '四川', (4844, 588, False, ('jntv',))), ('qy', '青羊电视台', '四川', (4844, 589, False, ('qingyang',))), ('jj', '锦江电视', '四川', (4844, 590, False, ('jinjiang',))), ('gx', '成都高新电视台', '四川', (4844, 591, False, ('gaoxin',)))]
def _chengduresolve(local_id):
    import json as _j, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _chengduCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _cat, _code, _main, _keys = _row[3]
    try:
        _req = _u.Request('https://rmtapi.cditv.cn/show/%s-%s.html' % (_cat, _code),
                          headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if _d.get('state') is not True or _d.get('result') != 1 or _d.get('code') != 0 or not _d.get('data'):
            return ('', {})
        _data = _d['data']
        _cands = []
        for _v in ((_data.get('ios_HDlive_url') if _main else None),
                   (_data.get('android_HDlive_url') if _main else None),
                   _data.get('android_url'), _data.get('ios_url')):
            if _v and _v not in _cands:
                _cands.append(_v)
        for _raw in _cands:
            _p = _up(_raw)
            _segs = [s.split('.')[0].lower() for s in _p.path.split('/')[1:-1]]
            _segs = [s for s in _segs if s and s != 'live']
            if (_p.scheme in ('http', 'https') and (_p.hostname or '').endswith('cditv.cn')
                    and _p.path.endswith('.m3u8') and 'wsSecret=' in _p.query and 'wsTime=' in _p.query
                    and _segs and all(s in _keys for s in _segs)):
                if _main and _p.scheme == 'http':
                    _raw = 'https://' + _raw.split('://', 1)[1]
                return (_raw, {})
        return ('', {})
    except Exception:
        return ('', {})

# ---- 四川市州：各市官网/App 公开接口现取；清单带官网来源头 ----
_sichuancitiesCHANNELS = [('mytv1', '绵阳新闻综合', '四川', {'kind': 'html', 'city': '绵阳', 'page': 'http://www.myntv.cn/html/zb/mytv1.asp', 'media': 'http://fjgcl.myxwcm.cn/live/9ff5a9b001971000b986a10c00000000/playlist.m3u8'}), ('lztv1', '泸州新闻综合', '四川', {'kind': 'html', 'city': '泸州', 'page': 'https://www.luzhoubs.com/lztv1/index.html', 'media': 'https://m3u8channel.luzhoubs.com/nmip-media/channellive/channel106011/playlist.m3u8'}), ('lztv3', '泸州科教生活', '四川', {'kind': 'html', 'city': '泸州', 'page': 'https://www.luzhoubs.com/lztv3/index.html', 'media': 'https://m3u8channel.luzhoubs.com/nmip-media/channellive/channel103074/playlist.m3u8'}), ('sntv1', '遂宁综合', '四川', {'kind': 'html', 'city': '遂宁', 'page': 'https://www.snxw.com/', 'media': 'https://szyplaytv.snxw.com/live/xwzh/playlist.m3u8'}), ('njtv1', '内江综合', '四川', {'kind': 'neijiang', 'city': '内江', 'page': 'https://xmt.njrbs.cn/bencandy.php?fid=43&id=972', 'media': 'https://njzb.scnj.tv/hls_njtv_direct/1.m3u8'}), ('dztv1', '达州新闻综合', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13560916', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel104234/playlist.m3u8', 'contentId': '13560916'}), ('dztv2', '达州文化生活', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13560089', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel104727/playlist.m3u8', 'contentId': '13560089'}), ('tctv', '达州通川', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13559838', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel105011/playlist.m3u8', 'contentId': '13559838'}), ('bztv1', '巴中综合', '四川', {'kind': 'bazhong', 'city': '巴中', 'page': 'https://www.bzgd.com/1902/index', 'media': 'https://livetv.bzitv.cn/live/260315BZTVlive1001/hls.m3u8', 'contentId': '6725'}), ('bztv2', '巴中文旅生活', '四川', {'kind': 'bazhong', 'city': '巴中', 'page': 'https://www.bzgd.com/1902/index', 'media': 'https://livetv.bzitv.cn/live/260613BZTVlive1002/hls.m3u8', 'contentId': '6726'}), ('gztv1', '甘孜综合', '四川', {'kind': 'nmip', 'city': '甘孜', 'page': 'https://www.ganzitv.com/cms/tv/1027139', 'media': 'https://m3u8channel.ganzitv.com/nmip-media/channellive/channel1/playlist.m3u8', 'contentId': '1027139'}), ('abtv1', '阿坝新闻综合', '四川', {'kind': 'aba', 'city': '阿坝', 'page': 'https://www.aba-news.com.cn/', 'media': 'https://apppull.aba-news.com.cn/live/be5325350190100009f6751d00000000/playlist.m3u8', 'contentId': '1523946498072231937'}), ('abtv2', '阿坝藏语综合', '四川', {'kind': 'aba', 'city': '阿坝', 'page': 'https://www.aba-news.com.cn/', 'media': 'https://apppull.aba-news.com.cn/live/be57fb5401901000b611a82100000000/playlist.m3u8', 'contentId': '1504727504570355714'}), ('gytv1', '广元新闻综合', '四川', {'kind': 'dfsx', 'city': '广元', 'page': 'https://m.dzsm.com/cms/a/1006352/content', 'media': 'https://m3u8.channel.dzsm.com/nmip-media/channellive/channel100999/playlist.m3u8', 'contentId': '1006352', 'liveId': 100999, 'apiBase': 'https://api.dzsm.com/cms/public', 'sourceField': 'component'}), ('ybtv1', '宜宾新闻综合', '四川', {'kind': 'dfsx', 'city': '宜宾', 'page': 'https://m.yibinrm.cn/cms/a/43174882/content', 'media': 'https://aliplay.yibinrm.cn/live/1.m3u8', 'contentId': '43174882', 'liveId': 100134, 'apiBase': 'https://m.yibinrm.cn/v2/cms/public', 'sourceField': 'link'}), ('ybtv2', '宜宾科教文旅', '四川', {'kind': 'dfsx', 'city': '宜宾', 'page': 'https://m.yibinrm.cn/cms/a/43174964/content', 'media': 'https://aliplay.yibinrm.cn/live/2.m3u8', 'contentId': '43174964', 'liveId': 100989, 'apiBase': 'https://m.yibinrm.cn/v2/cms/public', 'sourceField': 'link'}), ('lstv1', '凉山新闻综合', '四川', {'kind': 'dfsx', 'city': '凉山', 'page': 'https://m.i0834.cn/cms/a/1052185/content', 'media': 'https://tvlive.i0834.cn/nmip-media/channellive/channel114103/playlist.m3u8', 'contentId': '1052185', 'liveId': 114103, 'apiBase': 'https://m.i0834.cn/v2/cms/public', 'sourceField': 'component'}), ('lstv2', '凉山彝语综合', '四川', {'kind': 'dfsx', 'city': '凉山', 'page': 'https://m.i0834.cn/cms/a/1056318/content', 'media': 'https://tvlive.i0834.cn/nmip-media/channellive/channel115044/playlist.m3u8', 'contentId': '1056318', 'liveId': 115044, 'apiBase': 'https://m.i0834.cn/v2/cms/public', 'sourceField': 'component'}), ('yatv1', '雅安新闻综合', '四川', {'kind': 'dfsx', 'city': '雅安', 'page': 'https://m.yunxya.com/cms/a/1030244/content', 'media': 'http://m3u8channel.yunxya.com/nmip-media/channellive/channel100966/playlist.m3u8', 'contentId': '1030244', 'liveId': 100028, 'apiBase': 'https://m.yunxya.com/v2/cms/public', 'sourceField': 'link'}), ('lshantv1', '乐山新闻综合', '四川', {'kind': 'cloud', 'city': '乐山', 'page': 'https://rmt.leshan.cn/', 'media': 'http://pwpull.leshan.cn/live/21609091019110008654ed1a00000000/playlist.m3u8', 'contentId': '1742401486903521281', 'nodeId': '1817400274017325058', 'tenant': 'YTExMDA=', 'signed': False, 'dispatch': True}), ('mstv1', '眉山综合', '四川', {'kind': 'cloud', 'city': '眉山', 'page': 'https://mszy.scmstv.cn/', 'media': 'http://mspull.scmstv.cn/live/4c0403ef019d1000d9803a5e00000000/playlist.m3u8', 'contentId': '1867078614933381121', 'nodeId': '1867459318922403842', 'tenant': 'bTE0MDA=', 'signed': True, 'dispatch': True}), ('zytv1', '资阳新闻综合', '四川', {'kind': 'ziyang', 'city': '资阳', 'page': 'https://www.zyrb.com.cn/tvradio_dvw/tv_detail_dvw.html?domain=https://appmgr.zyrb.com.cn&tv_id=1', 'media': 'https://zytvpull.zyrb.com.cn/live/sobeystream_1752554871.m3u8', 'contentId': '1'}), ('dytv1', '德阳新闻综合', '四川', {'kind': 'deyang', 'city': '德阳', 'page': 'https://download.deyangnews.cn/', 'media': 'https://zb.dywang.cn/live/xwpd.m3u8', 'contentId': '1'}), ('pzhtv1', '攀枝花新闻综合', '四川', {'kind': 'panzhihua', 'city': '攀枝花', 'page': 'https://www.pzhxinwen.cn/html/rft/live.html?channelId=d1f8066886ea4ed1a4f55acea5ef42bc&type=1&siteId=4399a78804af48b285f25614750a77fe', 'media': 'https://pzhlive.pzhxinwen.cn/pzhxw/pzh_xw.m3u8', 'contentId': 'd1f8066886ea4ed1a4f55acea5ef42bc', 'siteId': '4399a78804af48b285f25614750a77fe'}), ('nctv1', '南充综合', '四川', {'kind': 'cloud', 'city': '南充', 'page': 'https://rmt.cnncw.cn/', 'media': 'https://ncpull.cnncw.cn/live/2be69226019c10009bf1323e00000000/playlist.m3u8', 'contentId': '1962907990741680130', 'nodeId': '1835203958696394753', 'tenant': 'TjEzMDA=', 'signed': True, 'dispatch': True})]
def _sichuancitiesresolve(local_id):
    import hashlib as _h, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urljoin as _uj, urlencode as _ue
    _row = next((r for r in _sichuancitiesCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _c = _row[3]
    _dl = _t.monotonic() + 20
    _page = _c['page']
    _origin = '%s://%s' % (_up(_page).scheme, _up(_page).netloc)
    _mh = {'User-Agent': 'Mozilla/5.0', 'Referer': _page, 'Origin': _origin}
    def _get(_url, _headers=None, _data=None):
        _to = _dl - _t.monotonic()
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': 'Mozilla/5.0', 'Accept': '*/*'}
        _hd.update(_headers or {})
        _req = _u.Request(_url, data=_data, headers=_hd)
        with _u.urlopen(_req, timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= 1048576:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(65536)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    def _json(_url, _headers=None, _data=None):
        return _j.loads(_get(_url, _headers, _data))
    _exp = _up(_c['media'])
    def _media(_raw):
        _p = _up(str(_raw or ''))
        if (_p.scheme not in ('http', 'https') or _p.hostname != _exp.hostname
                or _p.path != _exp.path or _p.port or _p.username or _p.fragment
                or (_exp.scheme == 'https' and _p.scheme != 'https')):
            raise ValueError('media mismatch')
        if _row[0] == 'mytv1' and ('wsSecret=' not in _p.query or 'wsTime=' not in _p.query):
            raise ValueError('no sign')
        return _raw
    def _sign(_raw, _cfg):
        _p = _up(_media(_raw) if _up(_raw).path == _exp.path else _raw)
        _data = (_cfg or {}).get('data') or {}
        _host = str(_data.get('antiTheftChainAddressHD') or _data.get('antiTheftChainAddress') or '').strip()
        if _up(_host).hostname != _p.hostname:
            raise ValueError('sign host')
        import base64 as _b64
        _key = _b64.b64decode(_data.get('antiTheftChainKey') or '').decode('utf-8')
        if not _key or len(_key) > 256:
            raise ValueError('sign key')
        _tm = str(int(_t.time()) + 60)
        _sec = _h.md5((_key + _p.path + _tm).encode()).hexdigest()
        _sep = '&' if _p.query else '?'
        _q = _re.sub(r'(^|&)ws(Secret|Time)=[^&]*', '', _p.query).strip('&')
        _base = '%s://%s%s' % (_p.scheme, _p.netloc, _p.path)
        return _base + '?' + ((_q + '&') if _q else '') + 'wsSecret=%s&wsTime=%s' % (_sec, _tm)
    try:
        _kind = _c['kind']
        _cloudcfg = None
        if _kind == 'html':
            _txt = _re.sub(r'<!--[\s\S]*?-->', '', _get(_page)).replace('&amp;', '&').replace('\\/', '/')
            _url = None
            for _m in _re.findall(r'(?:https?:)?//[^\s"\'<>]+\.m3u8[^\s"\'<>]*', _txt):
                try:
                    _url = _media(_uj(_page, _m)); break
                except Exception:
                    pass
            if not _url:
                return ('', {})
        elif _kind == 'nmip':
            _d = _json(_origin + '/cms/home/content?id=' + str(_c['contentId']))
            if str(_d.get('id')) != str(_c['contentId']):
                return ('', {})
            _live = next((x for x in ((_d.get('exdata') or {}).get('lives') or [])
                          if x.get('type') == 1 and x.get('m3u8_url')), None)
            if not _live:
                return ('', {})
            _url = _media(_live['m3u8_url'])
        elif _kind == 'bazhong':
            _d = _json('https://www.bzgd.com/sctv/tv/index/tv.json')
            _r2 = next((x for x in ((_d.get('data') or {}).get('channel') or [])
                        if str(x.get('channelId')) == str(_c['contentId'])), None) if _d.get('rs') == 200 else None
            if not _r2 or not _r2.get('liveUrl'):
                return ('', {})
            _url = _media(_r2['liveUrl'])
        elif _kind == 'dfsx':
            _d = _json('%s/v2/contents/%s' % (_c['apiBase'], _c['contentId']))
            _f = _d.get('fields') or {}
            if str(_d.get('id')) != str(_c['contentId']) or _d.get('type') != 'live' or int(_f.get('live_id') or 0) != int(_c['liveId']):
                return ('', {})
            if _c.get('sourceField') == 'link':
                _url = _media(_f.get('link_url'))
            else:
                _d2 = _json(_c['apiBase'] + '/components', {'Content-Type': 'application/json'},
                            _j.dumps({'lives': [_c['liveId']]}).encode())
                _live = next((x for x in (_d2.get('lives') or [])
                              if int(x.get('id') or 0) == int(_c['liveId']) and x.get('type') == 1), None)
                if not _live or not _live.get('m3u8_url'):
                    return ('', {})
                _url = _media(_live['m3u8_url'])
        elif _kind == 'deyang':
            _d = _json('https://api.deyangnews.cn/cms-api/broadcast/list?mark=tv')
            _r2 = next((x for x in (_d.get('data') or []) if str(x.get('id')) == str(_c['contentId'])), None) \
                if _d.get('code') == 1 and _d.get('status') == 200 else None
            if not _r2 or _r2.get('mark') != 'tv' or _r2.get('videoStatus') != 1:
                return ('', {})
            _url = _media(_r2.get('streamH5'))
        elif _kind == 'panzhihua':
            _cfg = _json('https://www.pzhxinwen.cn/json/config/site.sitejson')
            if _cfg.get('id') != _c['siteId'] or _cfg.get('domain') != 'https://www.pzhxinwen.cn' \
                    or not _re.match(r'^[a-zA-Z0-9]{16,128}$', str(_cfg.get('apiSign') or '')):
                return ('', {})
            _params = {'type': '1', 'siteId': _c['siteId'], 'appId': '', 'userId': '',
                       'currentTimeMillis': str(int(_t.time() / 30) * 30000)}
            _params['signature'] = _h.md5(''.join(sorted(list(_params.values()) + [_cfg['apiSign']])).encode()).hexdigest()
            _d = _json('https://www.pzhxinwen.cn/rftapi/api/rft/getLiveList',
                       {'Content-Type': 'application/x-www-form-urlencoded', 'X-Requested-With': 'XMLHttpRequest'},
                       _ue(_params).encode())
            _r2 = next((x for x in (_d.get('list') or []) if x.get('id') == _c['contentId']), None) \
                if str(_d.get('status')) == '200' else None
            if not _r2 or _r2.get('siteId') != _c['siteId'] or _r2.get('type') != 1 \
                    or _r2.get('status') != 1 or _r2.get('checkedStatus') != 1:
                return ('', {})
            _url = _media(_r2.get('url'))
        elif _kind == 'ziyang':
            _d = _json('https://appmgr.zyrb.com.cn/tvradio/Tvfront/getTvInfo?tv_id=' + str(_c['contentId']))
            _r2 = _d.get('data') if _d.get('code') == 200 else None
            if not _r2 or str(_r2.get('tv_id')) != str(_c['contentId']) or _r2.get('status') != 2:
                return ('', {})
            _url = _media(_r2.get('url'))
        elif _kind == 'neijiang':
            _html = _get(_page)
            _m1 = _re.search(r'<input\b[^>]*id="live_id"[^>]*value="([^"]+)"', _html, _re.I)
            _m2 = _re.search(r'<input\b[^>]*id="live_type"[^>]*value="(\d+)"', _html, _re.I)
            if not _m1 or not _m2 or _m2.group(1) != '107':
                return ('', {})
            _live = _media(_m1.group(1))
            _d = _json(_origin + '/web/video_ajax.php?' + _ue(
                {'live_id': _live, 'live_type': '107', 'aid': '972'}))
            if int(_d.get('ret') or 0) != 1 or int(_d.get('flag') or 0) != 1:
                return ('', {})
            _url = _media(_d.get('content'))
        elif _kind in ('cloud', 'aba'):
            _tenant = _c.get('tenant') if _kind == 'cloud' else 'YzMyMDA='
            _node = _c.get('nodeId') if _kind == 'cloud' else '1504641996442759169'
            _hd = {'tenant': _tenant, 'Content-Type': 'application/json'}
            _api = 'https://cms.sctvcloud.com:37443/api/'
            _d = _json(_api + 'layout/client/nodeClient/node', _hd,
                       _j.dumps({'nodeId': _node}).encode())
            _url = None
            if _d.get('code') == 0:
                for _comp in (_d.get('data') or []):
                    if _comp.get('componentCode') != 'component_tv_radio_live':
                        continue
                    for _grp in ((_comp.get('propValue') or {}).get('children') or []):
                        for _r2 in (_grp.get('dataList') or []):
                            if str(_r2.get('jumpId')) == str(_c['contentId']) and _r2.get('jumpContentType') == 36 and _r2.get('liveStream'):
                                _url = _media(_r2['liveStream'])
            if not _url:
                return ('', {})
            if _kind == 'aba' or _c.get('signed'):
                _cloudcfg = _json(_api + 'content/client/unifiedConfiguration/getUnifiedConfiguration', _hd)
                _url = _sign(_url, _cloudcfg)
        else:
            return ('', {})
        # 主清单调度到节点子清单的台：现取主清单换子清单，签名台给子清单补签
        if _row[0] == 'mytv1' or _kind == 'aba' or _c.get('dispatch'):
            _txt = _get(_url, _mh)
            if not _txt.lstrip().startswith('#EXTM3U'):
                return ('', {})
            _lines = [x.strip() for x in _txt.splitlines()]
            _idx = next((i for i, x in enumerate(_lines) if x.startswith('#EXT-X-STREAM-INF:')), -1)
            _nxt = next((x for x in _lines[_idx + 1:] if x and not x.startswith('#')), '') if _idx >= 0 else ''
            if _nxt:
                _var = _uj(_url, _nxt)
                _vp = _up(_var)
                _dir = _exp.path[:_exp.path.rfind('/') + 1]
                _ok = (_vp.hostname == _exp.hostname and _vp.path.startswith(_dir)) or (
                    (_re.match(r'^[a-z0-9-]+\.100ycdn\.com$', _vp.hostname or '')
                     or _re.match(r'^\d+\.\d+\.\d+\.\d+$', _vp.hostname or ''))
                    and _vp.path.startswith('/' + _exp.hostname + _dir))
                if not _ok:
                    return ('', {})
                _url = _var
                if _cloudcfg and _vp.hostname == _exp.hostname and _vp.path.endswith('.m3u8'):
                    _url = _sign(_url, _cloudcfg)
        return (_url, dict(_mh))
    except Exception:
        return ('', {})

# ---- 广州三路：官网频道接口现取短效签名，清单换 http 交播放器 ----
_gztvCHANNELS = [
    ('3001', '广州综合', '贵州', ('3001', '综合频道')),
    ('3002', '广州新闻', '贵州', ('3002', '新闻频道')),
    ('3003', '广州南国都市4K', '贵州', ('3003', '4K南国都市频道')),
]
def _gztvresolve(local_id):
    import json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _gztvCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    try:
        _req = _u.Request('https://gzbn.gztv.com:7443/media-cloud-manage-app/liveChannel/queryLiveChannelList?type=1',
                          headers={'Accept': 'application/json, text/plain, */*',
                                   'Origin': 'https://huacheng.gz-cmc.com',
                                   'Referer': 'https://huacheng.gz-cmc.com/',
                                   'User-Agent': 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if _d.get('code') != 200:
            return ('', {})
        for _it in (_d.get('data') or []):
            if str(_it.get('code') or '').strip() != _row[3][0]:
                continue
            if str(_it.get('name') or '').strip() not in (_row[3][1], _row[1]):
                continue
            for _raw in (_it.get('url'), _it.get('httpUrl'), _it.get('httpBackUrl')):
                _p = _up(str(_raw or '').strip())
                _q = dict(x.split('=', 1) for x in _p.query.split('&') if '=' in x)
                if (_p.scheme in ('http', 'https') and _p.hostname == 'tencentplaywebsite.gztv.com'
                        and _re.match(r'^/live/[A-Za-z0-9_-]+\.m3u8$', _p.path, _re.I)
                        and _re.match(r'^[A-Fa-f0-9]+$', _q.get('txSecret') or '')
                        and _re.match(r'^[A-Fa-f0-9]+$', _q.get('txTime') or '')):
                    return ('http://' + str(_raw).strip().split('://', 1)[1], {})
        return ('', {})
    except Exception:
        return ('', {})

# ---- 云南：省级官网节目接口现签（都市/康旅优先七彩云端机位），地方台七彩云端目录 ----
_yunnanCHANNELS = [
    ('satellite', '云南卫视', '云南', ('yntv', 'yunnanweishi', '')),
    ('urban', '云南都市', '云南', ('yntv', 'yunnandushi', '677b92b1e4b043c7c6a7171b')),
    ('travel', '云南康旅', '云南', ('yntv', 'yunnangonggong', '677b91e5e4b095eadd68df91')),
    ('lancang', '澜湄国际', '云南', ('yntv', 'yunnanguoji', '')),
    ('lincang', '临沧综合', '云南', ('qicai', '临沧综合', '')),
    ('nujiang', '怒江综合', '云南', ('qicai', '怒江综合', '')),
    ('zhaotong', '昭通综合', '云南', ('qicai', '昭通综合', '')),
]
def _yunnanresolve(local_id):
    import json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urlencode as _ue
    _row = next((r for r in _yunnanCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _kind, _key, _room = _row[3]
    _dl = _t.monotonic() + 8
    _ua = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    def _get(_url, _headers=None, _cap=None):
        _to = _dl - _t.monotonic()
        if _cap:
            _to = min(_to, _cap)
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': _ua}
        _hd.update(_headers or {})
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= 2097152:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(65536)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    def _catalog(_label, _cap=None):
        _q = _ue({'appCode': 'FABU_YUNSHI', 'companyId': 'ysxw', 'userId': 'anonymous',
                  'productId': '7F9A1B14E41B4259A34223A7D744C0DB', 'serviceCode': 'NEWUGC_YUNSHI',
                  'labelName': _label, 'currentPage': '1', 'pageNum': '100'})
        _d = _j.loads(_get('https://cloudxyapi.yntv.cn/api/xy/toc/v1/queryLivePage?' + _q,
                           {'Accept': 'application/json'}, _cap))
        if _d.get('code') != 0 or not isinstance((_d.get('data') or {}).get('results'), list):
            raise ValueError('catalog')
        return _d['data']['results']
    def _stream_of(_roomobj):
        _lives = (_roomobj or {}).get('lives') or []
        _live = next((x for x in _lives if x.get('isShow') is not False
                      and x.get('cameraPositionStatus') == 'live' and x.get('stream')), None) \
            or next((x for x in _lives if x.get('isShow') is not False and x.get('stream')), None)
        if not _live:
            raise ValueError('no live')
        _p = _up(_live['stream'])
        if _p.scheme != 'https' or _p.hostname != 'hwapi.yntv.cn' \
                or not _re.match(r'^/[A-Za-z0-9]{1,32}/[A-Za-z0-9_.-]{1,128}$', _p.path) \
                or not _p.path.endswith('.m3u8'):
            raise ValueError('bad stream')
        return _live['stream']
    def _programme():
        _d = _j.loads(_get('https://yntv-api.yntv.cn/index/jmd/getRq?name=' + _key,
                           {'Accept': 'application/json, text/javascript, */*; q=0.01',
                            'Referer': 'https://www.yntv.cn/live.html', 'Origin': 'https://www.yntv.cn'}))
        _path = _d.get('url') or ''
        if not _re.match(r'^/live/%s/chunks_dvr_range-\d{1,12}-\d{1,6}\.m3u8$' % _key, _path) \
                or not _re.match(r'^[a-f0-9]{32}$', str(_d.get('string') or ''), _re.I) \
                or not float(_d.get('time') or 0) > 0:
            raise ValueError('programme')
        return ('https://tvlive.yntv.cn%s?wsSecret=%s&wsTime=%d' % (_path, _d['string'], int(float(_d['time']))),
                {'Referer': 'https://www.yntv.cn/live.html', 'Origin': 'https://www.yntv.cn', 'User-Agent': _ua})
    try:
        if _kind == 'qicai':
            _rooms = _catalog('地方台')
            _hit = next((x for x in _rooms if x.get('roomName') == _key and x.get('liveStatus') == 'live'), None)
            return (_stream_of(_hit), {})
        if _room:
            try:
                _rooms = _catalog('电视', 3.5)
                _hit = next((x for x in _rooms if x.get('liveRoomId') == _room and x.get('liveStatus') == 'live'), None)
                _url = _stream_of(_hit)
                if not _get(_url, None, 3.5).lstrip().startswith('#EXTM3U'):
                    raise ValueError('probe')
                return (_url, {})
            except Exception:
                pass
        return _programme()
    except Exception:
        return ('', {})

# ---- 陕西：官网频道目录现解（AES-128-CBC，密钥随目录下发） ----
_shaanxiCHANNELS = [
    ('satellite', '陕西卫视', '陕西', 'star'),
    ('news', '陕西新闻资讯频道', '陕西', '1'),
    ('urban', '陕西都市青春频道', '陕西', '2'),
    ('silver', '陕西银龄频道', '陕西', '3'),
    ('qinqiang', '陕西秦腔频道', '陕西', '5'),
    ('sports', '陕西体育休闲频道', '陕西', '7'),
    ('nonglin', '农林卫视', '陕西', 'nl'),
    ('mobile', '陕西移动电视', '陕西', '11'),
]
def _shaanxi_aes128_cbc_decrypt(_data, _key, _iv):
    def _mul(_a, _b):
        _r = 0
        while _b:
            if _b & 1:
                _r ^= _a
            _a = ((_a << 1) ^ (0x1b if _a & 0x80 else 0)) & 0xff
            _b >>= 1
        return _r
    _exp, _log, _x = [0] * 512, [0] * 256, 1
    for _i in range(255):
        _exp[_i] = _x; _log[_x] = _i
        _x = _mul(_x, 3)
    for _i in range(255, 512):
        _exp[_i] = _exp[_i - 255]
    def _inv(_a):
        return 0 if _a == 0 else _exp[255 - _log[_a]]
    _sbox, _isbox = [0] * 256, [0] * 256
    for _i in range(256):
        _v = _inv(_i)
        _s = _v ^ ((_v << 1 | _v >> 7) & 0xff) ^ ((_v << 2 | _v >> 6) & 0xff) \
            ^ ((_v << 3 | _v >> 5) & 0xff) ^ ((_v << 4 | _v >> 4) & 0xff) ^ 0x63
        _sbox[_i] = _s & 0xff
        _isbox[_s & 0xff] = _i
    _w = list(_key)
    _rcon = 1
    while len(_w) < 176:
        _t = _w[-4:]
        if len(_w) % 16 == 0:
            _t = [_sbox[_t[1]] ^ _rcon, _sbox[_t[2]], _sbox[_t[3]], _sbox[_t[0]]]
            _rcon = _mul(_rcon, 2)
        for _b in _t:
            _w.append(_w[-16] ^ _b)
    def _block(_blk):
        _s = list(_blk)
        def _addrk(_rnd):
            for _i in range(16):
                _s[_i] ^= _w[_rnd * 16 + _i]
        def _invshift():
            _o = _s[:]
            for _r in range(4):
                for _c in range(4):
                    _s[_c * 4 + _r] = _o[((_c - _r) % 4) * 4 + _r]
        def _invmix():
            for _c in range(4):
                _a = _s[_c * 4:_c * 4 + 4]
                _s[_c * 4 + 0] = _mul(_a[0], 14) ^ _mul(_a[1], 11) ^ _mul(_a[2], 13) ^ _mul(_a[3], 9)
                _s[_c * 4 + 1] = _mul(_a[0], 9) ^ _mul(_a[1], 14) ^ _mul(_a[2], 11) ^ _mul(_a[3], 13)
                _s[_c * 4 + 2] = _mul(_a[0], 13) ^ _mul(_a[1], 9) ^ _mul(_a[2], 14) ^ _mul(_a[3], 11)
                _s[_c * 4 + 3] = _mul(_a[0], 11) ^ _mul(_a[1], 13) ^ _mul(_a[2], 9) ^ _mul(_a[3], 14)
        _addrk(10)
        for _rnd in range(9, 0, -1):
            _invshift()
            for _i in range(16):
                _s[_i] = _isbox[_s[_i]]
            _addrk(_rnd)
            _invmix()
        _invshift()
        for _i in range(16):
            _s[_i] = _isbox[_s[_i]]
        _addrk(0)
        return bytes(_s)
    _out, _prev = b'', bytes(_iv)
    for _i in range(0, len(_data) - 15, 16):
        _blk = _data[_i:_i + 16]
        _dec = _block(_blk)
        _out += bytes(_dec[_k] ^ _prev[_k] for _k in range(16))
        _prev = _blk
    return _out
_shaanxi_table_cache = [0, None]


def _shaanxiresolve(local_id):
    import base64 as _b64, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _shaanxiCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    # 频道表缓存5分钟；现抓失败回旧表，绝不挂死
    if _shaanxi_table_cache[1] is not None and _t.time() - _shaanxi_table_cache[0] < 300:
        _d = _shaanxi_table_cache[1]
        _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
        _p = _up(_url)
        if _p.scheme in ('http', 'https') and _p.hostname == 'stream.snrtv.com' \
                and _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
            return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
    try:
        _req = _u.Request('https://toutiao.cnwest.com/static/v1/group/stream.js',
                          headers={'Accept': '*/*', 'Referer': 'http://live.snrtv.com/',
                                   'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'})
        with _u.urlopen(_req, timeout=6) as _r:
            _txt = _r.read(1048576).decode('utf-8', 'replace')
        _tv = _re.search(r'\bvar\s+sTV\s*=\s*"([A-Za-z0-9+/=]+)"', _txt)
        _radio = _re.search(r'\bvar\s+sRadio\s*=\s*"([A-Za-z0-9+/=]+)"', _txt)
        if not _tv or not _radio or len(_tv.group(1)) < 32 or len(_radio.group(1)) < 16:
            return ('', {})
        _plain = _shaanxi_aes128_cbc_decrypt(_b64.b64decode(_tv.group(1)[16:]),
                                             _tv.group(1)[:16].encode(), _radio.group(1)[:16].encode())
        _d = _j.loads(_plain.rstrip(b'\x00').decode('utf-8'))
        _shaanxi_table_cache[0] = _t.time()
        _shaanxi_table_cache[1] = _d
        _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
        _p = _up(_url)
        if _p.scheme not in ('http', 'https') or _p.hostname != 'stream.snrtv.com' \
                or not _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
            return ('', {})
        # 清单地址带秒级参数，避开 CDN 个别卡住的节点分配
        return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
    except Exception:
        _d = _shaanxi_table_cache[1]
        if _d is not None:
            _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
            _p = _up(_url)
            if _p.scheme in ('http', 'https') and _p.hostname == 'stream.snrtv.com' \
                    and _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
                return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
        return ('', {})

# ---- 甘肃：官网频道接口现取 ----
_gansuCHANNELS = [
    ('1', '甘肃卫视', '甘肃', ('1', '甘肃卫视')),
    ('2', '甘肃文化影视', '甘肃', ('2', '文化影视')),
    ('3', '甘肃移动电视', '甘肃', ('3', '移动电视')),
    ('4', '甘肃少儿', '甘肃', ('4', '少儿频道')),
    ('5', '甘肃科教', '甘肃', ('5', '科教频道')),
    ('6', '甘肃公共应急', '甘肃', ('6', '公共应急')),
]
def _gansuresolve(local_id):
    import json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _gansuCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    try:
        _req = _u.Request('https://app-api.gstv.com.cn/gs/liveRoomConfig/getTvBroadcastLiveList',
                          data=_j.dumps({'type': 1}).encode(),
                          headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                                   'Accept': 'application/json, text/plain, */*',
                                   'Content-Type': 'application/json',
                                   'Origin': 'https://www.gstv.com.cn', 'Referer': 'https://www.gstv.com.cn/'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if str(_d.get('code')) != '200' or _d.get('success') is False:
            return ('', {})
        _hits = [x for x in (_d.get('data') or []) if str(x.get('id')) == _row[3][0]]
        if len(_hits) != 1:
            return ('', {})
        _it = _hits[0]
        if int(_it.get('type') or 0) != 1 or int(_it.get('shelfStatus') or 0) != 1 \
                or str(_it.get('liveTitle') or '').strip() != _row[3][1]:
            return ('', {})
        _url = str(_it.get('liveUrl') or '')
        _p = _up(_url)
        if _p.scheme != 'https' or _p.hostname != 'live.gstv.com.cn' \
                or not _re.match(r'^/live/[a-z0-9_-]+\.m3u8$', _p.path, _re.I):
            return ('', {})
        return (_url, {'Origin': 'https://www.gstv.com.cn', 'Referer': 'https://www.gstv.com.cn/'})
    except Exception:
        return ('', {})

# ---- 青海：省台云直播平台现签，格尔木/海东地方台 App 目录现取 ----
_qinghaiCHANNELS = [
    ('qhws', '青海卫视', '青海', ('qhbtv', '786181204964564992', 'qhws')),
    ('amdo', '安多卫视', '青海', ('qhtb', '824587377543962624', 'qhzyds')),
    ('qhsh', '青海经济生活', '青海', ('qhbtv', '786227316454875136', 'qhsh')),
    ('qhds', '青海都市', '青海', ('qhbtv', '786227009616371712', 'qhds')),
    ('geermu', '格尔木新闻综合', '青海', ('local', 'https://grmapp.geermurmt.cn/tenma01ds_tvradio/Apphome/home?channel_id=&channel_type=1',
        '新闻综合', 'xwzh', 'miku-live-hls-gemwkl-tv.geermurmt.cn', '/gemwkl-tv/xwzh.m3u8',
        'https://miku-live-hls-gemwkl-tv.geermurmt.cn/gemwkl-tv/xwzh.m3u8?sign=bd290c67d513b07aa49842b8aedd02c2&t=1876791311')),
    ('haidong', '海东综合频道', '青海', ('local', 'https://hdapp.hdhhy.cn/tenma01ds_tvradio/Apphome/home?channel_id=&channel_type=1',
        '海东综合频道', 'zhds', 'hls-hdapp.hdhhy.cn', '/ashh-tv/zhds.m3u8',
        'https://hls-hdapp.hdhhy.cn/ashh-tv/zhds.m3u8?sign=26c873e6e3d94ba02aa78c0fbf326dfd&t=1886228277')),
]
def _qinghairesolve(local_id):
    import hashlib as _h, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urlencode as _ue
    _row = next((r for r in _qinghaiCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _ua = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    def _getj(_url, _headers):
        _hd = {'Accept': 'application/json, text/html, */*', 'User-Agent': _ua}
        _hd.update(_headers)
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=6) as _r:
            return _j.loads(_r.read(1048576).decode('utf-8', 'replace'))
    try:
        _p = _row[3]
        if _p[0] == 'local':
            try:
                _d = _getj(_p[1], {})
                _hits = [x for x in ((_d.get('data') or {}).get('channel_info') or [])
                         if int(x.get('id') or 0) == 1 and int(x.get('channel_type') or 0) == 1
                         and x.get('name') == _p[2] and x.get('stream_key') == _p[3]]
                if _d.get('code') != 200 or len(_hits) != 1:
                    raise ValueError('local')
                _url = str(_hits[0].get('m3u8') or '')
                _up2 = _up(_url)
                if _up2.scheme != 'https' or _up2.hostname != _p[4] or _up2.path != _p[5]:
                    raise ValueError('local url')
                return (_url, {})
            except Exception:
                return (_p[6], {})
        _api = 'https://mapi.qhbtv.com.cn/cloudlive-manage-mapi/api/topic/detail'
        if _p[0] == 'qhbtv':
            _sec = str(int(_t.time()))
            _sign = list(_h.md5(('1075' + _sec).encode()).hexdigest())
            for _at, _from in ((0, 0), (7, 2), (14, 4), (21, 6), (30, 8)):
                _sign[_at:_at + 2] = list(_sec[_from:_from + 2])
            _url = _api + '?' + _ue({'id': _p[1], 'company_id': '1075', 'signature': ''.join(_sign)})
            _hd = {'Referer': 'https://h5.qhbtv.com.cn/front-cloudlive-manage-h5/index.html',
                   'Origin': 'https://h5.qhbtv.com.cn'}
        else:
            _url = _api + '?' + _ue({'id': _p[1], 'tenant_id': '0', 'app_secret': '069486993db4acc22c846557c8880d9a'})
            _hd = {'Referer': 'https://www.qhtb.cn/zy/onlin/onlin_tv/', 'Origin': 'https://www.qhtb.cn'}
        _d = _getj(_url, _hd)
        if _d.get('error_code') is not None and int(_d.get('error_code') or 0) != 200:
            return ('', {})
        for _cam in (_d.get('topic_camera') or []):
            for _st in (_cam.get('streams') or []):
                _raw = str(_st.get('hls') or '')
                _up2 = _up(_raw)
                _m = _re.match(r'^/([a-z0-9]{1,32})/[a-z0-9]{1,16}/live\.m3u8$', _up2.path)
                _q = dict(x.split('=', 1) for x in _up2.query.split('&') if '=' in x)
                if _up2.scheme == 'https' and _up2.hostname == 'live.qhbtv.com.cn' and _m \
                        and _m.group(1) == _p[2] \
                        and _re.match(r'^[0-9a-f]{32}$', _q.get('encrypt') or '', _re.I) \
                        and _re.match(r'^\d{9,11}$', _q.get('timestamp') or ''):
                    return (_raw, {})
        return ('', {})
    except Exception:
        return ('', {})

# ---- 宁夏：官方固定入口直连；两域名按出口放行情况现探选一 ----
_ningxiaCHANNELS = [
    ('nxws', '宁夏卫视', '宁夏', 'nxws1M.m3u8'),
    ('nxgg', '宁夏公共', '宁夏', 'nxgg1M.m3u8'),
    ('nxwl', '宁夏文旅', '宁夏', 'nxwl1M.m3u8'),
]
def _ningxiaresolve(local_id):
    import time as _t, urllib.request as _u, urllib.error as _ue2
    from urllib.parse import urlparse as _up
    _row = next((r for r in _ningxiaCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _hosts = ('hls.nxhhy.cn', 'hls.ningxiahuangheyun.com')
    _ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
    class _NoRedirect(_u.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    _opener = _u.build_opener(_NoRedirect)
    _dl = _t.monotonic() + 8
    for _host in _hosts:
        _entry = 'https://%s/live/nxws1M.m3u8' % _host
        try:
            _to = min(3.0, _dl - _t.monotonic())
            if _to <= 0.1:
                break
            with _opener.open(_u.Request(_entry, headers={'User-Agent': _ua}), timeout=_to) as _r:
                _r.read(4096)
        except _ue2.HTTPError as _e:
            _loc = _e.headers.get('Location') or ''
            _lp = _up(_loc)
            if 300 <= _e.code < 400 and _lp.hostname == _host and _lp.path.startswith('/live/'):
                return ('https://%s/live/%s' % (_host, _row[3]), {})
        except Exception:
            pass
    return ('https://%s/live/%s' % (_hosts[0], _row[3]), {})

# ---- 西藏：App 频道接口现取签名地址 ----
_xizangCHANNELS = [
    ('satellite', '西藏卫视', '西藏', 'OlyL20211012170000000CH00000029'),
    ('tibetan', '西藏藏语卫视', '西藏', 'OlyL20211126142400000CH00000012'),
    ('film', '西藏影视文化', '西藏', 'OlyL20211012175000000CH00000031'),
]
def _xizangresolve(local_id):
    import json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up, urlencode as _ue
    _row = next((r for r in _xizangCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    try:
        _req = _u.Request('https://api.vtibet.cn/xizangmobileinf/rest/xz/cardgroups',
                          data=_ue({'json': _j.dumps({'cardgroups': 'LIVECAST'})}).encode(),
                          headers={'Accept': 'application/json, text/javascript, */*; q=0.01',
                                   'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                                   'Origin': 'https://www.zhufengyunxz.cn',
                                   'Referer': 'https://www.zhufengyunxz.cn/',
                                   'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(262144).decode('utf-8', 'replace'))
        if _d.get('succeed') != 1 or _d.get('error_code') != 0:
            return ('', {})
        _cards = [c for _g in (_d.get('cardgroups') or []) for c in (_g.get('cards') or [])]
        _hits = [c for c in _cards if c.get('id') == _row[3]]
        if len(_hits) != 1:
            return ('', {})
        _raw = str(((_hits[0].get('video') or {}).get('url')) or '')
        _p = _up(_raw)
        _q = dict(x.split('=', 1) for x in _p.query.split('&') if '=' in x)
        if _p.scheme != 'https' or _p.hostname != 'tv.vtibet.cn' \
                or not _re.match(r'^/live/[A-Za-z0-9._-]{1,96}\.m3u8$', _p.path) \
                or not _re.match(r'^[a-f0-9]{32}$', _q.get('secret') or '', _re.I) \
                or not _re.match(r'^[a-f0-9]{8}$', _q.get('time') or '', _re.I):
            return ('', {})
        return (_raw, {})
    except Exception:
        return ('', {})

# ---- 内蒙古：官网加密频道接口现取（XXTEA） ----
_nmtvCHANNELS = [
    ('satellite', '内蒙古卫视', '内蒙古', (3621481, '内蒙古卫视', 'http://play1-qk.nmtv.cn/live/1769652018126032.m3u8')),
    ('mongolian-satellite', '内蒙古蒙古语卫视', '内蒙古', (2315, '内蒙古蒙古语卫视', '')),
    ('news', '内蒙古新闻综合', '内蒙古', (2316, '新闻综合', '')),
    ('economy', '内蒙古经济生活', '内蒙古', (2317, '经济生活', '')),
    ('kids', '内蒙古少儿', '内蒙古', (2318, '少儿频道', '')),
    ('culture', '内蒙古文体娱乐', '内蒙古', (2319, '文体娱乐', '')),
    ('agriculture', '内蒙古农牧', '内蒙古', (2320, '农牧频道', '')),
    ('mongolian-culture', '内蒙古蒙古语文化频道', '内蒙古', (2321, '内蒙古蒙古语文化频道', 'http://play1-qk.nmtv.cn/live/1769652109096027.m3u8')),
    ('hohhot', '呼和浩特', '内蒙古', (2331, '呼和浩特', '')),
    ('baotou', '包头', '内蒙古', (2358, '包头', '')),
    ('wuhai', '乌海', '内蒙古', (2355, '乌海', '')),
    ('chifeng', '赤峰', '内蒙古', (2351, '赤峰', '')),
    ('hulunbuir', '呼伦贝尔', '内蒙古', (2356, '呼伦贝尔', '')),
    ('hinggan', '兴安盟', '内蒙古', (2357, '兴安盟', '')),
    ('tongliao', '通辽', '内蒙古', (2353, '通辽', '')),
    ('xilingol', '锡林郭勒', '内蒙古', (2346, '锡林郭勒', '')),
    ('ulanqab', '乌兰察布', '内蒙古', (2354, '乌兰察布', '')),
    ('ordos', '鄂尔多斯', '内蒙古', (2349, '鄂尔多斯', '')),
    ('bayannur', '巴彦淖尔', '内蒙古', (2348, '巴彦淖尔', '')),
    ('alxa', '阿拉善', '内蒙古', (2347, '阿拉善', '')),
]
def _nmtv_xxtea(_data, _key, _encrypt):
    _M = 0xffffffff
    def _words(_bs, _incl):
        _n = (_bs.__len__() + 3) // 4
        _w = [0] * (_n + 1 if _incl else _n)
        for _i, _b in enumerate(_bs):
            _w[_i >> 2] |= _b << ((_i & 3) << 3)
        if _incl:
            _w[_n] = len(_bs)
        return _w
    def _bytes(_w, _incl):
        _size = len(_w) * 4
        if _incl:
            _exp = _w[-1]
            _size -= 4
            if _exp < _size - 3 or _exp > _size:
                raise ValueError('xxtea')
            _size = _exp
        return bytes((_w[_i >> 2] >> ((_i & 3) << 3)) & 0xff for _i in range(_size))
    if not _data:
        return _data
    _w = _words(_data, _encrypt)
    _k = (_words(_key, False) + [0, 0, 0, 0])[:4]
    _last = len(_w) - 1
    _delta = 0x9e3779b9
    def _mix(_z, _y, _sum, _pos, _e):
        return (((( _z >> 5 ^ (_y << 2) & _M) + (_y >> 3 ^ (_z << 4) & _M)) & _M)
                ^ (((_sum ^ _y) + (_k[(_pos & 3) ^ _e] ^ _z)) & _M)) & _M
    if _encrypt:
        _y, _z, _sum = _w[0], _w[_last], 0
        for _ in range(6 + 52 // len(_w)):
            _sum = (_sum + _delta) & _M
            _e = (_sum >> 2) & 3
            for _pos in range(_last):
                _y = _w[_pos + 1]
                _z = _w[_pos] = (_w[_pos] + _mix(_z, _y, _sum, _pos, _e)) & _M
            _y = _w[0]
            _z = _w[_last] = (_w[_last] + _mix(_z, _y, _sum, _last, _e)) & _M
    else:
        _y, _z = _w[0], _w[_last]
        _sum = ((6 + 52 // len(_w)) * _delta) & _M
        while _sum:
            _e = (_sum >> 2) & 3
            for _pos in range(_last, 0, -1):
                _z = _w[_pos - 1]
                _y = _w[_pos] = (_w[_pos] - _mix(_z, _y, _sum, _pos, _e)) & _M
            _z = _w[_last]
            _y = _w[0] = (_w[0] - _mix(_z, _y, _sum, 0, _e)) & _M
            _sum = (_sum - _delta) & _M
    return _bytes(_w, not _encrypt)
def _nmtvresolve(local_id):
    import base64 as _b64, json as _j, re as _re, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _nmtvCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _uid, _raw_name, _fallback = _row[3]
    _key = '5b28bae827e651b3'.encode()
    try:
        _body = _b64.b64encode(_nmtv_xxtea(_j.dumps({'type': 1, 'size': 100}).encode(), _key, True))
        _req = _u.Request('https://api-bt.nmtv.cn/broadcast/list', data=_body,
                          headers={'Accept': 'application/json', 'Client-Type': 'web',
                                   'Content-Type': 'application/json',
                                   'Origin': 'https://www.nmtv.cn', 'Referer': 'https://www.nmtv.cn/liveTv'})
        with _u.urlopen(_req, timeout=6) as _r:
            _env = _j.loads(_r.read(2097152).decode('utf-8', 'replace'))
        if isinstance(_env, str):
            _env = _j.loads(_nmtv_xxtea(_b64.b64decode(_env), _key, False).decode('utf-8'))
        if not isinstance(_env, dict) or _env.get('code') != 0 or not isinstance(_env.get('data'), list):
            raise ValueError('envelope')
        _hit = next((x for x in _env['data'] if int(x.get('id') or 0) == _uid
                     and str(x.get('title') or '').strip() == _raw_name), None)
        if not _hit:
            _by_name = [x for x in _env['data'] if str(x.get('title') or '').strip() == _raw_name]
            _hit = _by_name[0] if len(_by_name) == 1 else None
        _stream = ''
        if _hit:
            for _v in ((_hit.get('data') or {}).get('streamUrl'), _hit.get('streamUrl'), _hit.get('url')):
                if isinstance(_v, str) and _v.strip():
                    _stream = _v.strip(); break
        if not _stream:
            raise ValueError('no stream')
        _p = _up(_stream)
        _ok = (_p.hostname == 'play1-qk.nmtv.cn' and _p.scheme == 'http') or \
              (_p.hostname in ('play1-qk.nmtv.cn', 'livestream-bt.nmtv.cn') and _p.scheme == 'https')
        if not _ok or _p.port or not _re.match(r'^/(live|nmtv)/[A-Za-z0-9_./-]+$', _p.path) \
                or not _p.path.lower().endswith('.m3u8'):
            raise ValueError('bad url')
        if _p.hostname == 'livestream-bt.nmtv.cn' and _p.path not in ('/nmtv/%dgeneral.m3u8' % _uid, '/nmtv/%sgeneral.m3u8' % (_hit.get('id') if _hit else '')):
            raise ValueError('mismatch')
        return (_stream, {'Referer': 'https://www.nmtv.cn/'})
    except Exception:
        if _fallback:
            return (_fallback, {'Referer': 'https://www.nmtv.cn/'})
        return ('', {})

# ---- 新疆：官网页面签名材料现解析（混淆字符串表静态还原，不执行官网代码）+ RSA 签名取频道表 ----
_xinjiangCHANNELS = [
    ('xjtv-1', '新疆卫视', '新疆', ('1', 'XJTV-1', '/xjtv1/xjtv1stream.m3u8')),
    ('xjtv-2', '维吾尔语新闻综合', '新疆', ('3', 'XJTV-2', '/xjtv2/xjtv2stream.m3u8')),
    ('xjtv-3', '哈萨克语新闻综合', '新疆', ('4', 'XJTV-3', '/xjtv3/xjtv3stream.m3u8')),
    ('xjtv-4', '新疆汉语综艺', '新疆', ('16', 'XJTV-4', '/xjtv4/xjtv4stream.m3u8')),
    ('xjtv-5', '维吾尔语影视', '新疆', ('17', 'XJTV-5', '/xjtv5/xjtv5stream.m3u8')),
    ('xjtv-7', '新疆体育健康', '新疆', ('21', 'XJTV-7', '/xjtv10/xjtv10stream.m3u8')),
    ('xjtv-8', '新疆少儿', '新疆', ('23', 'XJTV-8', '/xjtv12/xjtv12stream.m3u8')),
]
def _xinjiang_unescape(_raw):
    _esc = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '0': '\0'}
    _out, _i = '', 0
    while _i < len(_raw):
        _ch = _raw[_i]
        if _ch != '\\':
            _out += _ch; _i += 1; continue
        _i += 1
        if _i >= len(_raw):
            return None
        _n = _raw[_i]
        if _n in ('u', 'x'):
            _w = 4 if _n == 'u' else 2
            _hex = _raw[_i + 1:_i + 1 + _w]
            try:
                _out += chr(int(_hex, 16))
            except Exception:
                return None
            _i += 1 + _w; continue
        if _n == '\n':
            _i += 1; continue
        if _n == '\r':
            _i += 2 if _i + 1 < len(_raw) and _raw[_i + 1] == '\n' else 1; continue
        _out += _esc.get(_n, _n); _i += 1
    return _out
def _xinjiang_parse_array(_text):
    import re as _re
    _item = _re.compile(r'\s*(?:"((?:\\.|[^"\\])*)"|\'((?:\\.|[^\'\\])*)\'|`((?:\\.|[^`\\])*)`'
                        r'|(-?(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?))|(true|false|null))')
    _at, _vals = 0, []
    def _skip():
        nonlocal _at
        while _at < len(_text) and _text[_at].isspace():
            _at += 1
    _skip()
    if _at >= len(_text) or _text[_at] != '[':
        return None
    _at += 1; _skip()
    if _at < len(_text) and _text[_at] == ']':
        _at += 1; _skip()
        return _vals if _at == len(_text) else None
    while True:
        _m = _item.match(_text, _at)
        if not _m or _m.start() != _at:
            return None
        _at = _m.end()
        _lit = _m.group(1) if _m.group(1) is not None else (_m.group(2) if _m.group(2) is not None else _m.group(3))
        if _lit is not None:
            if _m.group(3) is not None and '${' in _lit:
                return None
            _v = _xinjiang_unescape(_lit)
            if _v is None:
                return None
            _vals.append(_v)
        elif _m.group(4) is not None:
            _s = _m.group(4)
            _vals.append(int(_s, 16) if _s.lower().lstrip('-').startswith('0x') else float(_s))
        else:
            _vals.append({'true': True, 'false': False, 'null': None}[_m.group(5)])
        _skip()
        if _at < len(_text) and _text[_at] == ',':
            _at += 1; _skip()
            if _at < len(_text) and _text[_at] == ']':
                _at += 1; _skip()
                return _vals if _at == len(_text) else None
            continue
        if _at < len(_text) and _text[_at] == ']':
            _at += 1; _skip()
            return _vals if _at == len(_text) else None
        return None
def _xinjiang_eval_arith(_src):
    import ast as _ast, math as _math
    def _ev(_node):
        if isinstance(_node, _ast.Expression):
            return _ev(_node.body)
        if isinstance(_node, _ast.Constant) and isinstance(_node.value, (int, float)):
            return float(_node.value)
        if isinstance(_node, _ast.Name) and _node.id == 'NaN':
            return float('nan')
        if isinstance(_node, _ast.UnaryOp) and isinstance(_node.op, (_ast.UAdd, _ast.USub)):
            _v = _ev(_node.operand)
            return _v if isinstance(_node.op, _ast.UAdd) else -_v
        if isinstance(_node, _ast.BinOp) and isinstance(_node.op, (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div)):
            _a, _b = _ev(_node.left), _ev(_node.right)
            if isinstance(_node.op, _ast.Add):
                return _a + _b
            if isinstance(_node.op, _ast.Sub):
                return _a - _b
            if isinstance(_node.op, _ast.Mult):
                return _a * _b
            if _b == 0:
                return float('nan') if _a == 0 or _math.isnan(_a) else (_math.copysign(float('inf'), _a * (1 if _b >= 0 else -1)))
            return _a / _b
        raise ValueError('arith')
    if not _xinjiang_re_ok(_src):
        raise ValueError('arith chars')
    return _ev(_ast.parse(_src, mode='eval'))
def _xinjiang_re_ok(_src):
    import re as _re
    return bool(_re.fullmatch(r'[\s()+\-*/0-9.NaN]+', _src or ''))
def _xinjiang_extract(_bundle, _date):
    import json as _j, re as _re
    _id = r'[A-Za-z_$][\w$]*'
    _pk = _re.search(r'-----BEGIN PUBLIC KEY-----\r?\n(?:[A-Za-z0-9+/=]{1,80}\r?\n)+-----END PUBLIC KEY-----', _bundle)
    if not _pk:
        raise ValueError('no public key')
    _arr_re = _re.compile(r'function\s+(%s)\(\)\{const\s+(%s)=(\[[\s\S]*?\]);return\s+\1=function\(\)\{return\s+\2\},\1\(\)\}' % (_id, _id))
    for _m in _arr_re.finditer(_bundle):
        _vals = _xinjiang_parse_array(_m.group(3))
        if not _vals or 'date' not in _vals or 'random_string' not in _vals or 'random_number' not in _vals:
            continue
        _arr_name = _m.group(1)
        _dec_re = _re.compile(
            r'function\s+(%s)\((%s)(?:,[^)]*)?\)\{(?:return\s+\2=\2-(\d+),%s\(\)\[\2\]'
            r'|const\s+(%s)=%s\(\);return\s+\1=function\((%s)(?:,[^)]*)?\)\{return\s+\5=\5-(\d+),\4\[\5\]\},\1\([^)]*\))'
            % (_id, _id, _re.escape(_arr_name), _id, _re.escape(_arr_name), _id))
        _dec = _dec_re.search(_bundle)
        if not _dec:
            continue
        _dec_name = _dec.group(1)
        _offset = int(_dec.group(3) or _dec.group(6))
        _names = {_dec_name}
        for _a in _re.finditer(r'(?:const|let|var)\s+(%s)=(%s)[,;]' % (_id, _id), _bundle):
            if _a.group(2) == _dec_name:
                _names.add(_a.group(1))
        _check_re = _re.compile(
            r'\(function\((%s),(%s)\)\{const\s+(%s)=(%s),(%s)=\1\(\);'
            r'(?:for\(;;\)|while\(!!\[\]\))\{?try\{if\(([\s\S]*?)\)break;'
            r'(%s)\.push\(\7\.shift\(\)\)\}catch\((%s)\)\{\7\.push\(\7\.shift\(\)\)\}\}\}\)'
            r'\((%s),(-?\d+(?:\.\d+)?)\)' % (_id, _id, _id, _id, _id, _id, _id, _id))
        _solved = None
        for _c in _check_re.finditer(_bundle):
            if _c.group(4) != _dec_name or (_c.group(8) != _arr_name and _c.group(9) != _arr_name):
                continue
            _expr = _re.sub(r'[=!]==?\s*[A-Za-z_$][\w$]*\s*$', '', _c.group(6))
            _target = float(_c.group(10))
            _n = len(_vals)
            for _rot in range(_n + 1):
                def _decode(_idx, _rot=_rot):
                    _pos = _idx - _offset
                    return _vals[(_pos + _rot) % _n] if 0 <= _pos < _n else None
                def _sub(_mm):
                    _v = _decode(int(_mm.group(1)))
                    _pm = _re.match(r'\s*[+-]?(\d+)', str(_v)) if _v is not None else None
                    return str(int(_pm.group(0))) if _pm else 'NaN'
                _folded = _re.sub(r'parseInt\(\s*%s\s*\(\s*(\d+)\s*\)\s*\)' % _id, _sub, _expr)
                try:
                    if _xinjiang_eval_arith(_folded) == _target:
                        _solved = _decode
                        break
                except Exception:
                    pass
            if _solved:
                break
        if not _solved:
            continue
        _start = max(0, _m.start() - 40000)
        _block = _bundle[_start:_m.end() + 40000]
        _call = '|'.join(_re.escape(x) for x in _names)
        _assign_re = _re.compile(
            r'(%s)(?:\.(%s)|\[(%s)\((\d+)\)\])=(?:"((?:\\.|[^"\\])*)"|(%s)\((\d+)\)|(-?\d+))'
            % (_id, _id, _call, _call))
        def _assign_sub(_mm):
            _key = _solved(int(_mm.group(4))) if _mm.group(3) else _mm.group(2)
            if _key not in ('date', 'random_string', 'random_number'):
                return _mm.group(0)
            if _mm.group(5) is not None:
                return '%s.%s=%s' % (_mm.group(1), _key, _j.dumps(_mm.group(5)))
            if _mm.group(6):
                _v = _solved(int(_mm.group(7)))
                return '%s.%s=%s' % (_mm.group(1), _key, _j.dumps(_v)) if isinstance(_v, str) else _mm.group(0)
            return '%s.%s=%s' % (_mm.group(1), _key, _mm.group(8))
        _block = _assign_re.sub(_assign_sub, _block)
        _entry_re = _re.compile(
            r'(%s)(?:\.(date|random_string|random_number)|\["(date|random_string|random_number)"\])'
            r'=(?:"((?:\\.|[^"\\])*)"|(\d+))' % _id)
        _records, _configs = {}, []
        def _flush(_rec):
            if not _rec:
                return
            _d, _tok, _num = _rec.get('date'), _rec.get('random_string'), _rec.get('random_number')
            if _d and _re.match(r'^\d{4}-\d{2}-\d{2}$', _d) and _tok and _re.match(r'^[A-Za-z0-9]+$', _tok) \
                    and _tok != _d and isinstance(_num, int) and _num >= 0:
                _configs.append({'date': _d, 'random_string': _tok, 'random_number': _num})
        for _e in _entry_re.finditer(_block):
            _name = _e.group(1)
            _key = _e.group(2) or _e.group(3)
            if _key == 'date':
                _flush(_records.get(_name))
                _records[_name] = {'date': _e.group(4)}
                continue
            _rec = _records.setdefault(_name, {})
            _rec[_key] = _e.group(4) if _key == 'random_string' else int(_e.group(5))
        for _rec in _records.values():
            _flush(_rec)
        for _cfg in _configs:
            if _cfg['date'] == _date and len(_cfg['random_string']) >= 32 \
                    and _cfg['random_number'] < len(_cfg['random_string']):
                _cfg['public_key'] = _pk.group(0)
                return _cfg
    raise ValueError('no signing config')
def _xinjiang_rsa_encrypt_b64(_pem, _msg):
    import base64 as _b64, os as _os
    _der = _b64.b64decode(''.join(x.strip() for x in _pem.splitlines() if x and '-----' not in x))
    def _read_len(_b, _i):
        _n = _b[_i]; _i += 1
        if _n < 128:
            return _n, _i
        _k = _n & 127
        return int.from_bytes(_b[_i:_i + _k], 'big'), _i + _k
    def _read_tlv(_b, _i):
        _tag = _b[_i]; _i += 1
        _ln, _i = _read_len(_b, _i)
        return _tag, _b[_i:_i + _ln], _i + _ln
    _tag, _spki, _ = _read_tlv(_der, 0)
    _tag, _alg, _i = _read_tlv(_spki, 0)
    _tag, _bits, _i = _read_tlv(_spki, _i)
    _tag, _rsaseq, _ = _read_tlv(_bits[1:], 0)
    _tag, _mod_b, _i = _read_tlv(_rsaseq, 0)
    _tag, _exp_b, _i = _read_tlv(_rsaseq, _i)
    _mod = int.from_bytes(_mod_b, 'big')
    _exp = int.from_bytes(_exp_b, 'big')
    _k = (_mod.bit_length() + 7) // 8
    _ps_len = _k - len(_msg) - 3
    if _ps_len < 8:
        raise ValueError('rsa msg')
    _ps = b''
    while len(_ps) < _ps_len:
        _ps += bytes(x for x in _os.urandom(_ps_len * 2) if x)
    _em = b'\x00\x02' + _ps[:_ps_len] + b'\x00' + _msg
    _ct = pow(int.from_bytes(_em, 'big'), _exp, _mod).to_bytes(_k, 'big')
    return _b64.b64encode(_ct).decode()
def _xinjiangresolve_once(local_id, _dl=None):
    import hashlib as _h, json as _j, random as _rnd, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urljoin as _uj, urlencode as _ue
    _row = next((r for r in _xinjiangCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _cid, _call, _path = _row[3]
    _page = 'https://www.xjtvs.com.cn/column/tv/434'
    _ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    if _dl is None:
        _dl = _t.monotonic() + 20
    def _get(_url, _headers=None, _cap=4194304):
        _to = _dl - _t.monotonic()
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': _ua}
        _hd.update(_headers or {})
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= _cap:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(262144)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    try:
        _date = _t.strftime('%Y-%m-%d', _t.gmtime(_t.time() + 28800))
        _cache = getattr(_xinjiangresolve_once, '_cache', None)
        if not _cache or _cache.get('date') != _date or _cache.get('exp', 0) < _t.time():
            _html = _get(_page)
            _scripts = []
            for _src in _re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', _html, _re.I):
                _abs = _uj(_page, _src)
                _sp = _up(_abs)
                if _sp.scheme == 'https' and _sp.hostname == 'www.xjtvs.com.cn' \
                        and _re.match(r'^/_nuxt/[A-Za-z0-9_-]+\.js$', _sp.path) and _abs not in _scripts:
                    _scripts.append(_abs)
            _material = None
            for _surl in _scripts[:32]:
                try:
                    _bundle = _get(_surl)
                    if 'TVChannelList' not in _bundle or 'BEGIN PUBLIC KEY' not in _bundle:
                        continue
                    _material = _xinjiang_extract(_bundle, _date)
                except Exception:
                    continue
                if _material:
                    break
            if not _material:
                return ('', {})
            _cache = {'date': _date, 'material': _material, 'exp': _t.time() + 21600}
            _xinjiangresolve_once._cache = _cache
        _mat = _cache['material']
        _stamp_d = _j.loads(_get('https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true'))
        _stamp = str(_stamp_d.get('data') or '')
        if not _re.match(r'^\d{10,16}$', _stamp):
            return ('', {})
        _now_ms = int(_t.time() * 1000)
        def _b36(_n):
            _digs = '0123456789abcdefghijklmnopqrstuvwxyz'
            _s = ''
            while _n:
                _s = _digs[_n % 36] + _s; _n //= 36
            return _s or '0'
        _guid = _b36(_now_ms) + '-' + ''.join(_rnd.choice('0123456789abcdefghijklmnopqrstuvwxyz') for _ in range(7))
        _sign_guid = _guid[:8] + 'y' + _guid[9:]
        _rs, _rn = _mat['random_string'], _mat['random_number']
        _token = _rs[:_rn] + _rs[_rn + 1:]
        _endpoint = '/api/TVLiveV100/TVChannelList'
        _msg = _token + (_sign_guid if _rn >= 15 else '') + _stamp + _endpoint[1:]
        _sign = _h.md5(_msg.encode('ascii')).hexdigest() + _xinjiang_rsa_encrypt_b64(_mat['public_key'], _token.encode('ascii'))
        _pow_ts = int(_t.time() * 1000)
        _x = 0
        while True:
            _hash = _h.sha256(('%d%d' % (_pow_ts, _x)).encode()).hexdigest()
            if _hash.startswith('000'):
                break
            _x += 1
        _q = _ue({'type': 1, 'stamp': _stamp, 'guid': _guid, 'sign': _sign,
                  'x': _x, 'ts': _pow_ts, 'hash': _hash, 'json': 'true'})
        _d = _j.loads(_get('https://slstapi.xjtvs.com.cn' + _endpoint + '?' + _q,
                           {'Origin': 'https://www.xjtvs.com.cn', 'Referer': _page}, 524288))
        if _d.get('success') is not True or not isinstance(_d.get('data'), list):
            return ('', {})
        _hits = [x for x in _d['data'] if str(x.get('Id')) == _cid
                 and str(x.get('SimpleName') or '').strip() == _call]
        if len(_hits) != 1 or _hits[0].get('IsForbidden') is True:
            return ('', {})
        _raw = str(_hits[0].get('PlayStreamUrl') or '')
        _p = _up(_raw)
        _qq = dict(x.split('=', 1) for x in _p.query.split('&') if '=' in x)
        if _p.scheme != 'https' or _p.hostname != 'slstplay.xjtvs.com.cn' or _p.path != _path \
                or not _re.match(r'^\d{10}-\d+-\d+-[a-f0-9]{32}$', _qq.get('auth_key') or '', _re.I) \
                or not _re.match(r'^[a-f0-9-]{36}$', _qq.get('aliyun_uuid') or '', _re.I):
            return ('', {})
        return (_raw, {'User-Agent': _ua, 'Origin': 'https://www.xjtvs.com.cn', 'Referer': _page})
    except Exception:
        return ('', {})


# -*- coding: utf-8 -*-
# 华北东北官方直播现抓片段：北京、天津、山西、黑龙江、吉林、辽宁（含大连）。
# 每台播放时现抓官方地址；静态直连直接返回。失败统一返回 ('', {})。

# ---------------------------------------------------------------- 北京
# 9 套电视台（北京卫视、BRTV文艺/纪实科教/影视/财经/体育休闲/i生活/新闻、
# 卡酷少儿）官方取流必须带本人登录 Cookie，免登录接口对电视台不给地址；
# 本片段无登录会话可用，整组跳过，不列台、不编造地址。
_beijingCHANNELS = []



def _xinjiangresolve(local_id):
    # 失败清签名材料缓存并强制现抓重试一次（材料轮换后旧缓存会一直
    # 签失败）；两轮共用20秒总时限
    import time as _t
    _dl = _t.monotonic() + 20
    url, header = _xinjiangresolve_once(local_id, _dl)
    if url:
        return (url, header)
    try:
        _xinjiangresolve_once._cache = None
    except Exception:
        pass
    return _xinjiangresolve_once(local_id, _dl)

def _beijingresolve(local_id):
    return ('', {})


# ---------------------------------------------------------------- 天津
_tianjinCHANNELS = [
    ('satellite', '天津卫视', '天津', '30001110000000000000000000000698'),
    ('news', '天津新闻', '天津', '30001110000000000000000000000699'),
    ('arts', '天津文艺', '天津', '30001110000000000000000000000700'),
    ('film', '天津影视', '天津', '30001110000000000000000000000701'),
    ('city', '天津都市', '天津', '30001110000000000000000000000702'),
    ('sports', '天津体育', '天津', '30001110000000000000000000000692'),
    ('education', '天津教育', '天津', '30001110000000000000000000000693'),
]
_tianjin_API = 'https://jyapi2.wisetv.com.cn:8684/v3'
_tianjin_UA = 'okhttp/4.9.3'
_tianjin_AK = 'HyQuy347BBv9En+0VZ8ToA=='
_tianjin_SK = 'CQNRW8hsdrKKwHr1ofFgdw=='
_tianjin_3DES_KEY = b'298826ae269c0ba92bc6b7fb'
_tianjin_BUNDLE = 'cn.com.enorth.jinyun'
_tianjin_pk_cache = [0, '']

_tianjin_DES_IP = (58,50,42,34,26,18,10,2,60,52,44,36,28,20,12,4,62,54,46,38,30,22,14,6,64,56,48,40,32,24,16,8,57,49,41,33,25,17,9,1,59,51,43,35,27,19,11,3,61,53,45,37,29,21,13,5,63,55,47,39,31,23,15,7)
_tianjin_DES_FP = (40,8,48,16,56,24,64,32,39,7,47,15,55,23,63,31,38,6,46,14,54,22,62,30,37,5,45,13,53,21,61,29,36,4,44,12,52,20,60,28,35,3,43,11,51,19,59,27,34,2,42,10,50,18,58,26,33,1,41,9,49,17,57,25)
_tianjin_DES_E = (32,1,2,3,4,5,4,5,6,7,8,9,8,9,10,11,12,13,12,13,14,15,16,17,16,17,18,19,20,21,20,21,22,23,24,25,24,25,26,27,28,29,28,29,30,31,32,1)
_tianjin_DES_P = (16,7,20,21,29,12,28,17,1,15,23,26,5,18,31,10,2,8,24,14,32,27,3,9,19,13,30,6,22,11,4,25)
_tianjin_DES_PC1 = (57,49,41,33,25,17,9,1,58,50,42,34,26,18,10,2,59,51,43,35,27,19,11,3,60,52,44,36,63,55,47,39,31,23,15,7,62,54,46,38,30,22,14,6,61,53,45,37,29,21,13,5,28,20,12,4)
_tianjin_DES_PC2 = (14,17,11,24,1,5,3,28,15,6,21,10,23,19,12,4,26,8,16,7,27,20,13,2,41,52,31,37,47,55,30,40,51,45,33,48,44,49,39,56,34,53,46,42,50,36,29,32)
_tianjin_DES_SHIFTS = (1,1,2,2,2,2,2,2,1,2,2,2,2,2,2,1)
_tianjin_DES_S = (
    (14,4,13,1,2,15,11,8,3,10,6,12,5,9,0,7,0,15,7,4,14,2,13,1,10,6,12,11,9,5,3,8,4,1,14,8,13,6,2,11,15,12,9,7,3,10,5,0,15,12,8,2,4,9,1,7,5,11,3,14,10,0,6,13),
    (15,1,8,14,6,11,3,4,9,7,2,13,12,0,5,10,3,13,4,7,15,2,8,14,12,0,1,10,6,9,11,5,0,14,7,11,10,4,13,1,5,8,12,6,9,3,2,15,13,8,10,1,3,15,4,2,11,6,7,12,0,5,14,9),
    (10,0,9,14,6,3,15,5,1,13,12,7,11,4,2,8,13,7,0,9,3,4,6,10,2,8,5,14,12,11,15,1,13,6,4,9,8,15,3,0,11,1,2,12,5,10,14,7,1,10,13,0,6,9,8,7,4,15,14,3,11,5,2,12),
    (7,13,14,3,0,6,9,10,1,2,8,5,11,12,4,15,13,8,11,5,6,15,0,3,4,7,2,12,1,10,14,9,10,6,9,0,12,11,7,13,15,1,3,14,5,2,8,4,3,15,0,6,10,1,13,8,9,4,5,11,12,7,2,14),
    (2,12,4,1,7,10,11,6,8,5,3,15,13,0,14,9,14,11,2,12,4,7,13,1,5,0,15,10,3,9,8,6,4,2,1,11,10,13,7,8,15,9,12,5,6,3,0,14,11,8,12,7,1,14,2,13,6,15,0,9,10,4,5,3),
    (12,1,10,15,9,2,6,8,0,13,3,4,14,7,5,11,10,15,4,2,7,12,9,5,6,1,13,14,0,11,3,8,9,14,15,5,2,8,12,3,7,0,4,10,1,13,11,6,4,3,2,12,9,5,15,10,11,14,1,7,6,0,8,13),
    (4,11,2,14,15,0,8,13,3,12,9,7,5,10,6,1,13,0,11,7,4,9,1,10,14,3,5,12,2,15,8,6,1,4,11,13,12,3,7,14,10,15,6,8,0,5,9,2,6,11,13,8,1,4,10,7,9,5,0,15,14,2,3,12),
    (13,2,8,4,6,15,11,1,10,9,3,14,5,0,12,7,1,15,13,8,10,3,7,4,12,5,6,11,0,14,9,2,7,11,4,1,9,12,14,2,0,6,10,13,15,3,5,8,2,1,14,7,4,10,8,13,15,12,9,0,3,5,6,11),
)


def _tianjin_permute(value, table, inbits):
    out = 0
    for pos in table:
        out = (out << 1) | ((value >> (inbits - pos)) & 1)
    return out


def _tianjin_des_block(block, key, decrypt):
    k = int.from_bytes(key, 'big')
    cd = _tianjin_permute(k, _tianjin_DES_PC1, 64)
    c, d = cd >> 28, cd & 0x0FFFFFFF
    subkeys = []
    for shift in _tianjin_DES_SHIFTS:
        c = ((c << shift) | (c >> (28 - shift))) & 0x0FFFFFFF
        d = ((d << shift) | (d >> (28 - shift))) & 0x0FFFFFFF
        subkeys.append(_tianjin_permute((c << 28) | d, _tianjin_DES_PC2, 56))
    if decrypt:
        subkeys.reverse()
    v = _tianjin_permute(int.from_bytes(block, 'big'), _tianjin_DES_IP, 64)
    left, right = v >> 32, v & 0xFFFFFFFF
    for sub in subkeys:
        e = _tianjin_permute(right, _tianjin_DES_E, 32) ^ sub
        s_out = 0
        for i in range(8):
            chunk = (e >> (42 - 6 * i)) & 0x3F
            row = ((chunk & 0x20) >> 4) | (chunk & 1)
            col = (chunk >> 1) & 0xF
            s_out = (s_out << 4) | _tianjin_DES_S[i][row * 16 + col]
        f = _tianjin_permute(s_out, _tianjin_DES_P, 32)
        left, right = right, left ^ f
    return _tianjin_permute((right << 32) | left, _tianjin_DES_FP, 64).to_bytes(8, 'big')


def _tianjin_3des(data, key24, decrypt):
    if decrypt:
        if not data or len(data) % 8:
            raise ValueError('len')
        out = b''.join(
            _tianjin_des_block(_tianjin_des_block(_tianjin_des_block(
                data[i:i + 8], key24[16:24], True), key24[8:16], False), key24[0:8], True)
            for i in range(0, len(data), 8))
        pad = out[-1]
        if pad < 1 or pad > 8 or out[-pad:] != bytes([pad]) * pad:
            raise ValueError('pad')
        return out[:-pad]
    pad = 8 - (len(data) % 8)
    data = data + bytes([pad]) * pad
    return b''.join(
        _tianjin_des_block(_tianjin_des_block(_tianjin_des_block(
            data[i:i + 8], key24[0:8], False), key24[8:16], True), key24[16:24], False)
        for i in range(0, len(data), 8))


def _tianjin_der_ints(data):
    # 递归收集 DER 里的 INTEGER（公钥 SPKI / PKCS#1 两种形态通用）
    ints = []
    pos = [0]

    def read_len():
        first = data[pos[0]]
        pos[0] += 1
        if first < 0x80:
            return first
        n = first & 0x7F
        val = int.from_bytes(data[pos[0]:pos[0] + n], 'big')
        pos[0] += n
        return val

    def walk(end):
        while pos[0] < end:
            tag = data[pos[0]]
            pos[0] += 1
            length = read_len()
            start = pos[0]
            if tag == 0x02:
                ints.append(int.from_bytes(data[start:start + length], 'big'))
                pos[0] = start + length
            elif tag in (0x30, 0x31):
                walk(start + length)
            elif tag == 0x03:  # BIT STRING：跳过未用位字节后继续解析内层
                pos[0] = start + 1
                walk(start + length)
            else:
                pos[0] = start + length

    walk(len(data))
    return ints


def _tianjin_rsa_encrypt(plain, pem):
    import base64 as _b64
    import os as _os
    body = ''.join(line.strip() for line in pem.splitlines() if line.strip() and '---' not in line)
    ints = _tianjin_der_ints(_b64.b64decode(body))
    if len(ints) < 2:
        raise ValueError('pk')
    n, e = ints[0], ints[1]
    k = (n.bit_length() + 7) // 8
    out = b''
    for off in range(0, len(plain), 64):
        chunk = plain[off:off + 64]
        ps_len = k - len(chunk) - 3
        if ps_len < 8:
            raise ValueError('pk size')
        ps = b''
        while len(ps) < ps_len:
            ps += bytes(b for b in _os.urandom(ps_len) if b)
        block = b'\x00\x02' + ps[:ps_len] + b'\x00' + chunk
        out += pow(int.from_bytes(block, 'big'), e, n).to_bytes(k, 'big')
    return out


def _tianjin_post(path, form, deadline):
    import json as _json
    import os as _os
    import time as _time
    import urllib.parse as _up
    import urllib.request as _ur
    device = _os.urandom(8).hex()
    headers = {
        'ak': _tianjin_AK, 'sk': _tianjin_SK, 'authorization': '', 'imei': device,
        'x-appcode': '1', 'x-appversion': '1.0', 'x-bindarea': '', 'x-bindcp': '',
        'x-bindid': '', 'x-deviceid': device, 'x-phoneno': '',
        'x-phonever': 'sdk_gphone_arm64', 'x-platform': 'Android', 'x-sysver': '11',
        'x-userid': '', 'User-Agent': _tianjin_UA,
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    data = _up.urlencode(form).encode() if form else None
    req = _ur.Request(_tianjin_API + path, data=data, headers=headers, method='POST')
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        payload = _json.loads(resp.read(262144).decode('utf-8', 'replace'))
    if int(payload.get('code') or 0) != 200:
        raise ValueError('api code')
    return payload


def _tianjinresolve(local_id):
    import base64 as _b64
    import os as _os
    import re as _re
    import time as _time
    try:
        param = None
        for row in _tianjinCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        now = _time.time()
        if _tianjin_pk_cache[1] and now - _tianjin_pk_cache[0] < 3600:
            pem = _tianjin_pk_cache[1]
        else:
            payload = _tianjin_post('/fdl/crypt/getWise4PK', None, deadline)
            pem = payload.get('data') or ''
            if 'BEGIN PUBLIC KEY' not in pem:
                return ('', {})
            _tianjin_pk_cache[0] = now
            _tianjin_pk_cache[1] = pem
        session = ''.join('0123456789abcdef'[b & 0x0F] for b in _os.urandom(8))
        plain = ('%s|%s|%s' % (_tianjin_BUNDLE, session, param)).encode()
        rsa_b64 = _b64.b64encode(_tianjin_rsa_encrypt(plain, pem))
        cipher_hex = _tianjin_3des(rsa_b64, _tianjin_3DES_KEY, False).hex()
        body = cipher_hex[4:] + cipher_hex[:4]
        payload = _tianjin_post('/fdl/crypt/getWise4Url', {'wise4ParaBody': body}, deadline)
        enc = ((payload.get('data') or {}).get('url') or '')
        if not _re.fullmatch(r'[0-9a-fA-F]+', enc) or len(enc) % 16:
            return ('', {})
        rotated = enc[-4:] + enc[:-4]
        inner_hex = _tianjin_3des(bytes.fromhex(rotated), _tianjin_3DES_KEY, True).decode()
        session_key = (session * 3).encode()
        url = _tianjin_3des(bytes.fromhex(inner_hex), session_key, True).decode().strip()
        if not _re.match(r'https?://live(?:\d{1,2}|-[a-z0-9]{1,16})?\.wisetv\.com\.cn/', url):
            return ('', {})
        if '.m3u8' not in url:
            return ('', {})
        # 网宿一路的会话绑定取清单的 UA 且不带 Referer，播放器须全程用同一 UA
        return (url, {'User-Agent': _tianjin_UA})
    except Exception:
        return ('', {})


# ---------------------------------------------------------------- 山西
_shanxiCHANNELS = [
    ('satellite', '山西卫视', '山西', 'province:q8RVWgs'),
    ('huanghe', '黄河电视台', '山西', 'province:lce1mC4'),
    ('economy-tech', '山西经济与科技', '山西', 'province:4j01KWX'),
    ('film', '山西影视', '山西', 'province:Md571Kv'),
    ('society-law', '山西社会与法治', '山西', 'province:p4y5do9'),
    ('culture-sports-life', '山西文体生活', '山西', 'province:agmpyEk'),
    ('taiyuan-1', '太原-1', '山西', 'city:11'),
    ('shuozhou-1', '朔州-1', '山西', 'city:6'),
    ('xinzhou-general', '忻州综合', '山西', 'city:3'),
    ('yangquan-news', '阳泉新闻综合', '山西', 'city:9'),
    ('lvliang-1', '吕梁-1', '山西', 'city:1'),
    ('jinzhong-general', '晋中综合', '山西', 'city:5'),
    ('changzhi-1', '长治-1', '山西', 'city:8'),
    ('jincheng-news', '晋城新闻综合', '山西', 'city:7'),
    ('linfen-1', '临汾-1', '山西', 'city:2'),
    ('yuncheng-1', '运城-1', '山西', 'city:4'),
]
_shanxi_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')
_shanxi_PAGE = 'https://www.sxrtv.com/tv/index.shtml'
_shanxi_INFO_PATH = '/lsdream/336E7E6818120C00FA7E8129A9999A10/info.json'
_shanxi_info_cache = [0, None]


def _shanxi_get_json(url, timeout):
    import json as _json
    import urllib.request as _ur
    req = _ur.Request(url, headers={
        'Accept': 'application/json, text/plain, */*',
        'Referer': _shanxi_PAGE, 'Origin': 'https://www.sxrtv.com',
        'User-Agent': _shanxi_UA,
    })
    with _ur.urlopen(req, timeout=max(0.5, min(8.0, timeout))) as resp:
        return _json.loads(resp.read(2097152).decode('utf-8', 'replace'))


def _shanxi_base36(num):
    digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    if num == 0:
        return '0'
    out = ''
    while num:
        num, rem = divmod(num, 36)
        out = digits[rem] + out
    return out


def _shanxi_daily_key(code, epoch_ms):
    import datetime as _dt
    shanghai = _dt.datetime.utcfromtimestamp(epoch_ms / 1000.0) + _dt.timedelta(hours=8)
    year, month, day = shanghai.year, shanghai.month, shanghai.day
    midnight_utc = _dt.datetime(year, month, day, tzinfo=_dt.timezone.utc)
    midnight = int(midnight_utc.timestamp() * 1000) - 8 * 3600 * 1000
    weekday = (midnight_utc.weekday() + 1) % 7  # JS getUTCDay：周日为 0
    total = 0
    previous = -1
    delta = 0
    for ch in code:
        cur = ord(ch)
        total += cur
        if previous != -1:
            delta += previous - cur
        previous = cur
    total += delta
    date_code = _shanxi_base36(midnight)
    date_sum = sum(ord(c) for c in date_code)
    date_code = date_code[5:] + date_code[:5]
    checksum = abs(date_sum - total)
    mixed = _shanxi_base36(total)[::-1] + date_code
    head, tail = mixed[:4], mixed[4:]
    parity = weekday % 2
    result = []
    for index in range(len(code)):
        if index % 2 == parity:
            result.append(mixed[index % len(mixed)])
            continue
        prior = code[index - 1] if index else ''
        if not prior:
            result.append(head[index])
        else:
            pos = head.find(prior)
            result.append(prior if pos == -1 else tail[pos])
    return (_shanxi_base36(checksum)[::-1] + ''.join(result))[:len(code)]


def _shanxi_province_url(code, deadline):
    import hashlib as _hashlib
    import time as _time
    now = _time.time()
    info = _shanxi_info_cache[1]
    if not info or now - _shanxi_info_cache[0] > 300:
        ts = int(now * 1000)
        token = _hashlib.md5(('%d%sDream' % (ts, _shanxi_INFO_PATH)).encode()).hexdigest()
        url = 'https://livehhhttps.sxrtv.com%s?t=%x&token=%s' % (_shanxi_INFO_PATH, ts, token)
        data = _shanxi_get_json(url, deadline - _time.monotonic())
        channels = {}
        for item in data.get('channels') or []:
            rates = [int(r.get('n')) for r in (item.get('r') or []) if str(r.get('n')).isdigit()]
            if item.get('i') and rates:
                channels[item['i']] = max(rates)
        if not channels:
            raise ValueError('info')
        info = (channels, bool((data.get('play') or {}).get('dl')))
        _shanxi_info_cache[0] = now
        _shanxi_info_cache[1] = info
    channels, dynamic = info
    if code not in channels:
        return ''
    key = _shanxi_daily_key(code, int(now * 1000)) if dynamic else 'live'
    return 'https://livehhhttps.sxrtv.com/lsdream/%s/%d/%s.m3u8' % (code, channels[code], key)


def _shanxiresolve(local_id):
    import re as _re
    import time as _time
    try:
        param = None
        for row in _shanxiCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        kind, value = param.split(':', 1)
        if kind == 'province':
            url = _shanxi_province_url(value, deadline)
            if not url:
                return ('', {})
            return (url, {'User-Agent': _shanxi_UA, 'Referer': _shanxi_PAGE})
        data = _shanxi_get_json(
            'https://dyhhplus.sxrtv.com/tapi/custom/huawei_live_secret.jsp?itemId=' + value,
            deadline - _time.monotonic())
        if int(data.get('code') or 0) != 200:
            return ('', {})
        url = str((data.get('data') or {}).get('address') or '')
        if not _re.match(r'https://citymlive\.sxrtv\.com/live/[A-Za-z0-9_]+\.m3u8\?', url):
            return ('', {})
        if 'hwSecret=' not in url or 'hwTime=' not in url:
            return ('', {})
        return (url, {'User-Agent': _shanxi_UA, 'Referer': _shanxi_PAGE})
    except Exception:
        return ('', {})


# ---------------------------------------------------------------- 黑龙江
_heilongjiangCHANNELS = [
    ('hljws_own', '黑龙江卫视', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljws_own.m3u8'),
    ('dushi_hd', '黑龙江都市', '黑龙江', 'https://idclive.hljtv.com:4430/live/dushi_hd.m3u8'),
    ('hljxw_hd', '黑龙江新闻法治', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljxw_hd.m3u8'),
    ('hljwy_hd', '黑龙江文体', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljwy_hd.m3u8'),
    ('hljse_hd', '黑龙江少儿', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljse_hd.m3u8'),
    ('hljys_hd', '黑龙江影视', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljys_hd.m3u8'),
    ('hljgg_hd', '黑龙江农业科教', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljgg_hd.m3u8'),
]


def _heilongjiangresolve(local_id):
    for row in _heilongjiangCHANNELS:
        if row[0] == local_id:
            return (row[3], {})
    return ('', {})


# ---------------------------------------------------------------- 吉林
_jlntvCHANNELS = [
    ('satellite', '吉林卫视', '吉林', 'broadcast|1531|吉林卫视'),
    ('city', '吉林都市', '吉林', 'broadcast|1532|都市频道'),
    ('life', '吉林生活', '吉林', 'broadcast|1534|生活频道'),
    ('movies', '吉林影视', '吉林', 'broadcast|1535|影视频道'),
    ('rural', '吉林乡村', '吉林', 'broadcast|1536|乡村频道'),
    ('variety-culture', '吉林综艺文化', '吉林', 'broadcast|1538|综艺·文化频道'),
    ('changchun', '长春综合', '吉林', 'static|https://stream2.jlntv.cn/jlcc/sd/live.m3u8'),
    ('jilin-city', '吉林新闻综合', '吉林', 'static|https://stream2.jlntv.cn/jilin1/sd/live.m3u8'),
    ('siping', '四平新闻综合', '吉林', 'static|https://stream2.jlntv.cn/sptv/sd/live.m3u8'),
    ('liaoyuan', '辽源新闻综合', '吉林', 'static|https://stream2.jlntv.cn/liaoyuan1/sd/live.m3u8'),
    ('tonghua', '通化新闻综合', '吉林', 'static|https://live-master.jlntv.cn/thhd/sd/live.m3u8'),
    ('baishan', '白山新闻综合', '吉林', 'static|https://stream2.jlntv.cn/baishan1/sd/live.m3u8'),
    ('baicheng', '白城新闻综合', '吉林', 'static|https://stream2.jlntv.cn/baicheng1/sd/live.m3u8'),
    ('songyuan', '松原新闻综合', '吉林', 'static|https://stream2.jlntv.cn/sytv/sd/live.m3u8'),
    ('yanbian', '延边卫视', '吉林', 'static|https://stream2.jlntv.cn/jlyb/sd/live.m3u8'),
]
_jlntv_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_jlntv_PAGE = 'https://www.jlntv.cn/tv?id=104'
_jlntv_KEY = b'5b28bae827e651b3'
_jlntv_DELTA = 0x9E3779B9


def _jlntv_xxtea_decrypt(cipher_b64):
    import base64 as _b64
    raw = _b64.b64decode(cipher_b64)
    if not raw or len(raw) % 4:
        raise ValueError('cipher')
    values = [int.from_bytes(raw[i:i + 4], 'little') for i in range(0, len(raw), 4)]
    key_raw = _jlntv_KEY + b'\x00' * max(0, 16 - len(_jlntv_KEY))
    key = [int.from_bytes(key_raw[i:i + 4], 'little') for i in range(0, 16, 4)]

    def mx(total, y, z, pos, e):
        return ((((z >> 5) ^ ((y << 2) & 0xFFFFFFFF)) + ((y >> 3) ^ ((z << 4) & 0xFFFFFFFF)))
                ^ ((total ^ y) + (key[(pos & 3) ^ e] ^ z))) & 0xFFFFFFFF

    last = len(values) - 1
    y = values[0]
    total = ((6 + 52 // len(values)) * _jlntv_DELTA) & 0xFFFFFFFF
    while total:
        e = (total >> 2) & 3
        for pos in range(last, 0, -1):
            z = values[pos - 1]
            y = values[pos] = (values[pos] - mx(total, y, z, pos, e)) & 0xFFFFFFFF
        z = values[last]
        y = values[0] = (values[0] - mx(total, y, z, 0, e)) & 0xFFFFFFFF
        total = (total - _jlntv_DELTA) & 0xFFFFFFFF
    declared = values[-1]
    body = b''.join(v.to_bytes(4, 'little') for v in values[:-1])
    if declared < len(body) - 3 or declared > len(body):
        raise ValueError('declared')
    return body[:declared].decode('utf-8')


def _jlntvresolve(local_id):
    import json as _json
    import re as _re
    import time as _time
    import urllib.request as _ur
    try:
        param = None
        for row in _jlntvCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        headers = {'Origin': 'https://www.jlntv.cn', 'Referer': _jlntv_PAGE,
                   'User-Agent': _jlntv_UA}
        if param.startswith('static|'):
            return (param.split('|', 1)[1], headers)
        _, broadcast_id, raw_name = param.split('|', 2)
        req = _ur.Request(
            'https://clientapi.jlntv.cn/broadcast/list?page=1&size=10000&type=1',
            headers={'Accept': 'application/json, text/plain, */*',
                     'Client-Type': 'web', 'User-Agent': _jlntv_UA})
        with _ur.urlopen(req, timeout=7.5) as resp:
            envelope = _json.loads(resp.read(2097152).decode('utf-8', 'replace'))
        cipher = envelope.get('data') if isinstance(envelope, dict) else envelope
        payload = _json.loads(_jlntv_xxtea_decrypt(cipher))
        if int(payload.get('code') if payload.get('code') is not None else -1) != 0:
            return ('', {})
        for item in payload.get('data') or []:
            if str(item.get('id')) != broadcast_id or item.get('contentType') != 'tv':
                continue
            if item.get('title') != raw_name:
                return ('', {})
            data = item.get('data') or {}
            if str(data.get('indexId')) != broadcast_id:
                return ('', {})
            url = str(data.get('streamUrl') or '')
            if not _re.match(r'https://hls\.avap\.jilintv\.cn/zqvk7vpj/channel/[a-z0-9]+/index\.m3u8\?', url, _re.I):
                return ('', {})
            match = _re.search(r'[?&]txTime=([0-9a-fA-F]{8,16})', url)
            if 'txSecret=' not in url or not match:
                return ('', {})
            if int(match.group(1), 16) <= int(_time.time()) + 60:
                return ('', {})
            return (url, headers)
        return ('', {})
    except Exception:
        return ('', {})


# ---------------------------------------------------------------- 辽宁
_liaoningCHANNELS = [
    ('c077b260424404846285cba1e1759280', '辽宁卫视', '辽宁', 'liaoning|c077b260424404846285cba1e1759280'),
    ('10d3de0d03c62e85a1a281bbde8b6952', '辽宁都市', '辽宁', 'liaoning|10d3de0d03c62e85a1a281bbde8b6952'),
    ('918510749a0f319ec12ff695b1c95230', '辽宁影视剧', '辽宁', 'liaoning|918510749a0f319ec12ff695b1c95230'),
    ('854e7044de9fef5163ae36fabb72de56', '辽宁教育青少', '辽宁', 'liaoning|854e7044de9fef5163ae36fabb72de56'),
    ('078ce87dcf5384d51e4655cb962fda18', '辽宁生活', '辽宁', 'liaoning|078ce87dcf5384d51e4655cb962fda18'),
    ('e0bb9a7fd9afa954658bc50d0681cd49', '辽宁体育休闲', '辽宁', 'liaoning|e0bb9a7fd9afa954658bc50d0681cd49'),
    ('8e95535378bd3e5f7494bc23ab1cb117', '辽宁北方', '辽宁', 'liaoning|8e95535378bd3e5f7494bc23ab1cb117'),
    ('7ff8ce0d226f2eb92e332be0cb13b406', '新动漫', '辽宁', 'liaoning|7ff8ce0d226f2eb92e332be0cb13b406'),
    ('fb3cf5af7cd3bcbde56c280cad2e64cb', '辽宁移动电视', '辽宁', 'liaoning|fb3cf5af7cd3bcbde56c280cad2e64cb'),
    ('7e29bde4f41ca08642b7fc3ce4eb1ae4', '家庭理财', '辽宁', 'liaoning|7e29bde4f41ca08642b7fc3ce4eb1ae4'),
    ('d447fcc472f14c7f14872d4e26b12d8f', '沈阳新闻综合', '辽宁', 'shenyang|d447fcc472f14c7f14872d4e26b12d8f'),
    ('eaecc3f39a6e94f2ac6197c229b4cd6b', '沈阳经济', '辽宁', 'shenyang|eaecc3f39a6e94f2ac6197c229b4cd6b'),
    ('acb1a5713531ac7feb7836b1b4db442c', '沈阳公共', '辽宁', 'shenyang|acb1a5713531ac7feb7836b1b4db442c'),
]
_liaoning_TENANTS = {
    'liaoning': ('bdrm.bdy.lnyun.com.cn', 'bdrmtvzb.lnyun.com.cn'),
    'shenyang': ('sygbdst.bdy.lnyun.com.cn', 'sygbdsttvzb.lnyun.com.cn'),
}
_liaoning_UA = 'okhttp/4.12.0'
_liaoning_auth_cache = {}
# 客户端内置解码材料（匿名鉴权下发的 refer/pullKey 用它解开），非用户凭据
_liaoning_CLIENT_KEY_B64 = (
    'MIIEogIBAAKCAQEApmgjiZZk4bgwp6CVh+OOSWbYp5IcIsK6pnSvzm2KAfLDD1Zo'
    'yw52xCjiT4rPfWJ2AUHETdnBhLziDFbnhy6ZoSOBfZm4XyXGYZ5URq0HJaMTbTxG'
    'NsZiCuxTxTJYF1UDConxKaZuOGLHFqvK68DJDBFzcjiyksNlcCViYGVgIXFgGqQ6'
    '3uQtPCdsT4VCtwhrqafjpiDMp7R2lDs/sn9uBE6eHOuEAS3Etn8C4vZARX+vLPa1'
    'bOjKyt7wo/wDWxVQFoRQqEdq1HTP08TME9/US3/FT3QWx9g+/LO4QxsgqNjC2iUL'
    'zfCGrKsQpXMrgdUQ6QkywEFWtM4LheE0l/O5ZwIDAQABAoIBADCcPjlcgha/8BKf'
    'od7C1hdSIFr/HxH2cYDbmFnEfOqpyFpsIwuiK4aM7ONQiOE3SIKAfEBDqrjEVoJF'
    'RrgiIEXGsfaHV6kPx15P2o2U0QApHa0szNQGarCHLcdut/YE4vEKr7S7hfoZvM++'
    'GnZ46CIK3P8SWfPueWzjttOy+Xx7ARb844d7FJlPHukaWlXfF2BMhDKeKidjZ4kq'
    'VEwLpuo3dRMnCnftCumC0Duzj/DLYG3TGGHmMYoZcaAQafdLuJfUPCwSdf03P3kh'
    'BK+BrClG19tVcmRs0QkRyf+uxqs86/vAqCIba1kWfitouZ/y4cz/t1CepsRhZ7zP'
    'UXisgL0CgYEA6YBjHGuClbAThCuSN5edF2jBA1mlF16RLE5jG9sqGxWlvJK00FXX'
    'rB9Ez9wTym4jrfH5PfkNxPMOZLZLnUx10H4RcJ7MZE0r3TixenfeLnQOFOAiHdgH'
    'UdN+/z2nqH5NIfFWlfckVcFjNMSvY18p217oMx9oCzTyZBneV5ZKQZ0CgYEAtnDG'
    'Vk6nUbM4qCHmYz9wgDIBxGxNwG43tBdTMIT7i4LKIhybz/+PQ3J90XU/EOy+X3Je'
    'r1PV141OX72aVaB4Ay6O6osWNpkv1tjfzItfoyQgLbAYw5dIugBSzVckvmptyu20'
    'l/6IIoz/OATbb7X5eNelZabu+qbommovZtF7qdMCgYATcGzP4ONuMsptJnN1zVl2'
    'qXHoJX5pA6ZyWdRGbWiD+LljiZMkBQF/gtrnsxqyr5io0ow9bI6I5vM7zzFcVxE3'
    '2kb5aT762rHcKOwdlf0ZQPArLL2qXmG9ni3kce2TSXCCcuUSdxC/Uuo/amBvlWyW'
    'psAOAX9X74B+dOjdwdVMwQKBgGZ2af35CKGq/Uv4VhMxgvaMn0944CYOALzlSLR8'
    'S2YsG2gTFzM3PXfM6nrj1Xqk67phWmovtG7uDrFYpEAo8p4e3Oc/HEenuyV4AiE3'
    'uYu/c08VkqLu6UqFefuXUKycy3LoE8A1lLGK7J/CopdX5XeH7X1sxtUBPqvSrTKa'
    'vlA/AoGAYcljmW/KxmvoRvpUIB5y0l0ZKsKWQgBkZAph3943jtEiSedcPJksd4Mw'
    'sBdsQ7OTfXitIV0ERx/xM1gXxsMAiDKTCSynqCLHcTF7vYRvapoSrxmgEbxnnyss'
    'EikDUpm6pBwpZ4S53AdfrGsvQFxKz8aLIkOYzVTCGKs/4WlW1/c='
)


def _liaoning_der_ints(data):
    ints = []
    pos = [0]

    def read_len():
        first = data[pos[0]]
        pos[0] += 1
        if first < 0x80:
            return first
        n = first & 0x7F
        val = int.from_bytes(data[pos[0]:pos[0] + n], 'big')
        pos[0] += n
        return val

    def walk(end):
        while pos[0] < end:
            tag = data[pos[0]]
            pos[0] += 1
            length = read_len()
            start = pos[0]
            if tag == 0x02:
                ints.append(int.from_bytes(data[start:start + length], 'big'))
                pos[0] = start + length
            elif tag in (0x30, 0x31):
                walk(start + length)
            else:
                pos[0] = start + length

    walk(len(data))
    return ints


def _liaoning_rsa_decrypt(value):
    import base64 as _b64
    ints = _liaoning_der_ints(_b64.b64decode(_liaoning_CLIENT_KEY_B64))
    # PKCS#1 私钥：version, n, e, d, ...
    n, d = ints[1], ints[3]
    k = (n.bit_length() + 7) // 8
    cipher = _b64.b64decode(value)
    if len(cipher) != k:
        raise ValueError('cipher len')
    block = pow(int.from_bytes(cipher, 'big'), d, n).to_bytes(k, 'big')
    if block[0] != 0 or block[1] != 2:
        raise ValueError('padding')
    sep = block.find(b'\x00', 2)
    if sep < 10 or sep == len(block) - 1:
        raise ValueError('padding sep')
    return block[sep + 1:].decode('utf-8')


def _liaoning_oauth_sign(channel_id):
    import base64 as _b64
    import hashlib as _hashlib
    import random as _random
    import time as _time
    seconds = int(_time.time())
    digit = _random.randrange(10)
    a = _random.randrange(1, 3)
    b = _random.randrange(a + 1, 5)
    c = _random.randrange(b + 1, 7)
    d = _random.randrange(c + 1, 10)
    text = ''
    last = 0
    for position in (a, b, c, d):
        text += channel_id[last:position] + str(digit)
        last = position
    text += channel_id[last:]
    digest = _hashlib.md5(
        (_hashlib.sha256(text.encode()).hexdigest() + str(seconds)).encode()
    ).hexdigest().upper()
    prefix = _b64.b64encode(('%d%d%d%d%d%d' % (digit, a, b, c, d, seconds)).encode()).decode()
    return prefix + digest


def _liaoning_request_json(url, host, deadline, method='GET'):
    import json as _json
    import time as _time
    import urllib.request as _ur
    req = _ur.Request(url, headers={
        'User-Agent': _liaoning_UA, 'backos': 'phone',
        'Referer': 'https://' + host, 'Accept': 'application/json',
    }, method=method, data=b'' if method == 'POST' else None)
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        payload = _json.loads(resp.read(1048576).decode('utf-8', 'replace'))
    if int(payload.get('code') or 0) != 200:
        raise ValueError('api code')
    return payload


def _liaoning_auth(tenant_id, channel_id, deadline):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    now = _time.time()
    cached = _liaoning_auth_cache.get(tenant_id)
    if cached and cached[0] > now:
        return cached[1], cached[2]
    host, stream_host = _liaoning_TENANTS[tenant_id]
    params = _up.urlencode({'domainId': channel_id, 'version': '6',
                             'sign': _liaoning_oauth_sign(channel_id)})
    payload = _liaoning_request_json(
        'https://%s/cloud/apis/live/api/domain/getOauth?%s' % (host, params),
        host, deadline, method='POST')
    data = payload.get('data')
    if isinstance(data, str):
        data = _json.loads(data)
    if not data or data.get('domain') != stream_host:
        raise ValueError('domain')
    remaining = float(data.get('referTimeOut') or 0)
    if remaining <= 0:
        raise ValueError('expired')
    pull_key = _liaoning_rsa_decrypt(data.get('pullKey') or '')
    refer = _liaoning_rsa_decrypt(data.get('refer') or '')
    if not _re.fullmatch(r'[A-Za-z0-9]{1,64}', pull_key):
        raise ValueError('pullKey')
    referer = refer if _re.match(r'https?://', refer) else 'http://' + refer
    if not _re.fullmatch(r'https?://[a-z0-9-]+\.bdy\.lnyun\.com\.cn/?', referer):
        raise ValueError('referer')
    ttl = max(0.0, min(600.0, remaining - 30))
    _liaoning_auth_cache[tenant_id] = (now + ttl, pull_key, referer)
    return pull_key, referer


def _liaoningresolve(local_id):
    import hashlib as _hashlib
    import json as _json
    import time as _time
    import urllib.parse as _up
    try:
        param = None
        for row in _liaoningCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        tenant_id, channel_id = param.split('|', 1)
        host, stream_host = _liaoning_TENANTS[tenant_id]
        deadline = _time.monotonic() + 7.5
        payload = _liaoning_request_json(
            'https://%s/cloud/apis/live/api/program/getPlayableUrl?domainId=%s' % (host, channel_id),
            host, deadline)
        data = payload.get('data') or {}
        if str(data.get('playableType') or '') != 'live':
            return ('', {})  # 官方当前只给回看的频道不列直播地址
        playable = data.get('playableUrl')
        if isinstance(playable, str):
            playable = _json.loads(playable)
        raw = str((playable or {}).get('m3u8') or '')
        parts = _up.urlsplit(raw)
        if parts.scheme != 'https' or parts.hostname != stream_host \
                or not parts.path.lower().endswith('.m3u8'):
            return ('', {})
        pull_key, referer = _liaoning_auth(tenant_id, channel_id, deadline)
        expires = int(_time.time()) + 1800
        digest = _hashlib.md5(
            ('%s-%d-0-0-%s' % (parts.path, expires, pull_key)).encode()).hexdigest()
        query = _up.parse_qsl(parts.query)
        query.append(('auth_key', '%d-0-0-%s' % (expires, digest)))
        url = _up.urlunsplit((parts.scheme, parts.netloc, parts.path,
                               _up.urlencode(query), ''))
        return (url, {'Referer': referer, 'User-Agent': _liaoning_UA})
    except Exception:
        return ('', {})


# ---------------------------------------------------------------- 大连
_dalianCHANNELS = [
    ('7', '大连新闻综合', '辽宁', '新闻综合频道'),
    ('8', '大连生活', '辽宁', '生活频道'),
    ('9', '大连文体', '辽宁', '文体频道'),
]
_dalian_API_ORIGIN = 'https://wan-dlrm.dlrm.cn'
_dalian_UA = 'DalianCloud/5.7.0 (Android; MediaX)'
_dalian_SERVER_PK = ('04195D1F93F950DDCC8C8384DD47DEBBD19B2897753686DE6B2EC87B583578325DF'
                     '9191865258EB22A08AEFE4AA5E0EAD59D0EFB0187B0649EEF9008222BD3DA22')
_dalian_APP_KEY = 'mediax-dev-app'
_dalian_APP_SECRET = '367bde41-4eae-4c59-b151-47fc1ce83153'
_dalian_auth_cache = [0, '']
_dalian_SM2_P = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF
_dalian_SM2_A = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFC
_dalian_SM2_B = 0x28E9FA9E9D9F5E344D5A9E4BCF6509A7F39789F515AB8F92DDBCBD414D940E93
_dalian_SM2_N = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFF7203DF6B21C6052B53BBF40939D54123
_dalian_SM2_G = (0x32C4AE2C1F1981195F9904466A39C9948FE30BBFF2660BE1715A4589334C74C7,
                 0xBC3736A2F4F6779C59BDCEE36B692153D0A9877CC62A474002DF32E52139F0A0)
_dalian_SM3_IV = (0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
                  0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E)


def _dalian_sm3(data):
    def rotl(x, n):
        n %= 32
        return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF if n else x & 0xFFFFFFFF

    length = len(data)
    padded = bytearray(data)
    padded.append(0x80)
    while len(padded) % 64 != 56:
        padded.append(0)
    padded += (length * 8).to_bytes(8, 'big')
    v = list(_dalian_SM3_IV)
    for off in range(0, len(padded), 64):
        block = padded[off:off + 64]
        w = [int.from_bytes(block[i:i + 4], 'big') for i in range(0, 64, 4)]
        for j in range(16, 68):
            x = w[j - 16] ^ w[j - 9] ^ rotl(w[j - 3], 15)
            p1 = x ^ rotl(x, 15) ^ rotl(x, 23)
            w.append((p1 ^ rotl(w[j - 13], 7) ^ w[j - 6]) & 0xFFFFFFFF)
        w2 = [w[j] ^ w[j + 4] for j in range(64)]
        a, b, c, d, e, f, g, h = v
        for j in range(64):
            t = 0x79CC4519 if j < 16 else 0x7A879D8A
            ss1 = rotl((rotl(a, 12) + e + rotl(t, j)) & 0xFFFFFFFF, 7)
            ss2 = ss1 ^ rotl(a, 12)
            if j < 16:
                tt1 = (a ^ b ^ c) + d + ss2 + w2[j]
                tt2 = (e ^ f ^ g) + h + ss1 + w[j]
            else:
                tt1 = ((a & b) | (a & c) | (b & c)) + d + ss2 + w2[j]
                tt2 = ((e & f) | ((~e) & g)) + h + ss1 + w[j]
            d, c, b, a = c, rotl(b, 9), a, tt1 & 0xFFFFFFFF
            h, g, f, e = g, rotl(f, 19), e, (rotl(tt2 & 0xFFFFFFFF, 9)
                                              ^ rotl(tt2 & 0xFFFFFFFF, 17)
                                              ^ (tt2 & 0xFFFFFFFF)) & 0xFFFFFFFF
        v = [(x ^ y) & 0xFFFFFFFF for x, y in zip(v, (a, b, c, d, e, f, g, h))]
    return b''.join(x.to_bytes(4, 'big') for x in v)


def _dalian_sm2_double(point):
    if point is None:
        return None
    x, y, z = point
    if y == 0:
        return None
    p = _dalian_SM2_P
    yy = y * y % p
    yyyy = yy * yy % p
    zz = z * z % p
    s = 4 * x * yy % p
    m = (3 * x * x + _dalian_SM2_A * zz % p * zz) % p
    nx = (m * m - 2 * s) % p
    ny = (m * (s - nx) - 8 * yyyy) % p
    nz = 2 * y * z % p
    return (nx, ny, nz)


def _dalian_sm2_add_mixed(point, affine):
    if point is None:
        return (affine[0], affine[1], 1)
    x, y, z = point
    p = _dalian_SM2_P
    zz = z * z % p
    u2 = affine[0] * zz % p
    s2 = affine[1] * z % p * zz % p
    h = (u2 - x) % p
    dy = (s2 - y) % p
    if h == 0:
        return None if dy else _dalian_sm2_double(point)
    hh = h * h % p
    i = 4 * hh % p
    j = h * i % p
    r = 2 * dy % p
    vv = x * i % p
    nx = (r * r - j - 2 * vv) % p
    ny = (r * (vv - nx) - 2 * y * j) % p
    nz = ((z + h) * (z + h) - zz - hh) % p
    return (nx, ny, nz)


def _dalian_sm2_mul(scalar, affine):
    if scalar <= 0 or scalar >= _dalian_SM2_N:
        raise ValueError('scalar')
    result = None
    for bit in bin(scalar)[2:]:
        if result is not None:
            result = _dalian_sm2_double(result)
        if bit == '1':
            result = _dalian_sm2_add_mixed(result, affine)
    if result is None:
        raise ValueError('infinity')
    x, y, z = result
    zinv = pow(z, _dalian_SM2_P - 2, _dalian_SM2_P)
    z2 = zinv * zinv % _dalian_SM2_P
    return (x * z2 % _dalian_SM2_P, y * z2 % _dalian_SM2_P * zinv % _dalian_SM2_P)


def _dalian_sm2_parse_point(raw):
    text = str(raw or '')
    if text[:2].lower() == '04':
        text = text[2:]
    if len(text) != 128:
        raise ValueError('point')
    point = (int(text[:64], 16), int(text[64:], 16))
    p = _dalian_SM2_P
    if point[0] >= p or point[1] >= p or (point[1] * point[1] - point[0] ** 3
                                           - _dalian_SM2_A * point[0] - _dalian_SM2_B) % p:
        raise ValueError('curve')
    return point


def _dalian_sm2_random_scalar():
    import os as _os
    while True:
        value = int.from_bytes(_os.urandom(32), 'big')
        if 0 < value < _dalian_SM2_N:
            return value


def _dalian_sm2_kdf(shared_xy, length):
    out = b''
    counter = 1
    while len(out) < length:
        out += _dalian_sm3(shared_xy + counter.to_bytes(4, 'big'))
        counter += 1
    return out[:length]


def _dalian_sm2_encrypt(public_key, plaintext):
    target = _dalian_sm2_parse_point(public_key)
    message = plaintext if isinstance(plaintext, bytes) else str(plaintext).encode()
    while True:
        ephemeral = _dalian_sm2_random_scalar()
        c1 = _dalian_sm2_mul(ephemeral, _dalian_SM2_G)
        shared = _dalian_sm2_mul(ephemeral, target)
        xy = shared[0].to_bytes(32, 'big') + shared[1].to_bytes(32, 'big')
        mask = _dalian_sm2_kdf(xy, len(message))
        if message and not any(mask):
            continue
        c2 = bytes(m ^ k for m, k in zip(message, mask))
        c3 = _dalian_sm3(shared[0].to_bytes(32, 'big') + message
                         + shared[1].to_bytes(32, 'big'))
        return ('%064x%064x' % c1) + c2.hex() + c3.hex()


def _dalian_sm2_decrypt(private_scalar, ciphertext):
    text = str(ciphertext or '')
    if text[:2].lower() == '04':
        text = text[2:]
    if len(text) < 192 or len(text) % 2:
        raise ValueError('cipher')
    c1 = _dalian_sm2_parse_point('04' + text[:128])
    c2 = bytes.fromhex(text[128:-64])
    c3 = text[-64:].lower()
    shared = _dalian_sm2_mul(private_scalar, c1)
    xy = shared[0].to_bytes(32, 'big') + shared[1].to_bytes(32, 'big')
    mask = _dalian_sm2_kdf(xy, len(c2))
    message = bytes(m ^ k for m, k in zip(c2, mask))
    digest = _dalian_sm3(shared[0].to_bytes(32, 'big') + message
                         + shared[1].to_bytes(32, 'big')).hex()
    if digest != c3:
        raise ValueError('integrity')
    return message


def _dalian_get_json(url, headers, deadline):
    import json as _json
    import time as _time
    import urllib.request as _ur
    req = _ur.Request(url, headers=headers)
    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))
    with _ur.urlopen(req, timeout=timeout) as resp:
        return _json.loads(resp.read(1048576).decode('utf-8', 'replace'))


def _dalian_token(deadline):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    now_ms = int(_time.time() * 1000)
    if _dalian_auth_cache[1] and _dalian_auth_cache[0] > now_ms + 30000:
        return _dalian_auth_cache[1]
    private_scalar = _dalian_sm2_random_scalar()
    public_point = _dalian_sm2_mul(private_scalar, _dalian_SM2_G)
    public_key = '04%064x%064x' % public_point
    query = _up.urlencode({
        'type': _dalian_sm2_encrypt(_dalian_SERVER_PK, 'app'),
        'key': _dalian_sm2_encrypt(_dalian_SERVER_PK, _dalian_APP_KEY),
        'secret': _dalian_sm2_encrypt(_dalian_SERVER_PK, _dalian_APP_SECRET),
        'publicKey': _dalian_sm2_encrypt(_dalian_SERVER_PK, public_key),
    })
    payload = _dalian_get_json(
        _dalian_API_ORIGIN + '/app/security/token?' + query,
        {'Accept': 'application/json', 'User-Agent': _dalian_UA}, deadline)
    if int(payload.get('status') if payload.get('status') is not None else -1) != 0 \
            or not isinstance(payload.get('data'), str):
        raise ValueError('token status')
    decoded = _json.loads(_dalian_sm2_decrypt(private_scalar, payload['data']).decode('utf-8'))
    token = str(decoded.get('token') or '')
    timeout = int(decoded.get('timeout') or 0)
    if not _re.fullmatch(r'app\.[A-Za-z0-9.]+', token) or timeout <= now_ms:
        raise ValueError('token content')
    _dalian_auth_cache[0] = timeout
    _dalian_auth_cache[1] = token
    return token


def _dalianresolve(local_id):
    import json as _json
    import re as _re
    import time as _time
    import urllib.parse as _up
    try:
        param = None
        for row in _dalianCHANNELS:
            if row[0] == local_id:
                param = row[3]
                break
        if not param:
            return ('', {})
        deadline = _time.monotonic() + 7.5
        token = _dalian_token(deadline)
        now_ms = int(_time.time() * 1000)
        ticket_plain = _json.dumps(
            {'token': token, 'timestamp': now_ms + 3 * 3600 * 1000,
             'secret': _dalian_APP_SECRET}, separators=(',', ':'))
        ticket = _dalian_sm2_encrypt(_dalian_SERVER_PK, ticket_plain)
        query = _up.urlencode({
            'siteID': '1', 'type': '1', 'appID': '1', 'siteId': '1',
            'curVersions': '2', 'appVersion': '5.7.0', 'longitude': '0',
            'latitude': '0', 'location': '', 'deviceId': 'iptv-dalian-extractor',
        })
        payload = _dalian_get_json(
            _dalian_API_ORIGIN + '/app/tv/channels?' + query,
            {'Accept': 'application/json', 'User-Agent': _dalian_UA,
             'ticket': ticket, 'source': 'APP'}, deadline)
        if int(payload.get('status') if payload.get('status') is not None else -1) != 0:
            return ('', {})
        channels = (payload.get('data') or {}).get('channels') or []
        for channel in channels:
            if int(channel.get('id') or 0) != int(local_id):
                continue
            if int(channel.get('siteID') or 0) != 1 or int(channel.get('type') or 0) != 1:
                return ('', {})
            if str(channel.get('name') or '').strip() != param:
                return ('', {})
            url = str(channel.get('liveUrl') or '')
            parts = _up.urlsplit(url)
            if parts.scheme != 'https' or parts.hostname != 'livepull.dlrm.cn' \
                    or not _re.fullmatch(r'/dlrm/[0-9a-f-]{36}\.m3u8', parts.path, _re.I):
                return ('', {})
            qs = dict(_up.parse_qsl(parts.query))
            if set(qs) != {'txSecret', 'txTime'} \
                    or not _re.fullmatch(r'[0-9a-f]{64}', qs.get('txSecret', ''), _re.I) \
                    or not _re.fullmatch(r'[0-9a-f]{8}', qs.get('txTime', ''), _re.I):
                return ('', {})
            if int(qs['txTime'], 16) <= int(_time.time()) + 60:
                return ('', {})
            return (url, {'Referer': _dalian_API_ORIGIN + '/', 'User-Agent': _dalian_UA})
        return ('', {})
    except Exception:
        return ('', {})


# 山东直播取流片段：省级台、青岛景观、市县台。播放时现抓官方地址。
# 青岛市台五路（新闻综合/生活服务/影视/都市/教育）分片带自定义封装加密，
# 普通播放器直连播不了、须本地代理逐片解密，本片段只回地址，故不收录。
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

# ---------------- 山东省级台 ----------------
_iqilu_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_iqilu_CHANNELS = [
    ('sdtv', '山东卫视', '山东', ('sdtv', '山东卫视')),
    ('qlpd', '齐鲁频道', '山东', ('qlpd', '齐鲁频道')),
    ('ggpd', '山东新闻', '山东', ('ggpd', '新闻频道')),
    ('typd', '山东体育休闲', '山东', ('typd', '体育休闲频道')),
    ('shpd', '山东生活', '山东', ('shpd', '生活频道')),
    ('zypd', '山东综艺', '山东', ('zypd', '综艺频道')),
    ('nkpd', '山东农科', '山东', ('nkpd', '农科频道')),
    ('yspd', '山东文旅', '山东', ('yspd', '文旅频道')),
    ('sepd', '山东少儿', '山东', ('sepd', '少儿频道')),
]
_iqilu_cache = {}


def _iqilu_sbox():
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


_iqilu_SBOX, _iqilu_INV_SBOX = _iqilu_sbox()
_iqilu_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def _iqilu_expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_iqilu_SBOX[t[1]] ^ _iqilu_RCON[i // 4 - 1],
                 _iqilu_SBOX[t[2]], _iqilu_SBOX[t[3]], _iqilu_SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _iqilu_xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF


def _iqilu_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _iqilu_xtime(a)
        b >>= 1
    return r


def _iqilu_aes_block(block, w, decrypt=False):
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]

    def add_rk(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    def sub(inv=False):
        box = _iqilu_INV_SBOX if inv else _iqilu_SBOX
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
                s[0][c] = _iqilu_mul(a[0], 14) ^ _iqilu_mul(a[1], 11) ^ _iqilu_mul(a[2], 13) ^ _iqilu_mul(a[3], 9)
                s[1][c] = _iqilu_mul(a[0], 9) ^ _iqilu_mul(a[1], 14) ^ _iqilu_mul(a[2], 11) ^ _iqilu_mul(a[3], 13)
                s[2][c] = _iqilu_mul(a[0], 13) ^ _iqilu_mul(a[1], 9) ^ _iqilu_mul(a[2], 14) ^ _iqilu_mul(a[3], 11)
                s[3][c] = _iqilu_mul(a[0], 11) ^ _iqilu_mul(a[1], 13) ^ _iqilu_mul(a[2], 9) ^ _iqilu_mul(a[3], 14)
            else:
                s[0][c] = _iqilu_mul(a[0], 2) ^ _iqilu_mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _iqilu_mul(a[1], 2) ^ _iqilu_mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _iqilu_mul(a[2], 2) ^ _iqilu_mul(a[3], 3)
                s[3][c] = _iqilu_mul(a[0], 3) ^ a[1] ^ a[2] ^ _iqilu_mul(a[3], 2)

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


def _iqilu_aes_cbc(data, key, decrypt=False):
    # IV 为 16 个 ASCII '0'，PKCS7 填充
    w = _iqilu_expand_key(key)
    iv = b'0' * 16
    out = b''
    if not decrypt:
        pad = 16 - len(data) % 16
        data = data + bytes([pad]) * pad
        prev = iv
        for i in range(0, len(data), 16):
            blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
            prev = _iqilu_aes_block(blk, w)
            out += prev
        return out
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _iqilu_aes_block(blk, w, decrypt=True)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
    return out


def _iqilu_http(url, headers, timeout, data=None):
    req = _iqilu_urlreq.Request(url, data=data, headers=headers)
    with _iqilu_urlreq.urlopen(req, timeout=max(0.5, timeout)) as resp:
        return resp.read(1048576).decode('utf-8', 'replace')


def _iqilu_capture(html, name):
    m = _iqilu_re.search(r'\bvar\s+' + name + r"\s*=\s*[\"']([^\"']+)[\"']", html or '')
    return m.group(1).strip() if m else ''


def _iqilu_channel_info(slug, page_name, deadline):
    hit = _iqilu_cache.get(slug)
    if hit and hit[0] > _iqilu_time.time():
        return hit[1]
    page = 'https://v.iqilu.com/live/%s/' % slug
    html = _iqilu_http(page, {'User-Agent': _iqilu_UA,
                              'Accept': 'text/html,application/xhtml+xml'},
                       deadline - _iqilu_time.time())
    cid = _iqilu_capture(html, '_pdCid')
    endpoint = _iqilu_capture(html, 'dF') + _iqilu_capture(html, 'aF')
    sign_secret = _iqilu_capture(html, 'mxpx')
    aes_key = _iqilu_capture(html, 'aly')
    if not _iqilu_re.match(r'^\d{1,8}$', cid):
        return None
    if _iqilu_capture(html, '_pdName') != page_name:
        return None
    if endpoint != 'https://feiying.litenews.cn/api/v1/auth/exchange':
        return None
    if len(sign_secret.encode()) != 16 or len(aes_key.encode()) != 16:
        # 页面不再写死密钥时向官网密钥接口现取
        text = _iqilu_http('https://feiying.litenews.cn/api/v1/auth/pulse',
                           {'User-Agent': _iqilu_UA, 'Origin': 'https://v.iqilu.com',
                            'Referer': 'https://v.iqilu.com/', 'Accept': '*/*'},
                           deadline - _iqilu_time.time())
        payload = _iqilu_json.loads(text)
        data = payload.get('data') or {}
        aes_key = str(data.get('a') or '')
        sign_secret = str(data.get('b') or '')
        if int(payload.get('code') or 0) != 1:
            return None
        if len(sign_secret.encode()) != 16 or len(aes_key.encode()) != 16:
            return None
    info = (cid, endpoint, sign_secret, aes_key)
    _iqilu_cache[slug] = (_iqilu_time.time() + 3600, info)
    return info


def _iqilu_resolve(local_id):
    try:
        row = None
        for item in _iqilu_CHANNELS:
            if item[0] == local_id:
                row = item
                break
        if row is None:
            return ('', {})
        slug, page_name = row[3]
        deadline = _iqilu_time.time() + 8
        info = _iqilu_channel_info(slug, page_name, deadline)
        if not info:
            return ('', {})
        cid, endpoint, sign_secret, aes_key = info
        ts = str(int(_iqilu_time.time() * 1000))
        sign = _iqilu_hashlib.md5((cid + ts + sign_secret).encode()).hexdigest()
        body_plain = _iqilu_json.dumps({'channelMark': cid}).encode()
        body = _iqilu_base64.b64encode(
            _iqilu_aes_cbc(body_plain, aes_key.encode())).decode()
        page = 'https://v.iqilu.com/live/%s/' % slug
        text = _iqilu_http('%s?t=%s&s=%s' % (endpoint, ts, sign),
                           {'Content-Type': 'text/plain', 'User-Agent': _iqilu_UA,
                            'Origin': 'https://v.iqilu.com', 'Referer': page,
                            'Accept': '*/*'},
                           deadline - _iqilu_time.time(),
                           data=body.encode())
        plain = _iqilu_aes_cbc(_iqilu_base64.b64decode(text.strip()),
                               aes_key.encode(), decrypt=True)
        payload = _iqilu_json.loads(plain.decode('utf-8'))
        url = str(payload.get('data') or '').strip()
        if int(payload.get('code') or 0) != 1:
            _iqilu_cache.pop(slug, None)
            return ('', {})
        if not _iqilu_re.match(r'^https://([a-z0-9-]+\.)*iqilu\.com/\S+\.m3u8(\?\S*)?$', url):
            return ('', {})
        return (url, {'User-Agent': _iqilu_UA, 'Referer': page})
    except Exception:
        return ('', {})


# ---------------- 青岛市台（跳过，见文件头说明） ----------------
_qingdao_CHANNELS = []


def _qingdao_resolve(local_id):
    return ('', {})


# ---------------- 青岛景观 ----------------
_qtv_UA = ('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36')
_qtv_CHANNELS = [
    ('014282221', '五四广场', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/28/014282221.shtml',
      'https://video10.qtv.com.cn/aqdwsgc2022/manifest.m3u8')),
    ('014282223', '奥帆中心', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/28/014282223.shtml',
      'https://video10.qtv.com.cn/aqdafzx2022/manifest.m3u8')),
    ('014283886', '快速路大润发方向', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283886.shtml',
      'https://video10.qtv.com.cn/sxt1/manifest.m3u8')),
    ('014283895', '胶宁高架福州路口', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283895.shtml',
      'https://video10.qtv.com.cn/sxt3/manifest.m3u8')),
    ('014283894', '胶宁高架银川西路口', '山东',
     ('https://www.qtv.com.cn/live/system/2017/04/29/014283894.shtml',
      'https://video10.qtv.com.cn/sxt2/manifest.m3u8')),
]


def _qtv_resolve(local_id):
    row = None
    for item in _qtv_CHANNELS:
        if item[0] == local_id:
            row = item
            break
    if row is None:
        return ('', {})
    page_url, fallback_url = row[3]
    try:
        req = _qtv_urlreq.Request(page_url, headers={
            'Accept': 'text/html,*/*',
            'Referer': 'https://www.qtv.com.cn/live/citylive/',
            'User-Agent': _qtv_UA})
        with _qtv_urlreq.urlopen(req, timeout=8) as resp:
            html = resp.read(1048576).decode('utf-8', 'replace')
        m = _qtv_re.search(r"\bvideoUrl\s*:\s*[\"']([^\"']+)[\"']", html, _qtv_re.I)
        url = (m.group(1).strip() if m else '')
        url = _qtv_re.sub(r'^http:', 'https:', url, flags=_qtv_re.I)
        if _qtv_re.match(r'^https://video10\.qtv\.com\.cn/[A-Za-z0-9_-]+/manifest\.m3u8$', url):
            return (url, {'User-Agent': _qtv_UA})
    except Exception:
        pass
    # 页面本轮取不到时用已核验的固定地址
    return (fallback_url, {'User-Agent': _qtv_UA})


# ---------------- 山东市县台 ----------------
_shandongcounties_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                        '(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36')
_shandongcounties_cache = {}
_shandongcounties_CHANNELS = [
    ('171-2', '长清综合', '山东', (171, 2)),
    ('171-20', '长清生活', '山东', (171, 20)),
    ('303-1', '济铁频道', '山东', (303, 1)),
    ('85-1', '济阳综合', '山东', (85, 1)),
    ('85-2', '济阳影视', '山东', (85, 2)),
    ('261-1', '历城新闻综合', '山东', (261, 1)),
    ('257-1', '平阴综合', '山东', (257, 1)),
    ('97-1', '商河综合', '山东', (97, 1)),
    ('97-2', '商河影视', '山东', (97, 2)),
    ('195-1', '章丘综合', '山东', (195, 1)),
    ('195-2', '章丘二套', '山东', (195, 2)),
    ('403-5', '城阳电视台', '山东', (403, 5)),
    ('227-1', '黄岛综合', '山东', (227, 1)),
    ('227-3', '黄岛生活', '山东', (227, 3)),
    ('221-2', '即墨综合', '山东', (221, 2)),
    ('221-3', '即墨生活服务', '山东', (221, 3)),
    ('305-1', '胶州综合', '山东', (305, 1)),
    ('305-3', '胶州生活', '山东', (305, 3)),
    ('173-1', '李沧频道', '山东', (173, 1)),
    ('295-1', '崂山频道', '山东', (295, 1)),
    ('253-1', '莱西综合', '山东', (253, 1)),
    ('253-3', '莱西生活', '山东', (253, 3)),
    ('45-4', '平度综合', '山东', (45, 4)),
    ('45-5', '平度生活服务', '山东', (45, 5)),
    ('101-1', '张店一套', '山东', (101, 1)),
    ('101-6', '张店二套', '山东', (101, 6)),
    ('75-1', '淄川新闻', '山东', (75, 1)),
    ('75-2', '淄川生活', '山东', (75, 2)),
    ('17-8', '博山新闻', '山东', (17, 8)),
    ('17-9', '博山图文', '山东', (17, 9)),
    ('151-6', '临淄新闻综合', '山东', (151, 6)),
    ('151-7', '临淄生活服务', '山东', (151, 7)),
    ('259-1', '周村新闻', '山东', (259, 1)),
    ('259-3', '周村生活', '山东', (259, 3)),
    ('23-15', '桓台一套', '山东', (23, 15)),
    ('23-16', '桓台二套', '山东', (23, 16)),
    ('61-1', '高青一套', '山东', (61, 1)),
    ('61-2', '高青二套', '山东', (61, 2)),
    ('203-6', '沂源综合', '山东', (203, 6)),
    ('203-7', '沂源生活', '山东', (203, 7)),
    ('401-1', '淄博高新', '山东', (401, 1)),
    ('233-1', '枣庄市中', '山东', (233, 1)),
    ('37-8', '薛城新闻综合', '山东', (37, 8)),
    ('209-1', '峄城综合', '山东', (209, 1)),
    ('185-2', '台儿庄新闻综合', '山东', (185, 2)),
    ('243-1', '山亭综合', '山东', (243, 1)),
    ('103-2', '滕州新闻综合', '山东', (103, 2)),
    ('537-1', '东营新闻综合', '山东', (537, 1)),
    ('537-3', '东营公共', '山东', (537, 3)),
    ('537-7', '东营科教', '山东', (537, 7)),
    ('163-5', '东营区新闻综合', '山东', (163, 5)),
    ('163-7', '东营区科教影视', '山东', (163, 7)),
    ('269-3', '垦利新闻综合', '山东', (269, 3)),
    ('153-1', '利津综合', '山东', (153, 1)),
    ('153-3', '利津文化生活', '山东', (153, 3)),
    ('237-1', '广饶新闻综合', '山东', (237, 1)),
    ('237-5', '广饶科教文艺', '山东', (237, 5)),
    ('281-1', '牟平综合', '山东', (281, 1)),
    ('245-4', '莱山综合', '山东', (245, 4)),
    ('245-6', '莱山影视', '山东', (245, 6)),
    ('189-4', '福山综合', '山东', (189, 4)),
    ('189-5', '福山生活', '山东', (189, 5)),
    ('109-1', '蓬莱综合', '山东', (109, 1)),
    ('109-2', '蓬莱综艺', '山东', (109, 2)),
    ('175-1', '长岛电视台', '山东', (175, 1)),
    ('57-1', '龙口综合', '山东', (57, 1)),
    ('57-2', '龙口生活', '山东', (57, 2)),
    ('241-4', '莱阳新闻综合', '山东', (241, 4)),
    ('241-7', '莱阳民生综艺', '山东', (241, 7)),
    ('239-1', '莱州综合', '山东', (239, 1)),
    ('55-2', '招远综合', '山东', (55, 2)),
    ('55-4', '招远综艺', '山东', (55, 4)),
    ('165-12', '栖霞综合', '山东', (165, 12)),
    ('165-14', '栖霞苹果', '山东', (165, 14)),
    ('255-1', '海阳综合', '山东', (255, 1)),
    ('635-1', '潍坊新闻综合', '山东', (635, 1)),
    ('635-5', '潍坊经济生活', '山东', (635, 5)),
    ('635-7', '潍坊影视综艺', '山东', (635, 7)),
    ('635-9', '潍坊科教文旅', '山东', (635, 9)),
    ('15-3', '潍城电视台', '山东', (15, 3)),
    ('133-1', '寒亭新闻', '山东', (133, 1)),
    ('285-1', '坊子新闻综合', '山东', (285, 1)),
    ('127-17', '奎文电视台', '山东', (127, 17)),
    ('421-14', '潍坊高新区', '山东', (421, 14)),
    ('199-1', '潍坊滨海新闻综合', '山东', (199, 1)),
    ('125-2', '青州综合', '山东', (125, 2)),
    ('125-3', '青州文化旅游', '山东', (125, 3)),
    ('115-23', '诸城新闻综合', '山东', (115, 23)),
    ('115-25', '诸城生活娱乐', '山东', (115, 25)),
    ('279-1', '寿光综合', '山东', (279, 1)),
    ('279-3', '寿光蔬菜', '山东', (279, 3)),
    ('137-3', '安丘新闻综合', '山东', (137, 3)),
    ('137-4', '安丘民生', '山东', (137, 4)),
    ('71-24', '高密新闻综合', '山东', (71, 24)),
    ('71-38', '高密党建农科', '山东', (71, 38)),
    ('47-1', '昌邑新闻综合', '山东', (47, 1)),
    ('47-2', '昌邑经济生活', '山东', (47, 2)),
    ('205-39', '临朐新闻', '山东', (205, 39)),
    ('1-3', '昌乐电视台', '山东', (1, 3)),
    ('73-8', '任城新闻综合', '山东', (73, 8)),
    ('73-9', '任城影视娱乐', '山东', (73, 9)),
    ('231-1', '兖州综合', '山东', (231, 1)),
    ('231-3', '兖州生活', '山东', (231, 3)),
    ('13-1', '曲阜综合', '山东', (13, 1)),
    ('181-1', '邹城综合', '山东', (181, 1)),
    ('181-4', '邹城文化生活', '山东', (181, 4)),
    ('53-4', '微山综合', '山东', (53, 4)),
    ('53-5', '微山二套', '山东', (53, 5)),
    ('63-5', '鱼台综合', '山东', (63, 5)),
    ('63-15', '鱼台生活', '山东', (63, 15)),
    ('129-2', '金乡综合', '山东', (129, 2)),
    ('129-4', '金乡生活', '山东', (129, 4)),
    ('273-1', '嘉祥新闻综合', '山东', (273, 1)),
    ('273-3', '嘉祥生活', '山东', (273, 3)),
    ('301-1', '汶上综合', '山东', (301, 1)),
    ('117-5', '泗水综合', '山东', (117, 5)),
    ('117-6', '泗水生活', '山东', (117, 6)),
    ('89-1', '梁山综合', '山东', (89, 1)),
    ('263-1', '泰山频道', '山东', (263, 1)),
    ('293-1', '岱岳电视台', '山东', (293, 1)),
    ('59-2', '新泰综合', '山东', (59, 2)),
    ('59-3', '新泰乡村', '山东', (59, 3)),
    ('51-18', '肥城综合', '山东', (51, 18)),
    ('51-6', '肥城生活', '山东', (51, 6)),
    ('123-1', '宁阳综合', '山东', (123, 1)),
    ('123-7', '宁阳二套', '山东', (123, 7)),
    ('187-9', '东平综合', '山东', (187, 9)),
    ('187-11', '东平民生', '山东', (187, 11)),
    ('157-1', '威海新闻综合', '山东', (157, 1)),
    ('157-3', '威海都市生活', '山东', (157, 3)),
    ('157-12', '威海海洋', '山东', (157, 12)),
    ('213-5', '环翠综合', '山东', (213, 5)),
    ('91-7', '文登一台', '山东', (91, 7)),
    ('91-8', '文登二台', '山东', (91, 8)),
    ('77-10', '荣成综合', '山东', (77, 10)),
    ('77-11', '荣成生活', '山东', (77, 11)),
    ('143-8', '乳山综合', '山东', (143, 8)),
    ('143-9', '乳山生活', '山东', (143, 9)),
    ('289-1', '岚山电视台', '山东', (289, 1)),
    ('159-23', '莒县综合', '山东', (159, 23)),
    ('159-27', '莒县生活', '山东', (159, 27)),
    ('299-10', '五莲综合', '山东', (299, 10)),
    ('299-12', '五莲文化旅游', '山东', (299, 12)),
    ('201-1', '兰山电视台', '山东', (201, 1)),
    ('147-1', '罗庄综合', '山东', (147, 1)),
    ('147-17', '罗庄影视', '山东', (147, 17)),
    ('191-1', '河东综合', '山东', (191, 1)),
    ('191-2', '河东影视', '山东', (191, 2)),
    ('145-1', '沂水综合', '山东', (145, 1)),
    ('145-2', '沂水生活', '山东', (145, 2)),
    ('113-131', '兰陵综合', '山东', (113, 131)),
    ('113-133', '兰陵公共', '山东', (113, 133)),
    ('83-1', '郯城一套', '山东', (83, 1)),
    ('83-2', '郯城二套', '山东', (83, 2)),
    ('177-6', '沂南综合', '山东', (177, 6)),
    ('177-7', '沂南红色影视', '山东', (177, 7)),
    ('345-4', '平邑综合', '山东', (345, 4)),
    ('345-14', '平邑生活', '山东', (345, 14)),
    ('41-119', '费县综合', '山东', (41, 119)),
    ('41-117', '费县生活', '山东', (41, 117)),
    ('161-13', '蒙阴综合', '山东', (161, 13)),
    ('161-15', '蒙阴二套', '山东', (161, 15)),
    ('105-4', '莒南综合', '山东', (105, 4)),
    ('105-5', '莒南影视', '山东', (105, 5)),
    ('167-3', '临沭一套', '山东', (167, 3)),
    ('167-4', '临沭二套', '山东', (167, 4)),
    ('179-1', '德州新闻综合', '山东', (179, 1)),
    ('179-2', '德州经济生活', '山东', (179, 2)),
    ('215-6', '陵城综合', '山东', (215, 6)),
    ('267-1', '乐陵新闻综合', '山东', (267, 1)),
    ('267-5', '乐陵城市生活', '山东', (267, 5)),
    ('49-3', '临邑一套', '山东', (49, 3)),
    ('193-1', '宁津综合', '山东', (193, 1)),
    ('19-2', '平原综合', '山东', (19, 2)),
    ('251-8', '齐河综合', '山东', (251, 8)),
    ('5-9', '庆云综合', '山东', (5, 9)),
    ('5-7', '庆云生活', '山东', (5, 7)),
    ('33-4', '武城综合', '山东', (33, 4)),
    ('33-6', '武城综艺影视', '山东', (33, 6)),
    ('223-1', '夏津综合', '山东', (223, 1)),
    ('223-2', '夏津公共', '山东', (223, 2)),
    ('235-1', '禹城综合', '山东', (235, 1)),
    ('235-3', '禹城综艺', '山东', (235, 3)),
    ('265-1', '东昌综合', '山东', (265, 1)),
    ('31-6', '茌平综合', '山东', (31, 6)),
    ('31-8', '茌平生活', '山东', (31, 8)),
    ('65-2', '临清综合', '山东', (65, 2)),
    ('65-5', '临清经济信息', '山东', (65, 5)),
    ('183-1', '莘县综合', '山东', (183, 1)),
    ('183-5', '莘县二台', '山东', (183, 5)),
    ('81-1', '阳谷综合', '山东', (81, 1)),
    ('81-10', '阳谷影视', '山东', (81, 10)),
    ('95-22', '东阿新闻综合', '山东', (95, 22)),
    ('95-29', '东阿综合信息', '山东', (95, 29)),
    ('79-1', '冠县综合', '山东', (79, 1)),
    ('43-1', '高唐综合', '山东', (43, 1)),
    ('43-5', '高唐综艺', '山东', (43, 5)),
    ('249-35', '滨城电视台', '山东', (249, 35)),
    ('11-15', '邹平综合', '山东', (11, 15)),
    ('11-16', '邹平民生', '山东', (11, 16)),
    ('211-2', '惠民综合', '山东', (211, 2)),
    ('211-3', '惠民公共文化', '山东', (211, 3)),
    ('217-1', '阳信新闻', '山东', (217, 1)),
    ('169-1', '无棣综合', '山东', (169, 1)),
    ('169-21', '无棣综艺', '山东', (169, 21)),
    ('277-1', '沾化综合', '山东', (277, 1)),
    ('277-9', '沾化综艺', '山东', (277, 9)),
    ('207-3', '博兴综合', '山东', (207, 3)),
    ('207-4', '博兴生活', '山东', (207, 4)),
    ('219-6', '牡丹区新闻综合', '山东', (219, 6)),
    ('219-17', '牡丹区综艺', '山东', (219, 17)),
    ('27-7', '定陶综合', '山东', (27, 7)),
    ('27-8', '定陶综艺', '山东', (27, 8)),
    ('87-2', '曹县综合', '山东', (87, 2)),
    ('155-2', '单县新闻综合', '山东', (155, 2)),
    ('155-13', '单县经典剧场', '山东', (155, 13)),
    ('131-1', '成武综合', '山东', (131, 1)),
    ('131-2', '成武综艺', '山东', (131, 2)),
    ('139-1', '巨野综合', '山东', (139, 1)),
    ('135-3', '郓城综合', '山东', (135, 3)),
    ('135-2', '郓城民生综艺', '山东', (135, 2)),
    ('141-186', '鄄城综合', '山东', (141, 186)),
    ('141-274', '鄄城综艺', '山东', (141, 274)),
    ('111-2', '东明新闻综合', '山东', (111, 2)),
]


def _shandongcounties_resolve(local_id):
    try:
        row = None
        for item in _shandongcounties_CHANNELS:
            if item[0] == local_id:
                row = item
                break
        if row is None:
            return ('', {})
        org, cid = row[3]
        hit = _shandongcounties_cache.get(org)
        if hit and hit[0] > _shandongcounties_time.time():
            streams = hit[1]
        else:
            url = 'https://app.litenews.cn/v1/app/play/tv/live?orgid=%d' % org
            req = _shandongcounties_urlreq.Request(
                url, headers={'User-Agent': _shandongcounties_UA})
            with _shandongcounties_urlreq.urlopen(req, timeout=8) as resp:
                payload = _shandongcounties_json.loads(
                    resp.read(524288).decode('utf-8', 'replace'))
            if int(payload.get('code') or 0) != 1 or not isinstance(payload.get('data'), list):
                return ('', {})
            streams = {}
            for entry in payload['data']:
                try:
                    eid = int(entry.get('id'))
                except Exception:
                    continue
                stream = str(entry.get('stream') or '').strip()
                if stream.startswith(('http://', 'https://')) and ' ' not in stream:
                    streams[eid] = stream
            _shandongcounties_cache[org] = (
                _shandongcounties_time.time() + 1200, streams)
        stream = streams.get(cid, '')
        if not stream:
            return ('', {})
        return (stream, {'User-Agent': _shandongcounties_UA})
    except Exception:
        return ('', {})


# 港澳与平台直播取流片段：播放时现抓官方地址，失败返回 ('', {})。
# 广电云整模块跳过：其清单地址只对保持在线的会话有效，须两条 WebSocket
# 持续保活并经本机中继刷新清单，单给播放器直连地址约 20-60 秒即 403，
# 本片段的直连形态拿不到可用地址，故不收录其频道（源表 223 路）。

_cztvCHANNELS = [
    ('cztv-101', '浙江卫视', '浙江地方', '101'),
    ('cztv-102', '钱江都市', '浙江地方', '102'),
    ('cztv-103', '浙江经济生活', '浙江地方', '103'),
    ('cztv-104', '浙江教科影视', '浙江地方', '104'),
    ('cztv-106', '浙江民生休闲', '浙江地方', '106'),
    ('cztv-107', '浙江新闻', '浙江地方', '107'),
    ('cztv-108', '浙江少儿', '浙江地方', '108'),
    ('cztv-110', '浙江国际', '浙江地方', '110'),
    ('cztv-112', '之江纪录', '浙江地方', '112'),
]

_guangdianyunCHANNELS = []

_fengshowsCHANNELS = [
    ('fengshows-info', '凤凰资讯', '香港', '7c96b084-60e1-40a9-89c5-682b994fb680'),
    ('fengshows-chinese', '凤凰中文', '香港', 'f7f48462-9b13-485b-8101-7b54716411ec'),
    ('fengshows-hongkong', '凤凰香港', '香港', '15e02d92-1698-416c-af2f-3e9a872b4d78'),
]

_hkstvCHANNELS = [
    ('hkstv-live', '香港卫视', '香港', 'live'),
]

_lotustvCHANNELS = [
    ('lotustv-live', '澳门莲花卫视', '澳门', 'live'),
]

_tdmCHANNELS = [
    ('tdm-ctvp', '澳视澳门', '澳门', 'https://live3.tdm.com.mo/ch1/ch1.live/playlist.m3u8'),
    ('tdm-ptvp', '澳视葡文', '澳门', 'https://live3.tdm.com.mo/ch2/ch2.live/playlist.m3u8'),
    ('tdm-sports', '澳门体育', '澳门', 'https://live3.tdm.com.mo/ch4/sport_ch4.live/playlist.m3u8'),
    ('tdm-info', '澳门资讯', '澳门', 'https://live3.tdm.com.mo/ch5/info_ch5.live/playlist.m3u8'),
    ('tdm-variety', '澳门综艺', '澳门', 'https://live3.tdm.com.mo/ch6/hd_ch6.live/playlist.m3u8'),
    ('tdm-satellite', '澳门-Macau', '澳门', 'https://live3.tdm.com.mo/ch3/ch3.live/playlist.m3u8'),
]

_ipandaCHANNELS = [
    ('ipanda-chengdu', '成都基地 24小时', '央视频道50', 'dyn|ipanda|https://live.ipanda.com/xmcd/'),
    ('ipanda-chengdu-adult-a', '成都·成年园A', '央视频道50', 'fix|xiongmao01'),
    ('ipanda-chengdu-adult-b', '成都·成年园B', '央视频道50', 'fix|xiongmao02'),
    ('ipanda-chengdu-villa-6-a', '成都·六号别墅A', '央视频道50', 'fix|xiongmao03'),
    ('ipanda-chengdu-villa-6-b', '成都·六号别墅B', '央视频道50', 'fix|xiongmao04'),
    ('ipanda-chengdu-nursery-a', '成都·幼儿园A', '央视频道50', 'fix|xiongmao05'),
    ('ipanda-chengdu-nursery-b', '成都·幼儿园B', '央视频道50', 'fix|xiongmao06'),
    ('ipanda-chengdu-mother-cub-a', '成都·母子园A', '央视频道50', 'fix|xiongmao07'),
    ('ipanda-chengdu-mother-cub-b', '成都·母子园B', '央视频道50', 'fix|xiongmao08'),
    ('ipanda-chengdu-villa-1-a', '成都·一号别墅A', '央视频道50', 'fix|xiongmao09'),
    ('ipanda-chengdu-villa-1-b', '成都·一号别墅B', '央视频道50', 'fix|xiongmao10'),
    ('ipanda-dujiangyan', '都江堰 24小时', '央视频道50', 'dyn|ipanda1000|https://live.ipanda.com/xmwl/index.shtml'),
    ('ipanda-dujiangyan-jifu-a', '都江堰·吉福A', '央视频道50', 'fix|xiongmao11'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-a', '都江堰·瑞喜、乔怡A', '央视频道50', 'fix|xiongmao12'),
    ('ipanda-dujiangyan-xinqiao', '都江堰·新乔', '央视频道50', 'fix|xiongmao13'),
    ('ipanda-dujiangyan-qingling', '都江堰·青灵', '央视频道50', 'fix|xiongmao14'),
    ('ipanda-dujiangyan-youyou', '都江堰·优悠', '央视频道50', 'fix|xiongmao15'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-b', '都江堰·瑞喜、乔怡B', '央视频道50', 'fix|xiongmao16'),
    ('ipanda-dujiangyan-jifu-b', '都江堰·吉福B', '央视频道50', 'fix|xiongmao18'),
    ('ipanda-dujiangyan-chunye-qiuye', '都江堰·春野、秋野', '央视频道50', 'fix|xiongmao20'),
    ('ipanda-jiangsu-dafeng-milu', '江苏大丰麋鹿国家级自然保护区', '央视频道50', 'dyn|xiongmao23|https://live.ipanda.com/zxwz/milu/index.shtml'),
    ('ipanda-yunnan-baima-snow-mountain', '云南白马雪山自然保护区', '央视频道50', 'dyn|xiongmao24|https://live.ipanda.com/zxwz/bmxs/index.shtml'),
]

_mgtvCHANNELS = [
    ('mgtv-287', '金鹰卡通', '湖南', '287'),
    ('mgtv-280', '湖南经视', '湖南', '280'),
    ('mgtv-344', '湖南娱乐', '湖南', '344'),
    ('mgtv-221', '湖南电影', '湖南', '221'),
    ('mgtv-346', '湖南都市', '湖南', '346'),
    ('mgtv-484', '湖南电视剧', '湖南', '484'),
    ('mgtv-316', '金鹰纪实', '湖南', '316'),
    ('mgtv-261', '湖南爱晚', '湖南', '261'),
    ('mgtv-229', '湖南国际', '湖南', '229'),
    ('mgtv-218', '快乐垂钓', '湖南', '218'),
    ('mgtv-269', '长沙新闻综合', '湖南', '269'),
    ('mgtv-254', '长沙政法', '湖南', '254'),
]

_cztvUA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
_batch8UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _batch8get(url, headers, timeout=6):
    import gzip
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(1048576)
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    return raw.decode('utf-8', 'replace')


def _batch8param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None


def _cztvresolve(local_id):
    import hashlib
    import json
    import time
    import urllib.parse
    param = _batch8param(_cztvCHANNELS, local_id)
    if not param:
        return ('', {})
    try:
        text = _batch8get(
            'https://zlive-das.cztv.com/zapp/live/tv/channel/playInfo?channelId=%s&platform=WEB' % param,
            {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/',
             'Accept': 'application/json'}, timeout=6)
        payload = json.loads(text)
        if payload.get('success') is not True or int(payload.get('code') or 0) != 200:
            return ('', {})
        streams = (payload.get('data') or {}).get('multiBitrateStreamList') or []
        by_code = {}
        for stream in streams:
            by_code.setdefault(str(stream.get('bitrateCode') or '').upper(), stream)
        ordered = [by_code[c] for c in ('1080P', '720P') if c in by_code]
        ordered += [s for s in streams
                    if str(s.get('bitrateCode') or '').upper() not in ('AUDIO', '1080P', '720P')]
        # 多节点逐个签+验拉清单，通的给播放器；1080P全坏降720P同法，
        # 全坏/超预算回1080P首节点不回空（坏节点排第一整台死的实证修复）
        candidates, seen = [], set()
        for stream in ordered:
            for raw in stream.get('urlList') or []:
                url = str(raw or '').strip()
                parts = urllib.parse.urlsplit(url)
                if parts.scheme not in ('http', 'https') or not parts.path.lower().endswith('.m3u8'):
                    continue
                key = parts.netloc + parts.path
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(parts)
        if not candidates:
            return ('', {})
        header = {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/'}
        def _sign(parts):
            ts = str(int(time.time() * 1000))
            digest = hashlib.md5(
                ('%s-%s-0-0-CHWr9VybUeBZE1VB' % (parts.path, ts)).encode()).hexdigest()
            query = urllib.parse.parse_qsl(parts.query)
            query.append(('auth_key', '%s-0-0-%s' % (ts, digest)))
            return urllib.parse.urlunsplit(
                (parts.scheme, parts.netloc, parts.path,
                 urllib.parse.urlencode(query), ''))
        deadline = time.time() + 15
        first_signed = ''
        for parts in candidates:
            signed = _sign(parts)
            if not first_signed:
                first_signed = signed
            remain = deadline - time.time()
            if remain <= 0.6:
                break
            if _direct_verify(signed, header, timeout=min(3, remain)):
                return (signed, header)
        return (first_signed, header)
    except Exception:
        pass
    return ('', {})


def _guangdianyunresolve(local_id):
    # 需在线会话保活加中继刷新清单，直连拿不到，见文件头说明。
    return ('', {})


def _fengshowsresolve(local_id):
    import json
    import urllib.parse
    param = _batch8param(_fengshowsCHANNELS, local_id)
    if not param:
        return ('', {})
    headers = {'Accept': 'application/json', 'fengshows-client': 'app(fs-web,1000000);',
               'User-Agent': _batch8UA}
    try:
        detail = json.loads(_batch8get(
            'https://api.fengshows.cn/hub/resource/live/%s?platform=web' % param,
            headers, timeout=6))
        if 'status' in detail and str(detail.get('status')) != '0':
            return ('', {})
        info = detail.get('data') or detail
        if info.get('available') == 0 or info.get('region_unauthorized') \
                or info.get('live_type') != 'tv':
            return ('', {})
        # 游客档 hd（480p），无需登录；登录档需账号凭证，不在本片段范围。
        ticket = json.loads(_batch8get(
            'https://api.fengshows.cn/hub/live/auth-url?' + urllib.parse.urlencode(
                {'live_qa': 'hd', 'live_id': param}), headers, timeout=6))
        if str(ticket.get('status')) != '0':
            return ('', {})
        url = str((ticket.get('data') or {}).get('live_url') or '')
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ('http', 'https') \
                or not (parts.hostname or '').endswith(('fengshows.cn', 'fengshows.com')) \
                or not parts.path.lower().endswith('.flv'):
            return ('', {})
        return (url, {'User-Agent': _batch8UA})
    except Exception:
        return ('', {})


def _hkstvresolve(local_id):
    import json
    import re
    import urllib.parse
    if not _batch8param(_hkstvCHANNELS, local_id):
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Referer': 'https://hkstv.tv/',
               'Accept': 'application/json, text/plain, */*'}
    try:
        channel = json.loads(_batch8get(
            'https://hkstv.tv/services/live/default', headers, timeout=6))
        source_id = str((channel.get('data') or {}).get('sourceid') or '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', source_id):
            return ('', {})
        player = json.loads(_batch8get(
            'https://hkstv.tv/lives/api/player/%s?mode=live&protocal=hls'
            % urllib.parse.quote(source_id), headers, timeout=6))
        raw = str(player.get('url') or (player.get('data') or {}).get('url') or '').strip()
        if raw.lower().startswith('http:'):
            raw = 'https:' + raw[5:]
        parts = urllib.parse.urlsplit(raw)
        if parts.scheme != 'https' or parts.hostname != 'webcast.hkstv.tv' \
                or parts.path != '/livestream/%s/playlist.m3u8' % source_id:
            return ('', {})
        # 官方 CDN 拒绝部分播放器标识，须带浏览器标识与来源头直连。
        return (raw, {'User-Agent': _batch8UA, 'Referer': 'https://hkstv.tv/'})
    except Exception:
        return ('', {})


_lotustv_cache = [0, '']


def _lotustvresolve(local_id):
    import html
    import json
    import re
    import urllib.parse
    if not _batch8param(_lotustvCHANNELS, local_id):
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Referer': 'https://www.lotustv.mo/',
               'Accept': 'text/html'}
    # 入口缓存5分钟，免每次两步抓官网转圈
    import time as _lt
    if _lotustv_cache[1] and _lt.time() < _lotustv_cache[0]:
        return (_lotustv_cache[1], {'User-Agent': _batch8UA,
                                    'Referer': 'https://www.lotustv.mo/'})
    try:
        home = _batch8get('https://www.lotustv.mo/', headers, timeout=12)
        embed = None
        for tag in re.findall(r'<iframe\b[^>]*>', home, re.I):
            if re.search(r'\bid\s*=\s*["\']onlive["\']', tag, re.I):
                m = re.search(r'\bsrc\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if m:
                    embed = html.unescape(m.group(1)).strip()
                break
        if embed and embed.startswith('//'):
            embed = 'https:' + embed
        m = re.fullmatch(r'https://cloud\.quklive\.com/cloud/a/embed/(\d+)', embed or '')
        if not m:
            return ('', {})
        page = _batch8get(embed, headers, timeout=12)
        m2 = re.search(r'\bvar\s+activity\s*=\s*(\{.*\})\s*;', page)
        if not m2:
            return ('', {})
        activity = json.loads(m2.group(1))
        if str(activity.get('id')) != m.group(1):
            return ('', {})
        url = str((activity.get('urlGroup') or {}).get('hlsUrl') or '')
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != 'https' \
                or not re.fullmatch(r'play-[a-z0-9-]+\.quklive\.com', parts.hostname or '') \
                or parts.path != '/live/%s.m3u8' % m.group(1) \
                or 'auth_key=' not in parts.query:
            return ('', {})
        _lotustv_cache[0] = _lt.time() + 300
        _lotustv_cache[1] = url
        return (url, {'User-Agent': _batch8UA, 'Referer': 'https://www.lotustv.mo/'})
    except Exception:
        return ('', {})


def _tdmresolve(local_id):
    import json
    param = _batch8param(_tdmCHANNELS, local_id)
    if not param:
        return ('', {})
    url = param
    try:
        payload = json.loads(_batch8get(
            'https://www.tdm.com.mo/api/v1/common/get-domain',
            {'User-Agent': _batch8UA,
             'Referer': 'https://www.tdm.com.mo/zh-hans/live?ssr=on',
             'Accept': 'application/json'}, timeout=4))
        route = payload.get('data') or {}
        src = str(route.get('sourceLiveDomain') or '')
        dst = str(route.get('liveDomain') or '')
        if src and dst and url.startswith(src):
            url = dst + url[len(src):]
        for key, value in (route.get('domains') or {}).items():
            if key and value and url.startswith(str(key)):
                url = str(value) + url[len(str(key)):]
    except Exception:
        url = param  # 路由接口取不到时退回官网写的源地址
    import urllib.parse
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != 'https' or not (parts.hostname or '').endswith('.tdm.com.mo') \
            or not parts.path.endswith('.m3u8'):
        return ('', {})
    return (url, {'User-Agent': _batch8UA,
                  'Referer': 'https://www.tdm.com.mo/zh-hans/live?ssr=on'})


def _ipandaresolve(local_id):
    import json
    import re
    import urllib.parse
    param = _batch8param(_ipandaCHANNELS, local_id)
    if not param:
        return ('', {})
    parts = param.split('|')
    if parts[0] == 'fix':
        return ('https://gcwbndali.v.myalicdn.com/gcwbnd/%s_2/index.m3u8' % parts[1],
                {'User-Agent': _batch8UA})
    channel, page = parts[1], parts[2]
    headers = {'User-Agent': _batch8UA, 'Referer': page,
               'Origin': 'https://live.ipanda.com'}
    try:
        text = _batch8get(
            'https://vdn.live.cntv.cn/api2/liveHtml5.do?channel=pa://cctv_p2p_hd%s&client=html5'
            % channel, headers, timeout=6)
        m = re.search(r"\bhtml5VideoData\s*=\s*'([\s\S]*?)'\s*;\s*getHtml5VideoData", text)
        if not m:
            return ('', {})
        data = json.loads(m.group(1))
        if data.get('ack') != 'yes' or data.get('status') != '1' \
                or data.get('play') != '1' or data.get('public') != '1':
            return ('', {})
        urls = data.get('hls_url') or {}
        for key in ('hls1', 'hls4', 'hls2'):
            url = str(urls.get(key) or '')
            host = urllib.parse.urlsplit(url).hostname or ''
            if url.startswith('https://') and host in (
                    'gcwbndtxy.liveplay.myqcloud.com', 'gcwbndali.v.myalicdn.com',
                    'gcwbndbd.a.bdydns.com', 'gcwbndks.v.kcdnvip.com',
                    'gcwbndcnc.v.wscdns.com'):
                return (url, headers)
        return ('https://gcwbndali.v.myalicdn.com/gcwbnd/%s_2/index.m3u8' % channel,
                headers)
    except Exception:
        return ('', {})


def _mgtvresolve(local_id):
    import hashlib
    import json
    import re
    import time
    import urllib.parse
    import uuid
    param = _batch8param(_mgtvCHANNELS, local_id)
    if not param:
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Origin': 'https://www.mgtv.com',
               'Referer': 'https://www.mgtv.com/', 'Accept': 'application/json'}
    try:
        did = str(uuid.uuid4())
        params = {
            'cameraId': param, 'activityId': '', 'platform': '4',
            'appVersion': 'imgotv-pch5-1.2.3', 'clientKey': 'pcweb',
            'auth_mode': '1', 'local_definition': '', 'init_definition': '2',
            'did': did, 'uid': '', 'token': '',
            '_t': str(int(time.time() * 1000)), 'deviceId': did,
            'hdts': 'h265,h264', 'lls': '1', 'supportFlv': '1',
        }
        flat = ''.join('%s%s' % (k, params[k]) for k in sorted(params))
        secret = 'LMFwh1k1m@pvt#Pt'
        sign = hashlib.md5((secret + flat + secret).encode()).hexdigest().upper()
        query = dict(params, _support='10000000', sign=sign)
        payload = json.loads(_batch8get(
            'https://pwlp.bz.mgtv.com/v1/live/source?' + urllib.parse.urlencode(query),
            headers, timeout=6))
        if str(payload.get('code')) != '0':
            return ('', {})
        best = None
        for source in (payload.get('data') or {}).get('sources') or []:
            url = str(source.get('url') or '').strip()
            parts = urllib.parse.urlsplit(url)
            host = parts.hostname or ''
            if parts.scheme != 'https' or not parts.path.lower().endswith('.m3u8') \
                    or str(source.get('format') or '').lower() != '.m3u8' \
                    or not (host == 'mgtv.com' or host.endswith(('.mgtv.com', '.hitv.com', '.imgo.tv'))
                            or host in ('hitv.com', 'imgo.tv')):
                continue
            rank = (int(source.get('definition') or 0),
                    1 if re.search(r'h264|avc', str(source.get('videoFormat') or ''), re.I) else 0)
            if best is None or rank > best[0]:
                best = (rank, url)
        if not best:
            return ('', {})
        # 官方 CDN 校验 Origin/Referer，须随地址带上。
        return (best[1], {'User-Agent': _batch8UA, 'Origin': 'https://www.mgtv.com',
                          'Referer': 'https://www.mgtv.com/'})
    except Exception:
        return ('', {})


# 央视组：CCTV/CGTN/剧场/CETV/国学；卫视组：各省卫视
_YSP_CCTV_IDS = set(r[0] for r in _ysp_CHANNELS
                    if '卫视' not in r[1])
_YSP_WS_BACK = {'hnws', 'bjws', 'hbws', 'gxws', 'cqws', 'szws', 'scws', 'hbws2'}  # 卫视8台直签合并
_YSP_DIRECT_IDS = _YSP_WS_BACK | {'cctv6', 'cctvfyjc', 'cctvdyjc', 'cctvhjjc', 'cetv1'}

# 省级/地方模块登记：(前缀, 频道表, 现签函数)
_XQ_MODULES = [
    ('anhui', _anhui_CHANNELS, _anhui_resolve),
    ('jstv', _jstv_CHANNELS, _jstv_resolve),
    ('njtv', _njtv_CHANNELS, _njtv_resolve),
    ('nantong', _nantong_CHANNELS, _nantong_resolve),
    ('wuxi', _wuxi_CHANNELS, _wuxi_resolve),
    ('yangzhou', _yangzhou_CHANNELS, _yangzhou_resolve),
    ('yancheng', _yancheng_CHANNELS, _yancheng_resolve),
    ('songjiang', _songjiang_CHANNELS, _songjiang_resolve),
    ('kankanews', _kankanews_CHANNELS, _kankanews_resolve),
    ('fjtv', _fjtv_CHANNELS, _fjtv_resolve),
    ('ningde', _ningde_CHANNELS, _ningde_resolve),
    ('putian', _putian_CHANNELS, _putian_resolve),
    ('quanzhoucounty', _quanzhoucounty_CHANNELS, _quanzhoucounty_resolve),
    ('quanzhouminnan', _quanzhouminnan_CHANNELS, _quanzhouminnan_resolve),
    ('gdtv', _gdtv_CHANNELS, _gdtv_resolve),
    ('jiangmen', _jiangmen_CHANNELS, _jiangmen_resolve),
    ('meizhouhakka', _meizhouhakka_CHANNELS, _meizhouhakka_resolve),
    ('sztv', _sztv_CHANNELS, _sztv_resolve),
    ('gxtv', _gxtv_CHANNELS, _gxtv_resolve),
    ('hnntv', _hnntv_CHANNELS, _hnntv_resolve),
    ('hbtv', _hbtvCHANNELS, _hbtvresolve),
    ('hntv', _hntvCHANNELS, _hntvresolve),
    ('jxntv', _jxntvCHANNELS, _jxntvresolve),
    ('chongqing', _chongqingCHANNELS, _chongqingresolve),
    ('gzstv', _gzstvCHANNELS, _gzstvresolve),
    ('sichuan', _sichuanCHANNELS, _sichuanresolve),
    ('chengdu', _chengduCHANNELS, _chengduresolve),
    ('sichuancities', _sichuancitiesCHANNELS, _sichuancitiesresolve),
    ('gztv', _gztvCHANNELS, _gztvresolve),
    ('yunnan', _yunnanCHANNELS, _yunnanresolve),
    ('shaanxi', _shaanxiCHANNELS, _shaanxiresolve),
    ('gansu', _gansuCHANNELS, _gansuresolve),
    ('qinghai', _qinghaiCHANNELS, _qinghairesolve),
    ('ningxia', _ningxiaCHANNELS, _ningxiaresolve),
    ('xizang', _xizangCHANNELS, _xizangresolve),
    ('nmtv', _nmtvCHANNELS, _nmtvresolve),
    ('xinjiang', _xinjiangCHANNELS, _xinjiangresolve),
    ('beijing', _beijingCHANNELS, _beijingresolve),
    ('tianjin', _tianjinCHANNELS, _tianjinresolve),
    ('shanxi', _shanxiCHANNELS, _shanxiresolve),
    ('heilongjiang', _heilongjiangCHANNELS, _heilongjiangresolve),
    ('jlntv', _jlntvCHANNELS, _jlntvresolve),
    ('liaoning', _liaoningCHANNELS, _liaoningresolve),
    ('dalian', _dalianCHANNELS, _dalianresolve),
    ('iqilu', _iqilu_CHANNELS, _iqilu_resolve),
    ('qingdao', _qingdao_CHANNELS, _qingdao_resolve),
    ('qtv', _qtv_CHANNELS, _qtv_resolve),
    ('shandongcounties', _shandongcounties_CHANNELS, _shandongcounties_resolve),
    ('cztv', _cztvCHANNELS, _cztvresolve),
    ('guangdianyun', _guangdianyunCHANNELS, _guangdianyunresolve),
    ('fengshows', _fengshowsCHANNELS, _fengshowsresolve),
    ('hkstv', _hkstvCHANNELS, _hkstvresolve),
    ('lotustv', _lotustvCHANNELS, _lotustvresolve),
    ('tdm', _tdmCHANNELS, _tdmresolve),
    ('mgtv', _mgtvCHANNELS, _mgtvresolve),
]


# 省级广电模块：非卫视台归省级台（模块内混的地市台在下面单列回地方台）
_XQ_PROVINCIAL = {
    'anhui', 'jstv', 'kankanews', 'fjtv', 'gdtv', 'hnntv',
    'hntv', 'jxntv', 'chongqing', 'gzstv', 'yunnan', 'shaanxi', 'gansu',
    'qinghai', 'ningxia', 'xizang', 'nmtv', 'xinjiang', 'tianjin',
    'shanxi', 'heilongjiang', 'jlntv', 'liaoning', 'iqilu', 'cztv',
    'mgtv', 'fengshows', 'hkstv', 'lotustv', 'tdm',
}
# 省级模块里混的地市台（台名前缀命中归地方台）
_XQ_LOCAL_IN_PROVINCIAL = {
    'fjtv': ('厦视', '福州', '漳州', '三明', '泉州', '南平', '龙岩',
             '莆田', '平潭', '宁德'),
    'yunnan': ('临沧', '怒江', '昭通'),
    'qinghai': ('格尔木', '海东'),
    'nmtv': ('呼和浩特', '包头', '乌海', '赤峰', '呼伦贝尔', '兴安盟',
             '通辽', '锡林郭勒', '乌兰察布', '鄂尔多斯', '巴彦淖尔',
             '阿拉善'),
    'shanxi': ('太原', '朔州', '忻州', '阳泉', '吕梁', '晋中', '长治',
               '晋城', '临汾', '运城'),
    'jlntv': ('长春', '四平', '辽源', '通化', '白山', '白城', '松原'),
}


def _xq_group(key, name, grp):
    if key == 'ipanda':
        return '央视频道50'
    if '卫视' in name:
        return '卫视频道'
    if key in _XQ_PROVINCIAL:
        for prefix in _XQ_LOCAL_IN_PROVINCIAL.get(key, ()):
            if name.startswith(prefix):
                return '地方台'
        return '省级台'
    return '地方台'


# 台标（咪咕台表 + akiralereal logo-pack/fanmingming 台标仓 + 山东闪电新闻官方接口 + 112114 EPG 台标，对不上的留空）
_LOGOS = {'ysp:cctv1': 'https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp', 'ysp:cctv2': 'https://wapx.cmvideo.cn/publish/poms/image/5500/346/945/202205311432_1626678578843_H32_1080.webp', 'ysp:cctv3': 'https://wapx.cmvideo.cn/publish/poms/image/5500/212/864/202204010055_1626679244629_H32_1080.webp', 'ysp:cctv4': 'https://wapx.cmvideo.cn/publish/poms/image/5500/346/947/202204010054_1626679413842_H32_1080.webp', 'ysp:cctv5': 'https://wapx.cmvideo.cn/publish/poms/image/5500/516/171/202204010048_1626679603804_H32_1080.webp', 'ysp:cctv5p': 'https://wapx.cmvideo.cn/publish/poms/image/5500/516/288/202204010048_1626679712843_H32_1080.webp', 'ysp:cctv6': 'https://wapx.cmvideo.cn/publish/poms/image/5500/212/872/202204010054_1626679914432_H32_1080.webp', 'ysp:cctv7': 'https://wapx.cmvideo.cn/publish/poms/image/5501/083/622/202204010054_1626680119210_H32_1080.webp', 'ysp:cctv8': 'https://wapx.cmvideo.cn/publish/poms/image/5500/212/868/202204010049_1626677150014_H32_1080.webp', 'ysp:cctv9': 'https://wapx.cmvideo.cn/publish/poms/image/5501/083/624/202603081600_1772956792519_H32_1080.webp', 'ysp:cctv10': 'https://wapx.cmvideo.cn/publish/poms/image/5500/212/874/202204010054_1626677767922_H32_1080.webp', 'ysp:cctv11': 'https://wapx.cmvideo.cn/publish/poms/image/5500/988/610/202204010054_1626677922732_H32_1080.webp', 'ysp:cctv12': 'https://wapx.cmvideo.cn/publish/poms/image/5501/083/627/202204010053_1626678108629_H32_1080.webp', 'ysp:cctv13': 'https://wapx.cmvideo.cn/publish/poms/image/2202/208/864/202204010051_2202208864_H32_1080.webp', 'ysp:cctv14': 'https://wapx.cmvideo.cn/publish/poms/image/5500/212/875/202204010054_1626678147073_H32_1080.webp', 'ysp:cctv15': 'https://wapx.cmvideo.cn/publish/poms/image/5501/083/628/202204010054_1626678245130_H32_1080.webp', 'ysp:cctv16': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV16%E5%A5%A5%E6%9E%97%E5%8C%B9%E5%85%8B.png', 'ysp:cctv164k': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV16%204K.png', 'ysp:cctv17': 'https://wapx.cmvideo.cn/publish/poms/image/5501/083/631/202204010052_1626678428060_H32_1080.webp', 'ysp:cctv4k': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV4K%E8%B6%85%E9%AB%98%E6%B8%85.png', 'ysp:cctv8k': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV8K%E8%B6%85%E9%AB%98%E6%B8%85.png', 'ysp:cgtn': 'https://wapx.cmvideo.cn/publish/poms/image/2202/196/407/202204010052_1642124778350_H32_1080.webp', 'ysp:cgtnfy': 'https://wapx.cmvideo.cn/publish/poms/image/2200/179/324/202502251559_1740470371334_H32_1080.webp', 'ysp:cgtney': 'https://wapx.cmvideo.cn/publish/poms/image/2200/179/332/202502251558_1740470314603_H32_1080.webp', 'ysp:cgtnalby': 'https://wapx.cmvideo.cn/publish/poms/image/2200/179/303/202502251557_1740470230464_H32_1080.webp', 'ysp:cgtnxby': 'https://wapx.cmvideo.cn/publish/poms/image/2200/179/337/202502251600_1740470437874_H32_1080.webp', 'ysp:cgtnwyjl': 'https://wapx.cmvideo.cn/publish/poms/image/2200/179/356/202502251602_1740470541608_H32_1080.webp', 'ysp:cctvfyjc': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV%E9%A3%8E%E4%BA%91%E5%89%A7%E5%9C%BA.png', 'ysp:cctvdyjc': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV%E7%AC%AC%E4%B8%80%E5%89%A7%E5%9C%BA.png', 'ysp:cctvhjjc': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CCTV%E6%80%80%E6%97%A7%E5%89%A7%E5%9C%BA.png', 'ysp:cetv1': 'https://wapx.cmvideo.cn/publish/poms/image/5910/022/150/202407181432_1721283631491_H32_1080.webp', 'ysp:bjws': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/306/202512091630_1765269008692_H32_1080.webp', 'ysp:hnws': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E5%8D%AB%E8%A7%86.png', 'ysp:hbws': 'https://wapx.cmvideo.cn/publish/poms/image/5910/022/163/202501231715_1658138615859_H32_1080.webp', 'ysp:gxws': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E8%A5%BF%E5%8D%AB%E8%A7%86.png', 'ysp:cqws': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/305/202512021827_1658131240998_H32_1080.webp', 'ysp:szws': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B7%B1%E5%9C%B3%E5%8D%AB%E8%A7%86.png', 'ysp:scws': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%9B%9B%E5%B7%9D%E5%8D%AB%E8%A7%86.png', 'ysp:hbws2': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/316/202512310003_1766556161260_H32_1080.webp', 'anhui:anhui-ahwssx': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E5%8D%AB%E8%A7%86.png', 'jstv:jstv-1': 'https://wapx.cmvideo.cn/publish/poms/image/5500/199/408/202104022140_5100156802_H32_1080.webp', 'jstv:jstv-2': 'https://wapx.cmvideo.cn/publish/poms/image/5500/199/408/202104022140_5100156802_H32_1080.webp', 'kankanews:kankanews-1': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/185/202508040856_5100043384_H32_1080.webp', 'fjtv:province-665248966136664064': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/182/202507151427_1744624877917_H32_1080.webp', 'fjtv:province-665248523855695872': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/183/202507151427_1690875420570_H32_1080.webp', 'gdtv:43': 'https://wapx.cmvideo.cn/publish/poms/image/2202/428/795/202107191524_2202428795_H32_1080.webp', 'gdtv:51': 'https://wapx.cmvideo.cn/publish/poms/image/2200/322/852/202304081513_1677570739176_H32_1080.webp', 'gdtv:46': 'https://wapx.cmvideo.cn/publish/poms/image/2200/322/852/202304081513_1677570739176_H32_1080.webp', 'hnntv:13': 'https://wapx.cmvideo.cn/publish/poms/image/5910/022/165/202501231715_1658138869802_H32_1080.webp', 'hnntv:5': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/307/202512081329_1764320715088_H32_1080.webp', 'hntv:145': 'https://wapx.cmvideo.cn/publish/poms/image/5910/021/585/202304031400_1679994692427_H32_1080.webp', 'jxntv:satellite': 'https://wapx.cmvideo.cn/publish/poms/image/5910/021/492/202303201551_1658134104486_H32_1080.webp', 'gzstv:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E5%8D%AB%E8%A7%86.png', 'yunnan:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%BA%91%E5%8D%97%E5%8D%AB%E8%A7%86.png', 'shaanxi:satellite': 'https://wapx.cmvideo.cn/publish/poms/image/5910/020/475/202207191732_1658131370190_H32_1080.webp', 'shaanxi:nonglin': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/186/202508051621_1754370274934_H32_1080.webp', 'gansu:1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E5%8D%AB%E8%A7%86.png', 'qinghai:qhws': 'https://wapx.cmvideo.cn/publish/poms/image/5910/022/166/202501231715_1658138545016_H32_1080.webp', 'qinghai:amdo': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%A4%9A%E5%8D%AB%E8%A7%86.png', 'ningxia:nxws': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/262/202510241641_1658131953051_H32_1080.webp', 'xizang:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%A5%BF%E8%97%8F%E5%8D%AB%E8%A7%86.png', 'xizang:tibetan': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%A5%BF%E8%97%8F%E8%97%8F%E8%AF%AD%E5%8D%AB%E8%A7%86.png', 'nmtv:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E5%8D%AB%E8%A7%86.png', 'nmtv:mongolian-satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E8%92%99%E5%8F%A4%E8%AF%AD%E5%8D%AB%E8%A7%86.png', 'xinjiang:xjtv-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E7%96%86%E5%8D%AB%E8%A7%86.png', 'tianjin:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E5%8D%AB%E8%A7%86.png', 'shanxi:satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E8%A5%BF%E5%8D%AB%E8%A7%86.png', 'heilongjiang:hljws_own': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/409/202607031044_1782985894869_H32_1080.webp', 'jlntv:satellite': 'https://wapx.cmvideo.cn/publish/poms/image/5910/022/164/202501231715_1658138733016_H32_1080.webp', 'jlntv:yanbian': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%BB%B6%E8%BE%B9%E5%8D%AB%E8%A7%86.png', 'liaoning:c077b260424404846285cba1e1759280': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/198/202509221600_5101043014_H32_1080.webp', 'iqilu:sdtv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E5%8D%AB%E8%A7%86.png', 'cztv:cztv-101': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E5%8D%AB%E8%A7%86.png', 'hkstv:hkstv-live': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%A6%99%E6%B8%AF%E5%8D%AB%E8%A7%86.png', 'lotustv:lotustv-live': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E9%97%A8%E8%8E%B2%E8%8A%B1%E5%8D%AB%E8%A7%86.png', 'hntv:194': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%9B%BD%E5%AD%A6%E9%A2%91%E9%81%93.png', 'anhui:anhui-jjshtv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'anhui:anhui-ystv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E5%BD%B1%E8%A7%86.png', 'anhui:anhui-ggtv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E5%85%AC%E5%85%B1.png', 'anhui:anhui-nykjtv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E5%86%9C%E4%B8%9A%E7%A7%91%E6%95%99.png', 'anhui:anhui-zytytv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E7%BB%BC%E8%89%BA%E4%BD%93%E8%82%B2.png', 'anhui:anhui-gjtv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%89%E5%BE%BD%E5%9B%BD%E9%99%85.png', 'jstv:jstv-3': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/508/202104022138_5100186409_H32_1080.webp', 'jstv:jstv-4': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/513/202104022039_5100186420_H32_1080.webp', 'jstv:jstv-5': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/517/202104022138_5100186424_H32_1080.webp', 'jstv:jstv-6': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%8B%8F%E6%96%B0%E9%97%BB.png', 'jstv:jstv-7': 'https://wapx.cmvideo.cn/publish/poms/image/5500/287/493/202104022139_5101012819_H32_1080.webp', 'jstv:jstv-8': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/554/202104022139_5100186459_H32_1080.webp', 'jstv:jstv-9': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/553/202104022139_5100186455_H32_1080.webp', 'jstv:jstv-10': 'https://wapx.cmvideo.cn/publish/poms/image/5500/260/577/202104022139_5100186482_H32_1080.webp', 'kankanews:kankanews-2': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/325/202512311824_5100001716_H32_1080.webp', 'kankanews:kankanews-11': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%AD%94%E9%83%BD%E7%9C%BC.png', 'kankanews:kankanews-5': 'https://wapx.cmvideo.cn/publish/poms/image/2201/008/312/202209271630_2201008312_H32_1080.webp', 'kankanews:kankanews-12': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E7%BA%AA%E5%AE%9E.png', 'kankanews:kankanews-10': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%BA%94%E6%98%9F%E4%BD%93%E8%82%B2.png', 'kankanews:kankanews-4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B8%8A%E6%B5%B7%E9%83%BD%E5%B8%82.png', 'kankanews:kankanews-9': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%93%88%E5%93%88%E7%82%AB%E5%8A%A8.png', 'fjtv:province-665248990102917120': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%BB%BA%E7%BB%BC%E5%90%88.png', 'fjtv:province-665248914378952704': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%BB%BA%E6%96%B0%E9%97%BB.png', 'fjtv:province-665248752898248704': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%BB%BA%E6%96%87%E6%97%85%E4%BD%93%E8%82%B2.png', 'fjtv:province-665248553475870720': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%BB%BA%E5%B0%91%E5%84%BF.png', 'gdtv:44': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/410/202607031111_1782985700437_H32_1080.webp', 'gdtv:45': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E6%96%B0%E9%97%BB.png', 'gdtv:48': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E6%B0%91%E7%94%9F.png', 'gdtv:47': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E4%BD%93%E8%82%B2.png', 'gdtv:53': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E5%BD%B1%E8%A7%86.png', 'gdtv:16': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C4K%E8%B6%85%E9%AB%98%E6%B8%85.png', 'gdtv:54': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E5%B0%91%E5%84%BF.png', 'gdtv:66': 'https://wapx.cmvideo.cn/publish/poms/image/2206/172/388/202304101530_2206172388_H32_1080.webp', 'gdtv:15': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B2%AD%E5%8D%97%E6%88%8F%E6%9B%B2.png', 'gdtv:74': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E7%A7%BB%E5%8A%A8.png', 'gdtv:100': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E5%8F%B0%E7%BB%8F%E5%85%B8%E5%89%A7.png', 'gdtv:94': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E7%BA%AA%E5%BD%95%E7%89%87.png', 'gdtv:99': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E4%B8%9C%E5%81%A5%E5%BA%B7.png', 'gdtv:102': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/GRTN%E7%94%9F%E6%B4%BB.png', 'hnntv:1': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/324/202605111850_1778496560868_H32_1080.webp', 'hnntv:3': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/326/202605111901_1778497030792_H32_1080.webp', 'hnntv:4': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/323/202605111613_1778233391251_H32_1080.webp', 'hnntv:6': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/329/202605111613_1778233282865_H32_1080.webp', 'hnntv:7': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/328/202605111614_1778232654695_H32_1080.webp', 'hntv:149': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E6%96%B0%E9%97%BB.png', 'hntv:141': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E9%83%BD%E5%B8%82.png', 'hntv:146': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E6%B0%91%E7%94%9F.png', 'hntv:147': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E6%B3%95%E6%B2%BB.png', 'hntv:151': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E5%85%AC%E5%85%B1.png', 'hntv:152': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E4%B9%A1%E6%9D%91.png', 'hntv:148': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%B3%E5%8D%97%E7%94%B5%E8%A7%86%E5%89%A7.png', 'hntv:154': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/344/202604101045_1774936529944_H32_1080.webp', 'hntv:155': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%87%E7%89%A9%E5%AE%9D%E5%BA%93.png', 'hntv:156': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/201/202509251348_1758698474363_H32_1080.webp', 'hntv:157': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%9D%9B%E5%BD%A9%E4%B8%AD%E5%8E%9F.png', 'jxntv:city': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E9%83%BD%E5%B8%82.png', 'jxntv:economy-life': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'jxntv:public-agriculture': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E5%85%AC%E5%85%B1%E5%86%9C%E4%B8%9A.png', 'jxntv:kids': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E5%B0%91%E5%84%BF.png', 'jxntv:news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E6%96%B0%E9%97%BB.png', 'jxntv:mobile': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E7%A7%BB%E5%8A%A8%E7%94%B5%E8%A7%86.png', 'jxntv:ceramics': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E8%A5%BF%E9%99%B6%E7%93%B7.png', 'chongqing:6': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/CQTV%E6%96%B0%E9%97%BB.png', 'gzstv:public': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E5%85%AC%E5%85%B1.png', 'gzstv:film-arts': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E5%BD%B1%E8%A7%86%E6%96%87%E8%89%BA.png', 'gzstv:life': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E5%A4%A7%E4%BC%97%E7%94%9F%E6%B4%BB.png', 'gzstv:eco-rural': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E7%94%9F%E6%80%81%E4%B9%A1%E6%9D%91.png', 'gzstv:science-health': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E7%A7%91%E6%95%99%E5%81%A5%E5%BA%B7.png', 'gzstv:economy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E7%BB%8F%E6%B5%8E.png', 'gzstv:mobile': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B4%B5%E5%B7%9E%E7%A7%BB%E5%8A%A8%E7%94%B5%E8%A7%86.png', 'yunnan:urban': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%BA%91%E5%8D%97%E9%83%BD%E5%B8%82.png', 'yunnan:travel': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%BA%91%E5%8D%97%E5%BA%B7%E6%97%85.png', 'yunnan:lancang': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%9C%E6%B9%84%E5%9B%BD%E9%99%85.png', 'shaanxi:news': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/187/202512011439_1764571160925_H32_1080.webp', 'shaanxi:urban': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/190/202508051746_1754371284700_H32_1080.webp', 'shaanxi:silver': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/191/202508051746_1754371397446_H32_1080.webp', 'shaanxi:qinqiang': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/188/202508051741_1754370560985_H32_1080.webp', 'shaanxi:sports': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/189/202512011438_1764571080735_H32_1080.webp', 'shaanxi:mobile': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%99%95%E8%A5%BF%E7%A7%BB%E5%8A%A8%E7%94%B5%E8%A7%86.png', 'gansu:2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E6%96%87%E5%8C%96%E5%BD%B1%E8%A7%86.png', 'gansu:3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E7%A7%BB%E5%8A%A8%E7%94%B5%E8%A7%86.png', 'gansu:4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E5%B0%91%E5%84%BF.png', 'gansu:5': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E7%A7%91%E6%95%99.png', 'gansu:6': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E8%82%83%E5%85%AC%E5%85%B1%E5%BA%94%E6%80%A5.png', 'qinghai:qhsh': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E6%B5%B7%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'qinghai:qhds': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E6%B5%B7%E9%83%BD%E5%B8%82.png', 'ningxia:nxgg': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E5%A4%8F%E5%85%AC%E5%85%B1.png', 'ningxia:nxwl': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E5%A4%8F%E6%96%87%E6%97%85.png', 'xizang:film': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%A5%BF%E8%97%8F%E5%BD%B1%E8%A7%86%E6%96%87%E5%8C%96.png', 'nmtv:news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'nmtv:economy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'nmtv:kids': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E5%B0%91%E5%84%BF.png', 'nmtv:culture': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E6%96%87%E4%BD%93%E5%A8%B1%E4%B9%90.png', 'nmtv:agriculture': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E5%86%9C%E7%89%A7.png', 'nmtv:mongolian-culture': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E8%92%99%E5%8F%A4%E8%92%99%E5%8F%A4%E8%AF%AD%E6%96%87%E5%8C%96%E9%A2%91%E9%81%93.png', 'xinjiang:xjtv-2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%B4%E5%90%BE%E5%B0%94%E8%AF%AD%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'xinjiang:xjtv-3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%93%88%E8%90%A8%E5%85%8B%E8%AF%AD%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'xinjiang:xjtv-4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E7%96%86%E6%B1%89%E8%AF%AD%E7%BB%BC%E8%89%BA.png', 'xinjiang:xjtv-5': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%B4%E5%90%BE%E5%B0%94%E8%AF%AD%E5%BD%B1%E8%A7%86.png', 'xinjiang:xjtv-7': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E7%96%86%E4%BD%93%E8%82%B2%E5%81%A5%E5%BA%B7.png', 'xinjiang:xjtv-8': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E7%96%86%E5%B0%91%E5%84%BF.png', 'tianjin:news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E6%96%B0%E9%97%BB.png', 'tianjin:arts': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E6%96%87%E8%89%BA.png', 'tianjin:film': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E5%BD%B1%E8%A7%86.png', 'tianjin:city': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E9%83%BD%E5%B8%82.png', 'tianjin:sports': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E4%BD%93%E8%82%B2.png', 'tianjin:education': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E6%B4%A5%E6%95%99%E8%82%B2.png', 'shanxi:huanghe': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%84%E6%B2%B3%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'shanxi:economy-tech': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E8%A5%BF%E7%BB%8F%E6%B5%8E%E4%B8%8E%E7%A7%91%E6%8A%80.png', 'shanxi:film': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E8%A5%BF%E5%BD%B1%E8%A7%86.png', 'shanxi:society-law': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E8%A5%BF%E7%A4%BE%E4%BC%9A%E4%B8%8E%E6%B3%95%E6%B2%BB.png', 'shanxi:culture-sports-life': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E8%A5%BF%E6%96%87%E4%BD%93%E7%94%9F%E6%B4%BB.png', 'heilongjiang:dushi_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E9%83%BD%E5%B8%82.png', 'heilongjiang:hljxw_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E6%96%B0%E9%97%BB%E6%B3%95%E6%B2%BB.png', 'heilongjiang:hljwy_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E6%96%87%E4%BD%93.png', 'heilongjiang:hljse_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E5%B0%91%E5%84%BF.png', 'heilongjiang:hljys_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E5%BD%B1%E8%A7%86.png', 'heilongjiang:hljgg_hd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BB%91%E9%BE%99%E6%B1%9F%E5%86%9C%E4%B8%9A%E7%A7%91%E6%95%99.png', 'jlntv:city': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/523/202610192016_1792143352629_H32_1080.webp', 'jlntv:life': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/519/202610192014_1792143470836_H32_1080.webp', 'jlntv:movies': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/522/202610192016_1792143524269_H32_1080.webp', 'jlntv:rural': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/521/202610192015_1792143300342_H32_1080.webp', 'jlntv:variety-culture': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/520/202610192015_1792143556302_H32_1080.webp', 'jlntv:jilin-city': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%90%89%E6%9E%97%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'liaoning:10d3de0d03c62e85a1a281bbde8b6952': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E5%AE%81%E9%83%BD%E5%B8%82.png', 'liaoning:918510749a0f319ec12ff695b1c95230': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E5%AE%81%E5%BD%B1%E8%A7%86%E5%89%A7.png', 'liaoning:078ce87dcf5384d51e4655cb962fda18': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E5%AE%81%E7%94%9F%E6%B4%BB.png', 'liaoning:e0bb9a7fd9afa954658bc50d0681cd49': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E5%AE%81%E4%BD%93%E8%82%B2%E4%BC%91%E9%97%B2.png', 'liaoning:8e95535378bd3e5f7494bc23ab1cb117': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E5%AE%81%E5%8C%97%E6%96%B9.png', 'liaoning:7ff8ce0d226f2eb92e332be0cb13b406': 'https://fastly.jsdelivr.net/gh/fanmingming/live@main/tv/%E6%96%B0%E5%8A%A8%E6%BC%AB.png', 'liaoning:7e29bde4f41ca08642b7fc3ce4eb1ae4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%B6%E5%BA%AD%E7%90%86%E8%B4%A2.png', 'liaoning:d447fcc472f14c7f14872d4e26b12d8f': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%88%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'liaoning:eaecc3f39a6e94f2ac6197c229b4cd6b': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%88%E9%98%B3%E7%BB%8F%E6%B5%8E.png', 'liaoning:acb1a5713531ac7feb7836b1b4db442c': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B2%88%E9%98%B3%E5%85%AC%E5%85%B1.png', 'iqilu:qlpd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%BD%90%E9%B2%81%E9%A2%91%E9%81%93.png', 'iqilu:ggpd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E6%96%B0%E9%97%BB.png', 'iqilu:typd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E4%BD%93%E8%82%B2%E4%BC%91%E9%97%B2.png', 'iqilu:shpd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E7%94%9F%E6%B4%BB.png', 'iqilu:zypd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E7%BB%BC%E8%89%BA.png', 'iqilu:nkpd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E5%86%9C%E7%A7%91.png', 'iqilu:yspd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E6%96%87%E6%97%85.png', 'iqilu:sepd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B1%B1%E4%B8%9C%E5%B0%91%E5%84%BF.png', 'cztv:cztv-102': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%92%B1%E6%B1%9F%E9%83%BD%E5%B8%82.png', 'cztv:cztv-103': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'cztv:cztv-104': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E6%95%99%E7%A7%91%E5%BD%B1%E8%A7%86.png', 'cztv:cztv-106': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E6%B0%91%E7%94%9F%E4%BC%91%E9%97%B2.png', 'cztv:cztv-107': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E6%96%B0%E9%97%BB.png', 'cztv:cztv-108': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E5%B0%91%E5%84%BF.png', 'cztv:cztv-110': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%99%E6%B1%9F%E5%9B%BD%E9%99%85.png', 'cztv:cztv-112': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B9%8B%E6%B1%9F%E7%BA%AA%E5%BD%95.png', 'fengshows:fengshows-info': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%87%A4%E5%87%B0%E8%B5%84%E8%AE%AF.png', 'fengshows:fengshows-chinese': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%87%A4%E5%87%B0%E4%B8%AD%E6%96%87.png', 'fengshows:fengshows-hongkong': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%87%A4%E5%87%B0%E9%A6%99%E6%B8%AF.png', 'tdm:tdm-ctvp': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E8%A7%86%E6%BE%B3%E9%97%A8.png', 'tdm:tdm-ptvp': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E8%A7%86%E8%91%A1%E6%96%87.png', 'tdm:tdm-sports': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E9%97%A8%E4%BD%93%E8%82%B2.png', 'tdm:tdm-info': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E9%97%A8%E8%B5%84%E8%AE%AF.png', 'tdm:tdm-variety': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E9%97%A8%E7%BB%BC%E8%89%BA.png', 'tdm:tdm-satellite': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%BE%B3%E9%97%A8-Macau.png', 'mgtv:mgtv-287': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%87%91%E9%B9%B0%E5%8D%A1%E9%80%9A.png', 'mgtv:mgtv-280': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E7%BB%8F%E8%A7%86.png', 'mgtv:mgtv-344': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E5%A8%B1%E4%B9%90.png', 'mgtv:mgtv-221': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E7%94%B5%E5%BD%B1.png', 'mgtv:mgtv-346': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E9%83%BD%E5%B8%82.png', 'mgtv:mgtv-484': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E7%94%B5%E8%A7%86%E5%89%A7.png', 'mgtv:mgtv-316': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%87%91%E9%B9%B0%E7%BA%AA%E5%AE%9E.png', 'mgtv:mgtv-261': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E7%88%B1%E6%99%9A.png', 'mgtv:mgtv-229': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B9%96%E5%8D%97%E5%9B%BD%E9%99%85.png', 'mgtv:mgtv-218': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/317/202512290851_1766567876635_H32_1080.webp', 'mgtv:mgtv-269': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%95%BF%E6%B2%99%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'mgtv:mgtv-254': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%95%BF%E6%B2%99%E6%94%BF%E6%B3%95.png', 'zj:nb1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E6%B3%A2%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'zj:nb2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E6%B3%A2%E7%BB%8F%E6%B5%8E%E7%94%9F%E6%B4%BB.png', 'zj:nb3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E6%B3%A2%E9%83%BD%E5%B8%82%E6%96%87%E4%BD%93.png', 'zj:nb4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E6%B3%A2%E5%BD%B1%E8%A7%86%E5%89%A7.png', 'zj:tz1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A9%E5%8F%B0%E5%92%8C%E5%90%88%E9%A2%91%E9%81%93.png', 'zj:hz1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9D%AD%E5%B7%9E%E7%BB%BC%E5%90%88.png', 'zj:hz2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%A5%BF%E6%B9%96%E6%98%8E%E7%8F%A0.png', 'zj:hz3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9D%AD%E5%B7%9E%E7%94%9F%E6%B4%BB.png', 'zj:hz4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9D%AD%E5%B7%9E%E5%BD%B1%E8%A7%86.png', 'zj:hz5': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9D%AD%E5%B7%9E%E9%9D%92%E5%B0%91%E4%BD%93%E8%82%B2.png', 'zj:jx1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%98%89%E5%85%B4%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'zj:jx2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%98%89%E5%85%B4%E6%96%87%E5%8C%96%E5%BD%B1%E8%A7%86.png', 'zj:jx3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%98%89%E5%85%B4%E5%85%AC%E5%85%B1%E9%A2%91%E9%81%93.png', 'zj:sx1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%8D%E5%85%B4%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'zj:sx2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%8D%E5%85%B4%E5%85%AC%E5%85%B1.png', 'zj:sx3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%8D%E5%85%B4%E6%96%87%E5%8C%96%E5%BD%B1%E8%A7%86.png', 'zj:zj1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B8%9C%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'zj:zj2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%A1%A2%E6%B1%9F%E7%BB%BC%E5%90%88.png', 'zj:zj3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E5%B1%B1%E7%94%B5%E8%A7%86%E4%B8%80%E5%A5%97.png', 'njtv:njtv-1': 'https://wapx.cmvideo.cn/publish/poms/image/5910/021/863/202307121521_1689144372702_H32_1080.webp', 'njtv:njtv-2': 'https://wapx.cmvideo.cn/publish/poms/image/5910/021/865/202307121700_1689146730747_H32_1080.webp', 'njtv:njtv-3': 'https://wapx.cmvideo.cn/publish/poms/image/5910/021/864/202307121658_1689146948769_H32_1080.webp', 'njtv:njtv-4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8D%97%E4%BA%AC%E6%96%87%E6%97%85%E7%BA%AA%E5%BD%95.png', 'nantong:nantong-1': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/178/202506121842_1749617000499_H32_1080.webp', 'nantong:nantong-2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8D%97%E9%80%9A%E7%A4%BE%E6%95%99.png', 'nantong:nantong-3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8D%97%E9%80%9A%E5%85%AC%E5%85%B1.png', 'wuxi:wuxi-news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%97%A0%E9%94%A1%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'wuxi:wuxi-ent': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%97%A0%E9%94%A1%E5%A8%B1%E4%B9%90.png', 'wuxi:wuxi-city': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%97%A0%E9%94%A1%E9%83%BD%E5%B8%82%E8%B5%84%E8%AE%AF.png', 'wuxi:wuxi-life': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%97%A0%E9%94%A1%E7%94%9F%E6%B4%BB.png', 'wuxi:wuxi-economy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%97%A0%E9%94%A1%E7%BB%8F%E6%B5%8E.png', 'yangzhou:yangzhou-235': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%89%AC%E5%B7%9E%E6%96%B0%E9%97%BB.png', 'yangzhou:yangzhou-291': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%89%AC%E5%B7%9E%E6%B0%91%E7%94%9F.png', 'yangzhou:yangzhou-290': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E9%83%BD%E9%A2%91%E9%81%93.png', 'yangzhou:yangzhou-292': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%82%97%E6%B1%9F%E9%A2%91%E9%81%93.png', 'yancheng:yancheng-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%9B%90%E5%9F%8E%E7%94%B5%E8%A7%86%E4%B8%80%E5%A5%97.png', 'yancheng:yancheng-2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%9B%90%E5%9F%8E%E7%94%B5%E8%A7%86%E4%BA%8C%E5%A5%97.png', 'fjtv:xiamen-16': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8E%A6%E8%A7%86%E4%B8%80%E5%A5%97.png', 'fjtv:xiamen-17': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8E%A6%E8%A7%86%E4%BA%8C%E5%A5%97.png', 'fjtv:xiamen-18': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8E%A6%E8%A7%86%E4%B8%89%E5%A5%97.png', 'fjtv:fuzhou-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%B7%9E%E7%BB%BC%E5%90%88.png', 'fjtv:fuzhou-3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%B7%9E%E7%94%9F%E6%B4%BB.png', 'fjtv:fuzhou-4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%A6%8F%E5%B7%9E%E5%B0%91%E5%84%BF.png', 'fjtv:city-727572738755977216': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B3%89%E5%B7%9E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'fjtv:city-727213694589505536': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%8E%86%E7%94%B0%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'fjtv:city-727213159174017024': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E5%BE%B7%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'ningde:20': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%81%E5%BE%B7%E6%96%87%E5%8C%96%E6%97%85%E6%B8%B8.png', 'putian:5': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%8E%86%E7%94%B0%E6%96%87%E6%97%85%E7%94%9F%E6%B4%BB.png', 'putian:6': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%BB%99%E6%B8%B8%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'quanzhoucounty:jinjiang': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%99%8B%E6%B1%9F%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'quanzhoucounty:shishi': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%9F%B3%E7%8B%AE%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'quanzhouminnan:mny': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B3%89%E5%B7%9E%E9%97%BD%E5%8D%97%E8%AF%AD.png', 'jiangmen:1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B1%9F%E9%97%A8%E7%BB%BC%E5%90%88.png', 'meizhouhakka:1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%A2%85%E5%B7%9E%E5%AE%A2%E5%AE%B6%E7%94%9F%E6%B4%BB.png', 'chengdu:cdtv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'chengdu:cdtv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E7%BB%8F%E6%B5%8E%E8%B5%84%E8%AE%AF.png', 'chengdu:cdtv3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E9%83%BD%E5%B8%82%E7%94%9F%E6%B4%BB.png', 'chengdu:cdtv4': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E5%BD%B1%E8%A7%86%E6%96%87%E8%89%BA.png', 'chengdu:cdtv5': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E5%85%AC%E5%85%B1.png', 'chengdu:cdtv6': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E5%B0%91%E5%84%BF.png', 'chengdu:cdrcxf': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E8%93%89%E5%9F%8E%E5%85%88%E9%94%8B.png', 'chengdu:jy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%AE%80%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'chengdu:pz': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%BD%AD%E5%B7%9E%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:qbj': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E7%99%BD%E6%B1%9F%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:pj': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%92%B2%E6%B1%9F%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:dy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%A7%E9%82%91%E7%BB%BC%E5%90%88.png', 'chengdu:jt': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%87%91%E5%A0%82%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:ql': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%82%9B%E5%B4%83%E7%BB%BC%E5%90%88.png', 'chengdu:pd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%83%AB%E9%83%BD%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'chengdu:sl': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8F%8C%E6%B5%81%E7%BB%BC%E5%90%88.png', 'chengdu:wj': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B8%A9%E6%B1%9F%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:xd': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%96%B0%E9%83%BD%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:ch': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E5%8D%8E%E6%9C%89%E7%BA%BF%E7%94%B5%E8%A7%86.png', 'chengdu:wh': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%AD%A6%E4%BE%AF%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:jn': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%87%91%E7%89%9B%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:qy': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E7%BE%8A%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'chengdu:jj': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%94%A6%E6%B1%9F%E7%94%B5%E8%A7%86.png', 'chengdu:gx': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%88%90%E9%83%BD%E9%AB%98%E6%96%B0%E7%94%B5%E8%A7%86%E5%8F%B0.png', 'sichuancities:mytv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%BB%B5%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:lztv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B3%B8%E5%B7%9E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:lztv3': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B3%B8%E5%B7%9E%E7%A7%91%E6%95%99%E7%94%9F%E6%B4%BB.png', 'sichuancities:sntv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%81%82%E5%AE%81%E7%BB%BC%E5%90%88.png', 'sichuancities:njtv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%86%85%E6%B1%9F%E7%BB%BC%E5%90%88.png', 'sichuancities:dztv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BE%E5%B7%9E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:dztv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BE%E5%B7%9E%E6%96%87%E5%8C%96%E7%94%9F%E6%B4%BB.png', 'sichuancities:tctv': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BE%E5%B7%9E%E9%80%9A%E5%B7%9D.png', 'sichuancities:bztv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B7%B4%E4%B8%AD%E7%BB%BC%E5%90%88.png', 'sichuancities:bztv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B7%B4%E4%B8%AD%E6%96%87%E6%97%85%E7%94%9F%E6%B4%BB.png', 'sichuancities:gztv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%94%98%E5%AD%9C%E7%BB%BC%E5%90%88.png', 'sichuancities:abtv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%98%BF%E5%9D%9D%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:abtv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%98%BF%E5%9D%9D%E8%97%8F%E8%AF%AD%E7%BB%BC%E5%90%88.png', 'sichuancities:gytv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E5%85%83%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:ybtv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%9C%E5%AE%BE%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:ybtv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%AE%9C%E5%AE%BE%E7%A7%91%E6%95%99%E6%96%87%E6%97%85.png', 'sichuancities:lstv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%87%89%E5%B1%B1%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:lstv2': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%87%89%E5%B1%B1%E5%BD%9D%E8%AF%AD%E7%BB%BC%E5%90%88.png', 'sichuancities:yatv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9B%85%E5%AE%89%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:lshantv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B9%90%E5%B1%B1%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:mstv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%9C%89%E5%B1%B1%E7%BB%BC%E5%90%88.png', 'sichuancities:zytv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B5%84%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:dytv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%BE%B7%E9%98%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:pzhtv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%94%80%E6%9E%9D%E8%8A%B1%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'sichuancities:nctv1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8D%97%E5%85%85%E7%BB%BC%E5%90%88.png', 'gztv:3001': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E5%B7%9E%E7%BB%BC%E5%90%88.png', 'gztv:3002': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E5%B7%9E%E6%96%B0%E9%97%BB.png', 'gztv:3003': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B9%BF%E5%B7%9E%E5%8D%97%E5%9B%BD%E9%83%BD%E5%B8%824K.png', 'yunnan:lincang': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B8%B4%E6%B2%A7%E7%BB%BC%E5%90%88.png', 'yunnan:nujiang': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%80%92%E6%B1%9F%E7%BB%BC%E5%90%88.png', 'yunnan:zhaotong': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%98%AD%E9%80%9A%E7%BB%BC%E5%90%88.png', 'qinghai:geermu': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%A0%BC%E5%B0%94%E6%9C%A8%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'qinghai:haidong': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%B5%B7%E4%B8%9C%E7%BB%BC%E5%90%88%E9%A2%91%E9%81%93.png', 'nmtv:hohhot': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%91%BC%E5%92%8C%E6%B5%A9%E7%89%B9.png', 'nmtv:baotou': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%8C%85%E5%A4%B4.png', 'nmtv:wuhai': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B9%8C%E6%B5%B7.png', 'nmtv:chifeng': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%B5%A4%E5%B3%B0.png', 'nmtv:hulunbuir': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%91%BC%E4%BC%A6%E8%B4%9D%E5%B0%94.png', 'nmtv:hinggan': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%85%B4%E5%AE%89%E7%9B%9F.png', 'nmtv:tongliao': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%80%9A%E8%BE%BD.png', 'nmtv:xilingol': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%94%A1%E6%9E%97%E9%83%AD%E5%8B%92.png', 'nmtv:ulanqab': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B9%8C%E5%85%B0%E5%AF%9F%E5%B8%83.png', 'nmtv:ordos': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%84%82%E5%B0%94%E5%A4%9A%E6%96%AF.png', 'nmtv:bayannur': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%B7%B4%E5%BD%A6%E6%B7%96%E5%B0%94.png', 'nmtv:alxa': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%98%BF%E6%8B%89%E5%96%84.png', 'shanxi:taiyuan-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%A4%AA%E5%8E%9F-1.png', 'shanxi:shuozhou-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9C%94%E5%B7%9E-1.png', 'shanxi:xinzhou-general': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%BF%BB%E5%B7%9E%E7%BB%BC%E5%90%88.png', 'shanxi:yangquan-news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%98%B3%E6%B3%89%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'shanxi:lvliang-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%90%95%E6%A2%81-1.png', 'shanxi:jinzhong-general': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%99%8B%E4%B8%AD%E7%BB%BC%E5%90%88.png', 'shanxi:changzhi-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%95%BF%E6%B2%BB-1.png', 'shanxi:jincheng-news': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%99%8B%E5%9F%8E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'shanxi:linfen-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E4%B8%B4%E6%B1%BE-1.png', 'shanxi:yuncheng-1': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BF%90%E5%9F%8E-1.png', 'jlntv:changchun': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%95%BF%E6%98%A5%E7%BB%BC%E5%90%88.png', 'jlntv:siping': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E5%9B%9B%E5%B9%B3%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'jlntv:liaoyuan': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E8%BE%BD%E6%BA%90%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'jlntv:tonghua': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%80%9A%E5%8C%96%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'jlntv:baishan': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%99%BD%E5%B1%B1%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'jlntv:baicheng': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E7%99%BD%E5%9F%8E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'jlntv:songyuan': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E6%9D%BE%E5%8E%9F%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'shandongcounties:171-2': 'https://img11.iqilu.com/171/2019/12/04/fd4b8088a20fee0fe02b46c31c91e87c.png', 'shandongcounties:171-20': 'https://img11.iqilu.com/171/2019/12/04/fd4b8088a20fee0fe02b46c31c91e87c.png', 'shandongcounties:303-1': 'https://img11.iqilu.com/303/2020/12/11/86ce406556d6525424675b60522d6a59.jpg', 'shandongcounties:85-1': 'https://img11.iqilu.com/85/2019/09/20/b01e3a145ebb3bf45c3be7f6a5eb5563.jpg', 'shandongcounties:85-2': 'https://img11.iqilu.com/85/2019/11/04/16f811e37834aa6920557211b5bcdd03.jpg', 'shandongcounties:261-1': 'https://img11.iqilu.com/261/2020/11/09/ea53f6aaf20cf7b3523b5529e29f7b42.png', 'shandongcounties:257-1': 'https://img11.iqilu.com/257/2020/09/10/6a7387caf50497e50862030c58425164.jpg', 'shandongcounties:97-1': 'https://img11.iqilu.com/97/2022/04/28/f2df22ef9401d4e9a6317d8bce36541c.jpg', 'shandongcounties:97-2': 'https://img11.iqilu.com/97/2022/04/28/3ee219f867bd346f35efb27e60baf4b9.jpg', 'shandongcounties:221-2': 'https://img11.iqilu.com/221/2020/07/03/310871e97488d186fad037dc65d29ba0.jpg', 'shandongcounties:221-3': 'https://img11.iqilu.com/221/2020/07/03/bcd78e244fd15dbbc66fa96c4fc0d7ef.jpg', 'shandongcounties:305-1': 'https://img11.iqilu.com/305/2021/05/07/5a4752e61c5c2c074490119ceb0dc641.png', 'shandongcounties:305-3': 'https://img11.iqilu.com/305/2021/05/07/b2777021f2fa88dc90500d50b23b6b2d.png', 'shandongcounties:295-1': 'https://img11.iqilu.com/295/2020/12/09/1f6f501893b381654c79bcb53154e6c0.png', 'shandongcounties:253-1': 'https://img11.iqilu.com/253/2020/09/22/ba2ef2676fa90b581f6dc4f5e9d31000.png', 'shandongcounties:253-3': 'https://img11.iqilu.com/253/2020/09/22/ba2ef2676fa90b581f6dc4f5e9d31000.png', 'shandongcounties:45-4': 'https://img11.iqilu.com/45/2020/12/03/9e787f0b9f1d65902d147097f0a7afa1.jpg', 'shandongcounties:45-5': 'https://img11.iqilu.com/45/2020/12/03/5f1bb5b9b87534d0dcbc6981a55df34d.jpg', 'shandongcounties:101-1': 'https://img11.iqilu.com/101/2019/10/11/cac3a6d980a083b956f32af413efc02f.jpg', 'shandongcounties:101-6': 'https://img11.iqilu.com/101/2019/10/11/b1f16c2c98d409daeffcc3a220d9a736.jpg', 'shandongcounties:75-1': 'https://img11.litenews.cn/75/2026/10/20/cd5c803f1721417ab4d7e6371704105e.png', 'shandongcounties:75-2': 'https://img11.litenews.cn/75/2026/10/20/d4860405fc7547a0954a317bc8464d20.png', 'shandongcounties:17-8': 'https://img11.iqilu.com/17/2020/08/10/e731f9f2c66d3b403fa93de20bbe709e.jpg', 'shandongcounties:17-9': 'https://img11.iqilu.com/17/2019/09/04/246c68b34e5354cbcfb540ead9b79d15.jpg', 'shandongcounties:151-6': 'https://img11.iqilu.com/151/2019/12/12/94061cbdc6f8f2afe2a690340d67be19.jpg', 'shandongcounties:151-7': 'https://img11.iqilu.com/151/2019/12/12/f901bf72ce0667bc5bd6483fe8e9412d.jpg', 'shandongcounties:203-6': 'https://img11.iqilu.com/203/2020/07/11/ba94fb07621913c2b59bdb6273325e3e.png', 'shandongcounties:203-7': 'https://img11.iqilu.com/203/2020/07/11/c64adee3422bdfbc90167112d5502782.png', 'shandongcounties:233-1': 'https://img11.litenews.cn/233/2023/05/10/13ad441124b4fc66d3d0e57cc983e35e.png', 'shandongcounties:37-8': 'https://img11.iqilu.com/37/2020/09/07/a4fbb22f6fc7e0b4c7da05c43833d5bd.png', 'shandongcounties:209-1': 'https://img11.iqilu.com/209/2020/11/02/b960796a49126b27b1caa3abfcea243c.jpg', 'shandongcounties:243-1': 'https://img11.iqilu.com/243/2020/05/28/8ab306737cde382909862430af226a7a.jpg', 'shandongcounties:103-2': 'https://img11.iqilu.com/103/2019/11/28/e920129c09d677aefd403e272d379d70.jpg', 'shandongcounties:537-1': 'https://img11.litenews.cn/537/2025/09/22/1cc35a10c39141969abeaa0a4a748d2b.png', 'shandongcounties:537-3': 'https://img11.litenews.cn/537/2025/09/22/71f4e38ba08f47ec8b04a15439db5b96.png', 'shandongcounties:537-7': 'https://img11.litenews.cn/537/2025/09/22/4fcb1cf8edc84b9e90a75903f2961747.png', 'shandongcounties:237-1': 'https://img11.iqilu.com/237/2020/05/14/ca1aa64d991317572d915590b6ee60c0.png', 'shandongcounties:237-5': 'https://img11.iqilu.com/237/2020/05/14/c5a150ff636020e45e4fe7ecf9ae106e.png', 'shandongcounties:281-1': 'https://img11.litenews.cn/281/2023/07/26/a85175f364fcc6bb79e3ed12e9ea9a7b.jpg', 'shandongcounties:189-4': 'https://img11.iqilu.com/189/2020/05/22/14bbb5e1f3c097119bb31e4b42ba035a.jpg', 'shandongcounties:189-5': 'https://img11.iqilu.com/189/2020/05/22/c484fc67fc8210e2e23416b32c901b5e.jpg', 'shandongcounties:175-1': 'https://img11.iqilu.com/175/2021/04/22/c2b48fd7e114905ce8ca97a56236ac5f.png', 'shandongcounties:57-1': 'https://img11.iqilu.com/57/2020/04/02/d2f122979640616e5b3e56a28bc5ba3f.png', 'shandongcounties:57-2': 'https://img11.iqilu.com/57/2020/04/02/a2ae029ad7a3ed35bb0dc8d2353fb374.png', 'shandongcounties:241-4': 'https://img11.iqilu.com/241/2020/06/16/e5944e5e1a026c9f44e8602db7981268.png', 'shandongcounties:241-7': 'https://img11.iqilu.com/241/2020/06/16/e5944e5e1a026c9f44e8602db7981268.png', 'shandongcounties:239-1': 'https://img11.iqilu.com/239/2021/03/18/2c85f04cee479849df3f9681d1892155.png', 'shandongcounties:55-2': 'https://img11.iqilu.com/55/2019/08/14/eb2df86cac178b0f56a65c579c9f3c07.jpg', 'shandongcounties:55-4': 'https://img11.iqilu.com/55/2022/09/27/f6cf264a2f0ef068908f7eb25c252ff8.jpg', 'shandongcounties:255-1': 'https://img11.iqilu.com/255/2020/09/11/f0f09708823f26f18ed265505a8b8e8d.png', 'shandongcounties:635-1': 'https://img11.litenews.cn/635/2023/06/16/10eb8ca7a9579564d19e8da968f5301e.png', 'shandongcounties:635-5': 'https://img11.litenews.cn/635/2023/06/16/70b2c2cbfc6335a1f290d26993645f05.png', 'shandongcounties:635-7': 'https://img11.litenews.cn/635/2023/06/16/7dc04489203121086323a1002652354f.png', 'shandongcounties:635-9': 'https://img11.litenews.cn/635/2023/06/16/52d093b6da5aa768021280c51decff50.png', 'shandongcounties:285-1': 'https://img11.iqilu.com/285/2020/10/21/d2e9df1db61354b0a31ce77584188a16.jpg', 'shandongcounties:127-17': 'https://img11.iqilu.com/127/2020/04/07/a3bec6ca8416f29cfb77093bb81bef54.png', 'shandongcounties:421-14': 'https://img11.iqilu.com/421/2022/09/26/43ddf0d03c3d51602cc981f214ef0ddf.jpeg', 'shandongcounties:199-1': 'https://img11.iqilu.com/199/2020/04/28/1c96cd9c400393fb54b82e21c6f8676d.jpg', 'shandongcounties:115-23': 'https://img11.iqilu.com/115/2020/04/17/e1074de915f68092198eaf851edd20e9.jpg', 'shandongcounties:115-25': 'https://img11.iqilu.com/115/2021/11/22/d502a170c690601477ac32e836db60f7.jpg', 'shandongcounties:279-1': 'https://img11.litenews.cn/279/2024/12/30/96f484ae3d1bbd760b9ba98b3bf24668.jpg', 'shandongcounties:279-3': 'https://img11.litenews.cn/279/2024/03/22/9175f37ef265f2220bf4b4ac278336e1.png', 'shandongcounties:137-3': 'https://img11.iqilu.com/137/2019/10/29/3e8ff94691a06f9b9dccc9c0f9ef0c5f.jpg', 'shandongcounties:137-4': 'https://img11.iqilu.com/137/2019/10/29/50179260359a51bb7c2da20aed87a036.jpg', 'shandongcounties:71-24': 'https://img11.iqilu.com/71/2021/04/18/016dce0ffb08811432ccde33ec6118c8.jpg', 'shandongcounties:71-38': 'https://img11.iqilu.com/71/2021/04/18/016dce0ffb08811432ccde33ec6118c8.jpg', 'shandongcounties:47-1': 'https://img11.iqilu.com/47/2022/12/05/2d76b52e06345d29703d7c31a0335fc4.png', 'shandongcounties:47-2': 'https://img11.iqilu.com/47/2022/12/05/40db1284d3d921756120d71f27921775.png', 'shandongcounties:205-39': 'https://img11.iqilu.com/205/2022/10/16/c707f013c7f42984f4bc76b98f42f570.png', 'shandongcounties:1-3': 'https://app.iqilu.com/public/upload/2019/06/12/c1563a7a4423ee69fc8ac6a4475f1084.jpg', 'shandongcounties:73-8': 'https://img11.iqilu.com/73/2019/10/28/01b9a482dad69c1438fdf43004a3f55c.jpg', 'shandongcounties:73-9': 'https://img11.iqilu.com/73/2019/10/28/4b3ee74f6156d7bffbb6d7cf1a9b40ae.jpg', 'shandongcounties:231-1': 'https://img11.iqilu.com/231/2020/04/09/4bdc5406a4ba168922e0c57dc45816fb.jpg', 'shandongcounties:231-3': 'https://img11.iqilu.com/231/2020/04/09/f177ef6e6b618fd085840b185a7fb125.jpg', 'shandongcounties:13-1': 'https://img11.iqilu.com/13/2019/07/22/5b8aa4ab7981769f0e32017e8efdc8fc.png', 'shandongcounties:181-4': 'https://img11.iqilu.com/181/2020/04/08/7fddab13949d229dd7da516a5ef0e53a.jpg', 'shandongcounties:53-4': 'https://img11.iqilu.com/53/2019/11/05/3a37dd2d1c644e7d22083668095f04ec.jpg', 'shandongcounties:53-5': 'https://img11.iqilu.com/53/2019/11/05/7eadc253cdeb83765cc0619d543c8f31.jpg', 'shandongcounties:63-5': 'https://img11.iqilu.com/63/2019/10/22/ee1e4080c5e91c2291d0d97fa5972f59.png', 'shandongcounties:63-15': 'https://img11.iqilu.com/63/2019/10/22/c32cf58cfebc6f0c6f3a577da015f29c.png', 'shandongcounties:129-2': 'https://img11.iqilu.com/129/2019/10/17/3bc1df8c48a2bbb67ea8b6591b10648a.jpg', 'shandongcounties:129-4': 'https://img11.iqilu.com/129/2019/10/17/fb1c2f3edc7b66510242cdd5038ad43b.jpg', 'shandongcounties:273-1': 'https://img11.iqilu.com/273/2020/09/15/312889d23498e6ea20e925ebcca8132d.jpg', 'shandongcounties:273-3': 'https://img11.iqilu.com/273/2020/09/15/312889d23498e6ea20e925ebcca8132d.jpg', 'shandongcounties:301-1': 'https://img11.iqilu.com/301/2022/10/15/b65e52f8ae484da5af0c219f17948178.png', 'shandongcounties:117-5': 'https://img11.iqilu.com/117/2020/01/14/45c05e6539761ed14351947b342656a9.jpg', 'shandongcounties:117-6': 'https://img11.iqilu.com/117/2020/01/14/3e341326dd9cf5d2ab4ec237ed3a9b31.jpg', 'shandongcounties:89-1': 'https://img11.iqilu.com/89/2021/06/22/50ade81b4e4ae5626f182bac7d504e1b.png', 'shandongcounties:293-1': 'https://img11.iqilu.com/293/2020/11/05/96ad3aaf69d8b02f1ff4f3ae6b0b1035.png', 'shandongcounties:51-18': 'https://img11.iqilu.com/51/2020/10/21/00d70a938f389d57ff73f0a32fa095a7.jpg', 'shandongcounties:51-6': 'https://img11.iqilu.com/51/2020/10/21/7a8e9cead2c6b4b8fda6dfee8de5e73a.jpg', 'shandongcounties:123-1': 'https://img11.iqilu.com/123/2020/03/13/242cdc084f028417f3b231396b890e79.jpg', 'shandongcounties:123-7': 'https://img11.iqilu.com/123/2020/03/13/364336f843474d52af46361bc3d168eb.jpg', 'shandongcounties:187-9': 'https://img11.iqilu.com/187/2022/10/04/1dd7542be5181cb3b7dcbc9298005740.jpg', 'shandongcounties:187-11': 'https://img11.iqilu.com/187/2021/01/20/51351221cff29862755d6e84897c11d0.jpg', 'shandongcounties:157-1': 'https://img11.iqilu.com/157/2019/12/02/8142105cc5dee247146f502e5962db88.jpg', 'shandongcounties:157-3': 'https://img11.iqilu.com/157/2019/12/02/9510c7cc99c0e449a8266fc97557e018.jpg', 'shandongcounties:157-12': 'https://img11.iqilu.com/157/2019/12/02/fdaf92dd2ad9838cf3b1784b99c2886f.jpg', 'shandongcounties:213-5': 'https://img11.litenews.cn/213/2023/09/08/e357f887abeae5d417f9bdad12fe2982.png', 'shandongcounties:91-7': 'https://img11.iqilu.com/91/2019/09/23/b1ce271fdfe56bbf19903bab8fd5257f.jpg', 'shandongcounties:91-8': 'https://img11.iqilu.com/91/2019/09/23/78f22c7dfcdc0becef63d652450d7887.jpg', 'shandongcounties:77-10': 'https://img11.iqilu.com/77/2020/04/13/2be38427caccbfcdc66d942d13d01404.png', 'shandongcounties:77-11': 'https://img11.iqilu.com/77/2020/04/13/d8f9b0205fc23d1cda757345ccfe004d.png', 'shandongcounties:143-8': 'https://img11.iqilu.com/143/2019/12/04/b83105d67d795a22f10e9c5a2a4a70bd.jpg', 'shandongcounties:143-9': 'https://img11.iqilu.com/143/2019/12/04/92a8f8eee69d466928bdf95fa94e9306.jpg', 'shandongcounties:289-1': 'https://img11.iqilu.com/289/2020/11/13/3e6a590716f29be8f8f43d448a5d7cd8.jpg', 'shandongcounties:159-23': 'https://img11.iqilu.com/159/2021/12/08/1220317e6ab11c7d1ca8848ad4e44187.jpg', 'shandongcounties:159-27': 'https://img11.iqilu.com/159/2021/12/08/464ecab2bf54fe36e92471046607cda8.jpg', 'shandongcounties:299-10': 'https://img11.iqilu.com/299/2022/10/21/80b3944f40cada547249b8b7be835f3e.png', 'shandongcounties:299-12': 'https://img11.iqilu.com/299/2020/12/09/1a2f0d14de381981d77c149b649167e3.jpg', 'shandongcounties:201-1': 'https://img11.iqilu.com/201/2020/07/21/1a71813c745b988a54a087562aad5f3a.png', 'shandongcounties:147-1': 'https://img11.iqilu.com/147/2019/12/18/66453af311ed1ea8a1bdfabec4d40145.jpg', 'shandongcounties:147-17': 'https://img11.iqilu.com/147/2022/01/21/de7869a1982a2054835b4591e1421721.png', 'shandongcounties:191-1': 'https://img11.iqilu.com/191/2020/05/18/93e05cf96912049bc9ac5f9cd801e37f.png', 'shandongcounties:191-2': 'https://img11.iqilu.com/191/2020/05/18/93e05cf96912049bc9ac5f9cd801e37f.png', 'shandongcounties:145-1': 'https://img11.iqilu.com/145/2022/10/18/551742b29526d69ea3eeeef44bb0dc79.jpg', 'shandongcounties:145-2': 'https://img11.iqilu.com/145/2022/10/18/352a862dceb2fda3f271761ac2d267fe.jpg', 'shandongcounties:113-131': 'https://img11.litenews.cn/113/2024/08/19/1f07b4f5b8749820a9f59d010a3f8fed.jpg', 'shandongcounties:113-133': 'https://img11.litenews.cn/113/2024/08/19/1f07b4f5b8749820a9f59d010a3f8fed.jpg', 'shandongcounties:83-1': 'https://img11.iqilu.com/83/2019/09/16/6e02837c443df92d8a834485d9df323f.jpg', 'shandongcounties:83-2': 'https://img11.iqilu.com/83/2019/09/16/3ac28dcb76c5662f2d56fd42cd2891cd.jpg', 'shandongcounties:177-6': 'https://img11.iqilu.com/177/2020/01/01/5e3270a9bad58efbffd74af2b9142654.jpg', 'shandongcounties:177-7': 'https://img11.iqilu.com/177/2020/01/01/f296fc2db31f96d712896b94876cfaae.jpg', 'shandongcounties:345-4': 'https://img11.litenews.cn/345/2026/01/04/7e184390c81447e49d2822f8efe19bef.jpg', 'shandongcounties:345-14': 'https://img11.litenews.cn/345/2026/01/04/b5ea018c4cd144339e4bb6e4561d05ce.jpg', 'shandongcounties:41-119': 'https://img11.iqilu.com/41/2022/03/11/0c0b9317dc73563318f34394d6930953.png', 'shandongcounties:41-117': 'https://img11.iqilu.com/41/2022/03/11/0c0b9317dc73563318f34394d6930953.png', 'shandongcounties:105-4': 'https://img11.iqilu.com/105/2019/11/27/f523d212792fac8d2236470ee3b3eae2.jpg', 'shandongcounties:105-5': 'https://img11.iqilu.com/105/2019/11/27/ab74ba3dbe9402bda353df438808e21a.jpg', 'shandongcounties:167-3': 'https://img11.iqilu.com/167/2019/11/25/d4f3e007b40c092521f388a90e52ce89.jpg', 'shandongcounties:167-4': 'https://img11.iqilu.com/167/2019/11/25/b6232ac766c2ed3e8394336399789f60.jpg', 'shandongcounties:179-1': 'https://img11.iqilu.com/179/2019/12/10/8203f05252f2875d46a5d74ec804cf43.jpg', 'shandongcounties:179-2': 'https://img11.iqilu.com/179/2019/12/10/b1a10dda1e3a2b59265641d0a20a10b7.jpg', 'shandongcounties:215-6': 'https://img11.iqilu.com/215/2020/03/10/0ef7e1059e45042c075bd7b0fd50c4d4.jpg', 'shandongcounties:267-1': 'https://img11.iqilu.com/267/2020/08/24/1eb4d42873fdc9a16a15328cb2c1f5c7.jpg', 'shandongcounties:267-5': 'https://img11.iqilu.com/267/2020/08/24/66fd3ca212a2ab38cce61082653ac3e4.jpg', 'shandongcounties:49-3': 'https://img11.iqilu.com/49/2019/08/09/77f6f089c6491887264da26d740f787f.png', 'shandongcounties:193-1': 'https://img11.iqilu.com/193/2020/05/07/d48e62ef6bd3a8c00a3bb162e03f5710.jpg', 'shandongcounties:19-2': 'https://img11.iqilu.com/19/2019/07/08/092e36be28d17e3853267b6964316971.png', 'shandongcounties:251-8': 'https://img11.litenews.cn/179/2024/03/19/2e03fc2617472fe2ab9eb82c33802808.jpg', 'shandongcounties:5-9': 'https://img11.iqilu.com/5/2019/09/03/ff67cfd99253443739258b4e88363b76.png', 'shandongcounties:5-7': 'https://img11.iqilu.com/5/2019/09/03/633dced0a8375b1cf08a53a7c35cd469.png', 'shandongcounties:33-4': 'https://img11.iqilu.com/33/2019/07/12/40537df10c71a8407002000f63f21f1b.jpg', 'shandongcounties:33-6': 'https://img11.iqilu.com/33/2019/07/12/f74dfa6d223fb23afc9371f565f1bbd1.jpg', 'shandongcounties:223-1': 'https://img11.iqilu.com/223/2020/03/04/a37f8cc297e44b58d76b984d2f60d0b2.jpg', 'shandongcounties:223-2': 'https://img11.iqilu.com/223/2020/03/04/84a8fd5139ce955aede3da26931adb2c.jpg', 'shandongcounties:235-1': 'https://img11.litenews.cn/179/2024/04/07/7df4e4980a99fbd1099939a82bd4366e.jpg', 'shandongcounties:235-3': 'https://img11.litenews.cn/179/2024/04/07/7df4e4980a99fbd1099939a82bd4366e.jpg', 'shandongcounties:265-1': 'https://img11.iqilu.com/265/2020/08/18/52fc7e8f67102248ce0972741cb5ded3.png', 'shandongcounties:31-6': 'https://img11.iqilu.com/31/2019/07/31/d68d8dbd61ef2687dee9c21e295065c3.jpg', 'shandongcounties:31-8': 'https://img11.iqilu.com/31/2019/07/31/58f4f5b2c533d578f2abdd6336da806d.jpg', 'shandongcounties:183-1': 'https://img11.iqilu.com/183/2022/12/07/558d8dd73d3917138e19f1b0557fbcbb.jpg', 'shandongcounties:183-5': 'https://img11.iqilu.com/183/2022/12/07/5496a4bc425ed0f6a01e89ba34299657.png', 'shandongcounties:81-1': 'https://img11.iqilu.com/81/2020/06/03/f6b573279c82ccea0edbc094092e944b.jpg', 'shandongcounties:81-10': 'https://img11.iqilu.com/81/2021/05/10/4a0c3458485adee3c3d2eed5550609e4.jpg', 'shandongcounties:95-22': 'https://img11.litenews.cn/95/2024/09/24/da0176a6121c5221eeedccc5de4693af.jpg', 'shandongcounties:95-29': 'https://img11.litenews.cn/95/2024/09/24/da0176a6121c5221eeedccc5de4693af.jpg', 'shandongcounties:79-1': 'https://img11.iqilu.com/79/2020/06/08/a42d2985450aab70e9c1e9c711fe1f0f.jpg', 'shandongcounties:43-1': 'https://img11.iqilu.com/43/2022/05/27/32d796b4985a0d3200699348e16e8eb2.png', 'shandongcounties:43-5': 'https://img11.iqilu.com/43/2020/06/11/66b2002fa234a36ffba474667f499aa6.jpg', 'shandongcounties:249-35': 'https://img11.iqilu.com/249/2020/06/17/000c49aa42a82e45f6a0d8106d61c435.jpg', 'shandongcounties:11-15': 'https://img11.iqilu.com/11/2019/08/28/bd6f535960315f5488eb2a957ce97e6e.png', 'shandongcounties:11-16': 'https://img11.iqilu.com/11/2019/08/29/50b008d8be584471e155a710795fcbbb.png', 'shandongcounties:211-2': 'https://img11.iqilu.com/211/2020/01/10/a2a8b8055ab19876495f99153350c3e8.jpg', 'shandongcounties:211-3': 'https://img11.iqilu.com/211/2020/01/10/4668b6ad7cb7e5fa91e65436231e540b.jpg', 'shandongcounties:217-1': 'https://img11.iqilu.com/217/2021/12/03/76a0a9a52870f813980b84449f65cc0c.png', 'shandongcounties:169-1': 'https://img11.iqilu.com/169/2021/08/02/c39df294341be6ac9b65b96b4cada1e2.jpg', 'shandongcounties:169-21': 'https://img11.iqilu.com/169/2021/08/02/da88715c4ac73b748a2738e2b64b22e8.jpg', 'shandongcounties:277-1': 'https://img11.iqilu.com/277/2022/07/15/242e42f9973465848034645f998d9327.png', 'shandongcounties:277-9': 'https://img11.iqilu.com/277/2023/02/25/6d1101d5bc84fdfeba7631838fbd7668.png', 'shandongcounties:207-3': 'https://img11.iqilu.com/207/2022/05/29/f78263b27214674cecaaf9a09ce6720b.png', 'shandongcounties:207-4': 'https://img11.iqilu.com/207/2021/01/16/1e6d79d9549ba147584a1699aba752b5.jpg', 'shandongcounties:219-6': 'https://img11.iqilu.com/219/2020/06/22/a5a45f80e34beb493b2c35d181bb4946.png', 'shandongcounties:219-17': 'https://img11.iqilu.com/219/2020/09/21/152fd555a2b120e076bc508246891ddd.jpg', 'shandongcounties:27-7': 'https://img11.iqilu.com/27/2019/08/13/61316178e7253c638afd7701278185a5.jpg', 'shandongcounties:27-8': 'https://img11.iqilu.com/27/2019/08/13/68e6240eb2245dec5f06f5031381f319.jpg', 'shandongcounties:87-2': 'https://img11.iqilu.com/87/2019/09/20/27e5f82087162733038d42dd51e31c9a.png', 'shandongcounties:155-2': 'https://img11.iqilu.com/155/2019/12/30/c7a1f4297e54deeedec8f6eba6ee77b3.jpeg', 'shandongcounties:155-13': 'https://img11.litenews.cn/155/2025/07/19/6b6998e4cf6d4b51801ee7ae101934b1.jpg', 'shandongcounties:131-1': 'https://img11.iqilu.com/131/2019/10/18/03c33962287c444c6da6c8d654a3814e.jpg', 'shandongcounties:131-2': 'https://img11.iqilu.com/131/2019/10/18/89010ea387ffa2079662899715859ae4.jpg', 'shandongcounties:139-1': 'https://img11.iqilu.com/139/2019/10/30/01d116e5ab4bcf2bb0d8c84586887949.png', 'shandongcounties:135-3': 'https://img11.iqilu.com/135/2019/10/28/bf458f19cccb791a4397ae4986986459.png', 'shandongcounties:135-2': 'https://img11.iqilu.com/135/2019/10/28/3f4b3c85fec131b0fd7ad0610aef4180.png', 'shandongcounties:141-186': 'https://img11.litenews.cn/141/2025/08/12/a82581fc425f410380de04ebadb55e3b.png', 'shandongcounties:141-274': 'https://img11.litenews.cn/141/2025/08/12/d6aa0c9da31342628f166ec4c948a4d1.png', 'shandongcounties:111-2': 'https://img11.iqilu.com/111/2020/02/21/973752d4ed7ac0ce07e3b0bebc3ae09e.jpg', 'liaoning:854e7044de9fef5163ae36fabb72de56': 'https://epg.112114.xyz/logo/%E8%BE%BD%E5%AE%81%E6%95%99%E8%82%B2%E9%9D%92%E5%B0%91.png', 'fjtv:city-727214415649083392': 'https://fastly.jsdelivr.net/gh/fanmingming/live@main/tv/%E6%BC%B3%E5%B7%9E%E6%96%B0%E9%97%BB.png', 'dalian:7': 'https://epg.112114.xyz/logo/%E5%A4%A7%E8%BF%9E%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'dalian:9': 'https://epg.112114.xyz/logo/%E5%A4%A7%E8%BF%9E%E6%96%87%E4%BD%93.png', 'ipanda:ipanda-chengdu': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-adult-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-adult-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-villa-6-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-villa-6-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-nursery-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-nursery-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-mother-cub-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-mother-cub-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-villa-1-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-chengdu-villa-1-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-jifu-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-ruixi-qiaoyi-a': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-xinqiao': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-qingling': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-youyou': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-ruixi-qiaoyi-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-jifu-b': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-dujiangyan-chunye-qiuye': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-jiangsu-dafeng-milu': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'ipanda:ipanda-yunnan-baima-snow-mountain': 'https://epg.112114.xyz/logo/%E7%86%8A%E7%8C%AB%E9%A2%91%E9%81%93.png', 'qtv:014282221': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E5%B2%9B%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'qtv:014282223': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E5%B2%9B%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'qtv:014283886': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E5%B2%9B%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'qtv:014283895': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E5%B2%9B%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'qtv:014283894': 'https://fastly.jsdelivr.net/gh/akiralereal/iptv@main/logo-pack/%E9%9D%92%E5%B2%9B%E6%96%B0%E9%97%BB%E7%BB%BC%E5%90%88.png', 'dalian:8': 'https://fastly.jsdelivr.net/gh/wanglindl/TVlogo@main/img/Dalian2.png', 'fjtv:city-727216678547394560': 'https://fyfile.fjtv.net/file/storage1-cloudlivemanage/cloudlivemanage/2024/468/7aaf66de125d0491.jpg', 'fjtv:city-727216450918322176': 'https://fyfile.fjtv.net/file/storage1-cloudlivemanage/cloudlivemanage/2024/468/b66a58f42f35612e.png', 'fjtv:city-727212352215093248': 'https://fyfile.fjtv.net/file/storage1-cloudlivemanage/cloudlivemanage/2024/468/fcd95f182f8d8169.jpg', 'fjtv:city-727574414028103680': 'https://fyfile.fjtv.net/file/storage1-cloudlivemanage/cloudlivemanage/2024/468/0148d5c3180fd7f7.jpg', 'shandongcounties:195-1': 'https://img11.litenews.cn/195/app//2023/05/24/2636cf0915b7176bfdc6b37bf706a01d.png', 'shandongcounties:195-2': 'https://img11.litenews.cn/195/app//2023/05/24/2636cf0915b7176bfdc6b37bf706a01d.png', 'shandongcounties:403-5': 'https://img11.litenews.cn/403/2024/02/23/c6c99c1cd11bd1aa8dbdc634ea192f69.jpg', 'shandongcounties:227-1': 'https://img11.iqilu.com/227/2020/04/13/44f326106b1b7ff6d8f3520860754f6c.jpg', 'shandongcounties:227-3': 'https://img11.iqilu.com/227/2020/04/13/d5dd6313cd6afcb154c3626b2069a7f6.png', 'shandongcounties:173-1': 'https://img11.iqilu.com/173/app//2023/05/22/5c31b75c2aa4ea1e571654fb9a202681.png', 'shandongcounties:259-1': 'https://img11.litenews.cn/259/app//2023/06/28/d79f3c023e28368370dfc9d6886f30e5.png', 'shandongcounties:259-3': 'https://img11.litenews.cn/259/app//2023/06/28/d79f3c023e28368370dfc9d6886f30e5.png', 'shandongcounties:23-15': 'https://img11.iqilu.com/23/app//2022/11/16/a1de53de140feff444301d0492ec7316.png', 'shandongcounties:23-16': 'https://img11.iqilu.com/23/app//2022/11/16/a1de53de140feff444301d0492ec7316.png', 'shandongcounties:61-1': 'https://img11.litenews.cn/61/app//2023/09/20/8cc9627843f8b82e4b9249061fdc48bb.png', 'shandongcounties:61-2': 'https://img11.litenews.cn/61/app//2023/09/20/8cc9627843f8b82e4b9249061fdc48bb.png', 'shandongcounties:401-1': 'https://img11.iqilu.com/401/app//2021/09/28/e895ca28385fcfb5b13f89c35d36ef81.jpg', 'shandongcounties:185-2': 'https://img11.iqilu.com/185/2020/04/15/49959dd6a1f4079e861fb59aa610314b.jpg', 'shandongcounties:163-5': 'https://img11.iqilu.com/163/app//2023/04/27/7cdc41adb4e1ce922bb3469462f02681.jpg', 'shandongcounties:163-7': 'https://img11.iqilu.com/163/app//2023/04/27/7cdc41adb4e1ce922bb3469462f02681.jpg', 'shandongcounties:269-3': 'https://img11.iqilu.com/269/app//2023/04/17/6e10b4fa3caf82315c3610f02ab918e9.png', 'shandongcounties:153-1': 'https://img11.iqilu.com/153/2020/09/18/9455b1d78c6beadd88fe4d41d94f943a.jpg', 'shandongcounties:153-3': 'https://img11.iqilu.com/153/2020/09/18/ab9930d5ab27b4c9d4f1842595884885.jpg', 'shandongcounties:245-4': 'https://img11.litenews.cn/245/app//2023/09/25/a2e3ab2b20afa327569b641fa3434280.png', 'shandongcounties:245-6': 'https://img11.litenews.cn/245/app//2023/09/25/a2e3ab2b20afa327569b641fa3434280.png', 'shandongcounties:109-1': 'https://img11.iqilu.com/109/2019/11/21/bb4ab04199fe6803e7fdc8251bc782e9.jpg', 'shandongcounties:109-2': 'https://img11.iqilu.com/109/2019/11/21/c84694367f7297b58b286c6658c32bb0.jpg', 'shandongcounties:165-12': 'https://img11.litenews.cn/165/app//2023/08/22/c551c519f852a7d785db57c820354791.png', 'shandongcounties:165-14': 'https://img11.litenews.cn/165/app//2023/08/22/c551c519f852a7d785db57c820354791.png', 'shandongcounties:15-3': 'https://img11.iqilu.com/15/2020/04/09/8cad1fc14930275358a8db0e7c4b37c9.jpg', 'shandongcounties:133-1': 'https://img11.iqilu.com/133/app//2023/05/05/79e5b2860dbaccfc7e78f375015791cc.png', 'shandongcounties:125-2': 'https://img11.iqilu.com/125/app//2022/10/26/0a326909537257c9a4f99f2e40a90738.png', 'shandongcounties:125-3': 'https://img11.iqilu.com/125/app//2022/10/26/0a326909537257c9a4f99f2e40a90738.png', 'shandongcounties:181-1': 'https://img11.iqilu.com/181/2020/04/08/7fddab13949d229dd7da516a5ef0e53a.jpg', 'shandongcounties:263-1': 'https://img11.iqilu.com/263/app//2023/04/24/cd6ba3756f509e647765e4212f6eb7b1.png', 'shandongcounties:59-2': 'https://img11.litenews.cn/59/app//2023/08/11/720b64a48ec6939a7195b2a619918564.png', 'shandongcounties:59-3': 'https://img11.litenews.cn/59/app//2023/08/11/720b64a48ec6939a7195b2a619918564.png', 'shandongcounties:161-13': 'https://img11.iqilu.com/161/app//2023/04/24/f1d5b7dd039d11ae6712836faa459ae3.png', 'shandongcounties:161-15': 'https://img11.iqilu.com/161/app//2023/04/24/f1d5b7dd039d11ae6712836faa459ae3.png', 'shandongcounties:65-2': 'https://img11.litenews.cn/65/app//2024/08/20/e8537054160030ebe384c9aa94439869.jpg', 'shandongcounties:65-5': 'https://img11.litenews.cn/65/app//2024/08/20/e8537054160030ebe384c9aa94439869.jpg', 'liaoning:fb3cf5af7cd3bcbde56c280cad2e64cb': 'https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/198/202509221600_5101043014_H32_1080.webp'}


_YSP_CCTV_ORDER = ['cctv1', 'cctv2', 'cctv3', 'cctv4', 'cctv5', 'cctv5p',
                   'cctv6', 'cctv7', 'cctv8', 'cctv9', 'cctv10', 'cctv11',
                   'cctv12', 'cctv13', 'cctv14', 'cctv15', 'cctv16',
                   'cctv164k', 'cctv17', 'cctv4k', 'cctv8k',
                   'cctvfyjc', 'cctvdyjc', 'cctvhjjc', 'cetv1',
                   'cgtn', 'cgtnfy', 'cgtney', 'cgtnalby', 'cgtnxby',
                   'cgtnwyjl', 'gxpd']  # gxpd占位，国学由河南模块同名原位替换归省级
_YSP_WS_ORDER = ['hnws', 'bjws', 'hbws', 'gxws', 'cqws', 'szws', 'scws',
                 'hbws2']


def _all_list():
    lst = []
    ysp_by_id = {r[0]: r for r in _ysp_CHANNELS}
    # 央视31台：cast26 + 直签5台（CCTV6数字位，剧场/CETV1在8K后CGTN前）
    for cid in _YSP_CCTV_ORDER:
        r = ysp_by_id.get(cid)
        if not r:
            continue
        lst.append({'vod_id': 'ysp:' + r[0], 'vod_name': r[1],
                    'vod_pic': _LOGOS.get('ysp:' + r[0], ''),
                    'vod_remarks': '央视频道50现签', '_grp': '央视频道50'})
    for r in _zj_CHANNELS:
        lst.append({'vod_id': 'zj:' + r[0], 'vod_name': r[1], 'vod_pic': _LOGOS.get('zj:' + r[0], ''),
                    'vod_remarks': r[2] + '现签', '_grp': '地方台'})
    for key, chans, _fn in _XQ_MODULES:
        for r in chans:
            grp = _xq_group(key, r[1], r[2])
            lst.append({'vod_id': key + ':' + str(r[0]), 'vod_name': r[1],
                        'vod_pic': _LOGOS.get(key + ':' + str(r[0]), ''), 'vod_remarks': str(r[2]) + '现签',
                        '_grp': grp})
    # 卫视8台直签进卫视分类尾（36->44）
    for cid in _YSP_WS_ORDER:
        r = ysp_by_id.get(cid)
        if not r:
            continue
        lst.append({'vod_id': 'ysp:' + r[0], 'vod_name': r[1],
                    'vod_pic': _LOGOS.get('ysp:' + r[0], ''),
                    'vod_remarks': '卫视频道现签', '_grp': '卫视频道'})
    # 同名只留一条：本省线优先，其次央视频
    seen = {}
    out = []
    for x in lst:
        name = x['vod_name']
        pri = 1 if x['vod_id'].startswith('ysp:') else 0
        if name not in seen:
            seen[name] = (pri, len(out))
            out.append(x)
        elif pri < seen[name][0]:
            out[seen[name][1]] = x
            seen[name] = (pri, seen[name][1])
    return _merged_list(out)


def _pub(lst):
    return [{k: v for k, v in x.items() if not k.startswith('_')}
            for x in lst]



# ---- 本地服务中转（央视频台）：播放器只碰本地，服务现签+拉清单+改写分片 ----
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


# 官方清单同一地址只拉一次：缓存改写后清单，后台每5秒换票刷新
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
        # 央视频同一地址重拉清单会403，只换票才拉；其余台同地址可刷新
        if url == old_url and cid.startswith('ysp:'):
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


# ---- 13台直签中转：主备试拉、子清单滚动刷新、冷却只拦现签 ----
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

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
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
    global _relay_started, _RELAY_PORT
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
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _relay_started = True
            return True
        return False


# ---- 投屏设备协议核心（央视26台，票据核心；交付走统一中转） ----
import argparse, base64, binascii, collections, contextlib, dataclasses, datetime
import gzip, hashlib, hmac as _hmac, http.client, http.cookiejar, json, math, os
import random, re, secrets, socket, ssl, struct, sys, threading, time
import urllib.error, urllib.parse, urllib.request, uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LINK_IDLE_TIMEOUT = 15.0

# ---- pool.py 连接池移植（原版 transport 接线） ----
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
        outgoing={};seen=set()
        for k,v in (headers or {}).items():
            lk=k.lower()
            if lk in ('connection','host','content-length') or lk in seen:continue
            seen.add(lk);outgoing[k]=v
        if 'accept-encoding' not in seen:outgoing['Accept-Encoding']='identity'
        outgoing['Connection']='Keep-Alive'
        for attempt in range(2):
            connection,reused=self.acquire(key,timeout,context)
            try:
                connection.putrequest(method,target,skip_accept_encoding=True)
                if data is not None or method in ('POST','PUT','PATCH'):
                    connection.putheader('Content-Length',str(len(data or b'')))
                for hk,hv in outgoing.items():connection.putheader(hk,hv)
                connection.endheaders(data)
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
def _cast_request_headers(request):
    # urllib add_header capitalizes names (X-Uid->X-uid, appChannel->Appchannel,
    # UID->Uid); the raw dict stashed by HttpClient keeps the original case,
    # matching the cat-source client. Cookie/unredirected and capitalized
    # headers only fill gaps, deduped case-insensitively.
    merged={};seen=set()
    for source in (getattr(request,'_ywz_raw_headers',None) or {},
                   request.unredirected_hdrs,request.headers):
        for k,v in source.items():
            lk=k.lower()
            if lk in seen:continue
            seen.add(lk);merged[k]=v
    return merged
class _CastPooledHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self,pool):super().__init__();self.pool=pool
    def http_open(self,request):
        return self.pool.open(request.full_url,request.get_method(),_cast_request_headers(request),request.data,request.timeout,scope='control')
class _CastPooledHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self,pool,context):super().__init__(context=context);self.pool=pool;self.context=context
    def https_open(self,request):
        return self.pool.open(request.full_url,request.get_method(),_cast_request_headers(request),request.data,request.timeout,self.context,scope='control')
class _CastRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        new=super().redirect_request(req,fp,code,msg,headers,newurl)
        raw=getattr(req,'_ywz_raw_headers',None)
        if new is not None and raw:new._ywz_raw_headers=dict(raw)
        return new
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
@dataclasses .dataclass 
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
@dataclasses .dataclass 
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
@dataclasses .dataclass 
class Identity :
    x_uid :str =''
    x_fingerprint :str =''
    fingerprint_timestamp_ms :int =0 
    headers :dict =dataclasses .field (default_factory =dict )
@dataclasses .dataclass 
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
@dataclasses .dataclass 
class PlaylistCacheEntry :
    body :str =''
    content_type :str =''
    cached_at :float =0.0 
    expires_at :float =0.0 
    final_url :str =''
    android_id :str =''
    proxy_origin :str =''
    proxy_prefix :str =''
@dataclasses .dataclass 
class PlaylistCacheProbe :
    state :str =''
    age_ms :int |None =None 
@dataclasses .dataclass 
class AppStartResult :
    session_key :str =''
@dataclasses .dataclass 
class Live01Result :
    live_url :str =''
    rate :str =''
    rate_name :str =''
@dataclasses .dataclass 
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
FIXED_ANDROID_ID ='a3f7c91e5b204d68'
FIXED_MAC ='02:3a:7c:91:e5:b2'
FIXED_REGISTERED_AT =1734000000.0 
# 44版：已注册身份形态的cloud_guid占位。真实guid只能由cloud get按固定身份返回；
# 占位只用于心跳/设备上报字段，取票(live/v1/VDN)不带guid，注册失败不挡取票。
FIXED_CLOUD_GUID ='a3f7c91e-5b20-4d68-9c1e-5b204d68a3f7'
def default_device_state ()->DeviceState :
    template =DEVICE_PROFILE_POOL [0 ]
    profile =device_profile_from_template (template ,FIXED_ANDROID_ID ,FIXED_MAC )
    return DeviceState (schema_version =1 ,profile_source ='fixed.'+template ['source'],profile =profile ,screen_param =template ['screen_param'],cast_model =template ['cast_model'],x_uid =compute_x_uid (profile ),cloud_guid =FIXED_CLOUD_GUID ,registered_at =FIXED_REGISTERED_AT ,updated_at =now_f64 ())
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
    if len (state .profile .android_id )!=16 or not state .profile .mac or state .profile .android_id !=FIXED_ANDROID_ID :
        _fixed =default_device_state ()
        if state .cloud_guid and state .cloud_guid !=FIXED_CLOUD_GUID :
            _fixed .cloud_guid =state .cloud_guid
        return (_fixed ,True )
    if not state .cloud_guid :
        state .cloud_guid =FIXED_CLOUD_GUID
    if not state .registered_at or state .registered_at <=0.0 :
        state .registered_at =FIXED_REGISTERED_AT 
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
        self ._opener =urllib .request .build_opener (urllib .request .ProxyHandler ({}),urllib .request .HTTPCookieProcessor (jar ),_CastRedirectHandler (),_CastPooledHTTPHandler (_cast_pool ),_CastPooledHTTPSHandler (_cast_pool ,self ._ctx ))
        self ._jar =jar 
    def _send (self ,method :str ,url :str ,headers :dict ,data :bytes |None )->HttpResponse :
        req =urllib .request .Request (url ,data =data ,method =method )
        for k ,v in headers .items ():
            req .add_header (k ,v )
        req ._ywz_raw_headers =dict (headers )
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
@dataclasses .dataclass 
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
                log ('[设备] 24小时内已自动换新身份 5 次，停止自动重试，请手动检查网络或设备',min_interval =60.0 )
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
        log (f'[设备] 检测到 400 ({reason })，会话已清除，固定身份不变重试 (5分钟内仅一次，今日第 {wipe_no } 次)')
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
        # 44版：先走cloud get取真实guid（已注册身份形态）；注册失败/空guid
        # 不挡取票，退已存guid，再退固定占位guid继续建会话取票。
        try :
            cloud_guid =self .cloud_registration_flow (identity ,identity .x_uid )
        except Exception as reg_err :
            cloud_guid =''
            try :
                _diag_set (err =('云注册失败不挡取票:'+str (reg_err ))[:60 ])
            except Exception :
                pass
        if not cloud_guid and device_state .cloud_guid :
            cloud_guid =device_state .cloud_guid
        if not cloud_guid :
            cloud_guid =FIXED_CLOUD_GUID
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
        try :
            hb =self .heartbeat_flow (profile ,identity ,app_channel ,version ,cloud_guid )
        except Exception :
            hb =''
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

# ================= 投屏本地服务 =================
# 对照原模块 worker.py/transport.py/ts-audio-filter.js：
# 票 10 分钟换一次、刷新失败旧票继续播 30 分钟、失败后 60 秒才重试；
# 清单 2 秒缓存 + 失败回退近 20 秒旧清单 + 401/403/404 强制换票一次；
# 分片流式转发（read1 边拉边发）、Range 透传、完整分片内存缓存、同分片并发合并；
# Audio Vivid (av3a/0xd5) 音轨过滤，长度不变。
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
                       lambda m: 'URI="http://127.0.0.1:%d/seg?u=%s"' % (_CAST_PORT, _cast_enc(urllib.parse.urljoin(base_url, m.group(1)))),
                       line))
        else:
            out.append('http://127.0.0.1:%d/seg?u=%s' % (_CAST_PORT, _cast_enc(urllib.parse.urljoin(base_url, s))))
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

# ---- Audio Vivid 过滤（ts-audio-filter.js 移植，字节长度不变） ----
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


# ================= 统一中转交付（依照猫源 yangweizhe.js 重做） =================
# cast26台与13台直签共用一个本机服务、同一套 state/清单改写/分片缓存：
# cast 分片走本机中转（带签名头、Vivid过滤、Range、64MB缓存），
# 直签分片/密钥官方直连、子清单滚动刷新、去ENDLIST、冷却只拦现签。
# play 先拉清单，cast 验首分片，验不过强制换票再验，仍不过回退直签；
# 不预热不预取，点台才建会话取票。
_relay_state = {}
_relay_state_locks = {}
_relay_rewrite_lock = threading.Lock()
_relay_seg_inflight = {}
_relay_seg_inflight_lock = threading.Lock()

# ---- CCTV1诊断卡（36版）：只记录状态供详情线路名回显，不改播放逻辑 ----
# 36修：诊断落盘。电视壳可能每次调用重载py/换实例，内存_diag会丢，
# 35版实测详情全0就是这么来的。每次写入同步落盘，详情读盘回显。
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

# 加载时不重置：壳重载py会把上次播放诊断清零（35版全0真因），只在无记录时初始化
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



def _relay_trim_live(text, keep=10):
    """cast媒体清单裁到直播边缘：回放窗口过长时播放器从旧分片播起、
    seek后旧分片过期/被裁剪就停。只保留最后keep个分片，序号同步推进，
    去ENDLIST/PLAYLIST-TYPE，KEY/MAP状态带入保留段。主清单不裁。"""
    if '#EXT-X-STREAM-INF' in text:
        return text
    lines = [ln.rstrip('\r') for ln in text.splitlines()]
    seg_idx = [i for i, ln in enumerate(lines)
               if ln.strip() and not ln.strip().startswith('#')]
    if len(seg_idx) <= keep:
        return re.sub(r'(?m)^#EXT-X-(?:ENDLIST|PLAYLIST-TYPE:[^\n]*)\s*$',
                      '', text)
    first_kept = seg_idx[-keep]
    start = first_kept
    while start > 0 and lines[start - 1].strip().startswith(
            ('#EXTINF', '#EXT-X-PROGRAM-DATE-TIME', '#EXT-X-DISCONTINUITY',
             '#EXT-X-BYTERANGE', '#EXT-X-KEY', '#EXT-X-MAP')):
        start -= 1
        if lines[start].strip().startswith('#EXTINF'):
            break
    header, last_key, last_map = [], None, None
    seq, disc_seq, dropped_disc = None, None, 0
    for i, ln in enumerate(lines[:start]):
        t = ln.strip()
        if t.startswith('#EXT-X-MEDIA-SEQUENCE:'):
            try:
                seq = int(t.split(':', 1)[1])
            except Exception:
                seq = None
            continue
        if t.startswith('#EXT-X-DISCONTINUITY-SEQUENCE:'):
            try:
                disc_seq = int(t.split(':', 1)[1])
            except Exception:
                disc_seq = None
            continue
        if t.startswith('#EXT-X-KEY'):
            last_key = ln
            continue
        if t.startswith('#EXT-X-MAP'):
            last_map = ln
            continue
        if t.startswith('#EXT-X-DISCONTINUITY') and i < first_kept:
            dropped_disc += 1
            continue
        if t.startswith(('#EXTM3U', '#EXT-X-VERSION',
                         '#EXT-X-TARGETDURATION', '#EXT-X-ALLOW-CACHE',
                         '#EXT-X-INDEPENDENT-SEGMENTS')):
            header.append(ln)
    dropped = len(seg_idx) - keep
    out = list(header)
    if seq is not None:
        out.append('#EXT-X-MEDIA-SEQUENCE:%d' % (seq + dropped))
    if disc_seq is not None or dropped_disc:
        out.append('#EXT-X-DISCONTINUITY-SEQUENCE:%d'
                   % ((disc_seq or 0) + dropped_disc))
    kept_text = '\n'.join(lines[start:])
    if last_key and '#EXT-X-KEY' not in kept_text:
        out.append(last_key)
    if last_map and '#EXT-X-MAP' not in kept_text:
        out.append(last_map)
    for ln in lines[start:]:
        t = ln.strip()
        if t.startswith('#EXT-X-ENDLIST') or \
                t.startswith('#EXT-X-PLAYLIST-TYPE'):
            continue
        out.append(ln)
    return '\n'.join(out) + '\n'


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


def _relay_fetch_once(st, force=False):
    """拉一轮清单写入 state；失败抛异常带 status。"""
    local = st['local']
    if st['mode'] == 'cast':
        if local == 'cctv1':
            _diag_inc('fetch')
        # 照猫源 relayFetchListOnce cast路：ensureTicket（票10分钟换、
        # 快到期后台提前换、旧票续播30分钟）后拉票清单改写，
        # 分片走本机中转；不拍平子清单、不去ENDLIST、无序号逻辑。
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
            _relay_trim_live(text), final, st, headers)
        st['list_at'] = time.time()
        return True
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
            _relay_trim_live(text), final, st, sub['headers'])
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
    return _relay_rewrite_unified(_relay_trim_live(text), final, st,
                                   entry['headers'])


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
        if local == 'cctv1':
            _diag_inc('index')
        ok = _relay_refresh(st)
        if not st['list_text'] or (not ok and st['mode'] != 'direct'
                                   and time.time() - st['list_at'] > 20):
            return handler._send(502, 'relay sign failed', 'text/plain')
        return handler._send(200, st['list_text'],
                             'application/vnd.apple.mpegurl')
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


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass



def _direct_verify(url, header=None, timeout=6):
    # 只验 m3u8 清单：Range 拉头 2KB，200/206 且含 #EXTM3U 算活。
    # 非 m3u8（flv 等）不验，避免误杀。
    if not url or not url.startswith('http'):
        return False
    header = header or {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
    if not url or '.m3u8' not in url.split('?')[0].lower():
        return True
    try:
        h = dict(header or {})
        h['Range'] = 'bytes=0-2047'
        h.setdefault('Accept', 'application/vnd.apple.mpegurl,*/*')
        h['Accept-Encoding'] = 'identity'
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status not in (200, 206):
                return False
            return b'#EXTM3U' in r.read(2048)
    except Exception:
        return False


_WEISHI_C_FIXED = {'ningxia:nxws', 'heilongjiang:hljws_own',
                   'jlntv:yanbian'}
_weishi_b_ids = [None]


def _play_non_ysp(sid):
    mod = sid.split(':', 1)[0] if ':' in sid else ''
    t0 = time.time()
    url, header = _relay_resolve(sid)
    # 安徽/广东/新疆/澳门签空且快失败现签重试一次，慢失败不重试防挂死
    if not url and mod in ('anhui', 'gdtv', 'xinjiang', 'lotustv') \
            and time.time() - t0 < 8:
        url, header = _relay_resolve(sid)
    if _weishi_b_ids[0] is None:
        _weishi_b_ids[0] = {x['vod_id'] for x in _all_list()
                            if x['_grp'] == '卫视频道'
                            and not x['vod_id'].startswith('ysp:')
                            and not x['vod_id'].startswith('cztv:')
                            and x['vod_id'] not in _WEISHI_C_FIXED}
    # 卫视B类32台单条签址脆：签出验拉清单，失败整路重签一次。
    # 签址已耗>20秒不验直接回原址；验拉3.5秒；重签截总预算32秒。
    if url and sid in _weishi_b_ids[0] and time.time() - t0 < 20:
        vh = header if header else {'User-Agent': _zj_UA}
        if not _direct_verify(url, vh, timeout=3.5) \
                and time.time() - t0 < 18:
            if mod == 'lotustv':
                _lotustv_cache[0] = 0
                _lotustv_cache[1] = ''
            remain = 32 - (time.time() - t0)
            box = {}

            def _again():
                box['r'] = _relay_resolve(sid)

            th = threading.Thread(target=_again, daemon=True)
            th.start()
            th.join(max(0.1, remain))
            again = box.get('r')
            if again and again[0]:
                url, header = again
                left = 32 - (time.time() - t0)
                if left > 0.8:
                    _direct_verify(url, header if header
                                   else {'User-Agent': _zj_UA},
                                   timeout=min(3.5, left))
    return {'parse': 0, 'url': url, 'header': header}



# ---- 47版合并：地方现签（青岛/深圳/广西/广电云）----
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
# ---- AES: Crypto/cryptography/libcrypto/pure ----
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


# ---- 台表 ----
QD=[('qtv1at','青岛新闻综合'),('qtv2at','青岛生活服务'),('qtv3at','青岛影视'),('qtv4at','青岛都市'),('qtv6at','青岛教育')]
SZ=[('24725','深圳卫视4K','R77mK1v'),('7867','深圳卫视','AxeFRth'),('7868','深圳都市','ZwxzUXr'),('7880','深圳电视剧','4azbkoY'),('7881','深圳少儿','1SIQj6s'),('7869','深圳移动电视','wDF6KJ3'),('7944','深圳国际','sztvgjpd')]
GX_NAMES=['广西卫视','广西综艺旅游','广西都市','广西影视','广西新闻','广西国际','广西乐思购']
GDY_ROWS=[('3341', '3698', '北京', '昌平综合'), ('2281', '1463', '黑龙江', '大庆新闻综合'), ('2283', '1463', '黑龙江', '大庆教育'), ('1066', '1332', '辽宁', '金普新闻综合'), ('2598', '1332', '辽宁', '金普生活服务'), ('732', '1724', '河北', '冀州综合'), ('3654', '1425', '河北', '武强综合'), ('2125', '2556', '山西', '侯马电视台'), ('1203', '2653', '山西', '曲沃新闻综合'), ('2652', '2268', '山西', '吕梁新闻综合'), ('2653', '2268', '山西', '吕梁影视生活'), ('3406', '1779', '山西', '交城电视台'), ('3407', '1723', '山西', '潞州融媒'), ('2511', '3580', '山西', '芮城综合'), ('2308', '3185', '山东', '淄博新闻综合'), ('3492', '4042', '山东', '菏泽一套'), ('3493', '4042', '山东', '菏泽二套'), ('1588', '2465', '安徽', '宁国新闻综合'), ('3390', '4180', '安徽', '宿松新闻综合'), ('3350', '4104', '安徽', '桐城综合'), ('2851', '2577', '安徽', '阜阳新闻综合'), ('2853', '2577', '安徽', '阜阳生活'), ('142', '1081', '河南', '南阳新闻综合'), ('295', '1081', '河南', '南阳公共'), ('296', '1081', '河南', '南阳科教'), ('3662', '3616', '河南', '濮阳新闻综合'), ('3017', '3616', '河南', '濮阳公共'), ('340', '1465', '河南', '鹤壁新闻综合'), ('3061', '1500', '湖北', '襄阳综合'), ('2675', '1500', '湖北', '襄阳经济生活'), ('304', '1487', '湖北', '随州综合'), ('305', '1487', '湖北', '随州农村'), ('509', '1832', '湖北', '仙桃综合'), ('1982', '3165', '湖北', '蔡甸新闻综合'), ('2904', '3951', '湖北', '新洲综合'), ('3031', '3065', '湖北', '黄石新闻综合'), ('3032', '3065', '湖北', '黄石都市'), ('3623', '3065', '湖北', '黄石公共'), ('1811', '3179', '湖北', '恩施文旅'), ('3522', '3179', '湖北', '巴东综合'), ('3567', '3179', '湖北', '咸丰综合'), ('3612', '1936', '湖北', '荆门新闻综合'), ('346', '1648', '湖南', '长沙新闻综合'), ('348', '1648', '湖南', '长沙政法'), ('1788', '3275', '湖南', '浏阳电视台'), ('1699', '2193', '湖南', '岳阳新闻综合'), ('1701', '2193', '湖南', '岳阳文旅都市'), ('2053', '1366', '湖南', '株洲新闻综合'), ('1724', '1632', '湖南', '南县新闻'), ('3088', '4100', '湖南', '宜章新闻综合'), ('2574', '3313', '江西', '鹰潭新闻综合'), ('2778', '1610', '江苏', '淮安综合'), ('3177', '1812', '江苏', '新沂综合'), ('1181', '1482', '浙江', '富阳新闻综合'), ('2513', '3767', '浙江', '临平新闻'), ('187', '1176', '浙江', '建德综合'), ('170', '1356', '浙江', '乐清综合'), ('171', '1356', '浙江', '乐清新闻'), ('1335', '2768', '浙江', '永嘉新闻综合'), ('911', '1639', '浙江', '温岭新闻综合'), ('1287', '1639', '浙江', '温岭民生休闲'), ('1603', '2515', '浙江', '仙居新闻综合'), ('1361', '2840', '浙江', '新昌新闻'), ('1362', '2840', '浙江', '新昌生活'), ('1423', '1329', '浙江', '宁海新闻综合'), ('3152', '3512', '浙江', '奉化新闻综合'), ('1499', '1253', '浙江', '安吉新闻综合'), ('3711', '4099', '浙江', '金华新闻综合'), ('1796', '3071', '浙江', '义乌新闻'), ('2133', '3071', '浙江', '义乌商贸'), ('3090', '3071', '浙江', '义乌文艺'), ('1511', '1043', '浙江', '桐乡新闻综合'), ('699', '1945', '福建', '福清综合'), ('2068', '2656', '福建', '闽侯综合'), ('907', '1118', '福建', '平潭新闻综合'), ('908', '1118', '福建', '平潭旅游文化'), ('2597', '3454', '福建', '永安综合'), ('425', '1567', '福建', '沙县综合'), ('765', '2055', '福建', '尤溪综合'), ('2333', '3708', '福建', '泉港一套'), ('1792', '2311', '福建', '永春综合'), ('3102', '4113', '福建', '集美综合'), ('643', '1629', '广东', '信宜综合'), ('1902', '3370', '广西', '柳州新闻综合'), ('1808', '3370', '广西', '柳州科教'), ('3289', '4042', '广西', '玉林新闻综合'), ('3043', '4088', '贵州', '印江电视台'), ('1670', '1822', '四川', '南江电视台'), ('3686', '3277', '四川', '绵竹电视台'), ('391', '1743', '四川', '射洪综合'), ('2229', '3643', '新疆', '阿克苏汉语综合'), ('2233', '3643', '新疆', '阿克苏维语综合'), ('2234', '3643', '新疆', '阿克苏党员教育'), ('3377', '4239', '新疆', '布尔津哈萨克语'), ('1330', '1669', '海南', '儋州电视台'), ('64', '1114', '湖北', '孝感新闻'), ('3683', '1114', '湖北', '孝感生活'), ('2199', '2013', '湖北', '监利综合'), ('3724', '3179', '湖北', '恩施综合'), ('3831', '1887', '湖北', '阳新综合'), ('3947', '4736', '湖北', '房县综合'), ('3820', '3659', '湖北', '郧阳电视台'), ('1185', '1324', '浙江', '兰溪新闻综合'), ('2747', '3568', '浙江', '临安电视台'), ('3566', '1163', '浙江', '桐庐综合'), ('3697', '1346', '浙江', '慈溪新闻综合'), ('4051', '1358', '浙江', '永康新闻综合'), ('4050', '1358', '浙江', '永康华溪'), ('1343', '2502', '湖南', '道县综合'), ('2134', '1366', '湖南', '株洲公共'), ('3830', '1648', '湖南', '长沙文旅'), ('3991', '4802', '湖南', '湘西综合'), ('3990', '4802', '湖南', '湘西文化旅游'), ('356', '1648', '湖南', '长沙移动电视'), ('2803', '3350', '福建', '漳浦综合'), ('3952', '4744', '福建', '霞浦新闻'), ('175', '1116', '福建', '漳州新闻综合'), ('2201', '2593', '安徽', '蚌埠新闻'), ('3216', '1469', '安徽', '阜南新闻综合'), ('3886', '1610', '江苏', '淮安公共'), ('3706', '4436', '河南', '新乡新闻综合'), ('3708', '4436', '河南', '新乡公共'), ('3817', '2562', '河北', '饶阳综合'), ('1434', '1132', '广东', '开平综合'), ('4007', '4814', '贵州', '贵阳新闻综合'), ('3366', '4239', '新疆', '布尔津汉语'), ('1356', '2768', '慢直播', '永嘉风光轮播'), ('1616', '3177', '慢直播', '福鼎太姥大道环岛路段'), ('1889', '1717', '慢直播', '安溪实验小学路口'), ('1934', '1717', '慢直播', '安溪政府路口'), ('1935', '1717', '慢直播', '安溪南门大桥'), ('1937', '1717', '慢直播', '安溪北石高速路口'), ('2006', '3165', '慢直播', '蔡甸广场'), ('2007', '3165', '慢直播', '蔡甸后官湖湿地公园'), ('2008', '3165', '慢直播', '蔡甸高速出入口'), ('2109', '3277', '慢直播', '绵竹回澜大道路口'), ('2336', '1364', '慢直播', '砀山和美乡村直播间'), ('2429', '2311', '慢直播', '永春十里桃源'), ('2506', '3177', '慢直播', '福鼎桐江溪畔'), ('2566', '2193', '慢直播', '岳阳洞庭南路'), ('2716', '1356', '慢直播', '乐清清远路'), ('2718', '1356', '慢直播', '乐清红绿灯路口'), ('2737', '1356', '慢直播', '乐清南虹广场'), ('2848', '2311', '慢直播', '永春全景'), ('2971', '3659', '慢直播', '郧阳二桥'), ('3107', '2055', '慢直播', '尤溪紫阳公园'), ('3175', '3065', '慢直播', '黄石团城山人民广场'), ('3181', '1812', '慢直播', '新沂新悦广场'), ('3249', '1206', '慢直播', '徐州湖东路入口'), ('3250', '1206', '慢直播', '徐州云龙湖荷花池'), ('3303', '1812', '慢直播', '新沂戴斯酒店'), ('3336', '1487', '慢直播', '随州一湖两岸'), ('3339', '1043', '慢直播', '桐乡濮院古镇'), ('3345', '1043', '慢直播', '桐乡信号塔'), ('3346', '1043', '慢直播', '桐乡凤凰湖'), ('3360', '1043', '慢直播', '桐乡乌镇白莲塔'), ('3382', '3744', '慢直播', '许昌科技广场'), ('3383', '3744', '慢直播', '许昌春秋码头'), ('3391', '3744', '慢直播', '许昌曹魏古城'), ('3405', '3744', '慢直播', '许昌云鼎广场'), ('3433', '3744', '慢直播', '许昌金汇广场'), ('3434', '1487', '慢直播', '广水东岳广场'), ('3435', '1487', '慢直播', '广水魁星楼'), ('3455', '4101', '慢直播', '张家口inzone商场'), ('3477', '2311', '慢直播', '永春五里古街'), ('3512', '3512', '慢直播', '奉化林家万亩桃园东'), ('3513', '3512', '慢直播', '奉化林家桃花南'), ('3581', '1163', '慢直播', '桐庐富春未来城'), ('3582', '1163', '慢直播', '桐庐富春江一桥'), ('3583', '1163', '慢直播', '桐庐春江两岸'), ('3584', '1163', '慢直播', '桐庐迎春南路'), ('3588', '3350', '慢直播', '漳浦绥安鹿溪点'), ('3589', '3350', '慢直播', '漳浦大峰山'), ('3591', '3350', '慢直播', '漳浦深土'), ('3592', '3350', '慢直播', '漳浦官浔'), ('3609', '3796', '慢直播', '阿克苏原七中'), ('3617', '4087', '慢直播', '鄂州城市俯瞰'), ('3639', '3796', '慢直播', '阿克苏广场'), ('3670', '1812', '慢直播', '新沂体育中心'), ('3672', '1425', '慢直播', '武强音乐公园'), ('3710', '1629', '慢直播', '信宜风光'), ('3714', '1425', '慢直播', '武强音乐小镇'), ('3815', '2193', '慢直播', '岳阳洞庭南路二'), ('3819', '2756', '慢直播', '珠海金湾'), ('3844', '1545', '慢直播', '如皋龙游河风景区'), ('3845', '1545', '慢直播', '如皋奥体中心'), ('3853', '3744', '慢直播', '许昌灞陵桥景区运粮河'), ('3858', '1545', '慢直播', '如皋标龙'), ('3859', '1545', '慢直播', '如皋火车站'), ('3860', '1545', '慢直播', '如皋钟楼'), ('3861', '1545', '慢直播', '如皋月星家居'), ('3865', '1545', '慢直播', '如皋奥体中心特写'), ('3869', '3744', '慢直播', '许昌灞陵桥红石影壁'), ('3870', '3744', '慢直播', '许昌灞凌桥入门处内西'), ('3872', '3744', '慢直播', '许昌关羽桥'), ('3874', '3744', '慢直播', '许昌春秋楼问安亭'), ('3875', '3744', '慢直播', '许昌春秋楼'), ('3887', '3744', '慢直播', '许昌七一路时代广场'), ('3889', '3744', '慢直播', '许昌胖东来天使城'), ('3890', '1487', '慢直播', '随州文化公园'), ('3892', '3744', '慢直播', '许昌西站'), ('3900', '3744', '慢直播', '许昌春水桥'), ('3903', '3744', '慢直播', '许昌莲花湾'), ('3906', '3744', '慢直播', '许昌南关桥西'), ('3907', '3744', '慢直播', '许昌中立交'), ('3909', '3744', '慢直播', '许昌京港澳高速许昌站'), ('3911', '3744', '慢直播', '许昌西湖公园'), ('3913', '3744', '慢直播', '许昌望仙桥'), ('3942', '3566', '慢直播', '连云港云海观日'), ('3960', '4736', '慢直播', '房县慢直播'), ('3966', '4096', '慢直播', '宣恩河滨广场'), ('3968', '4096', '慢直播', '宣恩风雨桥'), ('3969', '4096', '慢直播', '宣恩城市阳台'), ('3972', '4096', '慢直播', '宣恩寨遇广场'), ('3988', '4096', '慢直播', '宣恩七姊妹山'), ('4002', '4096', '慢直播', '宣恩贡秀'), ('4021', '3796', '慢直播', '阿克苏城市全景'), ('4022', '1130', '慢直播', '江夏中央大公园'), ('4024', '2756', '慢直播', '珠海金湾二'), ('4031', '4398', '慢直播', '武夷山'), ('4034', '4096', '慢直播', '宣恩大桥'), ('4035', '4096', '慢直播', '宣恩狮子关'), ('4041', '3566', '慢直播', '连云港大沙湾')]
def _df_all():
    out=[]
    for s,n in QD: out.append(('qd:'+s,n,'青岛'))
    for i,n,l in SZ: out.append(('sz:'+i,n,'深圳'))
    for i,n in enumerate(GX_NAMES): out.append(('gx:%d'%i,n,'广西'))
    for pid,uin,grp,n in GDY_ROWS:
        if grp=='慢直播': continue
        out.append(('gdy:%s:%s'%(pid,uin),n,'广电云·'+grp))
    return out
# ---- 青岛解密 ----
_QD_KEY=bytes.fromhex('7164786d746f74746172637669646574')
def _qd_dec(data):
    if len(data)<=44 or data[:18]!=b'ARCVIDEO-PROTECTED': return data
    pkt=data[19]; s=int.from_bytes(data[20:24],'big'); o=(data[32]+1)*pkt
    wrapped=data[min(o,s)+28:min(o,s)+44]
    inner=_aes_dec(wrapped,_QD_KEY,'cbc')
    clen=16*((s+15)//16)
    cipher=data[28:28+o]+data[44+o:44+clen] if o<clen else data[28:28+clen]
    return _aes_dec(cipher,inner,'cbc')[:s]
# ---- 广西 ----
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
# ---- 深圳 ----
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
# ---- 广电云 WS ----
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
# ---- 中转服务 ----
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
                return self._send(200,_rewrite(txt2,vurl,'','/gxseg/%d?u='%idx).encode(),'application/vnd.apple.mpegurl')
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
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object): pass

_PROV_ORDER = ['北京','天津','河北','山西','内蒙古','辽宁','吉林','黑龙江','上海','江苏','浙江','安徽','福建','江西','山东','河南','湖北','湖南','广东','广西','海南','重庆','四川','贵州','云南','西藏','陕西','甘肃','青海','宁夏','新疆','香港','澳门']
_PROV_ALIAS = {'杭州':'浙江','宁波':'浙江','嘉兴':'浙江','绍兴':'浙江','台州':'浙江','浙江地方':'浙江','深圳':'广东','青岛':'山东'}

def _merged_list(out):
    # 现有省级/地方台归各省板块；央视/卫视不动
    for x in out:
        if x['_grp'] in ('省级台','地方台'):
            prov = x['vod_remarks'].replace('现签','')
            x['_grp'] = _PROV_ALIAS.get(prov, prov)
    # 地方现签242台：卫视归卫视，其余进各省板块；重复台去旧留新
    for vid, name, grp in _df_all():
        if grp.startswith('广电云·'):
            prov = grp.split('·',1)[1]
        else:
            prov = _PROV_ALIAS.get(grp, grp)
        new_grp = '卫视频道' if '卫视' in name else prov
        entry = {'vod_id': vid, 'vod_name': name,
                 'vod_pic': _LOGOS.get(vid, ''),
                 'vod_remarks': grp + '现签', '_grp': new_grp}
        # 同名旧线去除，新线原位替换（深圳/广西卫视本省线、广电云长沙/漳州）
        for i, x in enumerate(out):
            if x['vod_name'] == name:
                if x['vod_pic'] and not entry['vod_pic']:
                    entry['vod_pic'] = x['vod_pic']
                out[i] = entry
                break
        else:
            out.append(entry)
    # 排序：央视、卫视、各省；组内保持原序
    rank = {'央视频道50': 0, '卫视频道': 1}
    for i, p in enumerate(_PROV_ORDER):
        rank[p] = 2 + i
    out.sort(key=lambda x: rank.get(x['_grp'], 99))
    return out


class Spider(_BaseSpider):
    def init(self, extend=''):
        pass

    def getName(self):
        return '央卫浙现签'

    def homeContent(self, filter=False):
        lst = _all_list()
        classes = []
        for x in lst:
            if x['_grp'] not in [c['type_id'] for c in classes]:
                nm = x['_grp']
                classes.append({'type_id': x['_grp'], 'type_name': nm})
        return {'class': classes, 'list': _pub(lst)}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        grp = {'cctv': '央视频道50', 'ws': '卫视频道'}.get(tid, tid)
        lst = [x for x in _all_list()
               if grp is None or x['_grp'] == grp]
        lst = _pub(lst)
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        cid = ids[0] if ids else ''
        name = cid
        for x in _all_list():
            if x['vod_id'] == cid:
                name = x['vod_name']
        item = {'vod_id': cid, 'vod_name': name, 'vod_pic': _LOGOS.get(cid, ''),
                'vod_play_from': '央卫浙现签',
                'vod_play_url': '直播$' + cid}
        if cid == 'ysp:cctv1':
            # 诊断线路只回显状态，点它与直播同路重播；停后重进详情截图线路名
            item['vod_play_from'] = '央卫浙现签$$$诊断50'
            item['vod_play_url'] = '直播$' + cid + '$$$' + _diag_line() + '$' + cid
            item['vod_remarks'] = _diag_line()
            item['vod_content'] = _diag_line()
        return {'list': [item]}

    def playerContent(self, flag, id, vipFlags=None):
        sid = str(id)
        if sid.startswith(('qd:', 'sz:', 'gx:', 'gdy:')):
            port = _df_start()
            if sid.startswith('qd:'):
                url = 'http://127.0.0.1:%d/qd/%s.m3u8' % (port, sid[3:])
            elif sid.startswith('sz:'):
                url = 'http://127.0.0.1:%d/sz/%s.m3u8' % (port, sid[3:])
            elif sid.startswith('gx:'):
                url = 'http://127.0.0.1:%d/gx/%s.m3u8' % (port, sid[3:])
            else:
                url = 'http://127.0.0.1:%d/gdy/%s.m3u8' % (port, sid[4:])
            return {'parse': 0, 'format': 'm3u8', 'url': url, 'header': {}}
        if sid.startswith('ysp:'):
            local = sid[4:]
            if local == 'cctv1':
                _diag_reset()
                _diag_set(play='进')
            # cast26台照猫源中转交付：play先拉清单验首分片，
            # 成则回本机中转地址；不成回退现签直签。13台同路。
            relay_ok = _relay_start()
            if local == 'cctv1':
                _diag_set(relay='OK' if relay_ok else '失败')
            if relay_ok:
                st = None
                try:
                    st = _relay_prepare(local)
                except Exception as _perr:
                    st = None
                    if local == 'cctv1':
                        try:
                            _diag_set(err='中转异常' + (str(_perr)[:40]
                                      or type(_perr).__name__))
                        except Exception:
                            pass
                        _diag_set(err='备' + (str(_perr)[:40] or type(_perr).__name__))
                if local == 'cctv1':
                    _diag_set(prep='OK' if st and st['list_text'] else '失败')
                if st and st['list_text']:
                    if local == 'cctv1':
                        _diag_set(back='中转')
                    return {'parse': 0, 'format': 'm3u8', 'header': {},
                            'url': 'http://127.0.0.1:%d/relay/%s/index.m3u8'
                                   % (_RELAY_PORT, local)}
            if local == 'cctv1':
                _diag_set(prep='失败')
            # 回退直签：签空强制重签一次，不回空地址给壳（空地址=2004）
            urls = _ysp_sign_entries(local)
            if not urls:
                urls = _ysp_sign_entries(local, force=True)
            if local == 'cctv1':
                _diag_set(back='直签%d条' % len(urls) if urls else '空')
            hdr = {'User-Agent': 'qqlive',
                   'Referer': 'https://live.cctv.cn/'}
            good = ''
            for _u in urls:
                if _direct_verify(_u, hdr):
                    good = _u
                    break
            if good:
                if local == 'cctv1':
                    _diag_set(back='直签验通')
                return {'parse': 0, 'format': 'm3u8',
                        'url': good, 'header': hdr}
            # 签名地址壳内直连也拉不动：交给壳自身解析（parse=1），
            # 部分 TVBox 壳对央视频地址有内置处理，多一条活路
            if urls:
                if local == 'cctv1':
                    _diag_set(back='壳解析')
                return {'parse': 1, 'format': 'm3u8',
                        'url': urls[0], 'header': hdr}
            if local == 'cctv1':
                _diag_set(back='空')
            return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': hdr}
        # 非央视台：卫视B类签出验拉失败重签，余台签出直接给（广东直签无中转）
        return _play_non_ysp(sid)

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _pub([x for x in _all_list()
                               if key in x['vod_name']])}
