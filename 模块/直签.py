# -*- coding: utf-8 -*-
"""直签模块：15台央视线台表+续票参数（110秒缓存、75秒提前换、失败停签60秒）。
真现签逻辑在豆瓣93嵌入模块，本模块本地试只给台表和央视id，resolve返回空并注明。
接口 resolve(台名)->地址，channels()->台名表。"""
TTL = 110.0
RENEW_AGE = 75.0
PENALTY = 60.0
CHANNELS = {
    'CCTV6电影': 'cctv6', 'CCTV风云剧场': 'cctvfyjc',
    'CCTV第一剧场': 'cctvdyjc', 'CCTV怀旧剧场': 'cctvhjjc',
    'CETV1': 'cetv1', '湖南卫视': 'hnws', '北京卫视': 'bjws',
    '湖北卫视': 'hbws', '重庆卫视': 'cqws', '四川卫视': 'scws',
    '河北卫视': 'hbws2', '东南卫视': 'fjdnhz', '宁夏卫视': 'nxws',
    '新疆卫视': 'xjws', '辽宁卫视': 'lnws',
}
def channels(): return list(CHANNELS)
def resolve(name):
    return ''  # 本地试不现签，真现签靠豆瓣93
