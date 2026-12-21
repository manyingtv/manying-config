# -*- coding: utf-8 -*-
"""浙江模块：浙江卫视92点台现签走法简化。清单本机中转固定地址由调度探针做，
本模块只给官方清单地址。接口 resolve(台名)->地址，channels()->台名表。本地试。"""
CHANNELS = {'浙江卫视': 'https://ali-xwl.cztv.com/channels/lantian/channel101/1080p.m3u8'}
HEADERS = {'User-Agent': 'Mozilla/5.0'}
def channels(): return list(CHANNELS)
def resolve(name): return CHANNELS.get(name, '')
