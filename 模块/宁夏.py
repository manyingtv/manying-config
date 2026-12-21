# -*- coding: utf-8 -*-
"""宁夏模块：公共/文旅93换新域名，探针电视直连中转都能播。
宁夏卫视本省线播放器不认，只留地址备查，正式走直签央视线。
接口 resolve(台名)->地址，channels()->台名表。本地试。"""
CHANNELS = {
    '宁夏公共': 'https://hls.ningxiahuangheyun.com/live/nxgg1M.m3u8',
    '宁夏文旅': 'https://hls.ningxiahuangheyun.com/live/nxwl1M.m3u8',
    '宁夏卫视': 'https://hls.ningxiahuangheyun.com/live/nxws1M.m3u8',
}
HEADERS = {'User-Agent': 'Mozilla/5.0'}
def channels(): return list(CHANNELS)
def resolve(name): return CHANNELS.get(name, '')
