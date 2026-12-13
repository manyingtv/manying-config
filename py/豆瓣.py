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
    "c-q{(d2<v;(=Yl}96n*+Kh86wuIimP2wy-T8>3+p2<eRzir!{=dKQhQXEe)+69Klt$Y!-"
    "!Bm>6qfOkM3FhW@3yPT^YNq^n@5pGrYXqjHCXGT2ld2A5UK>o5SD=RBAE34{%eweA|s~_(9&;R*hQ7UL3?)mV*fsxZ-"
    "?d{*zwTmDA<HM3vHns9ZR{d}fr2g@tR<ghSuqh`Lr7{gZ{9pg*AcX5LAFjQ<8c7J<gf!x~KC=`_NV^G{)x{^RTVGpumN(|kN0Kvc"
    "a&~q3`}HqgL=v(d!vF42uD`moy7X-{eaQ{Lt=)KKEkBQ><lKZj?(6Ie>jDvD-"
    "c2qbzU#kSux5UVq!rw>;@Z;h*7D6rLeWhKsI_0Nw{FfwYZT=n1+9x$TX&*|2zay+z_mv!tAGEnx_G6v5Z!9v(MmwKZq0Apej82d("
    "M!Ns^VhAf-bIsobP})|_ZL>*T#F|4XeHpR$B$b--nK5ivCc;;2k<Bt;H?XHR~LUkUt9OCM+0=K*U(7HdUR|3*^~9B^O1UzsT6AsB"
    "ku;-"
    "n0?p!c4qbOX9y+|K+4MvH^BPicWYOltj)}k0MzA%2LR~`32E9xxccrZ5<<;G7)jzDrj37ISzWr0=CE})+GeI3hEh`95Nm(_xw?3k"
    "5JL5ZXq`RVy8R0wgl@PYTCe6>&+l88|3Ky_l)P!w%$<bRrQ54Ze-aSNF2dHETh`^<1cZ9E=%RdnfBoC51eAu^Nw~Urw{`0c0il|9"
    "b@KUhL`y(usxHDe@5l%<s<)4i-"
    ";wmO?jn4#KqywN=pB$tWCJ3*dU<UI+c|>9<~s>D?tRyK^_qZiN_VvtQxUaQ%DTF_zOrmRJx4&AcM)Q$M<i-"
    "jbPdVI*O#rO3j~D9lt*95da1gb`skO|n-"
    "%NQ5(#b1!*!<hVva=FUDL~&ompK*+V^1N><{5;VB{(t9RHqe{rv|4VWZGV=vV^e%S5@2hG{gs6Pkd~R9%GUUs-"
    "n^l9;=ScV3dsF3mN&Hr`&}SRu5|dfsiG-"
    "~P3}LSph7F0RP>tluWl_IlHg5dV7igowQ99vL#jXS!$E+)YA4U2@M*>|qfZuwvd#cz*r6IqT{p652v0fEaxx6IQWMXm}0b!UGb`a"
    "CiC2&l|UYB^jVXC*j(S+4V2JBw5m2<^j3yYqv<uVBMv|*t;S!gAMnJ_WHSXcY#DDnr{2~TkGXx0>X-Wx;>q-"
    "(E1WhDCr(YflPZd?s2?x$9jE_q>qYgp1yo#z5bDeW7BuhMm>G>1JTkgxqTbk*WCE-Ir<vmYfc$n!nL<oTd%IH-MHU+`8I;wFihPG"
    "fXqIMfKj|3?dux3hELO5^Vbpk)xWQA+<p-OP%!ItAAsmcwuu}&9|t`;j%^yI=0g~rlW7_mA8A{Ums_*nufKc}L8~`1UgFg^-"
    "{Jv_PE<4vB<s94JV0Yj5FQvVckBAbn|Ts9q|xb3IE1*hPk)Rc?Br;@`(yRZHS5POHop5llrWc9)J|{W;>L|{SKoZMwz3><64RxIS"
    "2`PCE?bLVL`g^W3A@PhPCBABd}6lqe_H3CN3qRhd?=%}5L5c`{PlTM76wr^d{oF8oG1m(<$apFe(A4`hu1gGg%7GblHL?>R6-"
    "F+w_{8<ZoWf)H%XGq>@*E+!W-`*6KiHO?IpAxFSO1^Bp}UVhZQ?;aO5-"
    "yr_kIPX+#1eNuZmAi6mh<W0!Bx+T_TPAa8CWuc)c}0uY!1L~WQ};*BRa(8OH3`*#F!p>y~hVkZ+skhwQ?wV@b3+-"
    ";jcptcCW?9^NbV0Gz6YxX`tD&Ev<^-"
    "9B=Um<9`n)YkDv!u6f|7Fep5W(4WTm1Ez7uJ)Xt)IS#2m|XCpV1}=1NF`@u(i0@x_H&e{Dr%u_0H5Jnxd^2Z;^j#-"
    "JK65OgAg;!9f<goxzHBT})F=H%xC}<v33fft6wSL}Ua!>%JU!r2SFXBM{O}FGB0q*GL@+96n?hD_-"
    ")Aw_l;)JAzQxJN^IPtt<D*%?O$YZbPy$yU<#gi2>1=@<3qo{5A%J(sV<#=DxM=Ux@)>C?1HrH&C1q1H$xcg}pOK-"
    "U<)I`nzlKI@0iT#CrEOUPtOp_uBBX^?W4;KtAnh!?l~Ohv(uz<UJ6!ZW0GUm4-"
    "VAY6Co4L3R(#N$cWY5dfy)nw2&HfkCJ=8m=W~b7J8M9YI>F_>rzI&l7lam4@8u&$XL;|4Nj<Txlq#pSTFt2qfu-yUD*;*Deu{wp#"
    "IyH3o3}ZGt6Ttz<GK_5boBtet;^U6N>RQ7Z+tv-"
    "?h3&FRDXtFP9dJ_`?2YR$TryzP|S`>r+nIGn#ZrF4*g|JTOKR|H*e<U2*b_RG)f=Wh@YPEEO-AQZ?w{R=7B+RSg^+XF_X*2(d$_0"
    "6wNU=`j}RrN_+6899DHdkLA0OB5-^{Jd6faCHxSq&l>wCL4cQnz!1xCG?VEdu+1GlUJl<f5(c7IH+-"
    "K8^s$WEzGKfSo2G=tRaeHNP%66%s@MIl~`-P#ZF)TOS;N^=Id-i;Jzhm#uFeL;y66bj>GUYDdf@Q>W-"
    "wsMUA(><yB$*5lg*0J7O|+v?Ys5rAXz2moqkQ+Kss3GaCj12pn(fQ`8e>od>VX^yMmu691Jnw@^*`7iA}BPn;o&3$d@A#yp14ZrR"
    "ahQ4gQ_{AB4@U|<U;zPJ}DVh*=5U%}vb^YZ7g2tvZ?%pE0t<jEBRTpXN#qX{8mn0(clFoj=ar;;DK`M9#>FqnT91#QL6_1iG&RUm"
    "llj+!$?9#E;?1k3s6#};+S8#=%b5C0@pMxldC9T|%f7w`i+xqFYb?*ULdke@UbT)YH?PEMCh^WnK)^L%pzx&-"
    "<x<D*#b;_e<Hh{CQNCwbw>)HZg&eWYUwF#Z1e*|H{k1#s!)eD^-"
    "wnNx$lGfoGok!G*t}TW?AFiKYA#i>4N~i17t~nt{3%j$zHsR`<2T}EHsHut%M}l;+JDcnX=i#r`ohK25`Oax~>uV$y>*+mfDPl3J"
    "$+-@~CqK9DK3iS9wRZDT#4700*SVM0@^2_`M&U<zR!iyJLU()*f=bPXTJI3f`tt`!;iB4E?^HK52-"
    "cIINn9nDv$*l)^*Hf((~}dh{yuBXlLyl|Pc+_oc?YLyNCEPmB#-"
    "rGVdKGHXz?S)KvvZQ@^mInD<p5K>CGeSpX74TWse+g&Eq*p3Q(`R0oK0yd3E_NF@QI{(|Y$bjtoj38LU5DY|WB~+I4T5>+ffAT(-"
    "QA%Qk}xDi+A)Xcjzz#0yjmITXDbdGi8tOURqxNjk2+dl07ub#Du<|7u<RC;7C_dDQv0w;R9xX)WC*$0(?t;e2(awRDYKBO5+*V(k"
    "|4S6(7_gIpR$t>Fh_eSa|?jNb5XP2{<Zy3uR|b%P)x#~o;xegK5&#=5uWVuu8XI)M5f*o7GFs5LsbF&r2t$zh#)Y%RTx0I2x10?m"
    "%rxn~4XdEKbjJEQWp97r=0bypdOQ)5fKyJzIxyL%3RBRV1gQ}+XKl!yqR;oAbo+am&~E52Q@mB>jl5y3PYHFxZIZzb0LPQ$w~6C-"
    "j|JdvZ*k)8a><Wchg-MNE&keEPb$qTf;vh1>#Bq4Fb3$!-"
    "3?AoXy$sj3SppCOXpaG5vRMGug)ajuS<+OZSv{{Jj>|YR|;Bwqb00{9!LLly$w4)`sS5AaU234=6n*m_N#s$HsK`nBQEd4)Uz9mk"
    "fBD7+|okiVPzJ`9GRl}OU5p(FKrgY6`@Q{=IBJPyaGrn5jaui8`eDo4;&76OU>nLA5i3z9HB|l@}6t&w>BxV3PO@07a^e@g40Zir"
    "n0OD>WsCXm63q!nAnX2h431^`o0&wSwHbwb$>-"
    "KpffSRu)&}2Z<fC!+N^93Mv7my4z_ld46+c~6&e4SBrXD45OWnKP(jJWAZZT|RAYw0UO;--rjb$b2UV=`j3;m%Qhc^}b`5jQICW-"
    "nj1?tMc>TuZx&7v|ASCL^v$?)`>e&)MZqM4WXu=i86h&i_J2T=q))W$VQkgxe%;X<I9=t=B&i4wakp`nhkApFqf2argP{uf&{X59"
    "g~_TMNr%#JZc<nN<WyWIUz(CZuCi2+He>VlD3qLE1AqGWaoyZiDEM5>$^PQeQiQR)p2XClRE1muKM|&muO%hUp6YoO7Ob(FPH@;&"
    ")6mI!A1nt{kyLNF3<6_ORRJb~c=NF*aN^y$;Cw%ZJvpOV*>`Ru>}<kf$qkFL}&`*l?d!xc$?{4f1qW&6CY?00>IAYjs!UwoT~FGJ"
    ">L$T3t1pK20Z>Dz&=l(`14w$(pN5a_vs60yS@WTI=;ww1SXlaU~A`T7qKa)2DoD?0#Hby53rR79%5`@n*B%t-"
    "m|hLjuxTxfZ7zb#E>iMKZH5dr19Zb9eR!@+7RcZ0qS=<k^$!f_LI9{nDBz2gsW~U07ZEGiFp#G<;$T2gp7#MFe5w`~a-"
    "W=dAO85CH(ewTN82h719*Ayrh@!2^fhnbCyw(1)Hh7{T<km!5bv!Ssv|J!uUfre}TVNdpN?&w1(Bzn{Siv3*`Cg1)TO(=Gt(@|D)"
    "znYE>N1O-uw-l)66<c%+`lLiEp>5f?a54;sZMw_X-XurO`HgktGe)7;-KM}gsMx~Q>?djP#8!%q;wejU2TN8$8N7B1@@-"
    "uOzN6F}Hy|w&=*fTFRT~fRE-P+tTG3zPW#e3t6JJ!oD35oMw-YbN`-"
    ";_(stgDw=ug;Myc6pbepZvVK@{Ba@>txzm{Eb*rHJ6~UZhT1?0o7HPdcJ*y)${rN){8g9I#y_4HTA;a8xdaLBLa{W*Os#lfV{5Nr"
    "6)uHjfx*Y>*4pU<-"
    "dslnicm6k9XF+d*u7}viFDx25>5xhya=mUx05PTk|*8?%X26C~Fy)t8n2wKB>F7?XpBH&}zMNC>;RgrlSCn#9cC)O}EGQ8tcNFcd"
    "h3$BxUlAjP3&XdIlFD-"
    "k5E@yhG$JW%7Oi)`gqa({lt%RNgGOO2km(aT&)KZ^^0|Gg97kSCU`=WDwTByh{X7a{;W~ov~AfZ(9E(Da9<9s!IkN=e|I_U;qBk*"
    "3$3f?t8K1SHobPKTo0wiZ7wPZ$J>b6_uQ8tGRt=iS24R`-2gogX_H7v-=xAoF_DkO{L*Y#96n_S{LV#8k5cFa<1vw=-"
    "&h(HVX*EZ5LYK&a7V}FOAK6Yin%)M})20=Ua=55dbwk-*6WN+t*8wx~-"
    "WeKDy!qK<YPVn(j?92Y}dd&ooWl4}f^TI@5ITSGQY0e3qc;-"
    "UVyR;OSq;dnTyM%ruQgrsm%UToOnoM%BIFb;G`y<Tgo8p<Z+ul}%!T;!s4~SsmKGsSB+O-"
    "#yuymBbpAFJ|z@gh#FXK#7&44O%gE0@Rr4w@qx%sTvdkt-mABh~)Eb)9wHem{d$^>VCW<5A0!5*XdiE6rZPh^c%@}Dg@v<QT6jx>"
    "+KTBkp#oF7TSaa&P>{M$%;eh%=p%&XLx%yT5l1E;?r!R;_bBID&B54J=*4`jn4YyO<_eQF4KnL$1!?@(?+f0B_!BWNV`gzFky@gU"
    "%J_u&-"
    "r^HUfFOb^}<ZNBq?xTjW>IRsI;?#ZvD!IwHxy!!FUC@J)$=YB(7Ac^RUOtob}>2q698*UvaoXetkw!1+Hr7*76ggUb+Hk<ou#Fio"
    "osloXCDccJip{@|J-}vCb7OYs=Tyt~^`2_9dD+*7-%}!}aB-"
    "$dHF3Vg!B4Py<n0ug>8#(2H}eyBA}j<_)vqy*`rUUYIF&jE#F_A47bLvuJlNL?)9|RaXt&3$pR^Tx;<e!KF4RI?Qz5Yts7WcI)D7"
    "yDdmEGhc^S={F6vQF0ef&V1dvvC^9T$+{B0l~*sN8y!aKz^4bW<lns}x#3$^8m>!OF!?vXt}fptBUhVV@~3}UOStrQWA0%Txl!r7"
    "0NMKP(%Q-"
    "uv>a`mz2PWN<bHLbUdhW9mklAiGNkCbFvPh{y><7jGj<WzjWj!_0$NP0dv~mBms>wwZ9NYk@=B$U*IiYO_$Hh0zTbHMcjP5Fop)8"
    "7wf<gmHk{Z0dKqpK@By*TqR=N>@j^sVK&Ouc8EgJ(>-"
    "Jv+^BXdHUhcg5^e5}_*Cf|APZ^zF#+OglACO!bU9NW$S}SK;vo{D7vR3cZMn^IP98KND@y_z<(l4va3uqpNn|H<NylA3rJYTOpj<"
    "|`bQFL9%_9Z?6_07$Vv*)6+o38sC&*KRj-"
    "N&ZU*+=L4ZGxGi8=Vt{%&xht+S<~?^_dqW+)Tq$bNJn@je8HRXK&Eg@H|_tpcY&wJ6eDJY+b#+w(!=v7=FCCSx(pU?xp(9GQL=I{"
    "zf=urZVLwynJPC<_*%Ja6-M(IYaDaoxqjWr(CY|g>Tj_wKppP-"
    "a=Z8Sab>?GZh2?BS>KoAss<T2N5z6giH`28$rkh5pofPTo552LC6OY3K4`t5TO`BC<ZD56{Q2zhyUw;{NqEVEY<Q_`NKW``JW&Df"
    "A_y%vK~F%nZUwV^(XMvdFYp3sg(8%4Cu9dMM+kslZskQHjSjBXA%ENIh)s#%4A{S*pZRb148@10SK7^8bSbR4njDPEvi~QS)i-"
    "JhyUXrq#S`jCjk_bkY$q`w?|+EYCzAM1Ar6`Zo`=fuauV>$(&R~zw+5>r`7nI0l<j@q!~dJI4Fo5h=tsXXlRip?F-"
    "$f!C;u~I08r|87fJm;b6EuGz$lcTFsW8{RNK;ZGRgL%)}cO5w)5{!$QSE?nOupL#(l#90A~xkmi$sr;;q#!}AE2qXdEC8Nh|&u>E"
    "Q|@$j-"
    "lbB!g2`|o|45){`ZOJCtLKoB^dr{e($NgyJ505%Eth$00BDrOqB+)+ykFkr&55ufC=#@<RjTdGWlGT=J!(HsICi>DGJ?h)7ya6nO"
    "<7yM&9NATb8r9PIb6+Nr&rD8Ay0!#vyLefd{%pQRf?4c!=Gv6oE1H|q)`VK5l15N-"
    "C#K4J=JKqPn3;hxm@fs&YiwZIVFVHL(2M02?tRM@L0(1+Dq9`FuSb$7eVvKcwfix}hv`C4NU>y+qwOA6*5s_45nQ)od{#y*8Fbpf"
    "Qq6kC+=Zfl+RA_<NpQB<-"
    "KtT0j0)l=yt$=vwT`U2h(X>IoU=l*kyL_OIvVE95F0K)x1^o~$jHj9`T1N#&1U!KV`{YkUirAlau?(590vit0=_gD1Y@(3JCzU2{"
    "KWeO^OU0sw*4w;PtYoF)<_8d<ff1+@K~w3Nf@f&Rvm)wIEa+YYk2n(xo{8BT9{taW$QO$R-IEUr_-"
    "=X=y8bdzhM$cm7LMWth{VDWw2|%CAQMLeE|$Tw3&L>M9B_SVyFlzw0gfySL9QcwyrG3WWJO+tARcsYhLh^1H(}x-auN=DlRkh-@-"
    "QhdNrvAFRS<(-"
    "(Kx1ewD3h%?A3oc=t(Tq6<t8Col<nBjEHnY;8Ac81A?QHOcJ7i7Wbd$2g;Sw0K{1wmQIQ&ETn`z9H6;4h#(1QAt_>EaC=bT6nn(`"
    "W2RZO&UNGhKS>uVdn+bHjfufNuscLb;=IJVV{%gr(znTS#>T+!u*RTA<XSP4&zgDy>rADdv;nXXFj}KgQX37W(v&B3HD<GR;>tPX"
    "q-;am>Z=v;&l6N6?A9wu0pNa(Hu9v6jzafqx;m-!sqG=?k=R==0Ph$}vm_NK^EPw`FqX@alhfMKq5abS8UqeWd^MLlz3-"
    "Iz`Edx50>UFFN3?pCtM98G`cybQp4xxpAQ(>_l$^g+)Y#3zT}_vzq9SF@;08^L?9u9>@yh2%6z+ib`N2bDXN>Izo#u`mrA}4EG7n"
    "Bo(K$9Vd0^jWg9aQ!XI8oqRQJo4AP`Q{t#_7p$fH~}P2`XVi=)18zn;pLvhwHb=O?PCa?_uV^V{NRYT~3&Q4gIN{?wGg=}9v)ITB"
    "wS?uPZY(?Ti^T!QWvhsSbt2eXS>PcBt=!+Ohiu!K_Gm?e;^)D?_WmgKAwEYvBMmk*Xlk7SGci}gu!%E+4I+d@r`>^mto6|qn{MF|"
    "bMSQ1A*jW1NccBzu7(@7lJ=8|U4F_{(3tW4M@St`pDm26Whk}+`}D%yI<etYZ?7gKH|r>4^BWM#6nM-"
    "&}SI|&HJC=fr?Ny6zIdJo6YARKr7uZ6X1U&d&+LqOc_t#S`ie21VH{7AU~Bo`<K;kw?7k8bx)0)lqC9+Qv8-"
    "$~F5exzI=))y)^E&w2j{840dk`RSIB88$>d#i>d)^vWv#{>wqa3?`8_)*fJv6fJQTC(xStTlhbdh`dbag7HJAQm(in4oj6v$pP{C"
    "SM>D$xZ?Skp$ug4kXFOGJd>!?pJ&s=bN)}q=6VAtqT-}^MK;kyLANmv4eo5*+KYGAt=M35EL-"
    "6af5`+l0<H}KJ3aoe);wG`LLMV$=-"
    "=P6&olx7Z`?S|L7cPTYIr$eSa?2eBfEE0)bP_Tj<*v2XipV!X$??C4#rUgQExvJUo@ioh2j?h1xi`!}@KEh)j<gBc3Yi;8Y5WT0%"
    "oEeE*nf{rOAl<qJ<riLvDb1Zoe*A+RkmB};nglgeaHEABnHpC2lZaXF#*F>11+RHm89=EuzjK}pHl%9Z{xEf6yOydTao6lp$wPR8"
    "DT{=82)AsP}o>(--N_~fc9CD663k-J-K82Kn+yI$n%hr}TjSK_WmB6{pPen}#-"
    "+nujV^vcmJsZktV?>+R$5kCqM#nJViMIVNip_#Zt>w3_u$8O^{zaqOGaD1mn*6lMs(Zk$v2BUYO3mo#%VhY{$C|<8Z&wF+4fpz(h"
    "j``%g8E${r+3mb3<r8^zx{{pA7Bk60ro9baEKb<0(VumW8Bj;_wPPa(8>t3UJ7Vms4xbzc(&%wf8O>M68^Dmy3>V}An^uSNmGLvB"
    "X}NGpJbGZ<7$0Ku+99ztJ_vOAkT@xSno7$<C!l&@93afxv5|cC=-?QWDx6}+M~2~8bF4O87%q&DQ1Ix;K`LeJqYf9xM8pqcd^VC-"
    "M@Dn%$ms*)&0`}<Ed@_x$3_%Hci2c34i|<;jx)oBQ;qSVvF6dyQ!q6;OplEo$_{**8a+8abaJFSF+p77N87HMDEPS|)Mmv*Z0OKU"
    "BEZDlB=WF*W#3-yW$UgxKt5bx=>h7UPwhe1tag)6y|#moEyGQ0fRT^o>$Pxj=ax&KiPC+N)o&-"
    "6n6F^(Ht|Ua>4D1hfMM25CWmc7Y@}!%rXzH?{Y<wPS}rBZnmJi5D_TNL=aaH#Vo4PT03!_01JhYmo9qs`2eI=6Vz(|i*ZB33F9Uk"
    "v3n8-oG>X|67MTUVVqyp*Mkx^6H^8JRDDd3&hOP(g%{zRFQa>f+o75oY8&oq-BWw^GjTMqCX9u!?f_oT-"
    "<GgV!WW8~$XV$%bZrxqztC(0KyAi}UVp##bEi3qX|CQx_b{FtO^EHSs(Kv$WaSUV-"
    "E>D{2QJ&7V`2CcpZ&r(#FNr)Eo<N>=?pUwy^><#dBpnOl8(nTogLqjb&y;i?aqMT8eM@DC`O;`0(Qlkd<Na0?THK`$htC;`?a{SG"
    "9`&XE%9$rJxj}sWRwj|*86Gks7aJ|YfYUu1oJYU4UOw)xk`fv4Ain-*j)<H%=O&T9_C<t*K0Cezte-OMi7$a|V|$zG_G00ut@c9D"
    "oYb?Z+m63KV4{eE0*N$=#u79^w*s+ySOY;Xd?RL{*xL+jUxL?9?V&j`$GYEI%MlIl()E5Xi!{><-"
    ">78~^tdbrGDgT)sl=oZpKY{WZOq;DA78Ul)}%txESB5p5wk8U39}-V6Sa|3qi4p$jcgDsj#zn+WKq0|E3jF&bHVLWcZfWGG1^0I-"
    "*MPav%`^?oj|@pVY-Mu-~(s1^NM9(XElk_8ORrbByk^*TCiw6XBf{JGp4uc705YqUUR)M-hLCXujwih+a1O_I=#n5C5|qfU;l2-"
    "y86fm9m@wKrgF(*!O847pgbpXETn({AV<-"
    "#Yxo{qc8WwxLs)m(FCTrO#9nhH=d4HlO(|1Ev3(HV$Q}dOqs_keUF+5B{s#Rdj&UI0;K+=nxY%e!xe-"
    "W^GjyI#?rZ!&k{b!+8?lswUiYHN`1&bikDS{#sQ1<GkocZ~e4~2|cB#i`awj35L{TCT;xh&$nasY27Ytb@Gbkty^|pnmMKK7M#0t"
    "<PR^Y`#ztdO@Q5FH)wm!#WJ@JinU?3GSR%<tA*T49(zbh??D<8<0Xr<tybtI5M<kds8I01vM9`dOA`B&DRhkcENM54{mAij1!3$5"
    "G~E{XA3k9tgI1@ev1#2uUiq2K<szVaq82!}}{Uv&IvBj1n*OqF0K#TU}t1<c;!7?CLDHq&}BN9w3?X!6kL+c1l=@SvZ)U;syG$$a"
    "^`YBuWisSL2ow~#jK^_m$Rrrh-pY4Jo55h_UHyYwiE8W34dq!=N1Um*m`?}$55tRD@z^9;T~l)AsZ@n+t-"
    "{9xm3XRUropDb#6Exagg4C>8eC&zQ+qjrH9kk0HAhe!6oBgR4Mh%w9@F;0QQ#S?j@K#8f7<CU?|RB3#Wf=36(^GAnLg`-"
    "2m%+aA!bPAp}j*cFzrJA|su#sWMjZ@9kV1^nl9LkQ54pZYs$~as+glP*(;Sf-"
    "V^z`^BtB)1x`D3GE^>87TlMAPrGccb!HmcKS=>3y2Wb=m$r<=z{4$?<Ql=|=>#ynn7&z!c~FxJe~kB%IthYJXQbPWAIkvlqqkc{J"
    "Sc<^*#d?=+4kEZhDSzPG054BBcj1Q*rDdQBI8p*LoM}}+TgC~qsQ#Zy?`%@!_3P%TX^x>k7UyutY;IYyCw9=rEJWf@I4~)ZOBcBz"
    "<&J2s_`}7z*)Hn{s-"
    "1rDp8#p}n`N;6GW3=neMB>rvx_FX~E}kTAM0Ccf$HWijdH(g*%MktOKF`MOeqbZ~Cm~HVu>&z7h1?4vDIh0C@ZC^id(Gm_&a5sk^"
    "i!o+k&Z3XphoznVgZ8>gK$i2wDA2TmhUa%Tm5^s_4glrot(T7Taw>jM8DR)_`~|<*M4oqa>RkQ^SD^R0u{Tiy54LyTy@n~e`*(>p"
    "8wT)e0!@F)p?#~>x%tuDqraxg|Gi@>kv12;jD+gd-C_%*Ij28gWJY;&+%9Ld3M)n`q0W^=vP@Bi^qFl5mTQavD8{O=hnY?;XZvDE"
    "j7mO5(<aA<`J()OpiSx>=4-)wdSuQt#;l}iz76yXCCo{#*quHcW&g&oaf87-VW-"
    "98UH?+^~}xeKRbK^8Ch8GdB#u;1dwRjhJq7y0>G~OV8-"
    "ObL$Z;%v%E2PzDo@N6uAbt_?YjDQRLWDF|3a}nuw{v0(md`$LN!IoFc8Y5XV~gG~>zbOOHmAaIOS!2^JL}N3|X=w`RXzfBB?$AHQ"
    "knjf~sLf7WJmcfNJ&4d&{+ptboNU++N;#fUz2tpR-T%Zyil>Jwj%Bj)Slb$8E~hs1oho^<O2U)JxMQZL`d-"
    "@K1!M!IA*t=QBjtE$;GcDt+wSJl*-Wf?>7sH}kk!_h#5H0lQ5-owE;fC-"
    "!)fE2^fEZ{{tk(M}41u9Kzw8}tEk!V#>WRVdVmK9l*Pf!U)R%lMq1X@i?3Z?M8s;Vpn(rJwrd0A1qY<&0kCBvx1f~P6g?2L8(Wnf"
    "b((>RrqG#ceX1>e~rPy@w6wv;GnYF64bGM#G~!?4iznz6XNBTAnEfd)o!=vL5B6p8fz&8^U3ZYqU@vz3IUnbfNp)n-"
    "el*|fx~9Ha0G!%4KDaIz{$D$OEQ;}m6pV*wN(PxBm*8J-"
    "4`#?m|#HHlM|v`BlD8uC0V3J|afQH4MOEC2v9jI2q53Pk}aG17A&@lZobtx_}qqL5|<75x)R6M-"
    "y2jZV`tKvLMc<0*D;yS_;T@^O{=-"
    "&61(r{(<K@GfsXKTXhCpm8$GGO{SiJi`K7WCexNu<_zJMul)dloUzgIhvs<kr5e1hN2{}nv6mfn&T+m+gT_gzmKL8q6BF{lm$7>X"
    "pE?`0;MvNieF!Xv`Rw`bykyjL1GnN;&?$}>{@qLfGW+Q{!^5w#qVeL`o(ppU;jSB{#YuM{v%quoZGOhU!S|LZ4B%-2WW-"
    "i)08BmMro2H3Nq>sFQ}9%bE>8eP!x-2fFh!Wlc7;FA**Q;?g+=TGL-"
    "x$6vc`ON<z{}OF*GiG*@{vAECtI$RMrIJVm2_fLCzH%Df8Fnj~`oQXFJhS^;QMDM$(UZhPCkritBJvVSkZhgvfH3ijnIalJ+(Thy"
    "ykgwq%X-"
    "NV2#9Ds2Lw%wGVjA++QVL73@ra0Ej=kA;yq{7B+%KC$cT|^91Rf2#a47!J2(mdPOUiQ)yG(BTC<>Gzo`SZ8}$Kp1TzaJ&?5b$2?D"
    "8t0IqpOR{t@)R`;hfU3o3cD-"
    "{qlofykkpQ$s<+v&la6L)2KG2NwA$P`lQ*^HTAu4Qt+ixCvnY8hCVtvTpKG4H^v8tn`0w~^zorFIyHE_K5S$fV<Q<bTsYNCjf_#7"
    "bvna?V=&cJm{fCkvreZmY^d2WINVGPrLw7^F=}{3&yN`=&}X03$C^qlRTwvp4yJO$Cn-dG9N{C3Mn|p9&P%W;^k+>P6075<MN>L6"
    "o_`-g2@E@5eG@jp2{@U$R?OgOMm*TN$@9PU2J(KJ9B7T6Ew+C6HQ3Y<uxsj7BTM(jsyj~MW8Z&%f&S>L*VfZ>!9pxS-Aqn5CFfFn"
    "Ge7ARWz&Ec0S#D|;susx@trhVHME~J<*d3FiZo3zA6H7~d%#lyh5jXAyJ<#ut$2?e4xA3>=UYp^_cDs;yLy&n;`N<V#6q-"
    "qcVl+JNkIFgzX|xMlf_I!DrN{ex4QVv`dp7z1#xOrV|1_o9HV&I0iidePtFU*?Op#l{zoqm|Dra35@>_3{eqm`?uNgfl_oL6e@B0"
    "-A95jCa{Da)@b%VV)|DmOWENYq`o-"
    "<Nb}GaRZ{2&+trxBnt_1yL5@jS`T5lG7cISy%LDK%T?*87o_xNCUT<G`BB{FDfE!=+Zfl@zsnnaEk(up^>df`>d7BjlHbDz9-"
    "j_;9S1goHeNMcqnt~C3}@x6C0km1q=>-?9!3>-"
    "c~)~I%@o9~rb)Zpz3&#<iv>+iG3;p~NDPRi<4iA13NXBD9?yTveY{E++Jx_GS@jy0{QU|UTf&s|{_F40|N86wm9*6gKTc-FH;h0y"
    ";BV`lcB+uYNQxwAbjMAb^QBj^3mLG~ko{b)b^(LoM>-6!Br_8<Ic-"
    "@%U#G9T?f^wB=h{x|y$*q<EuNaXEL4t=zr|4&RNiXZJ~@JHhQkM<4zkN4O5_b8_box8WPF}u*EtL4r6gj(Q!^9rB9yTL42j8A@Ee"
    "KXUOxu`ZsoYn|Nc4?)l13EcX&DlxKt$jg!ksd?y94%5T4FT{JSJI*gIS65bQXs`KGz}S*XC#@E6^Vvo8VVeviX31QR6<gDRS{J!E"
    "v5xphKj;-A}v8W&8Z@QEO>8nico_2MQgSvb`7KoMwVpJ-wj?)?>?TYPFDWo{qqgv`0_{V(aY|5;aqWrXiKQSTq5T0+TU}lOV@i5q"
    "LD2&s>IIdZt#2WJq%1%eS6uu+*1&*Amdw%lk?jJj@|Gw`_Ama!>xlQvCTb&;8}_V$m~PbW9}i(a2y4>1kXc8rqUuKPz;lnBr#3Nf"
    "=X#hT7f*9R&ezz`j$@1Ji~}G!?O|)Bo?X)Bl9B10#56)`6N+Z6<H=C7jrjwMQGjg2Vo^N;e!Kdj-"
    "t`%umIm&?pcd@fL3dPNeC1L1W{pmiIo^erDXxqGDj(Cfk|^biwj64F3ky0kT|Ha3gCDpon|#o;Au83QR>z^r*WH4mRT-"
    "l;w9&Ig=b*#+_^7MjMJqLSj{T2vdn#E7Rct_cWXE1yHA<mZ%Np!%(WJJ@+$IZ4W6nJGh1Bjm06>6!GEvJ!Zjm=quDLXaAwX<kxx-"
    "FIWHKmd;T2FZdtz1?gehPEM2$0>nR_D{3Trj{|Zhd#fRvZy<*~x_^zt$=zj1sV=yG!hwBR~nly#h?WU}gJA<TboNWhpy@c5txBva"
    "*T5I-7Yxe&7^3&FL_-"
    "L_p{a5tk#&7fP*TK!rLw^OWV(OEnWM#56pd(4y4}n1jzyQS7#cOEN#)P8<E~tSQXRVdj*5xa48wi=82Hv}}{_e-ty|`VbMJfpK$J"
    "?zZ|6Kp}dF(cVpk7~nWIg%~Svzt>D2f6^E@A-"
    "U#@nx2i;rS8kj0NC2EeV|_{w^6ZFTWYOhl0mYT(+HZ(DPJ#eqZ748;a2_TNjbe?E;NK0vV|D+CV6H}|baf5h!969k9zVk<wzRu?{"
    "S&dsha&BX02A2>sP{2d|2h7$uv_ABen+t>yssCDb}m%C`45TtkOFPE$r=i=!d5CiR1>+J8=`Q_NM3mVzA<=@x7c@|gixFF-a_U%`"
    "zZ_mZDeKbW06of&8+q(Nl>-"
    "J*@4*4+~cP>PLHW~w{jf^0ONQ~_@@b=RGyLc7Z_|?U`xRHPUxw?3E{pG{8w^uvX*}9?&K*UGiHy=dh1xgfzcqjnUNl4*~YnddVsX"
    "gfD0lUIbm$Czjlr`{etnG_z)rMmDqFa~o`?G-_Tp^QGDwXNvbhb1g&;p=Dis8EfDms~jqHN+@6Yy=9Dhq(Dh-yOOL?*#7ES-"
    ">P2_~4dA}~-<L|*bajUS8YRIOY|N=36;OsX22ENYcKJcR^qZ>9~}yK2lw`}cjc?|{!o_C6c;(SGWqgChQX|Nf5-"
    "+F$n{uy@|5j{*h^Kj<8G-V6&OfpaEF7UZO&id-"
    "F2&pM^v&5Syrn8+;x!JTg1{%PaJgTPLAb+t;ZUavKE*WD_<vc5UD_RICo4td9xXJuMpIGB(H8YCE1;}a6i$O%@(N1Rj{Qk+OQwl0"
    "3V#;&#W%hqA8z$w7dB2V))<l{lO=X)p$>i5RkAAC@{8rWhba$q<06~`RzpnzCk=_vfQM=Ps;|KQva*#$lf#^1Pi%l{Ii>8zQpBn?"
    "AWoO6bI0P@-"
    "#nPH(6WZxS_b_e{Erk$fTRe#NS{nUCoL#R0bxySKPJSrRr(H<*X3)WwKwf^*37h}anO=|1%IqUo%5tAAKo|Xi_Cgij#Cm4lR5@MR"
    "C6N0EIG%sm9?|1LJpQ&^!UH3-"
    "PFv3mb)yLM;H$H*2QMQ4Na&hO0*9lciXNzWKV!$r`)T@)GOKEnmR%CY@9yS<WCS4AO8E)1bcFxVJZdLA{scJUs1Uld|38O@5l(F3"
    ")5oCW^gj=SKn_v6ezot={PSi{^Q<M5+LBnU9w>UycVx7zBKdG4~HPg&a7WYb!qh(cL(VvP+0h#3`fudP40eFfLX&#`Znx$F6zBi<"
    "1es=7nR#vofWpA40WR(LVqe37`Ea0IkYbr-+io|K6O#N4B_wKb>DMYt8)STNvjbDnJ#GErBtE1iG)ul_;<J-"
    ";x@6;N{kvQN&H2vw_t*f?rpS=wNCwJvq*y-"
    "UeuO^RXYtLvjNE>qxW6kJB7H=wM%>hNP;w2P)Rs*8QFi@lgNHD)wmlp7?Ll^G0?sa<EO<7LEq@>FomozXy2<}CfSf4bdq8{KE{q<"
    "mD*6#!i#BUu4=r@jig+0RNKqz{Mqu2#n$lTia{_e)yE5DmSk)k_0mMH#CZz?*9(CGn=$wi6J&twINkLx>D*ihV>$A@@)rXqgBgLj"
    "^tV7Wbb<KOn*Y7@gljphimuR1x%d`6F)*f)8+ZVa6`Ud!-"
    "InHnbX7;K(CS7HV6JZPMx3;RAT7)NrSmL`s$kd0%93gu7B#xUJ1z_KY3FkSoks`YlMza}7U)N7#zAc`qcP=>;fQ9%5r5DUF8lL5h"
    "V7~IRE-=;0y1fku+Pe;vOA)O;Eg_cr^3ZErTH+*jQjkwv7iHa2*V830l9l-dmN-"
    "s7Y8HfBGFde(Q2RB0M>sPO~7MA_a4PsQiS=1`HE877p{sNHrsoX%NSu-"
    "Z=9_|MI=WhH@>>Gd75H^9YN`x_k@0}T$<dCz3U9$UE+z(20r3Z$onBgIi!_IqFy-Rit5_Zn@WBp)fG{TL`(v8;a{nh2~-"
    "RxX1x|up!>e_kmTD{Wn_rSh+v3Bu-4;VJR5W$H|Qh<JsDhaNax?Q-"
    ">pQCU5UTb2IuK{WMk)eR+nrJH4b4@ODcIO(>v;La<h7z4jeD@<R*Ij(pU(WePCX#jQ$<OQW?u6g`TQl(a2)(-"
    "P`W*Na>=xvEOW%Yw)BG>j&LH#Z*FYFGHbDvN5VU`Bcg-&QyLRtk=%qnqv3zbqS3|7T%dfZmHUEo=D)pj~EE<ieoI&NxMl-"
    "1>+ZPmZKoDq=f`Y(Mkb<npcy46kMULkf0kkh=Vg-"
    ">CIS{ZDGCN~E{ULDnu{=#BF+Mhl$wFglyOhYey;CVDBd0?I`uN<&?cfWpx{s8e%vo37g<OBA+d`4_nuHG~Y~3PHi3%&JVp^32iDA"
    ";Rlm;x6DLRd%i3Ek+{4iJh>-FX3P*auA6n)aUkI?Z`%GCkqqxK(3Q!NohNb6TFtlgOJuYoUB!hPD-"
    "!c5<zm#GLp8ozwKdH+Vgcos|HJU3S6tQWuad-"
    "06u=hJi6%IiM&Q;moWm#%Nz{VHO~YBq7o&fZ;v3`1}4u62j&11qra1N4)$eL~|O{+d1aZQ%KjElFez14aC%ZHEj4JGE*=xW94lyU"
    "+=P9a<VBAz%j37!FKj^VKaUIX%^E>H${fo7O9=D)<?vr$6?tC#GIE%!nL<&C(lHRJ5X^6)VnF)ux8cm%e38OXbN-"
    "St=B?3H&!TO?C#NQa`CFWv#L|tpZV!6iHK|AZiSw;Ul1eEJ-XQuo8pTr}{{?pzRgl;2}}i7qH>~>I$+EYd2n@_{zFE--no|sG5~<"
    "JNWu5>+%nMWZ9IXSgw6}A93m<%SI)#mkaaO)0sZ9tVmHTtzXX}HR~hGnjXb+b@65E#TR{KnQug~Y^OQ;$5L-bj-"
    "{OyKqhE?X36I!@Gf%$%?3&4!~14hm+UeI3A-Jy0rsz_5t(C$_4><)*0W2v)OzvT-kB=tN}YhIlPz%y{QKD7Izgtqe~I~sq(UG&SC"
    "T1h;F`Vm0*X<?()_p2w-y)s(fE9Wpz#6Ek9Wb&)WS_Da+a5$^e-"
    "Z)OcT_t?Z&n?zC`EtdB2w`op7^iCiBhm<`ZDGd`TVnbTGmn3&!-8K8Z4<C{|$-6vHVA2EuegmKZjnagwSqX-"
    "3s3K61;!uIF>B+Ll8}u_BE_!M3}kf@X1AD)SXdPWxe6m+*^z=<8OwZS-~yO^ZQWIZ<#mvofues;ZRFCZ|zokN(^&8`%7-"
    "fvQ?A$dzevqT{N3NtH^Kz0}A1PwbVdYIZV&vAd)?CS$g1#(o*07>xNY7_Z%5u%7;9Ek#9KrqL`qYEe#C>`@dbk)r`62$G^QP-JA5"
    ";Z+UDA}7mu2Q2a*1dsp57tc1nTy$^m;<gwy)cL7;QrBcVL$c$oJzdRY27up=%O_3r&(-"
    "(ADTIgf?20>DiR6?sVsrAFH=#UmI2waX>+R3}w~rb%JK^TT<H)g*(^w_qbmgHPTX-"
    "i#NLT6=#WZzfbYt`JE=|FmsaMQ$q0%&a=3)l0*|VL}h|j9Ec)s;wp}k*e`_{zb!-"
    "g84xg}?2J^Fop{<WXNm7vc(^{mJV9M2&C2#5mYAq(7TV1Pap0E7O{uJ*&f+xcL?iGm0yYWwp>N%L%R?S8Y|&3Qk~@E__I3+NkMRy"
    "BW}c#xHRGjN847|LK?ek(lSSSoyp_s8?eKcN<B*-"
    "ihsSSW=x&#CF{Y+hMHOJA~7&F8T+c4q9+k42?fk7}bEG^&ldteRn6_9<Elhs$Kb;A|frFD^IdTyLqmJ8fi<uZs_YO={(wW@M%Ipj"
    "Y++L8P&ABX!R0RT<<_vN99|O_miZ&C()8rx~85XdcQ`x|_y?_R!RFhX4F|{(SxMJLIpTc+$5zoK8Y6iRKB49w4suvUfrTU`W-"
    "?PGF}lb#?JdYvE?=1tB&h!}cw$2!I4pkgIRst}f07J7^)Zy*!1Y&p4~c?4^yjSGr;qW?1|sg`9|>8(AWFm8N2OEY|s#8$Vp=ic>u"
    "wkJF>ytt<EYyJKS3D~*sEhqi|?yAXE0O_z)tQ_+lXzC)9z-;9-JB;(fHw_$ZGPI+{;xVbxmN7Qz7LpDg-z;|!-eMix(o6$Y8-"
    "o4!g#`R_t+iN#l56|_RZ9Y#jf~$*9`pwvg7BtSUKVRv4kJFKi*WdNO_6p5Xg`me@uV4OWAY+b7LI`mUG5V9*14M?V@!}K`qqokU#"
    "Ru&JyV5A}y26%{PWGT)s5EwXUTE2q(`kW)q6i_)Fpv^Oft5Lp5oJjdS(cRsw6p|S{Cu#GRv3xbB#~BWl~Y8XP4m2}v^`c_x>;BM3"
    "pX)#)6DnMwgd>Z>DH5L!L6&+YROt%S2D=ebvCvs0c>8=Gcr9edS>MGW`$zd07dZ;XsMQIl-NKiaA_{h$TXK0WtD-"
    "buQCq=nH5=CVkurz2k=dhye5bgF9{4_RDq{88A>qCiTG7vA-avoOW8R0IJk|KVkKkfh8);N8oAQ~D=7eI3Zns8rg)hFD0T!g%~J|"
    "JAWLbE)}TxSG?bKrTF0uqz>26-"
    "JS|gff<Th3myg5l3$=3$crlc45)WTeVK?t^YUK1LIKEiP*d6dNAG}W|aLwQoxI5Y5JAz&;^n;xqv8G-"
    ")zy95vb@frG)Iee?mn;@`q}u^cvn<1LB2P1bqUl~Z*sdz--INpmVIFF^Fn}WhsWMQIirKX0U(H3t0W1HMg3FSVQ%bo|v9-"
    "Qf$d(fJ>)@N_pnYD-{vM#12Q4gNg=9$4>`C`-b@A@n)t_3=JC6*OlZJ|-"
    "*iyEgJ2}WsAB};4+YFOw3GvpmYSFY0z5|X%0q{UZZ5r_!0|YwB!K9F6g*_-j5Lj24Hq~93_D-"
    "%ob>|$49~nA{e)(3NQ(!lkMi#pR=wIv}g&QS8y0_logF8NYi+50_)TE(p4L))jV`2bKNSftFQ^S?6TQHve-"
    "6)uLu@df+Ts5;r%`}sl&iAh;aaz_4m9EbrqTn`$cGV}ZzoUtnW?80ytAX`wv8EN{wyzU77;?KbON9zlWeTnDf<i$}0W!-"
    "$nuh{IGb+vTo26MmP+4At$S0tE+k;eb{YuC^JZ7b=Nrj|YEmAxu+Ko~(Wt>PUlo<5Kgg{XtIh!4Q_DKWP^+p|a7N_}f4%yk(r6b`"
    "k-"
    "^Rt5Hk{8bp|}9J*xsKj7HtWRog6zd0U0I=(@Agoq}MpW%5oa;$faay7O<+KNGdM_Rbo{jsiN)h=rx6IZ%(@#FnZ+Vr>Ft#16Eae0"
    ")Ml&Qm$$rYidTDF!NbObAGOxT6w~Bj@3`#VsJFV0>fyMrU?@A>sXDaxU>S0tB1Y<HLyE(mVL6d!CHnqmP~b0t>PMhPE`X8g&YG(v"
    "pr^-lXyNYGWHHT^0O(G_Np2aqfus;tzub9O0%p&X%fvS$lHhbN^Jo!Xs9?fEp4?*q-"
    "YHd6|ZU`=Gf;%ezckQSzThXh_d*wH;Zp)jD3$&@`x*w<QN>SIGI<9BbdfffD9i8uyyaT^>iiVY(X+p&&yIlaa|phmz#RhF-"
    "#=>lRdTlRs^4kdS-NdYodmt;X0K_w4Kx5Q-"
    "AWLy;ZOoP4uD6uozMXw;SwK(+K6ae)+=I;St|u#VBn1<DP`%Cll3DWiRsmQCKTz_*rj3pedS*!HSSm{}JEI@u~LRqOIpMtBYr?tM"
    "dVejoa<D!;bCzZ~Mmqzygri{JTyQD<CtUmT5W7P!w8ys5B=t3Xp)NQplZ<<V_RHbJQSxfT3bH(CoE^Dx0QgN>w4pt1{$NNCUvLP~"
    "(-fqDefr*+OnV&BA>`mo4<WsRG{$8hi%dhJAAj-"
    "%{sYgVB8Ih}`g18pww#IR|j#VoescsVTdG$wH>RbQX&f&gxm5sB_G~7}T4`PLAisN5{nBljA@-"
    "vrilz*$0mp2dN{*FmuE>1r8Ta<dp&?rcRDm#zs^4;c9qva6Er>C{;K*G|U_wIz^}8Y2)bV!CI=BYYrP3cHB7CObuqJ;liQp_~<Y-"
    "ZlsLE#Y333pcD=Pbx2Q-"
    "kFxq$p`JfBDpn5{QaQPBnmGgWxnpMz)z8rTCuPXy&%k;~Eu1Qh<HxQ?6gJgFJVu7=!`X45;>Wm0kHZwA9UeSh9~=FQ88eQf-"
    "^0xC&}n^a<aBm?<ajMLs3Sh7^~1$salDYq4;#mu!_9m)h59yToIrn<%8reER!=pR=6K;Cof<@~X`U*m&ST%z@lVG@X;f?;85yglP"
    "BOK_MI@{2xUMv*+TpxtjGZ|=D8m!^V<Y?iG4N?>@Z|8ZV>Cx~G5in+NuI~6C7|FQ_nOb}NVohVJzpmFhSOYdUgh6dJK)g+ZS5FAq"
    "dSsgjt;8XRN-)8d=QO1`hI+9m_0f;%nlp-"
    "8e<TR_|Wkh){f!kej_z<usJq5RvU(6sIAB8;gLhe82pSG9~{q)7f$EK2Nm=;W8G=Tfs<!OqqJlFf!{4V+r_i^ahbB2oSsy+tReEL"
    "D%03yoM2gory{)yAJuC%O|ynVRu=!4%uf2|OkmJS{ZMFHv=8Z{KN!)Y)PUl`99b&(kp2#@#p^yt@DzLIx%%dT`<A9|9Wy1|F?;x{"
    "b>~UgrIsRx{9ok!h#|(tCm8N}t?|V|)<nwxA81WR51E_RWVkV&N3#~K135J7_krQ&XJ|H`2GZzpF*S4wB5ObmkK_QdFidLjAo@P9"
    "r<(iN)W~>Y7#;*i2S0=3#_@vE1li${aXmGPS~8f*rUsAGDbyxJ%Z?eS|Hg@2s;L)JgQ}52>lnsATwrsm0ZKAGTuEgaaKzYGPz|ba"
    "xNxY6EJxuCOzBE4H9bCbN*vzz54_Hd9U)t1e1<E0onZl9XL!PO#$nPv5jFG6|FLROK<3>TA7b;`Arbu>pv#BEnlvO<$47=e3(WBL"
    "0#is0A%z<H3@s$50CGbbM@ROd#R9n`@H03(f_@{X0=pP^fjK&KC^rTV8RH|L)l$Z|ada@l9335_h6fMlQpP^ys*GochsJZLPu;s8"
    "hspH9f5_~c!O#kT>@o`6_XuM9@*(@{<_23<Q9nRYy<HY|x4lxuWfbA-"
    "2v`T1xH{Nzm3=QZ&Ib#dca}~<8VQHq1N_!UuFLyocJO_B)$`6vN${zHWdJJ*v?vNZO|hIH(tJeB>W}|#Y`d9F+l}mWZoDv#Vubz1"
    "@Zi3BYH)w{=+HrSY!rQ3IF4xa{4hM#93H~9n_`9s$Kd$T;oQ-YTy40SLBI9vQDn!FO*c|Q2Wb>L7{i5Ajj`@+_hG^q!DqN4<_(AE"
    "4U9E!e2#{9J#T!lA{HCmV1jgM1QUYE$@V-"
    "seU8I+??m}w{aa4NQ;n^O*c@ZVje|_8FxE^#H1P)299jWu!^T1M{psu&nvSW_Lns&@!xOPKKKdCoRzNFk^B_ny52N;?_K%*(qlro"
    "3iJ2Nf?QI^ckDcs#A`X!*mKUG5=6>kY+Tw@xZ#ne)s4f4wFx)^k6OI|fEE;~88a$jGAIY%8%|l2TkV7<jus%L=3OPmg(8E;oRC9c"
    "AANHr~M@NvYg~KpaIIWKxV_?k4p}$j+51q5~K-~`gP}f5rVbUmUgE`VX&DYmA-gvG9G5^g|G|kjz0&fHjC>q-"
    "Fk^RX3&Y>Xc1o{)FZ9Zehn%GW!MjahGkxz~6YuG88kzsax5YaUAx#8w%eR%W~K!aL4Ix^fCD||*DMM^U~cp3#+T_*4jk3}!e{$m!"
    "c7!WIlK&TkjyFXCeX8riZ#&><V7a*5c)bKpR^ZVALtHGCriAfw9K*%Kl1NT5=>M}AEfB<$})6>+evbtO7yVmOWwjbjx{5}Vpx=I{"
    "Xi<wOLh&udiHCli9q#rtzA=yLpJ0{dk2Mg(DIJ-X|uAg5)JzJaktq<%f8Im2+z71dG=sCjlX8*cm=YQ1&zFXBPxnG&_-"
    "~V+s;Mk;*Z*O4h#m?=_rjgC7ea777DcO4qebF|~{$O3YWnFm}4pq_Xq!R2BF$NaEccKG)<d9GD;vSKrnD&!k0VNt+cxzW*v}PX%%"
    "1+oJJH>V3n$zQtr>c{c-"
    "GS~ms=xAF{LVT*Pl9La)x1PLZF<6WDkEs9${Yg$CyGGiHXpt0D<^*$&n;WepZgd|527q(aiKo+KBf~O7VGU_>nm?yIBFi>?H5@1L"
    "x8noR@J5mkZ_0ZUkR>bfgL?o@N-XqOpIRC9zm_|FIw|AT5p4|Y~3ujDC4uxMXlmfywcRQzyaz5emJn-"
    "E7%^)hFMa3z}yAM;ARqN>L#e)9UmT0`&N%#0VVIfPmOFeWSCy9E`Ev2Z(b|}y_hgn(d`1D$#TZ77k0gyAVi!>-"
    "r)@_Z&mtsa8V`GlpD#ZsdO42+}R^KyCMTS38I!ufAGMYAt=%R@+TLb&%vPZ#ySLKjcwOayEbmZ@waHmSokPQMEh+5!uETYp@_!Y1"
    "Z3b&5*ptU>$;gEoW)MEC`Q(`nbwcK7i)BNGhkjtCMPrqa2WRMg+U{ar#S(`e$`SK`MMIpaO3Uujg>i^HSoK60wzT<iOffmX8h`3p"
    "x+h(zGG+SHUhqO$7d_S+XCNljcNhk&lZqYG%_O3gd3x6vAXU`41t6ZkT>6LdF%Z;1Fk4dGL7snTf;u%AI132ov_Q&J&vDQB8gFYM"
    "s?zeG~{`fLh%I8(12xFG0-"
    "x$madU=%V(v@MpY^T(&&{Ox`I!GRV4!C*1eUmyGXnuYLE!N_562y#aK9MXRxu`n9fjYvOtLpuj0^<5-"
    "45(yTU6tj$3_mZ>yR*5E)IgEodWKtw>q7UcRpsQGc4do013?b?d>;Yd02SFhDZ~U-"
    "tT5@prN1?@LG4{&{Wf{sQ@ADVcr~lVZ~h6ji{ZWuE0(j@=brA^EZ1kp0K;=Fib)dq@68)rs;qy~BnjU03E-"
    "mu`}S=Z$}rZR)wDyVU;><G*-"
    "!b#b0t$JF${$m;jj&VFGMq;jra!d@3KsF^2l8hgVGn_Bm7Sx>(vS1qGKWDdH5jh+X+qK2)U$k4usVQcdQY0@4somEJc0jIJW<E%m"
    "g#ZtS%D?~C6@x{E>)qh5SGuz+=Jx8F_E3aE${uJd=fF09M)2sh7ud^?$?JqLHG`w@cdOAZMNf{EsB)s{~*;68)hl*?xP49jnhuJz"
    "CzjgQC`m@drd>u<tD<ctC@im&xqsWR>(8?0N{ghz<%|#_Bob*-S9u3Ji2vdXhP1(-"
    "V2>oN;Y}BH%Bi@nf7kk+xNY1!YW=@HVy9Ke+XZQkK=eC1|#jO_)JMl0{`&OuAMk+S5n^l0}7f1z9)-9eJUthOg-wWDOF|tJkg;d4"
    "%g;je*s(s0hUa##MrgO3+9<p7(K+$-"
    "_lOka=@uf3QXMA=CoI@@dY3ua<)>CvtL&paD4mgp?l+<P+s_%V3_m}CN^IPWHRe6eUTS2y|-jHl<+o@s!w-"
    "{~f^2KW#UoLO_fiGfqPX72DV$CQ?Mb8$cf+8upX7fOw4X6SmYP2lSyoT@i6J>@2kWnDVOM(QHbo;@MYDJ&G`ES4j5rxSdWD*qmUl"
    "AyVrPVZ>hMKAf0?%`b#&h_(M_y*3>@S43H@3d-"
    "^*PLX(f@kU?UB552Whe2#oq$r#8OEB*dzpKJ)o(9l9G{>O#6=sD%^U6+=q+llAAUpUv27>RoNuEg^r^Di6z-"
    "J{xpRQXEcB7^~<pPaVHf6CUZHnkg=JfAA$WP7;x>zto7t>@WofVXO!2kJq~k75FfQ{CL3nm_DA*zfTB8BHIRRjkfmHQou7`)0C&y"
    "4r*IQLa)1CMLV{l5`qQsN-hm}Na=4q=|FL;-"
    "V!@u``DPtIC{o|LZR&ls#(&T*KgQekB>I?W7&{Gj<NyMOB2mkT2JDK~*blJY3zTJ_@6_BL!lj#QKivqKf;L;DVY7|yEW@xQoo&6i"
    "7S`D|*8=KnyUK;YcydI>^V;Q5gRoP#<a!+4VmOW?>G|SMfv<hH??H3!+!oN(p^?e6%Ttwf36_Kc9n!IdU)NXO1ma4ilJhXICbvh@"
    "S>W4ud2in%q=>4>s2a~hO2zJmNU=a+X<Fhng`p*J>!DkkX9qbJ2D-05eGz;ai{A-"
    "fAP5woSdL>DNDC~>2b}OFW#ahY6%_5%H!lt`@I$f#y4r7G9MBSC<CyAY@HRgldccde)kKbwUD~DSn|2ua62;7v+Hc^#H*}Y?M%x4"
    "R{oT+f3h<qR3~DC+4fZe;fHa{rdqMX1vA+8y%+uKvCvw686!+LCc6=||-?2vhvo(7uvV{UjLKZcULJcgV{$g{Lp-"
    "4o~2L}F<Sb7+iO6~5rhaU9Q!FG4v{cbH?=r3D!Dkzh(ZI++TY&=*Bc}3ADfx=Qq9Vj|Hhhn|P3t4}2Lp3w9Klo|;mAU@1ZRDfb;-"
    "{~F!57m#?nC67S3re?-O{B#v4i34*4{ow=C+ToY@5}r5%A8oYeKBwzPkSGNxw!CO^8OsNVaZ2wr-uZF3z={&mhkInu_IIQ*T6=fG"
    "yTer~Amd8N#~#)YL2M&coHE8`k1Q>*}T8;_k_6B`H_7T^0_irl<`t#k!hppWjT&`Mq5-"
    "G0C|!>si;s4_kaT=5FFg6YP3U6t%QwA9p4|kiT9*p%K1B-"
    "*zC8Zy<C7)SU{NQ%dMiI7}VMtiSqd{pqvbnPOisl<C@y+4V2J^sN@fxEXW%0#zr6&T?f=)<P6&cE(!x-"
    "8#Pz{{BWzDxzODkFATO0dnnGfo5oigFIwFNUP_TH@^R?I}QvbP=bhGGyzn19L)Z(u>St3b>&u<EC}UvV>a+5ln538#aJxhIfjO!7"
    "}kqNzpXvK*9{Af<rsm7fZ;_N1#`hHTJwv64qp@t$fJOb7C4#}K?sYrUw#hTF%97$&?3VKhz-O?{DL{)Zx-"
    "ge>I5kZ>+u!q`LkeG9tie@2-tvd_&rA_f-gwfqPrw3*u?gWhyN&CxwE!}3<m)|pM(s%2T+jPVgSf{(N{+Att<ZsQr-3QH~Qr$O-"
    "%*6Njnw{XXn}X>_!(%GiJ?fm?Z0zz4vA<-"
    "DsVC+z+;yOv4~xyY|al>ziNQn`qs$ZK$fdw^#4sI|r`Lx8AJSg<tcCm5(Pz3plpr5kJPc!oM)7;+5H~44_!wKdss)Xhp9UbNELp7"
    "<_f{i4Qn7Zz?nt1}MPPGs<K>spKcCY8r**75f;Xld!Bz<I{sv6_Q?DzS0XLlbBI!{<>%9lz>G#Mqk`4Hj}OR>Rd`l(){+rD}eTSd"
    "BqQ{OUcA<c7!6~1f)lo;I=M-9`QrLLlkx7^!}5pOFy(;cHUm6LJde}(aiI5nU~!n;&}mT$o0~Am}Y26lNpH-"
    "G)3go9H+^$<_ygQyY>8Cc5C?|;vOY9iX|8p0_^UAyHu;nv`jwZ{P;w50P+OD$T%TqwaYFXsAN+IM^6GGK6hLHeA*?SgZmGp@Pi7Z"
    "Y}Wre?=~LcY6LrMIoM_V(6wS_?T>G}6q7v|BtlwR+PMAFy8MU7h_kAyXf%Z;vCOjVmum8pO3vmX=PT2?YX1SYJ2O#Z0e~zcbOtN^"
    "=h$t(oY(ds;F27lL;;+$`w`R`067$bi72YTeEgT$EB9BIuiDqTzY4fXAzM<?QmK@bauV`fo0_^kNE51-"
    "&K40X`^O0swGQO8#)OQYCy(+W*4|#V&M$T@il|e9fFEOG=sg^=TEYO8teCzaM?O1!&{441s%2^wY^%zZLdka^F3q$SpS4!-"
    "tDI}^9<06l$(<N=z4^$&(P5sH*8eWck<&*9w=T5&1i6rDr9yw~_?9eyYMNqYiQzR>X0TjXo>fE|zs4h}GA{}MLQZ7>!vg%bnhI1}"
    "fQpR9Us4qm<MV)38AVZP2|}Ke)3n0NJXBejW(5?OL&z#=N(PF;a6sk-{L~qp?ot|42lB^#Xj`*a)~-"
    "fM!z+kFvjU0Gd|y#S)YFv;X=_|P89&bCQa-"
    "e|e_C5=XYslmU9?<oJ$Xoi?ANzVtXjPrC@!feNk!e169(}S6I!W1IF_%P9&$Q~J)vn6{n54(*ag79OYNU0D7%5xy^>nU7C$cS<;1"
    "i`YcfEJM$x>iK!z6;nMunk%dspF7@Y4)Q#?qEw8%iHr6EhDDJIPcGNWkP$5qtX7)|U{1l%$bVy_mY%B(TvB|V+3j+}PAZAk?@<T{"
    "<LI&a^$UHk1zYl8s;mFd`#k<%T@gwVI{wTy-5)yn{=Pmhj$;KFi0dwZzHob=Jc#b-$QoTY^Z-"
    "OQA7MbFWI9JxLCY_dH`>W!vj^c|qh`*HlOeHbXFw~NOTdA+?9>ds1-ZDUV>{~Ik}jK~fYkQQiV5+<-"
    "~nLu*naGAhxnOI*xvc8_Tt3JQ(Y9Z5`wH{FW59pacVSqlnH01rR$3S(>C+b9r;(KURy!LGTJcmB%02Gn{MFD&gLK;7Kl-"
    "7zFQ=hDv+i-"
    "d=1{^~t0SgftlZ2EwFr}b|ZDVe3JyARbN_q|j9@|B=B<MlO6p{DlQapG*?@vGoP}iLjQf3cwhTKnr!gx=DcCI+iD=}pLgRkq*$os"
    "AM2)Q+T-~E`pORr8(N(w_n8?=hnbr^@<$5Gf!7}WIvpD{u4`|MAC=Y7J!8YOiL>#}p-"
    "{}#l7RH_rmD3oBbnnMWFrNn_x_YVpb`VS0J-"
    "60%2xqlFdHU!NRLEv#NXA2qv!6(un=k(&_WVL)uswn#BS#_Y8FCJtDPai*JB6VX0p5KmxJmCBHANT;L6gnF@Z6?qhNR+Cko~YFlc"
    "EY+dgsbmm2C{pr<>DS$R`!&#h|JW=(^*BsA57pFX`)?YI)TE=%3fMvsDbIdrD?zn$a`5dT`9oX+Zi1*%-"
    "i{W?ij6aNx1jQlbqvjW*R-5hxYpne_6^^D_T*K(8y=>N-<l^Br-"
    "A{(?t8P5{fb@iAkgpnQU^$snbo;eft7Q{ljK=yY~6&r6el}8%r&y31=3Y3E)!A$!cX_8VsQI0L8Er3V<nw5qTifX-"
    "N<nijx?;V?h%Pi+>|jrXe?`%DSR4pzIzS{H(g|!41%9O`$bbkrY~#SSUk4!?dVyoFdSwq)`m5Du7oRG@mEcM7>&=L?SC{QaMqSl`"
    "5Wp)AUYn@DoWjHxKB1rtTHde}IErP}@(8_zi3&k;%)+a;1F~Mx8FB&x$)!iW3Y=QJ>49av3@O!TxeqamP)1R>q$u?P_yu|I1Zuc?"
    "axI@n07;6B*pHq~y%RG?0*}CX17yoKl~D{=w*EIj_3P-"
    "EFay@=5#2W<6KK|0HRY?3KIL&eRknyPsk3Cvy$I0j5PopDxx5kSk?M!6VE=RuJTLTA(RaQ+WJ*Ew9LOnoZLvLKUGPX$q@Q^njuuW"
    "!1GJS1_6BdS)8^BxSUL(bUO9M+f%pKM^i$G?G3ds7xm+<%-"
    "jBB=ClmL_gZaIF)j{ffLB5p~A&`aP;KxzB8T3#X=oSRwUP~!jg3!&IQ=jq6UuOtQ{Dj<1ujXeHN50d=`o#$8N$$Ptp?_vMOcw5Xx"
    "nl5lhBoqmW_TBUq4%*|dg?RjetB^OaIHUzxC{DmFY4nl>5=+GtH;6RZN11f%j&LZZ`rLc{ej9K{HdDn!U=C_gDnc^^G&S9+AIrkc"
    "%UD^ec$FZQ&}lqaht*%22_amd1HbV5@Z)POX@Cj>@-2@%)N;4BCuJKN65tXaqpgpXF+-"
    "hGgota+QFSLMX?WL8BYOimWd8XB3hbM7=>wdaFlkWquRfvP!xz$Q){9Q^ELD9fWo?Sp*<4Os}O=pzFB-cI{(?ImO~S4~t+@49mWt"
    "9mJX9wED<eQ>fgS+0C=vLcl|!rol2uz}J{{O=Mb8s=&-BUQZ|LwSvUcGTteseD~%GL7mK1E-"
    "2^g>=?yK71`IXUkGC<5~|3Dju1HqEjHDRElZ>8-"
    "UJ<B{_r>K+%y+%;xv(_#lZt*pc;@X~=TO8=Wxo8h*_tPJ3L<N#f?%_DEARnpw?OG{WW(Nf;T$!AYfB(28g%8=h6JTv4}Ixpuxnom"
    "672a&cHV3u#;qpHAlUjnQmb>jal4o6R<^UYo2`q;2==(?Ob{sP-SB*u#_4S?y#=*WBn*Awy9#OCxV%vS?<c3bKS%H9MIoU<%WwaN"
    "Lom&Q__Injgq^2YNNPIkBp_xDzXzS3fw27IwW8y@o#5@W+W#9<3K!pw2=_U>)`;6(o)i>=CI=PO6^xF(H*q4J7bNfWoP1xXr`y+H"
    "AR^rIFiqe6vNw8xh*j`X=(WQ6ZFQqk`hS4{X7@MzVxDi)^lzDA@l-"
    "s%~P(l<J7CeQ+pSHY+X{L)X&y)5N4yR3~F%evU?C5=r!c<FN)A+jKF#Ef6y%4`gNi^Y@8r4Mq(WLkkJCrYPlXsbr$LR+5SdG)^Ui"
    "m#9c`ev+&WpQ3*-S#EsrY1SpZyozwps9>I(u}{qY1!CJ>4An-&eV_f`b{k^q-"
    "Kionn`IMuCbsH%f}omSn64G5vO1mJ4F}5(g4&%yfiBO=X*rRW1vSBls*n&lF`W=th7mwo;x!%&FoeBvX8OOdH)$2c>l6<Xf+Vo0H"
    "-eZDH9<}=42K*KTIK=diF-"
    "4uVFUNC?2ZH=NK<K$;DCs_!>e>ck~BGiero_SGQ|S&!8w3)TmQn&2nr>Na#~1G3P7Df%9W4+B_@DGqhOonfGP<QojEZ2!O)~TT2q"
    "0_L$25W(^9qweM8F4j_?pF93=?=MHHf_iVCHrX-"
    ";8f9(9BhBo4}yr~({RrnSPP#<J;YBpPLambJ9N@Ki!pWPtPveL*N(g5qgDEinq@6?K4$YWpGNzN5i#H{Z+^&7z!ZAWP7%)|;}DXZ"
    "5;Pm$SM)KnrL9A;l)t|G&MfS#Hz_!mpx}av~mJfZ;%;v=Zy6EK4p4d*irN)cj#nMxYhQUT;;-"
    "NnRkQoKlrrF1hA?Hpye82aqhu^4i*sx3Vdp4AV?&zMk%$?wJO24wB~xB#$7Oadk&BXvf6W9~k{8OK%!wLQyZ~-"
    "C(qigSeKCrDKtZ=-"
    "5RLleW+?V;oUx+svu9E(#ha+3ZVL2d)8=Ryx<WSxT>~@1fjo05E_PK?Z0FFaYVArrLj_CN(TaIFSDn^^Gv@M0>q%-"
    "){{yf{=E6pp6Fo(*ZQJ16aV+Ahq6pczp0Ux4Z<|&Q#jJ1*97hX+#kh#ECG+w#&dhx>#aBjfsPw9Hg-VvOPHTJEyyX3@&DIlE_(O^"
    "O)Q+C>6*Nu7FHeU<Wje8ID9mh)6lnC&xxsumxWayS<)23{G~zR?pieGRbZDEtn>0Az0x|Mj{iry2-"
    "$;+O{E|92vedYrElED(1`9iN9%gRF%bn`U}djK_p|5E=(>Y;(|xy>Fv&50auRigOGJ*^c-@gFB%=0ZdUJ6sYix@Rmj4EM6T-"
    "^%n=6Vh;iF^a)A1(W9bZA`-A?d<M($#+1qdEkOd@@t^a38Z9YRPDrfXg^!gPn0@vB>GK__%TiCXm^eThPCeNl*>Y-"
    "*KJi8g^VL}V<taliUn<9m)PJc9R&hv0Oi?1lZ@y?D%;nA>r(rTZ=6Ts}O<DYcfe%S4doAJ~;>mI@L6rO9reMH0JW-"
    "6ieWh)F$kNj~H@}ZE;Q;|Sx>*y$aaoq3p>UI@K%WytRD$*zz4E^I_uOg;&Qg`XM4xs~|!{d_>(*AR)UUBy>ib-NEnz5IhFV42|aD"
    "LgWJ`@>VNR`!ij)4{}*Rd!rJl!A&WC6)wS}gjlvRKlD+BPW1vPu<FovMWsdMTF@Icy!kFc*|e0K+9|(D8dqT9z-"
    "y4tgt<)b~3_!>|qN;rC%8&c$?AwZV0{qvxer5$03L<0zJ*d6O}iLA8TYDT12TN(@svQ<YkqKfFfOz2a)U#n`~GMl{!^e2s+HCALb"
    "kYKRfP^v+(k55`RhQm*s(Ey(Mn>%SUxzxBuO)%wviE6SAgqg3B?E%#aVpH=^JQvHuoc;s5nv%)_s{O6+Z-"
    "87GdYz*dw`n#D}U}SNj+m2AL0N6wdPAS0#b9I|@u^GTg2-"
    "H;N!94*S#*t$(iUl&IYeT}qAyJV`a7M5T0ix~N7(!sO*W1_VJgi1m5A2aa>5GwyM<;Y+PZ(@BE^<{R5!dHG(|DPm*B?!rt_!#>(<"
    "!wvXZfWj6yIe#SZB#CM2Ive)5zlp25&`JGhG@%c4BA_H*F>j4i*-"
    "xsy0jv6G@wCI+qk7*U@y#b*#uWmwn1QHxE0QGR&D~K{7`vq8b62amJ};P}4CHwVMi3SsQl-svLkShwA-"
    "}aoJv}{)Yc3Wf0NQT`ceJI1t5k>7+_t8JI&ZlcaW6s%_zdN+z{iQrD}tw73uNvAeQvBb%qi>_$O2?gzuun)^KtQPIFxm40lS8v}C"
    "X`xNjs?^ku)^l^2w+GC5ew4$8&!%=t8Uln5|qFRu*QmTkse9{VWn_E)k%B@luX3!e$`$4M{wtBt6E5DwmTRT>FTWq<KZhQr!?hpF"
    "y`;EIVuNw!GEj!g8YZ1`zvf_K!A`IOvErN=O8wiVAi_jrii;zxtwg_e$+~9<1#MEu-IJ#!I79@WL(IRZyrV!%UBAzYc5f%~1G>!A"
    "^2XK!)Bg0rLN;b9X7Z=O>6do)REjd4D8!_U4O$|Rl3;*XzxQNz2twOGzD5m+AqODJP(!-"
    "F7&}^YOI?*+Zu&q&HMVf6y82Z={1ey<=^f1}&H%3Q;VK8cZ6AU+shMA00?M*SGn!4KY<oErog`4MZ-cERO5oP$_I*utEnL1fwUcN"
    "T->0U&L&I}jAFakjt#<~qK3<QD_AUV!agq#QJ+FFoBWR2FKv*TL|G!r|pe4xA^nC(5l&2K-Ro8%90`|F3_-~Iai-"
    "#`BGXrA%w_$GdU>z}{<^6safx4nybAJ>aF1@Ihy_YZ%t5!3"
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
            _merged_state["crawler_at"] = time.time() - _GL_CRAWLER_TTL // 2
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
        p = _merged_os.path.join(d, ".merged_live_cache.json")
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
    "黑龙江新闻": "黑龙江新闻法治",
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
    m = re.match(r"^CCTV(\d+\+?)", s)
    if m:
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
                "山东", "济南", "枣庄", "东营", "潍坊", "日照", "德州",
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
                "贵州", "黔西南", "重庆")),
    ("🗺️西北", ("陕西", "甘肃", "新疆", "青海", "宁夏")),
    ("🌉港澳", ("香港", "澳门")),
)


def _merged_extra_group(name):
    # 只有咪咕/咕噜有的台（爬虫没有）按台名归到对应区组，
    # 不再全堆「其它频道」排在名单最后。
    if name.upper().startswith(("CCTV", "CGTN", "CETV")):
        return "📺央视频道"
    if name in ("老故事", "中国天气"):
        return "📺央视频道"
    if name == "高新电视台":
        return "🗺️西南"
    if "卫视" in name:
        return "📡卫视频道"
    for group, keywords in _MERGED_REGION_KEYWORDS:
        if any(k in name for k in keywords):
            return group
    if any(k in name for k in ("轮播", "剧场", "影院", "放映厅", "熊猫",
                               "经典", "传奇", "热血", "怀旧", "宅家",
                               "国产佳作", "岁月男神", "心动投送", "周润发",
                               "大咖面对面", "1905", "先锋乒羽", "赛事",
                               "体坛", "建党", "乡途", "综艺趴", "新动力")):
        return "⭐明星轮播"
    return "📺其它频道"


_FC_ONLY = False  # 单试锋彩开关：True 时合并名单只出锋彩，验完改回 False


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
        for key, ch in all_channels:
            if ch["group"] != group:
                continue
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
