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
/migu.m3u 为咪咕名单，/merged.m3u 为合并名单（现签中转源一、咪咕源二、
咕噜现签源三、爬虫线垫后；明星轮播为虎牙 AL 节点现签源一、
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
            elif self.path.startswith("/xplay/"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                vid = urllib.parse.unquote(
                    self.path.split("/xplay/")[1].split("?")[0].strip())
                if vid.endswith(".m3u8"):
                    vid = vid[:-5]
                body = _xqr_playlist(vid, host)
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
                    self.send_response(502)
                    self.send_header("Cache-Control",
                                     "no-cache, no-store, must-revalidate")
                    self.end_headers()
            elif self.path.startswith("/xseg"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                qs = urllib.parse.parse_qs(
                    urllib.parse.urlparse(self.path).query)
                got = _xqr_segment(qs.get("u", [""])[0],
                                   qs.get("h", [""])[0], host)
                if got:
                    data, ctype = got
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self.send_response(502)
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
        return "📺央视频道2"
    if name in ("老故事", "中国天气", "CHC动作电影", "CHC家庭影院",
                "书画频道", "中华特产", "环球旅游", "乐家购物"):
        return "📺央视频道2"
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
    if not name:
        return (2, 0, "Z", name)
    m = re.match(r"^CCTV-?(\d+)(\+)?", name, re.I)
    if m:
        return (0, int(m.group(1)) * 2 + (1 if m.group(2) else 0), "", name)
    if name.upper().startswith("CCTV"):
        return (1, 0, "", name)
    first = name[0]
    if first.isascii():
        return (2, 0, first.upper(), name)
    for letter, chars in _PINYIN_INITIAL.items():
        if first in chars:
            return (2, 0, letter, name)
    return (2, 0, "Z", name)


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
    xq = _xqr_map()
    for group, name, logo, url in crawler:
        if group == "📺央视频道":
            group = "📺央视频道2"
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
    # 现签独有台（宁波、西湖明珠等）进对应区块
    for key, (vid, xname, xgrp) in xq.items():
        if key not in channels and key not in extras:
            extras[key] = {"group": xgrp, "name": xname,
                           "logo": "", "urls": []}
    for ch in extras.values():
        if ch["group"] not in groups:
            groups.append(ch["group"])
    all_channels = list(channels.items()) + list(extras.items())
    # 诊断注释：壳会忽略，排查时看咕噜/爬虫是否到货。
    lines = ["#EXTM3U",
             "#merged xq=%d gulu=%d crawler=%d fengcai=%d"
             % (len(xq), len(gulu_channels), len(crawler),
                len(fengcai_channels))]
    for group in groups:
        group_channels = [(k, c) for k, c in all_channels
                          if c["group"] == group]
        group_channels.sort(key=lambda item: _merged_sort_key(item[1]["name"]))
        for key, ch in group_channels:
            # 最终源序：现签中转源一、咪咕源二、咕噜现签源三、
            # 爬虫线垫后。现签只签点到的台，本地服务中转清单。
            urls = []
            if key in xq:
                urls.append("http://%s/xplay/%s.m3u8" % (
                    host, urllib.parse.quote(xq[key][0], safe="")))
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


def _ysp_sign_once(cid):
    for row in _ysp_CHANNELS:
        if row[0] == cid:
            defn = row[4] if len(row) > 4 and row[4] else 'fhd'
            try:
                data = _ysp_play_url(row[2], row[3], defn)
            except Exception:
                return ''
            if int(data.get('iretcode', -1)) == 0 and data.get('playurl'):
                return data['playurl']
            return ''
    return ''


_ysp_cache = {}
_ysp_inflight = {}
_ysp_lock = threading.Lock()
_ysp_CACHE_TTL = 300


def _ysp_resolve(cid):
    now = time.time()
    with _ysp_lock:
        hit = _ysp_cache.get(cid)
        if hit and now - hit[1] < _ysp_CACHE_TTL:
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
        return ''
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


def _ysp_prefetch(cid):
    with _ysp_lock:
        hit = _ysp_cache.get(cid)
        if hit and time.time() - hit[1] < _ysp_CACHE_TTL:
            return
        if cid in _ysp_inflight:
            return
    threading.Thread(target=_ysp_resolve, args=(cid,),
                     daemon=True).start()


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


def _anhui_get(url):
    # 主接口 4xx/5xx 时试一次官方 CDN 备用
    last = None
    for target in (url, _anhui_cdn_url(url)):
        try:
            req = urllib.request.Request(target, headers={
                'User-Agent': _anhui_UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=8) as resp:
                return resp.read(2 * 1024 * 1024).decode('utf-8', 'replace')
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
    _deadline = _gdtv_time.time() + 7.5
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
            pass  # 预检被拦时仍试频道接口，拿到地址再说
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
    _dl = _t.monotonic() + 8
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
def _shaanxiresolve(local_id):
    import base64 as _b64, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _shaanxiCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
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
        _url = ((_d.get('sxbc') or {}).get(_row[3]) or {}).get('m3u8') or ''
        _p = _up(_url)
        if _p.scheme not in ('http', 'https') or _p.hostname != 'stream.snrtv.com' \
                or not _re.match(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.m3u8$', _p.path):
            return ('', {})
        # 清单地址带秒级参数，避开 CDN 个别卡住的节点分配
        return ('%s://%s%s?_=%d' % (_p.scheme, _p.netloc, _p.path, int(_t.time())), {})
    except Exception:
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
def _xinjiangresolve(local_id):
    import hashlib as _h, json as _j, random as _rnd, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urljoin as _uj, urlencode as _ue
    _row = next((r for r in _xinjiangCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _cid, _call, _path = _row[3]
    _page = 'https://www.xjtvs.com.cn/column/tv/434'
    _ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    _dl = _t.monotonic() + 8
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
        _cache = getattr(_xinjiangresolve, '_cache', None)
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
                _bundle = _get(_surl)
                if 'TVChannelList' not in _bundle or 'BEGIN PUBLIC KEY' not in _bundle:
                    continue
                _material = _xinjiang_extract(_bundle, _date)
                break
            if not _material:
                return ('', {})
            _cache = {'date': _date, 'material': _material, 'exp': _t.time() + 21600}
            _xinjiangresolve._cache = _cache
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
        return (_raw, {'Origin': 'https://www.xjtvs.com.cn', 'Referer': _page})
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
    ('ipanda-chengdu', '成都基地 24小时', '央视频道2', 'dyn|ipanda|https://live.ipanda.com/xmcd/'),
    ('ipanda-chengdu-adult-a', '成都·成年园A', '央视频道2', 'fix|xiongmao01'),
    ('ipanda-chengdu-adult-b', '成都·成年园B', '央视频道2', 'fix|xiongmao02'),
    ('ipanda-chengdu-villa-6-a', '成都·六号别墅A', '央视频道2', 'fix|xiongmao03'),
    ('ipanda-chengdu-villa-6-b', '成都·六号别墅B', '央视频道2', 'fix|xiongmao04'),
    ('ipanda-chengdu-nursery-a', '成都·幼儿园A', '央视频道2', 'fix|xiongmao05'),
    ('ipanda-chengdu-nursery-b', '成都·幼儿园B', '央视频道2', 'fix|xiongmao06'),
    ('ipanda-chengdu-mother-cub-a', '成都·母子园A', '央视频道2', 'fix|xiongmao07'),
    ('ipanda-chengdu-mother-cub-b', '成都·母子园B', '央视频道2', 'fix|xiongmao08'),
    ('ipanda-chengdu-villa-1-a', '成都·一号别墅A', '央视频道2', 'fix|xiongmao09'),
    ('ipanda-chengdu-villa-1-b', '成都·一号别墅B', '央视频道2', 'fix|xiongmao10'),
    ('ipanda-dujiangyan', '都江堰 24小时', '央视频道2', 'dyn|ipanda1000|https://live.ipanda.com/xmwl/index.shtml'),
    ('ipanda-dujiangyan-jifu-a', '都江堰·吉福A', '央视频道2', 'fix|xiongmao11'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-a', '都江堰·瑞喜、乔怡A', '央视频道2', 'fix|xiongmao12'),
    ('ipanda-dujiangyan-xinqiao', '都江堰·新乔', '央视频道2', 'fix|xiongmao13'),
    ('ipanda-dujiangyan-qingling', '都江堰·青灵', '央视频道2', 'fix|xiongmao14'),
    ('ipanda-dujiangyan-youyou', '都江堰·优悠', '央视频道2', 'fix|xiongmao15'),
    ('ipanda-dujiangyan-ruixi-qiaoyi-b', '都江堰·瑞喜、乔怡B', '央视频道2', 'fix|xiongmao16'),
    ('ipanda-dujiangyan-jifu-b', '都江堰·吉福B', '央视频道2', 'fix|xiongmao18'),
    ('ipanda-dujiangyan-chunye-qiuye', '都江堰·春野、秋野', '央视频道2', 'fix|xiongmao20'),
    ('ipanda-jiangsu-dafeng-milu', '江苏大丰麋鹿国家级自然保护区', '央视频道2', 'dyn|xiongmao23|https://live.ipanda.com/zxwz/milu/index.shtml'),
    ('ipanda-yunnan-baima-snow-mountain', '云南白马雪山自然保护区', '央视频道2', 'dyn|xiongmao24|https://live.ipanda.com/zxwz/bmxs/index.shtml'),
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
        for stream in ordered:
            for raw in stream.get('urlList') or []:
                url = str(raw or '').strip()
                parts = urllib.parse.urlsplit(url)
                if parts.scheme not in ('http', 'https') or not parts.path.lower().endswith('.m3u8'):
                    continue
                ts = str(int(time.time() * 1000))
                digest = hashlib.md5(
                    ('%s-%s-0-0-CHWr9VybUeBZE1VB' % (parts.path, ts)).encode()).hexdigest()
                query = urllib.parse.parse_qsl(parts.query)
                query.append(('auth_key', '%s-0-0-%s' % (ts, digest)))
                signed = urllib.parse.urlunsplit(
                    (parts.scheme, parts.netloc, parts.path,
                     urllib.parse.urlencode(query), ''))
                return (signed, {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/'})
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


def _lotustvresolve(local_id):
    import html
    import json
    import re
    import urllib.parse
    if not _batch8param(_lotustvCHANNELS, local_id):
        return ('', {})
    headers = {'User-Agent': _batch8UA, 'Referer': 'https://www.lotustv.mo/',
               'Accept': 'text/html'}
    try:
        home = _batch8get('https://www.lotustv.mo/', headers, timeout=6)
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
        page = _batch8get(embed, headers, timeout=6)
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
    ('bestvfj', _bestvfj_CHANNELS, _bestvfj_resolve),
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
    ('ipanda', _ipandaCHANNELS, _ipandaresolve),
    ('mgtv', _mgtvCHANNELS, _mgtvresolve),
]


# 省级广电模块：非卫视台归省级台（模块内混的地市台在下面单列回地方台）
_XQ_PROVINCIAL = {
    'anhui', 'jstv', 'kankanews', 'fjtv', 'bestvfj', 'gdtv', 'hnntv',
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
        return '央视频道2'
    if key == 'bestvfj' and (name.startswith('CCTV')
                              or name.startswith('中国教育')):
        return '央视频道2'
    if '卫视' in name:
        return '卫视频道'
    if key in _XQ_PROVINCIAL:
        for prefix in _XQ_LOCAL_IN_PROVINCIAL.get(key, ()):
            if name.startswith(prefix):
                return '地方台'
        return '省级台'
    return '地方台'


def _all_list():
    lst = []
    for r in _ysp_CHANNELS:
        grp = '央视频道2' if r[0] in _YSP_CCTV_IDS else '卫视频道'
        lst.append({'vod_id': 'ysp:' + r[0], 'vod_name': r[1], 'vod_pic': '',
                    'vod_remarks': grp + '现签', '_grp': grp})
    for r in _zj_CHANNELS:
        lst.append({'vod_id': 'zj:' + r[0], 'vod_name': r[1], 'vod_pic': '',
                    'vod_remarks': r[2] + '现签', '_grp': '地方台'})
    for key, chans, _fn in _XQ_MODULES:
        for r in chans:
            grp = _xq_group(key, r[1], r[2])
            lst.append({'vod_id': key + ':' + str(r[0]), 'vod_name': r[1],
                        'vod_pic': '', 'vod_remarks': str(r[2]) + '现签',
                        '_grp': grp})
    return lst


def _pub(lst):
    return [{k: v for k, v in x.items() if not k.startswith('_')}
            for x in lst]




# ================= 现签中转（740台并入合并直播，源一） =================
# 点台才签，签名缓存5分钟；本地服务拉官方清单并改写分片为本地地址，
# 播放器只碰本地，不302跳官方。

_XQR_REGION_GROUP = {
    "anhui": "🗺️华东", "jstv": "🗺️华东", "njtv": "🗺️华东",
    "nantong": "🗺️华东", "wuxi": "🗺️华东", "yangzhou": "🗺️华东",
    "yancheng": "🗺️华东", "songjiang": "🗺️华东",
    "kankanews": "🗺️华东", "fjtv": "🗺️华东", "bestvfj": "🗺️华东",
    "ningde": "🗺️华东", "putian": "🗺️华东",
    "quanzhoucounty": "🗺️华东", "quanzhouminnan": "🗺️华东",
    "iqilu": "🗺️华东", "qingdao": "🗺️华东", "qtv": "🗺️华东",
    "shandongcounties": "🗺️华东", "jxntv": "🗺️华东",
    "gdtv": "🗺️华南", "jiangmen": "🗺️华南",
    "meizhouhakka": "🗺️华南", "sztv": "🗺️华南", "gxtv": "🗺️华南",
    "hnntv": "🗺️华南", "gztv": "🗺️华南",
    "hbtv": "🗺️华中", "hntv": "🗺️华中", "mgtv": "🗺️华中",
    "chongqing": "🗺️西南", "gzstv": "🗺️西南", "sichuan": "🗺️西南",
    "chengdu": "🗺️西南", "sichuancities": "🗺️西南",
    "yunnan": "🗺️西南", "xizang": "🗺️西南",
    "shaanxi": "🗺️西北", "gansu": "🗺️西北", "qinghai": "🗺️西北",
    "ningxia": "🗺️西北", "xinjiang": "🗺️西北",
    "beijing": "🗺️华北", "tianjin": "🗺️华北", "shanxi": "🗺️华北",
    "nmtv": "🗺️华北",
    "heilongjiang": "🗺️东北", "jlntv": "🗺️东北",
    "liaoning": "🗺️东北", "dalian": "🗺️东北",
    "fengshows": "🌉港澳", "hkstv": "🌉港澳",
    "lotustv": "🌉港澳", "tdm": "🌉港澳",
    "guangdianyun": "📺其它频道",
}


def _xqr_group(vid, name, grp):
    key = vid.split(":", 1)[0]
    if grp == "央视频道2":
        return "📺央视频道2"
    if grp == "卫视频道" or "卫视" in name:
        return "📡卫视频道"
    if key in ("zj", "cztv"):
        return "🏯浙江地方"
    if key in ("fengshows", "hkstv", "lotustv", "tdm"):
        return "🌉港澳"
    g = _merged_extra_group(name)
    if g != "📺其它频道":
        return g
    return _XQR_REGION_GROUP.get(key, "📺其它频道")


_xqr_map_cache = [None]


def _xqr_map():
    """台名归一 -> (现签id, 台名, 区块)。同台多现签只取一条作源一：
    央视台优先央视频现签，其余优先各省自己的线（卫视限频少）。"""
    if _xqr_map_cache[0] is not None:
        return _xqr_map_cache[0]
    cand = {}
    for x in _all_list():
        key = _merged_norm(x["vod_name"])
        if key:
            cand.setdefault(key, []).append(x)
    out = {}
    for key, lst in cand.items():
        name = lst[0]["vod_name"]
        if name.upper().startswith(("CCTV", "CGTN", "CETV")):
            pick = next((x for x in lst
                         if x["vod_id"].startswith("ysp:")), lst[0])
        else:
            def _rank(x):
                k = x["vod_id"].split(":", 1)[0]
                return 9 if k == "bestvfj" else 8 if k == "ysp" else 0
            pick = min(lst, key=_rank)
        out[key] = (pick["vod_id"], pick["vod_name"],
                    _xqr_group(pick["vod_id"], pick["vod_name"],
                               pick["_grp"]))
    _xqr_map_cache[0] = out
    return out


def _xqr_sign(vid):
    """现签一次，返回 (官方地址, 请求头)。失败回 ('', {})。"""
    try:
        key, local = vid.split(":", 1)
    except Exception:
        return "", {}
    try:
        if key == "ysp":
            url = _ysp_resolve(local)
            return url, {"User-Agent": "qqlive",
                         "Referer": "https://live.cctv.cn/"}
        if key == "zj":
            url, header = _zj_resolve(local)
        else:
            url, header = "", {}
            for k, _chans, fn in _XQ_MODULES:
                if k == key:
                    url, header = fn(local)
                    break
        h = {"User-Agent": _zj_UA, "Accept-Encoding": "identity"}
        h.update(header or {})
        return url or "", h
    except Exception:
        return "", {}


_xqr_cache = {}
_xqr_locks = {}
_xqr_guard = threading.Lock()
_XQR_TTL = 300


def _xqr_resolve(vid):
    """带5分钟缓存+同台只签一份的现签。"""
    now = time.time()
    with _xqr_guard:
        hit = _xqr_cache.get(vid)
        if hit and now - hit[2] < _XQR_TTL:
            return hit[0], hit[1]
        lock = _xqr_locks.setdefault(vid, threading.Lock())
    with lock:
        with _xqr_guard:
            hit = _xqr_cache.get(vid)
            if hit and time.time() - hit[2] < _XQR_TTL:
                return hit[0], hit[1]
        url, header = _xqr_sign(vid)
        if url:
            with _xqr_guard:
                _xqr_cache[vid] = (url, header, time.time())
        return url, header


def _xqr_b64e(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def _xqr_b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode()


def _xqr_local(host, url, header):
    return "http://%s/xseg?u=%s&h=%s" % (
        host, _xqr_b64e(url),
        _xqr_b64e(json.dumps(header or {})))


def _xqr_rewrite(text, base_url, host, header):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            def _sub(m):
                return 'URI="%s"' % _xqr_local(
                    host, urllib.parse.urljoin(base_url, m.group(1)),
                    header)
            out.append(re.sub(r'URI="([^"]+)"', _sub, s))
        else:
            out.append(_xqr_local(
                host, urllib.parse.urljoin(base_url, s), header))
    return "\n".join(out) + "\n"


def _xqr_fetch(url, header, timeout=12):
    h = {"Accept": "application/vnd.apple.mpegurl,application/json,*/*"}
    h.update(header or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", ""), r.geturl()


def _xqr_playlist(vid, host):
    """签+拉官方清单+改写分片本地地址。失败回空，播放器落源二。"""
    try:
        url, header = _xqr_resolve(vid)
        if not url:
            return ""
        data, _ct, final = _xqr_fetch(url, header)
        text = data.decode("utf-8", "ignore")
        if "#EXTM3U" not in text:
            return ""
        return _xqr_rewrite(text, final, host, header)
    except Exception:
        return ""


def _xqr_segment(u_b64, h_b64, host):
    try:
        url = _xqr_b64d(u_b64)
        if not url.startswith(("http://", "https://")):
            return None
        try:
            header = json.loads(_xqr_b64d(h_b64)) if h_b64 else {}
        except Exception:
            header = {}
        data, ct, final = _xqr_fetch(url, header, timeout=15)
        head = data[:64].decode("utf-8", "ignore")
        if "#EXTM3U" in head or ".m3u8" in final.split("?")[0]:
            text = data.decode("utf-8", "ignore")
            if "#EXTM3U" in text:
                return (_xqr_rewrite(text, final, host, header).encode(),
                        "application/vnd.apple.mpegurl")
        return data, ct or "video/MP2T"
    except Exception:
        return None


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
