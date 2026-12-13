"""
@header({
  searchable: 0,
  filterable: 1,
  quickSearch: 0,
  title: '豆瓣',
  lang: 'hipy',
})
================================================================================
豆瓣推荐 — 纯 Python / 标准库 hipy 源。
数据走豆瓣官方接口：首页为实时热门清单；热门电影、热播剧集、热播综艺、
电影榜单、电视剧榜单走豆瓣 frodo 官方榜单/集合（需按 frodo 规则签名）；
电影筛选、电视筛选走 frodo recommend，筛选名单与顺序是豆瓣接口自带
的官方分类表，选了的条件拼成 tags 一起传，跟着官方自动更新。
本站只出片单海报，每条 vod_id 为 msearch:片名，点开后由壳按片名
全网搜索其它站播放，本站自身不提供播放地址。
角标规则：剧集的集数进度和评分两个都显示（中间用 · 隔开）。
能看到更新进度的照实显示（更新至X集，全集的显示「完结」）；
看不到进度的去详情核对首播日期：超过半年的肯定播完了、
显示「完结」，半年内的显示总集数「共X集」。电影只显示
评分；分数是 0 的（新片或打分人太少）跟豆瓣一致显示
「暂无评分」，完全没评分字段的条目不挂角标。
分类（共 7 个）：热门电影 / 热播剧集 / 热播综艺 / 电影筛选 / 电视筛选 /
电影榜单 / 电视剧榜单，均为豆瓣官方现成榜单与分类，自动更新。
封面图须带豆瓣来源页才给图，vod_pic 尾部已按壳的格式附上。
另：init 时顺带在后台启动本地直播服务（127.0.0.1:18977），
/migu.m3u 为咪咕名单，/merged.m3u 为合并名单（咪咕源一、
咕噜现签源二、爬虫线源三起；明星轮播为虎牙 AL 节点现签源一、
中转线源二），供电视的直播列表取台，
豆瓣界面本身无任何变化。
所有请求单次超时 8 秒，失败重试一次或返回旧缓存，绝不挂死；
结果带 30 分钟内存缓存。
================================================================================
"""

# 接口域名表（改域名只改这里）
HOST = 'https://movie.douban.com'
PIC_REFERER = '@Referer=https://movie.douban.com/'

import base64
import datetime
import hashlib
import hmac
import json
import re
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


PAGE_SIZE = 20
CACHE_TTL = 1800  # 秒

# 豆瓣 frodo 接口：请求需按 frodo 规则签名（hmac-sha1）
FRODO_HOST = 'https://frodo.douban.com'
FRODO_APIKEY = '0dad551ec0f84ed02907ff5c42e8ec70'
FRODO_SECRET = 'bf7dddc7c9cfe6f7'

# 热播剧集的分类片 -> 豆瓣官方集合（综合就是热播集合本身）
TV_HOT_COLLECTIONS = {
    '热门': 'tv_hot',
    '国产剧': 'tv_domestic',
    '欧美剧': 'tv_american',
    '日剧': 'tv_japanese',
    '韩剧': 'tv_korean',
    '动画': 'tv_animation',
}
# 热播综艺的分类片 -> 豆瓣官方集合
SHOW_HOT_COLLECTIONS = {
    '综合': 'show_hot',
    '国内': 'show_domestic',
    '国外': 'show_foreign',
}
# 榜单分类的切换片 -> 豆瓣官方集合
RANK_MOVIE = [('实时热门电影', 'movie_real_time_hotest'),
              ('一周口碑电影榜', 'movie_weekly_best'),
              ('豆瓣电影Top250', 'movie_top250')]
RANK_TV = [('实时热门电视', 'tv_real_time_hotest'),
           ('华语口碑剧集榜', 'tv_chinese_best_weekly'),
           ('全球口碑剧集榜', 'tv_global_best_weekly'),
           ('国内口碑综艺榜', 'show_chinese_best_weekly'),
           ('国外口碑综艺榜', 'show_global_best_weekly')]

CATE_ORDER = ['hot_gaia', 'tv_hot', 'show_hot', 'movie_filter',
              'tv_filter', 'rank_list_movie', 'rank_list_tv']
CATE_NAME = {
    'hot_gaia': '热门电影',
    'tv_hot': '热播剧集',
    'show_hot': '热播综艺',
    'movie_filter': '电影筛选',
    'tv_filter': '电视筛选',
    'rank_list_movie': '电影榜单',
    'rank_list_tv': '电视剧榜单',
}

# 热门电影的排序片（值是网页接口的 sort）与地区片（值是标签）
GAIA_SORTS = [('热度', 'recommend'), ('最新', 'time'), ('评分', 'rank')]
GAIA_TAGS = [('全部', '热门'), ('华语', '华语'), ('欧美', '欧美'),
             ('韩国', '韩国'), ('日本', '日本')]

# 筛选类（frodo recommend）：类型/地区/平台/年份名单与顺序取自豆瓣
# 接口自带的官方分类表；年份一行是例外，按当天年份现算（见 YEARS）。
MOVIE_GENRES = ['喜剧', '爱情', '动作', '科幻', '动画', '悬疑', '犯罪',
                '惊悚', '冒险', '音乐', '历史', '奇幻', '恐怖', '战争',
                '传记', '歌舞', '武侠', '灾难', '西部', '纪录片', '短片']
MOVIE_AREAS = ['华语', '欧美', '韩国', '日本', '中国大陆', '美国',
               '中国香港', '中国台湾', '英国', '法国', '德国', '意大利',
               '西班牙', '印度', '泰国', '俄罗斯', '加拿大', '澳大利亚',
               '爱尔兰', '瑞典', '巴西', '丹麦']
TV_GENRES = ['喜剧', '爱情', '悬疑', '动画', '武侠', '古装', '家庭',
             '犯罪', '科幻', '恐怖', '历史', '战争', '动作', '冒险',
             '传记', '剧情', '奇幻', '惊悚', '灾难', '歌舞', '音乐']
SHOW_GENRES = ['真人秀', '脱口秀', '音乐', '歌舞']
TV_AREAS = ['华语', '欧美', '国外', '韩国', '日本', '中国大陆',
            '中国香港', '美国', '英国', '泰国', '中国台湾', '意大利',
            '法国', '德国', '西班牙', '俄罗斯', '瑞典', '巴西', '丹麦',
            '印度', '加拿大', '爱尔兰', '澳大利亚']
TV_PLATFORMS = ['腾讯视频', '爱奇艺', '优酷', '湖南卫视', 'Netflix',
                'HBO', 'BBC', 'NHK', 'CBS', 'NBC', 'tvN', '芒果TV',
                '东方卫视', '浙江卫视', '江苏卫视', '北京卫视',
                'Disney+', 'Apple TV+']
FILTER_TIDS = ('movie_filter', 'tv_filter')
# 年份按当天年份现算：到新的一年自动多出最新年份，不用改文件
_THIS_YEAR = datetime.date.today().year
YEARS = [(str(y), str(y)) for y in range(_THIS_YEAR, 2019, -1)]
YEARS += [('2010年代', '2010年代'), ('2000年代', '2000年代'),
          ('90年代', '90年代')]


def _chips(pairs):
    return [{'n': n, 'v': v} for n, v in pairs]


def _filters():
    f = {
        'hot_gaia': [
            {'key': 'sort', 'name': '排序', 'value': _chips(GAIA_SORTS)},
            {'key': 'tag', 'name': '地区', 'value': _chips(GAIA_TAGS)},
        ],
        'tv_hot': [
            {'key': 'tag', 'name': '类型',
             'value': _chips([('综合', '热门')] +
                             [(k, k) for k in TV_HOT_COLLECTIONS
                              if k != '热门'])},
        ],
        'show_hot': [
            {'key': 'tag', 'name': '类型',
             'value': _chips([(k, k) for k in SHOW_HOT_COLLECTIONS])},
        ],
        'rank_list_movie': [
            {'key': '榜单', 'name': '榜单', 'value': _chips(RANK_MOVIE)},
        ],
        'rank_list_tv': [
            {'key': '榜单', 'name': '榜单', 'value': _chips(RANK_TV)},
        ],
    }
    # 筛选的显示照自家排法：排序行在最前（热度/综合/评分，打开默认
    # 热度），每行打头都叫「全部」；名单内容用官方分类表的全套。
    rec_sorts = [('热度', 'U'), ('综合', 'T'), ('评分', 'S')]
    f['movie_filter'] = [
        {'key': 'sort', 'name': '排序', 'value': _chips(rec_sorts)},
        {'key': 'genre', 'name': '类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in MOVIE_GENRES])},
        {'key': 'region', 'name': '地区',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(r, r) for r in MOVIE_AREAS])},
        {'key': 'year', 'name': '年份',
         'value': [{'n': '全部', 'v': ''}] + _chips(YEARS)},
    ]
    f['tv_filter'] = [
        {'key': 'sort', 'name': '排序', 'value': _chips(rec_sorts)},
        {'key': 'form', 'name': '类型',
         'value': [{'n': '全部', 'v': ''},
                   {'n': '电视剧', 'v': '电视剧'},
                   {'n': '综艺', 'v': '综艺'}]},
        {'key': 'genre_tv', 'name': '剧集类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in TV_GENRES])},
        {'key': 'genre_show', 'name': '综艺类型',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(g, g) for g in SHOW_GENRES])},
        {'key': 'region', 'name': '地区',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(r, r) for r in TV_AREAS])},
        {'key': 'year', 'name': '年份',
         'value': [{'n': '全部', 'v': ''}] + _chips(YEARS)},
        {'key': 'platform', 'name': '平台',
         'value': [{'n': '全部', 'v': ''}] +
                  _chips([(p, p) for p in TV_PLATFORMS])},
    ]
    return f


# ================= 本地直播服务（随 init 后台启动，界面无变化） =================
_MG_PLAY_HOST = "play.miguvideo.com"
_MG_APP_VERSION = "2600034600"
from datetime import datetime as _mg_datetime
import random as _mg_random
import ssl as _mg_ssl
import threading as _mg_threading
from http.server import BaseHTTPRequestHandler as _MgBaseHandler, ThreadingHTTPServer as _MgServer

_MG_CHANNELS = {"热门": [{"name": "CCTV1综合", "pid": "608807420", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp"}, {"name": "CCTV13新闻", "pid": "608807423", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/208/864/202204010051_2202208864_H32_1080.webp"}, {"name": "CCTV5体育", "pid": "641886683", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/171/202204010048_1626679603804_H32_1080.webp"}, {"name": "CCTV5+体育赛事", "pid": "641886773", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/288/202204010048_1626679712843_H32_1080.webp"}, {"name": "CCTV6电影", "pid": "624878396", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/872/202204010054_1626679914432_H32_1080.webp"}, {"name": "CCTV8电视剧", "pid": "624878356", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/868/202204010049_1626677150014_H32_1080.webp"}, {"name": "CCTV4中文国际", "pid": "631780421", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/947/202204010054_1626679413842_H32_1080.webp"}, {"name": "CCTV10科教", "pid": "624878405", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/874/202204010054_1626677767922_H32_1080.webp"}, {"name": "CCTV12社会与法", "pid": "673168185", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/627/202204010053_1626678108629_H32_1080.webp"}, {"name": "东方卫视", "pid": "651632648", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/185/202508040856_5100043384_H32_1080.webp"}, {"name": "江苏卫视", "pid": "623899368", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/199/408/202104022140_5100156802_H32_1080.webp"}], "体育": [{"name": "CCTV5体育", "pid": "641886683", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/171/202204010048_1626679603804_H32_1080.webp"}, {"name": "CCTV5+体育赛事", "pid": "641886773", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/288/202204010048_1626679712843_H32_1080.webp"}, {"name": "赛事最经典", "pid": "646596895", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/592/947/202204010047_5101034296_H32_1080.webp"}, {"name": "体坛名栏汇", "pid": "629943305", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/315/687/202204010048_5101034219_H32_1080.webp"}, {"name": "四海钓鱼", "pid": "637444975", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/184/202508040856_5100132656_H32_1080.webp"}, {"name": "陕西体育休闲频道", "pid": "956909356", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/189/202512011438_1764571080735_H32_1080.webp"}, {"name": "24小时城市联赛轮播台", "pid": "915512915", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/136/202509241340_1758692392561_H32_1080.webp"}, {"name": "武术世界", "pid": "958475359", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/201/202509251348_1758698474363_H32_1080.webp"}, {"name": "快乐垂钓", "pid": "961930263", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/317/202512290851_1766567876635_H32_1080.webp"}], "央视": [{"name": "CCTV1综合", "pid": "608807420", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp"}, {"name": "CCTV2财经", "pid": "631780532", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/945/202205311432_1626678578843_H32_1080.webp"}, {"name": "CCTV3综艺", "pid": "624878271", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/864/202204010055_1626679244629_H32_1080.webp"}, {"name": "CCTV4中文国际", "pid": "631780421", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/947/202204010054_1626679413842_H32_1080.webp"}, {"name": "CCTV5体育", "pid": "641886683", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/171/202204010048_1626679603804_H32_1080.webp"}, {"name": "CCTV5+体育赛事", "pid": "641886773", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/516/288/202204010048_1626679712843_H32_1080.webp"}, {"name": "CCTV6电影", "pid": "624878396", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/872/202204010054_1626679914432_H32_1080.webp"}, {"name": "CCTV7国防军事", "pid": "673168121", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/622/202204010054_1626680119210_H32_1080.webp"}, {"name": "CCTV8电视剧", "pid": "624878356", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/868/202204010049_1626677150014_H32_1080.webp"}, {"name": "CCTV9纪录", "pid": "673168140", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/624/202603081600_1772956792519_H32_1080.webp"}, {"name": "CCTV10科教", "pid": "624878405", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/874/202204010054_1626677767922_H32_1080.webp"}, {"name": "CCTV11戏曲", "pid": "667987558", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/988/610/202204010054_1626677922732_H32_1080.webp"}, {"name": "CCTV12社会与法", "pid": "673168185", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/627/202204010053_1626678108629_H32_1080.webp"}, {"name": "CCTV13新闻", "pid": "608807423", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/208/864/202204010051_2202208864_H32_1080.webp"}, {"name": "CCTV14少儿", "pid": "624878440", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/875/202204010054_1626678147073_H32_1080.webp"}, {"name": "CCTV15音乐", "pid": "673168223", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/628/202204010054_1626678245130_H32_1080.webp"}, {"name": "CCTV17农业农村", "pid": "673168256", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/631/202204010052_1626678428060_H32_1080.webp"}, {"name": "CCTV4欧洲", "pid": "608807419", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/315/202204010055_1626831010992_H32_1080.webp"}, {"name": "CCTV4美洲", "pid": "608807416", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/344/202204010055_1626830746239_H32_1080.webp"}, {"name": "CGTN外语纪录", "pid": "609006487", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/356/202502251602_1740470541608_H32_1080.webp"}, {"name": "CGTN阿拉伯语", "pid": "609154345", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/303/202502251557_1740470230464_H32_1080.webp"}, {"name": "CGTN西班牙语", "pid": "609006450", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/337/202502251600_1740470437874_H32_1080.webp"}, {"name": "CGTN法语", "pid": "609006476", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/324/202502251559_1740470371334_H32_1080.webp"}, {"name": "CGTN俄语", "pid": "609006446", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/332/202502251558_1740470314603_H32_1080.webp"}, {"name": "老故事", "pid": "884121956", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/002/202405081702_1715158648861_H32_1080.webp"}, {"name": "发现之旅", "pid": "624878970", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/893/202405081702_1715158828498_H32_1080.webp"}, {"name": "CGTN", "pid": "609017205", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/196/407/202204010052_1642124778350_H32_1080.webp"}], "卫视": [{"name": "东方卫视", "pid": "651632648", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/185/202508040856_5100043384_H32_1080.webp"}, {"name": "江苏卫视", "pid": "623899368", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/199/408/202104022140_5100156802_H32_1080.webp"}, {"name": "广东卫视", "pid": "608831231", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/428/795/202107191524_2202428795_H32_1080.webp"}, {"name": "北京卫视", "pid": "630287636", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/306/202512091630_1765269008692_H32_1080.webp"}, {"name": "辽宁卫视", "pid": "630291707", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/198/202509221600_5101043014_H32_1080.webp"}, {"name": "河北卫视", "pid": "962042070", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/316/202512310003_1766556161260_H32_1080.webp"}, {"name": "江西卫视", "pid": "783847495", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/492/202303201551_1658134104486_H32_1080.webp"}, {"name": "河南卫视", "pid": "790187291", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/585/202304031400_1679994692427_H32_1080.webp"}, {"name": "陕西卫视", "pid": "738910838", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/020/475/202207191732_1658131370190_H32_1080.webp"}, {"name": "大湾区卫视", "pid": "608917627", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/322/852/202304081513_1677570739176_H32_1080.webp"}, {"name": "湖北卫视", "pid": "947472496", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/163/202501231715_1658138615859_H32_1080.webp"}, {"name": "吉林卫视", "pid": "947472500", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/164/202501231715_1658138733016_H32_1080.webp"}, {"name": "青海卫视", "pid": "947472506", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/166/202501231715_1658138545016_H32_1080.webp"}, {"name": "东南卫视", "pid": "849116810", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/182/202507151427_1744624877917_H32_1080.webp"}, {"name": "海南卫视", "pid": "947472502", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/165/202501231715_1658138869802_H32_1080.webp"}, {"name": "海峡卫视", "pid": "849119120", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/183/202507151427_1690875420570_H32_1080.webp"}, {"name": "中国农林卫视", "pid": "956904896", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/186/202508051621_1754370274934_H32_1080.webp"}, {"name": "兵团卫视", "pid": "956923145", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/192/202607201552_1784533969668_H32_1080.webp"}, {"name": "宁夏卫视", "pid": "738910535", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/262/202510241641_1658131953051_H32_1080.webp"}, {"name": "重庆卫视", "pid": "738910914", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/305/202512021827_1658131240998_H32_1080.webp"}, {"name": "三沙卫视", "pid": "961023778", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/307/202512081329_1764320715088_H32_1080.webp"}, {"name": "黑龙江卫视", "pid": "738906901", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/409/202607031044_1782985894869_H32_1080.webp"}], "地方": [{"name": "上视新闻综合", "pid": "651632657", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/325/202512311824_5100001716_H32_1080.webp"}, {"name": "上视东方影视", "pid": "617290047", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/002/274/202105271333_5100001715_2_H32_1080.webp"}, {"name": "上海第一财经", "pid": "608780988", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/008/312/202209271630_2201008312_H32_1080.webp"}, {"name": "南京新闻综合频道", "pid": "838109047", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/863/202307121521_1689144372702_H32_1080.webp"}, {"name": "南京教科频道", "pid": "838153729", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/865/202307121700_1689146730747_H32_1080.webp"}, {"name": "南京十八频道", "pid": "838151753", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/864/202307121658_1689146948769_H32_1080.webp"}, {"name": "体育休闲频道", "pid": "626064707", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/554/202104022139_5100186459_H32_1080.webp"}, {"name": "江苏城市频道", "pid": "626064714", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/508/202104022138_5100186409_H32_1080.webp"}, {"name": "江苏国际", "pid": "626064674", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/577/202104022139_5100186482_H32_1080.webp"}, {"name": "江苏教育", "pid": "628008321", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/287/493/202104022139_5101012819_H32_1080.webp"}, {"name": "江苏影视频道", "pid": "626064697", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/517/202104022138_5100186424_H32_1080.webp"}, {"name": "江苏综艺频道", "pid": "626065193", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/513/202104022039_5100186420_H32_1080.webp"}, {"name": "公共新闻频道", "pid": "626064693", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/520/202104022138_5100186429_H32_1080.webp"}, {"name": "盐城新闻综合", "pid": "639731825", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/360/202212301654_5102012617_H32_1080.webp"}, {"name": "淮安新闻综合", "pid": "639731826", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/363/202104022141_5102012618_H32_1080.webp"}, {"name": "泰州新闻综合", "pid": "639731818", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/354/202104071213_5102012615_H32_1080.webp"}, {"name": "连云港新闻综合", "pid": "639731715", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/369/202104022140_5102012621_H32_1080.webp"}, {"name": "宿迁新闻综合", "pid": "639731832", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/357/202104022141_5102012616_H32_1080.webp"}, {"name": "徐州新闻综合", "pid": "639731747", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/368/202104022141_5102012620_H32_1080.webp"}, {"name": "优漫卡通频道", "pid": "626064703", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/553/202104022139_5100186455_H32_1080.webp"}, {"name": "南通新闻综合", "pid": "955227985", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/178/202506121842_1749617000499_H32_1080.webp"}, {"name": "宜兴新闻综合", "pid": "955227996", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/179/202506121843_1749617094510_H32_1080.webp"}, {"name": "溧水新闻综合", "pid": "639737327", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/349/202506201638_1750408486645_H32_1080.webp"}, {"name": "陕西银龄频道", "pid": "956909362", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/191/202508051746_1754371397446_H32_1080.webp"}, {"name": "陕西都市青春频道", "pid": "956909358", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/190/202508051746_1754371284700_H32_1080.webp"}, {"name": "陕西体育休闲频道", "pid": "956909356", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/189/202512011438_1764571080735_H32_1080.webp"}, {"name": "陕西秦腔频道", "pid": "956909303", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/188/202508051741_1754370560985_H32_1080.webp"}, {"name": "陕西新闻资讯频道", "pid": "956909289", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/187/202512011439_1764571160925_H32_1080.webp"}, {"name": "财富天下", "pid": "956923159", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/193/202508061552_1754385779498_H32_1080.webp"}, {"name": "镇江新闻综合", "pid": "639731783", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/365/202104022141_5102012619_H32_1080.webp"}, {"name": "海南广播电视总台新闻频道", "pid": "962067517", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/326/202605111901_1778497030792_H32_1080.webp"}, {"name": "海南广播电视总台自贸频道", "pid": "962045226", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/324/202605111850_1778496560868_H32_1080.webp"}, {"name": "海南广播电视总台社会与法频道", "pid": "962045223", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/323/202605111613_1778233391251_H32_1080.webp"}, {"name": "海南广播电视总台文旅频道", "pid": "962067526", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/329/202605111613_1778233282865_H32_1080.webp"}, {"name": "海南广播电视总台少儿频道", "pid": "962067523", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/328/202605111614_1778232654695_H32_1080.webp"}, {"name": "广东珠江频道", "pid": "639731952", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/410/202607031111_1782985700437_H32_1080.webp"}, {"name": "吉林生活频道", "pid": "968553133", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/519/202610192014_1792143470836_H32_1080.webp"}, {"name": "吉林综艺文化频道", "pid": "968553163", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/520/202610192015_1792143556302_H32_1080.webp"}, {"name": "吉林乡村频道", "pid": "968553176", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/521/202610192015_1792143300342_H32_1080.webp"}, {"name": "吉林影视频道", "pid": "968553184", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/522/202610192016_1792143524269_H32_1080.webp"}, {"name": "吉林都市频道", "pid": "968553190", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/523/202610192016_1792143352629_H32_1080.webp"}], "影视": [{"name": "CCTV1综合", "pid": "608807420", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp"}, {"name": "CCTV6电影", "pid": "624878396", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/872/202204010054_1626679914432_H32_1080.webp"}, {"name": "CCTV8电视剧", "pid": "624878356", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/868/202204010049_1626677150014_H32_1080.webp"}, {"name": "东方卫视", "pid": "651632648", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/185/202508040856_5100043384_H32_1080.webp"}, {"name": "江苏卫视", "pid": "623899368", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/199/408/202104022140_5100156802_H32_1080.webp"}, {"name": "建党105周年巡礼", "pid": "713600957", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/019/527/202606181400_1781762407477_H32_1080.webp"}, {"name": "经典香港电影", "pid": "625703337", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/242/089/202508211805_1755769511908_H32_1080.webp"}, {"name": "新片放映厅", "pid": "619495952", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/035/175/202405061742_1714988159903_H32_1080.webp"}, {"name": "CHC影迷电影", "pid": "952383261", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/176/202504161629_1744788999453_H32_1080.webp"}, {"name": "CHC动作电影", "pid": "644368714", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/554/795/202308221159_1692676746119_H32_1080.webp"}, {"name": "CHC家庭影院", "pid": "644368373", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/554/911/202308221200_1692676843082_H32_1080.webp"}, {"name": "和美乡途轮播台", "pid": "713591450", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/019/525/202504151721_1744708812840_H32_1080.webp"}, {"name": "南方影视", "pid": "614961829", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2206/173/738/202304081513_2206173738_H32_1080.webp"}, {"name": "吉林影视频道", "pid": "968553184", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/522/202610192016_1792143524269_H32_1080.webp"}], "新闻": [{"name": "CCTV1综合", "pid": "608807420", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp"}, {"name": "CCTV2财经", "pid": "631780532", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/945/202205311432_1626678578843_H32_1080.webp"}, {"name": "CCTV4中文国际", "pid": "631780421", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/947/202204010054_1626679413842_H32_1080.webp"}, {"name": "CCTV13新闻", "pid": "608807423", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/208/864/202204010051_2202208864_H32_1080.webp"}, {"name": "经典香港电影", "pid": "625703337", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/242/089/202508211805_1755769511908_H32_1080.webp"}, {"name": "CGTN法语", "pid": "609006476", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/324/202502251559_1740470371334_H32_1080.webp"}, {"name": "CGTN俄语", "pid": "609006446", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/332/202502251558_1740470314603_H32_1080.webp"}, {"name": "CGTN阿拉伯语", "pid": "609154345", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/303/202502251557_1740470230464_H32_1080.webp"}, {"name": "CGTN西班牙语", "pid": "609006450", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/337/202502251600_1740470437874_H32_1080.webp"}, {"name": "公共新闻频道", "pid": "626064693", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/520/202104022138_5100186429_H32_1080.webp"}, {"name": "淮安新闻综合", "pid": "639731826", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/363/202104022141_5102012618_H32_1080.webp"}, {"name": "宿迁新闻综合", "pid": "639731832", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/357/202104022141_5102012616_H32_1080.webp"}, {"name": "徐州新闻综合", "pid": "639731747", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/368/202104022141_5102012620_H32_1080.webp"}, {"name": "盐城新闻综合", "pid": "639731825", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/360/202212301654_5102012617_H32_1080.webp"}, {"name": "南通新闻综合", "pid": "955227985", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/178/202506121842_1749617000499_H32_1080.webp"}, {"name": "宜兴新闻综合", "pid": "955227996", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/179/202506121843_1749617094510_H32_1080.webp"}, {"name": "溧水新闻综合", "pid": "639737327", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/349/202506201638_1750408486645_H32_1080.webp"}, {"name": "陕西新闻资讯频道", "pid": "956909289", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/187/202512011439_1764571160925_H32_1080.webp"}, {"name": "镇江新闻综合", "pid": "639731783", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/469/365/202104022141_5102012619_H32_1080.webp"}, {"name": "海南广播电视总台新闻频道", "pid": "962067517", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/326/202605111901_1778497030792_H32_1080.webp"}], "教育": [{"name": "CETV1", "pid": "923287154", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/150/202407181432_1721283631491_H32_1080.webp"}, {"name": "CETV2", "pid": "923287211", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/152/202407181432_1721283782530_H32_1080.webp"}, {"name": "CETV4", "pid": "923287339", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/022/154/202407181433_1721283870297_H32_1080.webp"}, {"name": "江苏教育", "pid": "628008321", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/287/493/202104022139_5101012819_H32_1080.webp"}, {"name": "山东教育", "pid": "609154353", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/199/202509241938_1758698577926_H32_1080.webp"}, {"name": "书画频道", "pid": "968663920", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/524/202610231631_1792472777535_H32_1080.webp"}], "熊猫": [{"name": "熊猫频道01高清", "pid": "609158151", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2202/634/723/202206081044_2202634723_H32_1080.webp"}, {"name": "熊猫频道1", "pid": "608933610", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/699/202209211759_2200200699_H32_1080.webp"}, {"name": "熊猫频道2", "pid": "608933640", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/717/202209211759_2200200717_H32_1080.webp"}, {"name": "熊猫频道3", "pid": "608934619", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/738/202209211759_2200200738_H32_1080.webp"}, {"name": "熊猫频道4", "pid": "608934721", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/771/202209211800_2200200771_H32_1080.webp"}, {"name": "熊猫频道5", "pid": "608935104", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/791/202209211800_2200200791_H32_1080.webp"}, {"name": "熊猫频道6", "pid": "608935797", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/200/817/202209211800_2200200817_H32_1080.webp"}, {"name": "熊猫频道7", "pid": "609169286", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/192/831/202209211800_2200192831_H32_1080.webp"}, {"name": "熊猫频道8", "pid": "609169287", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/192/881/202209211800_2200192881_H32_1080.webp"}, {"name": "熊猫频道9", "pid": "609169226", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/192/899/202209211800_2200192899_H32_1080.webp"}, {"name": "熊猫频道10", "pid": "609169285", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/192/937/202209211800_2200192937_H32_1080.webp"}], "综艺": [{"name": "CCTV3综艺", "pid": "624878271", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/864/202204010055_1626679244629_H32_1080.webp"}, {"name": "CCTV11戏曲", "pid": "667987558", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/988/610/202204010054_1626677922732_H32_1080.webp"}, {"name": "CCTV15音乐", "pid": "673168223", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/628/202204010054_1626678245130_H32_1080.webp"}, {"name": "最强综艺趴", "pid": "629942228", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/315/654/202204010047_5101034202_H32_1080.webp"}, {"name": "江苏综艺频道", "pid": "626065193", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/513/202104022039_5100186420_H32_1080.webp"}, {"name": "河北卫视", "pid": "962042070", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/316/202512310003_1766556161260_H32_1080.webp"}, {"name": "吉林综艺文化频道", "pid": "968553163", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/520/202610192015_1792143556302_H32_1080.webp"}], "少儿": [{"name": "CCTV14少儿", "pid": "624878440", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/875/202204010054_1626678147073_H32_1080.webp"}, {"name": "嘉佳卡通", "pid": "614952364", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2206/172/388/202304101530_2206172388_H32_1080.webp"}, {"name": "优漫卡通频道", "pid": "626064703", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/260/553/202104022139_5100186455_H32_1080.webp"}, {"name": "经典动画大集合", "pid": "629942219", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/315/652/202204010055_5101034205_H32_1080.webp"}, {"name": "江苏教育", "pid": "628008321", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/287/493/202104022139_5101012819_H32_1080.webp"}, {"name": "海南广播电视总台少儿频道", "pid": "962067523", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/328/202605111614_1778232654695_H32_1080.webp"}], "纪实": [{"name": "新动力量创一流", "pid": "713589837", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/019/523/202506060000_1749138941378_H32_1080.webp"}, {"name": "CCTV9纪录", "pid": "673168140", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/624/202603081600_1772956792519_H32_1080.webp"}, {"name": "CGTN外语纪录", "pid": "609006487", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2200/179/356/202502251602_1740470541608_H32_1080.webp"}, {"name": "CCTV10科教", "pid": "624878405", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/212/874/202204010054_1626677767922_H32_1080.webp"}, {"name": "南京教科频道", "pid": "838153729", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5910/021/865/202307121700_1689146730747_H32_1080.webp"}, {"name": "CCTV1综合", "pid": "608807420", "pic": "https://wapx.cmvideo.cn/publish/poms/image/2201/057/821/202204010054_1626677671392_H32_1080.webp"}, {"name": "CCTV2财经", "pid": "631780532", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/945/202205311432_1626678578843_H32_1080.webp"}, {"name": "CCTV4中文国际", "pid": "631780421", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5500/346/947/202204010054_1626679413842_H32_1080.webp"}, {"name": "CCTV7国防军事", "pid": "673168121", "pic": "https://wapx.cmvideo.cn/publish/poms/image/5501/083/622/202204010054_1626680119210_H32_1080.webp"}, {"name": "中华特产", "pid": "959986618", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/295/202511061701_1762241728018_H32_1080.webp"}, {"name": "环球旅游", "pid": "958475356", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/200/202509251348_1758698362959_H32_1080.webp"}, {"name": "梨园频道", "pid": "961930369", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/344/202604101045_1774936529944_H32_1080.webp"}, {"name": "海南广播电视总台社会与法频道", "pid": "962045223", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/323/202605111613_1778233391251_H32_1080.webp"}, {"name": "海南广播电视总台文旅频道", "pid": "962067526", "pic": "https://wapx.cmvideo.cn/publish/poms/v1/image/5910/022/329/202605111613_1778233282865_H32_1080.webp"}]}


def _mg_md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _mg_ddcalcu(pu_data, pid):
    keys = "cdabyzwxkl"
    datestr = _mg_datetime.now().strftime("%Y%m%d")
    out = []
    n = len(pu_data)
    for i in range((n + 1) // 2):
        out.append(pu_data[n - i - 1])
        out.append(pu_data[i])
        if i == 1:
            out.append("v")
        elif i == 2:
            out.append(keys[int(datestr[2])])
        elif i == 3:
            out.append(keys[int(pid[6])])
        elif i == 4:
            out.append("a")
    return "".join(out)


def _mg_resolve(pid):
    ts = str(int(time.time() * 1000))
    m = _mg_md5(ts + pid + _MG_APP_VERSION[:8])
    salt = "%06d25" % _mg_random.randint(0, 999999)
    sign = _mg_md5(m + "2cac4f2c6c3346a5b34e085725ef7e33migu" + salt[:4])
    url = ("https://" + _MG_PLAY_HOST + "/playurl/v1/play/playurl"
           "?sign=" + sign + "&rateType=3&contId=" + pid
           + "&timestamp=" + ts + "&salt=" + salt
           + "&flvEnable=true&super4k=true&h265N=true"
           + "&4kvivid=true&2Kvivid=true&vivid=2")
    headers = {
        "AppVersion": _MG_APP_VERSION,
        "TerminalId": "android",
        "X-UP-CLIENT-CHANNEL-ID": _MG_APP_VERSION + "-99000-201600010010028",
        "ClientId": _mg_md5(ts),
    }
    if pid not in ("641886683", "641886773"):
        headers["appCode"] = "miguvideo_default_android"
    ctx = _mg_ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = _mg_ssl.CERT_NONE
    req = urllib.request.Request(url, headers=headers)
    data = json.load(urllib.request.urlopen(req, timeout=6, context=ctx))
    raw = ((data.get("body") or {}).get("urlInfo") or {}).get("url")
    if not raw:
        return ""
    if "&puData=" in raw:
        raw = raw + "&ddCalcu=" + _mg_ddcalcu(raw.split("&puData=")[1], pid) + "&sv=10004&ct=android"
    return raw



_MG_PORT = 18977
_mg_server_started = False


def _mg_m3u_text(host):
    lines = ["#EXTM3U"]
    for cat, items in _MG_CHANNELS.items():
        for it in items:
            lines.append('#EXTINF:-1 tvg-logo="' + it["pic"] + '" group-title="' + cat + '",' + it["name"])
            lines.append("http://%s/play/%s" % (host, it["pid"]))
    return "\n".join(lines) + "\n"


class _MgHandler(_MgBaseHandler):
    timeout = 20

    def do_GET(self):
        try:
            if self.path.startswith("/migu.m3u"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                body = _mg_m3u_text(host).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-mpegURL")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Pragma", "no-cache")
                self.send_header("Expires", "0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path.startswith("/play/"):
                pid = self.path.split("/play/")[1].split("?")[0].strip()
                url = _mg_resolve(pid)
                if url:
                    # 咪咕已出画：后台利用播放空闲期准备咕噜备胎，
                    # 延迟 8 秒执行，不抢点台瞬间。
                    _merged_schedule_gulu_prep(pid)
                    self.send_response(302)
                    self.send_header("Location", url)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                else:
                    self.send_response(502)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.end_headers()
            elif self.path.startswith("/merged.m3u"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                body = _merged_m3u_text(host).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-mpegURL")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Pragma", "no-cache")
                self.send_header("Expires", "0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path.startswith("/gplay/"):
                key = urllib.parse.unquote(
                    self.path.split("/gplay/")[1].split("?")[0].strip())
                url = _merged_gulu_resolve_verified(key)
                if url:
                    self.send_response(302)
                    self.send_header("Location", url)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                else:
                    self.send_response(502)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.end_headers()
            elif self.path.startswith("/hflv/"):
                rid = self.path.split("/hflv/")[1].split("?")[0].strip()
                _hy_flv_proxy(self, rid)
            elif self.path.startswith("/hplay/"):
                rid = self.path.split("/hplay/")[1].split("?")[0].strip()
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                # AL FLV 现签成功走本地代理拼接续流，防播一半停；
                # 现签失败自动兜底跳中转线
                url = ("http://%s/hflv/%s" % (host, rid)
                       if _hy_resolve(rid, host) else _hy_fallback(rid))
                if url:
                    self.send_response(302)
                    self.send_header("Location", url)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                else:
                    self.send_response(502)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.end_headers()
            elif self.path.startswith("/hseg/"):
                parts = self.path.split("/hseg/")[1].split("?")[0].split("/", 1)
                data = _hy_seg_serve(parts[0].strip(), parts[1].strip()) \
                    if len(parts) == 2 else b""
                if data:
                    self.send_response(200)
                    self.send_header("Content-Type", "video/MP2T")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self.send_response(404)
                    self.end_headers()
            elif self.path.startswith("/hhls/"):
                rid = self.path.split("/hhls/")[1].split("?")[0].strip()
                rid = rid[:-5] if rid.endswith(".m3u8") else rid
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                body = _hy_hls_playlist(rid, host)
                if body:
                    data = body.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-mpegURL")
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    url = _hy_fallback(rid)
                    if url:
                        self.send_response(302)
                        self.send_header("Location", url)
                        self.send_header("Cache-Control",
                                         "no-cache, no-store, must-revalidate")
                        self.send_header("Pragma", "no-cache")
                        self.send_header("Expires", "0")
                        self.end_headers()
                    else:
                        self.send_response(502)
                        self.send_header("Cache-Control",
                                         "no-cache, no-store, must-revalidate")
                        self.end_headers()
            else:
                self.send_response(404)
                self.end_headers()
        except Exception:
            pass

    def log_message(self, *args):
        pass


def _mg_start_server():
    global _mg_server_started
    if _mg_server_started:
        return
    _mg_server_started = True
    # 先起本地服务让咪咕就绪、名单能首出，咕噜预热排在后面延迟启动，
    # 不在启动瞬间和咪咕抢 CPU/网络。
    try:
        srv = _MgServer(("0.0.0.0", _MG_PORT), _MgHandler)
        srv.daemon_threads = True
        t = _mg_threading.Thread(target=srv.serve_forever)
        t.daemon = True
        t.start()
    except Exception:
        pass
    _merged_prewarm()



# ================= 合并直播名单（咪咕 + 咕噜现签 + 爬虫备胎） =================
# /merged.m3u 出合并名单：咪咕源一、咕噜现签源二、锋彩直链源三、
# 爬虫线源四起；咪咕没有的台咕噜源一、锋彩源二、爬虫源三。
# 锋彩为备胎服务器：后台拉名单解密，只取直链给已有台补源，
# 浙江独有台补进浙江地方组；拉不到不影响现有名单。
# 加载顺序：咪咕先就绪，咕噜目录延迟 10 秒后台刷新；咪咕播放
# 空闲期后台预热咕噜会话并预签当前台备胎（缓存 45 秒），
# 点到咕噜线才现签那一个台，绝不批量预签。
# 点台时咪咕线现算、咕噜线现走协议取址（地址时效约 60 秒），302 跳官方；
# 爬虫线直达原地址。爬虫名单每小时刷新，拉不到用上次缓存。
# 明星轮播：爬虫中转线地址里带虎牙房间号，点台现调虎牙接口取流名，
# 钉 AL 节点 https FLV 原画作源一，中转线降源二备胎；现签失败
# （取址空/超时/重试仍失败）自动 302 跳中转线兜底，用户无感。
import secrets as _gl_secrets
import zlib as _gl_zlib
import gzip as _gl_gzip

_GL_API_URL = "http://103.45.132.22:19987/app/bn/v2"
_GL_HOST = "http://103.45.132.22:19987"
_GL_UA = "Dart/3.10 (dart:io)"
_GL_APP_VERSION = "2.3.0"
# 服务器按声明版本鉴权，旧版会被停用（2.1.3、2.2.5 先后中招）。
# boot 响应 config 里带当前最新版，boot 后自动采纳跟随；
# 采纳的版本若被拒，按 config 候选队列逐个退回重试。
_GL_BUILD_NUMBER = "20109"
_GL_APP_SIGNATURE = "32E0AB4FF93A29CE0E6F0BFB01F2F1B788E76262731F3F30F509CB822428ED58"
_GL_DEVICE_BUILD = "pangu-build-component-system-513739-s9vkd-rlxnj-p3rhm"
_GL_GUARD_MARKERS = ("__v99_", "glgl.tv", "111.170.58.215", "shu.jpg")
_GL_FALLBACK_PARSERS = {
    28: {"name": "咕噜咕噜", "url": "http://111.170.58.215:5499/api.php?id=",
         "mode": "json", "result_key": "url", "server": False},
}



def _gl_varint(value):
    if value < 0:
        raise ValueError("negative protobuf varint")
    output = bytearray()
    while value >= 0x80:
        output.append((value & 0x7F) | 0x80)
        value >>= 7
    output.append(value)
    return bytes(output)


def _gl_field_bytes(number, value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return _gl_varint((number << 3) | 2) + _gl_varint(len(value)) + value


def _gl_field_varint(number, value):
    return _gl_varint(number << 3) + _gl_varint(value)


def _gl_read_varint(data, position):
    value = 0
    shift = 0
    while position < len(data) and shift < 70:
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, position
        shift += 7
    raise ValueError("invalid protobuf varint")


def _gl_parse_fields(data):
    fields = []
    position = 0
    while position < len(data):
        key, position = _gl_read_varint(data, position)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise ValueError("invalid protobuf field zero")
        if wire == 0:
            value, position = _gl_read_varint(data, position)
        elif wire == 1:
            value = data[position:position + 8]
            position += 8
        elif wire == 2:
            size, position = _gl_read_varint(data, position)
            value = data[position:position + size]
            position += size
        elif wire == 5:
            value = data[position:position + 4]
            position += 4
        else:
            raise ValueError("unsupported protobuf wire type %d" % wire)
        if position > len(data):
            raise ValueError("truncated protobuf field")
        fields.append((number, wire, value))
    return fields


def _gl_field_values(data, number, wire=None):
    return [v for n, w, v in _gl_parse_fields(data)
            if n == number and (wire is None or w == wire)]


def _gl_field_value(data, number, default=None, wire=None):
    values = _gl_field_values(data, number, wire)
    return values[-1] if values else default


def _gl_text(value, default=""):
    if not isinstance(value, bytes):
        return value
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return default


def _gl_packed_varints(data):
    values = []
    position = 0
    while position < len(data):
        value, position = _gl_read_varint(data, position)
        values.append(value)
    return values


def _gl_raw_deflate(data):
    compressor = _gl_zlib.compressobj(level=9, method=_gl_zlib.DEFLATED, wbits=-15,
                                  memLevel=8, strategy=_gl_zlib.Z_RLE)
    return compressor.compress(data) + compressor.flush()


# ============ 纯标准库密码学 ============

def _gl_xtime(a):
    b = a << 1
    if b & 0x100:
        b ^= 0x11B
    return b & 0xFF


def _gl_gf256_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return result


def _gl_build_aes_tables():
    exp = [0] * 256
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x = _gl_gf256_mul(x, 0x03)
    sbox = [0] * 256
    inv_sbox = [0] * 256
    for i in range(256):
        inv = 0 if i == 0 else exp[(255 - log[i]) % 255]
        t = inv
        s = inv
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            t ^= s
        sbox[i] = t ^ 0x63
        inv_sbox[sbox[i]] = i
    return bytes(sbox), bytes(inv_sbox)


_GL_SBOX, _GL_INV_SBOX = _gl_build_aes_tables()


def _gl_expand_key(key):
    rcon = 1
    words = [list(key[i:i + 4]) for i in range(0, 32, 4)]
    while len(words) < 60:
        temp = words[-1][:]
        if len(words) % 8 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_GL_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _gl_xtime(rcon)
        elif len(words) % 8 == 4:
            temp = [_GL_SBOX[b] for b in temp]
        words.append([words[-8][i] ^ temp[i] for i in range(4)])
    return [sum((words[i:i + 4]), []) for i in range(0, 60, 4)]


def _gl_shift_rows(state, encrypt=True):
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            out[r + 4 * c] = state[r + 4 * ((c + (r if encrypt else -r)) % 4)]
    return out


def _gl_mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        t = a ^ b ^ d ^ e
        out[0 + 4 * c] = a ^ t ^ _gl_xtime(a ^ b)
        out[1 + 4 * c] = b ^ t ^ _gl_xtime(b ^ d)
        out[2 + 4 * c] = d ^ t ^ _gl_xtime(d ^ e)
        out[3 + 4 * c] = e ^ t ^ _gl_xtime(e ^ a)
    return out


def _gl_mul9(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ x


def _gl_mul11(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(x) ^ x


def _gl_mul13(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(_gl_xtime(x)) ^ x


def _gl_mul14(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(_gl_xtime(x)) ^ _gl_xtime(x)


def _gl_inv_mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        out[0 + 4 * c] = _gl_mul14(a) ^ _gl_mul11(b) ^ _gl_mul13(d) ^ _gl_mul9(e)
        out[1 + 4 * c] = _gl_mul9(a) ^ _gl_mul14(b) ^ _gl_mul11(d) ^ _gl_mul13(e)
        out[2 + 4 * c] = _gl_mul13(a) ^ _gl_mul9(b) ^ _gl_mul14(d) ^ _gl_mul11(e)
        out[3 + 4 * c] = _gl_mul11(a) ^ _gl_mul13(b) ^ _gl_mul9(d) ^ _gl_mul14(e)
    return out


def _gl_aes_encrypt_block(block, round_keys):
    state = [s ^ k for s, k in zip(block, round_keys[0])]
    for r in range(1, 14):
        state = [_GL_SBOX[b] for b in state]
        state = _gl_shift_rows(state, True)
        state = _gl_mix_columns(state)
        state = [s ^ k for s, k in zip(state, round_keys[r])]
    state = [_GL_SBOX[b] for b in state]
    state = _gl_shift_rows(state, True)
    return bytes([s ^ k for s, k in zip(state, round_keys[14])])


def _gl_aes_decrypt_block(block, round_keys):
    state = [s ^ k for s, k in zip(block, round_keys[14])]
    for r in range(13, 0, -1):
        state = _gl_shift_rows(state, False)
        state = [_GL_INV_SBOX[b] for b in state]
        state = [s ^ k for s, k in zip(state, round_keys[r])]
        state = _gl_inv_mix_columns(state)
    state = _gl_shift_rows(state, False)
    state = [_GL_INV_SBOX[b] for b in state]
    return bytes([s ^ k for s, k in zip(state, round_keys[0])])


def _gl_pkcs7_pad(data):
    size = 16 - (len(data) % 16)
    return data + bytes([size] * size)


def _gl_pkcs7_unpad(data):
    if not data:
        raise ValueError("empty plaintext")
    size = data[-1]
    if size < 1 or size > 16 or data[-size:] != bytes([size] * size):
        raise ValueError("invalid PKCS7 padding")
    return data[:-size]


def _gl_aes256_cbc_encrypt(key, iv, data):
    round_keys = _gl_expand_key(key)
    previous = iv
    out = bytearray()
    data = _gl_pkcs7_pad(data)
    for i in range(0, len(data), 16):
        block = bytes(b ^ p for b, p in zip(data[i:i + 16], previous))
        enc = _gl_aes_encrypt_block(block, round_keys)
        out += enc
        previous = enc
    return bytes(out)


def _gl_aes256_cbc_decrypt(key, iv, data):
    round_keys = _gl_expand_key(key)
    previous = iv
    out = bytearray()
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        dec = _gl_aes_decrypt_block(block, round_keys)
        out += bytes(b ^ p for b, p in zip(dec, previous))
        previous = block
    return _gl_pkcs7_unpad(bytes(out))


_GL_GCM_REDUCTION = 0xE1000000000000000000000000000000


def _gl_ghash_mul(x, y):
    z = 0
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= y
        if y & 1:
            y = (y >> 1) ^ _GL_GCM_REDUCTION
        else:
            y >>= 1
    return z


def _gl_ghash(h, aad, ciphertext):
    y = 0
    for i in range(0, len(aad), 16):
        block = int.from_bytes(aad[i:i + 16].ljust(16, b"\x00"), "big")
        y = _gl_ghash_mul(y ^ block, h)
    for i in range(0, len(ciphertext), 16):
        block = int.from_bytes(ciphertext[i:i + 16].ljust(16, b"\x00"), "big")
        y = _gl_ghash_mul(y ^ block, h)
    lengths = (len(aad) * 8).to_bytes(8, "big") + (len(ciphertext) * 8).to_bytes(8, "big")
    return _gl_ghash_mul(y ^ int.from_bytes(lengths, "big"), h)


def _gl_aes256_gcm_encrypt(key, nonce, data, aad=b""):
    round_keys = _gl_expand_key(key)
    h = int.from_bytes(_gl_aes_encrypt_block(b"\x00" * 16, round_keys), "big")
    j0 = nonce + b"\x00\x00\x00\x01"
    counter = int.from_bytes(j0, "big")
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        keystream = _gl_aes_encrypt_block(counter.to_bytes(16, "big"), round_keys)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, keystream))
    ciphertext = bytes(out)
    s = _gl_ghash(h, aad, ciphertext)
    tag_block = _gl_aes_encrypt_block(j0, round_keys)
    tag = (s ^ int.from_bytes(tag_block, "big")).to_bytes(16, "big")[:16]
    return ciphertext, tag


def _gl_aes256_gcm_decrypt(key, nonce, data, tag, aad=b""):
    round_keys = _gl_expand_key(key)
    h = int.from_bytes(_gl_aes_encrypt_block(b"\x00" * 16, round_keys), "big")
    j0 = nonce + b"\x00\x00\x00\x01"
    s = _gl_ghash(h, aad, data)
    tag_block = _gl_aes_encrypt_block(j0, round_keys)
    expected = (s ^ int.from_bytes(tag_block, "big")).to_bytes(16, "big")[:16]
    if not hmac.compare_digest(expected, tag):
        raise ValueError("GCM tag mismatch")
    counter = int.from_bytes(j0, "big")
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        keystream = _gl_aes_encrypt_block(counter.to_bytes(16, "big"), round_keys)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, keystream))
    return bytes(out)


# P-256 (secp256r1) 椭圆曲线

_gl_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_gl_P256_A = _gl_P256_P - 3
_gl_P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_gl_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_gl_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _gl_modinv(a, m):
    if m == 1:
        return 0
    t, newt = 0, 1
    r, newr = m, a % m
    while newr:
        q = r // newr
        t, newt = newt, t - q * newt
        r, newr = newr, r - q * newr
    if r != 1:
        raise ValueError("no modular inverse")
    return t % m


def _gl_p256_double(point):
    if point is None:
        return None
    x, y = point
    if y == 0:
        return None
    lam = (3 * x * x + _gl_P256_A) * _gl_modinv(2 * y, _gl_P256_P) % _gl_P256_P
    x3 = (lam * lam - 2 * x) % _gl_P256_P
    y3 = (lam * (x - x3) - y) % _gl_P256_P
    return (x3, y3)


def _gl_p256_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % _gl_P256_P == 0:
            return None
        return _gl_p256_double(p1)
    lam = (y2 - y1) * _gl_modinv(x2 - x1, _gl_P256_P) % _gl_P256_P
    x3 = (lam * lam - x1 - x2) % _gl_P256_P
    y3 = (lam * (x1 - x3) - y1) % _gl_P256_P
    return (x3, y3)


def _gl_p256_mul(k, point):
    result = None
    addend = point
    while k:
        if k & 1:
            result = _gl_p256_add(result, addend)
        addend = _gl_p256_double(addend)
        k >>= 1
    return result


def _gl_p256_ecdh_x(private_d, server_point):
    shared = _gl_p256_mul(private_d, server_point)
    if shared is None:
        raise ValueError("ECDH point at infinity")
    return shared[0].to_bytes(32, "big")


def _gl_sec1_export_public(point):
    return b"\x04" + point[0].to_bytes(32, "big") + point[1].to_bytes(32, "big")


def _gl_sec1_import_public(data):
    raw = bytes(data or b"")
    if len(raw) == 65 and raw[0] == 4:
        x = int.from_bytes(raw[1:33], "big")
        y = int.from_bytes(raw[33:65], "big")
        return (x, y)
    if len(raw) == 33 and raw[0] in (2, 3):
        x = int.from_bytes(raw[1:], "big")
        y2 = (pow(x, 3, _gl_P256_P) - 3 * x + _gl_P256_B) % _gl_P256_P
        y = pow(y2, (_gl_P256_P + 1) // 4, _gl_P256_P)
        if (y * y) % _gl_P256_P != y2:
            raise ValueError("point not on curve")
        if (y & 1) != (raw[0] & 1):
            y = _gl_P256_P - y
        return (x, y)
    raise ValueError("invalid P-256 SEC1 public key")


def _gl_derive_key(session_id, shared_x):
    prk = hmac.new(session_id.encode("ascii"), shared_x, hashlib.sha256).digest()
    return hmac.new(prk, b"v2-session\x01", hashlib.sha256).digest()


# ============ HTTP（纯 urllib） ============

def _gl_http_post(url, body, headers, timeout=30):
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        raise RuntimeError("HTTP %s: %s" % (error.code, error.read(200)))
    except urllib.error.URLError as error:
        raise RuntimeError("request failed: %s" % (error.reason,))
    content = response.read()
    encoding = response.headers.get("Content-Encoding", "")
    if "gzip" in encoding.lower() or content[:2] == b"\x1f\x8b":
        try:
            content = _gl_gzip.decompress(content)
        except Exception:
            pass
    return content


def _gl_http_get(url, headers, timeout=30):
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return error.code, error.read(200)
    except urllib.error.URLError as error:
        raise RuntimeError("request failed: %s" % (error.reason,))
    content = response.read()
    encoding = response.headers.get("Content-Encoding", "")
    if "gzip" in encoding.lower() or content[:2] == b"\x1f\x8b":
        try:
            content = _gl_gzip.decompress(content)
        except Exception:
            pass
    return response.status, content


# ============ 协议客户端 ============

class _GlProtocol:
    def __init__(self, timeout=60):
        self.timeout = timeout
        self.session_id = ""
        self.session_key = b""
        self.device_id = _gl_secrets.token_hex(8)
        self.request_id = 0
        self.players = {}
        self.parsers = {}
        self.last_detail_error = ""
        self.app_version = _GL_APP_VERSION
        self._version_queue = []
        self._version_adopted = False
        self.lock = _mg_threading.RLock()

    def _post(self, body, header_name, header_value, extra_headers=None):
        headers = {
            "User-Agent": _GL_UA, header_name: header_value,
            "Content-Type": "application/x-protobuf", "Accept-Encoding": "gzip",
            "Content-Length": str(len(body)), "Host": "103.45.132.22:19987",
        }
        if extra_headers:
            headers.update(extra_headers)
        return _gl_http_post(_GL_API_URL, body, headers, self.timeout)

    def handshake(self):
        private_d = int.from_bytes(_gl_secrets.token_bytes(32), "big") % (_gl_P256_N - 1) + 1
        public_point = _gl_p256_mul(private_d, _gl_P256_G)
        public_key = _gl_sec1_export_public(public_point)
        capabilities = _gl_field_varint(1, 1) + _gl_field_varint(2, 0) + _gl_field_varint(3, 1)
        request = (_gl_field_bytes(1, public_key) + _gl_field_bytes(2, b"1.0.0")
                   + _gl_field_bytes(3, capabilities))
        handshake_key = _gl_secrets.token_hex(16)
        iv = _gl_secrets.token_bytes(16)
        encrypted = base64.b64encode(
            iv + _gl_aes256_cbc_encrypt(handshake_key.encode("ascii"), iv,
                                     _gl_zlib.compress(request, 4)))
        content = self._post(encrypted, "x-handshake-key", handshake_key)
        raw = base64.b64decode(content)
        response_cipher_key = handshake_key.encode("ascii")
        plain = _gl_zlib.decompress(
            _gl_aes256_cbc_decrypt(response_cipher_key, raw[:16], raw[16:]))
        session_id = _gl_field_value(plain, 1, wire=2)
        server_public = _gl_field_value(plain, 2, wire=2)
        if not session_id or not server_public:
            raise RuntimeError("invalid handshake response")
        self.session_id = session_id.decode("ascii")
        server_point = _gl_sec1_import_public(server_public)
        shared_x = _gl_p256_ecdh_x(private_d, server_point)
        self.session_key = _gl_derive_key(self.session_id, shared_x)
        self.request_id = 0

    def _encrypt(self, data):
        nonce = _gl_secrets.token_bytes(12)
        ciphertext, tag = _gl_aes256_gcm_encrypt(self.session_key, nonce, _gl_raw_deflate(data))
        return nonce + ciphertext + tag

    def _decrypt(self, data):
        if len(data) < 28:
            raise ValueError("invalid GCM payload")
        nonce = data[:12]
        ciphertext = data[12:-16]
        tag = data[-16:]
        compressed = _gl_aes256_gcm_decrypt(self.session_key, nonce, ciphertext, tag)
        return _gl_zlib.decompress(compressed, -15)

    def request(self, method, payload=b"", scope=3, extra_headers=None):
        try:
            return self._request_once(method, payload, scope, extra_headers)
        except RuntimeError as error:
            message = str(error)
            if ("版本已停用" not in message and "未登记" not in message) \
                    or not self._version_queue:
                raise
            self.app_version = self._version_queue.pop(0)
            self._version_adopted = True
            self.reset_session()
            self.handshake()
            self.boot()
            return self._request_once(method, payload, scope, extra_headers)

    def _request_once(self, method, payload=b"", scope=3, extra_headers=None):
        with self.lock:
            if not self.session_id:
                self.handshake()
            self.request_id += 1
            request_id = self.request_id
            core = (_gl_field_varint(1, request_id) + _gl_field_varint(2, scope)
                    + _gl_field_varint(3, method) + _gl_field_bytes(4, self.device_id)
                    + _gl_field_bytes(5, b"") + _gl_field_bytes(6, payload)
                    + _gl_field_varint(7, int(time.time() * 1000)))
            body = _gl_field_varint(1, request_id) + _gl_field_bytes(2, self._encrypt(core))
            content = self._post(body, "x-session-id", self.session_id,
                                 extra_headers=extra_headers)
            encrypted = _gl_field_value(content, 2, wire=2)
            if encrypted is None:
                error = _gl_text(_gl_field_value(content, 3, b"", wire=2))
                raise RuntimeError(error or "server rejected request")
            plain = self._decrypt(encrypted)
            status = _gl_text(_gl_field_value(plain, 3, b"", wire=2))
            if status and status not in ("ok", "success"):
                raise RuntimeError(status)
            return plain

    def boot(self):
        now_us = int(time.time() * 1_000_000)
        app = (_gl_field_bytes(1, "咕噜咕噜") + _gl_field_bytes(2, self.app_version)
               + _gl_field_bytes(3, b"com.hehefankuai.app") + _gl_field_bytes(4, _GL_APP_SIGNATURE)
               + _gl_field_bytes(5, _GL_BUILD_NUMBER) + _gl_field_varint(6, now_us)
               + _gl_field_varint(7, now_us))
        device = (_gl_field_bytes(1, self.device_id) + _gl_field_varint(2, 1)
                  + _gl_field_bytes(3, b"15") + _gl_field_bytes(4, b"Redmi K50 Ultra")
                  + _gl_field_bytes(5, b"Redmi/diting/diting:15/AQ3A.240912.001/OS2.0.215.0.VOACNXM:user/release-keys")
                  + _gl_field_bytes(6, b"Redmi") + _gl_field_bytes(7, b"qcom")
                  + _gl_field_varint(8, 0) + _gl_field_bytes(9, b"unknown")
                  + _gl_field_bytes(10, _GL_DEVICE_BUILD) + _gl_field_varint(11, 0)
                  + _gl_field_varint(12, 35))
        payload = (_gl_field_bytes(1, b"v2") + _gl_field_bytes(2, b"android")
                   + _gl_field_bytes(3, b"gulu") + _gl_field_bytes(4, app)
                   + _gl_field_bytes(5, device))
        response = self.request(0, payload, scope=1)
        config = _gl_field_value(response, 4, b"", wire=2)
        players = {}
        for item in _gl_field_values(config, 4, wire=2):
            code = _gl_text(_gl_field_value(item, 3, b"", wire=2))
            if not code:
                continue
            parser_ids = []
            for packed in _gl_field_values(item, 8, wire=2):
                parser_ids.extend(_gl_packed_varints(packed))
            players[code] = {"id": _gl_field_value(item, 1, 0, wire=0),
                             "name": _gl_text(_gl_field_value(item, 4, b"", wire=2)),
                             "parser_ids": parser_ids}
        parsers = {}
        for item in _gl_field_values(config, 7, wire=2):
            parser_id = _gl_field_value(item, 1, 0, wire=0)
            if parser_id:
                parsers[parser_id] = {
                    "name": _gl_text(_gl_field_value(item, 2, b"", wire=2)),
                    "url": _gl_text(_gl_field_value(item, 3, b"", wire=2)),
                    "mode": _gl_text(_gl_field_value(item, 4, b"", wire=2)),
                    "result_key": _gl_text(_gl_field_value(item, 10, b"url", wire=2)),
                    "server": bool(_gl_field_value(item, 20, 0, wire=0))}
        self.players = players
        self.parsers = parsers
        self._adopt_latest_version(config)

    @staticmethod
    def _version_key(version):
        try:
            return tuple(int(x) for x in str(version).split("."))
        except ValueError:
            return (0,)

    def _adopt_latest_version(self, config):
        """boot 响应 config 的子消息里带版本信息（field3=版本串，field4=版本码），
        取最大者；比当前声明新则采纳并同会话 re-boot 一次，免得下次停用又无数据。"""
        if self._version_adopted:
            return
        candidates = []
        for _n, _w, sub in _gl_parse_fields(config):
            if _w != 2:
                continue
            try:
                ver = _gl_text(_gl_field_value(sub, 3, b"", wire=2))
                code = _gl_field_value(sub, 4, None, wire=0)
            except Exception:
                continue
            if code is not None and re.fullmatch(r"\d+\.\d+\.\d+", ver or ""):
                candidates.append(ver)
        if not candidates:
            return
        queue = sorted(set(candidates), key=self._version_key, reverse=True)
        if self.app_version not in queue:
            queue.append(self.app_version)
        latest = queue[0]
        self._version_queue = [v for v in queue if v != latest]
        if self._version_key(latest) > self._version_key(self.app_version):
            self.app_version = latest
            self._version_adopted = True
            self.boot()

    def search(self, keyword, page=1, limit=21, category_id="", genre="", area="",
               sort="vod_hits_month", year="", lang=""):
        sort = str(sort or "vod_hits_month")
        filters = _gl_field_bytes(18, sort.encode("utf-8")) + _gl_field_varint(19, 1)
        category_id = str(category_id or "").strip()
        if category_id:
            filters += _gl_field_bytes(3, category_id) + _gl_field_bytes(4, category_id)
        genre = str(genre or "").strip()
        if genre:
            filters += _gl_field_bytes(8, genre)
        area = str(area or "").strip()
        if area:
            filters += _gl_field_bytes(6, area)
        year = str(year or "").strip()
        if year:
            filters += _gl_field_bytes(12, year.encode("utf-8"))
        lang = str(lang or "").strip()
        if lang:
            filters += _gl_field_bytes(7, lang.encode("utf-8"))
        payload = (_gl_field_bytes(1, keyword) + _gl_field_varint(2, int(page))
                   + _gl_field_varint(3, int(limit)) + _gl_field_bytes(5, filters))
        response = self.request(61, payload)
        data = _gl_field_value(response, 4, b"", wire=2)
        videos = []
        for message in _gl_field_values(data, 1, wire=2):
            videos.append({
                "vod_id": str(_gl_field_value(message, 1, 0, wire=0)),
                "vod_name": _gl_text(_gl_field_value(message, 3, b"", wire=2)),
                "vod_pic": _gl_text(_gl_field_value(message, 6, b"", wire=2)),
                "vod_remarks": _gl_text(_gl_field_value(message, 11, b"", wire=2)),
            })
        page_info = _gl_field_value(data, 2, b"", wire=2)
        return {"videos": videos,
                "page": _gl_field_value(page_info, 1, int(page), wire=0),
                "pagecount": _gl_field_value(page_info, 3, 1, wire=0),
                "limit": _gl_field_value(page_info, 2, int(limit), wire=0),
                "total": _gl_field_value(page_info, 4, len(videos), wire=0)}

    def detail(self, vod_id):
        self.last_detail_error = ""
        payload = (_gl_field_varint(1, int(vod_id)) + _gl_field_bytes(3, self.app_version)
                   + _gl_field_bytes(4, b"1") + _gl_field_varint(5, 1))
        response = self.request(62, payload,
                                extra_headers={"x-player-page-protection": "1"})
        data = _gl_field_value(response, 4, b"", wire=2)
        name = _gl_text(_gl_field_value(data, 5, b"", wire=2))
        guard_text = " ".join(
            [_gl_text(_gl_field_value(data, field, b"", wire=2)) for field in (5, 13, 21)]
            + [_gl_text(_gl_field_value(source, 1, b"", wire=2))
               for source in _gl_field_values(data, 75, wire=2)]).lower()
        if any(marker in guard_text for marker in _GL_GUARD_MARKERS):
            self.last_detail_error = "server_version_guard"
            return None
        if not name or name.startswith("最新版本下载地址") or _gl_field_value(data, 1, 0, wire=0) == 0:
            self.last_detail_error = "invalid_detail"
            return None
        sources = []
        for source in _gl_field_values(data, 75, wire=2):
            code = _gl_text(_gl_field_value(source, 1, b"", wire=2))
            if not code or code.startswith("__v99_"):
                continue
            config = self.players.get(code, {})
            episodes = []
            for episode in _gl_field_values(source, 2, wire=2):
                episode_id = _gl_text(_gl_field_value(episode, 3, b"", wire=2))
                if not episode_id:
                    continue
                episodes.append({
                    "index": _gl_field_value(episode, 1, len(episodes) + 1, wire=0),
                    "id": episode_id,
                    "name": _gl_text(_gl_field_value(episode, 4, b"", wire=2)) or "第%d集" % (len(episodes) + 1)})
            if episodes:
                sources.append({"code": code,
                                "name": config.get("name", code),
                                "parser_id": (config.get("parser_ids") or [0])[0],
                                "episodes": episodes})
        return {"id": str(_gl_field_value(data, 1, vod_id, wire=0)),
                "actor": ",".join(t for t in (_gl_text(v) for v in _gl_field_values(data, 17, wire=2)) if t),
                "director": _gl_text(_gl_field_value(data, 18, b"", wire=2)),
                "name": name, "pic": _gl_text(_gl_field_value(data, 13, b"", wire=2)),
                "remarks": _gl_text(_gl_field_value(data, 22, b"", wire=2)),
                "content": _gl_text(_gl_field_value(data, 21, b"", wire=2)),
                "area": _gl_text(_gl_field_value(data, 28, b"", wire=2)),
                "year": _gl_text(_gl_field_value(data, 30, b"", wire=2)),
                "sources": sources}

    def play(self, parser_id, play_id):
        payload = _gl_field_varint(1, int(parser_id)) + _gl_field_bytes(2, play_id)
        response = self.request(69, payload)
        data = _gl_field_value(response, 4, b"", wire=2)
        return _gl_text(_gl_field_value(data, 2, b"", wire=2))

    def reset_session(self):
        self.session_id = ""
        self.session_key = b""
        self.request_id = 0



_GL_CRAWLER_URLS = ("https://manyingtv.github.io/zijia-iptv/result.m3u",
                    "https://raw.githubusercontent.com/manyingtv/zijia-iptv/main/result.m3u")
_GL_CRAWLER_TTL = 3600
_GL_GULU_TTL = 21600
_FC_TTL = 21600
_merged_lock = _mg_threading.Lock()
_gl_proto_lock = _mg_threading.Lock()
_gl_play_sem = _mg_threading.BoundedSemaphore(2)
_merged_refresh_lock = _mg_threading.Lock()
_merged_state = {"crawler": [], "crawler_at": 0,
                 "gulu": [], "gulu_at": 0, "proto": None,
                 "fengcai": [], "fengcai_at": 0}
_merged_refreshing = [False]

# 内置完整快照（2026-12-12）：冷启动首拉即出完整合并名单，
# 不让壳缓存只有咪咕的残缺名单；后台刷新到新数据后自动替换。
_MERGED_SNAPSHOT_B85 = (
    "c-ri}d2<v;voHKro_J2!_mBH%)K$H6f^bM^0nCg5Nr;&fHx#|i(z9qZJ)>D}+z2oRBb(J`kqj6cgYgCk1V#u;e3$#GN77&K`w`x%"
    "?h%OTt$JpJ&+)xBXhZeOtgNi8%&e-c|M|~UC0F_9zJL73|NLh`%4_JWe;zn6aRO|<{?oj2{-6K)$3Kfw$<RvE85R8-q|gtvqW#T3"
    "8*-nbl;^-d|JT3%@qTl-_59xE>&ryVp|d%SsBg`$5;dot&6$mrN6i~wn77up7ta!bFisG5W9^%*&z=!AXI+~Acf0-8i(4D3Uy-2{"
    "oiN<ywHM~vQ=;~qvpJ7tu<*=0N6ZB81Q8GqTMy5f^ACv-1Sf*Hx%#WQcAcoX=xh$C&4*W;*B8mOk#Ye5&GVO=x5x$)xac#0oA=i@"
    "{`_`h<x+E*tRKKduL0e>v9x{jH5q`5W&_4tx@vy@h77<(s{y-xcX{L06*2%9y#}25;6d}do92aA=2<e80xpUPc=O!tjg@cF$L5`@"
    "WH9ZjIXV$D@88&Z@@VVv5|MVL%7toO&pBbX7v40#n&0^I2?8U6k#cg~3A6R!&F1AtoAZmLFg3aE0)sS+6d>u+eB;gMq|G&#=0pvh"
    "1G@d=rH$3A$VQmA$?SHrt}8{=3AFk9?;9(pLI9~AK+RL9nl~SY07~mlpyrFk=F_|8#ov$t3<PQDRpb5U=7pOZtG^RAmmSTUuWpzZ"
    "ZxS|7R|<~yPw#Ghb(yfeZnQVwSh?N2@rtmynsjvj=~IM2*xXPZ&0oDCZ=O=!`u^YzY2Ry(=FgTxh+ZqW4c!Iup_3iGzcP=lEFt^3"
    "_U7AnzHYvFN!WZg?cg4_CFWkrIJ&>JzGgl?O$d;4G{<f4lPYe(F?icwTr^kD5jIz5UG$#3_o|cm`wyG1*3Ap6qzF|P4(6NB7D=a$"
    "W8#_%^BZeOe}C9M^=+{7=-F}`^*<MyfBr_;yq<4wZd)DXuaUUVx}n$I%m!g|Lv=Ji`@+0+kJRLr-R3>{ywx1@cKh|!?e!3AMmpzQ"
    "G+zI)wN7ew>kbZ()!VvBI(KRf_vZM|lSjlL4d)n=8(+gYe;2QZXr7jw76AK|#OAY*b2dM__4T58`93K^KII94K9Y;Fkk8lMjPddh"
    "r26C(#igINZ~ja=l==4No7Wb$K08CY3_DB_3V1eekecF}V=iEylGqg2ovZN6r{?WtQblSwE%`6a=MM;*mz@*&@w|!FL9*sj+Qk7P"
    "p9LxBxZk>EzPv-)cg0}`p1&|(en(2Z;o*QF3Ecmd*bR}KUYzBBZ-4z1eI)R|XLYyco3Af7UtHR}cDMQbH35jO8)-Kfv?OglylSpJ"
    "C5r|0Y~8gp&84e|m5o2IZr^-H0FyUrHCGt2OhN;>wyq%!SstOG8=7l#vfNrjPq~hW`CzTN@XglqM+6AzdddxA<JDJqXvq>w4IPa~"
    "&Mmk?x<MFR=?*9J>h`N8QYWk4?j_mHG5?RhBWT`E-F)-g#;Yslcb{#4{Y_x=Y)(<zy`=No*S^|#_4VfZTCiD87VB=Z+di{qu6#x!"
    "JJmI?CC@9S5rXa-8=w8%Jo}V{g;dJ5J((Wk_U`n5eoB%}L+$IX>Sqrl$wbKJTsyFJ;g9WmSGP|GD}gh&u`>uH31&0`Z91@h{SAsy"
    "NE4byyBTUVzxIYGp=vaeZq3aH%gs{+X=$U-W<w7QPn-b3?KJ1^25Jb28bW77hNvOa9t(bnR#IEegu5~Z@&X%a4;Vs|gD`Z%4PyJz"
    "H8k-zZ~sXEk#AQT8^X@<5$+KgX|=BCuAEr*hfw_yjL|*=Y?zJJYt4nbgxftvx>_sO-ST9F-BFY7ow41M=FLCMrEdwiFr2H=*8DT`"
    "(NE_0pAiJzwX&;r5C+}p_Mp4DveG<%+0Fq6yXm#|v^6pT&1bKXw{6~D3T&Qil%2zf){$1WlFU6b3^iFd+=5oyStJNrb=@`QC8S^T"
    "puTIH35kRNC)serY2Nq(DKw$Wi)?e*4P^WE=gnu!1kKaw_PFU+^U~dLCJW6fr_tJ8SZ*%QhXkt6x&Yzj;&n(MrQrl>E`DX+y%Z8i"
    "S6qN@UqkU#NFc+VBWu4q97irdTW_v}?^@lZYv!BR;k#CAI9IIa&8O=jVRA_qey&_^-a8!@DCYuX>2;`ZvRrqDlP#G0>&V`sd2XKn"
    "g8;_R9W&j6Av8GUdfl=7?Mzc_DhL3oWp{v$wIxCywp^Fnz1UVK?p`8^B+7Nga2F=w%7sRw?(D=v^U8%#+M$-+bOXcK@d%+yqLx#s"
    "qWa(5a5m50$4(ZRj;ZCm+AbD5g=+U|>&53=kDmmGdDTYE4W#8}-TAt?@F18MV^(Pc`R0%9_0I`KQqQ#y&*sCQw$5H7Y(6{daPd%("
    "{P+)~oSXB%1aCy?scJj**XEZ$+kt8@^Q!8a$POg|WKtb6uwg<;!l=z=-C=A;*Umo?gQ3N_<`@|(GmH;fUARGLg>Zhj?w(+_CXR_*"
    "@ly{7U{a~N?h0e2wFtYFG7QbVQ}%fyVwkM%1rtJhQifB1Y?!Slr_J*#&D$5vFMl9_Y3RwSYZl$gRgg}^f>RAQ-rTV^=T4aqZW6-C"
    "M%}q;yu65DY*R}JQ#BfC2REyDr!5prJ?DhkUOcxo|D=_Qx*QyS<Z`Of?k%4^V`Z7caH2ao*<8Jc-0e^cQQ9@of8Kod&>p4W-YB5#"
    "+I;l_S##LdeDkNvThD(WWIvg5N&&Tgs~sfD?f_^$`?b0BoK%2r01Mx2-~2h;aOPcx^Yt6FV1|OpDK2WhvS41gNv@x>vO_<c3+I{("
    "mk3>?Y~B&vFFtNQe+o#57qwDbzHEE-b@Th1=A9qNdyq$lr@afCuOHwkMvP%pGP(m~>&>s`>bX!OqRzT#s0Cy1kdwpIoqD<)B8Tow"
    "p<B)E%_M^6dH3dIS%!4JJ@&AhcbCAoIUvg)rwfj4tl#f#on0q%?9%0S$F6n0i*WnExqDzW-+1){$>~+Zyy8loaPz^r_h5_e-p}T("
    "M+D7t?GyUO7f5L4<2&Xm!O~lmvu({E{nWhuWMk#V=Jg8%E4M@M7oVGJzig~LLSb8Qrc!A?T4MWDgy*^IYOPIlTTg#LDoet7tzBW!"
    "aG8&OB6SKK?(+7Tt6{Su4VNs9`R6HfDO@rm>yi^`KEH*NYhhq=E(tpG)$;Zaf1m|B6cV!UE>Mr>!*V3Kr3_!)H-8K#pS0{EpBqbf"
    "c87tf)toS!pZ~P6b~_Y|TWYTP=5bir6kTMq^?0SZ5H8hGb4y+R`6R5Pnsaqj=kdX$<#19q@-AY=3u#FC6x_7=`Z?rog=5Dh*}U=Q"
    "hp^n#+_<^=vw8W)a0VmmG9i9>z5UDY=IYIGNO{#|;9p#7u3ibJ&2`tgwRr>iVb75R6;4WeweAjPesexNSi0`T8PV;tn%<~;cZ@J2"
    "g1b~V++jkbnQLyRmUc;oxJyVTKAj55Q?=f{NoIrDDJb*w19SBy0ZiGIBQ(pJr=JjJMQVDj)}9q<$tO(4sOC5hWuMazwG*x9oIBAr"
    "j4fDV7$fZtW2+u9Ox=SU+q)%(sVN?vvQ*Db6B2_p>Q!f4erG-Ou43J7BQRuCuDC?ycGq_ELN2GO3*4<+$dl>-&M3OUZLP1h*=f=Q"
    "MBNQ;b8)S0V~{lar?|mwpZXT5LI-f=v=?{p`=7+QNmuT64)ELiVuV=u7=PIlD%6BTP|g{-i!0nuJ8mZjtW}c@PsmWl3xTQL+}W2p"
    "|DQ9jLnY7=W})uPp>MBUL4VNtWiDOoV0dR|)0*o5qX6MqCsQ|_^3azyXP6YuRh#kl-`VH*-1M_Y9e}De$=$%%muf6PQqzJQKzA5C"
    "FwagC!_4N~VLI7}Qt?KV8(65N(@+f$3E7JkF^n^-w<G8;nm5l9!&E&agr*akNW?IOtOraO7YE5kbKZiz^e)>+kbTt)&K&g1&&`Y9"
    "l0!6H(%9eqXs&)90;1u7K*HF%@_-ydtvfT(XYQhw<Pi0;vm<L4%{yO`LsXMah~*_@Bgi4jl5^MU=hN1)Lt-w{PA+af*gX4?9HQhl"
    "BF~%8J`1t^<{S}o{iXTxyAXrw<YMdem&n5j!G+?K#p|C#aUr{Karts{d5s(*?S!yrD&eLAo~G_o-L_wZM`HCtHRlM?S{8#SP}B=f"
    "b8G_;-cmsT9ySZDQyVLf2mo>p|H!_^8frn%4M*^7-@vzyHxYv<?$`Lqb_;aFv0Gp_4;2(TPHD72to@QuZiMbQ`ENsQJ-=r@xnSP^"
    "Wn+b)j7YLva|7wXh0vY%scwG1eJxxPvg(q9v|$J@gj8#e`yf_xd*%`z*s9i4qv6^a!iiU{8LpimJOf>IoPplF75WIN+X2$%%g1PS"
    "3zx%}Twu^58FI&E*7aQMcN?o$n=4O3?v|w7_Bh^by*b@=g4tZZ61HPCw_ODk`z<{0I-QHn?5S_VCEwi+P(HqmBA;-&<2DUfA2yf5"
    "!Q>3rPHn9I-a!Ob&|Tv%8_v2xN(`iD-C@j&r_Hm!5yJq%v9z7Pf(%V4Gp?wPt57zIZ7V{cKv$G7;TuMw-B3cUaTtYhMG13;7o)JQ"
    "C}DywjKaC0Y<)A2od@f-CIL!GsU;mS=EY0R+w+^NZwL<}D(QO7k(Ai}>}r^>sXW(~CHW0+tC1t5Y7T@iu5QlX3KN66Aei5W2sQL_"
    "JHqDUQ(-su+zjUSncv<{KjIy8x81m(LY;{!>h1k8*B*t6S&9vZOz(WXxwsaJjak{j$M$Ep%;#r9K;+!`SPv0W&pI^JynLbg;xy@^"
    "oO2Auqn|d`pM;5~+ZkxC{1QrzRfia{Mx6-}Kh{)-g1>%&75wSl=CfC!^fO<_itYx6tLePFLkuG;jw2Kn4Du{DRv!_=)XVNL&3oT8"
    "*Zw4iX_TEe(%zVN?u0v~BD-B|!!Y(4LSmRk-2>*U2j<eX&09B!kxE+1;qaV0i>oTEymP_`Tnn|<KIk?K3Sdy!P3jEljfT_1eTjAF"
    ")tlzidD2Tc^;Fsc^Tj+qOnhyj`TQ2KGnmS`!<gr;n~zTuE}}Uj?>MrFx`PinefFCCd~!<48O}3T7zP=ftuwcYVX6+8&D--<diYiI"
    "N7Ccgc|&!`X8ZJKNGe<3{N7ysHC$j*D7v5IG0&bQ)f~m6xwZR57z7uTtmEiJtA>{4PTD)y1Ob-gM(>lm+uxoIVU8P0-7Upx-Z*8R"
    "Uqlmu+*Xvb4VS|$J5Zs_4uW#po#t2bTUWvzk<YoEw6|bv0XJ`+ZLX{kz*N(@y7SV2RjeqC<DP2Z%Xh9YVWNms!?{^&!-NWHQVk>R"
    "4ioAWMylaFh0)?B)QzTwb2qjno5z2kSc34>b*iD)Q&lg1@G)L;A*;@P*K1aFted2nom#<Rx^^H4kAWkI_H*E^I+tjj`ufq^nI1|H"
    "bA=S%>T*#=H|S7G)q*Y?X(H?nlBqisTy6)Vm~rb(xExh3=UiTF7(!Ey0gSXeA4Hd&F@U2Mf(3x@k>3A>^d2dKaoi;R>9YBHmGoki"
    "?pUp@=7f$}(oyuwZf@I>=7lHthyj_-BPhkSBg9uflDgySN2@br7C))C-(T1fB~g+(sq604$uuIVSIchA33sNFjst_ZdC1&tveBM-"
    "`*S(`Rf2Ym<@xZ*ao{XdyKss4;C5T<txM-NuPu=#K+3@B>AhMebrg&3*V5J(&1b(5r}BZbJn?$Cl1v2^IBrff*B%k~-jS|AK>%7s"
    "3Eh8}+8U3@Z&@}Ru>%k()-D{jxpsB)(v!_AXV7#s&#u@%+**5#7M4I<jFO(!RUho;i_<u5_w01@_W97*Io+tc6^16QSvKp;Xy86t"
    "SGr&0oan7{L@7X3O{;p^4Ql(R#pcQr!V+vK+D^6C(`tTsvw41@#TSy;{1?Huff~A6FFKDx&wtUpw%%O$-n<mN$y_TY>uqN7z`+A}"
    "bl$uqeX%61)E(u)FvyobZ>-%W2T>btAdmkrSMd@2?ZtZ}AbPp|AqMm73!Ceg(1N*r>YA-`L?<%xwQ^1_J1iA>VXA_oES3F&O!M|B"
    "dz1-ETQ%CJ6k6!aJGaa$7n|Q-ZaxiGk#aeoOFK>|<BDrvf3yAcPok1-?bVJ>nSZX@hbgxHcphwW@P*m-<KK_oMpXnyW7_>d$e2r)"
    "n>YU;v>%X3=j8UX=--<Uz94;2VpebWo6bDi`hoOei&Cw<xw(F-xp0k8rK`1eeYWLBNZm*~sNY)KSbey$wv6Ux@N%Q*?WKxZ2K?pb"
    "1A@wf^@5|==^1?I^ULeor%sb(wH<Ys&tii>*7t_q-go;U5yIJ**4rl^xm9)8)Xmj<Tl3FIDI2=WS>ms6Y~Q(OK6!;c24_&Sc{T62"
    "gVy}xC-d^v&E?nT`QU;OjZ(6fbGjP0)^I89rE9_MQ{`D_^NW`@=U*ZH3vQk+x6eAuIUx)+(zA|G<J^~<7g}5G0B>Th5G;;)kec;|"
    "fdl~1yE#qJoc3<c5Hx4Jo3jMXS?}f?L37T#IZx1>_iio_G#9*^iv-O@AN8R~G>7`<|N0;3r%Fkx=Cl%inD0OS`TyPhX4Sm^_`Reg"
    "e&MLks$h%%rpx8xzW)AnHCI+5<++HW79tHjqNFp3lNmXa(;~`DzW?Zvi4*-o>%V>onSL5V0BH_F*q<q=S}l^NE5bh!2O+2efsOzu"
    "Mj*>ZIBuW72vmPMXY>PdNVpr)K$yjxRF7n(0{WB7%-P)IFZux|3Xo<5QQ)8;av(H%H)5hin!HbR&jyEKI;RRC6=A3djfRKe_R%ct"
    "FKAUulGX=2PPFwU2{;pWm_)=qi-w5`joyvG7$$@^w^Idxi$I!>0G^7lU?0yTY>pBHie~^9fW`K%2O)->C7h3J2+055vnfMyU66Gh"
    "3<d}S$MbY}Fd+g&Bpbj+;672LK!4dtq8`{PO92K<+xFy>tXAJ&u4Rhlxd0+u8x1ti0LS9##)$g__B{fCqBtjkkMSJB|GuC4SgMrM"
    "8FfDuK$P#9WdS1j;P514!_$Bh00bei0>sAmL~KIu#1>*{6G+4c8G#pQmJ5po8B1=E1rY(Z3yz{F!B232RB&P_v(G@97I|8vL`Y=z"
    "#on!xAxw=(uFXu4d~DAyjDQ%16<JXPB9XsE^-Myv5W>xCCySiK2%s6{NU%ujTns1$sA(dH4D`-%1tG@VK^6cS%^mayMj&+Q5ugCu"
    "lNsco>~HV@=!wAtFsxp(XpIyY5%5If?3rH;sStj(gRIZg71$s!I<$xw8uF}&Xp->SvmgLb4<RC&G(-#GW&$R(sCe{0Cn9$%G<;Vs"
    "C*V8nmGAn@1TO?^SP^j)FF+(BhKN_TciI#p7;upFo^TKbdF7zpV=mX~h<g~B%c$B+WOmkK9MC+)(7Zs=wizsE^2plqA`e&=S;vo2"
    "i~V-Pj}5h)EY0Ni&oOBE0hEZ?pdmJv<>X8$zaRgUqv((2O1WOt_S4|wgGa`X!lTG`&tc<Qz#pdvjvY%K8f5CF)MSlG7{?FC40Uci"
    "I$)g44UHa%ri=XSWMYn~u>y1Om{b@U9vzsZ20zU;I8iZ1^=u+34^l^m2bHK&5NCubZSKg4a(-^ENT-BoK|gV{uRL;Se5NrtBQgiM"
    "QkfPr)oQ+`9hf{heRKfw+OQzU24)OpCVDJW9~(_@<7Fv+Ak801Ncj`7#NddiP9N6}Rc1zLe&~d7pvWE{&kQN_5vihQKdo0{ER>|W"
    "NJ&OqJ|NHJPF9&(J~3XKJy@fP-0_2Rhat=!&X!_uiWTAUs$7&3jmb%nKa{J+hr}c0L1S7OO6P&D6lNs4F*7?lAP<aBP90H?jixGT"
    "xh|hL6m1NR<c-+Ku}Wej87+dN#~XSh&L27ns85f^52cOKoK!g(8!46#j~<p9@%Z7m6#bMMmlL2qIhLGYrc%d_jY}1_e01#7Bk7rh"
    "G(62V>Y4JSKn)ZRObs5-gLFF1lt#zL^3zpe91S-(Iw!J6j_T}jI?foWiKKq)_(5ednmsO7%EJfpHA5Ip#q~LM<WN+bpoG}q)TlZ("
    "@@YYr4l8PPvQay!O`gogP8>W^J))<M94?{oaazlaW;FIwppFgXxMR$;aDY1*&z?L`8;o=E_#mK1#Kd4?Y^pw6I9eS9qkKB9!C9u5"
    "O7+zw#uyV$PEa4KrM#t6R9KboeA)^j0uKjS&qW}Nx#YuIILJd*<V6U=!*}OWP@VS5PgI2d^RQc*6i^W!Mg%6pG5Z8cumPdi3q*$R"
    "4WhqWDpFm$rNb`i*qV|SP$Z-j?3F}BIwSBX#tsR?Q4tiI2oZp#%k%xEa<L!cyeCUXL=?GD!aferTv$|qVjdwPV!?3x01BzYYeKI)"
    "8y5MV?`73LN#@J@%LYUYg=E3ATZGCpIuUC_)C#Fw#z^;JT`1QgN~&D2I)hQ`^`cs@E9HhfomN9aV;e&;NX=(TDGSU(4v(>$KRGMq"
    "GVfTl)LSdy@24pO=y#8fh9RKNC_SX$CSpBDF5<5GK!D#|zP|P3QM-;9MX4~8v*6zY$2~YQKBtY14oZVn1`JDlC7V4lFsXie3__%w"
    "@W}XtR;zHefy&51;Y1=fcw`tPV#AXCuZr3cOSsF)l2lNnjN#1`azMr^BZ=~-M-=XW_UZ6Q{G|SlsT17MF>10bmUu8ZOJ~{C%z=R&"
    "ruuE;Xp}n@Sm(>1AP`UFjW?gW$fZ;<jEq$97E5hlFdfSjGxDeGr^hRk*|~!W{+(DF8uEk7>d49HK|=;7W{lL#L?>c#GS}TcC%IVg"
    "9U!Mz9Hyvqs6CtwVI=HiuDcW?ODy5-1tJMc9YaYaNzN$V0-j}gdAKxnBvTkH)MkuXJ!2%^2{<`1FfKL}F<+ddggRX)iW3Jr5wJUN"
    "s$`_;h*T(NvJoR|o7b{tl&7slLMqAA<xE2>kP@=r-rT;s+^Rl9>KNe!D7}wkXb^<`?)+33Y=E$#=#6b3uIdaMV!nO6P5XO%Yv#(C"
    "kk~ZloATj%`?m#i>6&@}H+%p(EIfdib<QU_X}_*u-bSpSb9ntAg4{PW*CG)4{UU{eLafjn*`~L7_Jz6lGrkV?<*9I7BVtJ2K1|!M"
    "F~57lHiUD|FvvLvOh?#W0%6H~S^FkS^THSA#hW3u1O-V*yLlh3FJIlfw1l6kzj@X_>akOdB2RS$=AE?kN3_1T?_X{{TQ|Qs9a4{Z"
    "7ORBMG;ukL-4=y#Fv7wJhvQelc{YWkhz_SX&z}3lmn@_O8gfB<)J*gDht22DTw-p<Vi^e3K8{0xZ#j+>)5TB9Gg+;$e|(T1EycO4"
    "Q1}={#EMd$V`ds3H|j(uQa0Bw^^$O&nDD1<H0Lr!5UFJfS*<)%NYyHZNU~DEBL&+s1CS%z_;XO`(9eJ(&36(CTbt;g_ADHyA+fJx"
    "-oJtGTsxw!jz<=G3Dvru3m)3`x4C;FeMp6ue*3dS-HHIeOhnNAw%3ZfrfL+`V5;qJ1$9dmKPMDSwf$|RUJNxuGvSB2{o%`QyN_SS"
    "B<Q}^^{j5mw{CEe4Ey`HWO^_F0*4&C&;!u^<ZRaikaN+$AIyuty+7Ap-N4r}t)I4cKW9iN)K%xok=aZk70IWtC{Vu(g=vdC`ds6f"
    "eswBWJvuR5kJXv#5q+Q%9Zvvh>X@iZ<tm9f(B+fSyqsr~>S(T<I9Z&N^ONG(frOqIWpmnySWFCov^*lt$OmIddGt6`4<rD>%pRS{"
    "WyXf$Oe{aiCMKdV-iTMD`Di{dLBX+!VJfB%P=^a~5z)gKhbD6B#8g(DIB_7+I69$JWAJz;KB1s?hxJ(ga6US5jEUwa>xt2LV{B>?"
    "#-^fld}<`qe=s&Ro){gU=v-6~pHrkQUrrR<4y90_eYFh(@0;TXOxPU1lk^MgB>*?lC<yPXRdW%g(HeY<sFIcn1uaJ*#T2Ncxmq=-"
    "Z{7rKXeBpOQ7!xyw9%i#fwolWA3s?{+Lx}-{XC?Kof8V^2?8hSh+R|Hb-Hw(;d0#~3`1M6wg&hJgmiy-u3tB*29w2>p(C_lZKeaY"
    "*{Z1j$`xKN_LVearczS0J~f$($eMwrR_F(e&`<Z<rwTeo?_wBuqG2#E*aba%N}B=Q(sqp}X$lHFw`&J23}WEnLA2Bb>Vf&{4K7gD"
    "TWPuHO~TM-g$T=8kt~XY_Av~{IRjb9x&*Rei1?dr8gy;8Up_T&FZWosETJ*-rX8?ab=__J(#rZ;Z@Ue6!pZMVn@FVqkxF?J2~a7f"
    "YuVbbkMvfy?peJsv`J*k@I<n`b<2Etr`L0aCF`I!?cih0{^kOZjI9rO0ZEpn&;k<S-<@=EKYH#o1@_Cxy%j0wnl_CT2K_~Tk-)nx"
    "UbNV)K>djO&Qpr*+VrDf;X<!v&J&t`Z`y87h{*5^4;hi`2r*zWp}RJC_kU?Vf6!~?C0tCrX}eEILJ!q0nbYGwiI6x*!3FwyE6=WJ"
    "6WCX_Yjfa79?|6^hymadP$eZvDI3@%3ElEwEuii*$yyv6GwBQ(0z1g+H&7@?fxaY)i2G<F5&PhG;U9o*X$M#dv0E$As-)Rlt)@Am"
    "Zu`*ouo4_;bkzHq$`Pv3>eb%63^da%?I4!{bnP<u5J%`(fyIaro-~OLZ!cc=8gHXq(xiOED3n^MF{36ceMVU-^=Y|6<x?SO!SRO1"
    "Ndz85ST+LiiD$Om3FG##TSO6=ND?))im&$8>~Umf&xf{G&PPN);C*Jk{p56yXFi$3?n4^^MQ~q`s<6nKF^uDmCDU~X<V`(r?sMG|"
    "fA{2WkMovf_THa-aL$(t&h?!;yY=;=dHKF81uQGjH=B(V@^-q{2Ie`DV<80u06B_=U6JS_^r6VK*O&bJw$4R|D6#w8*J<;9ulFA)"
    "!u*Uk?ZBP`*tMO%^L6vZ%U&mL$N~!=+TIZ_OK}|`66Lxe$*P4*gx=_N90<sAT|Tsfm8JU)O;YL(hopPjt%oRjY@f({TOZo~At>s2"
    "*ZD;s;=w}>dXTx^gK&l+&0Kp&{=Qzl5WJ{*W0P14n#@u>Tkd^2ks-|5U_03JSg>o_fesO*0>^Ii+QQanXL`L_lZ6dFv;(VZ(c(1p"
    "tg01;Qh*S5)$j6|0B2vAx9;^g_7VyA+r4R98AY`AQ}|q#%R16^I?;!Apjh8h_kn-?$JY8QpL76>=(&RJsq4AA+;6Bv`)eMs#vb8z"
    "7deT9iO2covqf_Ek3+_RMqm2do#h|grG$Git44Hu9iIk*XdUoFs*<i%jqr&0T3|$1jdZ4%v2RjMmE&c)BcRS}BLc#d<hk2k;W?ge"
    "BGP&g!8I`{is~0xPNW#YZ(qq5&+Q_<&^?=O6$1pqZJVpxua?Y<KWv|Bzb{iv&lEH%=YI|}4%3aJ<B4oy$~qGXq>}?;bYcJ=(TAxc"
    "dXzb$PlCgR<2fZyiLvoSIX)FDCWa_DHk8PXjmGk0qfusTbdrw26Z+WHa5dJ*HllipP3V)2*ied!=0`G#sVJ4uWBTF32yUBK@*_YU"
    "O(zpmY&xE=<&I8?mBaa1R?eSbPQqOF=+uaDk{+CqA)AZV6FH?p)etTnok-Q9`Z2`M3G1xr*i@8>O(=9UA4m8KjEx?G@rhhMj(Cpi"
    "$8)jK5q)e(sYM&Zd4xg7rw(TldLkPe9R|^<V{E)}JU2EJ%O|FWskn~#hQo~*jIujtQ4i<Ytg3^eOh?PH3<Hkn19?@a>WA|qjiVC-"
    "`I9h~R<g0V#OS0L9r)M3`VYrHoroSiO1IZR4Kr#TpC6_P&JTxSBsjCyb#e>SJ^S+A6FWT-1J8yRgAXI_bDr>&gAZ=7tGMIk{9CKV"
    "tX@hh5xuVJYNR|<+y_Mf`YUP?_dWuUJ5QlNiQ5P8e?BZN%x|nM_g3{-k?ug|-i)}Wr~!j-ba6~ai2i$hEZ=P)x$);h^UvRUJfV4^"
    "1F3#<9{t(;>^JkvpL@5B&xJ@N*so4{E_9)<B-9#>di#}x%ip)oY@hwvd~oyK8E*Tnuy=2V5TE3xUC*R<NM>#q701c+9f}m)kJgD|"
    "xAZz4ROAf>YL^!~+h0G$AJ43rE1!juG7KeUFEYjlq*FJFkz76pL>@#GrCLEB`WyQ6EE-82{Y|MA<RrV_-S;BbyuP^g*)!+G?BH%O"
    "R<{aTb+75*YYp9!A)`V%M$M(GNd4_MD??G?LaBlm8RI_>9kQ{(x5ts)aJz=;iw_{7j&(^OSWrF$I$lvlLG0A#nYY%q7te<3DHTd3"
    "Iw25d26^HWtyX{{U#(o-U4N|>!ima@0NKJTyz9y*(tdoJ?PDol{BT4Ajl<h#3yI~&hqFFz1Uh#lSlH>La%BV;yBCq4$l?^KTdD4l"
    "drqDM`e3cO@XglqN4;=T8+y8)a(JmvT9j@tHE+DKDBEw_y?u_e2lA&F(d~e*7j68G>*eozMw{b8(C(=Ni~WZXwBJ3;*bCaMYt>N~"
    "+AF`fJigm@z6Bp|sWwV7Cb{c~3ltcR2BI~?_}0z}*6nGm_K;#2ngzT__a!BcQ-Mm;8m%&rQzTkd6j@{hhGj)o<@=~UMpkG}(F9se"
    "N(!a$ysD}!1(HdP7I|4wI_-eByHeE(jr2@KHM$j0=heYsaD3xn$6S~<&p!8Ir#y#EQADqo@?~6UMxgo&`Ao4duc;Yn#~i=ENHYvF"
    "knRyec>0}+10q98rm?SX1Pn++$@kfNFSyT<bR}iq!KRaJQsPyPQFw*nBwA27SrsIeW|87?C~o3d00qd?JO^Zkr-7ugG!I2h;#4Im"
    "(he1eJkN>(1Z<zELZAQ^0JJtRvL*>C6a}QxNb7;bLk+38ib8lG3Q1N_(XUXN2xJLrbdr_<lEk|bT%Gi|<GL}B53hoM*8%uADd+YF"
    "b^G08^&}kz8Yi<XBa4#EGc2G*R!}Gnn>CJOR0#V;Ns%O;qZyhK8Ie(BC`tmW$tVb+Iga9;9fl%u)o7|ulprmLvLGiJjS*E=pj1Xu"
    "@#A2SR%ytg4r>xGNUXw394{!0b&Q=Aph|N{1{5V~o%OYIUE?~{wZD_lu_yoUB${RyLo<JV>a3&a*>w)k3d1KUNk)umk|YW;>Ju-h"
    "lqz$oruI`5i)Vx)qUDvL5v!2ZGzoWx<5?L>?h}k+#Xd?x5=u%yp;R<?c{D$v#Nn_gsn9${qhG-5JY;2F1xZbkIRGgRGAykCG|3dC"
    "416~|?p*7{&Mn;EZ2$r+9Dd*a;-&Del%6T1D^j2*<qzM*ATy||;Rm_Jj(2jfV|G|h=#(AX(z#Yk>Owkfcy_jaxYv<eJzF92s{P@+"
    "3HEum=e_NQ9W-@2VCVc@^Xb#@!pEXFkXIipeqRFJ*jt9_z}{}GtTmUO?~Q{?cfiitqWSP!S4IfRI@K$6X$Cl}I_))`PZV5SY#bK}"
    "OVMLf(P}&&ttW<}jrhb!Ix!ljV?)PkQ9V_UPozLJKiP;)#Hqvi6X^Gc>F7`##u^F}Yee(v$rJbxOg*ZrnK+C#VxzH4Y&1?qC(^mN"
    "ejNSmP%Yk2s<C`R9~+8gqvI56dko<tjCukdoj8<_pNxvp_lu!X=yO#X6)TAoq9L73<a~n67hn2MM*{H}X|0gL6M|?c_KM;sjYe8i"
    "|Lwmf+dlT=$x8FvpZyFJ0pUivqGxE5Zu*n!j9PbH>~#<E@x;fc{nBtSZA9i8l6~0G$j#UX;%UH(fW~i;@dC@UxZaQB)M;31MrY(c"
    "X~-FMKNM-2Vm>Yx(bs^d1Pc8oU_US`J`?8bQgij!?nV`TRm+5!EPFxIZ!NvOy|8R2lU>u<1k}`-LaHtmQiKG*+*<6~1|e$oFcxTU"
    "s0P!sLPEDpJvlwt-phaQ27*vdd%^c#L-i9Mn|<XWa%($PhgwFO!9>ZHq@Iupv*h-i;NQnzY{{lWYqujC7<w>zP4JTsNYOVeY2JC%"
    "d03Kuf8_|Y6}=_rXOy0sua;eR^oa?D5McB6ugyCThC8K1{}q%1U6~hOHkWVqAl@*@oEbb`uWocl&n~n4*O3d9>E03jB#^52p+#b<"
    "VXPRg-*)y)cYVc|h3b`1Yv*2(^-rgpf1X0_Pj^(aQYKxI$dq?4$OTGv?}+-S5ppb>=dW}}wW<{qY>7g2c8|#V5nO66T<9{*Qp*$+"
    ";x*Er;$9G3e7wDQs!QuvDOYCxGHRcEG|YY^upbT59}RQ(<A8vFGC2Iv!0<=I%twPG9}R%k?+hHUesbU=k+*&_^3fpwAGnz)el*D7"
    "ABlq>4GjH{58Q*WNy-oczq7u*u-vh$;LJk=+lIZN_yGy}kb3mf#;f_D!+J&<(2?0nw(Svgp5hsr=V*~)X$XMhxE?Kvkb@BRQ3|9u"
    "hNdB-@{A;NvLew?OhSQURFMO0AJr$RysC(*mK2i$Eki}&Igyqio#a#zKo)e-1ri%tsb_j4ukgeIwP9(+T<DTy9qELgaju9T&sJv2"
    "|Nhs|{?Jr?=so|=y#KsYN;tJyCfr@=HKjn?wfX1b#_CmaQR2g$E|m35p<XEvbulc(|BU1U-0-chE}9p+j9C?Ap$p;Cb-q-MPRaTn"
    "VR(CAp@X#n-_&6#7N9i(vW~R@@(jmOkn7`l$jDSuWCV&~l9D7QDOpe{O-U+{XOjv(W{JL}lQPdRqRjBD1O$nNs=~;;$gzOay66H)"
    "m{zfFJ%$;nJ)!DD@97WzXD|E*3ep@!qmg0(uKMj*#Cd?0d4cH@C<+Lo!txR;F^o#f0;FY*Qj!9b<aidJRFt?RCqO~spvo$M<CSER"
    ")i{Bt*`!3N@7_}FpbKOv$wDe@4t$U3`kcx-{TYgfI(F_V8S+S|=cIz9xqavB&1*~D<U{b6WPMv-Y%X`{BjnI}I$H@raAl=?f^|Yy"
    "VQ=UKj-W49W3Ret??Sj9j3uWB!*;XRRDH7Qt5?mhyG(*07bUHMzls{co{RbLTlB|T`S31n2a01IK!fB5-FiWe?w(v{)Pi$^IC0kb"
    "{+yjMgXB3nJ8AFSTsOL;_`e@rX)au9F5KN(d))lmx_W9}{TY3~{mYW`QFCMG1&+K{HqtXiT=u6wjbvv%+XWc_JyDzIub_z?8j=<`"
    "Z${5AnCmaii<iPP3K?%k?_An?^Ih{!`0mpp<&FB?&E}&Yx4wGX0k6PY0+;Wb_kTeaG7KsdMFAqG&=Yn0_2<o%`ym-+@f(evkek;&"
    "Hy>TuSa}s1RiwQc-MsWwbMcRGkSMO9SRdv8bG7;7<51!R6f3fV&mety*S!B*_>ME)kT}z|{(T3k#QV(8g^ktu@EzxUX3}@RBGe8b"
    "MV}G>+<f)A1H<Ia<<`>0j<^)O^>XX^s`>16SiJ<IkF9H-`qezU)`2X&M|^Yb*Uc}Vgx5>X+sJQz_4&r@(;;mquKYwn=soDo+rKq$"
    "KCmH?zqEbpTp)10-j8@?1VKb%-C0|2uKvF(m(g;uv2xpD_V?d6R!(g_zqk4Na@!hSQ_=zu@qKE$)Eg!60woGUcq9Pn2&C|v#!Ljz"
    ")IRimzjf3tEoJ%@DWl_Bn628VYF*JiD3}-V1Ghe2W5G@x6l4S6*vBOSRTcnQ5mglUi%cKGuymhHOR$egDgpx)MdT&7^1)#V=Ti}-"
    "T%L=}Ws3a*EdWZS7`{`m*=ngAkqSno5K%QYQqao#cnS@GwR<*XZKE+C4Gw%XaKPn9*2Wt5(IEBFu!w&?IQY@9^>Ofkwbe#_<T-%&"
    "4Qc=DPguHrIP(%=K~^fL$gMKc8T*WKBc=8$26DlGpCp?%zu&(0gHPu>s`F8;)vAqjd!Y|^xnE!0e0a6JV@}24S(#QC4))0c4f+^W"
    "<NG9<k^5K`-?C9<NO2;u;y7sTA<5?I!?*W}+O@O}3X%~~i)z7$%#>1i9y0wLE%G!^L%svRU25M2OuL~8Kte*@KJ~48m6}epr%)!)"
    "o}I~oBP(abLp(X?U>ckE*EjzB)-EpC5e?`^WBbkxuM$6V86#7U=(?=f_v`in<aXNf!vf07?)5VEjKC)iE5U52UK;iCvH5tOSfc>)"
    "_roJORNM!qHGY<MY`yq=>+zG0#*YoQDCWh}=Gor@EeZfUEeU|_las34$0)SYCnkBiPY^YQ<|U2iU8{M!+H9vnc5bb8J;+vHeqcU+"
    "<(gU0OBT3ZD(t=mI<0ESOu;Bm_ghCT)0G*cO_}!a#LAvC?>{hZggP7;BghQeB<-r4P8IK*uxd1FL^|O*NrS|ym#}>y6Kb!?1X;1|"
    ">tA@;%Z6T_>#G`QCP&gUc@5tKeoGZf5^L8p|D<Y+Yle}TDeRXZN6V_hqR)y-0h#3`fudQl5AYNt(mX(Z1WU8R$5rFd(Q&P$Xr=Q0"
    "B+JPv2Si4NK$KX(LsiyPj?xr~(?ppH&$p5f=K4RAG;np29!O-z{96&4BV|u){+VF;Y^+`|AKbJZ1^YO2I9UPCcLqGZ{kGgyFJ^b0"
    "$U9%Z;(x2R!z$Gzq^%i`25o!sUdS0=&)|L4jM1;8D|q=uKdS;!WEd#Y0wkLM8>`E>+RwS$%{%QOLPM65Fe0Vp_X-{`KxhF=g>=tR"
    "z3l!UKWs0!-y?yL!b1|l6(WJKPuLk4B@KIy=x;l|xxKyk!ii|jJR@Rn-WF1k<jzC@G)4DwOxBmp8%y}YiR)y*k1+5;MBpNT<@Vvz"
    "2bR}WosN#y8xzbxWoC#uL{A(am^oI{M~@$?rg)}AMakB7i>_-CC@;Fh`Z%2*IGERuWDgdnj~$owqa*p!!IB=O8+lkVBqG9_KV3Fo"
    "ul9N(CiPl1U>XJ!Mry%O__Y9tAC6(6^NBPdI4?xIkm<dlNj5-0_wdU@3zx{Xlcmt|L{UNdX?Mr93~s<H@l3GiZ-cvU@a+P}NAk#C"
    "p>J36KbPN*MNjIz29Cnk<;%_GHTU~)7&+Z2Xl2}`ccCf%0MKwy+5U2)s!v-z-76ZOw$u2;s%@kClJa?oz>gsOO9+xm5xF_op}Kp?"
    "`J6#Vx}h725ft3mB;D?AcSy2MM$#_G)f<v}J;>ep^4aG3a~o^lxR68^7ScjQWFmrVm1m*-<>+?or%%yW?l1N*XfcPh_23H-I5%{f"
    "3RgqA-CEtcg4Ctgmc6c!WC!1ThtK$~Jn1#{Ts=iVzWL~<tv9!VGWU_Hj&EJ0EAPC%0|&u}&W`x=`nO`$7uGw8?1~8gn$CB`Wk|%1"
    "0XOg53#g+*7I0^$)2gpkd;Y~+*UhV5Pq|jmBL%%ao7JhTQE%WUY2McD;ea5}A_WD3p&$iWk#Up|;zf?<7y-1Z2(g05i5&3U0$G?h"
    "AAjqknJiCJ5ljP{&q%&L`|e<rUA|JuD-$RDM{Ci%^v1UyU)t(~l&(tncEZ~t>6ECjk}4)uS&$eeDN9MfLYbnIxc8`I*i-lSl)u<o"
    "TML+WeVUS<v5Vu`u0*NQZ~v(EDPpKaqJU@X(z(rROT9MS#d44<+FYLBgFs|9&;`b?B=3}j=pEfcF^KN=`l9*lm)<Xsf&G1a+FXCx"
    "^Zu%V0pIG??c1LRF3ODt&W~B!VUS_yciUl|W4k~L?1uvWBx&6X@lyK5uY4|^ycJ4D*HLV5SoTWS(VTXBS=h1h_;tX1!hS6cA`meB"
    "XjuDaGr7vnsgr7Qw$Vs?8l*3qFR%vTcaI)_*9-MA(ly-(%otc?-C~2XR#3D;*)GRyXxQ4N-`d||X(m;Y@_B6<|4UVq?QtpB#x<p+"
    "mG>uAAWD)VX(|*%jbSu=g;kIxiDd*<V$c#)o5<v~{Q?{s5rqNI4gD9FkSW=`_5wvq=H;cHL@x!^C<mF%m!F##zwIg6h8#?G^UPgD"
    "t*2z`<zTYr&!>?N^ptEh9ZYs(<$3ejXFVmGs|S;9Wfyu$Hr*glDJuv^He+jk)wK+DhoN|*PL^<RdjqUPk|~{xq?K2;ZDlWe9GK*_"
    "$!|TsXFj=r4{fh})eFK(vRoq~Y-c^}YXm**ca12y-OGG>U{b(`B!1&qh~V>>bU#{LlR7@N*IEfNvVVsD=Go@TN^d%ms}ps?^9kq<"
    "NE%v@$wkib+M`}Z0_8cP!)1H5XN*hu+&t@iv(f$FqbNg)Vil&3VmPIbfiT%8OAOnmagwSqNk-Kuo*=XDL(>jRD@G*ODDAwiRm~OE"
    "{)0n-PM&=L&#8iMJx7WaX&e@|d?6Jy3UgA4FH3UL71z9AJwAs%y*-pmvO7c5qUX*G0c6!E&nd-<D&;bfITW6w&pUhcJO9*QQA>Hb"
    "JSR@SSIb>erDAzM_3_~G{Zd8E%=i*_9>xwyob7_Rd+I0zalRwsn|GJZ$A6fs!I77tHww0@l#*p@R0T@p@SD?uq^JxO8JT5xRRglf"
    "$ui#93j75>ec1l&$@ZBQ=Z-GsN3S9w%+?}lO|~*AyPlj&tEp5!AlW$CD>|Pv(66h$)a<uJoS{k}&8*%*-`wYvFC847hN9Gb{gYSW"
    "OucF))m-QtIXZCyt4X*n-LnD<x5?turCM1rj5IQu9nf-H+PpheD;uSJxncB#lHoyW-@DXDC*+zdXPeKKTicSBA0I-L*tp}H#9;`U"
    "_kZ15dg-o+Md(txofSEO;~C_40a1WFWI=lh7@!{tfI<JZlLH2vD2RZfJ}%dbnseLhgRp|n#^Jy1EWQ1CC#-eCnb*iaTSi~ugHB6V"
    "LyWnSYj{o`Uwh|A&&^Q)97_dx3SO8lIV;4Omf3OD3;CiyoAx=~b~Z~AT0JAhN-l>bv-=Pj`nI4nYQelZfrEHW%c|kueb=K-{*bAZ"
    "Kcp2l;I--cqT|KTb^+)a<W}QbX){_WtLYi3r3~f$KoDs>7m(Ix_p1zYhFKX3f+oufm1Jp=qLU2IQZx@`D%mMRzCAUxtnM|%o<7}r"
    "@CLcXD75uB2~I~K7eR9g1uYPt7PB^B`k~+XocF-(bEX?BmzvAho6m^xAt}DcfeQ~<5DdHV`t`=jf}j8AV;M@bC>Rd6_$*x5etoG!"
    "a(;%$OKQk3@h&VAK(9C((h)MxKHvWKT!++Zxv<pk|7u>k+w095qgJl_9i!NBS{9c5EB16qygo}p{Q4U-xq44rX%G-^E`H^IbjCgg"
    "ohj_>%HR>Ud}_aqnH})k*Y;qe)2JCFJu~0D-V@@rMlk6s*PHiF_nvevM>e7xE020lTqhAa-adG`z6U)|5)j{dvlqv}&@5Jndj7@M"
    "#UFi$b5sOEh)*!1&(uC3GBk}BHs91i^VBI^QNX85^&+2E*kZ&^Y}E4Q`Yx{yEt_&ODX>r!A*2}wQlcoZGN&=3EJ-5EvQod6lpu?r"
    "?iG>>Bk`If(kiWTipaA`o>!Is3haH-z-L!$YDa7uAB4|75U>WAkFNM}Sglqg)mmCfA$Ph}4OIX;wT>p{`ln7#oY*-;=`W37S^_Oq"
    "Q}rV2DGe^kB^jCKlA^3K5cOH+fgrOYD@!cJYid6(oXKl~Nb!=u07eyfT9cs!lbncO^%aOl?fC=$Ql?fi0WVDw&gS8|7Z!tuV-qKK"
    "1cB>6>3c`O-+S)ay;;NO-t2oMap|IG%e^6)4qWBVo!$C+(Y$=$PnBjBe9kvAtCaF(ONR>iOtH^;M|wwjTQ_{HuL1J*ky-RTy+umC"
    "HGrURHXAAAcWn&-o@QBw<3yfj07cW?Qn7qnB;;8;pu}|4QobLD6H>W9FBLLL&8sgLTaNvkjg{M*m%nd5ZNJc0is&kePm7sW#$=eC"
    "8w-ho#{ou?65=79!4)9zm3F|<D7@`YsSQ0mQ$V029E=DNR@jGpe1UB{&rNlBp8Gw@t_RhTzP>Mzi4$W({TP2IWKOB&dJk}|M|Qi%"
    "Z5zHLnYfzrM!|P(+}9^gh!~}ML&K*_cZSa8+!6s4-gKE&Bf9nur&jF%r*#s^vXQCxA7-AxX;q{B@DT+VUeY**r6qw%vZ5d+X#vt4"
    "T0Ed6sXK>{fS^*8q$C-E_vOkx@98e6fDXFmDR=cR)hNjnXzOJyQ>bc%fLTod?hX4+b}Ce$DpP2M6%-0;3XoY2(mWIxno((v-z7Vi"
    "7a>}eX%C)|o^D<8E%jrROPZ9A7?lFWbE3tVnkwPcNWRFRPtyWL`DJ2u_uVzYQ%l!tsM9$2kCV#w-ZM=AdGRJb(P=@t7DmOViwmud"
    "y+Xl~W_&z;WEwI|Fs_~0bWNmjfR*JW;E}V((kx(AMUhlq2CBrWKvG4^O-ff4y0w$u&cxJ_@q>to)+MWoJdMBDUoKU&k2N)=O&ht4"
    "qS@b946QV6*w@&n@#%0h;sV2HlBNj~^0Ziur?{j7kn@E;0@bHWx7J*9wceVCyqr{JMy=pO2JfpMU?}87NSfu((wxNeNs+OR1RyV%"
    "Qfa69F(DZ<I^>LHDJjXa3Z+Rjqac4A;(Fi$V9=0pYEpX3nMlzZ8Zuthd~LYvo%+DbQ2;oXyAH?%Evm5FMb*j|dtABX5oIRA@Hnop"
    "^Q{y|G|huSIVK!v^UeeFv0oCQAxBcRoGj&)wqim#xsi_81}wmb+&%T(R}z<rd~z!Bb|MEL;zKY5h`UXL^We*)oehMYD5WRoA`5<J"
    "_4bIQYUlwpw=SOBzWK8&&DM&f=im9)jtt}{jdVp;_Xc~9IQ}3vx_0WNHlNOKtei40FL~ZhZt-lzVeeACt#A7Q3qaq_zrAmR1+*3<"
    "Wm--$6or;4D#^)=0wkcR6!JqPdB+Cx95qBAV5p9mG`i(dWs?+5sVd}nRfe1jX#jW@YP^zEG>PYSxa0<D77hqqaOqZX0#`TnxzKMz"
    "zq)}7+_^2<?a>LYj6uDPPCCJxDQHs8Vl<LZwbt4~VcK493)3}@>5s#7<LG!Io0y7=(eVV3P7a9Ci2-;-AEu7zQRav~2@V&I=af7p"
    "#>Nxn_*4wPj10$y61lO_Sbl6Y%8ZRp(lK~KADbGk#v0j1R8O%9eX<c7N>S1LNG35Ar4o8fKU^5WZSzWg1gN9wWMYa<$Mdz^(J8TV"
    "I3LT(`4h}Zn9ClW8Zl1NgEKN@bJ2Ptr!=S<!lk1VsajMYZX7P00MgVkF$#xkV-spNHk#1mjYCXq^l&~pHIj`D9fQ%S$$ESuUXAKe"
    "I+{O}M;IV68m%Tq4}ti^FdG}4WMWf?>WR@wHa?-yv59Ow-k4<K6Hz)=PgwYe^K4etK~bio<yeLRNA!Wbs#EpD`H{xaiGln{7)vYJ"
    "*c`$TqXYl?SO3A-(0KIdQJSMVQ~?Nt2+!l?6i{$qyK}(sNXIBT*bQkBvi6)7{W2$5LuP0H3u?&8k=l-ioP@QanxD)k@O#@63L9$-"
    "Gh;{t#t^S6eh+-=a5gb9l8X&Z!i1jI<N9$uF_dD)CQ^-9<8T^j3*zZ`Ha3w%^rK=TpFkQFrJ^vAjyDb?t`1dW@E9E%J)XvWNDM`h"
    "rlH@`<9XG7Z@iK?7#F1}v2kP~UWtt})x!lOt4tz|w61zMC+hK&hlgZ%JcqRAU;PKhPfi7E3EANN{ie54-I?Ao9ev+8o{PgnEPiMm"
    "4GK(5p#hspWTQg^R3aZ|WBN!sJ~4@>Hyh7KnZ(ct8l*$D#MFtbHFy)lwb)dgN=yyY@kSINED#^>aC-mWf%6);EQ<!Nwli>OX4T@z"
    "PRAzF*|DK0j19#yiToiDokBy9M|K$=g7K+I3h{>rj)_eSRHLJbTpSH<bShelP7Q;^&~Odg@_6G!Ix&R?bm9=3*xP~I`oX<q)w@IO"
    "_z|m;5t*A&-ufgc+$qoDsBW5N8J;3=@?8yoqhT0T3Pf1^UnDc*7J$AD4a39JqE(m!ePTq%vH~d1FXp6t3UllZB;2Ci0J>ri=x)6F"
    "!C3^Y)0jyKika^HY~Fh0UyWAeP^e1Loanp!yXLmK@BlsV{+3I`p|_SM+8C}!(Hb5dLhCW26&oGN;om{#9<A+@RkS3awL4mm<%hAQ"
    "LEj^*(l`WT`d}_Pl-8pS1$l{sI<hW}=;$$InG%`AP)<i5JM{qLM@T(D?;-n}x@7g}TbC?eMJ`!7I)MbO52C-vs?n)q?AYirdTc6|"
    "!7dkauh39s>)0iWHqvM%KL(;hhp6c2B!z~$k<c-2oI%S=Hjy8uqeGLZ%|K@^S(ssK-Cv!5_+NOk<+0ooqijwa5z+5}v^*kKrBShx"
    "n25eNYSD>95J}A*H8e@$Q^#Pekwf0tFd7Bqo9QVOG95?D_6aoc&`6Gs<dM%+wMT6d#wS#LYzU3eR3aVKV<<d3RF6$XnK(S2NB&$R"
    "kw2V^A*Z0jQ5zaR-2Jfm+1yWd5?ejQc5G%65omjAq`TF^6%Q|(EFFO~8v*n_;O2pFomTMLP5bp_m-oGjg3E;g2C$+)i=x2O6w3)B"
    "%?IY|ylDK5S3~w~z|_c62^7V~ATp8qAtpAYqTmQkR^)5P;fNm1AJ2_V471UE9Ib{R8=FEt^-u~0M!5`HA?tDEXQR)xxE1XVLu3ka"
    "@%$k++WBgDm^dHeI%EO)5Dw=<AaOp#CgfUiql>xZis#Qbiy0@`PYNbPFlpHyOj_3>2Hm);?s$K{35q7+<hz7rLxG8j6Ztq^Sw|7="
    "A+)-pi5JZut3~sNs$&x<*d0>P<g)@}dTeM=M?o_f8y!JG@FYk~oybRr;%s69xx1)+bmBw~@tN;9Fg_R?C0;=Pj~Oy#QzxmNA&VoC"
    "q2WO8CeAY>grUQ^_(X~wn;2jcLj!1d59i~0963g<2%~WV{Z1^493|vHjbsy}hv@j!B>MM}%-F<XJvJK4#fFZj#}0geA=^Cvw7K|g"
    "58VcLyuWG0f_&d<?7-WIg^Eu^VL~6tMjLSuZ5+=e@a)zTIV)hyqvf@sX2wQ`8O!&DhtTXj)Ih^u9~(M>6a=dZT4pCEDHM?6t%!OQ"
    "`N>F)I`w@=N4rvkfE9|uODjjd)$qmD?N=@Zw2Z&8f*>1ksDby2?BGbLq0kkX=bRo#COxJf$EG=h0-bDhB945nm>!!#ew98@vvwKq"
    "{?pI^8=FW~QAkUVjUKAv9f#P&03Dy0ti^PN8XL+Y6Mv{P1vwli@xA^}95+0%-;LYU;q2JxF)D_a<B3W1_jo4SKmqF1i7dA5iP7Wf"
    "gg%IVCl0KMJ#`rQ)X2u?(K0>}r_oq5aXprc<`1XQ2xnsx@jCi9)VIH6+=3@I#1mT}p4jG_-!@)dF~9q4`|F+*Q_AKPH7LpY^sagT"
    "vS0O6F@hgSfRKv-2JVAs`AW%900QtUfY>|i4|%AgC;a*yn`t?BuGh0W%A!{asZ`Ji+cYiJ+Is$|H+q#KJMZLv$+?q`=97&elE2^E"
    "I=hZ~xH<nzPe_(iWT(1%IGhBdX$#hEYotSx9(BWT?fKRv!1Z~rvupO*AvU7tT8Hq`g|;(fdM2m#9(NBo-D@-Rj?3*+-<lV0n3vuJ"
    "u~<&m$femaYDheQ-;4pcxB?&H#eE`0F|8L@y^f*2!`!_5thw;OXMBWR<D;~ds<nIn@oZ(Lych6$$Fi5Qp8wiByF`X;q$@dzYzlOT"
    "`pI;qSl&<5P?b3b0!|cx$i01;yyw*X<g>ZBW<GuDYFr)IvXsFWAEEQPKu>t{^&ea7uV4^z4p&U}KKM+Aw`=xQXNk~o=kH$f5iESK"
    "^9p|J5)kRL2e8pKviZ$<bLm?1_0K*I)XrJc60Q_e(8>WPgL@5*s}cEV#10MT9UH?9zHSs%GS%n=IE+wSF9ij|w#4yo#0`S@aId`P"
    "z_n_vg%X_WB_em+4#qnS+XUj+SUH1_GCy1Pezt11oVE^B&y-TurLDHdtAwB;FS}iywYOKTh-zq2qDQsOU4pqX-~7&_E>%Z0eRC?("
    "qyR6|Cfd6Pc=a3}FCwD7JJqD;YDyr{?blbg*B5cH>0Yb}Mnn{6igbi#+)k!Jw=E`IK5q9m6Rs%dw$<dqg~vDtal!YN3ujqkFAZiy"
    "9tLSJJ{G#;we_xUiJ~+}RjSvdb*oNIF!5Wr{NE#SEb&IM-DkBtz$D~(mO>sN&(MHnSaA<2dRw;U>Xk6axr{VZuSf+z9^Zt4FXKzt"
    "6^RJFd1u|f_LfsDbuzIupZ<y~bOs^6?{a<!Twiaydvr@JHCdoUhF5W5LJ1Tv0IxOp)t$H3iG1jxsrZ(lo~e|j4A~&`3jPCT9eT#H"
    "?=b)H)8@66P(;v-!gbg`IE_8-!G{~z%^$C9-dzqewTcE&q}VO4e{|n9x@{0BHpxIy1w8UdSf1s)G8N71KarUGU6H?<CXD=h0qvjK"
    "TVLE*y&i@@PXFr+O)t3JV`+E>Znrm9mcr<yn*7Vmc_+M*Xmi&>@NyI{U%(z+2wWpat`uFPdnwzU8|LFL!YG?w52eiA<M$Ss$lxKv"
    "{VbI2&ZS*!w<-fpWi`gO-2%l@dq&UKpXe6d3-=zbqi<gRF%X)02c1u6i6+zf%jTKygS`~6YnE#13ZZw~1v*hyuQ$wp$R+L8IrH&+"
    "m}pLyi00_^H})<^m}#oWMkou@8yddo&D(djp0saAr?D<*B{Yf^T*|sUw@;w@6)CTkBwUf4VF1kqCsOPjSr6YA%hic<k=ElE_A5!f"
    "WS~*624`}dW7azsWP>P~^fotVb73FmaB|_3r(@jnbhu8vUE62-i>v0#JKlM6JyTFncvWbXy4)vHt$KLrT6L%3X+}}^3OziowL4DH"
    "cr+p+F(5AO_ITcPtJB&Lh@_;qWpCcT5<5D2bZAdNr&Fn-+Q<jXw<i=lu$wnmx4ydQJ$6P>QCh{ScBE_+Kir|QU5wsYZ>}x;{TcOB"
    "gzlidX4$Q?Zx>z1X<1y+4y`J+x@4V`-Cg(AtBT|<cF$kgKC`y{8|K))P3T&IAcZ(iX9`kYk(9J%(Lq1!R|Q7YXj!0n4J~4nC^H;@"
    "i~>1c5+tA`TQ96t%IRsmH3E1bvK-4nrjJ7ZD+0x^w3=j-P*W8_;CW8bcn%l7=4BSjUcz{N?cFzBziVDAcobjXHMeiwLN?C*c@+Us"
    "W2p!LYy<+ds?$_|QAtTks`Y7_@|FJbivKGDxNW30qLEysk)El@22rJBnnFvCw+s3~c;F}ih<GqxKKFlBU`EklB%3wzDT^@r7FZwr"
    "KsT=~n2&Dz6(hxscRH4m3XROpQFH%(5p`+n$^(B#6VXyjMx<`kEI)If04VA`a&_c)_Q_H<lFZF@L<D!ys*k-xBXGa~BSNCy;q$X!"
    "_yvmiY%pNaUy6(HaGxNyw)5@9aBq=)?Q_rY|9z(hbKWvAxke4YFIRh8SCp8et&0zEF?TXO?W^m%jeX#N0)`?QQ0tZZJ3eCRb*c4T"
    "BeHsZ^ZRSQGsPmU*Dcb)TFfvknHD#nUGeX9i*g=yx^+H<!0vKncGtXeF<|cQ9(K7FX4n~y<H#hi^1XTKjo)k#=+?s`0-6;xvQpLw"
    "S0!15MIlf7c5wOUt@T$v*ix}*O`VJ;w?@`puUn6nysNILh^ok_8qY&Y#U6x6u|Q#ITH-Z@p(Syrx+3yJ*ddOEKC#O8p9Q`~R7T!d"
    "?X9a$_3LHTDEFtm5&$9aU26>hL7)J|avZ}zT3}h8@1BseBjmlnLGE+E^CDOs054ib68SvVfh{Es_6+lr268zHsabVTz&~8jvHi{M"
    "fOng4iDm||ivNOr3<V%fEQRjSy<DiTANo5nJEBE?H-O?k>-vxTt3$ijyC0hi7YH~NKm@XgQ3^3yLVd^PEk%)uqbEeXq_TR?KTF=("
    "?US_UJ5am2_2yS|^<1w>tFxXduwCZ-@%;7=tG=&ayJWst3aJQ12PMDEmv}Mkb#kw25cF$f6{q%kO}d^VA-(dv`RpMs_xqqH!E8<e"
    "Wipbh7kWk#29ex+{Q#NhR;i-POFel%sFKmqaz->+wr*bDdh)1uBa0?W-DhN5`QpXv_`xLWI4N?in+p%xgKFeVmQhfKAIq^k8nh^N"
    "4Axmcj9G=K7xt9jdhz+z<0ri!jJ=Wo!YFj#`s|FyIarLHGTzlbw=?W4SK?&N57b<kH<y1k&n^eO$(5A~=#NF`?IRHY`JSvmGc?0N"
    "9x}j}`^B~GZ~pMJl)hvbN}vRh0V0-e$7Fg%#r*U8=A|1QcZOJI*A{$UOA8<aP*A`Eo?~bzivGR1|I6lsJDri?SdI~R2pC?ZQ3T>g"
    "rn$7@<9!5?fjo)=Xn~_y5%`kXeE5_9UaSulffgA?K%^kP*ycwCf3>{SVQ0w6m=7+QPoMbtnn19M3t(fz;g_53P&6-P3hf8TYMJ(T"
    "`Sya2*Qi{&wYiFn3=s_;Mb_*-Ktb*;5%5<~Y02zgAC#K6T5p}b*1HvZb~bRmwig_Gf7|0KN(Y2fM%AbrWNV$Zb7-z!Yo2=08`7y%"
    "T_+;F`S7**<<HK|pUz3wRn^h!%XjeI{mV<uSL^m6wIxK(b(@S9aA3wGnvDIdPku(ltGrR}M?tGcPO*3JO1e_W;%_NG0vjujTnS)v"
    "s6t&~fC7wkN}0(;l-x{3O`_PcY+aqRGj-)TeCchrOxBx=m%1Zngdo;jy6UnENI)hTs!vWbJK08DyPFasH2>}aH$c0+;O2_hv6MPt"
    "zXJt>dkz0qe}Nx?i4%k48>`<opSRa_RG|hWqhRECxx~xulHz#*YRIe8c$j2pNs}3g5i~{QlN_hXvSyFcH2d}i-po5IPs)LB2Pu|F"
    "enj9nx!VPP$C_52lfz6%cUnP$f;<s8vSY|6?zk%l%9+^k)Hoodb-VfF<Bn+!4<3l&XPC%IZT)f9X=D5~0ESrtdO`#E)0p4<?W>MO"
    "W(^LRz*bkcZ$39K{^nx)SyfdunnIIZX4%#Qc)1xRYtfN&<+-$KeF7hl(p&LOS6Kic%Lr`|86j2c0nP{nT!iBzD2}vu2fRoD$e}1u"
    "M8OQE<+WO0y1TJ<*?N}Zg=dL_Oi@Wn#bQLtO2|KMXzIH`n^v`Crhv#<-%g_-x<9Mcr)9uW1TM+u>&xcZmG*TNbxsiQ`;QF0k3&{Y"
    "=%*rO!vpBZp%cTl;&q^MhE~S5tyInz-PPg3d~@YVbKQDJeDlo@n{U2%CI#ExHJ&|?JC^LC{irteX{n3$9Gr^sZta^3mo_g4w@(~n"
    "vN6~8H^1LpZ6(+OQ4VA)gK9_=w<no*s=rrj?;b7=2ggMeC8DT1FCb%}vKtawx&Co9S20{5=m_={<_z?yH6!q{i2oK_-%nE(qm})V"
    "n$HwIF7D^Vq(*BpNK!II^RfaNUQ}czDXT2UvOr*PswqkFASu!!1EH3LES02~Bqzv>qG=yjP^Uw(`Tkqhn7bbK(+%oGrZRDYsBo_1"
    "3Gum1<y|#JUrax(Kq$l*C^~e1_Z@-Q@7A}x_FeUTcY_`ri~qyX+x92vN2<)YtD3GnLE35CSQ>Qp079vp&e9+pdP{h0q$Rgny<uBE"
    "8*HamikHcI4;XgAHVlXE&o&HV+x+6b`NfiTNbif#kJ~5HjcT``4k7da)I+@f$gUe9<jA!ykzJ)57PM`SQOAoE?+vm2(<1s&8w5i~"
    "01G1!G7(6L{j&;UD5(`vMtTOnoZ8x!p?C@u(^=#R?>fXtNWm)^Ao4D`04JvFQzH<92p_SJ_%ZtghG~BW8-{!ayKNb;pH}i((1Vp4"
    "tqb*>`?8GCn+tcF&z4D+sahHmV>tEU#EhgcVR>*_>2{*sTH1B3!-40*_wKi7`~d4k^&Q?t`+0zOC<kJ(b}&6(gpo=Xq0ANg4jddD"
    "5-9W^7@~+#@Zgm)c@5#<%Uh7MSs9<Hl#WVeCH-ke?JwjC!_3f$W0MBbBUa$~T^@FLHiyRthk$7DN%P(?gM$bDfurJftU03(&6U1l"
    "#Yp#6t9@3&_Wf9+wx8+G?5~sx`(#<!SInShhE|%(C>s93G<M>rTL%iKQ7ly6PYVpyKexX)2bg|&KZ~X|1vo3a|NcyL>FR(pkmy;K"
    ">4Vb^M|DqAYEJ5-gRbgOlCqVuR*)p538{3skSV14QZgRnzSckWDawo_Mv#W2GLc=kS9h8Y40ty6i1Qr04S49PBrAOuo|;$t?3r%#"
    "fi`uWsg(OsFpky}6ogX%suaVBJdo+6B!~>fNes^3(?mn$#fZw(<@#(Xt!NA=wT}}bo=48ER_dpdnnG)=A}O>eu~3G9hDlN3I7OgU"
    "NuwBARRFIt$Yji@eYHw{28phqNu|DmtW@y4oTFP<tqU@$v2(%Vkh)(){{aqi-uxe*a3ADyUn(a@O6Ary26e84epc9>Gn-~uiuzOz"
    "kk7=4e+-r~iZh-`XJq{Ih;{TBuREm*w$%OBPw_t&Gy@svlB8sfzBwQvk<Aol0;t6fe)^B8nNm)5oPV}NRLn(?#3F@swu*l#q8BYM"
    "pxR0|<Rz=W{v^h;b@u_MMI}8~sO2G7OclLHoQJF+$jPKYQ>v!$_=R^~k>w<tq)`|uLP63LR-x#AML`Oj)(TwSVCHJ6IrN>B()y=j"
    "<0E7J1B1td1dm46RTSm9zH+H-3jhhfE=AC{)&ZDusm0_p@{_0_Q4ddzM+Z)}*{4Fj=CVFuA=^jzpeS-|{}G&w0z~u6g^Xd-0W)RE"
    "iw*?XTcmaf(E&t`YsmJLoI@&?WJWCNGxdCmX&=$NRLCSXWYj`UVVsbYD!KBsHI=b(lF*dWct)f(iS1(*p!6{+FZKQZ?On}o<GK}o"
    "6|dYCCzM1<Q~{&#wLKYQGIn4)NvA;|@K3g2S@P&7jstYv_654?sz7($bldm2Z6BkDlI=LLGmh`v+}m3uKoW@*5BZ%xo<mYLvjP_>"
    "eHO*RgfdAFf;f#5&Z51#xjIRa7MTpkVa_6mg-Wv?r%5sA70)c}fG1QIQj)+R0^%Y{sEIs%Rz)v=5MFKBz6-NibaF^;E5BIlC5wH-"
    "nG_t|CXno_{9O{K3REGj-Z_kl(oQPp4TDxEMRo$@{6VMP9UkbmAFEn(roe}=crPpTS3Rxj%V{T>7O2Q}=c<7=f%zdD1Mj42!+DbC"
    "wPDWEJ&a#ZbJ~%qOh1V-5PK1iS+U#ef&Q+#{hdfpx_9)REQ>G1{1QJ^(rUhU56xj|n6h}hGndY!mJ|{bY#@=x5@{##*y32#)HlQg"
    "{AU>bdaK}_F4$V~=9XzY5QO?!r1ZD396P2bLwcu&RQfF?$0{qrT)l8eFXT2j&~_q<nTkQQ%RMt>n#+e7a<u>=6LI7Wd0aQuM0|WN"
    "ACf3qUWKW8+5u1Q?^m=ZizLt4L%8;#Z4r!D{|?aql-!1DIG?E99@uP*v1MBjxg>EmW;uAxLWT*N={8x}rV4HDCw764wu-NGz12f8"
    "T^n98J>KxbNY*+K9!#G0uz(t+E6_ZG$!tTonn+*dMVcZ9#?(p)Es{j;$zKthXUaf&27yfQ)_mxviUvy_!<^?l1lC~;{X@f&_+(A{"
    "!TG$HyUQGs)mq8q9m&oCH27(SX5~|?Skph6!=s6+y${nY-w9VHD$wO9VX;h(ruz|OlK^*HRZRT6gAU^0fjQaH{eWkFZrvUg3-gfZ"
    "h(!_1M<Na9^9*cp&SC^|n*&9ZGae-`9mfZFBuSUG58)0cBMG!XO1j^5zI8Otuh1`{epO3h1kLj2VH`*6<3$XPHq9W?DOGY$;<cE}"
    "ZWlA0%G>ZYg0?d8S^<JY+qHSXQNXE0#FG?xju#+m6GDxExym(8$cqtGp5SLi6iC7db`3-swE+?Jkf$g|gg6kuSll&C_XtE+O1r_I"
    "7ZNi}Bfx=y9K!=huCx$iiX-?{hDkWKjbnt=(u;RLD<CSc=kb6dEDQhyiiVhhJ!CKol6}iDB%=obwXSNX$!>Ni4e6RryfkiE7@K?3"
    "*fki}G=+m1H6Uy8Jn0Fn0?QFLcL9t;nPYP7Nkb>Hftn@Cwu4(>k2tZo3Mg?g;({BXWAF#4I0(Cz8!#eFSI855c>M1nIRK&TLdd3Z"
    "7W3&6{KJohAmbvkCwJ<Ohm*;PMM01zwviM9Bp@(I07Js$8Lr|`PN-)bL@-R^WvxtDRsleFG<=GMdbUB7Ytw)l#KSIEjx-480yE|~"
    "+^v>Rau!BO`VQub1>i!Z<GoK}wx~W^<6-fE1Ec`5O-q77D9^I=x*)TdX}i+(OiJ~qhY2@0IqUX1%>kkqql=Gd*zbMrLqTf<)0`eA"
    "Iy?0*KEBjtZ-BNEz2LAHs25OW27!>&4TvC)$H8@aL=iwvs7qcQsJR8S)&JCKe?A`QXp)9eq|(~%{<dv0Cb26$37NGdE@&G!U4^NX"
    "fp)O3j*o8P8+{mb&(1o7(dBXYR`T0Lr-TFjfw+{7VHUJF4J_;#76+H>IHr1abYw?*$70(k>HFqoXV(syJ{1P$AekU0Rh$Qgw1iYx"
    "ND<K2w?k(OU^&7ch_0QoF=S!Cs<l<Tdt{C&BQPb*QZ|t^@I24tt~8mzTsY>dgEY3CO?%Kh?e~W5PVYFRXQwp-GKpyR%ooq-1#(Dp"
    "Rmygv-rv9ku}IRXAIgSd6UVNz+XOD_BAL%w1J`reaOz>^M=Wn#pM4tL)MX4;?cVUFUS$3}4R4uPHm)y*{`sJL*=&7=CxF;>yK~uX"
    "b^LDorXJ24*WGh?p22fXxDS}0FXswM-#7iy=kv}@9r7xl7qN_>w0VB+e|OPqpRLMu_^tdRjjF2Qs6Xgj49=>`n9WvAdd*MJKos!!"
    "%+FamR{CA)#w4Fb_PUrfqValPF7u0Nz4~ZLf1-3&)NoC_E?I;!pEL}UV&DZNmT|srw@qSGC-t&KIhO5Osq~JZKVwt1;mD`vM;PY1"
    "CXqmJQ`K*G&Ng*PwjMiZuhLvUZJ!VP7N|(42Z9*Od0Lghb-9|@h?CsU=1PP?sAPSaaFC#0rKuD_i?w3IoTd7R*wc<5)f$cb_Hl{%"
    "1jD0B>ygMGRguRW+pe-#5Cbu7T)%I9ys1L~v&h1G;MZlhb2aS#u5)uh^M~^!FO%ADRDa8}y*KrLQ~zI<`hTO+W6yTql>SZWe>qCu"
    "jk8dyTEEEk|J|g6U|UGTaiu<M?@%QLW0aWOGaMo0(|}Gv;HFPYJQL6n61Wy;L}E*M4kR-Ik{HFM;FNd}Fgl(?AS|XQXQzl2el@n$"
    "&|Vy<emB%H>WuBIHG>U@d8SWygsZ)$dAP~tSD*4Vf6VCBk)u*8GoDS6)RZ^nV5KEBA7fgd&4Y%(0Kg6ivOE?*=3*jOSPoaF080z?"
    "DLz6?3oC~sLnwx^=OV-QTs!crO`GyuUxT=WaUwXfA=zULGem)Jf(wRBX1Nw-PF+JP&jMb9N{>LLef_$`O<7)<z!N`G@*rTP+t}Rg"
    "I1){D<E%<r37AEuqG;u|blKV!l|)wVNndZ<)cW3k#{SB)CP@+J=~6?u=#2)SSJa<zjJghdR_V|7xihG)e4qyY$O~2tpZdC0v0j-A"
    "lent6><ot8es7zN6^mAkeBe@5xyLtcRqk_7y1H_&42C&s4o*9xX4`L`o%OFeD=|ITv%cG7(-n8aTNrh(-)nu%$a`v0`#9UX+WoCo"
    "0qv$0<z1^V4X?BcCIew&A|I^6fFv%!20Pj+xMK=aP>!f&ILvhoWO_Cvg(gJ-aU4rZ`DPVwR`DXM7^yf8v*$MUUb^o_2+B)BEA`JO"
    "oBJ3Z%p(+y$NWjm_`jx#KR^@z&lPbUz5mooxxG6XXL}Eo{ggXJ9P5b9k;pZufe0oJV$u$fV+I7;I1m(C2X~6N>h@~G^ZsBoto?R0"
    "*f|KzRT!hYJY`5<9lfJ`h`jW&?CyRhqDhdDA8R`&cU9~rkv08dW%HAOQiGcwgk}^1H9`yrpqLmKCV_)O-~hV^&)+p6$4F|;e*5S*"
    "HCQ5#Bzxes1|WEHkYcBG3`HdlQvCNH|MC6b{_vka{qqRA;g@h39;E!QzyJ07KmTR_3#89cp4{a?_vZKi1>r_Fod"
)


def _merged_load_snapshot():
    try:
        data = json.loads(_gl_zlib.decompress(
            base64.b85decode(_MERGED_SNAPSHOT_B85)).decode("utf-8"))
        gulu = data.get("gulu") or []
        crawler = [tuple(x) for x in (data.get("crawler") or [])]
        if len(gulu) >= 300:
            _merged_state["gulu"] = gulu
            # 快照算半新数据：预热仍会强制刷新一次，但刷新失败时
            # 不许每分钟反复拉目录占资源，半个 TTL 后再试。
            _merged_state["gulu_at"] = time.time() - _GL_GULU_TTL // 2
        if len(crawler) >= 700:
            _merged_state["crawler"] = crawler
            _merged_state["crawler_at"] = time.time() - _GL_CRAWLER_TTL - 1
    except Exception:
        pass


_merged_load_snapshot()

# 目录持久缓存：上次拉到的咕噜目录/爬虫名单落盘，冷启动先用缓存
# 秒出完整名单，后台再刷新。咕噜握手偶发超时十几秒，不能让用户等。
import os as _merged_os
import tempfile as _merged_tempfile


def _merged_cache_paths():
    dirs = []
    try:
        dirs.append(_merged_os.path.dirname(_merged_os.path.abspath(__file__)))
    except Exception:
        pass
    try:
        dirs.append(_merged_tempfile.gettempdir())
    except Exception:
        pass
    try:
        dirs.append(_merged_os.getcwd())
    except Exception:
        pass
    out = []
    for d in dirs:
        p = _merged_os.path.join(d, ".merged_live_cache_v2.json")
        if p not in out:
            out.append(p)
    return out


def _merged_cache_load():
    for p in _merged_cache_paths():
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            gulu = data.get("gulu") or []
            crawler = [tuple(x) for x in (data.get("crawler") or [])]
            fengcai = data.get("fengcai") or []
            if gulu or crawler or fengcai:
                with _merged_lock:
                    # 只用完整度不低于内置快照的缓存覆盖，
                    # 残缺缓存不许把完整名单打回残缺。
                    if len(gulu) >= 300:
                        _merged_state["gulu"] = gulu
                        _merged_state["gulu_at"] = time.time()
                    if len(crawler) >= 700:
                        _merged_state["crawler"] = crawler
                        # 缓存只作秒出垫底，时间戳设为已过期，
                        # 后台立刻拉新名单覆盖；否则每次重启都重置
                        # 1 小时 TTL，清理后的新名单永远进不来。
                        _merged_state["crawler_at"] = (
                            time.time() - _GL_CRAWLER_TTL - 1)
                    # 锋彩已停用：缓存里的锋彩名单不再加载
                return True
        except Exception:
            continue
    return False


def _merged_cache_save():
    try:
        with _merged_lock:
            data = {"gulu": list(_merged_state["gulu"]),
                    "crawler": [list(x) for x in _merged_state["crawler"]],
                    "fengcai": list(_merged_state["fengcai"])}
        if not data["gulu"] and not data["crawler"]:
            return
        text = json.dumps(data, ensure_ascii=False)
        for p in _merged_cache_paths():
            try:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(text)
                return
            except Exception:
                continue
    except Exception:
        pass

_MERGED_ALIAS = {
    "中国农林卫视": "农林卫视",
    "上海新闻综合": "上视新闻综合",
    "东方影视": "上视东方影视",
    "第一财经": "上海第一财经",
    # 2026-12-13 台名对齐：同台不同名归一，源才能凑到一起。
    # 浙江批（cztv 官方 channel 号核对过）
    "浙江公共新闻": "浙江新闻",
    "之江纪录": "浙江之江纪录",
    "浙江钱江": "浙江钱江都市",
    "浙江教科影视": "浙江教育科技",
    # 实锤同地址
    "苏州娱乐": "苏州电影娱乐",
    # 黑龙江新闻与黑龙江新闻法治是两个台（2026-12-13 电视台标实证），不可归一；
    # 只把爬虫名的「频道」后缀归到咕噜名下。
    "黑龙江新闻法治频道": "黑龙江新闻法治",
    # 咪咕地方台省名前缀省略（江苏批，咪咕地方分类顺序核对过）
    "体育休闲": "江苏体育休闲",
    "公共新闻": "江苏公共新闻",
    "财富天下": "江苏财富天下",
    "上海五星体育": "五星体育",
    # XX新闻 = XX新闻综合（同城一台两名）
    "南通新闻": "南通新闻综合",
    "宜兴新闻": "宜兴新闻综合",
    "淮安新闻": "淮安新闻综合",
    "溧水新闻": "溧水新闻综合",
    "漳州新闻": "漳州新闻综合",
    "白城新闻": "白城新闻综合",
    "镇江新闻": "镇江新闻综合",
    "长沙新闻": "长沙新闻综合",
    "福建新闻综合": "福建新闻",
    # XX综合 = XX新闻综合
    "三明新闻": "三明综合",
    "南平综合": "南平新闻综合",
    "莆田综合": "莆田新闻综合",
    "迪庆综合": "迪庆新闻综合",
    "长春综合": "长春新闻综合",
    "龙岩综合": "龙岩新闻综合",
    # 其它同城同台
    "黔西南": "黔西南综合",
    "菏泽新闻": "菏泽",
    "金堂新闻综合": "金堂",
    # 2026-12-13 近似重名扫尾：缺字/多前缀/错别字同台归一
    "CCTV风云剧场": "风云剧场",
    "CCTV第一剧场": "第一剧场",
    "CCTV怀旧剧场": "怀旧剧场",
    "CGTN外语记录": "CGTN外语纪录",
    "CGTN西语": "CGTN西班牙语",
    "CGTN阿语": "CGTN阿拉伯语",
    "秦腔": "陕西秦腔",
    "银龄": "陕西银龄",
    "熊猫频道01": "熊猫频道1",
}


def _merged_norm(name):
    s = (name or "").strip().upper()
    for ch in (" ", "　", "-", "_", "·", "(", ")", "（", "）"):
        s = s.replace(ch, "")
    m = re.match(r"^CCTV(\d+\+?)(.*)$", s)
    if m and m.group(2) not in ("欧洲", "美洲", "K", "4K"):
        # CCTV-4欧洲/美洲/4K 是独立台，不能并进 CCTV-4（2026-12-13 用户抓出 8 条线）
        return "CCTV" + m.group(1)
    for suf in ("高清", "HD", "频道", "电视台"):
        if s.endswith(suf) and len(s) > len(suf) + 1:
            s = s[:-len(suf)]
            break
    return _MERGED_ALIAS.get(s, s)


def _merged_fetch_crawler():
    best = []
    for url in _GL_CRAWLER_URLS:
        text = ""
        for _try in range(2):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "okhttp/4.9.0",
                                  "Accept-Encoding": "gzip"})
                chunks = []
                resp = urllib.request.urlopen(req, timeout=8)
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
                text = b"".join(chunks).decode("utf-8", "ignore")
            except Exception as err:
                partial = getattr(err, "partial", b"")
                text = partial.decode("utf-8", "ignore") if partial else ""
            if text.count("#EXTINF") > len(best):
                break
        entries = []
        group, name, logo = "", "", ""
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#EXTINF"):
                m = re.search(r'group-title="([^"]*)"', line)
                group = m.group(1) if m else ""
                m = re.search(r'tvg-logo="([^"]*)"', line)
                logo = m.group(1) if m else ""
                name = line.rsplit(",", 1)[-1].strip()
            elif line.startswith("http") and name:
                entries.append((group, name, logo, line))
                name, logo = "", ""
        if len(entries) > len(best):
            best = entries
    # 清理坏线后新名单条数会变少，不能用条数只增不减当更新条件，
    # 否则电视永远抱着旧名单。条数过半千即视为完整名单，接受更新。
    if best and len(best) >= 500:
        with _merged_lock:
            _merged_state["crawler"] = best
            _merged_state["crawler_at"] = time.time()
        _merged_cache_save()
    return best


def _merged_gulu_proto():
    proto = _merged_state.get("proto")
    if proto is None:
        # 家里到咕噜后端的路由可能慢，5 秒太短会永远握手失败；
        # 8 秒与其它请求一致，点台现签失败仍有重试+备胎。
        proto = _GlProtocol(timeout=5)
        _merged_state["proto"] = proto
    if not proto.session_id:
        proto.handshake()
        proto.boot()
    return proto


def _merged_fetch_gulu():
    # 目录拉取用独立协议会话：旧逻辑全程占 _gl_proto_lock，
    # 拉目录几十秒里点台现签排队超时，换台再进就播不了。
    if True:
        proto = _GlProtocol(timeout=8)
        proto.handshake()
        proto.boot()
        items, page = [], 1
        while True:
            r = None
            for _try in range(2):
                try:
                    r = proto.search("", page, 50, "60")
                    break
                except Exception:
                    r = None
            if r is None:
                break
            vids = r.get("videos", [])
            if not vids:
                break
            items.extend(vids)
            if page >= (r.get("pagecount") or 1):
                break
            page += 1
        channels = []
        seen = set()
        for v in items:
            # 单个详情失败只跳过这一组，不许整批目录作废重来：
            # 旧逻辑全有全无，家里某个详情总超时就永远拉不齐。
            d = None
            for _try in range(2):
                try:
                    d = proto.detail(v["vod_id"])
                    break
                except Exception:
                    d = None
            if not d:
                continue
            for s in d.get("sources", []):
                for ep in s.get("episodes", []):
                    key = _merged_norm(ep.get("name"))
                    if not key or key in seen or not ep.get("id"):
                        continue
                    seen.add(key)
                    channels.append({"name": ep["name"],
                                     "parser_id": s.get("parser_id", 0),
                                     "ep_id": ep["id"]})
            # 增量发布：拉到一组先并进名单（与旧目录取并集，
            # 新条目覆盖旧条目），不等整批齐了才出咕噜线。
            if channels:
                with _merged_lock:
                    merged = {_merged_norm(c["name"]): c
                              for c in _merged_state["gulu"]}
                    for c in channels:
                        merged[_merged_norm(c["name"])] = c
                    _merged_state["gulu"] = list(merged.values())
                    _merged_state["gulu_at"] = time.time()
        if channels:
            _merged_cache_save()
        return channels



# 锋彩备胎源：名单游客直拉，地址 AES-128-CBC 解密，只取直链。
_FC_URL = "http://pro.fengcaizb.com/channels/pro.gz"
_FC_KEY = b"you!je@19rr$20y#"
_FC_IV = bytes([65, 114, 101, 121, 111, 117, 124, 62,
                127, 110, 54, 38, 13, 97, 110, 63])
_FC_SKIP_TITLES = {"导视精选", "居家好物", "欢乐生活", "精选推荐",
                   "欢乐购", "随心看", "热门推荐"}


def _fc_expand_key128(key):
    rcon = 1
    words = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    while len(words) < 44:
        temp = words[-1][:]
        if len(words) % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_GL_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _gl_xtime(rcon)
        words.append([words[-4][i] ^ temp[i] for i in range(4)])
    return [sum(words[i:i + 4], []) for i in range(0, 44, 4)]


def _fc_aes128_cbc_decrypt(data):
    round_keys = _fc_expand_key128(_FC_KEY)
    previous = _FC_IV
    out = bytearray()
    for i in range(0, len(data) - 15, 16):
        block = data[i:i + 16]
        state = [b ^ k for b, k in zip(block, round_keys[10])]
        for r in range(9, 0, -1):
            state = _gl_shift_rows(state, False)
            state = [_GL_INV_SBOX[b] for b in state]
            state = [b ^ k for b, k in zip(state, round_keys[r])]
            state = _gl_inv_mix_columns(state)
        state = _gl_shift_rows(state, False)
        state = [_GL_INV_SBOX[b] for b in state]
        dec = bytes(b ^ k for b, k in zip(state, round_keys[0]))
        out += bytes(b ^ p for b, p in zip(dec, previous))
        previous = block
    return _gl_pkcs7_unpad(bytes(out))


def _fc_dec_url(enc):
    try:
        return _fc_aes128_cbc_decrypt(
            base64.b64decode(enc)).decode("utf-8", "ignore")
    except Exception:
        return ""


def _merged_fetch_fengcai():
    try:
        req = urllib.request.Request(
            _FC_URL, headers={"User-Agent": "okhttp/4.9.0",
                              "Referer": "http://pro.fengcaizb.com",
                              "Accept-Encoding": "gzip"})
        resp = urllib.request.urlopen(req, timeout=20)
        raw = resp.read(4194304)
        data = json.loads(_gl_gzip.decompress(raw).decode("utf-8"))
        types = {t.get("keyword"): t.get("title", "")
                 for t in data.get("types") or []}
        channels = []
        for c in data.get("data") or []:
            title = (c.get("title") or "").strip()
            group = types.get(c.get("ctype"), c.get("province", ""))
            if not title or title in _FC_SKIP_TITLES:
                continue
            if str(group).startswith("放映室"):
                continue
            urls = []
            for enc in c.get("urls") or []:
                u = _fc_dec_url(enc).split("$")[0].strip()
                if not u.startswith("http"):
                    continue
                if "douyin" in u:
                    continue
                if "accountinfo=" in u or "://[" in u:
                    continue
                if u not in urls:
                    urls.append(u)
            urls.sort(key=lambda u: 0 if "miguvideo" in u else 1)
            urls = urls[:6]
            if urls:
                channels.append({"name": title, "group": group,
                                 "urls": urls})
        if len(channels) >= 100:
            with _merged_lock:
                _merged_state["fengcai"] = channels
                _merged_state["fengcai_at"] = time.time()
            _merged_cache_save()
            return channels
    except Exception:
        pass
    return []


def _merged_refresh(force=False):
    with _merged_refresh_lock:
        if _merged_refreshing[0]:
            return
        _merged_refreshing[0] = True
    try:
        now = time.time()
        jobs = []
        if force or now - _merged_state["crawler_at"] > _GL_CRAWLER_TTL:
            jobs.append(_merged_fetch_crawler)
        # 咕噜目录延迟加载：启动后 _MERGED_BG_DELAY 秒内不拉目录
        # （内置快照已有完整目录，不急），先让咪咕稳稳播；
        # 快照失效、目录明显残缺时不延迟，尽快补齐。
        gulu_delayed = (_merged_started_at[0]
                        and now - _merged_started_at[0] < _MERGED_BG_DELAY
                        and len(_merged_state["gulu"]) >= 300)
        if not gulu_delayed and (
                force or now - _merged_state["gulu_at"] > _GL_GULU_TTL):
            jobs.append(_merged_fetch_gulu_retry)
        if not gulu_delayed and (
                False):
            jobs.append(_merged_fetch_fengcai)
        threads = []
        for job in jobs:
            t = _mg_threading.Thread(target=_merged_safe, args=(job,))
            t.daemon = True
            t.start()
            threads.append(t)
        for t in threads:
            t.join()
    finally:
        _merged_refreshing[0] = False


def _merged_safe(job):
    try:
        job()
    except Exception:
        pass


def _merged_fetch_gulu_retry():
    # 握手/详情偶发超时（沙箱实测首试握手 8 秒超时、重试才成）：
    # 重置会话快速重试 5 次，不等下一轮检查。
    for attempt in range(3):
        try:
            if _merged_fetch_gulu():
                return
        except Exception:
            pass
        if attempt < 2:
            time.sleep(1)


def _merged_refresh_async():
    t = _mg_threading.Thread(target=_merged_refresh)
    t.daemon = True
    t.start()


_merged_prewarmed = [False]
# 咕噜目录刷新延迟秒数：先加载咪咕，目录在后面慢慢来（快照已有）。
# 会话预热不等目录：无咪咕的台咕噜是源一，点台现签要迅速跟上，
# 会话提前备好并保持热状态，点台只剩 play 解析一步。
# 现签只在点到咕噜线（/gplay/）时触发那一个台，绝不批量预签。
_MERGED_BG_DELAY = 10
_merged_started_at = [0]
_merged_proto_warm_at = [0]
_merged_warm_scheduled = [0]


def _merged_warm_session():
    try:
        if _gl_proto_lock.acquire(timeout=10):
            try:
                proto = _merged_gulu_proto()
                if proto.session_id:
                    _merged_proto_warm_at[0] = time.time()
            finally:
                _gl_proto_lock.release()
    except Exception:
        pass


def _merged_schedule_session_warm(delay=3):
    # 名单已出、用户浏览选台的空闲期备会话，不抢点台瞬间；
    # 10 分钟内只调度一次，会话热着就不重复握手。
    now = time.time()
    if now - _merged_warm_scheduled[0] < 600:
        return
    if _merged_proto_warm_at[0] and now - _merged_proto_warm_at[0] < 600:
        return
    _merged_warm_scheduled[0] = now

    def _run():
        time.sleep(delay)
        _merged_warm_session()
    t = _mg_threading.Thread(target=_run)
    t.daemon = True
    t.start()


def _merged_prewarm():
    if _merged_prewarmed[0]:
        return
    _merged_prewarmed[0] = True
    _merged_started_at[0] = time.time()

    def _loop():
        # 本地缓存只是读文件，不占网络，立即加载让名单更新鲜；
        # 内置快照已保证冷启动首出完整名单。
        _merged_cache_load()
        # 会话先备（咪咕就绪 10 秒后，后台握手一次），
        # 目录刷新仍延迟到 10 秒，不和咪咕抢启动。
        # 快照失效（目录残缺）时目录只等 15 秒，尽快补齐不丢台。
        time.sleep(_MERGED_BG_DELAY)
        _merged_warm_session()
        _merged_refresh()
        while True:
            # 缺失时 15 秒一查快速补齐；齐了每分钟检查 TTL。
            missing = (not _merged_state["gulu"]
                       or not _merged_state["crawler"])
            time.sleep(15 if missing else 60)
            _merged_refresh()
            # 会话保持热状态：超过 10 分钟没用就在后台重新握手，
            # 不让点台瞬间才发现会话已凉、现握手拖时间。
            if time.time() - _merged_proto_warm_at[0] > 600:
                proto = _merged_state.get("proto")
                if proto is not None and proto.session_id:
                    try:
                        if _gl_proto_lock.acquire(timeout=5):
                            try:
                                proto.reset_session()
                            finally:
                                _gl_proto_lock.release()
                    except Exception:
                        pass
                _merged_warm_session()
    t = _mg_threading.Thread(target=_loop)
    t.daemon = True
    t.start()


def _merged_migu_map():
    out = {}
    for _cat, items in _MG_CHANNELS.items():
        for it in items:
            key = _merged_norm(it["name"])
            if key and key not in out:
                out[key] = it
    return out


_MERGED_REGION_KEYWORDS = (
    ("🗺️华东", ("上海", "上视", "东方财经", "法治天地", "金色学堂",
                "江苏", "泰州", "宿迁", "无锡", "江阴", "南京", "苏州",
                "山东", "济南", "枣庄", "东营", "潍坊", "日照", "德州", "泰安",
                "聊城", "滨州", "福建", "浙江", "安徽", "江西")),
    ("🗺️华北", ("太原", "大同", "山西", "内蒙古", "北京", "天津", "河北")),
    ("🗺️华南", ("海南", "广东", "中山", "南方影视", "广西", "深圳", "广州")),
    ("🗺️华中", ("湖南", "长沙", "河南", "郑州", "开封", "洛阳", "平顶山",
                "安阳", "鹤壁", "新乡", "焦作", "濮阳", "许昌", "漯河",
                "三门峡", "南阳", "商丘", "信阳", "周口", "驻马店", "济源",
                "晴彩中原", "象视界", "湖北", "武汉")),
    ("🗺️东北", ("黑龙江", "齐齐哈尔", "鹤岗", "黑河", "大兴安岭",
                "辽宁", "大连", "吉林")),
    ("🗺️西南", ("云南", "保山", "陆良", "元江", "福贡", "贡山", "沪水",
                "泸水", "易门", "绿春", "丘北", "昆明", "普洱", "麻栗坡",
                "四川", "成都", "成华", "大邑", "金牛", "简阳", "郫都",
                "浦江", "蒲江", "彭州", "青白江", "邛崃", "青羊", "双流",
                "武侯", "温江", "新都", "绵阳", "江油", "北川", "盐亭",
                "梓潼", "阿坝", "若尔盖", "内江", "资中", "德阳", "广汉",
                "凉山", "甘洛", "冕宁", "广安", "邻水", "武胜", "眉山",
                "丹棱", "遂宁", "蓬溪", "南充", "西藏", "察隅", "拉萨",
                "贵州", "黔西南", "重庆", "日喀则")),
    ("🗺️西北", ("陕西", "甘肃", "新疆", "青海", "宁夏")),
    ("🌉港澳", ("香港", "澳门")),
)


def _merged_extra_group(name):
    # 只有咪咕/咕噜有的台（爬虫没有）按台名归到对应区组，
    # 不再全堆「其它频道」排在名单最后。
    if name.upper().startswith(("CCTV", "CGTN", "CETV")):
        return "📺央视频道"
    if name in ("老故事", "中国天气", "CHC动作电影", "CHC家庭影院",
                "书画频道", "中华特产", "环球旅游", "乐家购物"):
        return "📺央视频道"
    if name == "高新电视台":
        return "🗺️西南"
    if "卫视" in name:
        return "📡卫视频道"
    for group, keywords in _MERGED_REGION_KEYWORDS:
        if any(k in name for k in keywords):
            return group
    # 明星轮播只留爬虫原组（2026-12-13 用户令），咪咕/咕噜的轮播剧场类进其它频道
    return "📺其它频道"


_FC_ONLY = False  # 单试锋彩开关：True 时合并名单只出锋彩，验完改回 False


# 台名首字拼音首字母（2026-12-13 用户令：区块内按拼音首字母排，找台方便）
_PINYIN_INITIAL = {
    "A": "安阿",
    "B": "亳保兵北巴滨璧白",
    "C": "传察崇成昌苍",
    "D": "东大德敦洞狄电第谍迪",
    "E": "峨",
    "F": "凤发放法福翡风",
    "G": "功古国广怪港甘贡贵高",
    "H": "华和哈怀杭桦欢沪河海淮湖环珲红菏衡贺辉邯鹤黄黑",
    "J": "九井劲句吉嘉建晋江津济焦简经缙荆金集靖",
    "K": "卡奎开快抗昆",
    "L": "临丽乐兰凉刘吕拉李来林柳梨泸洛溧滦漯绿老聊辽连陆龙",
    "M": "名明末梅民沐玛眉绵麻",
    "N": "内农南女宁",
    "P": "平彭普浦濮磐莆郫",
    "Q": "七丘庆强晴枪泉清渠秦衢邛青黔齐",
    "R": "人任日热荣",
    "S": "三上世书厦双商四宿山岁嵊朔松歙深生睢石绥舒苏赛遂陕",
    "T": "体台天太泰通铜",
    "W": "万威巍往文无旺武汪涡温潍王",
    "X": "信先兴徐心忻新熊玄荥萧西许象邢",
    "Y": "云优余元原央宜延易永游烟盐移营运银阳雅",
    "Z": "中之周宅张战最枣浙淄漳甄罪舟诸郑重镇长驻",
}


def _merged_sort_key(name):
    # CCTV 按数字排最前（2026-12-13 用户：第一个台不能是兵器科技），其余按拼音首字母
    if not name:
        return (9, "Z", 0, name)
    m = re.match(r"CCTV-(\d+)", name)
    if m:
        return (0, "", int(m.group(1)), name)
    if name.startswith("CCTV"):
        return (1, "", 0, name)
    if name.startswith("CGTN"):
        return (2, "", 0, name)
    first = name[0]
    if first.isascii():
        return (3, first.upper(), 0, name)
    for letter, chars in _PINYIN_INITIAL.items():
        if first in chars:
            return (3, letter, 0, name)
    return (3, "Z", 0, name)


def _merged_m3u_text(host):
    if _FC_ONLY:
        if not _merged_state["fengcai"]:
            _merged_fetch_fengcai()
        if not _merged_state["fengcai"]:
            _merged_fetch_fengcai()
        lines = ["#EXTM3U",
                 "#fengcai only=%d" % len(_merged_state["fengcai"])]
        for ch in _merged_state["fengcai"]:
            for url in ch["urls"]:
                lines.append('#EXTINF:-1 group-title="%s",%s'
                             % (ch.get("group") or "锋彩", ch["name"]))
                lines.append(url)
        return "\n".join(lines) + "\n"
    # 名单绝不等：已有数据立即出（冷启动咪咕+内置快照秒出完整名单），
    # 咕噜目录延迟 10 秒后才后台刷新，不和咪咕抢启动。
    # 名单出完后利用选台空闲期后台备咕噜会话（3 秒后），
    # 无咪咕台点咕噜源一时只剩 play 解析，迅速跟上。
    _merged_schedule_session_warm(delay=3)
    now = time.time()
    if (now - _merged_state["crawler_at"] > _GL_CRAWLER_TTL
            or now - _merged_state["gulu_at"] > _GL_GULU_TTL
            or now - _merged_state["fengcai_at"] > _FC_TTL
            or not _merged_state["crawler"]
            or not _merged_state["gulu"]):
        _merged_refresh_async()
    # 快照失效兜底：名单明显残缺时最多等 12 秒补齐，
    # 不把残缺名单交给壳缓存；正常冷启动走快照不等。
    if len(_merged_state["crawler"]) < 700 or len(_merged_state["gulu"]) < 300:
        deadline = time.time() + 12
        while time.time() < deadline:
            if (len(_merged_state["crawler"]) >= 700
                    and len(_merged_state["gulu"]) >= 300):
                break
            time.sleep(0.25)
    crawler = list(_merged_state["crawler"])
    gulu_channels = list(_merged_state["gulu"])
    fengcai_channels = list(_merged_state["fengcai"])
    migu = _merged_migu_map()
    gulu = {}
    for idx, ch in enumerate(gulu_channels):
        gulu.setdefault(_merged_norm(ch["name"]), idx)
    fengcai = {}
    for ch in fengcai_channels:
        key = _merged_norm(ch["name"])
        if key.endswith("超清") and len(key) > 4:
            key = key[:-2]
        if key:
            fengcai.setdefault(key, []).extend(
                u for u in ch["urls"] if u not in fengcai.get(key, []))
    groups = []
    channels = {}
    for group, name, logo, url in crawler:
        key = _merged_norm(name)
        if key not in channels:
            channels[key] = {"group": group, "name": name,
                             "logo": logo, "urls": []}
            if group not in groups:
                groups.append(group)
        if url not in channels[key]["urls"]:
            channels[key]["urls"].append(url)
    extras = {}
    for key, it in migu.items():
        if key not in channels and key not in extras:
            extras[key] = {"group": _merged_extra_group(it["name"]),
                           "name": it["name"], "logo": it.get("pic", ""),
                           "urls": []}
    for key, idx in gulu.items():
        if key not in channels and key not in extras:
            ch = gulu_channels[idx]
            extras[key] = {"group": _merged_extra_group(ch["name"]),
                           "name": ch["name"], "logo": "", "urls": []}
    # 锋彩独有台只补浙江本地，其余省份独有台量大且未验，不进名单。
    for ch in fengcai_channels:
        if ch.get("group") != "浙江地区":
            continue
        key = _merged_norm(ch["name"])
        if key and key not in channels and key not in extras:
            extras[key] = {"group": "🏯浙江地方", "name": ch["name"],
                           "logo": "", "urls": []}
    for ch in extras.values():
        if ch["group"] not in groups:
            groups.append(ch["group"])
    all_channels = list(channels.items()) + list(extras.items())
    # 诊断注释：壳会忽略，排查时看咕噜/爬虫是否到货。
    lines = ["#EXTM3U",
             "#merged gulu=%d crawler=%d fengcai=%d"
             % (len(gulu_channels), len(crawler),
                len(fengcai_channels))]
    for group in groups:
        group_channels = [(k, c) for k, c in all_channels
                          if c["group"] == group]
        group_channels.sort(key=lambda item: _merged_sort_key(item[1]["name"]))
        for key, ch in group_channels:
            # 最终源序：咪咕源一、咕噜现签源二、爬虫线源三起；
            # 无咪咕的台咕噜源一、爬虫源二。咕噜靠延迟加载+
            # 播放空闲期预签准备，不抢咪咕启动。
            urls = []
            if key in migu:
                urls.append("http://%s/play/%s" % (host, migu[key]["pid"]))
            if key in gulu:
                ep = gulu_channels[gulu[key]]["ep_id"]
                urls.append("http://%s/gplay/%s" % (
                    host, urllib.parse.quote(str(ep), safe="")))
            for u in fengcai.get(key, [])[:4]:
                if u not in urls and u not in ch["urls"]:
                    urls.append(u)
            for u in ch["urls"]:
                m = _HY_RELAY_RE.search(u)
                if m:
                    urls.append("http://%s/hplay/%s" % (host, m.group(1)))
                    break
            urls.extend(ch["urls"])
            if not urls:
                continue
            for url in urls:
                lines.append('#EXTINF:-1 group-title="%s",%s'
                             % (group, ch["name"]))
                lines.append(url)
    return "\n".join(lines) + "\n"


def _merged_gulu_channel(key):
    channels = _merged_state["gulu"]
    for ch in channels:
        if str(ch.get("ep_id")) == str(key):
            return ch
    try:
        idx = int(key)
    except Exception:
        return None
    if 0 <= idx < len(channels):
        return channels[idx]
    return None


def _merged_gulu_resolve(key):
    ch = _merged_gulu_channel(key)
    if not ch:
        return ""
    if ch["ep_id"].startswith("http"):
        return ch["ep_id"]
    for attempt in range(2):
        # 锁等待最多 6 秒：拿不到锁直接走兜底，不让播放器干等。
        if not _gl_proto_lock.acquire(timeout=6):
            return ""
        try:
            proto = _merged_gulu_proto()
            url = proto.play(ch["parser_id"], ch["ep_id"])
        except Exception:
            url = ""
            proto = _merged_state.get("proto")
            if proto is not None:
                proto.reset_session()
        finally:
            _gl_proto_lock.release()
        if url and url.startswith("http"):
            return url
    return ""


def _merged_crawler_fallback(name):
    key = _merged_norm(name)
    for _group, cname, _logo, url in _merged_state["crawler"]:
        if _merged_norm(cname) == key and url.startswith("http"):
            return url
    return ""


def _merged_stream_alive(url, timeout=2.5):
    """跳转前在电视本机验流：跟跳到官方播放列表拉得到才算活。

    咕噜现签地址时效约 60 秒且非单次使用，验一次不影响播放器再拉；
    家里路由到某 CDN 不通时在这里就能发现，自动换爬虫线，不转圈。
    """
    # 三态：True 活 / False 明确死（失效文本、HTTP 错误）/
    # None 验流超时（地址可能没事，播放器自己拉未必失败，
    # 不许因验流慢就拖着用户转圈或误切备胎）。
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "okhttp/4.9.0",
                          "Accept-Encoding": "gzip"})
        resp = urllib.request.urlopen(req, timeout=timeout)
        body = resp.read(2048)
        ctype = resp.headers.get("Content-Type", "")
        if resp.status == 200 and (
                b"#EXTM3U" in body or "video" in ctype
                or body[:3] == b"FLV" or body[:1] == b"\x47"):
            return True
        return False
    except urllib.error.HTTPError:
        return False
    except Exception:
        return None


# 当前台备胎预签缓存：咪咕播放空闲期后台签好，用户切到咕噜线
# 直接用；token 时效约 60 秒，缓存只留 45 秒，过期作废重签，
# 绝不给死地址。
_merged_presign_cache = {}
_MERGED_PRESIGN_TTL = 45


def _merged_gulu_resolve_verified(key):
    ch = _merged_gulu_channel(key)
    if not ch:
        return ""
    hit = _merged_presign_cache.get(str(ch.get("ep_id")))
    if hit:
        if time.time() - hit[0] < _MERGED_PRESIGN_TTL:
            return hit[1]
        _merged_presign_cache.pop(str(ch.get("ep_id")), None)
    if not _gl_play_sem.acquire(timeout=3):
        return _merged_crawler_fallback(ch.get("name", ""))
    try:
        return _merged_gulu_resolve_verified_inner(key, ch)
    finally:
        _gl_play_sem.release()


def _merged_gulu_resolve_verified_inner(key, ch):
    # 无咪咕的台咕噜是源一：走最快路径，总时限 5 秒、验流 0.8 秒，
    # 失败立刻兜底爬虫源二；有咪咕的台咕噜是源二，时限放宽些。
    is_source1 = _merged_norm(ch.get("name")) not in _merged_migu_map()
    deadline = time.time() + (5 if is_source1 else 7)
    verify_timeout = 0.8 if is_source1 else 1.2
    for _attempt in range(2):
        url = _merged_gulu_resolve(key)
        if not url:
            break
        if "nos.netease.com/cloudmusic" in url:
            # 咕噜借的账号超限时签出的是同一个超限画面文件（2026-12-13 实锤），
            # 直接判失败走爬虫兜底，不让用户对着 STOP 画面手动切源。
            break
        remain = deadline - time.time()
        if remain <= 0.5:
            # 已耗太久：直接给现签地址出画，不再验流拖时间。
            return url
        alive = _merged_stream_alive(
            url, timeout=min(verify_timeout, remain))
        if alive is not False:
            # 活或验流超时都直接出画；只有明确死才重试/兜底。
            return url
        if time.time() > deadline - 3:
            break
    # 现签失败或流在家里拉不到：自动跳同台爬虫线，用户无感。
    return _merged_crawler_fallback(ch.get("name", ""))


_merged_prep_gen = [0]


def _merged_schedule_gulu_prep(pid):
    # 咪咕点台成功后调用：不抢点台瞬间，等播放稳了（8 秒）
    # 再在后台预热咕噜会话、预签当前台的咕噜备胎线。
    # 快速换台时只保留最后停留那台的预签，旧任务自动作废。
    _merged_prep_gen[0] += 1
    gen = _merged_prep_gen[0]
    t = _mg_threading.Thread(target=_merged_gulu_prep_worker,
                              args=(gen, pid))
    t.daemon = True
    t.start()


def _merged_gulu_prep_worker(gen, pid):
    time.sleep(8)
    if gen != _merged_prep_gen[0]:
        return
    _merged_warm_session()
    if gen != _merged_prep_gen[0]:
        return
    name = ""
    for items in _MG_CHANNELS.values():
        for it in items:
            if it.get("pid") == pid:
                name = it.get("name", "")
                break
        if name:
            break
    if not name:
        return
    key = _merged_norm(name)
    ep = ""
    for ch in list(_merged_state["gulu"]):
        if _merged_norm(ch.get("name")) == key:
            ep = str(ch.get("ep_id"))
            break
    if not ep:
        return
    hit = _merged_presign_cache.get(ep)
    if hit and time.time() - hit[0] < _MERGED_PRESIGN_TTL:
        return
    try:
        url = _merged_gulu_resolve_verified(ep)
    except Exception:
        url = ""
    # 只缓存真正的咕噜现签地址（zb 路径），兜底爬虫线不冒充预签。
    if url and "/zb/" in url and gen == _merged_prep_gen[0]:
        _merged_presign_cache[ep] = (time.time(), url)


# 虎牙轮播现签：中转线地址形如 https://live.metshop.top/huya/<房间号>
_HY_RELAY_RE = re.compile(r"live\.metshop\.top/huya/(\d+)")
_HY_API = "https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid="
_HY_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


_HY_CACHE = {}
_HY_CACHE_TTL = 25


def _hy_api_stream(rid, force=False):
    """调虎牙接口取 stream，25 秒缓存防频繁调用被限。"""
    now = time.time()
    hit = _HY_CACHE.get(rid)
    if hit and not force and now - hit[0] < _HY_CACHE_TTL:
        return hit[1]
    stream = {}
    for _attempt in range(2):
        try:
            req = urllib.request.Request(
                _HY_API + rid,
                headers={"User-Agent": _HY_UA,
                         "Accept": "application/json, text/plain, */*",
                         "Accept-Language": "zh-CN,zh;q=0.9",
                         "Referer": "https://www.huya.com/" + rid})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw).get("data", {}) or {}
            stream = data.get("stream", {}) or {}
            if stream:
                break
        except Exception:
            stream = {}
    if stream:
        _HY_CACHE[rid] = (now, stream)
    return stream


def _hy_lines(stream, kind):
    lines = (stream.get(kind, {}) or {}).get("multiLine", []) or []
    out = []
    for line in lines:
        u = (line.get("url", "") or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("http://"):
            u = "https://" + u[7:]
        if u.startswith("https://"):
            out.append(u)
    return out


def _hy_fetch(url, timeout=3, limit=262144):
    req = urllib.request.Request(
        url, headers={"User-Agent": _HY_UA,
                      "Referer": "https://www.huya.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read(limit)


def _hy_hls_candidates(stream):
    return _hy_lines(stream, "hls")


def _hy_flv_candidates(stream):
    """AL 节点 https FLV 原画优先，其次接口原节点。"""
    out = []
    for u in _hy_lines(stream, "flv"):
        parts = urllib.parse.urlparse(u)
        if not parts.path.endswith(".flv"):
            continue
        al = "https://al.flv.huya.com" + parts.path
        if parts.query:
            al += "?" + parts.query
        if al not in out:
            out.append(al)
        if u not in out:
            out.append(u)
    return out


_HY_NODE_CACHE = {}


def _hy_seg_ok(playlist_url, text):
    """验最后一个分片真能拉：播放列表 200 不等于分片活。

    实测 hs 节点列表 200、分片立即 404，旧逻辑只验列表就放行，
    播放器拉不到分片转圈后自动换台。只认分片拉得到的那条线。
    """
    segs = [l.strip() for l in text.splitlines()
            if l.strip() and not l.strip().startswith("#")]
    if not segs:
        return False
    try:
        status, body = _hy_fetch(
            urllib.parse.urljoin(playlist_url, segs[-1]),
            timeout=3, limit=4096)
        return status == 200 and len(body) > 0
    except Exception:
        return False


def _hy_pick_hls(rid, stream):
    """挑分片真活的 HLS 线，好节点优先，记住好节点，返回 (url, text)。

    列表只有 1-3 个分片，轮询慢就断供；并行验触发风控全灭，只能串行、好节点排第一。
    """
    cands = _hy_hls_candidates(stream)[:2]
    hit = _HY_NODE_CACHE.get(rid)
    if hit and time.time() - hit[0] < 120:
        cands.sort(key=lambda u: 0 if urllib.parse.urlparse(u).netloc
                   == hit[1] else 1)
    for u in cands:
        try:
            status, body = _hy_fetch(u, timeout=4)
            text = body.decode("utf-8", "ignore")
            if status == 200 and "#EXTM3U" in text and ".ts" in text \
                    and _hy_seg_ok(u, text):
                _HY_NODE_CACHE[rid] = (
                    time.time(), urllib.parse.urlparse(u).netloc)
                return u, text
        except Exception:
            continue
    return "", ""


def _hy_resolve(rid, host):
    """点台现签：回退第一版 AL FLV 直跳，用户电视实测能放好长。

    HLS 代理版家里反而断流（分片窗口几秒、轮询跟不上自动换台），
    以电视实测为准：接口取 FLV 线、钉 AL 节点 https 原画、302 直跳，
    不验流不代理。取址失败回空，handler 自动跳 metshop 中转。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        return ""
    stream = _hy_api_stream(rid)
    lines = (stream.get("flv", {}) or {}).get("multiLine", []) or []
    for line in lines:
        u = (line.get("url", "") or "").strip()
        if not u:
            continue
        parts = urllib.parse.urlparse(u)
        if parts.path.endswith(".flv"):
            url = "https://al.flv.huya.com" + parts.path
            if parts.query:
                url += "?" + parts.query
            return url
    return ""


_HY_SEG_URL = {}
_HY_SEG_DATA = {}


def _hy_seg_prefetch(key, url):
    try:
        status, body = _hy_fetch(url, timeout=6, limit=8388608)
        if status == 200 and body:
            _HY_SEG_DATA[key] = (time.time(), body)
    except Exception:
        pass


def _hy_seg_serve(rid, name):
    """分片本地缓存：列表一出就预取，播放器来拿时已在本地。

    分片窗口只有几秒，播放器直拉上游常 404；本地预取抢在过期前。
    """
    key = (rid, name)
    for _ in range(30):
        hit = _HY_SEG_DATA.get(key)
        if hit:
            return hit[1]
        url = _HY_SEG_URL.get(key)
        if not url:
            return b""
        time.sleep(0.2)
    url = _HY_SEG_URL.get(key)
    if url:
        _hy_seg_prefetch(key, url)
        hit = _HY_SEG_DATA.get(key)
        if hit:
            return hit[1]
    return b""


def _hy_hls_playlist(rid, host="127.0.0.1:18977"):
    """本地代理 HLS 播放列表：现取签名列表，分片改本地缓存地址并预取。

    签名过期（403）时强制刷新接口再取一次，避免播一半断流。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        return ""
    for force in (False, True):
        stream = _hy_api_stream(rid, force=force)
        u, text = _hy_pick_hls(rid, stream)
        if u:
            out = []
            for line in text.splitlines():
                s = line.strip()
                if s and not s.startswith("#"):
                    full = urllib.parse.urljoin(u, s)
                    name = urllib.parse.urlparse(full).path.rsplit("/", 1)[-1]
                    key = (rid, name)
                    if _HY_SEG_URL.get(key) != full:
                        _HY_SEG_URL[key] = full
                        _mg_threading.Thread(
                            target=_hy_seg_prefetch, args=(key, full),
                            daemon=True).start()
                    out.append("http://%s/hseg/%s/%s" % (host, rid, name))
                elif 'URI="' in s:
                    pre, _, rest = s.partition('URI="')
                    uri, _, post = rest.partition('"')
                    out.append(pre + 'URI="'
                               + urllib.parse.urljoin(u, uri) + '"' + post)
                else:
                    out.append(line)
            # 清理旧分片缓存，只留最近的
            now = time.time()
            for k in [k for k, v in _HY_SEG_DATA.items()
                      if now - v[0] > 120]:
                _HY_SEG_DATA.pop(k, None)
                _HY_SEG_URL.pop(k, None)
            return "\n".join(out) + "\n"
    return ""


import queue as _hy_queue


class _HyFlvSplicer(object):
    """FLV tag 级拼接：时间戳单调、重叠跳过、半个 tag 丢弃。

    实测虎牙 AL FLV 每条连接先突发几秒数据再被 CDN 断开，重连
    新流起点比上一段末尾倒退约 4.8 秒（CDN 初始缓冲）。裸拼接
    时间戳倒退，播放器卡住转圈。拼接规则：
    - 只输出完整 tag，断流时半个 tag 直接丢弃；
    - 重连与上一段重叠时跳过已发过的 tag（同一时间轴，解码
      状态连续），不重复不倒退；
    - 重连出现时间空洞时重写时间戳偏移把空洞合上；
    - 输出时间戳从 0 起单调递增（每类 tag 各自单调）。
    """

    def __init__(self):
        self.buf = bytearray()
        self.header_done = False
        self.seg_first = True       # 本段第一个 media tag 待定偏移
        self.offset = None          # out_ts = in_ts + offset
        self.last_in = {}           # 上一段各类型最后 in_ts
        self.last_out = {}          # 各类型最后 out_ts
        self.seg_last_in = {}
        self.sent_any = False

    def new_segment(self):
        if self.seg_last_in:
            self.last_in = dict(self.seg_last_in)
        self.seg_last_in = {}
        self.buf = bytearray()
        self.header_done = False
        self.seg_first = True

    def feed(self, data):
        """喂入上游字节，返回可输出的完整 tag 字节列表。"""
        self.buf += data
        out = []
        if not self.header_done:
            if len(self.buf) < 13:
                return out
            if self.buf[:3] != b"FLV":
                raise ValueError("not flv")
            if not self.sent_any:
                out.append(bytes(self.buf[:13]))
            del self.buf[:13]
            self.header_done = True
        while len(self.buf) >= 11:
            t = self.buf[0]
            size = int.from_bytes(self.buf[1:4], "big")
            if t not in (8, 9, 18) or size > 10485760:
                raise ValueError("bad tag")
            total = 11 + size + 4
            if len(self.buf) < total:
                break
            tag = bytearray(self.buf[:total])
            del self.buf[:total]
            ts = int.from_bytes(tag[4:7], "big") | (tag[7] << 24)
            body = tag[11:11 + size]
            is_seq = (t == 9 and size > 1 and body[0] == 0x17
                      and body[1] == 0) or \
                     (t == 8 and size > 1 and body[0] == 0xAF
                      and body[1] == 0)
            if t == 18:
                if self.sent_any:
                    continue            # 重连的 metadata 丢弃
                self._rewrite(tag, 0)
                out.append(bytes(tag))
                continue
            if self.seg_first:
                self.seg_first = False
                prev_max = max(self.last_in.values()) \
                    if self.last_in else None
                if prev_max is None:
                    self.offset = -ts
                elif ts > prev_max:
                    # 时间空洞：偏移合上空洞，接在上一段后面
                    self.offset = max(self.last_out.values()) + 40 - ts
                # 重叠：沿用上一段 offset，下面按 last_in 跳过已发 tag
            self.seg_last_in[t] = ts
            if is_seq:
                if self.sent_any and ts <= self.last_in.get(t, -1):
                    continue            # 重叠段的序列头丢弃
                out_ts = max(self.last_out.get(t, 0), ts + self.offset)
                self._rewrite(tag, out_ts)
                out.append(bytes(tag))
                continue
            if ts <= self.last_in.get(t, -1):
                continue                # 已发过的内容，跳过
            out_ts = ts + self.offset
            if out_ts <= self.last_out.get(t, -1):
                continue                # 单调护栏
            self.last_out[t] = out_ts
            self.sent_any = True
            self._rewrite(tag, out_ts)
            out.append(bytes(tag))
        return out

    @staticmethod
    def _rewrite(tag, out_ts):
        out_ts = max(0, int(out_ts)) & 0xFFFFFFFF
        tag[4:7] = (out_ts & 0xFFFFFF).to_bytes(3, "big")
        tag[7] = (out_ts >> 24) & 0xFF


def _hy_flv_producer(rid, url, q, stop, queued):
    """后台拉上游 FLV 拼接续流，tag 进队列；断流自动重连。"""
    splicer = _HyFlvSplicer()
    fails = 0

    def put(item):
        q.put(item)
        queued[0] += len(item) if item else 0
        while queued[0] > 16777216 and not stop.is_set():
            time.sleep(0.2)             # 背压：队列超 16MB 暂停拉取

    try:
        while fails < 5 and not stop.is_set():
            got = False
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": _HY_UA,
                                  "Referer": "https://www.huya.com/"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    splicer.new_segment()
                    while not stop.is_set():
                        data = resp.read(65536)
                        if not data:
                            break
                        got = True
                        for tag in splicer.feed(data):
                            put(tag)
                            if stop.is_set():
                                break
            except Exception as exc:
                code = getattr(exc, "code", None)
                if code in (403, 404):
                    _HY_CACHE.pop(rid, None)
                    new_url = _hy_resolve(rid, "")
                    if new_url:
                        url = new_url
            if got:
                fails = 0
            else:
                fails += 1
            if not stop.is_set() and fails < 5:
                time.sleep(0.3)
    finally:
        q.put(None)


def _hy_flv_proxy(handler, rid):
    """本地 FLV 代理拼接：预缓冲后出流，上游断流后台重连续写。

    裸拼接时间戳倒退约 4.8 秒播放器必卡；拼接器做 tag 级
    重叠跳过与时间戳重写。先预缓冲约 1.5 秒媒体再出流，
    重连空档靠队列缓存垫。预缓冲失败自动跳中转线。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        handler.send_response(404)
        handler.end_headers()
        return
    url = _hy_resolve(rid, "")
    if not url:
        handler.send_response(302)
        handler.send_header("Location", _hy_fallback(rid))
        handler.end_headers()
        return
    q = _hy_queue.Queue()
    stop = _mg_threading.Event()
    queued = [0]
    _mg_threading.Thread(target=_hy_flv_producer,
                         args=(rid, url, q, stop, queued),
                         daemon=True).start()
    # 预缓冲：攒够约 1MB 或等满 6 秒；上游全死则跳中转
    pre = []
    pre_bytes = 0
    deadline = time.time() + 6
    ended = False
    while pre_bytes < 1048576 and time.time() < deadline:
        try:
            item = q.get(timeout=max(0.1, deadline - time.time()))
        except Exception:
            break
        if item is None:
            ended = True
            break
        pre.append(item)
        pre_bytes += len(item)
    if pre_bytes < 65536:
        stop.set()
        handler.send_response(302)
        handler.send_header("Location", _hy_fallback(rid))
        handler.send_header("Cache-Control", "no-cache, no-store")
        handler.end_headers()
        return
    handler.send_response(200)
    handler.send_header("Content-Type", "video/x-flv")
    handler.send_header("Cache-Control", "no-cache, no-store")
    handler.end_headers()
    try:
        for item in pre:
            handler.wfile.write(item)
            queued[0] -= len(item)
        handler.wfile.flush()
        while not ended:
            item = q.get()
            if item is None:
                break
            handler.wfile.write(item)
            queued[0] -= len(item)
            # 排空队列里现成的 tag 一起写，减少 flush 次数
            while True:
                try:
                    item = q.get_nowait()
                except Exception:
                    break
                if item is None:
                    ended = True
                    break
                handler.wfile.write(item)
                queued[0] -= len(item)
            handler.wfile.flush()
    except Exception:
        pass                            # 播放器断开，停生产者
    finally:
        stop.set()


def _hy_fallback(rid):
    rid = (rid or "").strip()
    if rid.isdigit():
        return "https://live.metshop.top/huya/" + rid
    return ""


class Spider(_BaseSpider):

    def __init__(self):
        self._cache = {}
        self._pending = []

    def getName(self):
        return '豆瓣'

    def init(self, extend=''):
        try:
            _mg_start_server()
        except Exception:
            pass

    def destroy(self):
        pass

    # ---------------- 基础请求 ----------------

    def _fetch_j(self, url):
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/120.0 Safari/537.36',
            'Referer': HOST + '/',
            'Accept': 'application/json, text/plain, */*',
        })
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.read().decode('utf-8', errors='replace')

    def _get_j_json(self, url, cache_key):
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(2):
            try:
                data = json.loads(self._fetch_j(url))
            except Exception:
                data = None
            if data:
                self._cache[cache_key] = (now, data)
                return data
            if attempt == 0:
                time.sleep(1)
        return hit[1] if hit else None

    def _frodo(self, path, start, count, extra=None, timeout=8):
        """frodo 通用拉取（带签名，失败重试一次，带缓存）。
        path 例：/v2/subject_collection/tv_hot/items、/v2/movie/hot_gaia；
        extra 是附加参数（如 recommend 的 sort/tags）。"""
        cache_key = 'frodo|%s|%s|%s|%s' % (
            path, start, count,
            sorted((extra or {}).items()))
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        for attempt in range(2):
            # 每次尝试都现算签名：签名带时间戳，旧签名重试也没用
            ts = str(int(time.time()))
            raw = 'GET&' + urllib.parse.quote('/api' + path,
                                              safe='') + '&' + ts
            sig = base64.b64encode(hmac.new(
                FRODO_SECRET.encode(), raw.encode(), hashlib.sha1).digest()
            ).decode()
            params = {'apikey': FRODO_APIKEY, '_ts': ts, '_sig': sig,
                      'start': start, 'count': count}
            if extra:
                params.update(extra)
            url = (FRODO_HOST + '/api' + path + '?' +
                   urllib.parse.urlencode(params))
            try:
                req = urllib.request.Request(url, headers={
                    # frodo 接口认客户端 UA，普通 UA 会被判 invalid_apikey
                    'User-Agent': 'api-client/1 com.douban.frodo/'
                                  '7.22.0.beta1(212) Android/29',
                    'Accept': 'application/json, text/plain, */*',
                })
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode('utf-8',
                                                          errors='replace'))
                # 错误应答（无条目字段）不算成功，更不能进缓存毒住半小时；
                # 详情应答的标志字段是 episodes_count
                if data and ('subject_collection_items' in data
                             or 'items' in data
                             or 'episodes_count' in data):
                    self._cache[cache_key] = (now, data)
                    return data
            except Exception:
                pass
            if attempt == 0:
                time.sleep(1)
        return hit[1] if hit else None

    # ---------------- 条目整理 ----------------

    @staticmethod
    def _cover(s):
        """frodo 条目的封面位置不统一：cover_url / pic.large / cover.url
        三处都可能有，挨个取第一个非空的。"""
        c = s.get('cover_url')
        if c:
            return c
        pic = s.get('pic')
        if isinstance(pic, dict):
            c = pic.get('large') or pic.get('normal')
            if c:
                return c
        cover = s.get('cover')
        if isinstance(cover, dict):
            c = cover.get('url')
            if c:
                return c
        elif isinstance(cover, str) and cover:
            return cover
        return ''

    @staticmethod
    def _vod(title, rate, cover, remarks=None):
        if remarks is None:
            remarks = '评分：' + (rate if rate else '0')
        return {
            'vod_id': 'msearch:' + title,
            'vod_name': title,
            'vod_pic': (cover + PIC_REFERER) if cover else '',
            'vod_remarks': remarks,
        }

    @staticmethod
    def _epi_remarks(epi):
        """集数信息 -> 角标：更新中的显示「更新至X集」，全集的显示「完结」"""
        epi = (epi or '').strip()
        if not epi:
            return ''
        if '集全' in epi:
            return '完结'
        return epi

    def _entry(self, s, epi_map=None):
        if not isinstance(s, dict):
            return None
        raw = s
        s = s.get('subject') or s
        title = (s.get('title') or '').strip()
        if not title:
            return None
        # 角标优先集数：条目自带 episodes_info 就用它；实时热门那两个
        # 清单不带集数，就从热播剧集借的对照表里按片名补。
        epi = raw.get('episodes_info') or s.get('episodes_info') or ''
        if not epi and epi_map:
            epi = epi_map.get(title, '')
        prog = self._epi_remarks(epi)
        rating = s.get('rating')
        v = rating.get('value') if isinstance(rating, dict) else rating
        try:
            fv = float(v)
        except (TypeError, ValueError):
            fv = 0.0
        # 有评分字段但分数是 0（新片/打分人太少，豆瓣还没公布分数）
        # 跟豆瓣自己的显示一致，写「暂无评分」；完全没评分字段的
        # （片单卡之类）不显示
        has_rating = rating is not None and v is not None
        if fv > 0:
            rate_part = '评分：' + str(v)
        elif has_rating:
            rate_part = '暂无评分'
        else:
            rate_part = ''
        # 集数进度和评分两个都显示，中间用 · 隔开
        remarks = ' · '.join(p for p in (prog, rate_part) if p)
        vod = self._vod(title, '', self._cover(s), remarks=remarks)
        if not prog:
            # 看不到更新进度的剧集（电影不走这里）：登记下来，
            # 整页建完后统一去详情核对——首播超过半年的肯定播
            # 完了、标「完结」；半年内的说不准，标总集数
            # 「共X集」；补上后仍和评分拼在一起显示。
            typ = (raw.get('type') or s.get('type') or s.get('subtype')
                   or raw.get('subtype'))
            is_tv = (typ == 'tv') or (typ is None and (
                'episodes_info' in raw or 'episodes_info' in s))
            sid = raw.get('id') or s.get('id')
            if is_tv and sid:
                yr = raw.get('year') or s.get('year')
                try:
                    yr = int(str(yr)[:4])
                except (TypeError, ValueError):
                    yr = None
                self._pending.append((str(sid), vod, yr, rate_part))
        return vod

    def _fill_totals(self):
        """给登记过的剧集核对详情：首播日期距今超过半年 -> 「完结」；
        半年内 -> 有总集数就标「共X集」；详情拉不到时退回按年份
        判断（往年的标「完结」），再不行维持原角标。"""
        pend, self._pending = self._pending, []
        if not pend:
            return
        sids, seen = [], set()
        for sid, _vod, _yr, _rp in pend:
            if sid not in seen:
                seen.add(sid)
                sids.append(sid)

        def fetch(sid):
            # 补角标是锦上添花，超时给短一点，别拖住整页出图
            d = self._frodo('/v2/tv/%s' % sid, 0, 1, timeout=4) or {}
            try:
                total = int(d.get('episodes_count') or 0)
            except (TypeError, ValueError):
                total = 0
            start = None
            for p in d.get('pubdate') or []:
                mm = re.search(r'(\d{4})-(\d{2})-(\d{2})', str(p))
                if mm:
                    try:
                        start = datetime.date(int(mm.group(1)),
                                              int(mm.group(2)),
                                              int(mm.group(3)))
                    except ValueError:
                        start = None
                    break
            return sid, (start, total)

        info = {}
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=6) as ex:
                for sid, res in ex.map(fetch, sids):
                    info[sid] = res
        except Exception:
            for sid in sids:
                k, res = fetch(sid)
                info[k] = res
        today = datetime.date.today()
        half_year = datetime.timedelta(days=183)
        for sid, vod, yr, rate_part in pend:
            start, total = info.get(sid) or (None, 0)
            prog = ''
            if start is not None:
                if today - start > half_year:
                    prog = '完结'
                elif total > 0:
                    prog = '共%d集' % total
            elif yr and yr < today.year:
                prog = '完结'
            elif total > 0:
                prog = '共%d集' % total
            if prog:
                # 集数和评分拼在一起，两个都显示
                vod['vod_remarks'] = ' · '.join(
                    p for p in (prog, rate_part) if p)

    def _epi_map(self):
        """片名 -> 集数对照表：从热播剧集前两页借，给不带集数的
        实时热门清单补角标用。带缓存，半小时才拉一次。"""
        now = time.time()
        hit = self._cache.get('epimap')
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        mp = {}

        def grab(pg):
            data = self._frodo('/v2/subject_collection/tv_hot/items',
                               (pg - 1) * PAGE_SIZE, PAGE_SIZE)
            out = {}
            for it in (data or {}).get('subject_collection_items') or []:
                sub = it.get('subject') or it
                epi = it.get('episodes_info') or sub.get('episodes_info')
                t = (sub.get('title') or '').strip()
                if t and epi:
                    out[t] = epi
            return out

        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as ex:
                for part in ex.map(grab, (1, 2)):
                    mp.update(part)
        except Exception:
            for pg in (1, 2):
                mp.update(grab(pg))
        if mp:
            self._cache['epimap'] = (now, mp)
        return mp

    def _collection(self, cid, pg, epi_map=None):
        """frodo 官方集合分页拉取，返回 (本页列表, 总数)"""
        self._pending = []
        start = (int(pg) - 1) * PAGE_SIZE
        data = self._frodo('/v2/subject_collection/%s/items' % cid,
                           start, PAGE_SIZE)
        items = (data or {}).get('subject_collection_items') or []
        total = (data or {}).get('total') or 0
        vods = []
        for it in items:
            e = self._entry(it, epi_map)
            if e:
                vods.append(e)
        self._fill_totals()
        return vods, total

    # ---------------- 各分类数据源 ----------------

    def _hot_gaia(self, pg, extend):
        """热门电影：默认（热度+全部）走 frodo hot_gaia 官方榜；
        切了排序/地区走网页 search_subjects（电影路稳定）。"""
        sort = (extend or {}).get('sort') or 'recommend'
        tag = (extend or {}).get('tag') or '热门'
        if sort == 'recommend' and tag == '热门':
            self._pending = []
            start = (int(pg) - 1) * PAGE_SIZE
            data = self._frodo('/v2/movie/hot_gaia', start, PAGE_SIZE)
            items = (data or {}).get('items') or []
            total = (data or {}).get('total') or 0
            vods = []
            for it in items:
                e = self._entry(it)
                if e:
                    vods.append(e)
            self._pending = []
            return vods, total
        start = (int(pg) - 1) * PAGE_SIZE
        url = (HOST + '/j/search_subjects?type=movie&tag=%s&sort=%s'
               '&page_limit=%d&page_start=%d'
               % (urllib.parse.quote(tag), sort, PAGE_SIZE, start))
        data = self._get_j_json(url, 'gaia|%s|%s|%s' % (tag, sort, pg))
        subjects = (data or {}).get('subjects') or []
        out = []
        for s in subjects:
            t = (s.get('title') or '').strip()
            if not t:
                continue
            rate = (s.get('rate') or '').strip()
            # 分数是 0 的跟豆瓣一致，显示「暂无评分」
            rk = ('评分：' + rate) if rate and rate not in ('0', '0.0') \
                else '暂无评分'
            out.append(self._vod(t, rate, s.get('cover', ''), remarks=rk))
        return out, 0

    def _recommend(self, kind, pg, extend):
        """电影/电视筛选：frodo recommend。选了的条件（类型/地区/平台/
        年份）拼成 tags 一起传；打开默认按热度出热门榜。"""
        extend = extend or {}
        if kind == 'movie':
            keys = ('genre', 'region', 'year')
            path = '/v2/movie/recommend'
        else:
            keys = ('form', 'genre_tv', 'genre_show', 'region',
                    'platform', 'year')
            path = '/v2/tv/recommend'
        tags = [extend[k] for k in keys if extend.get(k)]
        extra = {}
        if tags:
            extra['tags'] = ','.join(tags)
        # 打开默认热度（U）：筛选页一进来就是热门榜，不是综合推荐流；
        # 选了「综合」(T) 又带了别的条件时不传 sort，不然接口会
        # 退回推荐流把条件丢掉。
        sort = extend['sort'] if 'sort' in extend else 'U'
        if sort and not (sort == 'T' and tags):
            extra['sort'] = sort
        self._pending = []
        start = (int(pg) - 1) * PAGE_SIZE
        data = self._frodo(path, start, PAGE_SIZE, extra)
        items = (data or {}).get('items') or []
        total = (data or {}).get('total') or 0
        vods = []
        for it in items:
            e = self._entry(it)
            if e:
                vods.append(e)
        self._fill_totals()
        return vods, total

    # ---------------- 壳接口 ----------------

    def homeContent(self, filter=True):
        classes = [{'type_id': tid, 'type_name': CATE_NAME[tid]}
                   for tid in CATE_ORDER]
        # 首页：豆瓣实时热门清单（官方 20 条，电影/剧集/综艺混排，
        # 按实时热度排，豆瓣更新它就跟着更新）；这个清单不带集数，
        # 剧集的集数角标从热播剧集对照表按片名补。
        videos, _total = self._collection('subject_real_time_hotest', 1,
                                           epi_map=self._epi_map())
        return {'class': classes, 'filters': _filters(), 'list': videos}

    def homeVideoContent(self):
        return {'list': self.homeContent(False)['list']}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        extend = extend or {}
        total = 0
        if tid == 'hot_gaia':
            videos, total = self._hot_gaia(pg, extend)
        elif tid == 'tv_hot':
            tag = extend.get('tag') or '热门'
            cid = TV_HOT_COLLECTIONS.get(tag, 'tv_hot')
            videos, total = self._collection(cid, pg)
        elif tid == 'show_hot':
            tag = extend.get('tag') or '综合'
            cid = SHOW_HOT_COLLECTIONS.get(tag, 'show_hot')
            videos, total = self._collection(cid, pg)
        elif tid in ('rank_list_movie', 'rank_list_tv'):
            pairs = RANK_MOVIE if tid == 'rank_list_movie' else RANK_TV
            sel = extend.get('榜单') or ''
            if sel in dict(pairs):
                cid = dict(pairs)[sel]
            elif sel in [v for _n, v in pairs]:
                cid = sel
            else:
                cid = pairs[0][1]
            if cid == 'tv_real_time_hotest':
                # 实时热门电视清单不带集数，同样按片名补集数角标
                videos, total = self._collection(cid, pg,
                                                  epi_map=self._epi_map())
            else:
                videos, total = self._collection(cid, pg)
        elif tid in FILTER_TIDS:
            kind = 'movie' if tid == 'movie_filter' else 'tv'
            videos, total = self._recommend(kind, pg, extend)
        else:
            videos, total = self._collection('tv_hot', pg)
        if total:
            pagecount = max(1, -(-total // PAGE_SIZE))
        else:
            pagecount = 9999 if len(videos) >= PAGE_SIZE else int(pg)
        return {
            'list': videos,
            'page': int(pg),
            'pagecount': pagecount,
            'limit': PAGE_SIZE,
            'total': total if total else 999999,
        }

    def detailContent(self, ids):
        # vod_id 是 msearch:片名，壳在点击时直接转全网搜索，不走详情
        return {'list': []}

    def searchContent(self, key, quick=False, pg='1'):
        return {'list': []}

    def playerContent(self, flag, id, vipFlags=None):
        return {}

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False
