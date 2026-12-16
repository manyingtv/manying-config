# -*- coding: utf-8 -*-
"""
地方现签1：青岛5台+深圳7台+广西7台+广电云223路，官方现签本机中转。
青岛/广西分片本机解密，深圳逐路径重签，广电云挂会话保活清单中继。
"""
from __future__ import annotations
# ---- 采集/接口地址 ----
QTV_MANIFEST = 'https://video11.qtv.com.cn/drm/%s/manifest.m3u8'
GX_LIST_API = 'https://api2019.gxtv.cn/memberApi/channel/channelList'
SZ_CATALOG = 'https://apix.scms.sztv.com.cn/api/com/catalog/getCatalogList?isTree=0&tenantId=ysz&types=2&appCode=20'
SZ_KEY_API = 'https://hls-api.sztv.com.cn/getCutvHlsLiveKey'
GDY_API = 'https://1812501212048408.cn-hangzhou.fc.aliyuncs.com/2016-08-15/proxy/node-api.online/node-api/tv/'
import base64, hashlib, hmac, json, os, re, socket, ssl, struct, threading, time, urllib.parse, urllib.request, urllib.error, uuid
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
def _get(url,headers=None,timeout=12,data=None):
    h={'User-Agent':UA,'Accept-Encoding':'identity'}; 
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
def _all():
    out=[]
    for s,n in QD: out.append(('qd:'+s,n,'青岛'))
    for i,n,l in SZ: out.append(('sz:'+i,n,'深圳'))
    for i,n in enumerate(GX_NAMES): out.append(('gx:%d'%i,n,'广西'))
    for pid,uin,grp,n in GDY_ROWS: out.append(('gdy:%s:%s'%(pid,uin),n,'广电云·'+grp))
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
    rows=json.loads(_get(GX_LIST_API,{'Referer':'https://tv.gxtv.cn/'},20,form).decode())['data']['rows'][:7]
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
    raw=_get('%s?t=%d&id=%s&token=%s&at=1'%(SZ_KEY_API,sec,live,tok),{'Referer':'https://www.sztv.com.cn/'},12).decode().strip().strip('"')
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
    threading.Thread(target=lambda: _get('https://sztv-live.sztv.com.cn/favicon.ico',{'Referer':'https://www.sztv.com.cn/'},5),daemon=True).start()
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
    info=json.loads(_get(GDY_API+'channelInfo?id=%s&uin=%s'%(pid,uin),hdr,12).decode())['data']
    cid=str(uuid.uuid4())
    play=json.loads(_get(GDY_API+'getPlayAddress?id=%s&uin=%s&clientId=%s'%(pid,uin,cid),hdr,12).decode())
    hls=(play.get('data') or {}).get('hlsUrl','')
    if not hls: raise IOError('gdy no hls')
    sess={'at':time.time(),'used':time.time(),'hls':hls,'cid':cid}
    def watch():
        try:
            s=_ws_connect('bapi.guangdianyun.tv',443,'/v1/stats/channel/watchTime')
            threading.Thread(target=_ws_recv_loop,args=(s,),daemon=True).start()
            first=True
            while time.time()-sess['used']<120:
                msg=json.dumps({'msg':'first' if first else '','uuid':cid,'ua':UA,'time':int(time.time()),'userId':0,'id':int(pid),'type':'tv','uin':int(uin),'liveNowStatus':1})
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
_PORT=[0]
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
class _H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _send(self,code,body,ct='video/mp2t'):
        self.send_response(code); self.send_header('Content-Type',ct); self.send_header('Content-Length',str(len(body))); self.end_headers()
        if self.command!='HEAD': self.wfile.write(body)
    def do_GET(self):
        u=urllib.parse.urlparse(self.path); q=urllib.parse.parse_qs(u.query)
        try:
            if u.path.startswith('/qd/'):
                stream=u.path[4:-5]; base=QTV_MANIFEST%stream
                txt=_get(base,{'Referer':'https://www.qtv.com.cn/live/tv/'}).decode()
                return self._send(200,_rewrite(txt,base,'','/qdseg?u=').encode(),'application/vnd.apple.mpegurl')
            if u.path=='/qdseg':
                return self._send(200,_qd_dec(_get(q['u'][0],{'Referer':'https://www.qtv.com.cn/live/tv/'},15)))
            if u.path.startswith('/gx/'):
                idx=int(u.path[4:-5]); row=_gx_rows()[idx]
                txt=_get(row['encodeM3u8'],{'Referer':'https://tv.gxtv.cn/'}).decode()
                var=[l.strip() for l in txt.splitlines() if l.strip() and not l.startswith('#')][0]
                vurl=urllib.parse.urljoin(row['encodeM3u8'],var)
                txt2=_get(vurl,{'Referer':'https://tv.gxtv.cn/'}).decode()
                return self._send(200,_rewrite(txt2,vurl,'','/gxseg/%d?u='%idx).encode(),'application/vnd.apple.mpegurl')
            if u.path.startswith('/gxseg/'):
                idx=int(u.path[7:]); row=_gx_rows()[idx]
                seg=_get(q['u'][0],{'Referer':'https://tv.gxtv.cn/'},20)
                return self._send(200,_gx_dec(seg,row['encodingId'],row['encodingKey']))
            if u.path.startswith('/sz/'):
                cid=u.path[4:-5]; row=[r for r in SZ if r[0]==cid][0]
                _sz_ping()
                path='/%s/500/%s.m3u8'%(row[2],_sz_playkey(row[2]))
                txt=_get(_sz_sign(path),{'Referer':'https://www.sztv.com.cn/'},15).decode()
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
                _sz_ping(); body=_get(_sz_sign(q['u'][0]),{'Referer':'https://www.sztv.com.cn/'},15)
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
                        txt=_get(sess['hls'],{'Referer':'https://web.guangdianyun.tv/tv/?id='+pid},10).decode()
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
def _start():
    if _PORT[0]: return _PORT[0]
    for port in range(18990,19000):
        try:
            srv=ThreadingHTTPServer(('127.0.0.1',port),_H); break
        except Exception: continue
    else:
        srv=ThreadingHTTPServer(('127.0.0.1',0),_H); port=srv.server_address[1]
    _PORT[0]=port
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return port
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object): pass
class Spider(_BaseSpider):
    def init(self,extend=''): pass
    def getName(self): return '地方现签'
    def homeContent(self,filter=False):
        classes=[{'type_id':'qd','type_name':'青岛1'},{'type_id':'sz','type_name':'深圳1'},{'type_id':'gx','type_name':'广西1'},{'type_id':'gdy','type_name':'广电云1'}]
        lst=[{'vod_id':i,'vod_name':n,'vod_pic':'','vod_remarks':g} for i,n,g in _all()[:19]]
        return {'class':classes,'list':lst}
    def categoryContent(self,tid,pg,filter=False,extend=None):
        pref={'qd':'qd:','sz':'sz:','gx':'gx:','gdy':'gdy:'}.get(tid,'')
        lst=[{'vod_id':i,'vod_name':n,'vod_pic':'','vod_remarks':g} for i,n,g in _all() if i.startswith(pref)]
        return {'list':lst,'page':1,'pagecount':1,'limit':len(lst),'total':len(lst)}
    def detailContent(self,ids):
        cid=ids[0] if ids else ''; name=cid
        for i,n,g in _all():
            if i==cid: name=n
        return {'list':[{'vod_id':cid,'vod_name':name,'vod_pic':'','vod_play_from':'地方现签','vod_play_url':'直播$'+cid}]}
    def playerContent(self,flag,id,vipFlags=None):
        port=_start(); sid=str(id)
        if sid.startswith('qd:'): url='http://127.0.0.1:%d/qd/%s.m3u8'%(port,sid[3:])
        elif sid.startswith('sz:'): url='http://127.0.0.1:%d/sz/%s.m3u8'%(port,sid[3:])
        elif sid.startswith('gx:'): url='http://127.0.0.1:%d/gx/%s.m3u8'%(port,sid[3:])
        elif sid.startswith('gdy:'): url='http://127.0.0.1:%d/gdy/%s.m3u8'%(port,sid[4:])
        else: url=''
        return {'parse':0,'format':'m3u8','url':url,'header':{}}
    def searchContent(self,key,quick=False,pg=1):
        lst=[{'vod_id':i,'vod_name':n,'vod_pic':'','vod_remarks':g} for i,n,g in _all() if key in n]
        return {'list':lst}
