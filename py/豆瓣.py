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
咕噜现签源二、爬虫线源三起；明星轮播为虎牙多节点现签源一、
中转线源二），供电视的直播列表取台，
豆瓣界面本身无任何变化。g26 起另集成央卫浙现签54版：
/ywz.m3u 为单独一份767台直播列表（35分组），与合并名单分开，
点台现签，不预热不预取。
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
        headers["appCode"] = "miguvideo"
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
            elif self.path.startswith("/ywz.m3u"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                body = _ywz_m3u_text(host).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-mpegURL")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Pragma", "no-cache")
                self.send_header("Expires", "0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path.startswith("/ywzplay"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                qs = urllib.parse.parse_qs(
                    urllib.parse.urlparse(self.path).query)
                _ywz_serve_play(self, (qs.get("sid") or [""])[0], host)
            elif self.path.startswith("/ywzseg"):
                host = self.headers.get("Host") or ("127.0.0.1:%d" % _MG_PORT)
                _ywz_serve_seg(
                    self, urllib.parse.urlparse(self.path).query, host)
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
                # FLV 多节点现签成功走本地代理拼接续流，防播一半停；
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
# 或 https://lunbo.ottiptv.cc/huya/<房间号>，两种都认房号生成源一现签，
# 原中转线留作源二。
_HY_RELAY_RE = re.compile(
    r"(?<![a-z0-9.-])(?:live\.metshop\.top|(?:[a-z0-9-]+\.)?ottiptv\.cc)"
    r"/huya/(\d+)",
    re.I)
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


_HY_FLV_GOOD = {}       # rid -> (time, netloc) FLV 好节点，记 120 秒


def _hy_flv_ordered(rid, stream):
    """多节点候选：好节点（120 秒内）排第一，其余 AL 优先、原节点次之。

    旧走法钉死 AL，AL 没货的房间源一就死（女神2 家里实测 AL 全
    403、原节点 hs 能连）；探针实测多节点预缓冲比 AL 单节点快。
    """
    cands = _hy_flv_candidates(stream)
    hit = _HY_FLV_GOOD.get(rid)
    if hit and time.time() - hit[0] < 120:
        cands.sort(key=lambda u: 0 if urllib.parse.urlparse(u).netloc
                   == hit[1] else 1)
    return cands


def _hy_open_flv(url, timeout=8):
    """打开候选节点并读首包；不是 FLV 头就当这个节点没货，换下一。"""
    req = urllib.request.Request(
        url, headers={"User-Agent": _HY_UA,
                      "Referer": "https://www.huya.com/"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    try:
        first = resp.read(65536)
    except Exception:
        resp.close()
        raise
    if not first or first[:3] != b"FLV":
        resp.close()
        raise ValueError("not flv head")
    return resp, first


def _hy_resolve(rid, host):
    """点台现签：回多节点候选第一条（好节点优先，其余 AL 优先）。

    只作有没有 FLV 线的判断，真正逐节点试连在 _hy_flv_producer：
    某节点 403/404/拉不到 FLV 头立刻换接口原节点，全灭强制重签
    再试一轮。取址失败回空，handler 自动跳 metshop 中转。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        return ""
    cands = _hy_flv_ordered(rid, _hy_api_stream(rid))
    return cands[0] if cands else ""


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
import struct as _hy_struct


def _hy_amf_num(data, key):
    pos = data.find(key.encode())
    if pos < 0:
        return None
    q = pos + len(key)
    if q + 9 <= len(data) and data[q] == 0:
        try:
            return _hy_struct.unpack('>d', data[q + 1:q + 9])[0]
        except Exception:
            return None
    return None


def _hy_video_kind(body):
    """返回(编码名, 是否序列头, 是否关键帧, 序列头标识)。"""
    if not body:
        return ('未知', False, False, None)
    b0 = body[0]
    if b0 & 0x80:  # 增强型 RTMP：fourcc 在 body[1:5]
        frame = (b0 >> 4) & 0x07
        packet = b0 & 0x0F
        fourcc = body[1:5].decode('ascii', 'ignore') \
            if len(body) >= 5 else ''
        codec = {'avc1': 'AVC/H264', 'hvc1': 'HEVC/H265',
                 'hev1': 'HEVC/H265', 'av01': 'AV1'}.get(
                     fourcc, fourcc or '增强编码')
        return (codec, packet == 0, frame == 1 and packet != 0,
                (fourcc, bytes(body)))
    frame = b0 >> 4
    cid = b0 & 0x0F
    codec = {7: 'AVC/H264', 12: 'HEVC/H265', 13: 'AV1'}.get(
        cid, '编码%d' % cid)
    is_seq = cid in (7, 12, 13) and len(body) > 1 and body[1] == 0
    return (codec, is_seq, frame == 1 and not is_seq, (cid, bytes(body)))


def _hy_is_audio_seq(body):
    return len(body) > 1 and body[0] == 0xAF and body[1] == 0


class _HyFlvSplicer(object):
    """FLV tag 级拼接：统一水位治回退 + 时间轴断裂重置。

    虎牙每条连接先突发几秒再被 CDN 断开，重连起点倒退约 4.8 秒；
    统一水位只放行大于上一段最大水位的 tag，宁可跳小段不回退。
    同房不同节点可能给不同编码/分辨率、时间轴差几分钟（女神
    AL 给 HEVC、hs 给 AVC，差约 4 分钟），旧拼接把它们当同一条
    流，水位被远未来时间戳污染、关键帧全被跳。73 版：新段首
    媒体 tag 与水位差超过 15 秒、或编码/分辨率/序列头变化，
    判定断裂重置——清 last_in、重发序列头、丢到下一关键帧
    再出、输出时间戳接上一段末尾 +40ms。异常时间戳 tag
    丢弃且不更新水位。
    74 版修花屏：66/72 版统一水位没花屏，水位是上一段的
    最大值、整段冻结；73 版改成每发一个 tag 就推进水位，
    音视频同时间戳或音频抢先时，后面的视频帧被当已播丢
    掉，参考帧缺失解出来花屏。74 恢复段冻结水位（本段
    最后见到的时间戳只在下一段才当水位），并去掉重置时
    往流中间重发 FLV 头（播放器会当坏 tag 重同步丢帧）。
    首段等关键帧再出，段切换不另等——66 版重叠跳过后
    参考链连续，不需要每段等关键帧冻画面。
    75 版合并拼接探针 06 走法：新段起点跳过上一段末尾
    形成时间空洞时，P 帧丢到下一关键帧再出（空洞后参考
    帧缺失、P 帧照放会花屏）；PreviousTagSize 校验降级，
    不过只丢坏 tag / 逐字节重同步，不整段作废制造空洞。
    """

    BREAK_MS = 15000
    _HEAD = b'FLV\x01\x05\x00\x00\x00\x09\x00\x00\x00\x00'

    def __init__(self):
        self.buf = bytearray()
        self.header_done = False
        self.flv_head = self._HEAD
        self.sent_any = False
        self.offset = None          # out_ts = in_ts + offset
        self.last_in = {}           # 上一段各类型最后 in_ts（段冻结水位）
        self.seg_last_in = {}       # 本段各类型最后见到的 in_ts
        self.last_out = {}          # 各类型最后 out_ts
        self.seg_media_seen = False
        self.seg_prev_ts = None
        self.anomaly_run = 0
        self.pending_seq = {}
        self.emitted_seq = {}
        self.need_key = False
        self.wait_key = True        # 只首段等关键帧再出
        self.reset_base = 0
        self.force_next = False
        self.out_tags = 0
        self.key_out = 0
        self.resets = 0
        self.gaps = 0
        self.pts_bad = 0
        self.res = ''

    def new_segment(self):
        # 66/72 口径：上一段最后见到的时间戳成为本段冻结
        # 水位，整段不推进，音视频同时间戳/交错都不误丢
        if self.seg_last_in:
            self.last_in = dict(self.seg_last_in)
        self.seg_last_in = {}
        self.buf = bytearray()
        self.header_done = False
        self.seg_media_seen = False
        self.seg_prev_ts = None
        self.anomaly_run = 0
        self.pending_seq = {}

    def force_reset(self):
        """换节点时调用：下一段首媒体 tag 触发断裂重置。"""
        self.force_next = True

    def _emit(self, out, tag):
        out.append(bytes(tag))
        self.out_tags += 1

    def _begin_reset(self):
        self.resets += 1
        self.reset_base = max(self.last_out.values()) + 40 \
            if self.last_out else 0
        self.last_in = {}
        self.seg_last_in = {}
        self.last_out = {}
        self.need_key = True
        self.wait_key = False
        self.emitted_seq = {}

    def _emit_pending_seq(self, out, out_ts):
        for t in sorted(self.pending_seq):
            key, tag = self.pending_seq[t]
            tag = bytearray(tag)
            self._rewrite(tag, out_ts)
            self._emit(out, tag)
            self.emitted_seq[t] = key
        self.pending_seq = {}

    def feed(self, data):
        """喂入上游字节，返回可输出的完整 tag 字节列表。"""
        self.buf += data
        out = []
        if not self.header_done:
            if len(self.buf) < 13:
                return out
            if self.buf[:3] != b'FLV':
                raise ValueError('not flv')
            self.flv_head = bytes(self.buf[:13])
            del self.buf[:13]
            self.header_done = True
            if not self.sent_any and not self.need_key:
                self._emit(out, self.flv_head)
        while len(self.buf) >= 11:
            t = self.buf[0]
            size = int.from_bytes(self.buf[1:4], 'big')
            if t not in (8, 9, 18) or size > 10485760:
                # 校验降级：逐字节找下一个 tag 头重同步，
                # 不整段作废（整段作废人为制造空洞花屏）
                del self.buf[0]
                self.pts_bad += 1
                continue
            total = 11 + size + 4
            if len(self.buf) < total:
                break
            tag = bytearray(self.buf[:total])
            del self.buf[:total]
            if int.from_bytes(tag[-4:], 'big') != 11 + size:
                # 校验降级：只丢这个坏 tag，后续 tag 继续拼
                self.pts_bad += 1
                continue
            ts = int.from_bytes(tag[4:7], 'big') | (tag[7] << 24)
            body = bytes(tag[11:11 + size])
            if t == 18:
                w = _hy_amf_num(body, 'width')
                h = _hy_amf_num(body, 'height')
                if w and h:
                    new_res = '%dx%d' % (int(w), int(h))
                    if self.sent_any and self.res \
                            and new_res != self.res:
                        self.force_next = True
                    self.res = new_res
                if not self.sent_any:
                    self._rewrite(tag, 0)
                    self._emit(out, tag)
                continue
            _codec, vseq, is_key, seq_key = _hy_video_kind(body) \
                if t == 9 else ('', False, False, None)
            is_seq = vseq or (t == 8 and _hy_is_audio_seq(body))
            if is_seq:
                key = seq_key if t == 9 else ('aac', body)
                changed = self.emitted_seq.get(t) not in (None, key)
                self.pending_seq[t] = (key, bytes(tag))
                if changed and self.sent_any and not self.need_key:
                    self._begin_reset()
                continue
            # 段内异常跳变先丢，不更新水位和段内基准；连续 30 个
            # 才当新时间轴重置，单个异常大时间戳污染不了水位
            if self.seg_prev_ts is not None and \
                    abs(ts - self.seg_prev_ts) > self.BREAK_MS:
                self.anomaly_run += 1
                if self.anomaly_run >= 30 and self.sent_any \
                        and not self.need_key:
                    self._begin_reset()
                    self.anomaly_run = 0
                    self.seg_prev_ts = ts
                else:
                    continue
            else:
                self.anomaly_run = 0
                self.seg_prev_ts = ts
            if not self.seg_media_seen:
                self.seg_media_seen = True
                prev_max = max(self.last_in.values()) \
                    if self.last_in else None
                seq_changed = any(
                    self.emitted_seq.get(st) not in (None, key)
                    for st, (key, _tag) in self.pending_seq.items())
                if self.sent_any and not self.need_key and (
                        self.force_next or seq_changed or
                        (prev_max is not None and
                         abs(ts - prev_max) > self.BREAK_MS)):
                    self._begin_reset()
                elif not self.sent_any:
                    self.offset = -ts
                elif prev_max is not None and ts > prev_max \
                        and not self.need_key:
                    # 时间空洞：新段起点跳过上一段末尾，中间
                    # 参考帧缺失。空洞后 P 帧丢到下一关键帧
                    # 再出、关键帧时间戳接上一段末尾；首 tag
                    # 就是关键帧则偏移合上空洞直接接
                    self.gaps += 1
                    if not (t == 9 and is_key):
                        self.reset_base = \
                            max(self.last_out.values()) + 40 \
                            if self.last_out else 0
                        self.need_key = True
                    else:
                        self.offset = \
                            max(self.last_out.values()) + 40 - ts
                self.force_next = False
            if self.need_key:
                if not (t == 9 and is_key):
                    continue            # 重置后丢到下一关键帧再出
                # 不往流中间重发 FLV 头：播放器会当坏 tag
                # 重同步丢帧花屏，只重发序列头 + 关键帧
                self._emit_pending_seq(out, self.reset_base)
                self.offset = self.reset_base - ts
                self.need_key = False
            if self.wait_key:
                # 只首段：关键帧之前的 P 帧和音频丢弃，
                # 出画从关键帧起，不带花屏帧
                if not (t == 9 and is_key):
                    continue
                self.wait_key = False
                self.offset = -ts
            if self.pending_seq:
                if not self.sent_any or any(
                        self.emitted_seq.get(st) != key
                        for st, (key, _tag)
                        in self.pending_seq.items()):
                    self._emit_pending_seq(
                        out, max(0, ts + (self.offset or 0)))
                else:
                    self.pending_seq = {}
            # 统一水位（66/72 口径）：只放行大于上一段最大
            # 水位的 tag，水位整段冻结不随放行推进——73 版
            # 随发随推进会把同时间戳/交错的视频帧误丢花屏。
            # 本段最后见到的时间戳记 seg_last_in，下一段才
            # 成为水位
            self.seg_last_in[t] = ts
            prev_max = max(self.last_in.values()) if self.last_in else -1
            if ts <= prev_max:
                continue                # 已发过的内容，跳过
            out_ts = ts + self.offset
            if out_ts <= self.last_out.get(t, -1):
                continue                # 单调护栏
            self.last_out[t] = out_ts
            self.sent_any = True
            if is_key:
                self.key_out += 1
            self._rewrite(tag, out_ts)
            self._emit(out, tag)
        return out

    @staticmethod
    def _rewrite(tag, out_ts):
        out_ts = max(0, int(out_ts)) & 0xFFFFFFFF
        tag[4:7] = (out_ts & 0xFFFFFF).to_bytes(3, 'big')
        tag[7] = (out_ts >> 24) & 0xFF


def _hy_flv_producer(rid, q, stop, queued):
    """后台拉上游 FLV 拼接续流，tag 进队列；断流自动重连。

    多节点选线：候选好节点优先、其余 AL 优先原节点次之；同
    会话钉住首个连上的候选节点重连，不在不同编码/时间轴的
    节点间来回切；钉住节点连死 3 次才许换，换时拼接器强制
    重置。一轮全灭强制重签再试一轮。每请求一个生产者。
    75 版重连快速路：已钉住就同 URL 直连重连，不取接口、
    不读 64KB 验首包，缩短段间空档；403/404（签名过期）
    才解钉走多节点重签。
    """
    splicer = _HyFlvSplicer()
    fails = 0
    empty_segs = 0
    pinned_host = None
    pinned_url = None
    pinned_fails = 0

    def put(item):
        q.put(item)
        queued[0] += len(item) if item else 0
        while queued[0] > 16777216 and not stop.is_set():
            time.sleep(0.2)             # 背压：队列超 16MB 暂停拉取

    def run_segment(resp, first):
        out_before = splicer.out_tags
        splicer.new_segment()
        if first:
            for tag in splicer.feed(first):
                put(tag)
        while not stop.is_set():
            data = resp.read(65536)
            if not data:
                break
            for tag in splicer.feed(data):
                put(tag)
                if stop.is_set():
                    break
        return splicer.out_tags > out_before

    def note_empty(produced):
        # 连着 8 段一个 tag 都没放行：解钉换节点并重置，
        # 不让会话空转挂死；返回是否解钉
        nonlocal empty_segs, pinned_host, pinned_url, pinned_fails
        empty_segs = 0 if produced else empty_segs + 1
        if empty_segs >= 8:
            empty_segs = 0
            pinned_host = None
            pinned_url = None
            pinned_fails = 0
            splicer.force_reset()
            return True
        return False

    try:
        while fails < 5 and not stop.is_set():
            got = False
            # 快速路：已钉住就同 URL 直连，不取接口、不验首包
            if pinned_url:
                try:
                    req = urllib.request.Request(
                        pinned_url,
                        headers={"User-Agent": _HY_UA,
                                 "Referer": "https://www.huya.com/"})
                    resp = urllib.request.urlopen(req, timeout=8)
                except Exception as exc:
                    if getattr(exc, 'code', None) in (403, 404):
                        pinned_url = None
                        pinned_host = None
                        pinned_fails = 0
                        splicer.force_reset()
                    else:
                        pinned_fails += 1
                        if pinned_fails >= 3:
                            pinned_url = None
                            pinned_host = None
                            pinned_fails = 0
                            splicer.force_reset()
                    fails += 1
                    if not stop.is_set() and fails < 5:
                        time.sleep(0.3)
                    continue
                got = True
                pinned_fails = 0
                _HY_FLV_GOOD[rid] = (time.time(), pinned_host)
                try:
                    produced = run_segment(resp, b'')
                except Exception:
                    produced = False
                finally:
                    try:
                        resp.close()
                    except Exception:
                        pass
                if note_empty(produced):
                    got = False
                fails = 0 if got else fails + 1
                if not stop.is_set() and fails < 5:
                    time.sleep(0.3)
                continue
            # 一轮：缓存签名试全部候选，全灭再强制重签试一轮
            for force in (False, True):
                if got or stop.is_set():
                    break
                cands = _hy_flv_ordered(
                    rid, _hy_api_stream(rid, force=force))
                if pinned_host:
                    pinned = [u for u in cands
                              if urllib.parse.urlparse(u).netloc
                              == pinned_host]
                    if not pinned and cands:
                        p = urllib.parse.urlparse(cands[0])
                        pinned = ['https://%s%s%s' % (
                            pinned_host, p.path,
                            ('?' + p.query) if p.query else '')]
                    cands = pinned
                for url in cands:
                    if stop.is_set():
                        break
                    host = urllib.parse.urlparse(url).netloc
                    try:
                        resp, first = _hy_open_flv(url)
                    except Exception:
                        if pinned_host == host:
                            pinned_fails += 1
                        continue        # 这个节点没货，换下一
                    _HY_FLV_GOOD[rid] = (time.time(), host)
                    if pinned_host and pinned_host != host:
                        splicer.force_reset()
                    pinned_host = host
                    pinned_url = url
                    pinned_fails = 0
                    got = True
                    try:
                        produced = run_segment(resp, first)
                    except Exception:
                        produced = False
                    finally:
                        try:
                            resp.close()
                        except Exception:
                            pass
                    if note_empty(produced):
                        got = False
                    break               # 本段已用这个节点
            if pinned_host and pinned_fails >= 3:
                # 钉住的节点连死 3 次才许换，换时拼接器重置
                pinned_host = None
                pinned_url = None
                pinned_fails = 0
                splicer.force_reset()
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
    重叠跳过、时间戳重写与断裂重置。75 版预缓冲等首个
    关键帧 + 512KB 或 3 秒上限先到为准出流（73/74 版
    256KB / 2 秒垫子太薄供货跟不上缓冲，旧版攒 1MB /
    等 6 秒电视等不及自动换源）；不足 64KB 跳中转线。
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
                         args=(rid, q, stop, queued),
                         daemon=True).start()
    # 预缓冲：等到首个关键帧且攒够 512KB，或等满 3 秒，
    # 先到为准出流；上游全死/不足 64KB 则跳中转
    pre = []
    pre_bytes = 0
    has_key = False
    deadline = time.time() + 3
    ended = False
    while time.time() < deadline:
        if has_key and pre_bytes >= 524288:
            break
        try:
            item = q.get(timeout=max(0.1, deadline - time.time()))
        except Exception:
            break
        if item is None:
            ended = True
            break
        pre.append(item)
        pre_bytes += len(item)
        if not has_key and len(item) > 11 and item[0] == 9:
            has_key = _hy_video_kind(item[11:])[2]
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



# ================= 央卫浙现签集成（单独直播列表，不与合并名单混） =================
# 54版整模块压缩嵌入，exec 进独立命名空间，与豆瓣同名函数/变量互不覆盖。
# init 时只起本机服务（relay 18978 起、地方台 df 服务），不预热取票、不预取，
# 点台才现签。单独列表走本服务 /ywz.m3u（767台，35分组）。
import base64 as _ywz_b64
import json as _ywz_json
import sys as _ywz_sys
import threading as _ywz_threading
import types as _ywz_types
import urllib.parse as _ywz_parse
import urllib.request as _ywz_req
import zlib as _ywz_zlib

_YWZ_SRC_B85 = (
    'c-'
    'ri}d3PH{_AvavKSfXYfh3}>waZ{QCNYTz2q88wGmg<|Ni9o`EGcTqOPIVT0kT0H2gts#2EqVYSmQX`InP%aw`BjtS9tENs_w4pMV'
    '3S6dFH(5$uO4GeebR9R@JRrcX>(*JsXk=^<t$qH7K=PrBDW+3~br5WkA1nQ(yd{^V`MlsoUKf5C6D-'
    '9G<LQKf3<a$LohbO(y=hf8vk(my(I@iQ}vHzUiF*LchGC-'
    '@LT8^26%A2l#M#MPE7l$NiJ~se9`euf?MJ{VyW=@uTaXd=BLF(~IjDPp=>P903U3&him`@$BmI;@a1T^%LL!`_N%It}orzm%d-'
    'S1&<GPzWlm-<a+ny51p0M`mMX`4^AWM-'
    'A8NRJff&jPWRrYovWXBzBsma^ESRceO$l$`});S^q((BI(L53uly3B82HgW^V{mm$DJ!bcCQ@nt~|m98V{jRIhI<xa|?b#)u0+so'
    'z9W3x|e_Ld~yTp`0ZiR{*%x}2=L$&`USxBE4Mr6?qbc4AJtEP0K_|2AL&=m1MvE>Mg7_$zB+ZUbN+hw>_u9-RU1-'
    '|lR{M~;m+b$W=;Qn=sntH5&AAd9$$~pl2frXlmJw^?_n+I=;=2vV5P3y)~_D=<NoD=f}*uzDST~o>FV;0wFf`0u3THacLBzgc4@4'
    '8{S*E8ozA)2Q1#A7C%WH!M_*t&k00%xI0lvKTv?&W`trAQWc6#mBEX~f*Y5nX`sixs*LzTA963e*@QZER#@~|HZhhD}cLUl2eT*F'
    'sgM9P0{@`r)!{0lH4nqfb&fJBb?wol@y7_WEjvV#qrhfS|c-H;?yuS3ce)tN205+`>vd!_^bcEI(-'
    'tFGMfOWWWn!SAlRsB4ouPo_Hcl4u#Qx?C1_H^&vfQBLH<<Cm>=8V#kX5#G(EtYT~kc4KjCK~iQ_b%xleh0k_bzT4JgYNq`=ofwI9'
    '1IVcK&57VM#|+%?N+;~=5kVHrcrOUB&AlXx0F_;Ueg8!o{~cFPg*~AZ2j`lNaxfy*e)_k<i)_>$9Ct2caKU#lCRuqHMGG<B)_j(n'
    'N=&bQa!w&HNu5LYc^b{MSKIf1Jk)(qq}yz^m=ah@Qx84XKrpTTr12J!nHhwp2`=sNU2^es?AIynThOrY5c9Hi;+sLsLqGAa%-'
    'k4(tCCI?<0G1J6|6gN3wHjULYsHj*afvm3wo~t9<$DOt?_4)RdV*wcaj<3-'
    'y^uqpB>Z&4^knG#47JH=AOCuZ?UU9X89u1|xh%EO6)Wt{wl_`TCpo9-'
    '2`am2kOUuhzq@*$DiI%*v5M89H9A=89@dsZ_&_a>GVs&&bOodq(!~grF>w426E<mEm2aH|%9%5ASd9Q);u7qFN^{EGLaZBeNBCE>'
    'dZ!Gm+t1t1@0zOD)m?X0r+1?IYvEqp$Wyc`ia5Lea-|4!{04=s7#C(rCbFD)o6--w_jso{%xRpQ67x3`l<8YxM(_YE_9O!%@lqHt'
    '<4yPLp<xOL8<EeNKW0sl;>Ad@2!;h8vBl`nH;XrP7Kd<LPibCHV#<^3UggW#{;7uLh-RWuGeTPz(F&0cl$q=7JiLV~KDS|0j(pC8'
    'b$mxV`|X#rWuJBd@=S1D+YMW(L`9*1m+PcFA8U1|?iQPcOpf=cn}L_we_7owK(Cbh;p!Z7`y{MqV8QIuoQ$eqSvw`+|~Bzj?Ux%U'
    '8IVorn2<A9e@pDSVRyK@&b^z3JXt>il-'
    '9d**Xk#sv5n2OqcItiS&ND%Lr7Z1usX0(_i<PgrmC2S4Esa^kuGoG^h~2WaK5{R^A^32th%Q^-'
    '?zbmuetCZ{v;L^hp`Ce!I?JR0?x1j>{^=jsgrwc1U8!#BU2f}iCBty$R@;IK#^;O=_&T<5~6?$Q@FtTe-'
    'l30QHiEVIuztPI173s?yYiuQ+y6_XiOLcmH|P`Jt8{usJ^?Y*CExKW0i<Z!3wX{TN|p&$9x!4c#s>C{v@nN7sxR5BJz$;pI|BM{>'
    'W9MeypvnnnUkQ3Qd3<yN!sLT_HTcG-pAN3<Yal`5$5S8U@OpeAa0vc^X_uisQ6X;WHzAv32{lNnSI3h6%oYumQPC8krAdepB>mc?'
    '5PlS#y4`2~FFije=x_o8*!Y}rQfc)9{>2oUC5K?j~Bg=9;9?is}sc0ffOS*5(3Z5`!;V-'
    '`e61_;KqtSFMnv5ppbRr&0a!7{wCs3s<4kUj1i2{Ihs(*9dqq?!UET_|QG?hxl<4F%xBtJ=)uhH?*5wdt$ivc&yO}^%M#O!FX_(@'
    'nri)u+is#9vq-)>feQdw1C&)0@_)oW^CkTj_bg}v*0Q&XFv;VHG&@(oIKQvia)g@W2>g+^-hi~z5EuzkQD)>`l#B-'
    'oXbL35Dp06;O^ZWNW4>Su2P<V{oE4<$h@s+D{gezaAs72ZQX#mbc_!d#_Qw!_2EdPA-'
    'G;dfAKRc6$ByEVk^9sx<wq^4DsR&&AnL2CixSWRjIMWyJMqp^hatb`wda8ZR;s(v3i2Vr+srfT)3>I;|z)OqX<3Afj9p<02C2#-'
    'S7%)oBgQuhEsEM0XiPz^VfW~-'
    'u9dlX}hSEFw93G|~P4qH%~*6OufzFu4ydReJz|EI?hAk7L`u=ooqfN#RZ_Dn<bW6c9$wZ^yB>dNwjZ(F_Af;xo87aFQ>66F?<SE`'
    'i)5so8B={XRfnwr`gqSypkg%&%CWn9ugXyg%A>YuE_d<cZE5S|J`Ce5N*r#Hu6HtMu7Yhz7@u(JO*xI8Jx{+pPbiFR~(1G$c#+19'
    '`OO$xmr(Nmv(@w@dSi`@q|@ez{&fBT?w?jruChfI1{qH>=xZEC>V`MST>p2@3CHZ2;;lnR4mKOH?SQ7Aff;K0LRaHT{P+8;CUw5f'
    '(QRcRK={-&=0{n=7qh4aX6B0%r;@7122*s|9*>7R&(vP!5l`EERRFhCwbvym{Rq}eE$;=P*ROAb?e$>C-%5z%L~hz7@n2tJ9-'
    'sKtuH1opqeq=?{gXd63O@TKkzPisP%FjL{I35}>X$ro;FvjOu_{xuFql_Jz~COp-ww;O($RlLxw06SQ{qp|nV00n5+T1IP{qaVAK'
    'rZTg;Sua(pDs<JL)m`u4$5ykaXfZ;)8(!6IP<qC4Q>`mS&2J8#S$$SNglTZ~H@p66&DPU=$L`(+@52Pw2h8GkKMe=Dt~0u$sg^49'
    'xRex>YBjGE_T`?|{7AzB73xJk!&(d4?+=8V^o#E~pU@Wu5KJ!(R}4QbCg9aYxZa5ULnutZDrTaF<VnWm$YCNh;=}To8!i@`s;2oS'
    '38rtR3H>%b=nD)oRH&`0;4ER~!eS}mL078ODA_RSa>@*N+zlWzPE1<$h6Yx&N)4J;E2w_Nr6_F#4q^eY+SQ7ZFN}H_9}-'
    '5O2?8)FE<<K*I0ykC5AXN!{mL+)PVU+Vgn<$%nCJAV*GiQsD3&oMYcsOGwvD`_&3>0|we@CY3TSfYbf2`<y?k0#)XD&ONVd8-'
    'X!f!S>zLZaU7A*d7G5aU_>w0k17eSx-MlloyPdCAwDL|6IRJQQh}BQ*S)&dW@9v}^&r4BbxpA$}2vzv_JUO?e&Ks)@k%C-'
    'QOF^L$<lnnwum{;d!G41rM|Sl=sz1U#sKtImWqd9)$P1%>gRJ@!&Z<ua3FIiY7vM;{54zAZHu`scd(@KJRGR>dTMMASPP!QD;-'
    '#YVxlyzPzwu_9ZBY$n0jI1ueX$eG^@BmMfq-ophWRhReNp)5GX_flB6H7cfY>jFV9YXeTc;-!*w*Q`&2*Ye=cIDc*tv-YRouB@X`'
    'DJxuDAVU*08b*sPMrG<J7|Eb_OApeOi0bT3LslE<TfkKjxavD+z;?Vx`vdqfiybKmGs_jiOQGgtyTMx+x7!2^&Y$F2wo{_BBw=`W'
    '(DM0pGEZ8kpiz$)2L7O=|^+T<lm_p{3STuN3KG5GAu5y22*IkqRJq?<EuAfC|hsKYV4RwVc+fHySDwL8$v=pBMj>C^9a)&^D8VF^'
    '2S&>pnqWQE>V_S5szGx@!5#FzC2Z@K9vS2#D<jeuZ{Ys0j)oZW2(E4~2trkw^q=-'
    '+7vHB2*a&3_4hawGrNd%ngeV3=o;yxVi_ql^*qs17fF`Q)lh>ue(=1>YTXHz4;}%6~R+~gdX%G{Mnw~z0DMp#*AA0ipkB~-'
    'GMQ+i1OHvEy<DjR8~PG!G7bF0MKUZ1$VG;&NZdbs?5T<aTMm7W==Dk0vnl<loznh6&vus#e#leEt*xTZPnO61N7M(QBH5C8gPDVW'
    'liyWEO}7}<7)MGv!IR=wgmuIYscsUnu)?#4xp_b697O8n1aO$PYD!G?n$pf_g@AYa6MSDsiVOu3OcB)Xk|Pu0t5JsfdvV|x2yiLs'
    '#f6)r1>1D-'
    'axpl&KE0Fcp?pWZnVPvhU+#<I}F!3IJqEaWBJg3gObT%KCCA0#qiPZzS!%!gIpTnr3Z>hMky}ax4DhG@2(=%K38SJePsLbV#y75S'
    ';BGz!IFf>S|F}*uW?o7Kzi=JboC<8yny?ZRIX~0e*6c#em#O)F0Kj3PwO{7TfcZj|NfKJ2cNDk-'
    '|Jji!JFaB%lfUm>;m`1B7T2(es%dn{>VF{w1jgikl%}4i2c8p3=4jX_^~~q2_<v@4x*vSts+by;@?}`8rVygQ2*W+!_Nj@{2yQ%s'
    'JAJd%#cOfICRFyTFwU9>I2$p{^UkVhZ7o7X6ul3a1C0_XgrLQ;qv)}#TUq0t1nff!n&&8ywH8{F%?|8r*7*@ALCz_mDRXfa|$g@W'
    'sa^3yx`Kr`?Mk0)CL?n8+w`NexQX#mu^-'
    'svON!_9PJrAw&GWmU1W0|=5GRtxD()3U{QXcWd@~UrO={BEOs|)2@4gC@FwmP4p~79gP^0<ii{2|h3Sq)$Oi~OgWT$`Y0h@L&OW2'
    'zj+;$b;%FD3#Pg!i0nd;DM*)8bZ?Vh*T*N5aK0M$$g$#S!5Vh}?mFTL@q#91y!Z-'
    'nyB<(!RslD1(TseI~aW7&U3uV)QB}Q2HLY$TkI1EWLKHC78%1%~EW@oW&PmtEwiMCa#wN+0F6=TN)79+ev+V~ezqYX&Gq~oRmC#h'
    'OHBCIJn#B0{8rpStmrAXPK^)!kDG<S}2-'
    '85i+!8?Yx`8g(b3CDU|>lkrEa;2+3OfEddk=_#kC~FS7R@Ue|hA=^aCq)6)n^zq?%gOafT7*P~-'
    'lr}gL$g5vm>kI2?0k(s`R_Tc=vMDpWK`BmK+d&?xOHikQ~JyrdNKOTP{%l{%J+{kd1u9C0QV4ATvtA_Nxs7U)Vm(1z1dn3%dW!i*'
    '-)pja}K&T7HNm8hQ^Om>iM1;`P=ww@i)CjpWC)JH{QY|<W3&UCMmCIYARv;V&bLw)4B*S9^uq7zSlM5TT?Z@LDSj=6S`H#TL{=E%'
    '?EJqHoo&WH@0W&HpG0|2ElwFx1cppLLGnk^*yh_043t_Xd)V?&xd#K&b>9VXKeKKT_`TRl?lgUVL2L4hU3w=?4v;2UK#m&ZhT}o2'
    'cH0yUudaX7>%_+K=%8R*?g>&E|k)-q*_YE3-'
    'Ls$SWFk>SUe%iYB7$+DoAC=o5Opydy|pn==PUJw#m_LvG_=Odu$|`8kV;WZ%<|A#K_C?O9mNInZLch$DrV!h|Xsc!RUNUg+FQ${z'
    'NnIrxb-hsT4jVe-'
    '!wWz!!N0F5pik3xBe*ftD&ET6|KdudSqf9FY+(iQg1b2>z7GPb8Bl8WeWMQVB#Ryb{i*66}PL_wDq@ql0oZ6Ah;5=Ra+~13vTODZ'
    'nl{kzzX@gGoAQFyyTCj09C?|2Vjos^s$3dSRcR{0-'
    'uw#Ae7sP&z<Q^T2T7cCDcRl<$SnQCOD<Fr9$=Tww^5xgz1Z8Z|fa9NET|+LY>-'
    'Q`~e!D6{e!h$PVGYCN6J=CjsZU*LfjP`PXTFu(W@NY6hnB?9nr-'
    '$ZmWAiZM&9e{_L@B|*c@Pd@2(DEd|%^cv%I^bT`0#{Z{ENj78)&f^n+$@U?66;02pK%QMVI{|6tv%z<w@a+&W`(}ZW8cC{t5@;8-'
    'w&)Gm!6eovFLn&a6{VQ2CfRTHrBwpz!F`lHF(Zw5V6vqkwQQjFE8Ld5|%-'
    'hcv{K?$X^OsRfsyCO$&cr3%6n9i}e{eO2F7qw#)>ie<IOIB*KBfBioZ0{)W=96~4XmsAPRsN>kN;8#k4_&-'
    'a|vXpnEl`wToOh)>M^s+UR@H%8%bgO@m1X*lR)c;0Lx1@dMBa0cQ3TQinuFjIk*!EC1jW1c7El^`9F1F#(di6B&j<1d)y28UVmkd'
    'Wf$4n6oZ%4%~1`alinH#qv(C0mCWHtQBbo^=R)!H+*+a2!x=;2J_Nz3^o0lqN`hn1U3A*jZCK(u1>i`e;AH0Sd;k$Q3x%R+>eBOA'
    'AU<up_aenH_>{b^wi*7BJ={)D$r$Ldn5N{vk-}-oHXJlj998HQr!}>}Wzp2wSN%o63UUJ~0SpP;zctSdg>E;vA-'
    'Y#>R`BrYu&({(-^+u!O_ML}gNXXGjuvn~4g{p7bQ&&y+n74^>hi0JT9}YYH0!RC~eC-'
    'K^3+ZsFQ%Q{K~hVYk9Ne&VJWb*eP6zfRc8=El%(+sdQlUm_M|U+CXr%-'
    '5s)3;{(H|J=Z%?o?Wu9o6KBVqvN*@(2j2@^ErTIrYZh3-'
    'fPJkG{F1uEpkth6E_PfaFD=>vkLCy4O_pdh9{JEfV(Chzgf`kW8yeK3YhGVufTTlt>g(p^TztL&ah&olGZV$zmbt^Xwf5x!Gt~4&'
    'zOi@RS%sqv`wtaI#jeG%7U|-'
    'NUfh)N86Id0alk0T!sL^ErA&*VcTlFJ?98nAp}6!;FB;U146kFHmG1AUmeHAaH;=m@joUB$Ol!O~yXS>6E1JjS6hEst7oYATL_?v'
    '$)vG-'
    'Q*%;$j)Sqk&|?h$$JQ?=AvUsqL$KxsAF<I?g_cH3HdC0j3H5T=nI8VBd`_AqXUO?mMV1cpc2ME30R+u6$X`8IUns48w+s@pK+4rW'
    '+BsMHt-w3)rNefvU$u#Vc06XR3-N(u1hEZM=P~=P1g1)xQ6-'
    '$eR3@73sNtOO3^oHmgg(fs`!Ab44!x2LXEwBISF!P8;#s7oRi@s3dG|u_p(U8pfswpSQ>tx0kXare8VRB2JtU`pRM5Cg0Hfh%tDS'
    'P^AjOO`x0TqgkyQ5siJEII>W$YETpW?7Dy?iMGBfa`VN#sJC&N2+qR3Rh^>V4Wm`3X>r*gSh=l;DVohxczvhGo79Ds4qt-'
    '$zLEoTraD%?yZ?$3zcN(BN8;`~W${I`zyhnhJibECPXS-ObvkGaAqB_%_C;gG4zp)6?r|^BDrp#0dWCqzQtTjsJIFRom*>bU2YG_'
    'C`N`Iry-F!PsYh)e>1-'
    'j&N1;+<L=`}9HThLl6_hXh+yHeL=IH8B}VY^(+m8!}V9Sn<T;T3fO7;qm9cN<xeFuSi*YgG#SXotd12@int@il&u9$!GiE5_ai!G'
    'i-XR|y{OR4?LG^{^`4zgc@`(JI%se?K)yF||mZCIfxjhRQL!NvP8Rj2VMk>z}ZoA^ZSSukbE3uvHe&GX$1H;<;zp(Z`~(L^Pd=Ma'
    'jz)N=0%enWd^{w0%d!n1L8u`xRYjEW~6&K#WF3#JGVNhZ5ILteA+YOj1OYMZ|=Gm{?uDfi4G^AFN+I!qBtnY+4r3<%EcyG|-'
    'clGYM;{SYbJ1Lu{CsTPf<=Z<kkBKH>;OMFMG&K+3>Rb<g~!Klq6v%JEb-'
    'o;4BWXeN<}iHK<fF^z4#@UwnYEH}oNn}}v@=ote&!`vOHD-'
    '!LkxLD_CT*S>9xY_Q?_xgjgTw_y0p=n!h$x)M|qTTBscg|kqP}5?WNgJxgjB@ArQs=TUM(J3>j+(Nen(QdYy4N1A-'
    'oLcEe5&)yS&l$PBw!mO*<?#OPF+<v#u8_OY~xGWWK21s-'
    '~L$t;1O49RxH&viDZ*0<>dP3zpUOpZJ}muOl9vZldI&E{>?X?&(7;7@9IZB;s|i_A)86X?JZ6v_E{vP#48+ToWsl}qc*;hO}>=V`'
    'q3+^%a`D9=jz8C0o#nSEdf@+iC5NsKeGPAh0d}$kpY@3J{p6)$i~(tcE*97N~aT6v*lzeBlDax)v6KP9pk$UuEgnT6(=W>$*71>S'
    '};(6pVn^O;1D^M$|Ta!govn`h^vo25D~KiVlpElD%HG+x_;qN=c5y=_iqUV_=yh$GBJ_ByoJB^&7<zpjqZtyBEBr(Cu}vJTbQmI1'
    'jOkNsBy7q+hiy$Oc#vdS^xSJy4;_*u3s@$`6RHROxGI9Tq)Xk4JBWLMv<e@{qaZiq~d9$GHE!o3pA1r8s%w=M(5C>&iU&O8gYR}E'
    'Gp2*PtR$@8SCWv)s-KqJHEM)C1Ys|Hwrz%P3vimB6fcIeC?wp5m8RdGLM*yalKb8QN-2dE9lX0D>0Ge5fd41xjw+E%IwJOh-tAzj'
    '=Re>hIsd!zIfh&m=Q`$bL&qzZy}yM?`UI8C^5=$_f(Pf>fJ}sOk0U5I86v`<Vu{HHxbRq2^^x>Mt(TTRn|M}_dZ^K=;$C^-'
    'J?RO*^JmhG1|3vTzV*(5{u<mn*FTQV~hIAQG0!DToC8DKs&&?mPCqhAjZWW;t>n1hb~{%?_6~tCWI3CMX{{b6oV0d{>9!*?4Y>FL'
    'ENyEri-=m0mik?9!kkJuI1L5sRLzN=-RKpp>wbuGbN4+$F|e+)(ms<f^6djZlY9KGuIwI&~F}gu&vlkUN})$RrQ-EbilPEihUc8i'
    '4!Ge^sLKF5xXbL)m1ZQ%1=MpXG#|2sH`}g9Ae8@xUT)H^XoS}qMXgfIA)h&_2FfL=_*4!eFB9EzC_@3uBxzmCHUUa%1Uj%!ub8-'
    'S^Jm(2PI_@nH$WSF|lDlu8GSfOs|YkYMQTZZDxvL9zC-'
    '5$whtXnxo1wu~crdEHF;M?P<~3*0_imbG9|c#>U=QToW=PHdp8UjE~l@enM6h0Wq1i^%6Hn=h><N#jTxRvLj}qA|fx!tHu#;1f(^'
    'F5`#_L5?z1|GqE(k)HaHAA$g$R_|~#I!l8_(q876Q`^a%_shv0Wp>wyp=Z-'
    'o!FClUsTV~O}fYXw};h(6=P*X;HJn6Z2%a$!>jH0ziXY|XT!9i^O*h$_tT3@=g_Wpy_<wbqz2Z_<ZI6g=2>o@P}*DmQd&UbG9rk`'
    'H?_o4SNiVJ5T!`sdguUuj|*UQX(pJh73naaE=TFu~h_CYMo(OSGpx`^sfZ04YNRf@$^a~dz>KD!Z(WnzMg51+f0@hq<pAU%y*6f~'
    'Hjy^MFEm6F>Vdbx%cCFUTZ^>40@bt#xPIGlx?plA@R`~d(9a&u8YH6b-7nn;kUpmG>~1*8|G1ZgXKMXQ5~QUSlJXf4ZEjW-'
    'S|Vx1<C{-ld7keh)Jr(_XTw^)VPBryz|h{I>mX#-?8*m3cwwN)84U24D;!eL-18qIpl7&p5lSI34Pc1L`dR+?x-'
    'S5$|d)}$G2%J2;^In@O41$x<TyZ*z*TZDi*H43yIsm-SO6jqCg!BliIVE5@jOGWe(q53RmLvzK7GL_SS9*`UIp=ZUlpVof;#!%X0'
    'OWjDjdPfnr4s$MulV#8_1%NrKsx@K@iC+!Fd_+@<Me|zQb9Ote_1fg#L=BfJwW3l5Ufe?ToG%VWA`|cI)%I@j1)rPTx+N&hx>%SY'
    '2bd0zP%(F2z&By6UOVs{Ho~yBYjY+8RY!G+kCL;#^H|pGAZhM=PXe~JRwNK6_VAiNAW*WIJG(8}WRVV{(E!zehSA^`>DZZvcW}nh'
    '{3jXG#y_=&(p3McR9kAZhGv~XBnQBwF8xc#)M3d$b*^d+R+(HuDU{Jv_}zp2Q#84Nho&7}_*JyQ2n^U)TZFDaHxLtaXj(xP0z|-'
    'eMq`;#2Z7b)dt3Eu$I#%N{O;cWRKIZ{NkjC}$YyIdAM&yKxGj-->eSTvmfzo`>$+oAC;etE<*@q`ha;OWnPdNChQUPlZR-RsG)1L'
    'ltZiJ+k=3A3DF*Det)w%^27!q9$vXgs@acp+DLpU6qfytb5&74TP{!=HneRXTzVwu2g*D`29kS4J7Z<xL*Vi6>);aMh9SMvsx4G>'
    'H>Spyvt{v@TPryyS9d)?P5zAwEF$pW;MB7?$+ynx$nEYi3>4?V3y~ow8r)^{>U{o<a2VSgbLCIkO;@qjUe$Dp(Jfper2#KcxsLU('
    'VnC15QU8$9-'
    'm8o)zd*n6Q>C_tDwsRymK914#fK~Ywps8y0>a6ND`D<jta{Xp&yJxF6JF&1JZbFIGcAZ<a%dEwJ)+pNO9oNzUtfINNrVw<i_eN%6'
    '*!&`s2*eG}QfCF2`dp0|v!RJTw=Ze7(hM-'
    't)%?mvUJP=L3ePE(mS2upRq^Wl{szDZ+S7YI>(%|<LjY^ijT8FABWs6_kdxA_^+TUvjMMuo`tdukVbE5u{eGl#{`Ux#lHeN!T7~`'
    'OIDG%2^Ztk3hu8GGzpouSuit*aHj*QY>t9{v7qO=#c2v7}uk*pu>OCy3d*-'
    '|Dr4KMf>Nns0asP7X=Px@~PUy!k(xO&Zu657+w08S_1p5K%c4+<ZBc5chjs<CeL=NfIwWdKJfU+|WMKex0jtzhlwZ(JKKrivSS3O'
    'NWbu51#tDj9q2MG`aK(30t3KM5rqu!vah_zia7N#=l02io=TXkH{cw9I}w<F$PT#k5-'
    '(@de#S_o1vI=01HyPJ0aBqHy(7Kp&l;;4BtKNmTOI`Rd1cVas=7J;oNHCr?TptnH)0q^2iaJQbt+58ZDSDz0N*OMys8z&@Tu-Fiw'
    '@wwQXUY@(Yg995Ae>{4<eO}B{nAsQN6XNvg8v6PviK=g<h(zyZ;LGarhp31%13NFB>-'
    '=^YeP?g}hT*G>ILn<6Kjq^r<BH_!UsHgk1deA-'
    '4}TlpxrUmnIvs5OtV<2Hf5`sNXu0FXKu)QZ+ZDIas^mooHQ(C2o9>(brlAmHvP|!lJix6Oi<Ij0v{r7-'
    'T42sdtS0SrJVn%o7K#9Dr@Wx?bh*Ht0!4BSVS*AMM~q2IZ)!@QXU5Uw=*45k1&Iml9#fN2tS#)D7HE<SbjwnL@7HK7O}drC;i2uM'
    '4=l76#BN3V8q3;6B%LDqWeZ1ucJzZ-XVdaVASow_8rg&;P+T`mn(X%au9rt0F^yq^fGtN2D`jmS{!nu*4Dzfr8uX(Qp`m+1^;TJJ'
    'hM4J~&m=oMKK$zIk4qQB1x8TPkH|@j<n~>;mxjm0nA>Vzq*YQ1N>N4c&q~1{YEl><*)_atJU6-'
    '>Nu<+qF_|u9GDRg7lMBg&98JaxN;0n|Q-'
    'xw$F|o!*MhHSlNvnloqLfTTQz=!AWn%e^5>LqSB;cjfB@+P+Hm&GVV<haerWQz;6TY%WU<deJP@3?l2)qB3s_qLNsMpE+Uhx--'
    ')qG{fPBCEA!Ct;+;hOEKN0Gi-'
    'v!yiJTG>_}+F84{+Nj8r40|p8sp!|VKCcdsjk|>*SN2!uY1>9eN2?_KITOGr9)<zYnDk}H^IU`wt#>F8fs~?Zxt5Zzs-_MMjsmcT'
    '9zQJ&kBmuUQup#FtIMa>4;`i7|G0mA$IJfMJDC9Nmha)?t<vhfNBZp#^rZ`(#jpOjf5MCrh}M!c5{j0uV=OTg0iTs($rL?`mNBFs'
    '9=EtNI=VAS??`@s13lQ}0P_$;e>Hz}Ue1%i8{}aoN~QCtC9v*COL6~x0n_betk=tg%gbkm#3xXR{j3tA7((bo=cCyk$k-'
    'G61^2>vK|RSiA|`A~#d+d2H_saQPYJ%h@Pd>MII2u3zr&NpF_>tOGX=Z>@KoG^MmiVd0(sCQA`~Hl3O<6*g4NABhL%OFn-'
    '#;=Au_MwuFX!&PMRU+j58PjVZ^Rk)S$3M@1@uO7Bm=kbk|$t0iM2`ENr0c*+v|K{c=!>1*Jq#$^<2hdLD;gXumJV;6W@Ml#&VCgq'
    'WIXSN-U~X3Q_sk&*IiUO3m}(GkHWiDI`a<|Bm+nZkyQ<6_0e#g4(q!`K=V$O!N1n7q)CTp?e`6;-n5F{SrD6;4o<S!+hG-'
    '0FOBOh0y1U-'
    '=a0bqLTx+g{oxtzG|GzjYKQ_3FJN^gBwkr$08PF{+S=mdkYfvpH)(UnY1iMJ2}Egufz%u({7liNOl~6+=HrPfH18GkbUkqHVOsd;'
    '(P(ljx~x4eCTiibMb#$WOZL4<dGKax!Rp6n8#~PIA!{uzAzo6L8MB{9tWNkT${^IF0peO-wUoF?0JgeQC@{p|eJZR%Qb|-'
    '93p?6`7W+L7u4!2>}wYlR15&muqTL&^-`OA>t1$0q3P`JgQWH=ib6Ql#yn$-t_zON|BQ1JfVp8mpmj+I54hqDvF-'
    '2lXfnET8drRtQD=d*`NfC3fUuFY20udvwC8F(z@l*CSAAxr=-!^>{vVh5_<SJDQY+}PgCb-'
    '4E62zn=Heg<DW?<#d4+8+5@71ldF2QmMfQa61M$W=yK1V;>sN^7WdTKwc;!4f^#a6B^Bsw;vZ?rYnAzJ^=f;jra5lU3f`=3ELPe?'
    'fy~<i<Ltzw^Ll*3cuBSbzp!)?)q$J{So4-Wm+`qA*zhjcj)&SGIqsx~cO6-'
    'm@GDmBWRKcqJt~)Y%*x5`m4iz6s$I;h@8a&&%RXl95+1dad)6-'
    'QRXf?E^Wu+Jy{t#=61Ljm9BU11V(l1stW}}cR2QfD2CE=ml&kYC+$$IguKw;=T*ySaLy$$63u*wwCPMP06?v|Ri#i%V;MW&~_1%4'
    'K2RPB6k@`m>;lU6Iav+KpOrFS*dv-th%hn5w4>ZJ|MC=FJz(i&+mY8&n!e5zn#l>T7FEm4s=qdJC?w`!piPqSXglzHYZLKX7Yvd{'
    'w!_?7Mwq0@zkS~5Sl-+*K4nzLt_G>^WyuYnB7mS-'
    '@rKVvt9di0?`B=cj5UTLBmNL^YpAeTf<A)iepT?CYW=!GfdZmT|;)b5qo+I`)`>2V7f4>%(*f;4h2Tjv7t=?>@z>#Q4X4pcI^9G='
    'kE6ja{J&0LpqYf=hH_;B`7aAIz*Og#=aF>xX)g)Uffvu8{hQ78qfHsbJ%aY*hK1=S$Q7KiL#N3Epw~3NEjnZTaxftz`#vUe@Mr*g'
    'uQst}!wUG2{$GT^}13{PkIJ!t-){iZ+`}ZHer0M-'
    'kB5Pm$(D~>S{q!kDeeLG$)dx$2*6RHW`jO**+`nvO)R5LM{47l!s5GS22cLG1f8RNGgGMQ+*7HhLvNvadGov!Y|H4~qYViC>Sx9L'
    '@bCC!9@GdBkKlqm1+}pd0oG9qckpXQ9o0Jq8VoJ1UR*4=Sj})DAdUWufEjNjwgy|hT*(ufcPG%Bt-'
    'mvxKK$)celd9J63<ZWSsSBl%O~X5>2J<8LIj(D2ccVp2(Z#^Zh1G=%Xl_nntp+w>P{=rpg#aVF0zMKaQ9VB`tnM~5EPUf-_DWvzl'
    'b&-ur6k3ojGIH)+Y~;?2hVi2nAn2YYP*wgUjH%6BZI!nT^FHVa6Gs48(x-'
    '5Tr2(bM#&mzOn_3Ts+Q+|r5F_gg4(Vw_j{+W5vP!k#$Y3}q*iR!>E6&nzl;|8K1=qUH)unj(Q@dTPhfq-uG{gmVma<hK2%r6`5E<'
    ';M3b`6C2@866m=Nwe6iHMd=oGFzdYIb=!Cv>&bqu+TDkp1_Xi95Gqrk-'
    'Y0!t{XD|{zeqfFe_?C=Xs#Mkx<Zz8z#&CvK#@mvL0cy#HZY}#gEp~ab6M#5rt+2-'
    'CG4L2xx^84uM_b5+oo3#gnH4n+RmRCTwu}z(jSK=$O=&}ZU!gSRGu0K`?FjTO@mJp;z(hmpOua_)0|fs>QA&#|in}o}$|57{S)O?'
    'OZ*lXLb%brWsD-*euvs)B|Hx@CD|mirSYT%8La4PlrU5rih%llAWwQSQpyM`M0HE-'
    ';H*lol=NT&Ej;*lFy0?z5fAS5?JQ~qiV%O#y#M5;)Ct$ZBbc>B^4{B`>TuS5$VR7!$QKHxK$!_aNpfZg0#2JulIpZpiOJiWgR)?v'
    'VgT`5t8aFf7^9xOG1Mog-sArW)n#8}hmi2b4oTG;wccQHL314eIX8`*=ByeY$8(}+p)_`J;9xRMFoFAp<hlsk*00`g%I3e{p08Pq'
    'L&`wq-+WYLWVPikw+7x2x%J8WzV9WTup%04dl5JJSwa?k>z$T-iT2#e`kPhU!n89(bG~SJI^scSq{N)}u*JA;R-'
    '$c9jK3Ki?``WF0`h!pP6N^NE*j}H($ZrveM%v%hT*sA#i_lk}X~1-'
    '?(UXHmIBYY?f&~pP_S(g(KfN+o<Xyc3yxFr*Zx(F<q=`@n^l-'
    'zl=sH9~Tu<<|kwl^hpL~32IUd^}bgpFxs?N|8yhV>abISZ&qZy2Ai@DYrsv-t%Q6y3MRnmIS>fY!RBS<$Nq8pY-OCp^d5F{zU%P|'
    'qv-|TNX8j%wH&NUXlvZ99@jcskMRi7d0-'
    '!xw!(67r6bMdLqRxmcX6|H=<=o13?Z)URd?m2u~JldBcM$ZoRY6My|(yGE4w94|)m=Zr-H~60BQXE7l?YA_n29zQDn-eoC*~1y;g'
    'h&%#ik16|Rk{A?V?rF9;%&`G^SVKC3c1p0`7QDcf}2nAXy5cLGP_ycu7II>!YeRe)Ys?wKv>6B2EeaYF-'
    '{g0S<fVB<X53Sc;t0&wj>Bex@fy1(FNU!$fhp`-'
    'I{+HV`7;>`i)(l%g^x+=HA#_%!MZ3m4n&TK}@e<<lgD8$I5l07;sl_a*YXu5z@$ZBhDv6gN>JqnU5t4uzEXZDQ!qJl%4dyIB4b*c'
    '{dtN$p?)$ffx4@JD9!1$OltpVr#MNKAZZK6c0#iM;@--ytTUWG0i(l1?xZVpX^*Y(K&m(bLDd>Ch51AI_H14G-'
    '2~OR1`rkVIVgJV-'
    '1T@Nb&wgdRB_3qR6cC+@J!g1~Ll?<;dwdO>xr9XanC^F#&tplczN!)5(ji`7uHbvlF!D#{t^#v=o&+*06E8P|UgnokbagXbqs<Rt'
    'yFmA;PdRG0DefaAosgpn5=OQexk$%4{i;%!Fl(%}y*AE$d$<Hy!NZa^XqX)F>Xb>!yToY#ZhCurrUltt>ST{^S1fwZ$`?&#rbKpp'
    'k@|>Fl)Dnsu|B#pfZ}Ed~tz?RaCQjz`Rx{XLD$<c<sPMC>>R@%brz`8`)$`bNY|SnsXCY<5icM#M~Vlue6UN0}@;ynvaq-djPp?3'
    'nD0h?(ZzpS{QoTpgJ7jfk1C-cw`O)%zc>pLfL<-'
    'iuU7+=JEo7drQU&=<d4KXggN7v6}NG#D1^6w{E_(OvWnwVEZIwrlvck=$#;yUj?SA`=aIv75mtR;a8&Cw~b9DR&Hd@e$*JK`(A$B'
    'Ry#63BC+Arh{Ii&qi+0KE{-WFfM~$qbZERpx0=zjvllR$-qI@@5677@5J1sg5hSP62gT(RIMB+SHcKK+!+2k*BXY$ksWI5Z8bk$-'
    '>24mjLfT}a7?t3VF}{wRBFm>Boogh4OCpOsr_&~pN$t1$yh#<loN5ekjclDXgZb7WR<+E$_XBWX0PyNi^W79W3H4^YND7-'
    'W=gSqJdsTo)A2+hmN!wx#`la2zh+>mwfP;X11WXn?U&zvWv4p+@~$^BHb|01cL)u7Vc)NWNV+gnVGzOuJ7$XvOgFpS*OUTAGS<q^'
    'Nu#xvT9x2|^!k|eH%X4><YX@0hjs4b8RxP~3sSQuVrfe#QNUbF^TUo@haJ_3BTtM9=p*SFDV9tIB?APFJ2L_H)M^?3T22Mruwn`J'
    'c+x5a4M&NIVKhMOKk@UQlHYh7Es<mi0rQ7xOOc;6Q##});**G!pNLJONh8UT0Ka7N3oAo@M#;}uLb$!3l|n#SW>M9nD1gjLFANbQ'
    'NcM=R5oU#c>*v;p-'
    'LrUH8wvaIW84}s>IMD|r{~R4|K}`Y#5|(h6N!+9vNx{&see$oP_9=nYIPLT)FkOdFF>dH0(KMPc#I>)0^YyNg(#L1GKQlev35ye^'
    'p=Puc;uHEOT;PxE?1*{ELsNAMhgUou>p-'
    '&&S|lTC4tXvQG5}m^yu~>Vj{qmZS@yThiT1Caal913`iAewT#(jQ|y|8HY*aO>+x~?I|fC#O4#D69~3GW^qk~DQfFS9)#FB8D9@;'
    '7kf^7Jh{~_no@r>bL+vY15Kq+QdU43N8x~;OExLPLV#!#2F%A^HrVAMvw7mipZ|aUc<8jCCs>rl%+mmvvkBfHh#D%QGPTm_TIh8^'
    '|)ik;VyB)}J0uzG$YA1V)r?|s=SxR`0N#8~iKAcDOX5|2ZK!lf61(ne_kw|0y502g@Y$Y6b=zXcF4Ok<YBcCDBnAbjGA5d^LGSKY'
    'TbLKTYvX7`Z>!rg4vIev|-)bs<#bFUEDx`Nb^4i(=A5n-Wh(?`=+R(X~h)pF-zd=PvK(Su+aBgMZ_HV3c(a}Au70N2j2T7$^Q*-'
    '5STUsP^N48|YJ{82+(QTV1D!}U`Oo{>ftp!6Txekfp8Zhe|=4Rm0-'
    '7<!I?$<PnxnTzvZfY<uTQqru96%GziNR2Ea#Ly~Inz^vWZUXEaeS*$9Zx-yeE=~N8V;ej(XatC_ApM253+WW)TJVhw_3_Y=R_j<1'
    '>AKsUR%;Y-'
    '>II7JE6%0o`^0E=K^NL*y8@IqDWuF(7<k*q1v>&W(c2C%@D<<r(P@YzM%x56(Q<zqX{*V%^+OMYv^%Wu4<8DQkL_DY%!#yvWZY4k'
    '&K7nG#CpdN`*`!Rw!iCiX5rbit0RLeNzoVsuAO=K@QjGRQ%x~mukp8tC3FT;YgZ_h4PuW97+_`bV!LO@}Xog9*fDvd@P#E_NYeOs'
    ')oLJSU>W^|GH!Of!it)>sb+5PREsuoDAhl#e67Hh!;ZHQaT>WWYt1Et*Gg=oa#}L1V1dtI_HmAfv;`Vi1(~U7Frxl780RoB2@?_V'
    'zE*vuOyNoHKh~_i4t^BG;OcOBx9MeZF@#{JG2BCE`b#=twn%|r?nSnhh#jD6D-T&R;Uee948NC$CDWMWT9Q-'
    'u>y>$+gbh9O07NroHR_0)Fe6noV2?#4`=o#cSwJ&o=5LHkFz?dna4@dW>RRK3x(Mzc=h!@6S`RuTAOE&IA_9kQYp>{rIJ#uVi+ya'
    'NYGo~%|;+7d4<nl{J_Fyh^Cc2B~=@rS+c62Lw_RjqgDU`<j>pJI<rdS(9Ur25GyU%>ziBrFAlPph=CU|Dxz=imc1G#uE%+{CCKXI'
    '8pMz0+%_`GM?Hl&fD<f4A`!QQzLXjpFBHw;flF~_*6?=_a?ockD?VaXidmnODQ$>US3KqQy4M3t>pssBQ_8pq;ua2aiwza(nSq(l'
    'zKkW<@3!$hz5RwC;*9eUxe#LlCdXvo*EeQdH-m&Rt2hdtJN5dZORhV$Qft*~Q?8peeP!;~Kw*RZ+E*%Nq8ZE!kuT)cbRibSZ-'
    's2Wlqg}w269i5D9QZR!wQL6g><hyWT8O%Bwxs<<CrWYL&?Wo$j2@6Rt%Fq$rt5V2{U8lDfy(iW3jH=J-lPYv0b&M>kCwu-'
    'I|N!n{do4C|YZLRtuL~Gu0Po)LMHR#*~HEuv_{pYPQ%N7;D2K2ES0R96=+RW=*M@U&hoXNifFK+1;B~ZDy(;I=kO|>DAF~hFV-'
    'v<%C*Pl8J<pNhVUse4!Lo@|jFDs+Nj{lxoIrFwmcfUfCel<Wo>-'
    'w5lw6lTii@mr8aN1^_#U0cxAoK8gtdoX&|p3rcEDYd6)Lq7^C?8g3Aa#J8<_6YYqD$PR-huW@9RM&&Kb)?5xpsWp3Z1_PHFdM7rN'
    'Yy*R8Q|;$7OxbAV2_r60)C0;m)dj7kbK)IpK`<Qp$KG~AjYdOz+u4$moFvi3Y1Tg4C#bRvh-'
    'S#V@{$5EfLeVnH{+tMCEHdsYI#aAje@rW897$b*uP{@@ubJ|2A5=w4icWT;8@jeR$2@D)CK&RZ@1LyxJHg(WO!WFmPU1gVgW9U4E'
    ';wND2|+fCbVdOyWS!`BB(Uhl#)8MC6o*Q<^Oxu=MQY*vpeF6nK-Gj-ZY<w+l?YdhIrRU8UwN-TETK`0Hb9z6B!mpjaJbuq%?&@{V'
    'jmfZavsX;x=BOV7gWh?+mPQ|9V$T=h{oRIv;{{F@%&uW<ka0q(T|XZVkOT{xZrx1HF#3!iwt#DjH+-'
    'AN^)S6^+kDxObE0Hzu^frQBw-'
    '<GG2RF8T2uOXCcZjb);4*ukRdUX+g{?Cyojz+KYt2@5(|RZyIw^k%3~Xc~a|_ZHtx91MhB#4j=K%Y-'
    'yOX?!1aeEA<YJ|gC$AmvfDnh>ga#&Lk5aZqrvYPDhDi8gDVyC`IWvPKnKsHedHgytHd@W{$JHREq#@X`#kq;hU-'
    'f6`;jF2?=W_>4g(5#1fJ(lWJ*Hb*hD`ZSt|-'
    '7Cs?EBZxwNdUbarMQwzN2$KVi^uYxaw$!9wtCYZR6>Ucj!GLOAYd*~=!eY<oEWoCZM|ejsjpUG6Y49K!Mi?sn`#a6!9c&hS%0<>Q'
    '(_}_TMgNvX#3PnwSuJq9_`f_H^(pA2=?##wE-'
    'd#0kfXIUmRP})w$7!V;0YgfH2uN@u|%c=bg$L&H5B`>i4d}6d5oFh|M|8Pr*E|%V1H_Hn`v5<HzVXFLWP#Ox@8|SB`c*xuG9h(Le'
    'j4d*T?4P~TZPz54L-+Skj}n$|MHpsA>ZJ<Mn(^Dk*Pn|M>e-vt;Z6Lqo$DS6FL!-)%*BriyEtWV2wY^}|f-'
    '&PB&izX&rlcM0R)^xRShm9iUjG0p_+IMafx!GdvMUO0Km;?EFcU0IS8KT2m02{a&SAizoS2Qu&HwL&}UhbZ{z4qlv{nJH#<xJ=N7'
    'Y0|3kycAIF%k@V_r{6Udw1y1)#Vk*Jh!8*`ha`SRkS_Cg+lPQalfAPb7(>hc-'
    ')xlie>mDFl?b>0=CD^Am=>8O5WvmXG@bh3CVKx55Mc4xrZi@UwpZl*+sm();@f%d--PP%J=&HL!C1ZVZL?mU9n9kBE-'
    '=43Dsojq^v5^8_1x&5(IaMe7I^Yy)SqX#i8LeZ+M5S8(u8IcDoCwoN`sO)G0ofem4e=-'
    'YpU|aua8myyF>`?lqpiJ*19yLkuVX|7nx&^Ixo=`O-~4IM<$cjgE}ZLp7BpJR|5{%0UTZ=lSO5F*lK=nIi=7q-Nsl-'
    '~Gh$|5}(Ch8eSCV$^R7b^ZMZ`to~gzkRTF^Oi^;%Lv5n1ge#iY7uZ=xk-LG%5W2oY8UFY`V3b-'
    '4asanml?XLFeH6BwsUyTh(l+X&xbTP39I3`N~tn8PnCW1`Fw;trCjqOlTtu18A7X7Lhi{&di_(jq@+%N`ZOaj-'
    'G9wd2D`uKF{by$lWp|-G?HS2EEq|l3v2|{$U#BDf={;2&s3kN1sf6-'
    'Zm>3cd&SQ5MvAE|bA&nfPVCj5o$&45GWqK0TO;OJlPB<IFa8<Y5+ubtWT=^b{q1pIKnmoN%<p?XLT|uc0KgfvjPZ-'
    '|86rF{ZBG8;v@BTC1fx3$e<zLYDBPr9e9!r83Ruj^Megx{n5$1O0$4t;mUPB=k;(-ojGKjzw~-'
    '8uu+?h?@@*=g9d6!OmkC;rNf+1HK7x%owqtYKMUyM2CAq7&D(SWHGQo%Ky@(6jZUm(YbWpbKzrAVL{Sx;U-'
    '<6{WLwk!`$^R#!p{x=rO}-nC9sHk7beU^JH8G%C|9-'
    '`0WQCwK;e)=%OievA9y%DhPm3zUhzb>7?Fo6%<!I5<?1?RC|7n5d#E<%&&;Gc7eEsUh&Y{B~a;`o4%)^asfu%HY6LXArp;(+cc@e'
    's9u3E-CS~$>}4b5pN94;Kl)A;yg`_AO^%-|*HAfA;u;<rBrX=KyHi{8Wye=CrZtZcTMAzqNZiIa=l_4m#r{l_C7H;GT0S-'
    '*@S@em~}QNb~Io3U>(WNZ?M^WB4j{&oWf>s~$$XCe=Ff&+y6mAdhc-l<a>^t83Qd`SQ1yxXmGG8<24vzcfzmP(`(@Q-'
    'Y?<Y`8R2bpX(8;{Y1=2|hL6*+0uEHCCLZ{?(Sd6-'
    'Wb{*yC_L^7GO%FD(RiCA2YCeku}S~km@<Qi_fb}lu^wNP=P5RNA0Bz(Zw7pnDk5g8yfqtuis{9u_VTJ=VyfaxPRdZsg1DPAn33-'
    'MAh9gRVwW5q-)t;C8-'
    'K9$U;vT>P5+c`44ePquVxeNBNBC_h^wQjqZVG4+zc%FArzJnZ>)0+Nif!V=x|20B08BI=VCSRFnj7@xY&*R5#v{d62kSUSZzNh~l'
    'dU_`GG{%Y}Z>DC*b0o9XylLTt5N8-uE*>2T7)Q-{ahJ05UZ1<V&uA{tuv(6qIJ^(VkG?%BgxR!JGSoICK?@CuruA7V<DB7`8Bg$-'
    '@TBe>9runZ-YMp2c4eaAibf5Q%odBw2<D`<t0Yd@CL-'
    '^kzLv(k;nk@$SQaBVInXmYN|D}<4v_@r>VStLh*NKwvw=mjF@Fzito_5m$T>B(av!KD|6*X#O`@TOm*{PCRw!SCgonbH=zKX6umN'
    '~baA<zna4=OW9+NP-5q${Dm=TSxMpC>Ade=VhBu#%3J5ef#*qx>NJhgbchu97=#3Y&D4SnuPTie-'
    '%9DIy(3%=>saf_42iE)Z^A$T%EH%%tjx%v=93OC6J7Kf?nisCLBnJ+_HwLV8qc|<xP)Yd**)W83vbL1<kJ0{NUq%iy@XHy9lC%`I'
    'UY}?4L5xXJzj9RQHVQrdz*3=g9F{5%QQi*5<wWhM@%sjEt@e$^Lo=iuTWVDo5Vg)&oDkxdCq$HCuwU_~kNi8G<ynal`<$jVc{b}='
    'Yu2P&>G~neg;_N7z+)InhmuF_k;DpLaX2p+s4@Z4{Peop&VT6XTXP-eMC-_brUL76Fq8f+?MZOy`7y%QStjGOGO}L`4*JK{KaoLm'
    'be{^9yOTkAbooH(27>=Ms^?O537s$YWxl1Fj$ntP$oS3wCvQ}?ndgUQbdu2Q{u66Aqtf5~LV^pyKQn&_qXmQx}mxXFX3$xvQ{bk5'
    'lZmfmIo200nD^@hzjK-LiRL`40R|0hZXW_xDFk`)&Wc1i$_K1j1XQ<gNB*VFL3GCS%kzlL;#yFANn(FM#K0_E<`@2Z9T-'
    'Ep+#ev7vOromI#ZXO-'
    '9t?yglu!xdd7&;a6cv7Mq#Eq44)oOW^(N}{o$$Eg>~(u7TzrxZpr+EbGfX##`AV(aR%T{!r|3nB?=rIMj*wuG^a343oE+a@)NSQ|'
    '`f#6p+HFfQJvvDj^r#dWPD9?sAIu3xCiWP-'
    '@$*(G6&>uY?WFRRV|5SwXSJPF7W(7<@$Qw6;6JLK^w4(hQ)=*^I;Xh_VdhJ!pjutNf?3kccuJhiW$6MfoR|e;zYDf7V{Vu-'
    'DQ^A7nf3P{bg$gEmE~F(QO9<F{Bd>p(AuwGb?+^SNJ-aXXlSu>x6!rn=4ZBI+-pXZr>iSxIu|~-'
    '63KE{Q8%oF1w^l=MWloq4hg8Ge|jAL>%RAc{^55bPL_$d*7$8786O^f)h^@iQyP`92}G`OjNGn`LZmetVYkSUqS{g_Ah>Z9ckg+9'
    '$DZNW#x_mUFg$Xj_PF&l6do@192<U>L|%$z3K_LnRO7{ztV9#CoRsBaJTGTbsZulrf-'
    'jHsAIORN_}ArJy?8aHC;{_z->jRs(6gKO6&DAl+^)bc-$7w?dA}ek-TFfK@1>C)qq`*fT7uW);ochUI^S!fJ4&w&M|W%++rMLMG#'
    '}so#>h*<Z@f7?oY=8zc>A`ODsQ~<($pK<cPGmScE9;{a?i`^NNoP4ad~9VOY!o~e~g-h-'
    'm151k^M^R?ebJXR{v2iMYH=~nI5UWyeqY9MoFaPe+<v<X#6dqs0Uuzof$5c6L0@@I?;~3o=nVd``h-'
    'GNoelCD|`0;<Mmj5*FW~Pcg?&UdrQgedv&TZ^2YFRVgB!h%wMO*cWrII@y4!(rZy6_NL|*3o8y12*Z(p4vYZ|<3AM)dk4^n;d*QF'
    '?h3(VHW+6Q{x_$VK;g?JR(i0=Qw%a?$GM})z_lfvTS>y!MX2Dz<#&@P(Gf#umFUks<<ZBdg_2F`7#KMUTx-?nfwR(-'
    'XS@jvZX{ubA-dCNe)f@YpTB|)fH@|S8R|pbYoTm(Ll<Tv!NrR5iQfM^MsDwCQtXY}Wn;tHdYBgu(oFZE{Z|rToHN1CdU(vS(1)2@'
    '#w5lUr)iXxADvN+?xG3wjcjGaADo+LDkfZJs?*T{}XmL@rc~z4p@s(z;Om8I4`-'
    '*xK**MVl(`>Ua1T!HPRLgz*Z2^2<+O~b<<sCam|N6?SukCt$_Zxf0#@~GF?Z5r~AKuJiF;FOHV-y>2#AKmn8^#qn=-'
    'MsL#W`SiSKmi{v}OZFZZVPp*r0>QI?W$A$Yr#m#|tyZh{rVq&kmbPNhNp?|0ylOlhzQhgS(&@pz3^fPK`#RzKz_8C<4D23iJ%6Kh'
    'qmHS3gZ*Q^?Bwy>|WU&S$5kv37o1EwpxHAj-lk>cVKPRF`1L|G0lrUpl8BTj_lFW#{be)#X#2lgHo-b!8;!4;-'
    'oZ4E}fBC8_;twNk_E%@guqNJayh0V`m=Qp}N5w(U|-s&E$<xHiMXi3+DDm$veHd%Tl#P10Q;cN+9vTFjYUqt2b-'
    '5(p|enj(=DGFZV3IJMR!IwV%6>>>ZLV0ddkpVXkrwzjmYv(C1(lqqLxpw&}&P@5))YM~oQoJM<LKqN?LOb<?DkZFQGiTK73T9sT7'
    '(@A2Ii=06jD^<iN%vTFQ;J-#);{g~_G$1a;Pf6XI=R3cg?R;@;?bcBPJzr@7d)ta&6o77kH;F#-BWAdHu(-'
    'PXvw^PRbQEwYK{Tx4YgwaX<ftpbx4={bEaw2i%J37&Huz=%bku|P_p12bIme9jB}%af(@_(0tvw~Nd_RxQ=$Ak1UOx=|pdUY~Up='
    'p1`=ERJsDAoX_tFQ_?pL;rJta%CayTi$RO>9>M4S9G-_ed+dvqEGVC~Tb{nY0J_Ix^yxoG-'
    '5+q8VlzZtp;eK_2g2pUNgGn3}D$^iuQ*TOI^Im%r`6OayIR@DseMrhRsibNhZA7IW^i{6HdU8PaRbTmEkYkTF=wn_|g1#%M*tuY('
    '*Ilp~$4LmN-wuL`wafJ%37;vQNo(Z?=#v)>3ITjE{uI?Ci6ivGwoy5%`YCVuA-'
    '7fUJvw4%9kWcBYHYDDeg66cxr_b}XK)nww5MB`j3Cv7y3*!Pv_Vtz$l1YW}`wK%nRkIa@=wBT9-'
    '#s(elBACTx74~OJzNqEqdPX05zHg&D}Msm__oBbD)qE8aVn1<!_dSkrT<8?45#0#8Waa?^V_(oanqj!Ef+v)yTOX%b05-'
    'WjhaFObxY-Ltau`)GmW+hi7CG3D_SeZ)EdGKyx1&nJD4YD3q!*bmDOUqs&3d(yjo~87QybF>S+(dxeMAk(BML1mtoXfaA(roFPcO'
    'v4Pry>V%pFmMhP~Hh8{M-u7(W;y1Uh_)v%`Pdy(ro&NmR*EeZQ+GL=@YsMTT*ZraG?m#WwL<pF-'
    'u3~ZhcSnVl4kYfRTFo8oe88{elvw^2I?A7Al*IYb4$B^{=VJt>HDY%n>lY-'
    '3y)lPMDBVjEu{g&sw{2=F$Ft3cJC<JZBOs0p3$3CB+p^RG`)qVT4nW-lmNYx_wXCkRuaO8@v-'
    '#k4uh;#Se$NJ4nc*MMVsB`{z5P#A8c<F0tbhiYDP3g^H%-'
    'i$Hjn0{e`n6y6M@QDbya$4B=Zib~^0%wYANDfuajGvK=bEYe?UH_PMZa=eKe<Bli_<%CsB`DH!`&0dh|lb$?v=ycmFp3NTYm4~hY'
    'qhUf4aJSiJF3AHqX-^z;k`+Hj47^-GwjM+Ecf&<%B3AUOn{hL+=e#W*YTo%TRNoW+Io5<=9X2?Tk_|U%_|dIVvlR=lI=t-'
    'c*gJP1SftBGs~|_}zHUSeKX_8t-9bo3{6aqs{l^mkolgpC%0aHX$&|z408r4-DY9Cw({ZxITP^s-n@l?W*rli<PE|{KT3N-'
    'Z?(L+jzPYw$Z9;q}HRSe)`7TJv6mi!s}N!e3lwPqQePFGuo7?wSu#RIwxj0W{gNSf7&&uwNjh8QoUNGe)mRg^6g5s$X<ht#KF!ew'
    'Kmbqy2FaiGeu=&C|HPugi1qL5f&?nel=BR&?r(Rnje_9V9S;*^oT3@sd;9Q<T4NZasM)Peb(>4r!Oz-'
    'r$5Gfy$>&w<Lyr{MI<JjOZt&3`pQ|D4M2+10-6ok!|U-'
    '$wP+ezn;wwv5<PclA()e4bIYrjX^sltj*)TWC`!7I)kYi^Kxf|wl4C5KM-'
    '8H*q%dKpVv>D&7%?#>AxcT3pC8Xbk*$cvL?;|RVoZPTpzeqz!}3e0o3U{AOlj{*nv3kt+N*}?6hZ)wX^Gat&!hy*IO=qjLDPQBAI'
    'e|^^EfoZ@54!kv(*>psH<}f**fUXAVnm)H{h33-'
    '>#qk4!$73ozGm%6P}`%Q<DDRtInaru)V+&ye0=ZakhfDOhL&K;jG;A)TJOGv7jC_@g3DU!CnJD8JYPC0AtW!$(4*|&|$Gb$R_4Or'
    'qo84BSHq3FV8tf$>^71|GXsae07YWGv9T|qZTGT+HbTLYhQl1ehgL8Qn{)P<Vqd^wvB!YrBcZlx&}poE3<N1juATsHZZ1H2K|lR>'
    'U<CTJdg>R<>Yms+$cuMyt|RT^i)cYr&6gzG{p=euIP*BEpw9IrEh>-tZh`foQS70*<>soO<1K_u6w;pw;@wBtL^i18<d_-'
    '#xmIqei2K@z}l7_NzXdiNl@hfb%&x`bt!5a)FqjWC(=nEljgZVzx}cP!J`dpVMnHDR_TQ@Y^}YEkHvvXDhouY{mpN8^k2U0lMOaP'
    'E-Mw7)b<Xb^E^bI;$YPg9PGIA%=N%WK>apYyg{CyX-'
    '#Xg3+*&V+jORLr=8|$Ggy;$%!PJ_ulI?bv@_%Z70uTVU4l`GJCMz?_$U~35o4Z+WIc9W7tFOzG!QvZFIU2?*~o0AsMaGI-'
    'r~uj5;}Q$#N21a#ku0lm>YklxOmUv5>|1p{J!bp67I#}k{(LO(lI%akdvuIHkygYsc&rO{x7D>uxk$+p-'
    'lQkXLHZ3@Kh?DNhZ?qY$BPWhHJ|wIu}lDTx?H7&jOS1|2V8u$!t2!JWxBooano?eWCYiZ6X=X${9?vkWR4x&-'
    '&e8`e<!0#2y94;z>XO+<1(7;jTZtsQ>)0jSK9F*rULB3I+tWp(w1vq@ru5j&{%7?w6VRK<_cOz>0}zEF(wbsSI8E@BY$xaAV_9?T'
    'Of{wQ>@qjYL#VgCtGxZXVVj-s!uw8>4fDPon6`#6=MGzWi<NgG-'
    '$&Kdvr+q%Xly?PBNF((3Z}o!^$$t{>Mge%HP90hKECrT02#Z~t-sIK~mbf5`ZGa{VeSXy0{?-'
    '_eiVAUBsMn3OiWd(`k=&ZN^yHm|^+OevkrXQN8Cn8=or@sgZWGD%EmVWNzUY}+$JtQ=DrC7Q@*<a9b;EM(QBDyNi8R!yaWS~{Of8'
    'CV6SP*!R9Om;dTkBvQ*8kewBL2h3K<4P5rLNs0wA|SPRsgP?Fi#*Xg0+wmpfe@%shfln-d%;wyxEoCyrfij#5vHxBF<X69_1ch`-'
    'b$-'
    'Xu~R2+0%w`|7%{Uagboi%_Rb8FVB91ecT1Zz1036I=PcEyxF;Yn;tDkrtD8o&ymB_&C^z^RO=#y+U=E$UI>2a)L)pNYV~O75H8g*'
    'L+W##CjR}p9zBV#8KK$BlbTZb=$IxUn;1asPA_y>Vj_(YO|9$reQiKk)2);G4XKeKKT`X8R4OdRzjE(NtH9Y?29>jrB=*zT<HWDM'
    'PV218zBhMP~h=?T+3Aji7cpY59j=YuylA+9FR!Bsb!lgQ4fOvcrV_32m%m<k8r$LnHC(OGg%bVTwiK)-'
    'ob@`Q|<E3lDGXyr~l2_ZPn~z4F-'
    '$ngCeI?|2!{Bcu$fIU=Pu2K*XL!WdSol1oKHv!SXmyQ7mBh4DH1kpg)2UPcWtlH}>!!>0D2^j)X3;P@fQeF;wnCxW3IrZ>1RhXqf'
    'd?EOKy5=`X1ju50ibP`AbmUTvg{!A(glRU_CmX6t_e6}NLnHL^S}m`B}H3azCJ6nr;qdZ-GGRZ7Shi(+rxnfUNbv6!+%IH4WW8+%'
    'Sp!!ZIn6apCFDo=;ic3xPW4rK?7mb8KcX%u$<xCX`Ub2V0&<F9=H8Wz+}WA%8tPd+RJiSjoC2<#L3C;nDlhD;eM(0y<x)Pi){u^Z'
    'r`+RQ5Zf&4)2?v3By5;MAyMsDzmb&L;c4#CwhJ1ov6vEj_?0%9z8b?w!WCm_5XH||6lANSfYJZ#f5!uaqC{3u6xM@*$XoSS5?QY^'
    '~T!=cT+7S<`T9N>#~~F#R$jfi}<lN|1{#_1q`oC!+$dHe|_)Sy4js)6WfWkF#qRw6+EkMxTgr430>m-'
    '!WtiHRNI<$7Qsaxug@Z7rIN2_B3KSv4M><nSoH<73Ezw8e1aPQs#jyFL?)3+q+)UsPwIjH{BB@Y{J&>AU~J>L19*|<F4h==W2xb2'
    '0wi0=HlEUst;FS^QLx|BZAgd>yx`#PbK!zblJyRz;5-'
    'Yt5~T6JXVj*`BB3(6BzzWq;cnYkq8lrQ@2rqW*$B!<Q!s4;1GYVdf*Si6+11?)2Wgf<VgSa<;f=4#Rc+&3(_UMNkV25paj<dtanD'
    'PA1hX4YnFkT^G{YM+S!b0%PtqHiL-h_f%4dKS=aKtr*^jw0y(%8!Zo$QSQSL6>J~Ih;e-'
    '>M~N*l{Ezh?m@`U<<5UL&{@q?q!gGZyLwi=}Z3!3T8aOEquH23^8mxGMh!yu-8}B$EVj$$W5h179$^e)29>I6*nWPc*B8n~NFS?-'
    'Ao*psx|-n?f|m-VNb4?LX0X|B09n-HQ*`t{+`LbP2;g&};n@$Gewr>JQGkM}Bxp(oa6pPcN?Be5hYL*7@)o{QJ=(sZgyzH;--yI-'
    'Qdzs1+i$`eV9qgC@Gf9bH7jJ(Amj87C6+y+7_>M*2(Nch3Ay&HC{2=*ye>k;S!N?-'
    'EUh)V=h<zYo1<%vt^JFZ$ALs*jf{MYR9R<yEaUTbg#WYmie!U%74D_*=4Y2SDDKcL{PTWq`%(U@0CfZGa{0U}+vKV}PaYU>P1PYk'
    '+0#U|9|<9W|Q}wZWyMJe+L8+1r|ydAOJfXK!pe#>2%8I2Ypw@|uH97_ctarQ|gSYYxf!=fAMb4LmGAE@^XIWP4Ypxq*pM8v`0MLq'
    'Bm{zp^4iBY*`h)0i38F6j^c)j4-'
    ';^}(l!S8VWdmZu(L8BIF(f9PI6<U&2hL(_}&3nx||{Gu;@2~*7u9p|A*Z$LM6mY3~tNgj^fbDr(|d{4jjFPJ}eXrVvSRvZ>9%n1*'
    'j=AmhSJo*8up?~(?`X`^-'
    'q50m3Q!XU8@SXF&>$mOgi}PHWO!PD$A^;q8vZuih0pOt1Jq>gS00*758`Ky!F?K9|_N8JyO<xEA2OaNesX_oa=maylSU>-rJ2c-'
    'n^iH&M_ncSXWcYs1$X1YMcW8c1$S@<Bi-6z`&9^c`Tlw=Z`bm$P@U6_yR^EL?hSd#PXeHqQ{imNip?MC-'
    'q>MiCstLb*X9&M^?);=*`NbWY=a&q<aliNR`a|z-;n#B-'
    'FkQcSLVx(c6*|ig5RKgqQ@Qi&H}25<08yh3{qkk~&Q*74et@!ZWAMLu<POabP?ikP8dUn`VRvYLfU;zO){iafD@Wa-'
    '`2osOJBgF$S66;?hvo+;OP8&ckG)tt%MVaCW3ZtYG&eeM*k^3$(I*JNLDR@m7teY^%RDrVW`Fe)ocXTM{00$?8&(F_mfWHF4I;|S'
    '7;os8A9T)MgykwE+u;*De98eIv%~XS1vMHI;1l-'
    'EQ0PZGEslM>e)qQP_7)YO>DB^pNA9>Sp9sL!g^tnb6P?doM>Hl2+qle@3a>HZBY?%2uyf|Z+I#Q2L-'
    'S)K(=j@FWbKoS`qDLb1b&!g!``!d?x;I7KS(sCy?*33{qk4t(EQ#{ZJeN$Yv<h=MivG%Z5U$xe9;|Rm_%7)$MTv)EP|LNXB%O(lF'
    '4*QE@t8xS&kLeM5z!@Wb>J1GLz28B^64sP?)IzV##3;5R&0&8oJK{pr;8E%!<W?fwI+k49^oa?NUTwIG-CXX%)vy>KRCL58B@#S('
    'mFb$4SbSq-A{KW_ZH9S}+4FwsqU<uWuV3&Y`Xt)j@{yP8k0r(14`fXb>+HUM=CH_?05Y1e#Hr`_$G@p<XX2$}?uvqM@gY&#>4^j-'
    '=)kJxFXk>;vF1jG0ji;hH+<7Y5g~aA7f@tlwUm9-EPkmt~Bllis&bt<*4-Tb?ELNKTPkN7B=wN-'
    '>mQ2sPCyXy1#1B6=(9rmd3i8H_!oz(}d&RuX<ao+5hF*~fVuv}kZMw*8d|F@=fH0gFU@2Tg~cmlZhVZ%z$esCcQM*$o~$gZsQx(g'
    'l`5!Mw*2^uJ<Z?lWk}yzcdwM{alXiC9#~X^sAB;uQW9sVj&xx8u<72q@6(Gjm1rNvC@wV`j@yf%R5eEp?{R;-'
    'XI3b^68{=(f<g`FPXUoAVa#!){JgXl*!WTeFc`eJ;XV2H5^#^eS3c8pzvHZ0~Q^F+Li32aKweU@qGg%A1_ePh?*AKfi;7FriOFv%'
    '67gs#R6dNG)XQ{6Oy7@HbA>qSAClv!dtO*YThj!LH?!)58qSX0w0v0|#uCg!SITq|wC@(7BWe_d8@s!%LM!R1QjsXq?{m8=ODnh-'
    'lJl-SPQ01~rzTXnzr&z1Q8oLLSg$C7w5e=KVrdSy1vMK!%lIq@j>Iw2CH?&cpTCddVV~j%qJARh2@ad#Jtc<f7TaYR%g1Mfi6)W-'
    'sy=x){lmUXcncB#lMRHj+)4mIy|R26|+=<C<!u;0<hYX|j7uvSyc{qg!0NXO(KDIEKkoiyBKE9gl84X<cu3%8jtCOFo+K#c1@TGd'
    '_4<7kRuXh-ov3>zwIi;@f0*vQ5HnAK`y-'
    'urys$TeHNJgjjJD>$Ry8Y)Q$fP@@pS7bHq|VB^RMP2b)ynUjTLZ7)Vf=+h$QG3y?g7!LhI2_1-rvO~ELhWie};Wu-'
    'TrsA+t9l?)&>OKLafFMu<Vp}87?#N87w1FwhhK#}9!3h87Z*!=tLJx=7Ar?YSs*=l+wOikI-akSg>6bsFE~cH|4(q2E(b1G9u-'
    'BKrr9KPfcBNLSO%+ww%av>&&K5pFlOE+Uj_D`Qb<Q7gD!!vaQa@IKek8`KDKE2oU0daQ-'
    '0W8SjS|KDti?&q_Rj$^d<_e4N*Ya1WyZ<2W*u^?<ZG1#IKo^C^o{I0Xzj`a8;L?<tW-l@1Gyv|O=ja%Seq`-'
    'x6tedKO?W=6k!pvSwH}6m$>1ZvX$$#sz?61O-o(Rp))gdV{7Qm@t4u{-'
    'GlIEtbKaZ2#sLL7%~lrRf<qs;ttezB0r&DJ@H&Foi`c~jJ+~e23fjNB;qtMg-'
    'r%?m%n<8HC~L|hm8{#P01w?tCeA+?=qPP<&o}%%iUtca56W2E|2kFsO|-NCtz5MbAk`>-'
    'KYQ??=$+Fu%R1)l4|?h^LlN#r&FUGNB%C3aj0nxv2^qbCFI!u$ks+J91l!xweM7%bz@+2Nxn=LB|(O*YHu|uKdBvyx)S!>vHW~=1'
    '8PAPfUU?3Xt26`sPp5OxP2Y@ZvB1ud1CF(ExKc^F5l}cAJG@jQp*Cm(REI~x4N>@xw5kU{mHdku-Bbhzxox1Niv-Dq&J79)%%y$z'
    'WSl_(YI)>K*A<<&wSVY?jwC=3AQPKAe&*M-'
    'Kr=xx6LromzyPlYP4Fjyk~flN5y+dR}bf;fyz66Q(gbPi?D~%{H*%YZ5ti|nO|tl8u?aP8%(!9w5Qf!nR@r2i^`P&BM7f-'
    '<!MY%0!-N|zUf=l>PB#&uPsk7a}76IL^n~Naq(l|mTHf!&GeYtlxb;jz<YV#P}9fOy#Iv3DI<-'
    'YN!>fi{8gH8cGg<FW{pHcClUyA=*$tzW#FCyHwB5>%{BoxRMy!Nd^wZVTdhG*!AC$yzGY^-EO@K(5c)B-'
    'c@A~K=KLiDp9!0Pfv5%KT^4%vhURMa+rvR3D7Z(6g}OU7^m1<SRH0bgq{DvwPn~)Db${4Pr#Lxm_Ic3sQU%#P=$NrCIzAYF4Q_sP'
    'o+O`)Ps0=Rsq^-3=#>Lao1h(mdNtnsmhS!ycJsw~H;53{`hvhvy!oV}aRI_+DmB0HCWxRS8Ee*33rUV`-'
    '8UZ+K~nPqGW3LIkxV=cNpdDC+*J@N;^z05HpRB3^2t~gGb2-BTP7@JSqt-`YXA18e^##RT>J>rw??Gy=f8A6y6J96YKv>-'
    'P&XWgpWQ1TN$l(tAySvowcX3Vu08t9iu;(`-&Sg9KV7J|Ypn%0p=`QRBl*<G6*sA%yObn)>{q6z%@jt{)2-'
    'QvR^*&&P1#E;SKvQFhcww+1;SIu9C+bExl&UoKJjW98ykPiQHrSmv9;5K9T{g>{O8d<c0TNnMLY(bgk9+^%(D#DRIng<|FCEnKxf'
    'P~34;onFcQZ6|NKVh%I84N$Y3a$hQp?8FTFkdveY?w0?r5BQ^%+Tk5rG}#^|U7ynFvs{l*3T+9JsGz-'
    '3g>*N@)O7k?Ev2^OWAyLgWbv2mOlI%h2Cx&7JX-'
    '2VLb+H0>Y6f>_>=Jp@hR<5<8bIIDaa^aQwTz%)Z`Wu`)KT}(<N?AYuKwmt+cI$>)5e#yp5=w<v%7)-'
    '?Yvt>EMt6+v8WXPg=H~Ywh=unbV5$w#Ufz7%OSNiZ;P%q2S3?C5t<|Q99B|Zwi$7w2MJ^=B83l+m7w}|)w`cWwwOF64v7ab{>{B)'
    '2*kYs8P^OqGLl72z)aQsPvM>V^4bT*M4Y|+wVXz{m(dPIVe!65Yep>QV+RSQ#EXIcWM<C!)HFB9jmBqZ1-'
    'v+*<Ox7_E2K^@xHwVJY48TkEPPOWW0R~>KZ$%ZlsgTcwCZFx0Iu{Gsgs5cZE_I4a9#y4DRYOr{B2`+hXRU0`nI0pC_o{xvkK&MVQ'
    'C!JdI;WI!B>jR)mOCRdD@sI&EIlv9tcp<1!9jPQr4s~avM(+4yFP<&VNMvV_}J=XRx^}}xk;f#U~o`riNpMVU4`7A2HDcc_OU)}s'
    '17#fdarC@{c3N0um~))YdK^YMe*TT4adY=BqYIuA4C6ZE4qIbu%NLek*;%032fwFao0`oDqd=d)OY2KSMDpO5r=`&HdfkzKxM;87'
    '3)*Sv?+e+&GS4Pa#PEVX*td!Iw!K_Y@}`4kd@roXhS`feT29psu>huZypaMd$nhW;Qw3v6Yp%9+#1;8W6`V!+>fIk^m~uKb^3G+y'
    '!)d4m}fW-!SKnP<+!|neJ_uFE@EB`4}yqw$HIcnxQS!jkuo|dv~i;VH118O0ccEfErFt|&^KX8d3_h+xT&R^FSL=c2EXk!-'
    'CE8HrlO`zYu8d6mf>F9Rsp)7ld}#|-'
    'b%nRc~^X6`xZk~aI23)(AcE?3P;<VU3TRVymlg5J?CbI<m!mqQ=%L2vKel><ooDX`rEK;*;vmQDl1Y&norU13;6;9Yxm!)JXxpRS'
    '<TEg;FXEVT5f?vNJ>S4ziGmyl&2L_Tf<`z>dY*(Aj3ipmP<Qetb0>4%5=8DbxD{omII<kBdkRz1vW$%=M^dj@ms%W#_`VG%x~kx!'
    'wpN&dAO}fYyyZKIHy#I^{hW0h0agmA2~+;I!2&UoM+>;QLBPdTtw}sMNW%rQnv{xc5+}-'
    'eJUiV`|}n`)XNV;_7guV_`*C(JQKkj@1DBd`S4R3C!b_b{T}0?esN4cc2r;a6yu>jC3RQ6)o)(<<Nl@G^ZJR!?)^hA7(4OMgt?^$'
    'C4K3(etHo;k00&c`@mQ<C+S@<>kxy0Lm-esF9-'
    '~gBiAojqia8{{rZh@v}3Ks=Zj}MKYrOcbZ_nVBc1cVuP!gbm$gU7q>R+P{t4=po|4w?`~pwbZvEQ1aBA)PVd{GL??Z=a_pB~oTl?'
    '@mXcm4sbY%Vg2c3@|p+@xhZGGuh_smbsSN`I6RQGA>v!L77uN>-'
    'J`4N7uF5g&t@MGu9UH$0A$lCR<^;<`={U?r5*L%DLKYN6`J74MkYXxdxWDe;Z{>0fdRKwmsw|?jgyUx|!2#pLn)M;(;Oy{$!-'
    '3K272{|p1>^&YK1qctUfBFy`fB(|jt*bO3F0)KqIw#>xERe(xY4zSWQb?A%_deBcKg2vh_m-r$)%+OF(U#O%{Hk-'
    '~YyJKb!#M#1so%QGXJNn+4_~5o1Jdie$46h^H72cp^+D%r>`F{HarPVflMEyYUvTMz?&mjF?_KMjINAB=1hp!Fs-jghD`WXvY3FO'
    'h+awm?_u8*eZ`RSo%#QXxGYpm1kDZjtMc{~A`r<FB*F1Y1b>OB#^Efa$@Bxh7`X`^SA6x3KTnEkrC^G{RO@9Q1qw<stF`7GES?PT'
    'AN%!7W{qzsgtIBK%118|08>~a~&Z4=)*(0b?y?4>#D&VJUzhZuf<!?D-'
    '2vZd0vMbR<sU!o@RIxRiqrcs9FOk<?*_Y@`xBN@w4WEIju369Pn(<VlV{X2ozs<K=m3yUC9hsZR3zytYR&FK&u~Bj+0>mCTGBlBw'
    'EJqXh?q)3#ck_v+zwujwb1h78{?py1FFHScZiD3<3lmA}o#heF!E$beG@>|zz5Q|bjGZob*O5qD?<}8r4wiE%Oftvj>z%s~F$b7S'
    '^OBrnW+LSRjzL9W<G6ONdjk0Xgsm{n+cC*^<b$7_B?<oa*1N<juvoAEZ~^AEh`_s2CV9_w(|MI6&h<QvAYzaDV8IG;MCd5}d;@mI'
    '&he$rWm|9Z&Yx+1^snF3Km1OF6+&y6KF(NSSTOD_=|`6J6W49zc~9poPk-fm{lQsSS44Q;{hPXrvJwt|qp#et!Sb;as9W@oJ>$D9'
    'izdDrF?!8KXUUV!W%jt)%-'
    'EbAHiNHclL<MS0GThHh^AwiOe&d9CzEkm&ZIKQc*194Sh3fOrG16J%Z0dB`rqumX_p&CvM~JJze2+uBMD30D(z}$e2g)JAC}=_!!'
    'Wm7=qWATEw?tSq+Sd@$7V3tGd4C1-~rn(aM@-'
    't%M6S00_Qw`<+jxAPyB^9B66wBsw_#}Hgo60%Z$}hRc2&nWMpPUWGwwvYk$37c=$I*^3VJ_RsYZR<kHc`!)xm+4?kD6+Rr|*w))#'
    '=A3n5Ldnnsk`gNi98><Rco)bVHKJe_p{Rc`1A4Z_RIq;C{N-'
    'B35=}am#A8hjj*|AnFao#rKW=kvS4q$Ra6s#oXqmn6KOWadb+43=0HdiFOyE(a#y4o@wABs0=1k-'
    '}ew{|=1ANj2k%LToPMh$MJ+G#T7EZNCSHaaC7lw{T{O=a{#___GO!@quJ|D%VWjqkVPkJa$vNS#()v*Ia!NO+ZEB`tWlq3~hF39I'
    'Dw!qUn<e(=DPhf$S>v-s5h@NsRrK-Q(hk0)q@S!>i=B0XHmRTKqIu2yiW-@zQY5e*ZJl;Q^;mdKFA6{PFdl~R0_?nG-(%J84lu-'
    'k8>jTe^K<87K~E7fFNuo6$Er=I$HMm?eOEorhO<*L(bL21fbSJKkfHSM)XV#;zS9^`x9%8XK0yON&PPMA+h?uqN~OKM)bbUu^Ij>'
    '<5nZyl>n2^neFAL_k2$VM&79_OJ+U@*`80VIy$<r9N1Rc?In`G>>P-'
    ');Ww3*hXB=Rd$w7hVH?I`qOlT^MWao|$`q*jF8r&F+ca1MA1J7vb>(*v^B;k!fZPY+gOXb<(rRgoSMF;QE`JSKmbGVAa9W$Or4<B'
    'IggMf%ik^m2G$o%P5aegl9hIWap+bnNt<OXRlVOv|FuO1&K5g3HK`1R(#c&s`uLc%96M?PoYA<onO&~s9)!d?Mykf9xoA@kQChd*'
    'f+PMPDAt(=F{#sdL?o#T!YPWYPD;3_)v6(T#0U<VXd!#)GIEGXN^PiG_3YqA0!J@TU#G@dbDA)>e_J1HzQWoyP>P?w5oQa5%GAsz'
    '-bbi=JOH4B#hJ6lr`U-'
    'Z#@d5m<bt1FoRQrB|NOcGo8gQEZv#VYOTz0goXCYsh$b(5{9~mYL&QL0C?QYgy3|8a{7yBnK$oD$VwT2upMkBWY~zXw7V4x;C>iz'
    'm?Fw!a;sL3R0W~sJ}QLEihJ$qQoT`wClajiK*X}T4$L?0+a*{6Qd#P^h-'
    'wL1w^mt+q!Wd#*$0pco1(1NL1a7lYs$MB2?Li{X|$bMHSB2%hr4H%gK@EdJ9SJT1OITvu!4nH$kLU9Vc?A{7dZ$*t3@^D5}uH-'
    '{*Er89qy71OzDCRm{+@8Qm$m(O}*N0b{wyF8EvO{cDeg0?&^F)g%|1uZo2+2HEqY;JCv1}_LQNUfbx2;1_w(y^gMewSE>WWrHjmZ'
    'ypFg;tkhb443Z1nhZu?;@4SJhpLi2`AY>)89tvCNvVhjC!MVg*9;gdG6QLLN+C@}+vO(+-9o-'
    'eI{|*BD$N>VRfu8EMORQKDP+G1phDWuf?@_EBI8)t#EDLyU+tpHS&93w!Ezk8)tKA|kB$1)6ai)byJ%d+>F2jAqU0ISr%QA~8z>N'
    '17qt@m&*5`;dO0Qr*+A^J+X%*Rnxz<e4bPtGCb}0nR)`M}&^NT+ZNThj)r<}l6E$oFdl}XQLvw)0hsolYqMjcLs?j_od$?u6r^eQ'
    'mBi<Aunp<{vEBi?OLmYMZ07aa!3bW;l;;Bw;CyDBJIzeQ|#8_4ajfxNi^ip^wkG#EfD5YirOihv7B5#E!iiWag|EqlU6;CnF-'
    'v!VRt=Lc*Lp-'
    'v5?g6If%g&E{fJN4EgUK@1UtwsO9CfHrg8;H9<?bA0t#D}u$jqz~bvx6<0S}<%4K`s;mB^a#$FT!G>q`?70u0dSm*hJud0_(@Tn;'
    '1JV^5(bHE+5fPQ7#(s&Wx0Yc6KWqu-'
    '8m9jxlu!*X1K_oQ}Q|=B~HaHZey00AfbMW71UExXmjjU0f2Ra8l&!M}Y7fQ78VQU>td?kQ^C~gNjbDAX|*I$mB<LYVZ~0Cm$~ZL<'
    'GxdeMA~|lDcTQM<z|L-mx7=6O-Eu3-t=JS0K}qxv0USsKkx(-AjcaOI~Ac7_2_RKMLRa6Sy!t-'
    'Dqe&(5YC~3yjHcw69U9vP32to{>pw4{CrJarj1~Wf?&EOcO5|Sy5H)&0Qj+jes7J?CfzsGd9#H<1O6OVz<{aHse~EOw>*=r4W@Ev'
    'lDPNkkJaQ#A1daMTj@5&p8eWOK`aZ@1-M=3fWUtSRSMb$s^ijQ*>tJwSGzRhO-7PXita-aMP)o3ly@7)LKgQ8A;sehpWsgS_(hKr'
    '4!k#B4LQ_h(qVeu9$JDX9MCzv<w^yS^7O>)h$bqKeY!xluheF!=5!F3jozpR!!XU5{~gyk|WjBY`lvG%uIIhAjy$F?%apWbU?Wb4'
    '-GGVd;7!*bd^7SW$@`A*u%jq=eE9hOS>QUY*_AuVpnNGg;EsVsxiZL5<d6yY^J-'
    'Nz4FIX%NVv2+rhw;zTTpaf}D!!({xA#sf#$y*_qw2;cP=6dZ{o{H5{F8ZJ|+LT<QgCZA+xKZPt2A?doipTLgrI!pTjd2;Y_pnsnZ'
    'd6W`B$WO%pYPf&*t#;*<>p0LiNtjh)`RS{M!jxjM}YjLqA;}tuOdLsRajHVg$&stb7Dnrj{AXpGT<p~RU6Nj@~Sw6m%F+xjjX0qh'
    '$8WiZIZEMgKIYem8Ju>g;CHNnq&C4gb?Fg-'
    '<jT`4+y(JTgja#p9QxaiEvi0iM%#MU?NY1ia%)AIqqoDew_cs4>eWGp1&(pAQKK{*_(Yj%O89lJ=!!vBZ42IaRd9W7#ln0Aj_QrL'
    '=onb-?-;(R4@8|QiRzyfTI#*vfu4>%SE545RW#qgsK=Ncwz;_lY5)W<~;uSEYK&L=Z9wy6kTJhqZd{LTRvD-'
    'ME;BHsET36<pK5ODV-CBN$mDLLlV8#phQ|FAn?AzHr+T?80IJeWU-oJhEGv<Ez)6LV?NJ}&3WlG6tLX>WsOpefat69y^0eSIjwmi'
    '|P^v~C%>Dbl>X9pKv8=gJ0aqaiRZ@wE|{CIfz{msuW!k5A6SJ^@yTsQ}9Kp%*|tTtvXgorm%R0v+9q2Ps22B+WQZqLY`Gs`?~Qg-'
    'b%X3I6WaCY$i`^?}@F}%WgmF7$2%-pQCO5&->0819~7-'
    '30MD_KA_xAM1PFq2Ykpkz5=2er$6WC|9?GZM&&^VsyPr4A>mzvc!Z5)kuS5D9CM!K_zntF<zDG9F?1o5D)@gHJy4>(W#E4nK-jrW'
    ';Nbse3w=${xra$mXrQl}zkUBp%t9I{;q``wH;iJ}WUT=|Y9|=z)C?A9(r@xo3DNoD(?j028^6G)wrmw3L~0&{Jn`r(T`4CcLrM0f'
    'r~KkXKD*Typ~1{c<WRHO-|eG)9IW;e?e;r8C)FzF?OtP-Ahaeq_1PY_&T_yH2mavbwf@%yk6yglrX3O@c>^X4k5m17|8#WmTgpw2'
    'MJd>nqK6H3C1?W0hCtU7IU)ai1mKtxuQh8Cey!^>q~2Sa_ONd$rVb#7G@rLl>9qI)e5smnr$B-'
    '>aY+Q*ts91|>92<}c8beCR&tuCVJaHS5(D=P2on3I?s%!HB+0t=H^sO!?ge#%xJ_P_-4u$=)%f$5}%g_;IY=@&p<TC|IpEdUj-~-'
    '3NX)56sV$J6LJv!*SMcN;7$6uU6{qJ`zjZ60%~06tM|6S`d0%Qb-v!8czuwK-'
    '%4EgkG!1G&F#^zm_IN$(DYBP5HPFY!fTVVsRCK+E4yiHbZs!qZ(aa>B~aSCLe#V-'
    '6N?M>POt}>jNc7LUyh%;C9fWApdq5cnt<2PF;wOY8l_p&CJ9tqIN7Zmzi<D&t!_b)ayyXfw7lqy!oK7X@2#As+W3?e2*e7HLcca%'
    'Ro^i$Xn=#l*5lCGOL5v@o1Xmb4`A;xJeh?nXS8iPADNGGZxh{l#&uTi8}*tea3sa3qVD#W!7D)Lh?3YQE|I5T+?;B^>&xVoyUstk'
    'X7W(J{U^)WPVk9Of_dr_gZR?5VZhU0DXXU44+Dkg7=EV<VsT_Z)ltxx(8mUBW&t{QI9H$`$;{Zn*pGL{dzq0k#y!*t3{;)e7N}5G'
    'hE3N>J;k|yGyv?@YInuI=4`hQFtLprRdwO19V<IAFM~;MQTnfJX&|9E2a3x?cJ9RHjQo_;jHH4l_)~GhTTYbcXhY(Fh%?#?FDNu7'
    'BVm$(SShess?SL&2=o{-'
    '45zaW_PdMOWpD1@zA$+#t9jljfLD!u>c2(c@Z;R^D=9$B1H5^F=F#_KrT2YtNVbNt=e)^nIM6?zQE<}JBY?kJ=ex|2lj6+zR=tlH'
    'pGgnS7kWTLcqBhg8eHI##Z4W>sVfU$=j0JnZM&X?=_B?i5-'
    'S}BM}Xc*X{90c(71hX_9e8<bdgR7o`#rT9rFgRvTfzJqC`N)}DoBIVcf@9PjlemB(2eK7!}Tc}qsiGBRGnO@Z8HnsrJx|BG24#Ru'
    'PG*sXQ4VeYyZWqJg>pDm<DNv<-'
    'Dh|;BQP}b)z7vLww0nf*7;#Vap$R*1zviaO0{@IpH(f7StSqxGmL>dlg8U~8dXz1F8wkQ9F(IRUUpXARhjqxtQzu@muNU#r24ZeG'
    'C@cD;>&%b330Islp_V$%`h9^!kan~%nmzuRYx-Kr+%gc7KNa<@t7cAA-Tb+KR0sC^J(I%KubgSUy4<Nx=ssRJlZ~H@VX<Z38(HOg'
    'Eh@wf;hb*LVKr`M|;yn_P(W(SRCohSxUE5KgkQXBQ>ydXNOh#gq28ERxy!QU!(w~32`7TqaxISbUe3mORhF_c?UipBjGo~M_t&_9'
    'c4=>+7aRDEndu#I#e`mgOIR77fJNW7)Ruz5ic=+CPTfe)7S{n-0g?^CSmGSKGozHKdc-'
    'P|)Ir#C^=F8s>E`KK6;eJn{z25lg<|Prs_bcWlIlO#s@cR!2r#{=b@!y*lUKxD<E%b_a@6~hAI=alA!PcP(9+&Q`_cpG-CKWP(0J'
    'cF7PJI>P&W-'
    'P?xg^t%{m+S$>I3<c<)xKBc?`NUpTZMtmQ^ADBDV~=`mmBN*h{x=zjF%v^1~^0Si?8J7@j@p84w@nh1UkJP<XXdA5*9^=a|PMP0~'
    '2M383u>vk{P2>zxtS;QU{i);z>msV875hBmI9fT5u(?bNrS!-'
    'qm_x`Av$PaQZE+WPwaty{Oy*@==v559Qi_8T7q{Cx)w#jRvMeqjGYp~3I}jE=G2e>*t&?%>MBjq4u`&wYq)v{&9^#^a#_&mE3G7k'
    '}))Z@G5PNN?x=3KW7)wy$0vo_l|A<^15<r#y-'
    'E1oXzb&3trsKx}I6N=7>D32+ZvXRfnM3evY&(j2cvzH#y=^9^+0a>C+28Sya>W+SPo0|}tB#kC+hqc?X%XUwM@W^bgAF$)O@IK&?'
    'Q`Q+fj>;8y?%%#@##s!!dnl&`M{I|imlN+~SN4kzzs+Zs2{PYb*7`R7$^X2f=hd_P|K4R(g#jOuMV=!_0$fp;G4C&<Jw?JxS*Udb'
    '=H?I9PwEy8JLxcC<hkhUt<GYYo9em~0!TB%9-}mh8lRpklp`w}X2a+hUE8o3O)#DG+K?iH<v%$IZTc3Z9i|f|k6-'
    'BaC|1Py!9#>nb`(>|2`p2>&;~ZpJDOWShew)tllqvlr`;FfY9e&iVKZ!9Yc<|-'
    'M`l_>dG^__t_a?g>QQvV^9mPe_Exq;XU$?%#rq@1lq*HYZD_wPcYezJ-wyM@nyQMcj`e6e};kDsE-'
    '_l_$E~-_sYJ(UUUN5}bPz&c2L`q*(x3E)Vg^OY`?!Ld}P8}{;e^hn5eitSBYto7bT)R`1AWeGEeU+#*?P}8n9S4~0FnbQJjSA-'
    'fSYRn~8PL|j&R9RuECU-HHJKS`L)q<UQ@r*c9mhpW$02t4DR!5-my`K^X6kXT-RaO*uFWu+eyE!VPyI(7R0VL?*OAF48gcl`%?bB'
    'G${07^fzYQJ(RM12eTdnu&sBuzb+@erQGGq!P1&!(NM@5(Iz5>JgXc{tY2o+EeUN5rj<bKKX<LL^L<b8!>^FLcYCT^l{E{0bJ|dI'
    '>niitpRWtzHw2o<oupzIGmr;y@Cyyy*$(wnFR|vM9^qZE5Dw^G(+(t|~h={KWACF>ADFH-'
    'B8Dw%eJFv<0&y*X7OGTAyo5|anFc`g15HYo4=)qYy7nt=VJ(-JJiJ9V5-Jwgoh-'
    'r*im?%=IKvu%^&}BG;jm{48*6_47NCk7)TQ`|abfy?H?jt)<a16hHdvNw5hBTs#^Z4bf_gRo5khlidUx6=MUw<?B?mY}BbNy4s9P'
    ';o+BHED>*oX%Z0xo*^-UVX}Ar}0IMGper5x&PoFS4P*$H)P*pN#XF1`&w;L2cqRWBI39PWS1-'
    'doP1{3=oBECIoq6JBOFg$N(_Iv#)Mm|9<%A4{rbUEDK>1;sV#;{OPSvP7c4~p}R$xc9Q0A$oe9l&)b_He})2=kbyi5F3MQCbR~ly'
    'iB^YiouUU9L8y=sjNm0hnT%Yt`IqaGNgkekX?XPpNCgyN{Jr5ff54HR{SlQ5)Grje&V7iQg=?Px0ra}|a&3Luwj1sCGBt|Ih>t%T'
    'p8H$`<~h4@>lGpXz0C%Jv6yaL#ZW*@NQ!fs7=HEv2$#d_7eL+s$$>otnF<Cf1J8%76rVekJz@G#l0m_OMXds<h1DOt^3MO9ILko%'
    '&xv!QAx3IkR=)Me!I^V|Q-2@aJi#nnKtP454DJ8V!_P7nHDs~I&Px2<e)qg;69a<Y5ahlO-'
    'y6JoUf_M}$9HbOdKP*D#EVuiY6GV)N|1aSE`EzN{)aQH0JETxXrUFt10=nAb?b|hNNI1K27zku!)cJakc4TtEJS-Koe4=vi^0cqO'
    '&{DCe0gi|<KLhgfJ#NEQSDyVj;6g~hhQI=s=&n7Ye(#^C?p^FBqMmKibdU;c-'
    'pP`L?w7SQci;R<AfvvEF>iOakn}0ow4Jb^M(E_)G(m7#tC8m4wtvd^SICKDKbB`F8z?wJh52rIQ6IrR2M&7_=5XmyaEg23t&qNWL'
    'ZEBOyM6qnAlIuDuRcon^{C{kMm@1I0g<aqVZ_La~)^J7+=BV#YS;q3hIcFS0dA)&1!v3xQMVY!v=<5^D=-'
    'TVoBAzgMq;d*tp6NaDe!S4nW=--'
    'u`nt0X_~aL1$Uq^B+G}RMj1Zt9$#^jT_$%KKfc5L1%mwL3%6qR*ZTce6bBRkH1Uom^HN6(pwa=JPUrsH(gg3K))&AkQ)8UN*CO>i'
    'a4*7Rzn%3E%z-`t$9mZYU!*3TZYzBORLeKSa2;~`k!wN|KaONPK_O<^aOY2Q(t*XtHHIbOwxV3@%;zGE3bP?C)J+h-'
    'M3Op?d?on1<$k^AAUBtbd_IUdcdpUsWNPW-hOrS%wGndUjZ)2TUwo<3`648PllJj*tqug=38gIrL~Y+gv8A&mj<`~vT^O|;59GGG'
    'b$2!)T>Lk23J2Z_M64LDl%ewdf#tQEkTuuie~&|hU9{eiIQB9NEh&!k&OB{OQnf6#A5+JN3Vzwlo}ZV#AaN5oOFA`CRlAHk1yp+d'
    'K!Ycnek5^PQr|TmJr)BVmj2))LR|z9Dae|>qy>poS_uc&ZESht=N{8w)3g1UCC8*sj#bg3EVxHx0Gp{4P!0WYf5pN67#qXU5Fkii'
    '=X#??|Jl_;N8*VR7E20NcRA=amFDc`n)`O%~^dr{c^JnLMIBAy%m}C8YH=W{oWG4&}`U_BVSpTH@v*r&4rr5;lQ-vAHVJ_+*9IRd'
    'Ba`#EmS?c%oBD6P}z2t?hhSo^=gd}JP7^zQ0O^eZAw<Al#7POX6+6ecpej*Gak@5M#wNYzpfGOSLzip83t{mN!O@XnqICtrttrF5'
    'EtvX%i1Ugw?c=*x!j;k4;~i|tmR8EIZ8A~O$f!bhng56o@_1Jt8x*_lN;K?B8ei;>UdlSF=bb)5wUFN;JspOqrk-e8B-'
    'eSV+hWs7~t7X?zuAaW4#Kalt1Ygrr&XOSHB2IOgRyF9Isy;#&<44#^l-iL~=#}+oWkTq01Q5-H-'
    '%xrCzPIg=>pX@#pUdFNv|%RYjkGY%=HUAiv8g)es+E-'
    '^tpPYLKdU6mfbM8}2cK5*DjN>b+_Yv%Ha75TEL*JN_~nxRvl)92VOG%%Ir2s1Nh3-&{>u7YZ$Dw-RQK_OkQy#;#xy2537PL{sj!y'
    'BG=F&(1StnV+3MvS#Mz9UIPwM!i?#o+I+^+x?B-P;I`}Td_RZ`6`stT@+MUc5lU`ry_`Vt#)%g-'
    'l#7qEpOg9Km6u3*TBdJCRJLhdLY3`4cm6yUhLK@{RV}UbVovb+~AeV8`s`7!pnGoE!V4#Qr*4b^H$7yD$2}tR8Wz0ycKhvip_Sp-'
    'cV7Xn4}m1<h@f+1MZ_<QCh$K&bOO?{LWXoXSXYL#psHW#G%7aAK3TAA#s!>iZgUxr1T?2qn_iu>NC$!#8j0hL&M%knBLBiwwM$y0'
    'X*5<jFlAKIB<C1uK+&XOosP8wEy7)kNoP<|MS=rPd@dZPait`o9BM}U(AsP{b-'
    'u4PS@$73k`R&Y5)51Mq%;jvn$W^4_cD9CAb01EsvRJVs5D#-'
    ';P{|KowWCMFRva*N)c*a4h4i2jGUDwB5X_wVu65SDxGeTu0GdS=jmO&!fd%BP=l~2n}mT2Fb}Qd*y_TI0kVrOuBB(4X~6%zciXXq'
    '445!%_r^ueEQdidcR$$hQ~4LBKMkLq>RzodW=J+^n_?TJ`)nImSGIoi}%`+R87IzCX@y$)fSF>>d4w+b(J!fq5y!8raP6%xqkh^o'
    'tDO3<w$oLAvWN8pD<^>-VeIm7gczC6w~McY3*+P7<CA$BN7e84ji@@;VqJm;q9-'
    'UdIno2DJ8}fw4o=g5&XH5I?tVa5%_8pt1eWCSXSDFt6@XbtUR8AET)RLu&@~*{pr*~ztIpW73ZsaFpJlyJ4}BiHTR;DrJ5By7~M|'
    '3WA{pLz2Ay6=TA6rDlMdVF{yEUq$Kj*<%@?E-s`mc-AZk?Q@OV{izP8xQ&?Cm;BWk9sCX}~St{YK+Mq1U+o#z(q}<>&e0MlEe!J='
    'C+$u}$*5c86Ytg{Hk@C*Hhr(YB4h6&4jH@LWmfOvZRX#!xK!QfvFhx%qCliQ4Ys~koYa@XCG*9IQ@B4sO1h6ZB<;J5DId^sml1_W'
    'l`Osy#e{ncRa5iE0o@3clF?VXEyg1L|2V<v|rLt=$+<w%D-tDW?WYw_7Q5biK7p$0-'
    'z=f`dZ!j%vCGp*^i8M!#gQUB5e`sH;+HFH`t<?RYr|N69Mrf4E=#EuIeihLZ#1aQ<igtKH8kIyxkREW^uiBky)W1xp3s!#GVws0o'
    '<>LmerI&Az5WCGD2J+!hy%6_e`aq|CtTszoB!bmvo~t_dC`%jjijL7XX$D0~M$rk)K<riF8xz))Lm)Mh!JR1$sb+|TXpm}*ae5?#'
    's>U*bpZq{wX?GWz+<g&v^zG?^TsTs(v@^Yuiw+fL+bKQzFoh<Nx*+$h&6bo_Vpp)bLkBwoo~m{VFi})+EIKZj3D1eZUr)#~z)si!'
    '*`%i@Hm{Xk%7<f=XD>!OMu0qP-UIe1Cl51M<U#wWH?fdoFVtqks#?dl`b1}9cXQpi+O@ItZJdV@>n>;tCP%+fr*wxL2s5iPa3G7v'
    'obkFNR@>DbvEN}j-x8KrU!&BJx2swW<-&BK-'
    'e|`0ELJL!)z$FrSGUew_f=Jr5efAYul3QV8#gby>LsmKT2oHNyC5Ss+(KCC#7XyVSF5Vrr#h87I&sH={u-'
    '3BTh#yb_2FCZxVe0^`dOb|OsPmJF<+H}NrNPs(ltnGJu4-'
    'W0pXOQZ?k*lO4Ec)fp;eNKbo*gjkczDVpD{ry?3QhI%z7MVx^Ud)9R#5b<(VkGHqI&w5d*p>ah9xf8Tj8YoS)gR4dDBDYK;2$(rg'
    'E6l}3+(&`ipb*z+H$1_p;AGI_r9Ou(?=<#QMHBLdNEm1e?4L;qz3XG}=6<DLsk`u|E2=!Mi<m$k<lenZRDuY!ujuwlJ=2>yqXJ-'
    '9Ox)g4{SaSj{%&fhkz>3&2(%h_A(?Wp7p<!C^y$khPqw37|>b*uS##_ccePYed9qMcXq8f@mZ$km&j#C+AYzL|+^X=v&Dih9cDT)'
    'w8tN-Q=4ni^A+tE_!u$9RQynmbYrb~v~mF1*CHxmW@(RMZARyTn62*&ubP+ql<<=2zS%$jvQuH;GexK2XqT-'
    'd7Ext3^>aC1zNs|E>PJ5;N5YaSc+$ze%3duJWb$E@tmyN(&e?zrPS;mmfhv?pEQKfjKO?gB63=h=(soBB59NA)Bb9$Yyg%<j1#FE'
    '>^G{U2FL=C0|_In0cg(V3mhxkDq94)dJDJms*=ID9rZ(Qy1hngLIiVQeuVm2glFV(6zDMS+D7Wo0mDEE!#Iesx1lu*`G#5>q|6bZ'
    'PM2mCeg1xpy&h2e|m>;k9dn&p)KZn`aB?V2j56m;b(T{rcuRHwL%f;yH28eaI3vV~u~lB?38|9lrH7LmM+B4KY65saKZzc1yPtWn'
    'Sm(&7_8+yzj%)7jFOV7W8`a@*f769Gd#By7V%Wb8f<aY2zB_&p1|Yyv_(Dbnq!e6?3b-'
    '{P*GI>+CuEj#P8?zcDh)iI+k`<ymVjR{QEeKz^$BR+v>Lb&F{{l_-aVX!sUM=hK;3D3eXaLWjHk8YV=Pb?M7eeQ^oxO2nI_3zhM4'
    'Ti?9A_4yZOs7W1aQb0|5p{87@>|$IAoZ*9N=}=PwYRU^W?LzemL4K$S9co%YO?#nc6sS@j^TEp$ba)v7FXM%mRp7ZPU48KKI=rla'
    'm(}5QD{Bibz^y-?8NC16;MD2cZ~nmuwxCQ=)ov{wsoQNVD88$}kC3Rf`T2?4fBNT0ib@0E9Q5}QyWtRI4Ck^A5W_JJs&kAg-'
    'MUKRBKJcv!^tXeIzZ|euSCK*T0TO0{3~y4zH@8%)%&Ai<<kl*)FhPcIz^gs`$gck-uTB@SUF4WS6>HHUFR8uZ@={VC>$jf7*%_{E'
    '&&|rvFnM~2Y-'
    'HPOg~Z@o?AV&A4f?lzx~ps!PmbV)sKvZmv(CrIB*vyqyoJCyT6UwNC?FV6)p9uJ5>(#WpMuN@SBsP0H}C%a3fx9)Lkg6G(p2_e;G'
    'g7DsoqAEq#X8s?6~FOWems!%-2uR&Oaosx0x9HaPd%@ba0>>p!{zsvnL@$Q2gX$9BiH#7)aLe)wWce{$-'
    '$`s!*p(&ALJdFIj>Alm9gBMwP2>taFu@cS_^3ZB)Zt?(mkVZQl^oG2rZLP95BeU=v2lyl*4z#)A(x=RI>coyw8Oc%i_ihCzIDud$'
    'xd4m$iT;Hl*%;YZBXI}Q*c2oDZaviK(@2h@imlBVxg$XbtT{rBP?-'
    ')m0RBnkX`xzsjBK_hE;El<v0Rnc6x!uPw=@R7wTdu7;JS^H=s%T0A${eNo(m%>~X;ZDUJ78z2y*j<yiSKsUJrGN%Alr<N5+0<MV1'
    '!ZtCwfGbVXp^#Kfvof%YELxL0!pUNqV?5m#R!Moy_Mac5g3L-'
    '6TkqB82&W;jzks*Qw6wVKu5<u(DgzpHJv$EffybIaaTzN0e8>s><LHD|98rvTOxh&fox%YM5ax5ukBORUoE2oQVM$;1GaV$kR=F8'
    'uiC<Twzz-'
    'E7H?~MsJG3iqB<u(iPpBn<54T)Gl>sadbR>{yfU=B4OI$i8#YkVU(f8wK&0c2ylnzN@B&Pp_qlyOp5{Vl$!Jmbw?}^BPl*8Kwr^|'
    'j0m(c&X^a=1V;=I3q9Z#j!?}<;=A#ux8YTXX+vhieArBR#NVO1L4On64vibXVNyDV3fjqZ%tQ@##gh1Ve?2x9;eY_PENX=7zR#Wd'
    '#hl?I%CKq`gA*E1F5|ms%B%^?ASwY1jl%MUm+?D^ozwd|oe=YpRwYo(Cctt8Todx?m5+zlFAP5VS{I5d^<KT^=n`dfolAwAH@+Fg'
    '|GyAk1|ErNVw%MAk=^r*sEAKGEE}vEXTG`4O^UGA^s(|ZwKruu9hO11TDO%N3r7|!4XCrWT9L+9(}jhFj9n-'
    'v5>_FH(RIs(eAc!Sl?49}^~&pbyUvL7IB^(_V?t2==QTj&4u-'
    '`ldWR)cP>nvyD`kfnLSkdn6!myYfYFAAwXkzMkd0ou)vR~oRD7Dh=b<9$yOqc$EGuw~DR+$Q;>I9g-?cHOezq~D61lW-'
    'j82Qs<L#5M2u^Nm23eJ$(K)TPRjxxcjKn#%j@<#;mF1|%YpchWj2&$q;T;{katc}FQ5|j7gm~(9mQ^!#cCFc)Y8~k!CR@|xS_{vu'
    '^{LKMXYWG2I-5@23!jBt(m0IPkz-'
    '}p6I(~n{cEY=l(3tnYQ0;l^rkJf|5dSIwto0wvIT>4s*ZqF3_^GHSeKS`rRm_cjFrk{69p?fmW)KbaTJtJro0pslX<BQQio-'
    'm?ue7>h+iF?eS75cx$_Yx@`bxM;#@K}$%wH{HsW3d1wzs9+b7;-1N=FLnknQ{`MWmMjDHI>43)LXhFTWnJoxVGjcZp&5^~u-'
    'h9)T5YNT30!z~|MtkRZX6%t9dCmM%}gMb~Re5|gR)h4rvl$CktzYaf(KjA>LaABGUmCYqH%7BvYfLN5ik<|JxA6C{%DZ@&R9F|yw'
    'i(;NO-~7|y>g8>1IIK$0Xcp}j>mUqB&}AZ-vr^+%pjvedX^x{x-'
    'Xa^UT^5JgpMD%%xiY~XYnN^9M5B5^BZk6p^uZFQ>c(+`R7An4y@hF1<yt0{%%ots6%xp5B?=4KT*j&fuv)&+W|FBwI-4%!6S-'
    'tEWff96W#mbB<XacdZ+&s~-)!W$g>oh>MqbWZmYq*p6OWv>WBAPE60j5Hth69-!Cw!)|8a2YcN5Hcb-'
    '`KF7A;jY4ZR5)sMC}bZUccQvZ+jRn)fY`(5KuDnAab-'
    '11AcF!dP0T#_>7UrH8Cy47ES?his>&&qrPFziSo8oF^VZixjK@1v>2(4v67&U96+Q=a&bc|F9FBQbjXP*X!ka%RSHR>2%7<rStjG'
    'Xtf)4%FL$JCJb6;WC@sFY+0$a8CzPvR+6I;)~L6Z6<j4<TrnZRjq&=k;Hr>K?+91P5x4@FKFZ1$?k=txj-abo&kVl$YA19>70tM+'
    'C-SMZiz(o0l2$%55>dSs@<5U`$E;E-4U*K@RZ7k3xTK0fxRkAr!=!haB07^UItRC|jNA0@44v7OmA|X#gzY>%9-'
    'Y{%2c1~)uA_6^7Tm+7Q-jaX?0`C1#ekLEZ>_D{+F6oHB-6nQ*~2p_^~awj+3Z-'
    'fQsdqgpGf8dSG?Q)wpKiJilcSo`wNpT`bwkSuc~-'
    'uHBET!g6!U?VIxMi1cU6X5>w(9VmqM)k}Almz>Zir?tC_ru2n62Qg$SlP68{F&Swk2jU=sPo<@j?t$Bew6ajR?hm`}CFOeZ20KsN'
    '=F~2>0VC{*A_stUe>Wi%!R^wN2;cDIKplupF!pjhb%BI*nH!tI&-5v&69V2Br$JVEuO4H#1vrS~^5DMKwgu-'
    '+skxry)3xL8ZqOb~FY0A#jCPiUBn@i;KSu0&grBZpzO8QWk&80I1Sp0<~AUl;$Cv_B-4<AVQP{?dD%osc-SjDYxUY<-'
    '9d#t|hQ6sUcL45MD^=?_Py}gyLU9GoE)s@w0)Co}zWBkROw5n}XtIsOTb91q)0=O3{vAm;(ofd~elcKgr)8e$twRLX7Y2`A>OeUS'
    'r1u#jL(9}pC`iJi(Lrk^iMGUKILQJ*2+9D4XR*8uQ0W!p~@>F$w6-'
    'vqRVCenPz3&`b61wO&PYmC?vi18(Hkl5{pi6Z!B~bLW0zl9NLtAV0)@rRKRqow|9(9z>D&K<-'
    'R%ff$LOzkr=JVN_O<PNPA(OEyHCQ1F>14TbFQ#&zweEH5Js|kmbgEFWbNPHCZ7-'
    'zr<zzmykj%j10FlSe<(Pws4_nY1YFg_R{#eD&(%PySapSti7F4e$xWh3$<NDc(pdk!qcxrpw6RQ)n!B<+X%4#6Vv?{a^WFfY{mup'
    '$rHnOleRd91Eloza2GBxq$RLCX^iCh8xrLAlpq=tldbAoL@kt$^11jvF+p39{4&FS!w1IH%boOA<9c8fIH*g}n#yA;!GFL<omZtX'
    '6cVGsxm6~cZWq2Dan1$$B(ZKz?sBfE>{8XmihQkC+p_Ao_nyVq{jE0jewDU#y?q2c?=9HTj2sZFNTEJYg-'
    '7tiEKSJqf8$}d1;A>~o4)`Px_^ukO2yce3~MNBojCI~UbIfHkAxdSu*nwm&rP|{=fmSn_U<=(c`BPW?ErLfh;u326{sRw35i78J4'
    ')2>~I`991{KMr)e?XHrhp*ntGt~Clep&VB$PxU*P(>PKx1O_%+&XnBH!X-'
    'VnFo2uXd<8~oHef0D7ofSaC%72Pd`)q0pa4a;=UFGsSK~T$J&1@m--wUEtdjM$-'
    '&!UrX67{6Oh!$!?G5fh#m%khuDRNnF{?7wG}*>riBVyZB~jvrvkj^g;HANkpQw3FZXr~vtw~c6SfOmwFDf0NC(MjQA%0PZrKq%5x'
    'mAWn`-)|U$cyQ-'
    '?m#n^j^<Z`9g+`Bz9rn2Lzbl<{5i#7qOT$Z1^>CwwJ}>`&zzJ3!I)!OxI=LLfqV%Uh~l2L8~qy5TZCaT)T}$?_@a9em)ro3++=~7'
    'xTr=b!YoJ_q9Agm9g64W*v_=t6qz*aGw;B8bLSb$a8r;{Wns}Y*(xp2P=tLEn}b<(LReUF&G<-'
    '|e?<_!o?umR!dA927L$ZXOtrY`)ekS#7JB=afUVzGt-|^3Jo+%Fr7`7#-'
    'O9vpu+gYakS;lnLp8;<#lq^8vopR7a(*^V8)P|~b_dBFH{sb7{Np=9;4mJmt-C|ew-0|zA_NUZX^%zcPS`bppPXn6%h--'
    '`)HT&;Vm%Q@3=a9Mnj+e%5o@r-0>@GNd*pK6gJ8xcdv<C_Y~g#uEF}%6e-`m_uaez{POxrm%ITLQ-Eidj7w?U(IuW*jUc`kGot=C'
    'B-r{`}8zSZ|7C!ILfYK<=jlzfsR;1&yARW$n#Kds?i-~|>yd*Tig3%wP7)acz@Tg21j!)%E-'
    '|gJXm$hgUP#7ab87y9rsppIo@%O6rB=Y&Vs%D9!)2NzNo8?v|p2NAvd~PKsANWN)J~!{oA1dCrHy(dbppQ-'
    'w;=!U*{Ez}1+Re`WSmNHW@^pTlq=#vbH69PLq4iE0GO|Qp=qw0*Mawyu(!DdZ+wPr-?wy{Vdw$-'
    'zXFmMEgT+1bBuKaqaEfsl29r7seTL46{j7f^!r8-8Ga9`=;7|`XfYSr9I*utMO34^3HZUGXLz_9eFE-i*6L-'
    'K_X>@)@b>R{Q;Neo%ULJyrHc=oPSNJOWBdfBVR)$rHlEts7<~FmAqo61yl{K33HDT7vT7#{?6lZ3oHY#hl+VwT=8;W7_qAV*ko~r'
    'yYQVci7RYe}}6k&tg9GXr@2w=`_tr$3=!lEH?PR-^F4v7AE{ZAGR@MVh3&plo0CP(AifN8Ew8INmDBx_o=gH@hf-'
    'AH5{;i?&W*I{#%Oe9=WYvYW-ScJWKH|bKvGdPuZG*jK=oP-oSO?2%LJV(17($KTfI#PrM3<$-'
    '3F%}xV>PibFM6#i=zy&@=XuGRZwcO_mLYiMw<RLu77hG(X5Sp9ej$T*h#C64XS34rG!rcv&+X|X+c41+#bJr(F_N}$dSFKh9NyY%'
    '9nsj$Wbqd(ND6XI!(vOV|t9g91M>)t>EQ09^e3zOD&8avmD&a}}t0{Oxgh6a`?^6;OuDP_qXLHsto9e!(Y?sE3(Yray#YoCf&(<0'
    'sj*lRfJJ~_GUVQupO2!$QJ{-=-I6R#$cR@t1*iMfEyX|e--Q`&sDP`Pt>fcRao;>?weWHzV-l*@;J#XZJrh4-'
    '9x4DhVEfh!U242%%QK<Su0yz2s-QhN?2KIO~qb_C7gu2%R-'
    'qfwc)*6mQO&O1`aVuV^FHWOMeF{Ge$0Kb|3yaE9`2}OCxgMT!Zn`Dd<q=0#P~+i%AoKF*s!fRq7|&zu%6;+wq9_<vHfAOB$A1})a'
    'S9Qw0(BlDkzJ@&wmAtDQh{PcvL#M;IO<)4I$*ko?l5gT7DCO5_!SuDvC{8$fs#>nd7|Ec^}~WS>jGkEI+TK4=sx&_|DwlDotz_q)'
    '22x8MOS(h!Ll8Yoom$yF3<?CF|~rys>9^ZIYio=L|75l)ff?T6r-'
    'h4RCfX02yy?Qt0x})?s4czFkVKVENgLSBo2E>GcGmybUX80oU3AM)%b7fJ-'
    'n|7KljArk3!e@ixCG>sb3SQ2|9GfZDNRCZ4*<ElG#}w4>NM>Qu!3IO|jD-HmdOUb}CMz=0z$Bxjc>)ybzVGNZH)9Hz4d+mTT3!zx'
    '#Q37|+JXuf8Wa$-'
    'Fn$;_7?)@XA6L<_C%N@XEo~LVGW})1FN9W8~pE(Ts=Cq(==?3yb+#DUIh>P1BS77hqp{uz2u~$`T5KCN&@W`=%xICN;ZDTl)j`R;'
    'S;aFV8*yVDUb{{XLwwzK0&rrZsy{WbXNUihH8>pwa@Hh!Ko~Uf{{efFtGW;ODF3fQyN0TJn5qvPIVfgkkpeh{cXOE0GKDOwt!q(6'
    'l7P=p@>U)mnL)CCjmo*lXk&L=KIx!|n2KwL*58VeN7YtCBqN5|rM~rV?TFD?091dC++!-Jg4^9ArsZNr-'
    '0+dr>QJN8~Bj7BfmSQz+e;$V+^*B#(L(cytj?YC*o**v)uU*ZnaVTnqWzV^6HpmAMWIFWnVD{0@E;AT$rmrmaFDn@%TlnSzxqcwq'
    '9oOnF_;`x~1evw??QfOA-NbOk1U3e_RhAKVUSQn_?GMaOkGkk$|g5L&}tZ})rCl|~(UFpUG<?|!A#Qw=_DUC~ckDG=%cMZO@_r*V'
    'f(_=$>Cq$t1!3m#_Ki+EkAC)(g5@P6sd?>;NRCe5s<NKG&kC~+EtC~G}k>~^@q$!)vSZFlIB!KZktH>zEcSRrsAuE%?l;Q-'
    'ojvGBOcz0B+yBPnY~(-D}-k?JcZbg9KT-5!>rb1JJBLIfUS2~5WHW`tgf11LuCT$k*-'
    '2f%HFNjZYaBCDCGDgJ<aub{6Wjw7*z`mOpxy;j{%@>jphRxtp7#_*i2uV768yNG00)}noNb95#QF!>*$jcYe}?(r{whY`<Cf4TMh'
    'mo{JeesJ{yd%pSZ%Pf!^b3d2mG26K)Bg4W$$;}(@$md%hd<@UW-'
    '0UKj1Mx1clcMHJ8RhD}xnw2;C^^;OSD9+k<M4kRc<%5Msb|95SJk&D6XD#NjO;1J1!|4r3Q(ztCqoe&#cNW^sI!prF;=tI>Njg$G'
    'D@MUT*mNrIR0FmC1r{qeDaYQQr5>UPX}9s8=ok{;LcGWD1|e%Ak$KK+9J?lezakg2QjjVDX$(DfF=z~W5w>$wfGS+M=dpMs#{E6o'
    '<jx0`)ZxQh<o$78Toapi??AEb_0jxkKa&gFVk)Mief-'
    '9>oK6<fks3i4;Km8aFjO9h;fgK__P*@cp;A0Z&o6)Ua7X`@z6!ph1R|ydc7`%DL{c&ouAS^0>F)k>tPsKm<7Smu&^h@#v7>JY%kx'
    'L`VuDBsK%2UsOas4Gc`dX!pZkc8R&!AdDSbhufUG7<G3E*|2X*Wy^U*Uw!Zs92Ek;ZBDHXm?_V9hb(-'
    'y+801pytRZCKLL1jVVgW`6?|c>#f$5EL=~Ib>bUVb*+``;dMnZRsu$Me;cT~nyhu29Lf}31NhmaKU)?_Yf4MNI=fJU^Jco@j^V}3'
    '|fH2s)bOo3Pw(YynLc^l$<DYm9RbC@q}7VetS=%lf`7LS!%Q`iM!>4~E!&L~b)9dFt#5XIvlE0Fc^es%#lO|~76yAO~f+{?_q!*?'
    '3pYm$)PCJm`SRPa*YrWk54zIdfs85uBmZ1i9Qu;~e*1sax)P8u{}YM{vy0R1~fMRTK@B@+`S(IH`^-'
    'kVe)6Jkfbr?u!0q0Y^!F)zTj(&0$RBhw;B1b7SYrCF}&Nz*&40mt0tMA$R&8>#ad!?TC%%JMUYU}&RkN%aI}S`FMi=oniQajs@5%'
    '9X+oa)U4No*QC?Ssbr5BO@?LB(jozf}>)i0t*S999C;(x_A=1S8zIYCN3(R5ObxN+ZX>Y#%Gn{!p`ZJVQF$^)aH!@3jiPC5!V@Ob'
    '<`C6JsiF(Al;zs<_jxrIdOkCsh%byQYpvyLYMs<(aAQhzYYg9g~L9%dHqwy#h`q6>2t}&P_*vT>;#`4T>ox(@zlo6KMhWu-njO=!'
    'L7dlh|Rx!F}!?z;}&o@XE5fth^wv^0EmNIZ*eAPz29o-LA_1scUb4#q%G_>@fYhY7W#$(TCLTcr8>`mCAgJ-'
    'w`{lEYHlLuKrq!lhmy_Z%7tXvs-'
    '??`bgGi8WbK@lv&steUe{i!HI!ZwUPgjnY_}E{c?1_~!K!7jg+d0l?P@k(T_{*e3k@4XLs9AB50{7Ezl?0uJ7b#Yw~u)705YL~vv'
    'KX~;XgignMVcAQ8?}ErZNhoR$qp>8lHGVi;87}<SnB>I<{n^7Xt(Jr>nP5ygLSzr;N%%vXSqIiM;y`OWSZz@~nZo=b41678W~}&b'
    'M}RGEb#Ed)Y_hbe$i1!miX?y|%M-'
    'f9PNf)@KMFgnoS}^jyeFl&nl?`)pA<!Pz36ADYAqsbY6_=!66{y(%WG*Tihpy*2~=v$!n*PPgTo<l_asPD-'
    'j{(%tkuN+t?9E0g^HeUDV%BanjZMtd<*YS`skBY*;#Bv*^PfRYnkEr3w*$i9c3DgE}DCl5V(khy#|J9cZGS(U6iYpc4QiQQ_q)|>'
    '6VV-#TU@}SzUaEH;{BZYm|Lst4g+IlFR%oO&e(#d3MU+!U$7566|eu&ImYTcE3r6xM_<bmHj^Q--'
    '`JEkURfKMXtjF*XQw8F;aDefq139s2F`%NAtD69oH)<hD?`qE_;3a@MHXo@DHh~hof+WK^_UBMhyQh>$A*q!Imk;2@_c+|)FiXJ2'
    'F$XL!wy3SEn!Yn+rgUme|jEr?W;^bp+Jd*LB=Ooag;)%q3>e~wu+QZxBBPzX-WhCi6`O9FN@m*sLE;%&C;>9_%)LwN%WK*DsUBS$'
    ';u!Oczzx`Aj1OS+YLyB=8H@j8J^5phG27ovxJL~4CMs|(2bvJsBQSYM$S1@L%>G-'
    'axnA?sqhnC0DFTAv>EQs)kL{gfl<Vs1!7pzz+d0ds7rsDWe7}W`1oe`iXQ@8q2Q?{!ifny(e>$q_V8#c1VuH8h_xS5Ie4a7}c-'
    '8Gou|B+@DFV~(vx)*WDQmiA-v(pWOtGJHXE4EVs8LUTouKPnrXMs_%#%Ps-Qd_Mn8Q5i<U32~{K?16MMv1u;%56)@3Fo6_zbL)in'
    'Wp2<DOFdxAYHZ=YjKutJ9(Ua$sQL1c4)WY7{?Kd=SD>4V3P)%((0{C`M<d^EClyp$O|y}uANCwO414BHWK4#QIb{IAR~JsMsZZ{c'
    'J`W_(5l?=jcFUIb7CYQfTJOd=;j>jVlf&u#K(W(E)s+{u>!J_27R)2yUipg4<Cp}1*MY^EKOKS>Rx;ArMmfok%4fxVEp|g)3)JN4'
    'mvw3`!Bo0_Z|aABYSx}qnvxtiKwphVE4=IramyEhnr!vGQUY`Dr3;6O*&>A#MAKXps))i8Ea?5)~>Jgkq0uvu583aA{@=O@4o{VQ'
    'MqQ&gz0x@-'
    'YdZIK7pD)pg16ugJ6f+tK09qwe|6jp4&I3Xxe=3%dJoU`=^_y_Z>JChodmQ|DpY;n)>3E+i!e)``z=b)W)?x49>s))6Fv?u>O*5x'
    '7O<86jQ8SS24wY6VnaYcheZ7uZ8=b-'
    'Kw!XY;IOvx2}><TI#OYTYh_X<&EK=J~q`<5=%Sv#tQ5@Zq+}2d;5o%O_h|C(nss9qe8R83T%G*$=0biP1V%I(5MDc2DowSk6SPOW'
    '8>!Qw=e#~R5hny29sCSTP(o(<>7l5O~`CDOc|j?2lYh53L34js~qAJTC!^n5J9O@u9QIL>#lct5gz1&pL+EbzDQWOhkhec!k1;0M'
    '?o8f#4cTaE|vX>P0FErO=gi$|9M#Ew#T9mxp-'
    '(S^uPnCyMI0uNvv6Af@1@m#9E%)WF(?d`n|B=k?uneJ~$h){BaFrWD6Jv?0@iymMN%Xx-XQmk}>`@naRd@b#|eHn;tO>kz^*Ljvq'
    'kHmFnc5uy#MeoGY!-'
    '&$?S^jqJD(e`~NcMT6kRunPge+1F4Ux|UHG$9ii8@Z=Bkk>JRhmF6o10V<<Dh<a)BY%L|H++M@k#=jC7gaP?ApvPIYvnw=c>`z^F'
    '+b0_coWcnF!TAimhz}lo5N{6I+(nhwN%=bKzSh|zw{S`p&X{1O<?FQiI<b~bDIJ7S3nV*UVq!>{lP{EsEujXJd7sGq*rjfzje(08'
    '<tWOe)o2Jtu12saks;UWTs%EfRF85|e0Rvo8mvC4+8pn6Z_X+fVL;SuEF_;Mi$&#EO8b>4dXx0<J~R4ckdmJJ%rZ0b@^ocYrXPY~'
    'SXt^xSy2*|8|}(+1pX|mWa3D);R`q8G}f@I)h^WNwyK`f*-'
    'Ls>)^uIy&^$g*cts#UyMROxf$BxQ9iUQYslL#Qc<t**XX?z&6b(0=ZtLl2kSXryGNO|e=vbQ4@en<==g=Y+*JT&yJsovl`?}q%uS'
    'HC_8PhWDsIuu9*@JX(*QgFAijpvF%%vQ%(zt-c6TE)2EcHnepQO|$DR@$dj%>y9wo>pllJ+%Xc^k1(qgzS(#**?jQ}DHt_O)V-'
    'ZYAYw#qtd%<!z?mYbCAhplnfC32%xo<^;gzybuc|$RyH3&n}_wcsb3wn;`!7Y#z#r^|eg2x@%Nl#`a@eA9(u-pLknd@6{X-ocO-'
    'n?qg2BPPewgl>RYMpuS>0jRBjq6H`1aSeh0b&RXwq_aY?(6o5X>l+gGYHbF&u!(!ejyP*3H`h%Ky-'
    'U%o<S6Zh16T3*?sYA;eYE%^n8wo;HGdm+($*`AtcDYdlNw2b0qhp=PM#WvbG&XSbC7~Xi=wB1%a7+wCk2rGI?g;-'
    'Q#Q5{A4?f$x`NzT4KV=4|K`?s%r<<2}o^whYKDhMW@ZzUX2+hB5T-msGZg}>k;nf?WF%$Y>-'
    '3xszc8nQMNMG2vxeko!0rZdcDg@2&cX=ddS6}a}l`Fcwo?m?GI((k>PS>NkT3vt|pvs-tB8JKGQ%<YP&0q{_FTVkdqSe*RU|vYXv'
    'Z>=fTbQ7PlQM$S-jb`$8WF~c>9yR5R?+QSEcReE*6sFGrL_vrS(uid-K*2R4tc*#bCeu$wrz|^=7v5ME6-'
    'fx;`lCD{{72ty6@ETPeiO@x2HU2WOUqpCab#Qb*r2&uh`vrXODCE*?H%_S@?HP#HGJI)3d@?v!@#OGf$~NSWn~IZGe-`94oG-nHm'
    'tm+hCHV8zt@*N%@A#X)mqpgt=JBpjF*zOo{?eSURO6bI?#RIuY5alcxZffpb)P%*8^UvFNV@uUTmnQ(dM4EQjaU5($4~JXKINZ^5'
    '(fMm@SL<6^7-'
    'd;9P<B56*v6_2}PyOZ76=a9vddtUx>aOK3{+9#WzzJZo^=U*DW^(CCMw@>~!xOpP9|KTS?8`u6iIQ_T5xeqpOo!@--'
    'W$v~G2lc6QyME41KUfhv(Wy+=>?#j1V{!z&JH#@AV1C}i`{y{of3Eo)r9$6)^G{nZ{ceN<i*QS^TTb7g7Z=Ii0Enx?WxvUU&;Q=F'
    '0!+H^ShmK&t*`tLxJQceUhznA%X$^U3ItY4eeXg@EB*WO^})+Odg{`9_QvNAlTlm8JWQUt>^;5l)y*pHp8EUX)K`P+Zw^m<?14a~'
    'wD+p-3{J_vrSptNEB|uu8N1UVbAd&NEnmEDU38|!wH<TAWkEt762Y&=2em=P6vYO2J>PkZ1xxXHpNzE~!GZp!-'
    'm11&ozRnqf#sY^+#iAm+4TLPwQPFl&L=wWIT@FH_kDrJ#yZ%kOA)1qbSK*&D;P>m|66$9s0I_vCXIz8pddj?1Vg6}(?OA&;anv<r'
    'wJL{rFxHfGVe5Mo9m3@*WDv<QxK5A-'
    'p~y@RRegtyb(x*uM7`mWQai`N;pfk#)7<JR|*<gJIyx;w}Hd;USqWDkyV^<M2wm7weXB<s1w~5XFJ+hj71z&NPSXXmbunU;8!!*u'
    's!wwcYRInz!c!h8^dqDV~#B7d2;>r%}ZYo-?%#X{+}4KfP1l=9sc>|;LA6Mmp_|^(i_(<O9L3(TSL-xz~y_6)?159w#g#k=n}u&r'
    '<RrbYx>Rn7naJ*I|CC><*j4_(;jBB=|X{+8iL@m1a`C9W|<w&3_f}{0AR0-'
    'kMhZMCZ9{?a+!3hkWFTjX$J4udR2vZbjewAA#C0_Km6u3H^*>5N0Z51%7SjD^SO+b$}+$JM+I9|M(#S+1OvnzaaJ~kPBeVvT0a+S'
    'wQjRde4dyeZ%QQvHgOS>hevnWZWGRuDF%gQ@R^2_rfDavs#6lt!C-<ZCNzGC#7P((>|XKR=PDcab^^1-'
    'Q&OP%azBnsD!$Zk;)}KB>T)BFQoYgx3jZx%QKEUC{KthalcG%k&jf2Pdc4n;tI0y5lFe0Ny2^>1ZKn(Qbh4bcYt?EZSxMg8o3-'
    '+}Y_4FXEY-mX$hs<gaA+}Tj^kr+zEnk&FIAV8*6$v=jlDR=sSQ!1w@N6souws23Kk1Qu)nUq9z$j_TY-gD%hpoWLb_}xlD3`8R}u'
    '^5g;X+IU8oW=k*4#>Tu$Z2`9|^YnMY|GZb{w^@9y~}{o8mJ9r3spsaIXxe`hTB%OcBh&GfdseeT%L$IOoUa^6g?8#ako9gowPWK='
    '|KAGRY*Vu)GgVSF&ZfX|I}B%?Y(wDwZHwa}g*MD(cW&@8C1@><=Zw1UC#74y%QYY*F*OBVeO2_;G_!V9E|#R)<mGq-'
    '%H@eX3VgDpGRbOjop5(CTma=*IGRIQT?)VhfwK$!rx7T@UEW#-aF`9>x-'
    '>da+|+Zteq4CL>+`Kqknnag_U*Bg<qiJAxEegscTZclW$^SB*N5m2|+?$j&OEK_ILyvi6K<uw$b+jf5@8jo25<**S3NIV@4#)Hg|'
    's{{ZE2oh|tpRm!SfKD7*mWdcF2w)3xXg&pht#mAu#xF@L7Rut66couD;~ZeG<^bRf{1c`stcwns24EvItSNkH4j#$FugS2OFN9eD'
    'Ot!rUM>`f3lZ}|CMPw0{F{m>OtW3R$dc%M5Gr$yYB%{wQ#hZ=$W_T&Xd{nrB|E>umqv*hu(2xFbZxdpI#hK)Ypp<!VoFSqy?g2i^'
    '7BH!BAyqA>?Mfw?tmM<#OeR;!=ktkb!46N38WiPFJVCS^Tc2*X8ub?Y1eS0**vo;}QM30c2L?Z<t41fj8m{~j-'
    'yyv=2Wrext)SEvY%k79#cpcK6I#3_=JFO0@Pz6)Jm?6NRL=lsM65;%|H1cUN5l_lIFs$hTCy=WmM*`ibu|K!In948I<5S+vd2kdp'
    'lAuizPz(IBv^afkx10@!<&#!J3xesg}!`P!DhhSjl92Uy5WB1i9NrKP#}OZJH8-'
    '2phPGT*je%NSj^c7@25b}^VJs$G0W1x;!f}M>}E$2!{`_zES25ej~g=h{N&)H^X%FP6)2ak4?cf)aEh*tE`7cA<9k2dytHxcqrv;'
    '{4=$V=o;@>o^*X#7zWKw}2WN-BJ2iOa8?-Ze?ZewA&TL#e!F4Sy5IxrFwn5j@T4TBv)~u@<VZX^&07_U-'
    'aKA<AWw5rms8pkS6mPY~MMJgKhFfg-_NzRyht^s{sm4V>-'
    'v7}e;5gw<KBY~Ii)_iecst|8^4$~ga6yt&GVWGWtu<Flr{AnyOv<~sR9o-'
    '2=xQ}sHvAXdgiza+hV1~_o@_r|tAhBBVFCM7j~+h!l=%H9tjtEOtE@Df?Jj>?;<FcVYK;XH<B!Hd3m|plX%h=Iokc0e#b7d4ky$p'
    'LIx;YF31z_=3#&O*?$;Yt{v@LGF*-'
    'hy2c15YJrZY~=0<h5Xo0Y%GOoMX4cWB1kkBa<EA9#u@Z1m@si{QF7=y!qBOee}!yL_l3CRotQ$8`7h7k+8S|d-'
    '%@c}Z}a$(|fI#E#KQ1FcrS0ItZ0l6l<{1_}9a$T9?U18hx<87unFxxFOTt9M=&sjlJ3go>92qful9tfr30UZ(zPXJAtWbwuy2$ZI'
    'EWDHy{4Tv0G2skFx03L&a(NdFi_?xH=hs?+IcEm}u_3@8e7xAP)1-'
    '&7@CW}f;#x(pGS*ss|EoPh#AA{>2CG0oxsg3o=lZm8dC9I^C;~CudKg#|l3+_45tCvA`Yq_=Y|6g1k3DZhut#mT2!L$_ry@h(Csd'
    'SGF9+>gNs7_||PNq~BIEIe@9Xo;TDjz*l_rG8|P@h_%X+<%H^@e#K)>{kHfWzMO+Og@1-'
    'K`SS=uBWPKtdT^Z_lVv^A#8%5IuhI*#rCc9Xbs1*0zlaex`^9lib=HQ~BH<sw^Q1^k$zq{75{1N4NUNmih~|)*>(qYsZL{*lD0p1'
    'F*YbE_^pxl%L5^*l47X%qFdLdfOpF$q1oVRkH?}1ngh<Joy4|&v6xy*0;j5CTJqIvPPtp0v4<A^apM!w?NTv`cQEz@djZ`6;Ey_c'
    'J|x_69-pzk9ahyl+(qd#b#-Ff(-@q)ZuqA;^#Ju4nU-qd*U_?4x|m_REc8J6tV^*$Q{NS5hAgpMe!UTX2c9M?-'
    'R4V5VvU=p$XnQ5U^i4we`k3gYzFr)6Bu||BTTKd>qhEH%~wJ+~EWJ+$aXErZI%L#{Nk7iZCr6;f-'
    '$!w}`xDF3H_5Fy5;bKe{}H4T_*9(^f89$YzoWG<e7+Qb{f)E1vwV#df1^x8mjw@lTbH(t4Imp@Z7U@@mXV9)dv@_ulDyVP|9hdw&'
    'HU?3k@~b6u<HHLUQ0%u!Hwy^I2Kxn9+~=o+GWA?3Zss5+!dzd;IaeY~%3-1_6-v#&P3zhDAcVAi!-'
    '8PzCdv0FER9lUaR^US9PfXM`l=>TtyeRQYa1XfNa<9S^O-d3!MYE43@R-'
    'ynhUm}_F66#WWX{p_##$UfVc;oEwo4;(H`QFf(lw~NR04ig!Q!;NEoIN%8=xYOrOkR7dR9@{b@xZL#pJmn<zPcIhtx69|b>w(Ra`'
    '@(>!9Tw=)wZ;^>iGMOeyiNCcR30+Zho@$^_9VwZ<?TF4P{hV_15Ad6O{(1z8-vjX7kefCNMc~0X5_<#SF2@M(Xy7cej4HWrC2>-'
    'YV7C>Ww;*9#wzygW-D@Z~yM<;16#YfTXjAGHPhyhTS@9m-(y=PJKD};{Cz3-'
    '<i6THk45ywY$|ev!#0ZCBWL?qj!gIe_`rT!B9pcv30xE>a(f(?(4y=Pln&UZJw%h-'
    'cUwe@r^Z`di19shkrOTc>84&jGVWCY6^p^thBb)tJ$6)D_kkgkJ8c;7*Azwf&b^4XsiNOfLSd&7^$OGQ59yT76m;lJ5!|+@MonGD'
    'ZEnA(DZaD?Uq`Vu{|OsOsZ$G95(=q2MB3-9kXLR@`IA3r|ft=v{x}K$%7B#rR9t0k&J;ifXl0g?!_)(kPe-'
    '}!Up{yT6E<}aaSFG*t}IGs04GFUNxY>sUNEeD614iVO+ztwGNNM;Yp&yV8v$@5CRO=c|a5hrHDDiXAiPx291*MTAs)t95uAa0=<}'
    '>*&`~d;nRa;5#hw=%1)4@x^e(1aK;~e6P~)UO$5ntY87<K<0%u#@e)MHWPnYHcM}wh0RLZ%&du-'
    ';6Qzdj^px3&bHkBRwbtm_MD&GPDwivi3rfhL`dXxP3>wFU;`E!yAGdJ@)cg@|K(vU2O2;S|490*dty4G|L`&%j>=!<PmnnLAjN-'
    '%am;8@!<}i{>1lvW={B;Inc`kx|V2FpuHFDcO7S%vWUvQ2zg-CHE$Jl5X>5-'
    'NXW)|@SUlaNobf*ymnPif<ra20Ip%Mrp>+c?pSEV~H(aTauN?0Q0zoEq;x)g+cGu_FqvmsDvb0Vr^Ziylz8UB6G$k{dZdtKmbm$3'
    '!HpJ;;pFt>s4yp8C_1Z<KF)3eKqY{RU;zGK8a4~+#CXYR^;m?M68k&f%EICA3jX^C%pS~UCz%ouMX5dc3C2wbJ<xF4@FY_&WTXm^'
    'ual{|UxN|1}6*+Wc|Q17CJX}wA=)T<>_UZBa6-'
    'Ds5U%Ca{CKE|n>4TUr1WWH?I^2uB+o3YBNuvEPow8rIjl_r^cgY%Lav*ULSBfFzx^fi%CRlA%eI^6BoRL|^@s_A&SCncD&@LZdww'
    'B<3bZN^UCsoEIXIhF}lDt%XL<$nh!FFyDY&LpaUcX;KFwWqb#icx>c;^a@PKvhDEBS?yq8y(Y>N>`o$1W;5G5MxDxef|03@$~@Jh'
    '|FCceohh--7UwAaVHFa4z+5C@UZTaW(>3nWkpEzk@mW{&UXdc&?ru9J+q$|>3jJm5f~aAI_XWLuwG(Uu9}gux7XWizGw=&D_X)$Q'
    'Rt!hBW|zk&pywi$KtN0o09s*L1*j=x369jPHP4WYX(syvXUhO9`^$hTY1Qz6F<-'
    'MC~y)KKTeFvEqTAkL_kazD>^|ecVE16SJ}>9siCVF>+cB<;MFFDMGygxtr|n8R}Za$qmTqXcsz$Y>yEPNyWt9aR&jp%g}yUgKAp}'
    '+9eo5_c@cp}wea!Nah}#{;>huh_G+ygiS8_dyl%72E+%}oeSTyJT#&W63<xrfucvoc7tvnCZn$<V#2bj$j`y{)66zw`J1$0^4L3S'
    '=AkDhdWND0d1%$MY1>4PvQ)|5YBlb%$HRcNm`Fb1ejk<^!zWwFq+po9*B0l)$_LUEr)y442h2h)put>|p_b&W&^Yrk$?}p#KGPrt'
    'i^Y5Q*T>Hn?2cO-(^3L$Y$*mv%G<fa(pKhMT5MpOO-TL4xgSK(wzc>GU@~4|;_Jp23v@ax5OusFolSz|~7Nwpt+-j^H>8-'
    '>qp0yNu>fQpd-)<C&=l;*(XIaT<tYooI9_+)T`z5F>KE;i%2N!-AeEBA+m-'
    'TxArG=DiAt_r(vd<AMuym?_JiT?{v%#r9jBX(<TS&<kQtWd?3uzb1@T)V>0>IunbKQ%dtOTBxz|-'
    't=1n`U(L2dvK6?jep&q&}I_BjH0&IQ8)OAk(dJh=Xy2YAw*+MGMJ3I1mU_`E_g^1ej{?9OQ31)Su6ynv;x4WrXizg2T8cBjT}aJj'
    'w{9+CAt@wM}`&l3YaPnQg|O6N&~Tc)q1UtXZE3;1<~zLHmMg1#oW(L4|NNPZ|`p;qBCcs=xh2$Hp`DiAA_RstT*sS#r-O&0mygy-'
    'kIZYMmDBNVtF;lfwzet()w{zg|vVrp?iFHGi-Qp;=XT#N1UbeXc|OBs*CW}277gQFj28+g*gW!2VP_>?G}{Xr$lYH<ROHjatP68F'
    'FXfD|%whkixc*cBX7e+(#g2M9zoW2!m2QrB21$)^etq0kJsOP9DRiiR0#jU*r_1qhzSbHa$tt?2z4aj0=T^~FPagp%Fu+Ut=LnlR'
    '}q45_Br#bZj;gm(iv{s7fu7&_;^$ljTIBJeRkKlS3=^Y_fp7o+z@?|E@P>^__iv#0an7yqyO^#8Jl|2H^wX*c|0B)%6aB<9whD{>'
    'creep+%dtRKc?m<A9$32QA=4uCub9>^&z4Ra&eKFDlk^jX76x&{G^&5?7RM<e1lhq2mKn-zBWNu>dOP6&nxz%nle>bS))w<a|F@1'
    'zO9)J_RqSsY%s_r-'
    ')kWhW$pzWSJHM~8k+J$#w0W+A$SxS(!UCf1jx*6A^nZv%{1b9SWiPDM+U^5_<m<W9w@~qZnU1VaoLhXwJoyZ8uiSx)*GlsDI>~)i'
    'H&}5djJa&lPn_z3RNy2L)tE`6EYt;F3>5YP;P=6}^O*EE>e4Eq@Ck=(=%aq5o3)>A0)uuvC`CY8SzkDIg6La;pvAL0+!*EhIyh%^'
    '6`4w!{-?PyT01?P|?JJ7Oazh<ZIyxdoouf`hIvNb0_J4<Ve-;r}%0fINOE@0Zld>e>++vf$GYL7-'
    '=qOJ=wY3+*xO>3ikCcnt0d6Dkle9qSmjW9K{KNqrpOgL1M2l)bM}6f?xC~=q^M2u9iaT7}lL6kzS{MHrkHj7Ha&!-'
    'O(mR!s^`o!`VBjP~!YMi3ihdB<Tr*EMBux~9@fUt^PmbCOoWAX<dWq=K$h62&1%XT*SnG6ajsv`knMsq-rclouodDwgHa+Et^%k0'
    '1K?xeTZCFJywj847miba~D^1e)lcX@C8KsJKmK*Cy`^oT#M#3$-'
    '6`lnAGcCKj{_9S_(Apgs7b~}~S`}3e^~=7?Oxh16X4{=w*Y<{(mqcai4mBlP;`9|StxPb4hw7~f2H^G|y3fBo(Qowl*N5vXzA;hm'
    '9Bo{U+5%?tavyZ-i%b3uKX`CBw!lN6WFxa&o*WuZ#3*R-'
    'Z9zk9j0AU|0URR8XDS^)j%tb<VmwgmR(IeXro@p90Y0s?JL~Ay&J)#z>#YUS)M6(h7H{}LnJXu5c>@Qyy`ENk?bmtHz7*Ck>EzDU'
    't(Dr#>ZUaU2J;x;kkq{faZAzw0fJ2qus$2cO%d-'
    'n^sUm@pix{9W+v@6W`L<pEx?H>G@^6!P9(Z#K7QXcS}emhQQU)CP=Lr)_}(UAJMY@)Fj(%Ri(rh*N@^3h)^N!Mjq{;drg|;?vN$)'
    't`pe>dOztRkmc6mHQ5P0}=)kWIJ{fxInTH-fxIgsRf#1@@`R?BN7D^jhnC%y=SUz!_-'
    'bMFNxdTr=?5&C;WZl;%va>vD+FI>Ur(bT=D<O(y!rA<87y9dy#TNRl3d+Cp&Ys9_CpsUQkIuhP!GnQ6nT^cP0q*Ay74O>%qSyUwj'
    '^O3IH7hGqE%!}w{&;NOqNm510+;T7>(!`|<bpi*dAFt(>a8j;_gyhtT0SQxbp?o^0lYJziE1Ks;LL}G9@>43dwIKA;wdBp-'
    '?#eBa;>YspBc@)(75=8lp-i-Njdz}p|5oR+~6k=Qf%(|Xz{-'
    '2UPL<lRPa7KpNvOPn2qgr2>o*~7sap#?u**|vXTMwYG~0dn3<i=@aE>z&{Sr=$S0nP&x7==wX6^Vv)dQKg+Nwx?7L{xm)C@0QY=J'
    'mxoDPVwaU0TLr7xI;Jabg+6xO#4P`+Vz(STuF{#^qpe0E`m`K4d$QF+4##J^;WvMKKZWypm)AVAa)_ZZq?ndQ$gpaw{{Y8CYxf_L'
    'FO0-'
    '?sb9UAprh&buo=(|S5Y22iX1}VKtW}oB((QaiC!iQnuWw%wZ)Vw6ale;L0Rw=Y`N;kE&qrS*oxptL7ry{HD*|QBzp%I0U7vrUz5s'
    '2A{RtYO3rIgG?7&o~?<_$}x%nx||3eD|cBl%TFs!H8NqiqrlKvMB`-aPg65p%om!L-2L-'
    'Hd&v<v`fB810}CWpA`wd6F6+BT)e*p;Y%p-'
    'eu~Yec@xa~+A;w1_PiFAMrh11sfQO2VkMD^AIN8ISPUUleC&_s%=_c~4b%^h+{Sj=9ZxHMS)X(-'
    '&#+ad|^7(1f>SOW1efPHl*o)MXnvH)10jWW%V4oe*Xn_39cqLHB0yBj`>X4c$;pRb4|KmF*UzLV!>QxgqBs0*{H;&<Gi(j(M2ls|'
    'RpMX1UqbLIR3Q&1O)~R`{ldgQ3l<>7Gi_XuxQ^foX8&P+dxUzQ`yI@`bAm(iL0A-'
    'YUbFQL;LsGcc758nn%>cTphpZ&VBIMwOO`OI^ej9BkoYb?$>h&AE@hQD5-'
    '~`=IM)T5}GGOGu>t;Tvxj#ELS?|Exo7gJpy|6R4qf7dW4hz>@xm3zOYlXkPwm-&xD!LOV#i4MS=Fu}S(f3^ZY{Vem0U?-'
    '~!0FMU)^R@P<)e{8>+W0hxw$`vyKVvVBeh1$S48sQg3R4|t}SW|r~>F82Jzd0ypjXkS4gEK#cUtXM_<BS#&O%(Xu*?^l0t=x-'
    'j?;p+Y;6V7Fs5jjt>#KPQb9+cW8J@+P7VD*{sDimt*;P6F$N)h~s|;d}V_t4J=4F3Jh|o=U`TAAVuA(zorK<o7?{=nkJF_AJg|ba'
    'aPZeRwsltwqXxW%la3v6@In#!?gWmCt(PUudnW2PH#-'
    'E@q`79qbEi$<VXp2<HEXE5(Juzptv0RX9UerkDMU7r?G2Ju1)IG4CybM*~nqzB>?ckbSZUy~6aB)%k2;#Mm%S$@B%oZBJ*5L+H@$'
    '*UC0IL#2mmbG`Opw)H#*5QFKO`&CRFAUByHE6GWqKtRn2&<1#<*kY<8k;*@=vk_s|wwCd)W{L&CPqmEXSZ!bX3+HghITcU-'
    'yVs@^zsxrolgG)RKvraPLM4F*AfZ4@zb@E<Na&A^6@%e>HB_$%s{DfQg<xTc?obYJOQx-CAp|fJAM`t<<=2qMDkG#=w_I5<`mQ_v'
    '^?s8$$E(LUYX4l#EXVl4^2$KRzL|-'
    'DSeCXc+iTAbGpr;O+YZt76eP98XcjKsu@o)1x4vZHqR`n!E9Ovcc9WT$p7Yq5A;GccHB;MUQ~9u*gIlMn495W?^xT;i<@^S@=rSN'
    'DM!{)q7oxB8{e!qbOdj#>uZJuAYn_O%#vinBI+I2oqjA%jPX!Jw2h~u3(E;*s-'
    'C>5W`2<r&o1s;bnq`=)g(W&`+l6EROap0igoFw;kd8)>XVGguOcFxYnd`v=Ygp)?`sE8ub=VFHX%GyLV=aOTk{OMU_O{XrEtV7Sq'
    'TTd0j_KWi%<e-)N=O!o-2ey!qw}Em)K+_jLBPLia+2oc9_JsCNq8WQ40uS?0_wEn`sDa-Hqb?1`uAy~c{6>pgpMMCVJ57B~O$4c}'
    ')V0gz%LwM&gwQS_z3jv!vf=`5pHtb|HEgIUDbziK(Vv8c69<yd9CV7cCNf=Y_6@}fX<4!UP}T1N<T)=be0x!JC=@#@6|6umHrW1|'
    'Yoo&Zp$h0`XJH^nA#m*QFLEy$Zu3o>hRfG`CE!C6`au?_{29QiNjx!&KwSJ=5_kZx!$ajl^PuC$xsWgZCSM=9xHNEm=nG~aPpLTJ'
    'SRhM;#GOqt1Hsv+PVH*d4*@X&Uq`fRg`h>qMBVm2si0wqmq3KLPnza&K`?l^NZyga%q@-'
    '&s?xahFmsZ>E3uhU+Q_>kFD)(v2m&3SaH*A^v~HB?JyIo(&Q(vzMto?VVR&6V27g9tA)if1@W?jaLraUi^~Tb@?+XU^(?TPOQ{Wc'
    'z{EJO<Tw&k3)hilStk?{U8C*o!qa@+4ZMqgAaVBc`_-'
    '{bp;rw=$hhrNjS{0HLGOMi86a@Y^8;MBhv%v}6;WToXi2grClA+A5?|iL|!SQ$k%s6wO@|1khwVz+vXnMtguSuf?`9Rd8>hJIz-'
    'S6n3*z?k^}il5WPx&anPMlr)rpEu&|V2l)>o>P96DFycnJdg!;7m9)w{Oq!`-S_@R(+?-'
    'jfMk8h>)KJsNXF!Q@S)6sZRANqv41tAOpiBVa-'
    'M@|RZpL?4NfMh{Y|>LV2|LheKA%Wvw=S5(6~F+&+C5acnl?u02`d;5a++gcSh#ffrpl{K+{4a#Uc+{dM(cD2i7t8w1;gm`nD7zWK'
    'D_ZHD7qm9dn+0uuy-r!<ri#BAhJHd>dcqto`0}--'
    '+UPg&CcC3A1+2v8xSt;iPA5`AWQXP3IfKofMrt1_m8lyF@phvEapf*GrR1V1D-'
    'pbpm^tw$0f?UXNI>ESbQ1;khR{lmZ5gf{L~SLM0ZDceNjCeow$_dXby7LV{fJ5rEipIo>J@9?S}W-'
    '$(<?8YM`_<H<L;l5`YA%&bi80l8R$YO~SDqKK$%{mgj{Mf67sE7<f7FwYBgT3f8|HC1?{O#u}6CP&FUe0a9D?_9xxDq|tL=y`XS-'
    '+UBBYXy7mAQRDFNk@yaeaYvX5Y5SFxO(b+Zg>i?Pl5MdsyHu3Rr*m$@MeUBE+4027WT_W8pW-y2NT;szDwxORk$$T(eON^1-'
    ';4a<EZOO5H?H{3&FVmHd0lVA20u=ZX3k1rb_TXk5y*sL2}`Z^D)8CDtU#jnK8#C{@Z1%YQ`tz#YXVxTGOcGgVI@=POg5J<*yRe8U'
    'tFpmS#C62?atAz)9bISuB{&n`>m;sr+lep$`C^=5VST2687#;DofE#ocmGWo}QkC2gZ|=+0!JHMDmM$vasUgAp{^Xh2to7$P_TZr'
    '%zRu+I3+3CmUPT8?Gj&%`@u1Ma%eiZYGZd2(Oc@Lr)4b3f*B~c<2OK@z_0|9w??i7OEqaWn5<BViyIhE(uro9buwxQ&CmGS359fT'
    'nS;K+{4de;^Sw52B!7hP+2$*sUBD>7!}AJAZ{hl$b+*XD<eH+X|9OY_qYwtY2Dz7iFi&TY(d1u2-'
    '{AjUJvW}h!9Y)Hj0p=>cnEavp$%LWDB&=8^0Jz=q8r%_}Az@BaA%(d613AS+bLvYy>#4s?6C=Z9%8jq5=7qeELU(r@IV*pd6hfSU'
    '&Vv*9@^}A~jD$5=tO4!{-'
    'Se;B4aWMdl=p^Fy!UuPIzdcn#mKq5Gmk$%gn4!`N|rfPdj9k9y5~7SzpXo11J{B_%iA(b18iM1qpiYJjysBE-HOkA-'
    '*&=im^?A`dg}&qxlYXc^V<u`;%ivbj_Z2r+R`rfII2Vq$pWVH~PAK`MUIZU#i9K%sq92xMa2wV1{Sok!Z;a=luuwHQwP%VUB_$vV'
    'uZ8ut1jH^{`q!IA%Wq9Y^0Vgv^d#q!t-GLs#CnJgqR9rAedwuk=t!yfY(#dg29#4`!rLFD5&0M2><H|p#CR;k|?QCIFT2C`4-'
    '5SR;W+}hlBFl7v4a9<pAvA|h66C!~cpTP6Mxz`3~FJcPlvlm$sBbG24^Ai33kDF&+9e(}|Mm>Ns*Z=-MCr%DN`pfX^kMYY_Uu}K-'
    'BYe4i<MrD=yfggjeSCP~%<#R7@MY_VTZ7L}{&e&7;KJVqAAL%hkk0(iiI<?o;TPuz=f8v|hHw5by!b6^i04nD{1rdlyu`vKuoOzz'
    'pVvO#`ti-drS|~B;G?g$zW#Xg#`_!BPOyh^pa`GGYq*pDLTs=AsSp}`d~x&5Z?-;t1-'
    'gu*p*JkH0*vyZrw>0neEZd{GuNj#um5%M`Foq6zCL{GooVL(KfU$!hnqLfPcygujhnCEzW9&nI*WZg%_1BC44Q)vZlC&&x!(htI4'
    ';h=J^be6;Kx(9Ke#ct_Q~+_-#4yb-'
    '+brB;MQBA{q6R0z4p`1vx8IT*drDRd+^2gvbP)8&TZa!M`9EafBElhK8F|o%xZ1ie0S@MD}(c2Y`*y!W(9xi>&+W4Z+-'
    'XAtsh@yK`I8PF9Im&B|^LT_U#jYW&jb>rE;x)q^<{}C<3h+HOk&FY%pk=$Kkb8S`dw!e;i!>)8PAW2RE+|PIKD0{pz``FW!Rb9{&'
    '9U46Z>Xw{CqtJon+?!fV5epR!so7$^hO!W%%i)CQoGrQw1)gHvC@Sd)p(Pv01xxB=vM`<)Bsv{bvs>oyf-'
    'pDMxzE77G68EX2Ms{+oX;TkRINlilVw%|=hGf{`xZ1SlNm`vk-bH|I2Hkw_f9`q2}9vjG=iYu|w={J5$VQLx6N*Mpk7Sx1iB1k&b'
    'Wh-=Bu#}`Y$hE4lUggn7CWMtkR@a*hhmTPP7nvBA<-'
    ')4ed+TmpH);LEu#_Y{4lWsGlx(Bh7RD54wQ8SdiE`2Q);rq;m|`h^1lg4KJ#|pMWI3`9Ty=74weHkpio}_GHlLneNrl~7&+NlW?P'
    'aVsot`R8sW10EhA$so|Ihw<DxG`ip_Rgc)}F+(|CK-7-'
    'Zwj|6g)%)_y6aUPyZ&r<W#$lJ+}I2*J>|3vRGZ!3Z@=DaH#ayf#1?KK(dg}C$n}fnJrWjWxJ3pSF+{YLRl&Q&@)dy{P+O`UZM1HA'
    'W*?fEKR{XU|E!con^T}V2s`{2+ZzFZ1mt$cp00?$1;gnIvGo)W65mH%EzokEE&rtVwq$tosOllv1C4$OvEhs8OtVPnRG0jjivIj6'
    'qHNGEO;2prem3GES-'
    ';~6R}h>mQ2U2YzzSBV(CIGZN*ZlSTYl{a<M|pie(D1j1^0#VyR3lnTuJN;W3tqW#LUKmd?adxmdCgOIk5270bl3@R5n7bFow*ma<'
    '~WRLsi6a#4LKkI+z{@jP|{+J@dhC!kx<8>pB=08kGg0RR9AkYEH^90?2nh6E#lvB8j_^$hj`8&6>`pkL4(KtmeQ0ayUM06G9cfEO'
    '4-3WowCfHA>PU~n)d#3kYsPzlHdoC1~sxqt=>(NRFO05$+W$&6<xIJFVzHMEMLu``GT7(yQE;Xl-WS=bTiBL7U|;9%GQlYi#1Gtf'
    ';K0RK$l&;cnh5&ScYUB$^Q@J}2*rb3Nbo=y>ZE$jpbR=}2_5;lcxBWS=nwhIu5g7QQLGy{kc?05k?3yoxnZ~ztl;Xk$CBC0e~j+s'
    '`22udMgGZh7rvzZj#b>QoCk`R<8d{{K_7*Yme2q!PeaFU|F;W|p<@?Z!hoC5qL4i`F%GeGnT9fm#uQRCn;hzVR^X+#W+0w^4?fZf'
    'a@MgT9kQsGt7)44;B9(?5RA?hCymHR)>FK<1p!uDqvSeobzi)C<xfG!+SmevEzO#()eU^t~oXJjdhSV;4TkUYM|0(mTujnOLvnT+'
    '8oC7>Aw$s!Vh@;LLjC}~m=$B7t$O^M?J3nM_BIx3VVU}AwFM5vR(pXnIw14&k#Uh-ZN(NNP=hMw|4XRvgV%A`03a3r`6V?;=4HV&'
    'Ll(H?X`b`SeoVBMqQ*j?7O9A5<t9XTq8oy>|Ql;PdvSYk*^(?(z+KG{})%_rF?S?}pvD#pf@XOlvp*iJ>|MfY-i2NA_-'
    'SiEhEQL7xWMO%@DXkxgehArN3L0~e$yUajmVtnEl-qQ>T2{uTJK`ziP$J!&PY0<qT?*al#Ff8YZlvt-'
    'k!)aP~tZYt98>6EHZ9cTy6VY1&JvoNO0z+Ol#-R~;v&oU9%m-ayQ~}M)$rZy#I7#Xp!A`Mt!0DD1Kv+3O>V!s)_yi-'
    '`JRe4e<H^GPA4wuD@kFCfGa_VA*!V2!D55AEOAsxI?g_M{S^x8_Ykak3`1<5{w1`d$ayoI#v;IH!zO%cHBU|vheg)pldPrI%feuI'
    '<YrKpSt(;|19G(WyAVGovh(v(4_E;WEwrpibC8x11J&%=a*`ktl&i<7pK=PCS!q%<OT~%ETfE>?zv*+xLZ8o~=-paRb-KdiVAH(G'
    '^HnMV|X=E>A0vE%po{WG-'
    '=TsvtkK%@g=mOMn_0H%SbV)=gUBPw7*>VXv)8KA7gREvUV+evS0B0|0WIl0KY>gRYvxG50(a5~uw#C>2)$yt|C{onC9(I{^*eSa>'
    'Un$$&G+sy9N`QhglLLc1dKZG2UrbsK0yi4P9T#=4Vx&|z{CVXSkj=dr=q6Zkng@b0&<D^sNV+E2b3v#usbwj<MC`J=@qc>**lQtW'
    '^NB|0yykhh6lXA&#3E_AyI_4UozK022(<`FqG}Kjf`nN1v0iwBv=pH+@;_XtR7s$!ILibW8tm|i<&oZ_${ngC4!WO&al!z2tde+`'
    '^cWf<@{;Dl5GuurJPe%@p;Mhg(`Gxme0g9<v-'
    'B8XO?d`M?+t__ZWazY83P{dMZ0Q4YzI=Zs+s|5+UOiRrhp<x@6HVb8|e+;2qOq<73ac0t*YYQj`6+4^HIU6Uud)3cG{{IVWd*kqr'
    'C_{q{u)h++I%cTY}ZaB`b+Z;#6jS)J^t+siSF%1YQng=qwpyqVyG;_Mxf3U{F90^#G(vRtkMB`6DFrAlRW_QDKeX7E!aNcasN_KI'
    'BblxlUvzC!h^42Q<hGfe^c@gS2YoN;FQTuvqZOIdI~<(V>QyXl&Dh2*<M`2@s@*(V?vblXOqQ3&b@VjX5MhA}R)=D%~U(3|bM0p_'
    'K@VYEe^tJwSoX95g5J49>Q(cEN+QHXm__jD3PBs3i|&58dnRmDi&eHEtp^0EXYON!rf|Ei#~+lQb;>dl?(hB9koAJbM`$h_P}WJ0'
    '5P0hkD(S=ne2nwSomC3iVY;NQ6caKD<J7P4M`aKnxynLG*h7hZ`jGH-Uang4!0|w;5to#2cC!kPZM=(g4yVppM<b^ilT$3+L{^f3'
    '_-'
    'GAcU9kOy2J^amq;}Qz1?doikw`+2oRvTRNUG&xu={LS&h25J#%L{??Vo^DE7dep$bMCNMI3Ah7=Kxz%g$1jhFq8r?p608|L4e^|f'
    'rZQ$U(o#TOEVBgN+gMZWlE6d-k-a6lS{&n-MQ|oVC!{Yd}WRK-|gFfQ*4heA_<66hnfg_{oOc7^Z!sCQs5P-Y3$ZwC|2Z4D75y6-'
    '`Z7nX~hTeqe02l=5X4EB|Rcy~C9avmL23Y-'
    'p+@!#Jh;7TsixlB?JH2RS=ep66%=MX=B~S#f1kgvZ7sPi&IU;_eLP#;VCjb?8##uZgs7p41mu(nurI6?<q$><}b7ek$qG!B_!#1g'
    '4D{Y7~WL|?f+JkKY5kic`o288ccVu*wLdLF|p$f@>M_9zvqeeygXAHpd9~wUtIC$v5_@3>*J-bE}NzEJIqvgEv{Cwlir)%%O-'
    'MDmN_35qEr*}xO^v0RfjR$YH?~AsX29^|-'
    'iGHKB#lh)pdx7VM$&yI`XN1#T$Xc0PZ=hh$w{i#Lzle@uG_4LJnBeRsID^3pm^GC<m{6E`hB-!>@U@4hC0-'
    'IHxufBzh7R8f;{m0>GFflsXH%G?I~k3GO=v&~C)2_Y^mN0VU9Oeqk8|!jjA=fd_7G+~-'
    'aVL;;qD5Qb;KVh5ZC~KZbgMS^2hv&m|GDBa{Y?f@vCqx^6Pd0=QiS~SV^+ycWwEJlacIWM1dSPqXh1DLUuDEV0g+CZf(p5UGy^oH'
    'zSpok!W&HBUCGVjif6Ey5{CMmQm?uq_~!%-G;V?Ri5dE9?b&-'
    'X{GRj^a&1!9{l%+M@Neu_z!}^5SM>T{497I73q;u%_Q+Pha2q}woaqup1Fc-'
    '3%ubBUY9k8?Q<Qq5ZH_fuMWa1Fi^=CGfPCbHGs`Xx=_nA=$TaP8gO;h`p|)ZGZ3MIIHo^-0~bUJt@Ve<>jW6_qf?2YByW-'
    'h@|#Bq@3CbYEk|m_Z)gMHZDA&#vvYYbIQ~#2=`%{Hxv6RVV#+GcM@)hc?YA<_FO(R}rHc7XihL;5OB7JkM5L9HU3A+dn#Q<VI1Z#'
    '$My*=k;^JZ-'
    'w4l%N|4PyNPV!tUS`qzDiEaRJjS(>ugx*L2byzC0qU+?t>lV>Y!^<1z9V2%o=Ke$f_6Fu{v;tDwy7uioc!)W#5Dy#{%cVbzN+Gfz'
    '>kqkm1Uo;Wa=h^YCCk(Wsp$A130b`8U+isEv`Yov1fUMqhS=^9Z8d6o2xSCUpSB6TXj&?YPRN@@(o><!i5?2IjCfhd1PBOELnuax'
    'j%*~CUt97aMxXShDT46@A}KfllP63V-26ES7PC_DIMajUpXgSoU`=QxoReVNz(E+MGjlX&S#9$!D>#Dt!(3ebMW+-'
    'o3KsqDB<(Uf+cDb#V10_um?1YJA?aRGAPEZ;*jmH^=T@+A$aDqMscaDQVnMVVkD}#f?%PQ{w77Fe(E?!=^Iiz@B>FqTAVeE<22l;'
    'tHW<M+#USwnROiaqNTh0xcl4O=cTFUyd~;IGSO@|M;GKX;>w2m5CjN&QaErDFy{z6|vIIG!Zg<Zk_84tQMY6~?477_PnJLU5CY5F'
    '?5#&-7J15*?RuoP)K==6OIBXZ?ggF4b5%*$%=My)u(7-'
    '?!EIb$Sszc*3gz7?v6jXUqwfIn{vCz_I={dRQDk{rg&Lu_&+sozOK&?Sl^e_n=ets#SMLING&6lk*j+%x5C;G@R!Q((5H$a(O&Sz'
    '>ckBFH`m;s8dM>$hiGUGa<ON*LDjp=4<{N;e5SZClZ*SZN#Q+s-'
    'O)N=Lg4%N!}2pbZ;IuOLEH6d_P>J6<|KlvsYDC59C=%*Gr+4JfNYGiZ*40KN5G-'
    'KF1y+h++AU8BE8>KOV&0s6gKL%ExUvAue0S2;<?yX*XhnRV;K1DCDfm!MD>BjkwK`M24FtD=x5!iVye;1%u#$X4EZF3t}Z-'
    'eRS>D#NfKR`G5#-'
    '(!zAp%j`ExzH)!)?x7`JXl)#OBFcrb;tbu9j(QJ%~$l)`R#rJQa%hY9^Po2Nq%njvSpXx%O%^6?7lPPQYF3Pv2?&_>*IL>w_Viw6'
    '*zRle2hBq7!(&-dDDhGcL^P(~HfYFRUzI0Au3!-'
    '||6b&W5y|M~^9t1W8w1BSA0h?o>Fc?W}T!eEDR?F4z0A)*{!AZ+^ulwHKN{ecb%<sSmD#Sr4c3oZ(}#l10;L_Yvd3zHBDVjd1gmc'
    'UPW&NKBx85L(moh5G26i?D2E>S(A*%DTok-#0FNL7yF9FlrpoI4j4}OeMcGldsT>csD+3Jo;P-'
    '6mel{nH&b8IT3N;7f%tOn}$vTHeBF3S_=!%N@hd4{@G8>pU%p8>?8!-uw|=RFvX>fy!3JN>r?7px*)T-!3c(Har5d2E6aC$D-'
    '3h<gf_<X(oBZbvi|W4G{?#sV?vFH2SGKmUZUz6UtDO@%P7~&OfGHHsa#op*nIG-vP#Y>v|gcA;&N**E}{CAFeWwpBpaSsaCVE4GI'
    'm=@bZg0%X8s%)N0-'
    'TL0KEw8Js3C^&_YvMcq*!lmm$YQ?b<{DjUK06`v$j<%27W`wIVS_g;*cxu5Q=*OW<wa<v@+^8QY6M5ADD%i`h~N+=7CJ5gCn+Mq*'
    'k_(?i3d(AZ#f6g|cV<LG~bS_t7v=likynS%*l2{xg?A5XIT7A=H$4}3o)q@7(SI}_RXOIf@(X(3t$Cs^@M%8goM*UCZ4EWR9knU^'
    'YXelpx>`?}dU!_MOnPcdgPQCUJKw{P!-'
    'o(*7+;zrICx$5h9CkeL2se{X~5$VoVm>fEVx?bL($1?Ce5N%NiILKmUQrBW4y%54EAs8+<8w4;c;tN(PQ=QMJy73z$B5Qa_11C^X'
    'U^798sFo?x4yLS3whr7|cM>OXu?zX+47fB4%M(27ojZMspacZdGZqebl`8kMBK?(e5*WoY^IY#{C<8(43ELmSzPBmjAe*wYWvd$<'
    '6llp(m1y0zijb5eM+8B@va-7R$v5XGE#&-'
    '0r7?>6OezPO`zh2IseRotdbFUHU>k2^O<F=*7<$noprU@gJm!A4kB*x!y0OQAu}0T(`ijh`ZO@Ueh#2U5EHcpGQV|7)^R<HzGUf2'
    '0;SsA2-eQ+;H$VM$W%&uU`Y59-K-RGVDHQE$CSQRy*{4zYYZi;=T(ha<46wW~!<=-#0&X_>VyZjIsd@-'
    '*NJCjE3Icpq%YQ&MBIiu%1Hm^d)F*&*Eo85qYA`I5DcVyw)YLY4`>`SGaSN7k_)_%WZrlT+)xi;296UW9w9fNH7+=EN-veQC6T<='
    'O32rNa6^Ep%KGI^gBx)oGw%AHiVq##RPZN+k5^peZ%fQ581aLj>rH|$SvlS?!!xxoc>*XbyWfT!H#0ZK8U-'
    ')QqH91)M0^OF9a^X@456~ZiU%vMMYNk0Q?O{NG6Tjhey(t5M6pEQVtS3C01iTN@dO9tjp8Ot(8^E<{5DXkaIN2(p9Z}^&VH}R98{'
    '_S1ftNHGRyIJwq9#p*DFT)Dq##J`mgbtR6L-'
    '3qxQNu!gFZMDBJ%@`Ifw98l<cY%IYLM{^4wa=>LY0c^2V)KmuX?bK{^?@9Cqu)l1Fdx&}85*0fU!3Isp%I#Ar(hb>IY%ppD0o8E_'
    'bb(g?6zSQLiC7|4uS+o%RaO5rddAU>Fx!M|Ka<fYQ9<!vw3{)C(1grk<LLc0>R0GHvUyHvrU<ltIr6gcfE4tzmkI*WEOkXx2eDvJ'
    'vHX;~tjnwXT8q-C6jWdg>zNFZ|Hq3=ZA>&E#-'
    'NoZz<qlY>5a}fQR66O!Odpx!kE{04OQG4TR6*)6#TPFZw0+pVeq<R+&;1Tz*^6eDAu*`U|99gs747`_Q*Xni$4gBLJ0bdF-'
    'c=2IVR4Z7N3oADTUeoFP7QVk|-'
    's?GQK9l4>qCVoYg$k9tePwJOA$%+%zMA)vwh^8{Rwp5!u*|!7y3~3DI9HpOO2L;>=)Y71hPDBz(V0v5Nld>a4!E_h=wG7z5oJvOk'
    'L!NsG7zwn*rIPEb+9-Q12~QZ-wY^>1F^9aLW<N)MYF17gxb)n6*IJl9+77|wMt8oq<fk3yDFY+PfvyFoW-'
    '1~&&(9E6@Dc{_?BR@QYxe8nToY&XQp7uPnGN>Y9+dr7hVN=G@jZ9W*KBOBqp^JqD?ii9A$2$hHW)|WUheza@Z6)2`iN<lGrcpLv^'
    'w70SV1KbpHeyp%Y}YqZfSmJ&3*s`~AeL8y1z%EFQ$;x{Vi?;|9(wLP)Z08yBPhK5OZ}SnTZt<JdAaV`sAY+_V_q)|G$HWM>ykQ~A'
    'Xl5nxj=R|M|7f*))iGpQs@T0a6N%Y48zjS!hg2O*)^js!1NDa~Z2W>NxD*YSMA^)P%=HK=H9QLctaCS3vcW;%tjdMjJ3dn*Is_NK'
    '?KuB@hH%hixLA)BoR<MUQiFL|nQGzgoi2IKQqGd=C8=FE+i<!dBv%4RFWSe?q8%L~5&e7FMs6j$vR;bPkE9A_JvoZ&7p`Pb;TaHO'
    '3rQ?uDzx!P8}g$r})E&Lmv62-igN?N7zn_Ae=-'
    'V_RYV@BYwT+9eH8vRXDWc};Q>!&{Ch5u=;HJlPijmCVF6p_))BPPNwaouuNU1~((H%Sp0QL)0*JQ!}}@mI~8ms{Y8yh)14c&b(rY'
    'tN|Wi|gXkXKQDlAhOUn_el%9u{TM<|NV#*mGNUu4cKimMa^g5a=I1=XQ^zJGs!od2y!@dnBI>U2&kWDv&m$zl)}44+L^N%#Ax)1)'
    '9g{|bY2l)(|oEbWePOsRpa{g#^awhUrnh{uKHAx%~*NR8Df>uug{xLE^WRVhRd%*h$EXu{2iW~x2~b-'
    '>$oaF);Et9fn9W~E6>cNd}>Od8|Vz_)aupejRy}l-zkbp^REdj-'
    'B?u$72igx!nk}F1R6g!SIwKhHZFYePb`VL?~<rnxkQH4(s=sI+OLmQ)Uf>)swX`7Cn*tDsvI{OoL^Elw$wH1rk}2nv`3|Cbk|w+)'
    'l6!e7Bah7aTb3joX}$l%Z}+$I}+9shErf<bk`y1VyG4$HKNh@P@J8#<a@1Fwyi1Z5!g-'
    '5suGTYzQ465iGV0MA#m`##1G0+t0sth7<egQwz4uMSm-'
    '5%WJscNDc;x}VWRG2AmK*jqg>9~G{CLbCk*QC4VY9SHD}jp2uE%lU5opdS+Yhg!qS*H#ppGT$XF)4uGv$aw@ZtV7C9bL^ED#g?+w'
    '&@153RiH0}-X8D$w)g8sJz9<X6>-'
    '0kkJV~^$@!9%zQWCZXD{D(=gCF%_;7V|nKL0O_Y`D>t#(V%`!bb|={PXw1eiT<<1T(BLdWa7VUVK+7yH8OXgts*KT7&7vXxm__OQ'
    '+GG`;f8haDB&PM;l(fH9<LKL(PCmeqW3fH0yww>m?21ksE0q*X`mMO2GE4`$xc;EZi4{=bPdAyy6_zYdfoibKED}N^h2r++T_+H3'
    '>;TWNL5FuMGek)lZU=`ql@-'
    '+)+%B>6s?kZyi&_d$6K`OI+~dBvaiBeQ+QBh@b2{lJxL~peVD+h2dIVf?Jw@PR#bzP7j4r4Y+`_Yo0OFDJpwUoErs+op6F0K+1Au'
    'zWAaPk4)O0OzT~`bd~7+`xh926bq_*ikYq`y!;bNjq8~PvfO27|DVNaYBc2jOrf*`A>4Y}v*tu}R{@#Fd55NHz5xHl16g^0EUN9x'
    'w(Wr%z=+2Bf22rG4W{lMrgh<S<LNwWJ+MmFEZ5xiL_a_LCy^VL(;f8<P8=ExD5yyNOH_P$kS+o;g4<KhIJXv>qjBcX+VTExGF}1G'
    'R0O0TQ(ut9cXpoLAqX}9;Oe*G}Wkq^%IA)rPmc4A_lGB2v@(O=dZa8@5DqhQp!_hefQsNF}#Jn=l$97%T1yY?Jr>(=Wx*>W2xA+4'
    'TF>5UL^}<U87wsxn6*)ka$vp(kU^zoh4upbju8k=as2ae<$P2_({d7g=*aTo))!B_T!IjIqxJ&+V!P`jUXR@Ue{Z`c~oao2*bS#U'
    '{1(z18bJ1#HHb@n0L1xarl^7(7f_eWmK&?80o5B*w+g6cyExh`t$#M;g=({-&hBso^ik|8LJdQZ!nvb|2e&KpH)-'
    '<}2FeI1zS&QJjTO>V#YoY*rY$WtgXr??zfeP}!SaU!kc5j&ic}FgzR2d{g(P%=CgiPHuLuSm3=&^7zVQID&4afCZh>BYf8uxNdes'
    '^Iujv#)sEgI+2u7y%Y$_}MMMlzz?v9P6CdQ3|sQg$p6iHCK!0#_)hsIV;>r^2`v3u~dM8Mi`dLyOx<O;4v$k%X2+<qW=uSftoEd&'
    '{TJwwRncV`0;dhD>ztji>E&Sc@2zZA8*mA`#V7b~xfzK*Hg!-'
    '@MYef7z$nw#b}nL(y2$jzv?+bl8ZQsjz07kuaKvctlU9EG_0%;7V#06}Cm=dOL&?iMSO_r{Y%Hiic6LSRxrlvl5AE$&?v)E8qjB`'
    '&8Q&nLE68JRCN{Ml_a48Fo00ro>Dnb;Ck4k<hd#H>Kx3ZGQ6DZ(!S@aVm_a(`ZOSDP51GbvqH)ZNtzLb_f+S5@ra`XY-'
    'T$jrVUipZ&w9wzfE2w~vH@hTcj?lPM#SOu!r`(H=@#Dcz2k$pklzx1ORpiIa*?wQZ5PowW5h`fjF8Eop^f5mQe@(@7&~n|4C8Z0r'
    '}_xcf`v$(_|pXVxBm?bpwCXk0C#X`(MlGpeUGGZ{tyiJ=v3+Il3R>8V&6kLr)_f!l>7K6I-'
    's&Dc3`)OfQkGI!Bhb~0(Cjkp!D<7Qg7k`XN)P3oxGW-'
    '=8?xYZK39iIx@qH*Jfqbat+Q4K9M%|cDH6VaG~nw2n93DeY*ZiS80KQvB1@TssZ8X~x46ESsYbkE=(93hsN;X6}=xbg0;M5;L7pG'
    'ejFvk+gJ%S-_u%GITW_<?rDX${6vs!u0UrLqzY{ieipl53?DmRr;NLtWfwoC?IrvUU<OE8P9M`QD?|f81-'
    'FIlcP)?%J)tuYP%oBoM&a99}doonJruuzB-uE6X1=E?x$wxFTF1gM~^qyVI@*!1L|y-'
    'w<Hq*;_b~z`6CCpQD!uZR6cL&GUD;`iFOokM21HlD(-R?DtA8W?j3-'
    '$4B$i<3odkJBJ7Nj}8{*r)M+AkI$Kj>BT~1_{hxGy?YNHO}t(Rk0-'
    '}VJ0peM!RpeyzH>0WYh*+_o+m=#uKHqFuMN*;4w=P$>7%ddgNJvF9!lkgW_B%QM#d7knR?`S{@~uB^znJ~SpC@c*N=w}A6N+Oc+J'
    '{<C~>H^oub)OI-VJ>)DG1Sz4rQ;c6ekspR4V(j#u_>-'
    '?d|Gp}I2?8+mPHXlyAto2k#0_GFX8M>4N(KQcXjY;1b_!hV_!w#%sOFYg;pl@6IlhRcgH#RV%pTgZ&;E<_LL*^yGPl#5q}MkDr)y'
    '_M0ygT`n%7aKOK#|IA_+gjbV&(bKG#NOGR^>TDEA6y(cT063TEPr7C!f0wi+i_@LD0XP~XgqlMpb;E9Wb8j$i%)M2?%Heaua%}3_'
    'RJ3JnZvs%nx*vc_TtXc{=%`{#p%@H{gM51^~KS#qvhS^t{HnYlnw3;A730F8QecOG?+(IF*2OoH=9jP&sf3O(9SePlTSs5wVBkx@'
    'v&lXM{S3me0?M_Kb9L!?_DU=#|owK#Y$$UY3+{g-'
    'LpTlchopIjwWezXk?){J9;Gl+89N1pg5fwA3e6cl(u#piOlV*Y2kf(UOyb#KUmmdg-T0%_HVa}!#j2*Q<ZY?^-'
    ';4ry0aKP7@bMyk5_kZ-Ad7H&mA`-!{a-'
    'ReX)Z_)B7s+(WTjPd2fB|v08NSKq7{Y`RLed*?l`IbJo%9vGkZew0mY`r@b?inmumLEl@N^Mi+M#DtRMyV0Ugfmo5)i=7&Qgm8IF'
    '>$gbD78;7=U-'
    '!Z@Y_5AUqHMrkOr*>6dOCR1hym&B`4jKE5xfzOPXy?|U;&67m7B3%3&L1d+_Rk%tr?*yW3#C{jSRGs#9!E^v+|hKVoUa@Y*3INnu'
    '&fQ+h0=kU<I$yk6wTpdnbP#G(D3x@ql1yxhh}$duMB4sgNJ5@D+l+4?bMh)J2a@xXUDY2fnB5F+3oSt!uHzHZ1uIBq0rc|V-'
    '!tsC_cIrUp!QwH)o6K9pQcHxjnUgyZ0X7b$nOua7_#CFb^bOi|#%?8Y&uxGBrDwws+<B?;YDanAwq<-'
    'oaXv+Osvdq~{iPg!hc6$Bt&x$+;uRvDrPl4_05-'
    'Vg+4`=6BcP`QfEQ_2WZ1`$+is&i%(p>&v+jwx^EFMRJD|yUm5+9rLfFW=)Tb57oBU_AG8Ujq*_H(C+a=(Turk=lD!Lu@v08Z@=+c'
    'Jap`Ea1<ufc+F;=()JzEOl|M6sBRsxhRnfwWN##2I=ZJYSJle1>80^<I$z&Ey(=;J`eHaWUYQ;`xO5~rSDi1E>lK}P=5%F)k@4~T'
    'QgH9!A;k9`3)_3_>~Skm*}9O(&(G(p$ID~Uh171;iNQn3?MwU2y?ZLVONH`lxjov_k*rS9EF9aBf9+VfFc>*rKbktQJ#jQMvUOJ$'
    'k*?iyL;J^q)8%5WR9mPQ!<l?2zZg%9N5;d|-O;6`vE-53s6o-'
    '_bBVBZC>qg=JCZy1E~c{S(DD8I28+9P=?ll^x5slCV=igyhYlVa9!^#cA57JTgNG~mpfx{K%^s~ErDzJJ!M%gW;>V)q(AL!6+0<g'
    '{$nM4cJBOyXAJ?t45gy*TeIa<bY95){U7N02yK|wqX%4@>cW~EI_Ta7qF^cA({(5P<K7D9xX}7WOSbBFPSDe+3EzCutg_)yhY|7i'
    'Cm677u>xI$5e5_#F#@=Lb$EcmF)Q^~h8K+Z~*DJwfD0XCSVOJ$`cwx*=SB@RtSx?rDUHQ@2pqAaWeP{Hw;BdZ>Iu<@=?}#4LO11L'
    'gp?wS0gT+HTEsCa^9SjcUw-3Ia%+Agq4eqSXSMvv|g~Q`R;d&?=I=-{C^XUHRp}FIOg&8Am8nflm%t1Sq-1pjCDP`_nq-aV*snY)'
    'F-b3kQnezCN(CC3$u(n&9K2|I39?XpFJT!c;o?95+wIg|GELwg20J{C>4;E|l)1!%6E>|y=D4NmC+{od=e55e6SU7GT3>$-'
    '~ba8vBx__*;b17!+8lT(y`qGg@!`pY3g67feQ7xF<*5yV?cFsXnXvF^?$MFBhG5j};WB9KM6X@&*2vx#lxL9@7K7J96)aTt&l9t?'
    '$`J}D-BMUIPdh68sm2ZE0c8x|7>%~F(dLe3ce}6xV+LvNc`!p7{&*(I2pCcHT8c6!f#}cGcY!HghwO8E-'
    '+@QcL(48V$9VzREt4p;CR|nzq02NFyh`vE?NM308Me87kRtl2nQB)-'
    'xvM^#`;>AVP{*Jx|q{67oD*+8xgUb_zHU`4_><+2}KuH;i8w~hxa$7%Tq_aHo_;LiPOqqkq2I6S7aqA*cgox%6KepChmLTp$%FR2'
    '=307T?Wh^Jg$ok<A(XMOMRm)O;?F|@or6|8cykb-'
    ')Oykxo%OpsdC~b+dOp=sgjRC!v>j_Ow7K8)<84%xMQf2i961_NNK1ZrB0&rk;<^`+l2N)!rF<AT$<H7|ACpEEBTUw!-'
    'WCLqs7{R^GLD=oQrulmTo7$_5wusK89Q;Wr+FwB@Ly>+dpv!fp=8XtNG6l2$V}Bpq+undXV!Z)xbyDac7DSHJvXyq&OOJ`#lyi`S'
    'RHm*kiW{+S`{<#r4psM?(9(Av5JA+Aa`F%$Y*unE4+)67a9l=pKm<qs1I{L-w=I;pEOeqX5abVya+v7q0=h=tVecOt*wBre_-'
    '`HJPz#x{a5VDo6XQ@2U!gshvvR~7z}>_fj+?qEI}%UaR3GPDEMZFt?1?LR!{g+1!Wl^l174csk$C2!8a!$(`W;vh`lu7~MV2j5eN'
    'Mp-'
    'p$SxiIpNgpIH+6mB~R$jH@Xl_w=%hL2tmpZbQc$DHPY2GwRXTw5#HvQr5ZhMX{u?_7LN_bOQm2ko3ErGO?`<tJb+&rX*|TA+Y1%G'
    'N?nD?2$3%LxNY~NZd^Q4s^?bd^qsxn8a9wHr)VO$LyY;$aeEGP$6FLhAvpIk+z+Cl=O(tLZ59QgI|_aPgM@Bzs8-'
    '$)4$E;tvAnlZW_y;k#)W%DjB(<r&aM?Qt|b^qg=tVaHG9uF`w{`NsG!Gf>Hrv*6G8o={yFY*5P2?Qo<x+4wX&s+o6|nGVYq3ei4f'
    '*f74@#GmlUAZEcgRGRq*>(O?8k^+k!su_e-SeCy3174V3pPtHmz1>;f&rLh6>Y&RG*8XH6u8AKlsR3m73v-'
    'c`hlBOds|gXrH@!0QgF+c1Hm%U@;M-'
    'r5|n4ST(5mcv8PH)a+nTLSz$S_UeQOO^c`=eNA6b7X^F)SZ+1PRM<sn4d=d0eZhLYt<o_*x_RKRd$4J6UaYz?nq{Q!ZF}+b@q)#y'
    '2aPTsX!Y;4Ydfh!uDF&@4w{~;vC>4)A{oc8)wfqE`AUB%CCREdgFuDYwr*zD3XGlWTYpV$N4z5xNa&86B~prqXaWK_w-_A<P%In%'
    'AaKHHD|DcE&j2yv;)ICNfYM~**2>HMx-t;LY61E6G#T9<x+nMkt4Lb|AYB&bdf|r@CoJ-'
    'n~92tX5fTpcTs~V0tRu)QGXWUGKMZtDQeA1{a8BNZXQDC;R4$-u&!Y}K3SDw0JvbsLT<*eHWyc-Ie)3t_fo1ag#J&rgWK(1RvC9T'
    'wu{$-'
    '_G+<C=L!?jsfALO;>6#iqD%tXjRXEe6>z5zTjaEY)W$nZ&`1enVN`NtX>{{zp_k5M&MqTz+sn;r8!j~<@xG+>kPW)W*W2B_Ins&l'
    'ZE*?xZ;J5x&8@W;pKqB;Sr9o>VXhV>0YjmbzfB1LMRvT5xd>D?P-'
    '^$oIA1Gs2<PjAcP`K*>i}dEnA&?_93qVKPFq&4FO@CM_v8O0A(A64PmCc(Nbm8X5$=zI&l%0Y@aMp8JC(7H^|&AhM-LnsJutOzCw'
    '5c|nOZzNqK(Ckv3NK%GBP|I8;%(<b7aJfj*JcsjcD;9Jr<8f!$u?)85xZX>7&E3=ukLjgrhM-'
    '508v>`Pg{JwYV0Gg!OQ2bV%0+L$Sfpu~BnyFgzL>9UKYAM?#}xLm>?z3q{QM=;&BH6pHD(J~U#C4C*@gusNf$k9wwc%|mx^_6kUe'
    '(Ipf)I68b_^bnLXB2lm?()vu>vir<rINq1g!sur-oz#+c%+SJy3oDq6uoUUeaP8J{)@#R+Wpu2~|5zS+`MrR0@b^GDETA01DD~KA'
    'd~7g28Xt*|g+~q390{Xe=Fsq1BpiwlM#qeJG=@HD;lZKUSX>_&85$lMF*S1}ZiYtVhJbQUN3D$NA!B3=tqg5A5(?`>VPj}$%nZei'
    '_(<5)bP?rtSazYBp%0sbqx!Hmrp03#T7zTpc*ry(kwGIq9FLo^u~8$0(2VJkNN8wOi=y_L;aJ=-'
    '%;6~dM?vmFwV`1nYD5P0F>@>ujmC$=@u897(NQBZ6p8C-'
    '%11(j@mMrEJRH#n&8Qg)=_6x?J{s0FBR&=y4E1m=HKxXokfuhBSV)UR#z4Jf#x-+DABw}X7S&BtABn>A$Y5+Rgl-xtDjcc}#v@~>'
    'H^UezVrWKea1fqHjo8TOs5t`9Lm{*oM$J)2YEN5Inm2eAD%O(b%h~Q4Xg9b>n}L_M1q|Km*;fN6y&O)1S;M(B4alXLlYQ+l+fD9s'
    'HI)+{(;PY)FP0@Rg{45CVzG)vtM2*8jzmz!_H2<7A>k6>zZo%skqJlmn~4A|)VFmT&PoU^dN~kNX0c>hRKdliTb$LN);Xm}o1~;t'
    'j@k)-'
    '^~ox=sPNz<DjLpz6E{!cya`zhOfJ9~l$do(fNy6+&XNj3^u>u;&>uy>gOWVQ;SsM9@*BcXXkjVog@!<DtXvHj;C|_bSbWi8Y!IM;'
    'Tm$UU9;foiq~s6kj*bq)gG#ZM!hp!#jPOIii~SMjlkN>n_Xc1QR{cgvm@|Ae!~_hHf?+eP#bJ@pf*vkHRyz7J7>mY7VuPX@yrkjF'
    'D(Yl6{x52XrUOH2gNOs(pgYv8w1XUlk&6a;49Mt+5j64znl#9JX)c$c72OtsPN092P=5+^E(q;bG@5826)-'
    'wUn)}y48vQ#BFf$lN0~i@Zt@frBqniH|NMOPNPf7fgz)u@!3Tn%r0%?-'
    'l`hVFlV$(fsT9v|cj%FS%r05Bc9r_vX!I~gwp3)Z;UvKdmNt4`j(-'
    'ao{)Z!$68JSOLn>cmxo_6fB$EVo`lNQ}LDi0bzcUz!n6Wul9M=g+V*a&Fj)?qI!WeVNZUS842@1GvJ!{qd=HPPYLrBgUsYt?%$=~'
    'JnE1>JeO3kaM`2aJD$lNkt=Jp8{SX{r(bVywMH01UdWjyUar6>wx^jyEHo;BZT;qtgI_&lcz_@)EywUoSz8OX%H_^9rt?CVEp7OM'
    '=9z+o11jIQlcszr75oP+9!Y<3QzVI9xLL{3CLxqrWBYW1W5M2Ji1&jYVFD#&X4=jXLfP-'
    '%fU>=iux|W0zY}O$s`prf~FIGB0S)q|=<zsNMW@lj1mMBYgxd3>BTJCQUsfigB(0MR3qN14!n8`=(7YFtH4f{_YB}FEw|pQY1MHy'
    'yZp^b#umlA(0T3<P7j#&!kGI6S#~S7d2fiGw!QdS}5aA6`jD8yPT?3eB|<_$XY3)cSY3vS-'
    'M`TRe8ZciEaeXRt#Gjv(l1*kPL{lLX-pc)CU9DhZ@_n!DTdG$#$2LRu;mJ%PWYy$7&O7&_aIxMO+4ZT1o8*h@*F)VWOQ)juTX6uu'
    'oqCktR~QXF?yC6oYXQK+d046_c4;p4=qUh{rrSs1Y>TT2}{X+-*iaJEOG4(>Q6Lsba`xau9b(-eUv>*-'
    'n{Um6|;*^@`gK7KHSQAX<Vwg#lkCe_m4TQ??plWg-BnNG~Blp7%Z&RSSv8&G4SWV$K2HU<OC}CDB|s9T$9@7|<t~q!Q0c$n28LWw'
    'w!m`oJV_S_bd1{8`guEp=beBBs*ABoS>OXe6mU0^GV5=^+7b@w<pQK;HGVpnHtKV%;{HFf6jgFEsZ>xAW#@_hX+6`0~qKe31_R*X'
    'KE#98}_`Axs8ZTHIBNRoPYnlX~yW5~HXovOBv)b(WZQkzDy8(bfQOTU)Wc*0p>}Iz#XASk<EO4Iz%1K)>QgaYS3&imhn<Tq@mNnt'
    '>=DQ?+_8GYcJ1q#sV^E4eZjb8FHC7F(aZLSYBwjJo_4-l++a%@KSGev6ASK<jjDc-'
    '>qWI7T~|&ni0QB+^4PE|VludK``c?+Uv0tm3pSlQVvoy1+DZfL$tC(>BYgjQ5^LokHIClH|oyGYq@itzEPaQ!NR*05a|(Ho9)H(A'
    '+`Nq=Im0IY>mBxSdNZH$y|vv;ZZ8<igZwLXRT0T5+e&&>dcREBme~zi)9};7fB-<**j%BJ8H4Ek<}?Q$R9omeJpOH{g-'
    '3yPjYONj<>wNzbEO!yG<Y=X=ouy(dt_y|`8U`ZEHm1?=B<ipZa8wHY3TAN)(9h*`t`0mVsDgKCmG$><1=22Jj$xR_95ib63{#mO)'
    'zBSTDt`MuyCL+-'
    'cV|1?53{J73SmXTL4wKg#pVwQQ<Ilo(>DPW<1TZzs*8V$*vc_#xRE&``wA3EG<DTB4U4^B7M#VswjiDy*V<>2?(BW?CaQty$;QmX'
    '}?)P=R}Y7ze{*EW}h6s{hm4Twca8m;-'
    'lvOQgN8AG};SZl;(FD83%(oS#CX7KknU=_k#{5P3{w#={9ku9h=);R4(_kWi;=G44OUoNCE$+&Ih44Y_%X2lm~hY6^+LaLOI_u{N'
    'XNDaDqdeFhyO&JWvb+@B0ieubmQE*Z-'
    'Q#>ko{99x_K4<^wnp&1gASx9r<<Xn=Vq57h&akEn6#X4TOIl4H56KI#IaEaZ$zvnKuyZ4A<5)i-+Z|`hB-'
    '0x=l$lqDy*1DkL}L|1{i*;V3*w#gDx6n%O5Dc2(b5uKwmWdN-=4(EDuZo^)mAAf;$gWT{32pW_B7O%hUa{}22-'
    '+4k(aQO3`4AT78o&4RB1v4unu?{+JXsE`=m_ADCuNLjj-'
    '(&sf$L(f)ApVl1rs=Rtcdr`6Qdtsw_RxES~6hEmQk(LTZw*2!L57uWX})r~QD@h+wppYBIKsA@(bS)8t@${FzE#2vq*RGJ4}bX{0'
    'Gyzx+R*d&Wt>r9Nz3jdw>UAz9DKIYg~kQhTz&QkD5aNi-jOgKmZa(gs9zoK%VEoqIfrnGz+Hzn6x)#Q7w+FTtpl^N2I*?&<}~Ho)'
    'I~NK>UVu?4;6yQVf<Qyq8IZJ}(Bj{v>JnRMw1NPeKb%YDKnQ}m~Z1d;V4#8(14AL$hMi0eOr?U8W2pL}jQQ?8_NEg>0E7Lj}IBNQ'
    'hm0K9<TDZ83U(q?1|<!T=pj6QUCDOyQ1pd3ctSh0hHtIgq6uCjo5CDqCGPn=%z(jl`6>kmJ`(B~_~BpwvBin>m!OelZn6R)%V%%z'
    'Fz_O%)AQKyL$NErR7PD93ZkA8HcN4ox3@L3|#9R-M#vC<8}Vb*X&O1WIwF?6P-HXLRUiyL^9V9D#8!TsoS29mS>$2Jv-'
    '?L1VZPz4xc`^Jh?+9a!jE^f#!8P^H6wvOGR!aSK{t7Hx$2w*`P5VCLb4I^@rgrMva3|}`DhjO8WvkoT_RrR&)_0Ag_$b}M~m^Ym8'
    'lbCqo;FVn`H`YJev&lDz$Ie2Dt}hNTaFe8an?xNGG2><mcsCUzbD=cBkWK#UB4qLw$UgMB)z#qljI7ys@L*;62K7O>_(}8UQ>$m+'
    'ZQlL)w`bQ@Z=70va;tIi{{MOF6oh5`@p|*>y|r6!qo0lCw;LB;;7@NOz~)E4Hb4Dk^}_w;`yW!T2kg#(zM?7!EP!0Rzw+dxwMX}U'
    'd-fi0nH(gx#?2e&8}EM=B(W!hB<5w1M1}nA+1bW>XHd%;%ipcN`+ei?wUx(b8~0DG{rz;~{VyB$&iwZ59IB~#_3rvx*GPjJS8t<U'
    'ft~V|J1fiQSDu`KZhVDm`2jU<<>}v7FP&L`>k`5V;m<Gz^oex7aq;`c_0LHk;Qhy^5r*bRzcikI3|;a@6v!-'
    'OvXv?FVvEA>iF{|?Pco-XzG8k`<h98M#Bs~qHu-'
    '>gZhtWrDTF?tm!3KyK}rfSE?6Ctu}ebrPCcGdZL0K?7i*{8S}0e!PASkp0Sc+GrDtoFEl*E@Ewt;ZlqI{ZB-'
    '+mT(#)R&<LJ_r4WJi+y$1uw5X(EIg{PvOBre%(<`U8@RX(d!xr#08anHEqE%-'
    'Nj@+s2e80Ifz3ncZ}^GoYLo}w1`A_ip<7sK>4`Ai_l{**AVBIKh71L7Yz404=P4i78H7x7>#&G6W`gj(E~&?2I*f`eg6Xb(w4C1G'
    'Gi$VU%`+#HXgapuPAt;-SyrwIP&!B8)Wqxx?1)6)_LR)l=?j)N_<!O4%uj{_@$KXMo**_z|xMp9V-'
    'd0$H8YfQoY$H3~{Pn$n|45RtprNH3m!N9@5>h&ut%NN$)I)fe{Jmjetjnn7B0pzROj;+9gqd*39B=i-'
    '!L+as(uR;{S3OIjC0nE5HX7q>iuY_va5a!A7%UFoov~t(Lz+chEUJxKvAN5urO~uDQZ4=+1Ml8@qh{rv~6RL&cTX>V@1y>UbCQ-t'
    'DV9GV-H5Jy*)Sg{)?b)L}o(2-kf8|lbh))!-LofP*ibo6&7#_-P9)8{xePAS5#su&*MpM-'
    '@k=VAomn12%a}`i1m+fu<=5yTVsuNY5v6&Y`K_M_WsiNgam)^mly~ldlIvn3~1it`QonM)(@PXmI;Ic8H^@2%|*&B$FtU#cO0t0h'
    'RM=$hfZy;<=iYwf%70{W4(>l9O<Jh1bThK$o9%jVeD)o@le{LGl7k(<s%qo9zB7-'
    'yFh*w!i<|J9}F{lY{NG8B!1}w?Bo+Et0Ac6*@3P%hPTA!Tkm0lU%SD{HRw3=fDKS7#qP7-'
    '7GGW?M&(a~TCO1njIxNDe2W=<WBvxY?%H@CYjX?HuzR=@{p6EOE>2%YFdgsLP2vpF#0mKJ#twu|Lj-n$EowbXTmK)X&dN-'
    '2tsu@Fat{T_(-LvLUa<Q7<lwQbBo-Jq?+;r}LxheQ%>AQP<X$w(%Jk#tkWJFndEd0>cFoa-'
    '(M0rWgL#O`|Vd2cDDiQ?o$auUX6aRMQy?MqIg_ip8-N}?NWSD{-'
    'Zn^DajLTA_F+f$X=ox1C6ONY&B(<#2y+n@y#^cUaWnM}H@Y_U|g2K!lBBRCQaL#mi2p)`&b2Ya#DBlNqt`7VKM8VBB*!zthRL}!_'
    'rZ>L(Ix8(j5{rf}uplV)-'
    'Hjm$m*nC<udt3rVUSm^g&GTA^*M{dc_|_;q6CgC7PnB_Xji$OrO<AL6sH)U`dub@^jH|0O)m3V$Dh=N%HFY-'
    ')Wu0+#m1ZX)AY06?u51Ht0@REDC^RYV<N+EL3SHR?idczJ7cl}F6$)KB5XOdvo;E|9bi3)nsP}9UBK{E4?+z}d*dZ~c5YSkj{AeL'
    '*w*sy0`7<S9=m9o8`oq!xEq+C585XTioNMW$vORHiK0l}jICiHl`h#l|X(xWar9-'
    'fg7~~Nf6ZukIFWu_#p2o>Uk_K$T7NM%c_>Y0{BY~CWC*T~nviyBu@Zj+HIOt-'
    '~bq3;xMgxtn{?Ryn+F=aUj3b%&Dz=`*nJ=}7!lKr1WfZWc#>tY2eMu3ir#QGcCHT))IyMssY!cLd=&y^aXhSP9qOYJgktePL%P=L'
    'jKRf4GmJuI3fCnCnS(f3rwuC9xB52t|jgrimHbTJ{0aqlJrAEU5B8wuKI$P{h=lvml5!=hDW|RI+bk~Zwf@x!04v(Gmj0x=k!p)W'
    'eLL^T=m^k-wi7`<r4dl!4^%cB2z={c%Lazp}V%xhA20VjHFb@FGq-'
    '0Vp?ikQ%NM>}@sDK7P#PJOWc<VP_h$z~@VF0rClqPY+rcHoXTDLg{bIi=m-'
    '_C7Awryh9lU4!Jmv_&U=TX~1kwg1A@Ai_<+;t*RwTdT7TR|_1)jo)W|HFyW%iGYu6DR)AHQ7D!SNOBF2mks58U%z{jD|*x8l8+=j'
    '`|DCo@s=!E~%9)rc5rK?=EF4)1VKUwsC4VkICZ<i6hGic(5`Az#RJ(C<BWM{Ux?=oamTpGd!aVWtjmSF++9YbyWK?IK(m|@ta;M1'
    ';H*2>LhJ~LD(j&w*t1penZk`FbQqD=q{Z88K+>x^T%tVYw%`kZ9dy|(iazRf$8Z#wHL;LwUmpcYpReM&afbP=$h=9_bE%K#;|Fv`'
    'lB_*Vk>8+b5q2k!WYwgtx%)Ifqc=(d}_Sex)e#zS<*~%_SX}sH?-'
    'c^$^X#>=HjUye^1m*+J7MS5QQ$*;L?TJ5|J}p|G_Pzw4JGEa?}0UOxe!aizNt)2a&+4S`ZAHf_4oy!ZaUaOMw~=1#TGKh(}m=9bs'
    '1Kbm-'
    '*IF6uu9*1!6B{pQyYj_VBi=W6rL)5g6s>sP*Qe)>z}(&fh8&sLvbrf)8M+qn4m)eH9<7eA4$<oQM4aaRi!L<d?&;`H4*0Y$o4Zil'
    'vs@2QHP%kS?lA&4&IJU!VGVF#N`vRiTWUeqcOI}mI<a+|w3!~kxV*Cs&Rc4F~_w|FN}ay6x4iD1(9J1$n`UO=Y>2qlsbii~ZzUcR'
    'rrY>cRdA$Mj>0PV)|WAChiO&G*}!8J&k0MdE!=<=~D6zu(opv7bD$8xSp`mq63=F_(Jexwd4+TPX=n;Djr{<UgNzH}se%?f#QK-'
    'F-@I5|0<w2dA7vY{dr@6fKP{o245hiF<IvR0y71lvD&dqb@e#m&XhK`xjbEKP9b0V_kU>UL4;ASbzN-'
    'N=y(V&nJ*v%uPI73Uz*aVB+Aa>nBlunS6hE;{=bg(#g}E!_q<qvSSO3eUbNe#!6nc&YSidD}~+Kb2VYOLywZB{F?IZ4QlLVpQy;q'
    'INS_du>ZP<Hp(@H~f);xxOtOa(4gZ;nErs2X#mD=uR9TWs_f8Y}P$1h0Zh17(ki$p0;5L<@Mrs<7{;x;s&bi-'
    'bITzpF@%}y8CC&G~td>$QLMua--q5qdxvjDO*V0eAwikmvKQHGdXzT;8tQB*L~vE69-'
    '@JdG&wLyvdyrKFRRPmz5Hi?(Y)xQLuda?b&;4kA7Nv@$PTW&aK@#1(6b;{?hp7;o7~2&Cf3U_Ux>}jAa3FjwvfISd2L8P4>~};N3'
    't2iCLGbew?P>YecgvldIJJ9H5~X1Df&Yz`jh)&IUTLp6SeVW_LaT>OGGI4YWvMKNHeS9U?4ZtL~L2A2qIDZ#;g{xFMK(Y@wl4o#2'
    'y;i~R^6&BjUSbE#fJoI_9#Y0+TF4C=9<gSx*2w;+e9c1d6+W#_dJkIGs|EtaN}dPvuU^HwgCM#mbBMC)cKrg#n9#BaZCET36fzSD'
    'T|x8JYH#>Sd#rI%{$n{32lILUA0#Xr{H`eN<Ty~a1Un!kM4xOf@N{w`hqXPX}nI@N5T`K4M}YuE007zZo;+b@t&`yZb*KmTR*yNi'
    'uSpF<xm{{44rcRakYb{lQmZOZLl|L~W_qnm5rzWBYHZf>mUs-'
    '@!6Cv4@XrcL5KK)3_&J6urix8?qQIDePx_v83gM+fG<@tKjfvRTMNGeu5Yj^P*YHbh?Pnl3uhQWups_l>WJ3s@q_lSFY}SIurRQ?'
    'BC&8D2d42yN#MN+Pf2+OL$>#uU<7PVl!e39S=2f{h#}f&IgY1YUH9i`f&Umj_ykU3(qqahW;lZX<v7#HeP?s3aJBG60PxBThIEv?'
    'j9FbZMKS(u}k4y(|vhLnmOy+;kAGBjFU{eVh$NSf19bj*_Jj=GC8nDOjb_7GC<*yz#@@^Sh0UpWvwU_rad~quY%~KQ_NyUjP2w>a'
    '}+o*Pk@*UgP4_vu5xcq(ysLnDRR2<O&|dV^XYQNRDPunMJg(51~70f9THv^de&ZIZ%t39oh4C$etKsKg(WED>;Kp??(j(qeZno>}'
    '0n7@r&m2X*Za+YvzfHfC}0<9xzCVgHf2s5}1$+WQ2@9%q2B{zOeqG(oh%`fv|XPpzyE@0h!>vEsKR^0Nn*3_WWJ|t|xj#BULmmoN'
    '0V<L5^qc!l8mfO?o&=0U!Ug{@Ft%NH{8h#2LiLXPQ4MdlUBn=q`Y&HvquTOPmha>Oa0*S^i8pm2q*z07Q2|R-'
    'T+|eEX>agsa6w6NwobG+;0-'
    'AN`Elg|?6gWx`yBxdGE@_t&4kgE)WXfazlY0mR@y6srt_7(57F%#HIuHNL*Bu0>qT0Ag?;oJWWP(BKy|9c^Hc9(}H=3l$N11Rw?n'
    'qUaF@G5Ed4w$058%^z>6whbyGjvHGBjfZceQYsK#S_XQU*0Oft0pjk|%h~XN7#xUdb^wIyiy7`S>7Hpk`A$`d83rRc9w5vC_)ZOg'
    'acfNrv0eS_%f^#WSC-%MF6xlDp8+JofvENYfJ9u7D5Fk~-'
    'a$OE%55Pk4sw)HCk&t(uxMDKvxIMHoWF+3sA|yA@{b7saTlO*{a19^_X5N@fH3X$%JM_hEPwik3JRSEz^Du8KQ$OI$}gKZotw+In'
    '>R13I)#czD=kiUC<allw75tI&~nBrr}@=~;QXan0lI-hbPFI64n(m6FbFpY?C?N$qxG9tRFz1lMuZ);1VB+mL?TXz){;j3_;&NjC'
    'FQ;ZLK_i5q8x~7v;ZW^Q*_N;%IB}aRqqoIIhW2qgOR1r|K51=4&tL$mhZ@;B@zsSuI9B*uD3jD4RKBDA+}(CdI!O&hd^8~8sh`dJ'
    'T~5Wf!fz%VaptWNjnBbp4?GZXBraiFzCj9`Z1#FE$V`C=juXS9H|R^U%T|JKVaApPeuSVT)@WZ9~!40C_oGmB<g~!-'
    'n!iU_^JYgTNYY`9`v-'
    '9b5B}yEg~NG02>uxNsTHl2E+0sBEt6j=ifEn`_EQPnYimUc8USi!*A7eOqx4(iV+Y*FB|7RQS!6WS*9Bf1NdV7+h1BVQkpve47-'
    '42SWvwl7cmUT6Q~&7rK@MZKnJ3-u9&n-*@=tJXjDqQn8hO(Kq4-PYQ8WCe-'
    '^~zq!y5BscS(+gjxV3%z>x|96*Faozj7|4}U;yQ|~W{4j>R+0Pzem1`&>2da9$F4dywO%&jJ!?CdhI{_9mR(opT-'
    's0^TU0E+I1qY_!toS8&ScZ=m_YSMhtgPH=~hx1c45*U!*g+|<A34PdGR7C6*V{ksWzV_mVau`Hn8>Y+C0r0dcEUr#1f~JSm@#QD$'
    'H$GRBqA<=1Ap)5$(Ao!&o1foM0rBG&b}pZfd@i4QSX>1WgMmCh-?;g{{~V!$9>A~*xcc-Wy1=Ry1qKX@fKeBaY*y7UV!)^f80Tta'
    'M9AYKiU9?Nk&sJ(Lx-'
    '`?_K>bHj8|yfLp;wNB_AvC3Oc*`L$B^!YO&lU34jLIOp>AOTf}3$>(@ej)#O<qbPJ?w1dj;efzYufu|aSL<d=ySj|+4D^fp>AEsn'
    '{!M4@!LWk4UM-ejnVNTGB(1q6hgSZLmw%gYKtej3o+5v9-'
    'Cz2%l1m<AK5%b;Nwl&sCh?FTE5FR4KJQ!C2Yw|g%dr_U<qFe>r;QFi`gkhPC~Si5*b0U|6h$`Cc~o?Th~tVP!(wg>=C4iJ+^1qe6'
    'gAp9~Z7vH#d#=kBs0TTg@m<!lAeXa5IiORJb01b`>HtF%w{OsKN+n4<-'
    'G{r;4q=yUv^QS7Nbku;5BF^r1H!dl!Xjn?Y(*;TvK0Ak&gx{tUMm}ng>%hv>r!5yF2sdH^Slk686i>Af0W8j+W=te-`V-'
    '&NOuphU!4LsaU8D?6T1|AKuK&3H*$wsjlWr>P3i<Y9pUaIV@pJ%Ux*#n$)|ki%AWoO8^k47#aB0BeiU463Ky_OU8`5z^0M;KoLzA'
    'yQ`D6f%hfp4Q;x%2<DNncl?&X!oU#Tgk#M9}NKcyh5vC>8URA*AR#%E_&zin|d(`DIPl-'
    '(yVpmNbf4M~p3Zr=}nSy_HxEk~5rfJW~S&7VGP-hZg3;o|K9Kq4H7Y7hW~<LhJWX#4t<&w`0bgge64|4;Y*1dkC}R>=nX#|Moc{e'
    ';P=l*nk(HGt*?Ri#|Y;u2sIBm#gILG$KiF93gCMsq@>6>op*voS%irNso02nV6!=_MJO&ia1$ln;xk=@Pxr>9v}GD8-'
    'bzc$?N@R454QF7>q$6%m;{1fpp!jPg_j7)`iIvkUR<Q>}R*=`I9-h6_l-FR8EK(%B6)>RgrRpNAi)D&tQ#jS{KV3-'
    '?xEe5u^inn<PM^acg&<khDj=9AZFT)a9VfEWjWCP@XrA8M#0Sf93b{_oBAlw!VU6#H)qAQ}gvk|xVDWU?do@lSsDbW=QS0VK|WsA'
    'k2KPFhAb8b4mcAnF}0kq!;EG*u^DX<T@rUN~`yEd`(`2c%py0L0&GfnyI*bFH-tKPp!MX469wknRHcbKL|~V5c0;<9>_rkSRRl`B'
    'tBQ+IaGgdaj~gkf;lz6t$Vsy+@0)!{^7JNT?#kokeO|oJz3?h_afvq%bzw&G^T+{mv^>y2zPKm_R_3D^I!^0sCdJv0lIWv-'
    '(^FifU*wnBjt{#HkdFTYND}yx0GB50QJ7@INMLv#FGr0w_p#%#dVJQAhaSIRB|yGcO+5021Xuo_xJ__DAImMMYV!!RhAkWkJD&NR'
    'mPT(Rdh@Hq(^EDkfTP8m1^~4<GyNa}Y$KLK0Av15#aLFpwa<Mo@&JT)FC_qSvr~#*l!*E|Bto#Xy2&(vh-W@tdcRB*zL-'
    'i4Or$&QM5FYDOHH|HI~wca%!ah;%?k=;fAzC_5uwZZ+q+{_CUGx(w;k4uHA~=zrV9fWm=H1<tVZeDph-'
    'C~(#zOmFh|5`t=_AdqD55z03cK)67vSq%)x4Zaz7#vZM7)!3VoKqBt)c7Cb|iK*4t0HUMz!WU`?apc03&scwc$;YBZ4~vWjmHIWF'
    'oLPCI+~lIPk4hJ5aTP}^5)pdCY~K0KXC@8thG{VECIeVI`$V-D3`xc5FwWmx^ch@TVw?d)cR^Gn9)s}1%fz{>-'
    '}&9mbxDv5Acg><(CUa%IXx0~bb!sz&Z$?iWJSU*8t2aWF!Y9a(J<&bp#Um6EiRJ?J$r#}s7=Bm;?WxkGfg1@fX%=1;;ZJVdtNY}r'
    'o|kylh6E^zL+dAF&O0p5EXNcLAY8R8Ovust=)g5yvK?h4giE)2&EmFCNhX%Mn#A0#`<S3{7DivrqV^gxC=-'
    '?R6~aWxxMKS>N8*Z44p)wnPMBHj~^-T7?NJwWa1nK;91P3Wa9;7lE@{V-'
    'u71y=$KXtvI!;zdi$~86;(cSHEOLvK$JIBO|;g~HO9C8?Mo=HJZL2I3ysM&F$kd=g!fkf^1E7#I%^IlQzb&xB=$YR#4VqG+5G$8)'
    '$B^#1EPyCUIiz>=z@fbNt1v46(omBp_X)PMyUwF0r8Txs3=0vL+nz2{#xU-'
    '+CDNQ+3tmyD4u{Q4Oc{NMMr05gs8;7T3LSF(n3Lp(=#H%((4ifR(1@)c)n7PG6~GJ^{c<Ahfh?bGAk|ypcp)X`o@^t{<<HB9Fy!m'
    'nc}r^{$m8uO7s%;0BVK{i3oS&^m60uEy;n2LJFKR6R0=eyM&H!wX9pZI2vpNG7#@-HKdCpQ$jZ$-'
    'CloJEgzSZ&>A~~*Z=mRpGe)16_iX1he7;x<QP!6*MgXk(4lwytdlf+HHk$;Fg<DtVBWd_43*+(p2m)4#45DZ-'
    '?342d}2J7;J=60ysvrrzo7$tzBt`WW35P@^E8@`+K?W5sUldx(ZU<sMj5W$6XpiHs+Un$aFQJ^+KoC|9`OrtTyCsFK?vpnfjkNYa'
    'ICIFLKX15c@?!ZliK!D3Ou*bvotab%6>{tL!Pl09f%|+3x$(}lz)JD_xRPiAy*&CX;~Rbp878<-'
    '7H)mp|Ec1u~_Q_g^DB%tzDNp&1D9mdN-IP!d*37^bxin(Nq-cupy<qW!@@;-'
    '7SP_#2W*;h>^KDVZ4zH{XKiyrigKSLY>FC%E)_v=W#LD3o43AKw=SCUfsm&5bY7yVG2D%JTJ6MyU_nh$O;OnZZRF=2{aUwq<QG4='
    '!~u=5ff;m;V>p1v@OX3#EjD+#0jmKi)O(M5q!Y|gu`e^5n`ZMsxGzjNGC8}k17AnyfJt5=JLJfuRpCUUjR|Y#rw(}A1#u1{Pyfz<'
    'C_O-55HY|@loUY=MHX?)T8nE1-e(PJh|Nb_+j(*SB;yWGVgZ8HU5HbpTNpsJdjM|-s6=QH=E~9HE!Hqeez=U+B+-'
    'HuC3j>*}QSK`SE)YR{pD}E6d+BZ+;axY9|inAx9K+;M}Rzr*{DI;nT+BU*JA_<A>&rCo9W$R-'
    'fK#ya(DXQWLcG{Ku<LuS&T;NDEe<d>7C|eUVUL_12Zf`JV!2$e;;BSjG?3Bnt8T>*iahnjgF%Zg7o@_rMKKl?eoOlc-'
    'i9o5_<)YhT?)H%cRb)0>=yLE18vTq;);zFzPeU2Umd+tucSFWig|^!JVXXdd7<6mwV)3P_lwD-TdXqNY;=>K;JDEhtL{z2Jri+;j'
    '^zKfbzp>#}<#_kx=q@CXNvc{?{Zgcm&G0grOv&PC1(81(?gxPngh1TSDr1|-4<TJZYw^{c0qfT)-'
    'ZNZ7;2AHX<2`5vtmH6WfK#2ZdcSFGH0Dr4p9m7EmoVJdCsrb{#V#gbwnIp6vqa1Z7_-~FcX?)|l&-'
    '&wnh1sChzT}5O7o}$TkBoT_4XdBpCpBb{^eX)2l+!u-'
    'IiFn*hCn7PfBQECTOeSZSY!^A&ebk@DMV^kP&6pX{`{D`B=rd#CL|+Vid7_E18Py`DrrAjq@)<<t=Fq<`b{D7nq=oH}o{H;z=oTI'
    '8Gqp&v&r0j*KEsY%v8bLfQ_&b3%9**6a?j!SeZZZ$xZPdn)`d$@T-kiNqQ*wQIQS5qUH|m<+Jzt2-'
    'haUDW&BpgT29R?Frv48$#S(o;SdHF+I?b&D&RBv5e)YHp3eu9GaCHcj~%~(7X|KyI_39rRTP9O)-'
    'HcVr?R6ebojSz6(z{(Q*x1#BrhFTVg@mSDfHB~Dz@tB@H?x%ql&^o07vzN+tyRHiW$3HcTu}H#g3|q1ZPsHqDcF(v&wcBZWk`<zT'
    'H;Rs&rhH0ss2c1FJ6sL5(fN0wf>Mc1N2tRiW|$I9|SZf@oGiHyigaB0hl#@9(0;Lk_<%J`_^*+?xc!n|#~)$vYgzr#7EV1>N3?)%'
    '97aO19i*xz+yfN9b?k@x#XTJA>*v)0x_vHN*r>&s%x^kW^w$C@~LpfLZs&Tm}F0zKGcB#%aW2J!-'
    'u7kH*)hJ88Jl7Jb4GeJ8CqebMJCMZ|U1rPe=w2A*1-jd{2&?t~I|C+&{-;-'
    '1f!XArlXtR$r6a_@ZO&ZQ2U9_<8uLW#bU*2mgRswOra+cIrn&BWWHPxztlp!GaIL(!)yvxqsFu3I@Go_h|A%$J=L1&9;af-'
    'o#*5h+gDH5z=zzxKY_Ou9nG&S?Z%SeMSOes{5hfzz~BxQmrcEz`G<vGVndr;gRjpEo|a@qgYrwet9*=38HNQkmYWvRWnwHA%G~z8'
    '2x{0JqT!Hv|UDW(ZToAz#0FW%bn09UwPbA+P5v=pPC7%Cpa!Z-3bV>Tt&skZ3&tovh<X+m)11uB1+I$6Db|&Qx-'
    'B8}+18x8)iB?A!HsFQ9I$-ueJNw696`?nYcssnVCSfRXN-'
    '&t%DQ{osqW4=y&oxwW!<fBne^>yHtwecrhH%j%O`Ywv!)`pz$Kk$(Rh=1im9u1>9n?{;0PEiMJ2&X#)?U1V}-BobC;-'
    's&sm@{5SDR&r$;d~)T<Ww6k>`h5LAe^|f%edED{jknNj-NM9ttt7V)_@DV{B|{Id`}A0p+NZBSzTY_i)%si4@W4L)1hp2Ppn%g;3'
    'KDXQpgT3={5g=21Y($`Tg3I5a6zDeR0~xvl3G6c8Qr_3T6E1*OT;b0NeQ@GA`%F?!3nj1()jEx5emvk6;TB+9yGY^-'
    'u+yvNRunlBYbz>d(gZpk8?!xj6j?lH1{&jjX+!mA(rEf7ym#b-1z+M^(!ArAp9<-'
    '4U4mIIzL{O6+3+MJav%;N&!E5(fsLS2_$T?6$mnde^F-'
    'A*0B{se!+_p5UDEmFNmwOxiqO%S4LU|LRV$Rift?p2u&k9y_6~Nzs0n&TuKY^gP7C8Kaqt5rBs-'
    '(1Qv??71p9MIGPid&RU!p&`H9Nt`jvaeWDgibjk40MXW2CFCbK<ZuC|N%8h<^kPm~5E6%^p5~-'
    't6l@yRT_YNrcRN3o^;;(fqKH4Hz$HxaPr!9e<;G+N)b13t#aGqlBH_k}xop+r0oJR61VllqZaX~c8^`1|mAf>2RiSq?b4vXXLE?h'
    'DG9y_m=;J`wscc~v5L5?g?A>vDWxf-Mcj_>c|xpe+j`eHl<5uwrBGMb(FZAV9kK);AvDMtE}6$*sn^!i2+bebV&4B#RY@+mi93c6'
    '16J5dqL*f*>{WFzJEait2Xq*Uta0ZlTDJA_9D{Zm_2pB@Tz7`ENf+jaY96X+qY<}2B9W++pJ)TRe9*se^eObSi7YT`tF3R)v-'
    '0%6lot&yYUDoM$g2wZ>3E~71Ap~^rFL{&jF4FRcq*y$|j;VOlKU4$6Yq$ICUM}*3T0iU3_g=AV_;~Wd^!vbI({l&o#@fTWp(t~L$'
    'qz)u~;kuzz))6gWcd32Dnd+~*Yw+;M_+Bb;=NmT3<>P34b8YSYw^!eOy#CgumF4eO@BF%T{rhvx56(K;9>kh~%7#<;{PyfR#@IN0'
    'yK(d4`qlG*wsGkkI*LKp!y(57f@{B=UjO=?)w_tB_#6YSfA<Ng6f{5AKVSXNC%-*=50xY@n-'
    '{LE{_q33N;f}#*tmGVdFLsFM7;a?+PzaNFYY$JIse<Uvu?0`#EWLo;<6!ByKU#NEFT{E;P&Ebp`)+J=4mau(?A9qkvM))4ybGesA'
    '?CW+o*C2pucs`MNBy1d@G?1kB>#A_7_9-my$E~yzNddP!&f&N!mv#DJopB$}@-'
    '}EW&!|w{t0?H149}$qg#7NxlMtIA@m;0S|2D>QOZrKwu=%gltq>jzIdYRLV^RCxAJ#&C=-'
    'Nc6fBeZn@5=7GXkw#B7?LpX3r#fca5oI!7BPB_ZZhJ+#d6fN|kG4PZONrFifR3nVe<L;r-'
    '(|A%)REyj=36Nl}g<D=RUd~kKUvjs^FdfFv}z-'
    'hNDcCjw6Rs7$ng;JJc#Dx@aY<9Z4AoC8y=7*(9TS(I^Kyn3Ab5D;lw7tAbDmk)Gyxr$_NUyL`d%1<GNFyLuL5GEO3tJ!bsPc_SMh'
    '#(?&}53GGM;;UPIPq%B#3N(;PZTzrvu0@AK5Gi);C{|cY{f-'
    'AP>?A&y#cvT(SqQQ*xEG_$%82q5jA~8(TFNn>Upy+R5@%)h=ez^={G##`be5=`y))qnFmu)51tdMBp{?;5#jr>L4<&*QNt+VqRJ7'
    '!#)2ouzuq$VrxMREvOB}`(G+eCy3>PWAmU)PyhxEEgI#hbX)WDGV|Ucv+mJ>Z=PePH#<yKTX44^g>zNl*$kn)P_8>&>RYrEy+9X%'
    'H2&F}W=kU1?0S9Ddu2%3Wh;{vx#hO^2dj|jcNzyKh%=Q$5XQYyOxi5X%&X2l0X5d=o}jo=3x`%$sce-ih%lmUMq3J&TsUhM{>f~{'
    'a4C|jsw>ph+37~}AMuD>cAUHwQ<kLjG^<w?eX<f+U^3DDGeoWm>}%1UMw2*I$pMYe7c)zC3Y9zI*}(!3jM-Ef^5l>{l&c+f0*tJd'
    '8+X5Me)adjObYRfW-'
    'L@doFJGAeflNZgsWGdHlCwBcAY$+a_HsS!|y;L^X?tQJff1Y>u%h3Op(^k{jG8RA=__w$z;GF>i1YBcyYkU^r4;iD&)5GIc&Cg^9'
    'kWWTCgy)kzz&-Xb0kqDQIn-?CEX0qG0Ke-uyF5$7OE?WQyAyZXzn~&Fr=TuD4@uSGmfdH01?m@})9P8%8;DhX>|NV$e(p#0O_q>S'
    '=+yHE*5HR=a+WL^%!(+qfYjJ|D38&Bo4#Vr#JuODQBA6oU1SN2t}wnV{~rn%Bm)^_Qzb#S!3tw)6(vOkBMIochXpFi?@t2KT(vAk'
    '>L!CTW+*hNqH-t~UFV93WHJ1{rTI+6dp>MF7A)S&=spCZ}lkrz_bk%Y-1LI(S3tjhH7<o1AJpT&Exw!`GrsjSLJ(31{FWc;Kj<M-'
    '*=xeE3tLm@mVc**23ciL&gML`tzx$(QYJx9M$$mdI~$qApykbB`xOC%jb*G*7`)`Mf~z%Qin}k4?<6J^LTGg(b9ryvEkzM0jAbL('
    '=F7omHgKN%GniU{?#5>cL0Ej3lj6xu4BPmzuD-L=8icS;G<#$e<@0HbFW)HV>Vi+QiN|Fg&s+(EQ-'
    'a>eHL+f4kjy?~Ef%YJU0d+PyQxFuAe(UGwLQYq#EW-mffQXx{v``Q#GfjtTF~pVq8aG*G>pCMcVrv&>x4Nj)(Ug3F@gdqh9C5xAG'
    '<v%fb{mdq&s<zyK|Ahb@fiEBxmorF7-2!nVKXZU^gVdKtcVYDXJuY3X4<)_a#?_F&E@D-S;-'
    '}#o9%CA1Zy!QNu#*O!6eFP|grm|%xnX)i56WSzZqfr5NU4KO`5}Nc5jR#AM)zvOHVatR<{Mf1V95Z>G`IMu%{zLC2i<<6kM0-'
    'Agg#jMlwz4%1EEb#}nOw@sX3^>KN+yk#lYJsF@z=jhzWf)!od?MZPQWwZl@9Q^+%qYby8RC)x+e2EpeOhdVL^2%k+8%>BBoL?$)o'
    'C?_$&O`+T+Eh5<&Vny|8hBh1g%o*`=gau(`}d{=!?2M;<{1>kB^##{oFwhz(#BbEg4*wM7~L{uF0(oy_JdsT1fVoP*IMxf=1ipcT'
    'YOg54)lTYJ!$kXqC%LWe#xG_fkT<}lJW>uX;3%wN?io+xd#lI2V_Q?Apg>^|{E|H~&%_Mk^}oyV1V8>)BKQifV&Q08@aGUW>qgW%'
    'k~;M8-cf5W#T5hMDr9WY5u1!8dy|IRlf?)dk;uSly2&hkD!_b0!ex_Sf3n^WgZ17a5(F2Nm8HM}Dh-sX6!aRTMeCc#6;VbQvTerv'
    '!8h5QO@lVsF4b|dTE2p!+>y{(*@@9@^9mfUg94x5+Rk(G@LdQT&z#<}f%0LF*2n}_>ARSTkD^XQg_!1_}8d2FoKQnBuH-ug`lSK-'
    'o3AG%zT``N3dQgK^8w@Kx@$zL<j3mXrWkCNNH>lKqsLkKYZeQp<O(g^9jhc=|J+D8J*wg3PUhpK|}2w>qanoa&xLZ5q74%bi|i>D'
    '^Cc8-'
    '*q6nF%*QF{YbD_gO#G=^&snY)rp@4%V8)a_*wKqClEB3M+7Lp=qZUr#F?D~9gj8|y$#w%K*u$_CzZ?a{r}j~+BH00+uv;#+^~t;Y'
    '4w3CGzub9MFFJ8=1MGx4>MrguWhTi@b35ny$3YuiJfy@IM1%3sy~?~D#^>72uDvk_hLN32SJSGkp%PKs_hn<tfQ#&OYpGS6Lac8T'
    '*$Ew{kVxJ!YKjns5<F#*hXrXQUlb@Vrx%3&^#d_YI*luk`-*%3?7qpOKRe%w-'
    '^NJUM(jL~xt(I<U!Ggm@o5_&}zd&z=WC6MdXxT}iB2%}5pKnb6NqeaIR>_E(YxIg8Xb8RbFz(ps~`CrfrQ!}ZTN`E4nrfqN!2+Q&'
    '(XNVM%rY$}fmOq?GU|dHa_2>vX2q?qb)je^dbmHLT%dhry0n>~AMP1q<6#WAcRBo1Ihhs<Lfz>Q96r`G+<Q!GN)NMk0+;2=%fIn+'
    'K{H0qQ*h;ss_^FaWOWFC@F>?*8&c%YbXIHTx*?>_)6I=*eI-'
    '|cP{i}B=Pdhj=pbm^2&JOt?B^Pge{Q6UKi9pN8opiWyAsR>=6+jQ|R^Cy&$gVHf>Ue#_03)iffNy-1SMTzp7+t-'
    'sP$p9SR(~Q@PvuG?qPY^nGly_gGllkOlDQ-'
    '*zF0~!JT3J0ys>Z3?@9sLF7;F`)V5(h9IVX$X;WG8WNK?T%idQqsTL;}?@;mksO5bLyO(goVGa#YuMWTCpF!X_C9Sw@g~Hy^j=-'
    '?=!+*@~9^vv#1H_2OLlSMuqBZU)OHsw_l8#@(SadO!J^VK1?A@q!N6-kN#=+;z{B*ut?JFc_!hKr5-'
    'j5?YkkezQU565dBq;u6Byht8bqAEdq=`%zT4R}9rc9B;d-'
    'y56)@5udto%*kkSLXm(~WX|&Zc<8@>4L(t*p$z$HxZ6)i^^e9kQu%2~Q@(;za+!L^Yc&IlU=W3b1C!vQ_%Zf#)bR8f9z-'
    ')jylh<iJXe+J4RT(&?L+o9rQk9NP;bgf_P6gYYn%y39@%u~xoo*Y2^!8EsCR|DT0w`H%a`F5v~sAIVOxo5F1+4cSWZ_*lO&``InB'
    '1zakVEYmji2Bv7gw{=mg6mUv{y0^i9dj83~a$zxB=ua%U+Xmf~v22Ch7h9PTP@A<4S)E`lnb+)lV<rL#VxZ^|ER!bVQ?8vQI4N3E'
    'TiLp&HYwJDo^BJiw)DVPUB0%ovd8sa;5xCuRq#}luaf%-M9M0=U8N{-'
    'z4RpX#f7hvq+_VGL%iV=yycA|IMR;r&SbbBK>t8}sECXu)#q?ET|5F8-'
    'peE?&47zmZVvnhfOPRg!I4PnnV@D;G+8MD<m*kVn(XTJ3~v=!@G)_WsZs&Qr$d#<(~s9Xjl>tgR^zC-'
    'f5EQ>Ws<Z%x}jWeKo;u496^cAs8hfEYW@3j0diCa=>bd>sq5D+(uh#Y-'
    '>odauhN;~_O{e)ZJZ0(5JRx3KwHF9b@k~xzdgG)JbdU#aCrNnJwXz`GdMhoUVta=o$r2ocAW%=Aw?UP-dVkIioDq}_4>hmQvf_QJ'
    '_3%Z;44ssi#qlJz;PbyrGgXM(a#;Di$<Se0_-'
    '9h%^rgM=)tL>!Qq{l#hS@2;s`B?S@L%#LH<tH$lv4w`CD3|f0J%Gz3U{Nb6io31QuJp^K0YMdyU7xkg7(;4~z~UqCF8Re-'
    'l*>S6=Kh3J>Y}Y?3{vxaXN!`fQi08sfyzFr&d*eR3;EA}EoVW2;x6uHC(l#<II{_WbIzw|WD_UwG}S+r5F+3-'
    '_U2?>=vSd>@U$vHerK_l_LiHOl+_TDh4@2Gui#AEsPJmcF1ox8v<OTS7zweTBb#Y5ZF*oSP+u;V)kp|MnENa%B<;X^K7yAoP_CwO'
    'Fa)=EGmUJpL^gu3Ne3r5WtKKgFJTAm^O|5J#AxfcRMgB=2NE#AQrlcXfbte(<2~OBr?!ktPeGYyzzFgNJor%CKoV@@Z-'
    '0)5?+0<fc<L9(epDj5~QFgA^*|3=W1dMV@#N`bGv>s8~4|TpZO8JP)SCH#`dIiyx}_3^>{IsK^@?D*8o6HJu^@1%G)k{M)nmVV>q'
    '~TqAoHHUWDl1J2tSXv2&(HwS?=rug4H0^z-9EiI9z!e3zpEh(BhU8DV~N&TuR3eV(nq%?lui<1|g@(Efz!C!sxPcLeQSuC3K7M-'
    'opviN}?)|#Sp5<;gfkSHHh&JPaCdFL6LB}&8a13xxPC2u{YOme0|78!lyhn~FgwvEM*nxc<FyYL&IdXgE4c*)g9UU=&y@4bCvU6X'
    'p|?HGwrfhih(;>j6);c4NFW#tI9rH_28$Qw_4tXv6?1AgFJ1iwA|8qL;>g=?UX{6;2kRK%;6u^9D2j}rAlZ)BKSW{Hwy^29-'
    'q7oJMy=|MIx3@iNf;?6k)pFIos$txKwVP|IPVy2HA5Pc)V0GXY|0Y#?hBL_p@C??UJL(dc{W^l&NWcfpk|IKe`?zLxQXW7QiN*g<'
    '?*x1>OmCw<kV9y*3dnJQ`l#(oG^2C9V7cxL*fy9lO!Vf&rBQI2oGle4-'
    'P0`0GX?4OY4;1P7f=E^u6hu{ydducW8QHwoKa{!<ixZO|krpHsw19W1!n;)wkF!_ldF731iP;XXzmms8%3Wb|lpagQ>w?X^yF7?d'
    '2VNbrU8Q8=$wwB%n}oN;;4C|YP$u|z7DT$d?3u>0XS_HG0!&zO#DuTk{G8kh(50a9{0c2|@je8|#bp|2PB$Mt0>^1|4_tm5iru)q'
    'vi!mN&95O`@O$8kP1t)3brv)2`wr|qGQMYcd~lZ|R(05R#*YikBIEuTbHmPe0!mM0=eQM4Qs;1Vj|YzKGjdK4xzw5?!Y*xPM3bk8'
    'F3BP&9BL$!8HZ-@<iOdobZHYDbkc+c=&UJjxsX+`<)kxtWJ=cGJts{Gc)g>ExpbafsT!A`uPom|)9IO*U3-'
    'TIcTJ7&QO*#ag8{Ut8W+B!L6KI!yV!U{f&)GKi9W3?pKX42fh4OvOW#3+pT|GpcsjpcZT$G39>bWm3ujh8x=)jIHJ{(13BDS?K4M'
    '{c*z`dIaMm>v#^|jp%?DqQ1le~WxKocbl~BC-'
    '<+H~9kD50~<kg=aK{5wc4o@lW)a7T5E9aU&|L5vi9Lu+H?sVguha~DRdi@AzM*8`i#!sY`m!GXX`)=*wO@x@_H+<N*dv^8u7oMJ>'
    'My>t&9C!VrubQ8Ky8gF2jSsF+ypXx_-WQGKzmbd;ZzF7tZ>}{zAsLDuJ#0MxuKDN_T!)PIvlq<|&Ne=I$LR@OdAKj%eBZc0M&-'
    'swYzkgHrBCah{e)%)zq|Bt^XpT%+|>`zl5heZJymF4P?5$L7g#Q;2fyM0d2tEeu_llu4lMvIpM8t#xPF~ZJsO7Q6C4-'
    '|jR{TkvwHP;<G};=M9?>H{tB({ft5{lWwnJVqG-kzLLf5j4NMmcOkGCIen9w0H2z)_2s!lF7FoEG$zik#KwN-kT;3wa9S~{Rfaru'
    '>w9}ayE2Y?2OfTFU=<e~_F+pQ^%`QRbum9|F_Hvh}3l7!p+TsI&MP3*0H@|!rNX3=!8&^I?KOz44)_^saDOy>(Xj|DpHb0&3D_F_'
    '7VA{%|`{y+LOCeXDeuzqwTq*0Heh;Sz4!1=liNpd5yx28e)6Br=zU@wp=OCE;@_9(neeIpqkFVl59f%<9+Pi)4K`h*=mkI+QLec~'
    '=pH-;!C+D$f70fcQ6+mewSjf+pf|+@1+79Y^NDGF-'
    '(O^v1f_e!3G(%b_6gH={h#rYVqmig)#Pz8ihCT%mL;4r(1or=973v$TFdPnrf`%Ch#?3IPFl?ai0(x9wEF6u+OvArIV>1=%njVZr'
    'OumO<T47u_&4?cNuh86l52LCfjhmVgGg}O4crz7-wMbBl@^fg$ScQ?05eu0uDlBZaMm-'
    'i&))>|FmXjFS^dv@g<(S4b6V{M#h0%>yi1tOy2u5^Og|U#P#dR&@Utw(X%TyTBINOLCDxkHP#Q5fWi1!6rB%zoV35BM#XjG4fVP}'
    'N37W+aAZGI9>C9R1<oh>F&(>7CM9Iera7E;!Ts*AQ-Hk!WqQ5817!N?n`rX{t}jEz%pSfMeQzG+iB{uM*-'
    'TU2LmeiFl~A&qHfG!$*I^|kQkhcu?FQ8&Yy(PArV0<}q7rE<33KU+%K+06fC?`_-'
    'TIIaWH@B9_B_GJKA0H*7`3Nf4oNKj%#Q4&eXRu~FTzf=Q50t0XcAOU*)Joeoy$FeQk*Rj`0EGLd1JN9m3M^3VdW7*M<i9pGp@)zz'
    'o)i2XM)7>*5d$@b=b8Tuc(_LNX)T#4cr>Y+e@OYZ;&ThA0#Jj!2qX+*P%c;8~bB@bYL|)ty7dPC$EqT#wT{H@>=t~zjjr#)sHdha'
    'm$Ylhc-'
    ')j#682yVA5T0DSv69u#jWDO$lMN(oZAARVi(C5QrbN<hnTs2n7mY^RZfdwPK2F^hR6R4)oumGf$Rjbb%RMztTMmN5mC{Vq(H7vvr'
    '{{<0f$cY4mS}PTKm`#3Oo!qgh$90Zj`4bk_Q@eKT7;-`h=hYZsfXzA1y2ssV?~%MgGrgkWy2^>o&qFOBan%SbRaoXV9V-'
    '3K0Lj<_rx%TEW)H2Ou^xot`|+WxZIAIIN4wq_148LesOc-q9IPn!9}O`45+=0aT$%;1g|b`T*7|{9z@fd4&E)Hw*_7zNQ5d;(I-'
    '$Fz}xeOU&4T60yEqN?+#}hbOzB$G^9XRXa)+J8&W;nu8?6?cn`=pNaiIBMyO|qWXRM~P-'
    '#5yQ0gK+S3~ji<aN5%Tr|#}>dToKy^NX|6f+Q5%OYuAsm7C1R;KELPzC`KhJ8Xq1SW~lqQ(((B_VALQ{XT+ued=8_oZo=t^(z0CR'
    'Ah-'
    'N{OZ_9VwU`&zKsG;fh^anoxCdlVp;?nn&ttYuX{O*~EWHX?4+Dp3X<~X(&uGkzrVL%1~sa5RynjtK21*vR`wbEB@}o;qauTL2qoK'
    'BEms$UEFLKG%gja;m67og-'
    '*m6aATa;O~8$zlyGlbz|e_+5V%4|jNs8{0xw?zS<AnjW2BQ4Omreb00Zz4(g6oE&vb>A$8`VN;o#swuOHeKU<Aswk&-'
    'YeCHEwMDm+rZ3KSOM)cH6Z0(A``D^atdA}G_qn?`6wp9&Q=h6<Pn2>v+rgsR|qT!32RPZY&M)X`N&B-'
    '5{mAutRV#lj7^UIR;zCvmYD3=K$xuo%uY3=U&-r38krKxA1rH2JK+xh1@{b0-7}mQPe#J}~c<!j!-hPi28rW`O_@#Q;QtGlQ(-'
    'X<Y>o2gt>fjgWLjBCbeL@RQIl$5f!<;J+ZJPO2wd|6CiraPA4ga+6LZ3=JX>k`k7K&f>a?Z*YON8tfC>00>{fDHfUG+iEa;ZdtHp'
    '@Wptb*?&uylAo69UYBPHC)5neEf_fWhAEGj3PqFw?jN{ULp_xWl$lk4P>jNSgZcxoRB=-'
    'kSGy(iHPQ;9VQ#t0PC)!aFX{%rDqYZByTAK1&a$jj8G^&53eL`8`uovA+pf(9jC-SgxM}^tTL0v!oMtK$OH07Y;7eOGt}=pQ4s~M'
    '0Nv%Wc!kk728bwJrgb6A5qh4T-'
    '{QjJP7rty<xwz5bUt)1U%d`McNnQ@HpchS&SG|JV(2T`Ci1`5)eXTq*e5$TYAy`%zvvzWK+$n#G&<g_TP0#5HiP+XcPfKxHpD`Hv'
    'hH)_<ce(KfTTp8Xo+id7F7lijV;2jK)^_*qJ{)czJbW6%0D*O~bcPvEF#cc|G&Ndi1Aah7Zo!p*Jgp@}EzK*nv|_AMODAAY{eIAE'
    'NoN3^H!**XZpc=)_)$sotd?sn^ppyKRGf0|xff?^5e7c7U`!3ZG43hsv(X7X3`C5Wo&{|V)4?j&OI<<P+Awl;I4yFYOHrCj^_0K@'
    'wzc&2>}?4?IDjS*JaW-AaX!|@trgw}-UfJcaYJU{o#Lx!f}|pEt@H}<mMF00l1;{CXcIRHu2A=7BTY!v(8L8FhPRi8N-'
    '{B^{(&w?9qK$}b5X<OuncT5Cv^AjaJMx+9M1_Ulu@+ej!iI$pZJnjQboPFS%uQ+aBc_*{7e;faUzP~cXs9o9<2DrrS!`tsRG|Wy?'
    '1w>2uP<P5>>I`);E;n5x9<$T!qr3)1%Y*^2p{TCoKj;I>Zg)IhMv7o3wJ0=1HSejtpv+(PHc<vG`>5U()M}Qeu(mB(bO^81be=CV'
    'yghgpJ^N%;fN>*91>IIXqQ8KFXWm$+i@6Vu65dGOd$(rA{@El+6gTdZLkP)rF|LI8u|?dqOp7oJsw}lofmeo};X2glC={9;<;Tn&'
    '3TQK^6j3sv4l4G3WkNiz-y)iz-9|v$~wS2ac_rG2u_za%V21fkcDNQtgOKS(h@-'
    't%5C{sNNPd5hH0`p`psHzTzFY0oP|7HElb11ogkMkt$`g)imldr#)p7kvk-'
    '`(;ju!rwR$)77or+OuVE`RhWL^ZZ+ay+HxM*MXd{86b^sGEo%a98#=?Ga>>a6<4^<gLcNw!j^Mv0NhtIVHVSS6Am{;tjpz`piZOy'
    'JkIxC6I@3~xjuKQGjbG-Aj#g=z2&Rha*tl|;PB5+npr__GeFBM<ChGyUD;YY;de+mdQ}U#)Hc5cM|FQ&#!bMY6w}K|xt*yu-'
    '?>fFnpz66nO{trPS7oSbPEhMuELjp|bAnnI!a1l!&IRgBC8Ei&`TT}mFF^7M7KCxH26#Tn?g{3B7!i^901|Gns<qOD#I1=A9i^#_'
    'Q(a(oQn!6`oSoFX=<4F%%}FztjMekzHk~li)aTjEmRp>)&kFoXh?w~eKX<uMn1!?Z;C_sOH}fL{Nz?U!$EF&iejEPf^EYl?ug^QB'
    '1rARYJEVJ81Q;JJ+};(<jTF+;QrDF@u&073M-ajDN+E*%^OUJAs^Curk&PfqEE@rclrd%qty-'
    'Z>Aj+qLXeuF6O|=wt5Y<yb)J2Fqg-E5~(umr^5z|)gf{rQ{6Kz=SNTguNoWRya9w}Hkx6xKRFez9yKd{Uxz2w#yk;S}-'
    'T$ct;!O}T_<*0r)l2k8T83Wsrb2<suP3fk{9kvMzmk#@>6ckUDFn7yt0)>|w2GNZ%oYx7j5bfnJv`S6qhRO05ms7JgT6jspK8<3;'
    '<W0KJC<w#tt`NCNqq*Wtvf7cVwkm-xXQj@U-AJ7!Pu;k!g5V})Zej1}wC&t(y1-tis1m?7Jm??npRVlnVml`UW?$P%P)g3fU-'
    '5Saz3_PN=y)(M#KyJD<f=~@v3tE}I5$+PgO&uaJ2z%NfNL}V4)Fd#(A%3IUz7uiNd-'
    '72BX;2L_rl@a<ir?PCZRA?A9>jM@jGj+Y)ySN*{oEP{BXsm=?fs{R(V=!QWMZ|Z*PAEkLj2j^m0z3U=z|+%`!f%sii7Zuo5b<_Lo'
    'NXw?Zu?sDP$i85{$cIpI@)jyu^%y&IC2D2F|ZnaN!Ma<n@)q{@rl4S{GzBs3>;!=`LW%CK8hRyBl}Nm-'
    '>O+{c5UrTVSO^6fg4o`OCa_z&#f+)BsYwC4%*G1z;4Kg1)#S}Pbzv$h89Vr|7iUOsN0s=k=$d`ko#bCYa|5DKDPbRz4k)+grr+%<'
    '9DsAgSpnbxf1xh%?SsFol0_8yEK7Jgp9q!KVQxP_@6Fqp&py|HONH?4IMbY7<~fY!Q!)<b-c#M4c(DNeG^CK-'
    'S!)&RIg_2RhKh$r%elKl#FPWu&dYwQlnNcQ~JtRgr(*qrb<FFp9&_HWcICOD{Ko};fQHA|q%`R!Gi2#4}De{e}Q#N_Uk;ci<3aT)'
    '9LM+^J22aO|ST8hplk*Tw{qiroaJ1y4Ok<>ZWSL)sM!j77~Ie{KuDj(a{f}z6PHq_Kc38`Kx?Ivk0JZ{)NG9Izj*I77}+Vq1Pu$o'
    ';;99FF*FdFy$RBKF!K%4oTX_KW@Vc}h%4cW|MD&v)~YCF@^yemqk%Za7T?%1xVXM|0|o~TJjpsq%~yi2Mr#{^}Ir?R!Vm9f<XhBH'
    'ZI8AH}?8JI>`8#+HxtOX4DoOYVIoEKJb=NOKclvm>;p4pt%Ih$pC)ST!uUZzu@>?q@-'
    '=e9GjT9sxy16#Cv<C_BO5|kO})>4EupequB8R*vhj;gJY)$EsnZf%uj5_Fx5nePIf2zy%uURR%%0k_d{^4ih)O?i@B9D|>3LB-dp'
    '?CiD`dZWk03(K#StFBmbG=@dCQg&p+-8t=ropk4tisy1776M{Dj$DgEF}XpvS}3yp!3SZ_9-'
    'Xf2`48tt72uc6tt?T$QJ_j)Swf0i>PD?3!qeUw=Om7k9%pSGRdHW)bUfVcZSO|yv3BC1VcxX3)wH%)Wo(o6$-'
    '`%W%%odXTU|1~2mJI|p;ws7I%J0S86Z>V0*oVbI(#<BRBD28WOjC*2{N;8&`fsJkK68ZW{pK!*hf5KC~n**%22`?6SVS(=mhAv#y'
    'KxgVv0a{29zsLv)Z!*_75K5>xrIbth92hf^u4aQo_XA=((YiB2<x6*z;J`3H%Av2mZjBpNfe2-0;0h_(DkL)xy8q+v`ER-'
    'kxKKaiJ-kSUr0XnV;T3yog2Ci#!%eYPIl*Pc;dG$m&3vma69TXcusrIIJ@=IbMcnK|IBc@5PK58xk7FfKWg}z>0Zu!fP^{I967dB'
    'j_m|TCJim7EJR<5X+?yVPGVUBcJFwAz0@s<ak*x2#l}d$oR2u1R$k@P{0IBO~R<9%Gyc1Cgb7610xwTPEN75MhGUD(m}+mh+(pM5'
    'K`vD90!D`xlOUYRFD=kftQM7m|8EQRL0Z>hFZpGU_C&J1>BouNu}_P825Jh1h1n9#n3%pt&&Knjmeo*mKu;l9&-'
    '}<9`5%JR2;I<avKoe^7c~sn=;K>BzYdx6f!Mr*qEHRh;zUr<ch|GhYCKlq7k=L282dBZm;4Mb7lq?o;KMNDL3oeFk~?^zO;tN)DI'
    ';wDx^SH9!4^l6Q*^gCplg|u#ztn0p=$@P|yYnY;-'
    '^Z9tE7!a87vDtq&z9=iJ{rY|Rn7j1z)iXsYe2)4>Vgot>5dPafG*mzqidADzw(@a*a^J+^3fZm85*j0Etb(>VgJP8cVE`}gJsxUg'
    '{Iy!<lY)8TyCtzs24ont%45m$$P#iOZcTMORQ!Je8gD8goQIu>j8HO(S6d`{TpsmVOLtc!w+*vPqIQ{MekuY!u$sQJ;RQWF<p>$x'
    '4CHdQ)WI{2arc6AkE5jJhB{L;8J#iDeSwxQ;y6=ZK$UCY0%^!jmI2fb>QEnh1)<J!q)vUIm~apOu88sToQZ-'
    ';hHnB@CvQbpZ_30CsoJLvDs36=3P_VQ(vXnzg<TM3UI9JYIsUZFmwe74>==)?Je)+mN)m3nakGSDrqTuq)JSi5qS0&h(Ostzx#7J'
    '&?Onwgpt^g2f@r+TZ$wvNMJdC3p`;|wOg;du=|R;X4jc_dn8d0&%7)|VZZ87xH{?aV5|_U81qo7^KAv-'
    'l&}jPtp@X{WkysW5Iz<~DAV?}E5oh%JlbmUDt#=Yfu3bIs>H?z)6wfdDO?qcX|xbw_*^CSJ~O;<Zi#0xVRo5;kh)#_-'
    'k7RRK29PxV@$Y>x*up2qh<;A?@T((tFM{J%(V(^j~ZEgEmq)L)o24OYOWr2}*-vEkVjR&X&N-'
    'CgSkq}^g;2V#SshXf7{Iwv${4?Z0lY))v5YrpzcX@>@%6B<)jP5}DRBhqeFP=4T#z_f%OF+hFJ5zyFu)Y|#{m$OpD!luJ&KHPmo+'
    'pU1l)uB6NF=0Qf%=Jn@+1y52%j&z2_?&>&rBfVGF(;t;7LPoQP!~u58h20H;&7wW1C%jU&(Ep!?w-'
    '(jqA}B^FNX%36B?8Ij~e8CctYB%O4gU3bW(;VbWUj0E$ld;Y@TDEl@lJ_CGDN+iW%=GSQd0>w5Ehf>WUOI(RDysyT?%E`Txn_qwq'
    'dmFcW69X9N!@?caTp_eEweN7KpsR+*;=B?4cTCGkvH&J<NuH7_HO^vOYr5lH1;1BW1`f-77#fn-k(l8-'
    '=2eDQSx(r|G4O%uqr9IMf}QX5XDCr_cR%j@?2{?S2yXD$8vbT7<Q>6U8=bkN+rrP@fG1dp34I*h@l?NTGn<P-'
    '{g#|rnx;j=lxuT!-Tk577Q__5OB0X&#LOEeoFWld+&bt80a|7cFw)TNt7uv<K-'
    'Y8?1v)KiyZ9ih|WxmDxn)Vafjd1!H$XBGVFl9N-vzw>DK;CL<jvO-x~jxt7fmkN$@-'
    '4b5~4u;GPhw38_t8nnzwaPh1)_I~;IJC7W4+4-Ly_g|Wi$l0;K~H91R$6<T<)*9o5ePodh0NreOyWeJB~BY@-'
    'k^k&JJ9{4=kMG8N^8eo0}2~*27;7;tN8(+K5{+Rk(+AZ@v##Q()ywK%{iJPY&JL8)n=jyo6iY$T@{3bjh1=^9C-'
    'o%F|C9!N>S3<f(^@F232h-rc6qP93>3=aG{OxgkZ9zNDg>Y%S<<TPlFr*?^$sVoMg(|K4$~hRL@o6kA<d@U8CMSF)4-'
    'rd3@qZ8a8uG4v%qfXiEp+)Xdjdd{ixEDI&71OvL7>fMZk7usQVpvEN4#4-by}N2hCd(~aS6xr7tdKj%YdxC`N6uPw`aC9Q-'
    '8ls3*K@flY8J$FXje*bh%N+`jk_^yQXXn}k$7)}nD!8Ovhqc~odF}`qTdq{y@|K2^nHQ?Y6>aim&x6*~1bO%6f=_LAO(eYXs9X)8'
    'xZ`Wysc<M9H&L2f==$x>bT-mD&E{oW(Ibkyy>drD#d`{TRekyAb8!<O*s?#w=*m8c9s4gqbVGqKScuv5zJ5$CKf}7+_8J#8t^aNA'
    'fJ#EXe+;Tz76J+2sR1P1tRR>?SD%oW7G7RnqciTPxO}P`HFQ3Q$=G3^`l4oR+ohIkUAZqiZ5|!m6$aF@yd(>`4l)$W5t|4b)guNC'
    'sFv%JIJUy3jiVU>1*$RN+3k9FTln&cE6%Z(_FJ)G9hUtHJw=K^~XNSa`lk-oacF$ufzG8GX3|cxMCbtmIn@!F;F_)Z$aLYxTSL%;'
    'N&8MR+RMI!4yM>yK^GwIxe!Kd>ot$Sj&!Z1c+qMfp1HEw`8nkAaxSNGqp%@3eb22vvHh;I@=-'
    '9F;=P30;Jjp5S9rf&RZU3~b$Rp86;)%SMGERGs+KYw&kK`S7=gyB!;>6~J)8y&?bx}wer(wS>I=Q6`O-'
    'qL%%t94hohR)ck2$sMql`h+8m}bB8Emz{D~J=FCr+i@;B35d6dpa86H0{ze7thG8iC+Zd#nOruuLl7b2i(w1g%ZWBnGo*O3OIyJZ'
    'ew<rU!`&_fGapvr@$m+EXH^_mhp8m)+aMo>YJkCpssb^3$y+PhV}sY3H;>{xzc)U+JeXl&3*^IBjgD+ub*|vLc`-#)-'
    '}er%6LucPzk|@gBBlrc{>eCfVMcCvzx<?a^r*r=)o8^0|5Z)NfH2Y^F(ZbSTWz&}r9i&Cf~8salx6{b7rW`%-'
    '!OX2amoX^Wmul7W9}&pm2WNp7VteRxWo4j=8d7fxXM*UOHDa{>kd=+p2~KWtGo72ejG7PD4jfKJC6^Ssv0*_1Mn3@)7$-1^t~C2-'
    'lC;8ty#EUzo^7subv)obtlT+RvI%+6BYQ1ug#0`DKUxj2r_|19PDDey<T{=v~fdrR|)|6M3zu37s|Ur)1R?O^}7tz?{+f=Un2cX`'
    '1LeXce66fgKMYL6=E3v(vVi<-KJ&%FU-_h5JT;Ha(rMI?hvM=9(LlV%V{hXgvv0W!yNTl(-'
    ')=7InrcnQwKV<32oXTw~|sa}53%5D#jJ!#KMr>}Nlg?wHzW5;{P{ouGaXm`@wu|^x&frTbtnJp7@7kGHbZ|hY0eB)K>I3~5G<rmn'
    'X0>LBy+Dd*Ux+6W%vIOY_50>3I*lRIyObW-!CTmQ|YCDXQmS7+6`ThHT&@P)M1WqbruVj0kz($odz`-'
    'CoXzMjz;8|)~(2|aek={;AZd@5t0H=Pxe>`Y6Pm?TXCmDN{ZK#{zV}I|&Z#U~8aaPk(0{G6y4#q$7d#B(EuC%#zdn13f`3f0-'
    'N5Jm!L5uaj&e|mt>Kvg7cqctqZnm;x`?jqY_PPz)$r}l$c$+B_xFY}y-'
    '`d+eRES8@!nboc{|Qoi5Agj`JFQJTz(~&R$5J#hF%fs&L;$=tXCg0)oSueFUjwo0HfQu!$Q(}0*xaldb+YH7&23}Jkn_r*^Ur**A'
    'KSJhzUcXb!Jd>r@VVREisF=7VcW+DUV6Ac&M-u`{kA9AxT6_rX`4VF_6~ck9V&-'
    'D$7UAnoh$p0y>h@mK;7Q%N!!xB3Di43I_NO%9{cV3OU3f^b72$sJ!H_f(q|?Mwa=T<%dv4n(l$EhRuL&1!&J4#IquAjWVO!u1n1R'
    'Q7?ZjpcFa`~Mauifdiy(sthyt3SHpw-E;Q&;kC-'
    'l@U5|I;hzHu!+NWM@E&S)vfXk4P&=9Lt*bK;f7Lb_7%DQnJ5H!He+8zQTxQ9Ko+>=7cND3-'
    'A<x+`2dV<nO`ogT<J*)<#MKc^NlJR)>s*!Hs5zBnSg$)80#9V|duqp-'
    '!HozBQG=ZVBfPtX^*@%oa0Z2+S?)%bEPY6W`2}BS^kyj6fO42+WXpoYP;E=2@7+~+m)C*%3FhLoNgBnW>{N%KDeyC7W011@<0w~1'
    'mN+0)Fg?=nNZj=?CmegZjC^V;nNM1W4GX;)uU>vhi-HmA!Q)*+wJrZ$ie94H4bP!r51t(z>7&<!`W-'
    'TQq)=~u#<1%K##sO7UdVwGFpq|?(og%4}rt{;eE^s&_o>s&f#kG!zmaz}BucA<jh?>Cn8Ue9$00O>J+EUKrh=?c%LJ6>p40#-'
    'Sk+N|uAm)i_g6a;m0Cp1yOZZ#~Y9$FpNJCF?ZahLvXaf(1#Yuxk5X~bR0|fJ-6#R^7>;v&a;|b4;gcksd%Ya7ptZk-'
    '@2pZ(72e~_zz|}+>7BEeK%|c~@Fc6FgZe{2-'
    '$Pk+*LoAme;Jv^H&Zbh~%y@y&062mP64pe(Ctfok_ACH#QQpcq4u=;A$GXNUtzs`QF#)A*JQ@+MJOh_}<;Om$<v9Q&W(Ol;5`f|~'
    'fmVX?2-pm`+i2no5yfz!77X#GC{t*VYHg=aLqBA`jEwetPqV-XPz)6G0bv%Th{lb8<T(HZBqkE1$LNTACh~0@hX9&VFEXHKWi238'
    '$=P@eE{0-'
    'wM2d2xlL!b17)B!09*YSWA5N4XaL@&kDWW`1JYj1YK~<W&dO#7^(&L_pLnXNKJtMdenmY(Jmpr0ggGW++z3ikvk}|eNNLDcto0x)'
    'ji}1ZR3>ch6mU;nLanIQL8B!}|DwxDeKnnpbj?@9;RxnTpK^O;ud)ALkpbY5OdN5)dBZ!fE1^>Xzfg%k+amG3ZR<jhG1&?tr0?TB'
    'HX#}Ls0VoC~9mI-;)|1e6D1u0G&0?#q;e^)95E%L95z)+#1C@=e?He8ko|0f+2@7c;Ob`W<D#oa=te)c#kU9q-'
    'ur+>UE#s61Q5=AIAW{(+iVz-Ey20~dY?=^36L+8zS|XHK=0}`E-#h?wimVrTR;Uo<ms!>zMQjRlvyqDhgYtoJ0i|G#LS?-'
    'G%uwWeBIHan7Quuykj_l8L(ch4oklPZMtaIfpBqBKlB$4&zR&z14y{i)t9P>C<`h6Yn<Ig4mi7bYNyStcS*EG+40w&4dEl;6a47u'
    '-h03M`M2;B}e;WW<e4`yTAt+O+6zEgXtISeGBL)Ji>fJ2C)HG%g$t;P~wi3|P!Y5wH45(BijUQOw_k8Yyj~CIPc9swnI~OQLVh(f'
    'zH&Mr2*-!@__rWP)CPI5C8$qdafdak;E{L^_Kw}5S8ZhBt(OFFK04=T>q-'
    'k0lkuy2S5(gVgARywA0qsEW=!VD;0gwV|!TWA<wg8Yg4<MK%;l;6J5-'
    'wVZ_;_rAh_Uf4@nnM{(qyWB&?MCl08(~+Enp}ylR(8#24EvV(M5z>V|}paK|Pym)9i0SgONM|@9_XUAxmNgoDRy)KoCnTXeA0f0$'
    'kY$NSp&u$Tey@6^EJ<&r(YnCo*6Z)huApU}vZJ-'
    'b7_iK6ij<z;z5x2_X<ih|ucLH_8{1GU<mRu4nNnY?nu`95r4<V>}NVlpY#fX+^-'
    'SkUquN3<f@H1Vd*B<5S;y)cBF|fdQBZFeU<}z#vEunBw(3$4N6IK!X$zcwDk;h2h|wSmJ{V7Md7-'
    'fd54!U_A{wT{i+!&jb*gW|Npn8G!-!b!n(Y?D5cA4qbBto_%bjCJ;0m3L2t*hNdKDM3(>2s1+;(ju7^Pr%x29(-'
    '@dQicly6V*{a5^@d_fWaPk57f({vjb#Y&7x!uG+1QiXfCg6p8$xD5<5<^QSTQYj6=IZ@A>G)EK@)gdQ&811CZNEn1P@5~I?z_v`w'
    'Wsz4JDvSs^uIjfF1}yI+bsLTmn=$F#y1aNs0yYh;0NV&IL+AkPqPzI3$vxu>~vS!MKb86$@M<8bPV^fr>(pbKo(L5m0qnGRnZZ1G'
    'fthTOK!pGUoy%Xyh3d$jBGIucQX%r`ihziNGqwqQUe{%W+bj1<VkP5zuxJ=tE2%NCHC$Jcz_XtCY~3Xzi2w@RCq9c6ir>`lbbi2Q'
    'DiMYzWc>JxiD*h?A7UF$S6hHWu{?k5e$R&8dbYzm-Uo>~a=Gv3un&_`(EK5PILh7=(j>!7Uh*tr?V=qKTkEJ|^%bNoZsknUH%PGY'
    'liYK!X7!7^6ug8`2E~R8eD^23q8hAmX(6vf#*q0~7-'
    '{fSNPf`Y|{YHiD4Znr29121vyD$6)^;Ch{TZ4<Wjg9^v34hm2ayBru5=*Q-'
    '6M%v5JcIr4D~Gnv;lG6v_tw=BXpGAro?24X^u*>(u4rEUbpW(0-aKSa;Y>r$BN5)e^PFNnbx@<Ry!7?ZX>6-'
    'laH@dEjn%JVhUbeYw0Y`8RF24!pl6NSKjp%)uqKJ-'
    '#*Ckg=Za{v+^zLZ;nFK2uK^iv^?eCqi&(h5AhhQttAp^bptvQFZ5fwhHLISMU!#{rlQaJ|5>!w`*uFcYFf-'
    '2{i}X8?y!aqoDV&c_TPa60f=AgJ{u<Cs`i9*b1SV79<~#9@OPn&RG-!Ei4MKxK1?|3O%lkc4^>1Zfmsqz?MEAwU-'
    '^%rr;nssDiK2H6djr(%z=P{o{rI|O_k!VnF_fixDXA)Qv{Yya@D0K^@i9CnWn_YV9h^@=2pEhIuRu<V>u24R>1x8DyX`~>*|n^?c'
    'NqgZo-'
    'L$MKeBR2%b=Nec#k|qRh0M9?>%!8<w#X^KlV9e}bI5_uK@mRvBA{7Ahfz4H6Oneh?kfnMJ#HKC2F*34#1^`8&fPlj1fsaRSQ{X`G'
    'C8LlF4fZf-'
    '1jNn(C<gAbv9uB_I?&A1V9LFKXyL0EII<xhIVE31Qo>;zOS>Y_zR!K<+biG#&oa2HthO<PF>%APvL@5w*ur>pSH)4}2ZR~$^C2vY'
    'A_YDX!9`erDVX1ou9@P6kFr7_P|RlvENKL$8{!rPpggd6XlgOkuwfGzF*_J#{RsSe2AVC<OhG&mLXc@9!5L7E)h~m{DPUxQt!dX<'
    '2=zU57{Oz}_kokhi;RkWVH79@)8MJDkaNHR#~_S_4r3dD%L6V$%zU9R7YTj}_;~ePK+Tk-9W|p>5Y=TtNFW#sx%O!QG75CmffR-'
    'W#FKEb!A+f(HYo!F83}0&5qYQrDFp!!f`$?JL`?e;XAN?yrsX@;Xx$AwE(jsC29{<VJUMB7bmFK0I)aBxSW}i=O<Uk=2@spMB*r{'
    '4GDM;a^I;)k)xHI%4g(ip2wXV_H-&?eXeenRQ_^)LU)doTm~#<&!b-'
    'u6lHmV>aS+6C6)+CYo%EZ0VKrsRr3{E!#(_jK0vA69XTc9Z6HxFXBL?=NL0a{cFhXbf4C!>K=SLQzAa21I7ShG$H1I<OY{xAL8dk'
    '5T@tk3!WWE4@+Xu}3Sei%&9*s#HbC6iD6<{I2k*rUgkg>CpC$t<X29+MTI-YO9W;5VCq2gGv7(z=L<7%JZkU5#MBvuBad~Hn#8kL'
    '4JfXFM3d>O^o>c|SKSd&tiX6tAsLd@Ac)BzzlH?apU9Z@k0!0Iw118qF3Od}w54nRzDh(=<~8HZ?3;DWMbk^~UQg41A|vcuCBEw#'
    '#J75#0nqk_}G3NW`J1Y8PN$_@CBo+lLd8UYb910>RQ+5x7F;rj(i7=uC3k}4r0X*JhIg#^q}!?NWRzn%y+DnFxLO*kbU7*r8iOSv'
    'K(OEst!M$#zIx)BgN2OtAhA;c9ui0Ulo#@AHJI5aRaWj)dih|qID0)~za1-HbHjAmeFSpa&J2LKs#x~z{SDPhynXq05@mM-'
    '6E8HlNd$T6^>gCb;d6M*wgXl!BL>X%5(lq9hsqnbL_1?y@lgh3#tLIy!hjPY3DqwER_7}VEnk>=>33`S{)@j-'
    'vaD7JwO!69Z?E64?CCKzRX^Z+x|So5exIV~h$V43Drg?@+`$OspF4F@lhMIPZ^eK4t}Nl_V2q+vGTCj_VzR6!W|N+^h5L-'
    '4#HB&tu{f^D2qGr?K0h7+7pkfBJbNP(iJU?RX<2;m#9S$aW3LW@s{yT$++>g!lrj36T}rJ*{AV(_(n!>wUnefEM*v#nH*7O+vJS}'
    'Y0mluJ4W7Jxz+8FBC#1q6CgleC&?DLRpwaU7C{PfQFefEN$~%tye%0zC(ABWMZIz;q6hItL^!!4L5R8pMLfmPv5vK;L;lM-PVNH{'
    '{JQzv(r53?{b|__`=BfXIu-'
    '+zWkh>A0fY1UgVaNG9T@5)FhzXMmJf*5LvO_;R@VPavp_6xas<Cb=Qt?l+XdPIFVKH>!R_68Z{k9t#y0fziMQ-'
    '1oEsx6Ah<7?R&0OVbPzA8Bu*yHaw9Pa&v79~I&ip8$)4ehqoVK|3@=;(TgqJxey>&`3A3N=xGd*(kX8g2UVd9D*Z@CQ;Fb<ffTc^'
    '=8Oup<H(jvtVIkBMqS*OipNU;njc`VXd@^8v)U00*FsrROW^3neGZf6!<~Z2ypYIu|5NxWMj_VdTf(x$EPeNjsare&4K$9g*KpI*'
    'I5i^5W*Kfq!E=WZdfMA#0;B~SSN`!cNr68z}Qm(k42yrM12%|aR~asB!LeO`p-sFfU#!-Oi%H`HOp-'
    '}kzHxQ`DQBQpuW*7(!OS(#zlndzm&yIVCd{%7|e(UXIRNlNJ(QF2^mKi0Dxfu%iB=SFfF)Lqu>($3Ck!(Ndc%GZQ~%0BgOrg28Li'
    '9%Nqfya{$7+9Pk^W0P7)TqzDW|2JVG_VeB{LI9YXxZ;=%kPfI&Jm&R9?K<r|?5S($YET-'
    '%<I1w;BOThTXjiAW+U<JbZ;BALIjPNau%vg|FX}ORPRfw>DSR8a7Y4lZiww%aZ;0!LL!L0?MVnQ-TAgqN!a!?lx!dX_oVt|0uGXM'
    'lG+ms}iH`;Q7B?kh$NJ?-mBKEQ9ghJq{JZo9N!2PEUwRTggvBv=Uf#QMBqQDyNQHUp)V3@|&+S8Vjh6r6wi^-'
    '%K0TSJagEQix9s(j7DkzBoh!4@ZprO^K5fDEIpg>Ya{ZL66QX4UFgA9i3%owFjEE~dEHEn5GnUVM4bwQD`*b`U-'
    'Lcu)&Cm9`9@cXpKLm*)zAbJi!0r80!MLuqJ!V+A}p>Yr)TuUTg(6HW1#FTR1d<mPmw1bU7KX?KJRd^itgNPtffd`?VhdxomMyF|Y'
    'gK|{)jf=}RfbM{5ERMi&Akrs-'
    'Q5^;}B(VrpBOq}OKoIsvEc8K=AV3NrKo6}Xo(2kn6=Al1MBFrUH#d195?CdrVi|kdgy;)H^hza<d~jD3_hQ^t(cpDW%X67g4K8@c'
    '5!Y5y2$qA0`8xE#f(HSCE5M2Z0*rc|o5pe`UpsO`q7bwM7VIp9OH9M$NEJvUIU~|2(y+IsG7C`hO$y8Y2o+HesjExHOoksA8)zCb'
    'roo%=>LVr59L<h43Id!smMV-R1A2$y`+^yK(E+zwgJJ+jqCTzKY{yGLz#f3_2x197kihy|4?-'
    '8_tB{EhltcZJ4x6$L#zyOUpb)qxn2KV|a1mc~PkF!|o)=4SSV>IkGmvab?SC0etT@C%5-m?0P>7O3!xRXobQ^dg(y-'
    'TUTFSeSQ3Wr-hhPEZk{a+vcp!A-md1HRL03m!KpO$ka{$uZ$0QbECbUKf-'
    '$EdZQVIs$k3jP@EbvaPt{XA6tE7VY;ow_oa2`zz#PW<W4AYQ7#F><~5fpnypyaeVG$}^Abs!F-'
    'xRXJHBoT0kxDKsn6jhvrfr!A+*0cANB?CrszJsrk)RB&YND{0B(kimngp^o_|2!$edaKH&<R8mmgpM&FqM^X;7?_RpgD3(KmXWW$'
    'rn<0cF%famN?K;3AbiE~M2bbs5Ji}_xZoDx7UDPvgP;+RI1eC>n?Qn)QvpgSmf(7WTLr!yr^ZN8U-'
    'Yl1WEk|Qh8R_;41|KX$b_JzLvZkI6o5m=(PS79;QAnsOi65Ml5ZFVUxfQ!2=Ro5_|feQ3c(+?HWC8Zz%vb&+d$MmWw%?hW7HL6z$'
    'dPSE9v8F#zR4Y)c{QB7AZh!gW_w1WS$A6X`ZPvqbbr|pVNpMEx?KM!N14+FoFLRArR!nUOkv;8-'
    'jSsa2P^>6wydQm<qZ__+G@o2w_bxI4DF~ZG-v+2|k6f^KC~GU3w`4=o-'
    'Qx%DB&D90xvETuK#lV|>3M4~;%tv$M!YbR*#Sc;Mwimz;w71Q!@(DAEM9fg~Yk4e3BKr6z-'
    'r+*_o&3(74POc?1gB4WWcQVR>Q!7eG=u$cwn$XVfF{bAsFpnU=hV#F1(1gsutZ)HRbnx|panoQdlPsnH$-'
    'ou>|I?$lf{D2s(zzG(yG2qfOh#MdRYY0%Ll}?obVaaJA{YZs@vbYpMtQ278C?i&Iuc7vXObbwm8s+a<7o-'
    '#nsxKf!@nQ`wgZ2WTA%_4G3xXQTX5_RWQf8F}8W#{lW}=uvgvv=^r5~C=;%2abV>X{O1^NJpo(B@xHLZvUImE``^J1Nj0&7GA$pc'
    'E8CP_`Boyv0E3ad;g2jQW>0E%&m3fzOg963Tq1}sNC+o>r_<S8JA!+}U&Mud1I61XoJ*DC{GNd{I?$5^V|w4KG9lDnXu8fiKMzA!'
    '|LEWlUna;bP|L*I{$?|~yJ74?EfKzs&3E(?geGAzW5CNf~l1D|j#@`vCU)Eo>=K<MAV-'
    ')35*KT>rtE?@XCBigf!2M~)J7#xHt5z*k=bHinWYA{n)K1Ps?Tg(B!5v{gQ142FPfp;GYh`_njhD1?Q71flzO=`3i2!byHkttEyD'
    'y-d;O#5-9lt-'
    'x2SXn8W!02;;!SI`Vpsy(hvmJ`q!x{z#ejSNf!xnEnr8Zfs;=wi)wVS4R+KAh1?J*sJQHS8g;$b}vD`3+$P?2m0RZ`y{DxY9cGQi'
    '^zx+69O4<95+TB}sR8a86!-ll1xO0vDlWi9}u41krj<zXx%i1Y}q6j_BEI0^U-'
    '0cj|Fowf+Z3MVpvwgYdG8A(BVhoH1W@abi!BZ<ctXu@qHAbJi!+IYmX(5Z^SKf!I-'
    'l4?+VL}+3B1}BwF+fYZ?sOXWQ`2$@iEf`qv@MDTgUmCQY&=Qoo;ih48gqXHDLKMrb@f0N;69aB(pbYUjGcZHo<4O3(MKd6J4nQpC'
    '0mE&AHUy$#j#2rMCyD3Vm;-'
    'AxtRG^jo1DUVN#0&0tNvZ^=kVMVjE$gkkR~s(9tSp$0wF958i7HKdoEy+^dWXJkq=sdQ(%agKpY<O(16Y5QNvpAG`EZ7-VjCA3I-'
    'OeLc}eQ4tx^OtuPc1^m)j9TR1-'
    'h581<)v9Cc$V3o&lmr`tFK_s*TkJ=9cMI$RpG_{92s{{fS!dFjDAGy=gibw3_Z@|jmG2&hfjBo$U-'
    '#nMTp0?&?^_&v{o}#BgRA)KrKKA?jFbMpw3)gLOirdkH<RtG)?)br}XWU0Vo+!GerjIm#m1uIB<GD_#OQD!2hN6>G$uAd99Pb?hx'
    'A<$xpOy5DdD8*7ciSaz|I?S!*K}4NX<i9n#gC5nj#m6<1t^$5pa;FZJ%2?$i!o)Op24X4$Ah6AoIZ<DWuTtHsP+$zcI{v#JPw}4z'
    'zWcw86T2o$A@H|ql%K3Wt^4|<eV3bmAk$8c%GCifEpb4PI@c%@u1q?GXi<i>)#(cwtsH0@XZ=~V+R7y4cO_y@#(?wv!Ax$*)ip_0'
    'fnbWpIR8+@u{63KnHGkyb}5NdXANS@I&VZEP3(GO5peQ{gq+=;34Q^aE!spYZK;u@IgJovFM4Cc3-'
    'qC(EG*Hu+Q;Yn*uiMe;;g^F2`5@tFbZSe=BVG|8i{707K7!$V1=h_h_$s>vaU5AOewP_p<AR)`VwLDhL-9GhE2hvR!-'
    '{_x9{6Hg_=aS9f@HFz|OQSqb+Jjw1}u_WeFw=#Kw(t6^N~uEJezGO~n<$m1qY{*0r+g=dInAgxNy0gXUPU$~9<3{L>CHPoOC*XsZ'
    'kM!B8?8gUpIftw0r9cdy>B{hVCn3;Q26OTzfk4XUz*O3Sr(U^~EI7x(<=_L_H;E4s@{Om=5K_!!63==8>tgQ~>D3k$HL99GnuWr~'
    'SW2PQq+A2KmP2HZwy{yKX;)bSB;&w9<MuY?r@qMge2qojzCx*td=@9B^%PX|B(}?q!QAs=*kU+(;j5M$=^|bVq;IRxF0kLxciUbx'
    '!5Ee$##{&fg51GUxCOv6<70ZTGV5gNxC^j}#w2NF9C=pWMN19oo@bKn1Fg{ik>!y;k>4(|~Q-'
    'mim{}?HEMi^xlbh^|`c~KmiNaC(N=2_7Qk3CCx(>DCm5i#B2`$Tqq5?R4OxpFVIam+bq!0n)BsSOn)vJsekR>0)cqZuVB($OuA=r'
    'A;rD$QA}@hB%A7|M+&3CK3r4U5{6Ow%B3LgUl+JVApTnmha-4?YD?C-'
    'l+B5HX%o91s9&aAA%~8|#Jzl4&nAAi8i?mFRL~gaPTs#UD=@t6@Naz-kIGEu^7{hfF)=0vZ&F$Z`Elg+MH<vE!D6)=(M*j7!5MjT'
    '6ysf~KAsG%Bam{6d2=G@`oF5-'
    ';Gf&q6=elo3#4Ktq7!2jI5YhV_zZ$IX+%De$=8iVNU}NNKQO){i2sW6L8>BEw_Do3_$VJ8pgq5Fl=t7YQHF66T<yIQS(TRGPrOlD'
    'c6fb^2x$Xfh^Z@S9qOJ0+>-0~x`~k+`Lhz<18T-'
    ')=Zak5^W=&kY`#b}%#X%xEJ5=>`G!1CJA9VhipXvkDL1p@IaV0#(wm<H4I&tX&3#$Fc(pNO0JwQGw6_)iRV)=#b%3VS{{$$}ONJw'
    '@Q{ssNJD5LXc44D>nr774W2p0--|O5CI{BX;|Ts(>D>d3vk-%rzoDxq(eU<F>Y#Q9xw(I8r?Y0s*r=%7&gopn|d_Un8$-'
    'B4H+wNro1Td!w`#W6}WOrctpUE!lt8nrfGXBidNdgBNy>-4{30dlA=I5<Ad5TF<3OuH=bg;5gL1T(56+RwsrUvmD9@9Cu|Gvf-'
    '4;OFhyANVXWjzNntsJhgdVAf_gp_W}5R+b{RE_HkKAi?sIKJi8b8{LY#ntjW%Ffgyc=o*t3I1(2tw46^u-'
    'fGRDF!g|AOC5Hk5z;;u(rjP^N}POxTh;+cVyQv=U}zH%%HylFKsz9%@5o(ImoJA(p*z&GF<V<|=bA!5@H*L`wmc^yC;urL;W46YI'
    'j!T^{4Lp;3Jk0>y8SW00(^bb!~!~F-'
    'n$Q~ekckJMBw|jW7KkPmrfFWiOgu(4&DE>yfS_lsuFT`hC5RZ5m5%BF77~LiwSlEX)I9&L`g$oz9-'
    '?;h8_N7a=Uf+KC#^tRWo%PP`g)lsNKoDL0LbER{`@*v?BL8x@uzaC2`9F74X025AMQ2}3_Jw%)H`34*$&n#BHY7)f<oG}U)zFFL_'
    'wt50PNQr3Uc<xj>D@4E7!|(n-c7$-N4o0gcaHk54g8Hyvu`&4=I;gh_Y?eD+snh#yL;Gj=j1S2xYOx;vV-5w-'
    'udB&zkTOFe)ILS@BjAf=YR9jcYgW!AO7*|o$o#V*<YXi;CpA^`uf?o-Z}fmUqPG4-~Zt8J3l)6?YBRA_e&rB`lksKeD-'
    'F61$O%nhX^6KoBZ7klD|7A$=~pP@^|<s{Tt%nNrc^lbm0zgT4dwSw!gQx4a|GAxU}XP?+uR--W~Vjba=QOoNo6bxb*qKZST%nXV8'
    'fc2JqSIcee5Nr584?U*EcR^9$~QPj=3J{ELr&`ejDWzWLsN{N^u0e|SV?=ef>D-'
    '~XqNe*SO5UHuAjw|xBF_s)L)y_7z0|McwLUw1EU-'
    'Flszz56r$;@P*paq0P6*U#RDyKlRm5o!pCAl$NqtmT6o0Gc_<t2_2+5uRAeZ};L(|KO-ISSwK_JODM*KeqWrpuj4q6Wfm#KfmzcA'
    'cDS7_@U#q1sDmEp^_0gu5sVr$JM97ZE^=1FD`WO$Q%TnBEMJ`!P(e%sblwswzIIX)ByRg7XskzYcD_l@=Z7RGRjk)9@u?<aL>K$H'
    'krcT{pkPx-IxAU@Q=Rn9?Tr#vb{4noV>sAg{6Fg61I4BH|L7AX;gi5w}{~w0hj9rR(@*6aSd)$oRWo#0loX)<Nx-'
    'rz?;Rf+_R_49egeAaJjP`_ua@o_v-dbFJFG`+E!s;`M6!%GH*fuz>?c1_W{zu@!_KDGZ`6Tvs7waO(A#$k#^%99t{?8%u5xds-'
    '!?YZ`5_Wko7&HTXGw)EfTLDTuM~<Oo<6P;hnz)hS5OaL=AlW!S|C(XJ7g9N56dk?7e>jrNHFMXE+CO|Bv5%|M9>4^6cGz?4JGW2O'
    't0BgG5h${G-'
    '2p{O;d5_4vW>{`#LEe*@ZmJ?sDN|Nh~xz9#ej)6T#79_rVx{t!j5^Z18<^6@WF`J_$W`XxzpRJD4^bnpL*lna7)3MMlN&J;Xj)!`'
    '_gsD=tTE8JZeaYteYzxh8t`tF~9_^U5I{=r{^;mGIu!{7Yb*;`*h8}ZgZKmNPF&UKG_cxY`OO;cig4vq_^3n%mh=>ZfU%?T0^+ML'
    '`Tk@HS|^Kj6Edj#p3Hh{^wvpPKT2S>w)y`$ZfEGbF7(%fUm=?oxNWj4Sox3S3`0I&#fmOFd4zX%8~m307I$=Ks$bjR)i1jO#sg`U'
    'tFk3W06aGTsgU?<b?C_RyY9N44d0m#9=9qiaB@eUBx%w+&~cM+(XIt*#++n>L;)_IU<&Sm%lbU0ZBAANtgxReRUy%H_A7nZ(I!mc'
    '=F=$~BpWM>8b*8yHY4gD_2@?U@WtDk@T+rI-b&KV&QVq}?b|NQZH{_X6~e}=5|qxX`hfN_!s6K;I&@z>sd{HwRl-'
    'udoxkH7P;XJ7tv)Ie|liGy>Yw|{srIO?F6zdE#o2X@f$haF(=J^yqYuYz-aW9!<+8{4nEeB&0fiZ)7LNE^7JS@e{y_`n|7<-'
    'LRO9$Y)x9auktKx6e9Tv*I$nKXhR(=HCn1P%Nl1Rkr$gT0|2Ti2u?9z@V?HT|-'
    '*v>Msu+v)(cbnkF+VSQn;>u7q{X+J|$@#_nnPjwbokU@t_or@h_fP?W#I$XQ6y$eIKgG2yJKw;4S-'
    'XiqB+)3K3Uq9&E6bWF4<l=~Zks-2Y_mN^{&Yl2y8@fgoj(XwIVsfd(x-L?KK#fqf>cRiX+Qp~~kN?5(`o-'
    'Y_jA^kjk;|o7fS#AeNI0+$2f)dTNA~1s*%5Dhd}zyn%D{$4>u&DTfllb7y<XoUe`80h!$SyR@yalBy`6-'
    '@6L@hona>IPGMr*xpxLk_WuIJFDnH@|HUtsgAG?A7^MfId4UmA(y<V_-'
    '=nsY#Ipyv_ufI4N`~GU;(U36(mZ<d9#yZ*Rp8frofA{U5oc-d@z{i3cAAj(dAif}-'
    'kKg?@NMq9I!{7V`7<le6C(2(x`}wyLDLwm_e|Y@0ch3IxA18ohGyU3)tLvY*IQ)d0)eL>0LNXt<Zc6!oPM?=}H|;5#<a#wdfT;pv'
    '4iZEbZ@>A8JI^hB0<0d=7}V=hQH>96ndCE*dsqv9V#qTOCZpgV_ZL<jIMnf|0N_Gd0AhO-'
    '?k3`V)Z4evZk>2lqP>f{VBs}To+}$Wwts|1|NecfswjGl3pZ?R2X;_QsbHH`416%3Qfj;rhW60)1S8(-'
    'h5k|Rpx=GakB|a;c6I;I?jUN#yLX2N{pC+}Keh0MI*qftdVCo9Ak<~;aep)w@Z;Emw{|1>ThwO5_1)wFr?<x1!_Nbl8DNb2BXXsG'
    'm(ZXTut=w1u!_cE5nS)VY6>Co!Y+Y$0~uFtogUhS)H@&GEda7Op{0fgdk^el;<uy|@`+D;;=}jffBb)a6MbW60l`py{K0q5zW<k<'
    ';)s_1{fqx6w9Tl6aY5?LB;8G*ya4E=ZkG#c9HRm8lIDqWTZC?wJ0v01(cpBgsHHFfSzmXa??PE9GWP?W?QBr4`=t)(PzQKItf%ta'
    '%&hl?DkLA>9mBCeIt=h2;w@v^AoJx%3v?{HLEu7dr?F>4=vl-R@dR|&Dm7jiX51ggviQFMc=6syP9`N9NBi2waweH8Tj-'
    '6X)zZBP+VqZ23uGLVG@QfFe_?5ypHPLRv%Bl=*%R!%v*rGPOxJNBdWnf`NiD{=z79bIcz$O;_#!xhU|}$(_&ba#KKjj{p8fpKQor'
    'w8-$>e{wfWXJKs+A*{Wrx&KmGROcYgHIPkwgxm4A8s-'
    '`>l7oqfOGi>*tHef|s1z+t?#@)@8E;JvWC5FA9O@W(&G51`5r;;)5)je#k4kuqN>dQFG$1%2wYw@<pULuZMb0rK9#?hvm6`WK4c('
    'NurZDeN5W?Sp=3F<M>jO!_UrZJ{l>EuaTdB091rr2OdpAAI<$cYgOL@0|Vk9Y6|W^sl}B@dtkb2L16jegf(wA#Op9H28FG>|?a8j'
    'i?=h9lsypW67UHIU?zoknNFv#T#xmmMWFX@aT4OJ8{Z@FMX6WaO>h;-zl(3lb4dKXeiKuL-'
    '!LN&s^h$<D+=R<<WaP{eyvBSjv^@C$~O#>m~MDu2S*o^ZLFSnQjA#?l_sm;jbkVnha?TMPeq0XCWC2Jdu2X9(<H+v{I}1vA8s2M='
    '7&E$)g4FSW7~tFHDNKyMm(|%}m)Fchi<zv1yEV9%AC3<w;Uqm`;;%Qa&k}YDtuZae(2t58xgEx9{N42~#f7qu}`6pMCW1*B*cGpG'
    '#Wr?5$sZ`0Kw-v>t}ii4y#`@4?SR{vW^nP98cJg?zWSXFInB#|0zj#yH%w_Ha=w&C2Gpsf1!6bcFVzK+n!ft^hI>-'
    '0_w=pXo5K(qb0VLS;;D7YTnS59q5Skg{LC7p4AuQAs(+?Lv*~P<Gy`6d*h>CFp~I>nA^Z{LU{D9eno9zyJ8Z{ubuBbL-'
    'Z%&e@mWI{PMS?ZoRVnnzILpwqGK_kZ~K=Rbb@-'
    'mgCX;N6e^<sU(<C!7EiU4U`+)>ojLkG}J>v)}&d+1u|R$oK!^?5jT;+0h^W^5cK{Ny1tmz5nx%-'
    'v28Al_YE+zB~KPug|{n&k1K0JBCp@lC9^|LtP%C6FHH1E7PImQjUrEEEX^`e#pLM9;<gg@?4=m95zqN1a{}aY{s}X9l&ClfW?rra'
    'Ui8Zv?-ufvQ;5hNcge>%gKVet)RjB2M^Kd8A*F<F2<NsQRO=z=BY|StO1wO?bJMtxfT=ZD(SyKfu-'
    '4LG~RCH{oQik7C};=`}GPlFas;Wv%_`AgJ7#7-|ipu6PZXPaB->1lXAvqc70Z*%bKkGEK-'
    'v9jE}C(iIE+5{C{Hx%WgxOTqi7FHp_DBfAQh3-aq^CpM3oH-vyKZ?_c~<o{dZNeP$cJboS+cIeX`yT$J)RNpc~{qo-'
    'p?(@|NJlZ8zCHtK=Xow!#%xNwPRErSLH{dMrLzuZY^@r80nE|Wg2NH!O47c@o#7o;InMemgw!Zq&=I~XsOC%i5etI+yID4E-'
    'dKgNZ@U8@>iA`l}vsEpf^aPi~c{vxx<e~~PoLEMI^)_?g2bPvk2`S=?@`}l+J<1z_8`_9={-UC-JnN67G#8zkC-YDN+lW&<hzcNj'
    '8yTpEp0QuAu69^R{Vj`rD$%^thVU4GSekjOEFLx?Kz`Wy`L%{+|jY7gS9CXOLt1F*dxq0ix*2YUKSFc~G2^q&MPo9Ea{Db|aH`7k'
    'Gu3x@(_2#WV9)9Zoa1Q7+Eiyg2%GWrYW|>SL?Wd?%e*p9wWTUyYapU=|TbEzEv2p9_%h%TyZ~t+$dgr+%Knh_@b~8nNSISi$$kmr'
    '6By+iz4QVXOn?3wJXDqjnX*E|!kuYa|2?LadM-w#&5AORXixg&K@4!D=EUdh^h1LBe;V-'
    '{Xw?vX#>T@`R6M|I?v_4%uk~+hV%Zw;pn9m)8L~Mi781(EArTI2ryOZfM_c^M+!B(fp`}q7*2(s&Eo+8{Rq7z|3@$oTPuk8e+8~p'
    'm7OBYYvbW4b6g~k^ZFH{5z9jrV^S0Qcxc;5~%GwU8$s+Kb}fXRAfVNG!Y_a(<9z0PwT0_=fH$4z}Y!r%kRTIcY#d+^T0nr8(r?y<'
    '}z!ynCyo%NK&XB(TA^Wfv|e9})fu*x}~g;ncv_meAwsTNDoSZZYNCu8v@Hg}o&^DuBNRob#(PiMVauv{}(t#eqcR;*REr7Bq@uja'
    '|8u{`IuIwj5+*^VkNcq}bYq<VE2P+U-'
    ')=*cy<QR4B}fh#t8nq<W6E^S>d!i9v;6HW?W&YPu^wcL?QolkYVRXvtLd|1qk9wk}PPbZztvPM#l%PXUinm~M<6F%8V0?V_vewL;'
    'R-'
    '~Hm*kN@KA%kMmX=SNB00`UgccD?n>4}bMz_?c9LeE9x5NqejtbulONKKkjm|Km5`&ngHf0?}d(NfP{EZ1c_UK?CUj!(V;%cR%<Mh'
    'C^?C1)|)%WmXK@-'
    'c%Odrq8TT^P6TMb#=~ig7kHQI7Ll`$AfYBpcRimF#O}aqXd3&@iu+t_GmzN%8~(goq6djJ%0D?$KU&Dx=Q=jSI)lwm-'
    '$baoX21N$?v}N=NN}(D;2-'
    '{!4H$EOG4B(XC~+Lf}kZ?`U@ArJ#d0M+c&U}7r;r_vxCJ#4dCjgKeR90y7fw07m_wfXYp`waC8tJ>}@}=gCQt7blI?Rm#mV+bwec'
    '+9c;g_wQ+fIX!qh`?HBx9g?nIhQk{a0_YQWp_d$>QJJvn0-1(GWc*wcz7e<9$SQC^qLo1)<S;C{!L%UQez~~Koeej)-'
    'uaY+4eT{ifDL>+$yymcsErP>j-'
    '{C=j2>b~xsv0B~c%qyoL28Ef*KB|1Xm`P(xQNarVzji>_^2Q5+7;|zaNt&8`Ufj`_Dj*taZimND!R-'
    'QQ3k4IY#tu$@1y(qpKxMf4i_rCb!_+0ojsFyBM#g1L|~)o1b#X>P3N<woN`LtRjHn3yb7we66%Snq0UtiMZ|b9R1H&6&s(Z#Q_WY'
    '+iH<21R&GyU_oY|pt%aqjU@Lem#A^!`Pge6;-'
    '5P4HTz8NAm|{#T#H0{RF4YAkuJPK1*@Kx0PIWyjT_`FlR7PWZYC<?%Y!X#eF}g4AakzH0I}t=D54wA$IIipTZMQ0#D?4+?{a)O&('
    'Y7nsPUWP~>8t<&;-Lcwlh{2S9s=YF&|z<KjQ#t^2SB(=qL+Xr1#t+0E=_Fx$%5NngnW_`VRfG!>$-'
    'q8!38rYYb)YTRcE!dO~#jG97lD2VX??>5>mb)1b)`#As1_W^~QL<a-'
    'FyKiF9cg(?<DLoy%8mY+bswef9Fq3$xVsPA)Ol3e==eb<QMZrC&0!=rmpuH?am)sCTM|lle3#Y?<8vPadDTGYS^ca+alPXr(@!D<'
    'M3JJBfNb{Z8zIqKHsLF#JV<>Gdn7YO)W|;He)n!?JdBmG456M7vT=Ec350%J+xkqU%1l?++K#9>7)&PA7+xlyej}Q`}EY$1#xN_Q'
    'JxQCEPk!$3pOUS<$3B6WkWwbb+K&*;JE~BPkaGKkB4~C5=-'
    'tBbPdx6^%w&EK+ns#hQXjedQjU6?ex5$s@DYH=K(Z&M{)QlcYT0L@?@yo8<1AD+Ncs&CCTHxfhoBbq<qB;CMGp-'
    '`!r5{LYi+@IYm{t}uU>m>0a{29#N-KUi3r*je^;S;V?EuX<HBL&0ASp-Nj&Ad<{O`=rq6@q54e@L%6b%A{Q3@86t#<<HOl$G1QH?'
    'Vq0g`kQB8`QF)=-'
    '~Z_SKmGSFeks|c`1rf;VR78IzH#=YccHgp+0rD$58r?5cR%>^$6x$XC(T@T(pdMKe}DFix6j`CSzaRBWDpn1+0PlMbxwO!v8gH(_'
    'H0{KDP=HSup2>*l>hmqxkiU%qUhMT=&)ayraZZG(s5nuxL<F{nj^Hzs<R1;>4-'
    'av$(*s&tdyNhi#n2~J9`HK=%ey3#N|$5gWE*rq|6|_c<kZIG*YRG1y_>XUP)lif#2V;i*76AGVX}fW|lI&;o!kY!d+hFR#ruU`I4'
    'J%`(-'
    's}EiUBS`hc>C#?o>*UvpjxS1wHehO0>_&301YF|4ZPDQ^fxWG>87=7XKPm}MJCX&<=diD`vb6Z=djkg1xg^jcEFI@(hE)$gAD@|z'
    '$3;@>bG`wo2h#p56T>g<F6ns2P7((SALdQw=L-'
    'TeNCzy9%u@Bi7y|MR_Kap!;h=Izo3S{S19sg~1?rtlY(_Au=AFe$aS2f+bMgRA)Iqg;SbmI$>=z1gArVbPdoJ?=c}9WHlv{o$@_y'
    'Swj)Zfh=nSxz?WhI>7T<Fg+J2lsmRt`B5&TfsW};2th_4u)BW13Y7Be;KHQrX&O+0n{NT`k{;AaL=Whj?vl=PvK5JjfsuVdP)6BI'
    '~W`cmP_8{@>mW8ejh{N6b}yeizMiz9YxqGxm(<QoZhX@I4*Z8B<8}ktJhzIQ0Us$_N}WgZN2=O+omj5y?o{m4-'
    'WQL4^KNEfAE)&zwwjDzx?4xKYjo4kKe(G|HfZ^^!8UkT>bvg!G-'
    '%D{rZFP*#%XHWnD=A<ZG5Oz2py%u310Z@8tB=cCX(%+TKnga|FGNyTxGM`w0b>voy~#I$dL_P}kml!-'
    'vxJTmGc`J@6l{H+5U?5MZpsf4`r071{Ny9SYph@i4iwKinDJ01^WSmHP?z4j^Jkim#GK5=CFUVo!Gc;~@y@sH;7f##~?b3iJVG;2'
    '#|gG7{lN{H3*2X489%*+`SS`NQcpz$7_Sw03ZH1i@(?*Z00X+C7MtKZV7D(<-'
    'CZCtxQ}FD)jISLC<y@n(;V#*2n}5$!H^oz!V%ZF<9mn2Sr5)*Bxfx63FFHOjm=7pMh)f8h60CO~40Xps`3<RiGd3;4OPTo`5cAer'
    'S!GV!Pz-gpKr&nCOEuZ`^_DDv2tE<Yan!Jb_&Q+!mSIvRfY8dCaUZ*Ong^;(+x{C<MyXcnBKy_Ys{S_AA4iuYozNM`sg6&M_pvd!'
    '4LM7Cm^laZ46)N%h92EMd5q5>dQP%*CnDs>vB2Z|B25}*_faf|Z4f3l6&*17xY1DX%)x*k_FrN@dtQhkv1l6@InPJ0}EEq9EL*7|'
    'sP=<nw+*9)d#HC<$LnId$?({_8k{oc`Vy|70#qdJ<-'
    'b+A>dV7|a!Zl@h=r?(1ANPc+#xHm}iqd0MCpt_tkT^cK%&T(IJ(ANuy6qf^CPx;_B(Wkc2O}p<O?jEGj3Pf6(*x2HFT+NUh-'
    'zvT4WVdrG`MHHQ78g!4X4^)V+zyV1rv-<4bla_v)Qzel{hrUsZ5UNW_>1L2J#<T!6Bf?&T>c1%NLA?)*cF&(w;~GO-NDg8zZWhpt'
    'z?~iW`h4vSLVQ0hlSeX+FB$8Q4_GEfIAEVpw?n)uve2mi?_>g?kwMS|GesiRzU+VzI@Zo$MWm`-'
    'm!IGmr^*D#qKVNiAatBj%%CJe(AzA=1=^7c?knm4a~u)B~l5gQKA&)s7fs+Yq*EuuHCoGy9eN;p?|Zyy$;hkUZ0YoQ*bp`o!50Kz'
    'qdH*VvLnDF<Z~X%@M@GU0+YKfD1{Adc6BtdavUC)v-'
    '3!1aY&zHuf6@Jbh|$0z#_3$5g(J3WjoIA|`#Z)H<xqB$vH7w|7a}zl>*bzTJIyUQJ0Pmp)xm-'
    '!)PDNP^Q7H5Lmvj|=XYmomn!m0Vp=o(Y(YMkD>~R!1GlFpZdaTI&nXZ{1p0&X!o+W^L!0xo_G0QZHvNcYPQ_U+W8D)L$so2n@i4j'
    '4#e53BOXZGs&l;mUrAaI#LW7b748<RkvV)x01HVneO;2ObWOwz!HP<70h8gJQ$3p7MzA3DUrp6UjKo=*Na?6VEbUu+bQKs#^eaQF'
    'B-$V9gul_u{e<BGN$QI7tWw-'
    '$~hY!`j}v9ZwZ`>#i9T=w05iWrTwr4Ssbgq$aKVF529CBXSbA|FGfcPjHOwF@fkesCv&*CkQ7K}v<9KV)L1vW;+8g+7mBMs0CML5'
    '%=Y@{@2zF0cDX~l(lUTyx+qmV!s{ML=|ekMT>4Mz1w&k@FvvQ+y)aT-3wPER?pb@d;=6K$QVIzo47-0=$Rg3DwHnQvDw@RTW-ddO'
    'D>FUyRFKy+I$umfqlC=Mn5|rQNybe2vVm2lD3jo>V2N-IA+KJjO=^z9<r-'
    'yKh>NSzS*0ilqj9)iqv0}zGX^5rJ5=XYET)r#;Tx*gg#PYpLajtGI3<--!lX6eBi06tmUCBO+_dGmgHBx=g=r(Ta08Ej-'
    'p>@naUaZoxQo_cVM=h-WK>)UJaTk$PG742S0A7XDxJese4s$HZG6skFq7JMorgeu5Sk0yco?p8Ti5eIW-'
    '_#~5mF~BJR7T|Dco9W%Cdkrc6^AEx|-ih!wCl-Kk}y&RhwI&6jZUeC=~)1ndCJ+FdxY}zXfd_4GJlNtiC2KD;ifYSr1vWqJqf`PI'
    '_<hn3z#8npG6JzT#tuZP9jS7eEBJ6E<C3%A`2I=|nsGk?D`ja;DWhHS=<_VPbC1GBcx)Yhs4Ry~MEz`~6bfS2TIqEDrzwX<RN6X>'
    'v}Jyy~_y{Mqr1NImd*6X{I%Ee~8u=XBA1W~H6D472fKXMMrMA{0F2Hu9|Sh-'
    'U)rd9kuo$2O#%Sh#TG=En9buWeqtdTIN`tv9weC5Ojex_Wi<>fMd&n>+XJ@80V@ZytJ^8?SC%+1Pmb(#ETL1Mgqjc@e&EZQOg&UO'
    'VNd4?lbDW`FbE!yBjf-'
    '`KgrUU=#1T~E9&j*oZ63wKYqhJW<(XZy$G`U}VG?klf8V8a2U4<EjI{f!6WzJEBp{<;0@JJ(*j{KC=B3x9NS|CLua-uT?!(cPOjL'
    'ht@=c$sQ>B<aJKufA|K(vLoOlMTrqp7O!YYyAG*S3mpcsu>)1$#Ba%d}+A<@Rt9FK7VxlhobjLzy9!w-'
    'gqDm{*c^z?uC;#p6kAFt$+9W-'
    'e<|~{%5Zp9$$WA|K1<HalCPG>jj^@{=9wR)m?LC>&2`3kHTy0`CG3Z?%v#e?cmaLFYd5c$nNv6y?*QH(i{Ha{-'
    'alJioJUq(L);?KYIA!)}{FQ-mR^{8-'
    'H}E|H|fTH|^_c^Yy)*yGPgFxZ0!U#RpeBUtf7)_=hjWw)<N2LU{Vw?v38=@ah{cA6<Smym903%JZK)edTk(>w`yE{%~k1fA#9+ja'
    'N4|7cN}7_VR0&v9fLZwHwzu>v<u@>CvHk4IsW%Al<L(ejg6I4~Iklu-'
    'A?3gI;L64`>%l?$eHLY(0PV=B=$8Ptn`J?(~L7cCc_^<CRyoZ{FItQGuHuMT5MnonilB7dyc>AGkFkeDi=u7A{=A@zVCCm#<&B`u'
    'r?iM1%b<2uR%9=^h05W?ATF;lk@%H*Q{i`T9BfNeiAU`nr7e67HYbxbem;{oq=(9duDkL3jS(wAj_v>zB7aH!ER!{m7nVM7gnrOL'
    'W^euU>!t+SX(buB0LBA@YZgs(7)RmR@&<_)ci>UoX9U?HZPwr5%=gO7nT6`G&vy2SIPo_WChQ^6<!Af^VS(Z@AmHi0a|Og=<$|-'
    '`akiY<pzZ(V;h;4K9D0p8IJEbA9<b%0jY{YqEm}QGe=q+#)>o`PyI)C1VH<u)hye58CauYqz!?g0I~K5xII9df(jG+PrdwZmwJsM'
    '6U2FjIV5LUh-BpH02wTOLA%R^625qTd!Zew6%SG<E1TlHb3|GqwoAr_>wGSo_+PdKYsgb$xu*$W@(#FAT|db4Xp`LI@CN`;hN|b&'
    'f|C`;6$u=lz7r=WeMk_`M-Jj#qCr|@L61s9-'
    ';io#`8JC;lX}FKlr!*;BfW0x9Sq2y`$6Bmw>T1(jTLzH!fY;dIgBKasBz%pd;wx(eBEn>&uUJfB*ivx2h5Mo7nJWutr`d`*nS5>+'
    ';Q98FkjBNAi29>t4Eg6WM?JWtfHQuWww#si1j_?76MW+gsOeZhiIz_zHa(KG6cc+yYs?wvj+FqH|&U=H|<v>#Q#t(^)2z!v}HSSZ'
    'A4X3g0}1*9d$V_{KGS!K-keV;cdFP$J-x!s`U?QxBhG9)81XRA4*!si9|VMY)IV@o|DpC4MOELrDDTu)q(4H?#u-AA|z}3;-'
    'ZZ=@3*11AYnD4Z@)YuRBy+|Ii`FOK`>Y2;Uh(GT0ceAYu+Q{J^2&04a`w!lM-1G9-'
    'w?>jWC$4~D(rz_E#=4|HO1P!fj;$Os1$`&aM{@uAod5he`oyFqzy3#r6#Togy?2!TKxjj?wmG{LR~Tvmu9T-'
    'A=sZt(amK@fWq@SMbk@E?9B3?7$`B=~_tgF70UBBBJbBoeyN*cM6ZXwMz7aViif&I#p6A_PltbQGzCT_bs^aHMq9c5{wR5fnmX(7'
    '-tIB4!R*yyK=BX@L}!Zm>u}H`7Q?_;77-Hj#jo!fgh)IhI7y6YSZInK`U*Ht-jP2F5WE;^Q7g{y+j^JNS!y2hTdp9GZ@U5eJ3OVk'
    '<XVM=|Qy0sF!^r-&sEm*CV9H?7EKjyaIb1m{CLf?=<SF-'
    'c^=%`E(M$hx87h>#_)wR;|~;?xl1=!A5pj*$^t_~Il)JN|PYjw7L!6CXE&D0nysCmYxu07R)p>Cuk4u?vTlqcwIT9Iv}6#10b{#J'
    '=#7`<Bq$-9%|X3{fm7b3Baf2*0=^zGECG2afq1w<9n|K;$|^3I$d=o<Jqyz93BO2r)xMfm{%E-'
    '?)StdXYHJO=%|+QE`0g#8f$bu#^;8onSE0S@b(=z5Y>WY2`Ecr*wci-'
    '23#WN#{)p61enx$h#2s_?_Rw&Rp&;x$o|zui3FfD&+P(d%BG&!{~SqAmH(`Yr*M}9d^<n1M6QPHrccN<nGe?Iv|=9aCO#iBO<F<C'
    'bFG8<=Wit0ivDfc<0XYLeSe;SaL~@JgL@M^perS_(n&O7w>B)$i<QXyMNeOe~3M=kj|abuCdNV-NBsDSdEu^A~6HE-'
    'H*?F2B_=^aOcyX2I=`P<(oRc2hB?Nvg>;M5$GhjHwpR8^<<g>;cizuq#e-'
    'm8x&I9`3$({u&Qt`3~U_v;=pv(xJFs3PP*RESxgA6J9pl64NF@TZwCv>>D-;gMNFV~R*w#{$p`KoO}M)W%^nu`VX2B0P-'
    'i<<Ncb{}wg<R!i>%pM#4;G$SsvUQ<IC}WVBEz;boUg%z4PWeJc?f~WXH^B$R=&h*<Cg(qbpg*yS*5q^@E4lbN1}8a~mdp8UBdmk4'
    'gT3_PDdYSb2Fld1fhlo+g)MddExu^0b5Eh2>K7yoa<?l{QQf0_BwUkm4}eELA@Hy_0PSBaZj`#i6-'
    '0WPxD3NG~5|)Cc|MgOK~I<KXblr^2Lf_w6}S{6UL9Sf{Yqn?JdpYeCQqZ!YG)2>ePuXy;7;Ht{4vT8D?;EIl&nfF{o_RX<GAhvA_'
    '&OOK2?V9B$SIO9mlXlFekuEpm|D%tkK!Rg`Ac7WO9ZD8L;<bHQR^Rl~^i^9rhk}nyzt>aIBFz`Wel9mZl6GG(#>b92=+PyKV9~Jr'
    'ES=qvrmL#Vz)^Wxk-'
    '5BSa(Vc2+5P=k*Dqxj>YPv#cD4#Gl>dTd%R1msk{2J+;t(VkJSG{drTF$1$P54f{y??xS)LA@9Ec^0lm4%0($QVya{Dkn-lb!-'
    '^gfSt7)<QB*DM5_{C(gBh<U%m~_Mo$V+Q}z)yEwhz7L=>MPQX`C9{7F`m~iQFX}~qa7sG4CJf;Y~R~nor1rL^u)g!QV4?4xJ9za)'
    'PjR2DeXs0@F4mzci=qK8J<}>SL)a0bIev&vYjC)jr-wk+qhG{MVOU4wSsyHAjHTb$5otwf8JxX1j9jw#sEbgX6_WdZI=kTa7$s?M'
    'd<TP|01j$K%i>_L*Y=^3h2WUU%FS+JR%Vk^Qwv+7L>$vs2%rruii9<SF7ua$Mje5mdYuE{XJQpnd@rmaxd<w1B%ILB3^3Q3{?xBQ'
    '_`D@rRHQG6+1a2o|HfSVQ0e>J(k#FA&I?KDAx@UpBvpot}gZgr~J9wYcFzw(C{}*=&yMZegsycB`=KZ8If0E98uOEV=x!5Gl;SmT'
    '}1zGTk+YpDW-6@hM(<jO8HMoE0xkc;(tjzCmYPgY#LS(p9<rSse2+hZ|dM^xejx6z58CCcCo`Q-`P=aUIv4aceW<@-'
    '_veD=)L$`%uhh*z_E#D$~&#k9}hJXa-'
    '*R838Hbsmc^$t79e(ugPKrU9U;1K>F_TIHSlHy1h{;pq9#t*J;RO;z&T}P%^3yqA&3^U`o@YpM~bz17yOrutJ)7_ejWt{`|0t04%'
    '^%}4No3+<A9NS#%^%~58`7iG?EzNx5FT8Qd%*xEls=i3zecto3YfW`kW@Kb!WMpJyWP}_m)ubu95x7P`Q(6y6KPkA?2xJLrgvr3v'
    'ngJEJC810Nnivg5{i0hn<PRd>Xd)*B{n^6Hy~h$RMChlCz~N;{Y`g&VFavd&_$I;B*<&rG2=a)|@{bq2kWmnVM*E)#A%a0w4ZaTK'
    'XhP+@Mh~f!hOta0+MpcPrws0gH57W4OWpv+%I+JX5%Zk%8Uubs(8l;yYXir3qZh&8L|ApW0hZESt7r*z+wsWD`AaM3ryg2<#A{cs'
    'H(CI`*J^p)%dJjN5CyOgh%h?X)x{~ClRAp4_-0Y+L;urQXJlTeU29Vi-'
    'y>uP;b20ScRUQJ(ynxBQMG;vGpyv0hJk1`Kh%gx77~~3@^0aim?j%a!fjvLEP=jTfgXU;TC2tS3g2K*TH+9^112rU5V=C1VdrAvM'
    'iQy_ONf>j7gw9Sf`P`Q1m{}b@&!pU-9e7aPfD#WDb-gO1qyP**{amq5l8n?L=cBwiVj;sm(z)3(c?09QW>k{6qJDS4{Ui;W$!*J1'
    'rM16duD0ntS4*YJZ!X@k{=tyyh(bY6tD==CgC7-'
    'wJo8lDTH)vghLT5iwu4es`3;n`IEASC=+d0x;U$oOaoM!Vu&RH5sTKU5dzMhKUG}(1ZX);5T>)S7-'
    '~Sx8Ep|J16pHjWB8Vw7BrjGAx_4PGS^gvk3`gKTmk%n=hSlC>WT?tEVo!>6~C>8A)0}Gp5p-'
    'f{K|JOuAE+8VF`sr6#F)s3@?n^WBm$%(FY-<Fq9}&gbK`m<l_~J+>1O5vB3RUR5Ns<K#wtt9cFbT7?JW&n8a-'
    '>>mExq)ySg2vyA3Bt3iCLj|4-'
    'q2(Fq<Blu>$gE2>}ZW&#I>B*(YVr`mprHPvhXnlj}tt!nMc;*rdnAP2;vP}o#ci!q1LdbP0SDpJqNe;UeEUzp39MYrP-'
    'l|8PZUytyl9@syR-Bm=g|vf<gQDo|dL2)(>rG$~E{%4=RcQ?uOdS_O>rN=8e!barfY%C_aGz6*>1xq|>m$h6I9W?8Rnkkz0fBi_6'
    'EsFjkc?;f5o^>s57`1gL(miGFoV>L35YGgq5z$a#DbH{PtJRJw9j*gwxLH^ix0?C#zP1=hn@s5bY*1&rNC8yfG7q{b7!-'
    'mucGlToZbAs*KPOOV*QD|YBkR<o`ucU)o2s;$vL12`D&XCN*2Zf+Zmbo8#|p&t=Wt4T?BJEm&Vt*81#LmVzF2#%Hi8Vw=}f5k==@'
    '0bvKWfoPj=#7WU$rH(4yq3Lrq*QnUjC2|kdotG5WOh+yy^1Bkw|mSkxW{m+x(K0x`nT)U>0+kybC8bdyV0wXm>V?R`L)XH{scC;p'
    '-!m#i;q(X#|7g+-6SGEguSsRz(Yozkv8Ek%n3X=;VCxuY=;yk+bhft#if4)TA087d4-'
    'h>G72++E)NNm@eIJIk?D;QvgctDFdYjPLyd!trqMp!k(eiM*9N70r=WN0{5G9l=-=n!TfG=rtW$-odp0PDXWK#a-'
    'ESSrkFYbQd)Evwak^zMXBn!+q#rnh6)it6{PW}M+EVsp3E%4*!eT8IEAY@?rDBmV#zcdgt_Htyuqt*hP?RXy}q@9nO6_jdhzb39x'
    'y7@Is~{=MH?y!VmCd(Xon7~>QJu$fLN5CmDMv>lQa^d{JB?4T-)H}1qVf4p*~67d=nA>T8Tn-e6KK9|)lg-'
    '(|)Q?^$ws|S|6?A<qA@+R?kF$ab6y4}r~Xx^0iGDpECy|0x^GxIYG({nT8Sp2dV<B0(gA`<3^DhlQ8?m9h-'
    '%|^rcY0PaX3A`x3f337IGcz|oGgF+Oo-ZDsoh{9k1a1v1*chUq=)|VKi?D?;6rL7~)8%V>K1=@!-'
    'eZlbmFq>4<tVbd=}rO*b2CN!&$}-ticXdn7T`Cof%pwKA@~Bz@M-~jVbC?AO&GvhM-2A02nfZ)7a*8zQ`?i+gf8sh-'
    '($ycIgut~Rt<Ft4Lx3Z*xTFXX7+YPwY^;lXwTeH=Zwk(FE8;5WF4_|QIHKRDVWmBSsUtvw2lwEMN|%$X_s5|4V*v4Qh9o2c5Z&*c'
    'x8P9;Pbh+e$FDG<9<eKf4j1Q2Ui_XD`@@I8U_7P-@~gmd#$ZnQ|bzH(zcJqNzcp4ryrEb{bR=9A%9VI0*H$&gdC)-'
    '^;lOR*sV0{z54fS7_JYaa7Hi!sp}aT9K?o(q!C`X?sPX=9gsV8muJvq#>=0eAk@1Qiv?&w*DCo<qq(!~*%x52NhOA`Al?7+>{tz1'
    '*eK@<y6|lk%xKMz`~i)S+;j2{Sz6>WNPzfiYPZ$cp{wI0b-FOtFvy_DR-os`uO#v59vw^^y%a}GgBGUZT(7jCaN+y|AzPLCC$fw7'
    '3pDn`N(|f*m)*N>H!iy88y%fqm?_>@F3lBLE@7hRCdgMce$sa&=cD6k$q)QfAR0>ZrFoFe$B)mJ7K$*1VIATE<+#8?86@KT{K9;('
    '4A5nPX|n(b&LTjXE2#oAdV%@5(#%4sbi6z_qYBK%1&+g#P%h3KUzjg1%*O@VMv3X;$L9dY@<NQ|yxGP~sa!74l;@7C0t;4w*@cDU'
    '$IJ6^H;$VHW{cA$Kw`eE3Y3agiCGYx<?{S=T%u%_m@7`t9WR#WXX6rOt3-MF_%y(XJ5rjqTA81nFTz7it&&AgB-RW(!~`$RnkA-'
    '7$ARkQxtO4(IkN-|`0RYSJf~r5QM5F@Fpc9I_jYDWl>o6j4-'
    '}u7UnrM~F^mOOVr~JLvN(HudZDyXDrz*H)1bhx&%yc&JUCZc5Ku1ln%dA$A1{}I0m{?mg`)bt*)dDZ0ic<3d0|?W=<Jv!=I4*k%>'
    's-'
    'WRia|Sz_Wa4OT(hpHA~FS6=$XaMp>1pwl>Tn(=h(ibL9mXm^FPW!qO4Z1?U|8WqG1|@&xECkK!I9@7mK>%4#nRxw=c?l>qb!Pj}%'
    '74^Vgb4mGM7ITqVes$nPyYt_Y~9u)QKn1SvpXKD92CQ@j;C+PKV)P>a)MJdYS5n6KLmFJW`u>R(nu-'
    '$J^aw7hO#EReLe0A3ahC#akq5Z(wccqFPbs1Lm-'
    'g>Rl^QArjXp5_081b<A55haX*@DU9+ikCQ1tYcxejAM*@(0}%iYTuKKYQA9q^=9ekJ<~qR0QpAwhSr+K3#~x5*-'
    'XehSzkESRzq@dNGKuVlNC$w&`>%Ca&ZOafu)FQP_vn*r=imOi2<m$wFB|DH#Tb#uPMIRGj@-'
    'd@JzSs$Dle<oxY=7w_?S!Uk5uKvY!LGs@=iSbqSI=Luj;EH62S(u$M@7nx2iQXbq;d2mDJ)P`V?Q(Mr!l`_61VD_JR`tFb3x%<<f'
    '-+BLi`&+Z+i69>s1JwE`$BXV4b+xaO<=}m@SMOnv*o_vjG6FgxmK&0x1+Qca7A)lNwE0?;hk<uJr^wB@3nhr{EHyn;sTsSJ4F0M@'
    '8F+%~c0oY}PgUUc!7io++yRKSUgq~r3@TukXtgmd9Tq^#NfkE+c9GN%&06njt3%OY^pF7wrUSmIP=FH*A=0^mKkPyxkXjGVA6r{H'
    'ZBJ|>Z8iiL+dvrD#)*|&9AqRm5ojR~@sl#qsZGi;KW{Q2UZaNMDjk65$Ol01=mx+dA8yJbYdQ#8fLIfoB2|o^BklQ^_MDs9%KMI7'
    'j!Ku)=Lo`|xNz>`N;LCuwEV55)2CNXo%h1sSbJ1TqN=|)@eM83r&mxvJYkDJK?~Sf-'
    'V#fnoo2Pus#hav2?<3aM06oAUR<tps#hzWn)!CU1+T4FXdN(LiIvl8pt-YI*?`_k{Xl&I9%`7cU>jfEK_5r`Wv_CnYc;)7Z&V{pe'
    'q+AJusP<Nc+YBKTJPd4G+&C9JV7IjdSkxP?MqgBxTZ&ru6={XMnwKlu9~!wMui6LxM=_J7U>tTy>ASopI|5~pS$nA-'
    'A%6$>&UsPunNn!6to7lsZHc#gKsv`!?Mc_=lAl%an*UcNFW@zF?3HwWojaulsq7n2AOVar(?53TXLq!s9_R2JP+fTe8@tr4op|Gj'
    'yUO0*dAn4WQ=!=hGr8~MOk4?yqB6`ts3EZ5g!}T*#h$%MR!Pk8$ivIV%?Pvyh(hnMX6k-'
    'ePDBXud>}%c1>xNmT`!fqlTj{Gv6TOmsw1&P=Z<EmMSE-fv4PJ*~nKYNQK1|Fdf$`8(YyK(9RNc4hnaOmF+iCJe%UzS0n0+QxZUL'
    'lJ7<S`4pz9U2E6jv-8`fT2rpx#&9+`yauPWXC2BUw*H-'
    '$UMGC1lclx8VhIx^QXmwvnQO<Uni6Q_$b+|Bz7P*^o@1z9_3q~{TDMhG6xT2k8f>z~px0|0rgf}N$7=W^=f-6c3+2a@()wJ`g!I-'
    '`jAHBQVMm9M!iif5330yZ$vCIvgQET7XnqE4abZ1<spciJzevDg=-V^Ukp$+7m}<EzUfzhphHnC<2{pEBrZg4QSe31<=~pn!^-'
    'L5UD1*)lC7N=G>5_<YUzn1eQ<OOr22Q3j@)S)GVQHd=atVoGe6BBTn6>q5@t0A04h!MBT911Pfd(5awJ!XCI3Q#j*MK&b+U@gbEI'
    '3!|B6BSol7l>rheQ@_eZ`Uih9qf%ctZ)}0gXLcZ9Y`%ou@sU(PY|ywK<`B@~t@eqOFJgMmy$a7oF}@!jFhJ2xc#5017zg`l7Kw2F'
    'dXcjDfc#Z0h)`gh4V8Yf=(A>WYh_A=v^JK}JL(d57SQP!kOD6+4q@jx*bpYhDidpKzTLXcXf46Fc3AgHlelO9EGxw#9!J#x{zFCY'
    '0s0S0NKrdllEzrkkp&zms*fcX4Gg8mgi(Mqz0DjBAMjvueq=Vb1uCCX4uBiwQ!Z+s$sPR~nw`oxni-'
    'mZD;malc&e#e*&Wm4+G&%^$mYic>~LRd0if#b=8=l2zYuk+J%fRbQ2&9seaKBwd<jfQpM{z>;$>0}dC-fZ-'
    's$4TFogVaU>1^>><EP0Rson9&AKX@3&_Pn_IJnEB*@izq;6&z<?^$y4y}nKP$g;CFrAq4|sO(7YZkY*B#4!gtS2EzJJ&@rV7ur;R'
    '>*KM&vGr@o=r-'
    'r^n$eromfy)b=|AEb!^UT*hh7mnjm92pq&7x88s8##0Odlw!pl#AsuU=~S0`o0fJ&Ce|qr)H+h#VI`d3jBEUrz5r(Wb}D{%s$Vj^'
    '?ClN`aD0d&vULm&kyc1lI7cDj`O$E#`)Wa>~l$u^S8$v=Wh=l=WmZW&fiWO=OgL!{J=h^j&oL@A3ia4eBqxTIzDQjwR%>cA3h;J*'
    'nOV1`#hc6=hAV&ERujy`waiH`>YVl>@%>!SbdiD5`C5*4&7%7XcXR7hz;uVw-'
    '(0hGu3nTnLZq%&*h@%GXWaC&rmJ1&+}vUc|NVr^GDU^`GI|&bM<-'
    'N(dWu`cc*ztb^AL@3$x!jeY{v)(mT$D9DR>Jh*pgH76FWJ8V$O$wd2Rjx=?G@T68>N(qQS4^A}G)B*mJ7G|IqhC=4LO{2|FOpFxK'
    'CFP98+4l>LSNd`f#2M@^&4`y(~gNG+Wxu778#SIS*$qf%4k{ce(;D#@Y3>n<;;E>#~d`NCs&ftb+2N|YEBg1q-'
    'K^lu2mWSkq<wJ7Aat1eiS!BrIhUFo-'
    ';lv@i;Y0>EoN$m~W;8O)6cnVfxZ%VgG8|uka>vK#2CaUA4BEG&;D+Pb+~ClNH57*6hJ{1QhJ_5-uyACPVqsj_urQ=-'
    'SUAL_(CRy7!@`kGiiJUwB26|dBql{8rofp~D<>8f{<(B^Sy!D-J(TSIsfSjyo}2ZouA3jVzE>LU%a!AoYRws~`;AM<-'
    'k(wmlY}+mM9@*l>ihisczuuSIr<)dJbd2~)`-KdqcC9H%VUmvIcwa@>3yFavhQVu;CSO+9%9_fV~%?{Yut~l?+9zWaW4-'
    's?$cwA`*ha0Pp9{NZpgk*D+I?I_vs<VeR|AspUxWhBkMcD8gJaEhZy&nF~@x-Yusnj`#wKp-'
    ')9tp<Bj`FR^J!qzH@rz#PQ=JbzG}t^;-LKIPtClO7C(p(PdRFX$_mvE&AU*K0Dsgji~6b>5DH%aCjpiS^dU4c~f{N&(-'
    'f3x6F>ukK6J2)Q-;|S;yxGcHDiOF+W7d=b%h+oQ|uCiH@r;hwiw7l-'
    '_aYnTDvB+40$NJ3gD*@!2Em`0U`0&$v21J4DClW|ziebyd+Z;!8)w>I%}xBfgYmb+K=ov5Xmqv}|P<wuafe&J1JFSsqc!#Rv?b!2'
    'IDTFrQ9=`7e<I&dvM$a1@w390lgmDKPhCQoyxupBs(>vxlR=Y&r#Izf20uI4CeXEDxMNK6?lj5Vai~AiiXFA2V7G?7sjsDg#h8Tc'
    'w@R)%oe=@wRcQo=crq9|vz`W(IBJ0M>}oPe&oE@ALD^V{YS?v$k<Z*LQ?9qTJI_$m;vt?09{T>pA)!e>{BO5!Q$ducMIF_t`P~KA'
    'Y9|*(2=x?4Z8SIQu?3pzmVOR~%;xTTI=;79CxlPgtsEGAvaZpi!o|s%G@Jx6z3A?4bUZXV0EHqxJa0@~LE(#Y+j8s(D<`?z9Hd&~'
    'A^<mGmA18p&NdG@~4}6qHepBs9!YJ3T*Mr{^;|J^v+kIytT9GditUdv<w&k3&WoW>F_G#Nz#cuFj-)b-'
    'ExxjKt5}ZfYOr$LQmHN+0LHj6OOTcz!@1=f>#cTuLA3zLY*D`E_paIL?nTj`JzwIDhy)&W|&W^8?0levEOPPZ`HAp^wgSO!SdF@-'
    'Mfv-NVJX*@xz}j^f?>hrV^@v}0j4K8Z$Tb*s<vwbkY6vespVOS0ptCAq{(c%$^6>kR7t?BTjU>+b&S5qE!fQ1_D>71tTi{Zp{RTs'
    '~bIp8zociv;n9qai{`!*vug$XbK=U}pMogopvyyr4cD6(M4X>4Zog63JSF2mxD=?=54zx{FJPpoR&>CW-'
    'm=Xy{V3Q6EWG=vDXD^q`*{%Ok>snhm^cgn>Wlg0G0@2t)(j)eBd9bg{XI7n@yIjOv@7585Ss?TNe0au_f)#hQN8DG{+$HUco@Bi$'
    '}`wZoxg1lBV81YO*YyP%%<`gUMn*bP)P6zHrgiVCp>T`qJ+9#!yH1p|qo@<i^Ts`0>xY9gFUh(S<g!+X)Lg0^P{O&L^9P}%HPPQN'
    'j!JrgNH{1d2%FrkL1V&1iYW5ehlnTz2Ig@_50WC>)~#J_<NB}T7cOuDszLwSTriUo=a@*$wOF(FLCMy=AVO>Nb#cl|&M9TWN(FUA'
    'ijYE0<U7eCM<#)R1sPc<ZrIk%P%WO$iy^Pb%#u6t9|WNF&dKWdYFZO_AVaZgA6o<Ivv6Q<M)C=i9o2vfZ)Q=)HrKoJ`?gU)-'
    '$b|o3%Q4G@FVrlwVD#phU<3;S)F%xYgB#w@_AsyG`{N>0VVjlB7$DEptdh{6uDNL1EMzoo5NZAlLqApXSC}%X}d~#|rk~u3nPFSK'
    '_-+E9SoftwUt_2ER`4AXf7p8JupvAh;OKAdsE#N39p^THwKXbAvjH|AK;DkO-20iu-1waV2fHz^Bb3tTl=+yAiKC)i7a-'
    '|kEYgfgvU{GI-TWtteeK@hGxYnA&1Xi(v8xiIW6%B%~Zev()0~jF_#K2^(E=*kEojK2mEMf?pz(O18xF+>`y^i51qiVfl2gv5)Em'
    '+j3$pRGNxTf)|%6gX`a#2Lw5qWtEcUSO5c7saQg}ojV)$A{YJ8QK$k}~#_vNcd12AQv+()BhIS-'
    'h{IRPYLzcR>;|l_D~jdCFJ?9KqT(8kD0je7p;DqJVwt;@nfY_C$kPI;*2-Q%x#!@hfP7T?j3qporpru)C*4>K5FYImsz-'
    'f)2_o;0Glb+=Lw9$X!VUB281u50nfED29As7`lu|l-DE$mlo0@QIOtCh?>MmLR23`X-'
    'lAR%nPH6QNrhx7I{PHI4Z@TWetOyavD1Y7hvrdk4rs}@9Q84`FDOiR+CZ7g;<iKqsN`de<g$^1Y_E^dY)a5l+LkQ7LeRR-'
    'D<`RXu#jhxM>!nn_olA!tH>j$6B*tnS5vUpI)0O5~xU^W#&ke;jFid$T#}b1Tn0INa=02BPt)#-'
    '^oqC0Iv$WEzY9SMuO#qo@|MZ3g#d3!r??X{mmOWSOfqoRDT!8eX9nrx)kpoiv+c67*eLSrE-'
    '!uB)aNJ;9vEJlk6bVuXgH4GM2j4o$a>B4y|J8RJtq%#c~*6sAKGQ8CQ=kXoV5yJP@e~f-'
    'b6VsNhLlC;i8oR>lF0#ziSsa`{B(H@nxH8x+?HnV{J+aw1>>&<-0F)EnXsGjX%mC3En^5X1vT6z*z3^T{Ar-'
    '1>Iwir#pPTx!#1rmK2$v(|}PU9~pkQo<e@`U38j7jd(!W`_|3P|LelZ^R3MQAlM~SftfPWn7cskI`Nn>pR1u(-'
    '#Hf7{e%fYi6Pdt&8327N=7irhnU&$6J)YI*mAa)pWt9cI#QB<X~gIvA^B*OVeogz@ykw8K2N(R4U;U8bC@#cq*gg?Qwj-yV(o)fM'
    '>n)_<&BlbNDdr@A3M=SmO$2WSOzF=d6D7wo?UL=8#gQx#J7|q#8uE&yHX5)>`{b8|wJC(5)x6wM5%TPg){2{w+6m@f+GKYYoNQ<o'
    'G4+TH~MEPI=N;%s4J4W+%b~9H8sDvlY3MEjcKa58Oqq?wNZrJ!2c@1#zs(dq3EXvD_1bYqp;{x&cNBGlE_QDh{gH<2XZnrf$6)F+'
    'T&4Q~~89imN#?8wJT6d3hrMXt?VyZJ^M?bN)6=uMG<Ocnntq;C22sb*j?5v{SiM^A}I7d~@mIsSDB4^76{r3(={i(+^!-'
    'dT0eEz_}XCM6!NX+VuiPBra?qh>O4(Q%jdH^8O+PDvppmy({?X<OzS#MSY6hF9N0ci#j<2|GQHc(bg&Y2S2|VcN<?DRD#cs3iWzX'
    'jzQorbI`vjRQDYH{yIi1?R0Cskk?JBAi`>61cq9zJ+*|9>S6+|h_x0zU;2I>)2&cQrm1C)T#g=bEsl)l@9CVV_&|(TD7s~KBeZ&z'
    '8sjxYu24fOA4DW=*hobkOt06qYB}>JCK+c!MgLTBSQA#$WH`m3LKG6A<buss2kkH_w47l$j+t^#u6Uxhh+t_2wv**oB@eHKqP*zI'
    '6V#Gw6GN@3XAL5)6j}6{FkAcX)CKt+nxvhLXe(LrH0BJKrBI}Rtc1TaY9^wET!j+1=Ud>Zc?FN!RKi~{dje0NDe#MD2R-'
    'QXf?mj(U}i!QZOf4~7k<%`RVcLPg{lz!R&fW7F?S4(G2PZeqkNJC+FVOcFMD2PcExk{#Y5!1HO&l0zm0?>qNG~UVbzRKGRUlDoct'
    '@ObvG()kh`r8tj*P^+u+q}kz&qTnO)h0Vkp@HO1FmFs9p;hKL<SwKw9L7)U4$gq+v2)T5#xZtUjX(=Rfw?F*B$f7qYW>TG99`wJy'
    'c_v@)vcJ*EV3DLFxn9UT^&l*z=W%b-'
    '&(!e2gd!gelgpaGYXibU&Z$kW;kRKQU~r!rN2PDNMg)}V3$AOJ8ed1D~*Pt**eO7j4k?`RAP!Z4uO3vfeKOQc)Z)7@_RqFK=-'
    '$6j9ac55p2pEMCr>bm>GQaKZ#zqE3G>Y?RFU^j6cEo79!y?dFG#kh8;jS9xBw5W)|juQikf6$P9)mvQzB-'
    'Z#5(ODb9{FaWWY?Hh0#8NN<BU_N8WAKV-{9?0?A5TybZfS@yP&C5^h`ojMzj)!BQwwS|bbb>_Y=-'
    '5xCQ5lPbmuq(8oGKN=gA4JRx`$j8w%1=?H*>JWaGv_$tc?K<dJPMCX;b5^6|*gjPc_X*^-'
    '*VNK>ac?ecNZ?8UU#uGxF;{8DuG;)AD7E=Lcqd@p(sK7X-O85;E3JL{k;(n>RMW*=2D@5_`5d0M2e-?+Tf+={xu8(z5OO_ja-'
    '==+rTOqndTw436%m<;PN&D{bS*WtRB^0Vj#B$}vpKG0g$)?IqbvG~2!y0=*OCbfdGeE|`h3^Nm^a|^g4x~36zGe3weMPW))nZ}XY'
    ';UaH4X=69sZe7YMbAK7HsqXDI+6T0C*YlOZfZ|MJIPFLzFc6DUqrP45rRQ=bb&`w1a><3!9>Px#gd$h8UQFA<3JQQ~vkgiOe^1@b'
    '>N#=;>}&%x_?T~yFVrSNc1P3sh2dAT9B4<vz>fn5D{mTjXora#!~|i*)(ZF~FB7@B3p#hCT&-T+tblsv)6*4xLemGk-'
    '*C=3N{yC;dT!<HnRBplK6@6$l>)e3tBabdvC&Z4u54sgAU6%8&qO~!xktO-^qQKT#{>{NC#6?b1}m#=_F>9sl&o4-'
    'C3d*Vs6?hOvl1OmbhBzn{}Q8`@XpArCmcA;in<?GdR@&=!=h=c+smXUI&TD}@`Bz)w$x=+Qw}diV`$LJsznArvkJMxWK<#hUoc(N'
    's%+|Zne>{5Wy9>C=~b7-'
    '<GQFd@D|=|iMlLbf>|Bm*l3y6m}c4x%2d63y$hR3F`xV;o}qqBZGL~@Q6U~0%9!Raf9vGwmGdj&gFFaMHm*!pOkhpQItuGDSX7AZ'
    '<BswfCUnt3P3k-98|FDdP$~2s#f=3aC{26$J#A%*i&L(SBUzLNEkSDSAi?d&C{*!ufL2F;afpReAZ6ea#8yY&M8xQ}$om-'
    '^*3wlG195Vu$~-'
    'eMdnipYy`<&y+SJvnSEoP)+@9L$G+3QNE?#C^D0+nAZppUjo~Sgg)VGe63#CHQ%blt>cdmWiyZCiaOasrK%t<usn+jt-'
    'n~_r`Ke_3D-P^Tvsy**Pq|LEim-'
    'O7rk7Jf)lCwtMp(G%YZV3=}&>v`KMmv)YD`%X|X3<FBqYPLKn3B0x5tmx0v#g%PI~Wi@pE!#YAnergh8crDYBnnihK?;(2-'
    'p~vgeJ4!z=&z-'
    '<g*~r%y9z}42H#q0;TyU+5aU^X&nu55)!nSI7?>jfbIWc|E<JG;(X;{YjtSQIEUxxBS%?P<W|tZcs!hW7wNdF+y3n!3>SCjt*%|`'
    'b<mPY4mmN)8z;;|Fgx!hg$06rY=}^XXM+xhDkQ*AJ~KM=(7koYA1INDN{2>u(ilkenaVg$r8}*bCS&bGIoFaPPMiF5XU<&k6Q@n_'
    'Yc}&Qx~%+xabCbhvJM;aDW_I+S|(c@<FrjbQj=iDl%Tw5U8yz^IxmJvawhhyhVgsXuT<5h>5AUZ3gGhSiPN-GI=%GB3Y`X8z1cgQ'
    ')g1eP8D>bU&Z*o_Stexe0u*i3*U@7HW-'
    '^R%ry*PtD5)H2>E!=I`F)0US`^Glxv%0xYXB<3H0NDPLshHBd>dyJbS7S=&+bIu*hHmKH#2(UOHc}|H1yKPjHsSSz?j?740o=1L('
    'Ix2v@nkNW9i{>4vCrHoJinlN5pxYa<1H3DQAlVI+jcf<v6CJqc_np`uE(@=@VxjIe+1tHZ_f2QK|DMA3Cis9xOv;E~*4BEE37?tB'
    'Y3GB4eFxago#`Eov|lnW!aurI8{*RE^{KN`aAwi(Ub(;^~!0(`C3Dj>h##H%y-'
    '6j+4}QaER>IFpV<`fp4yHh`v|`WzK1*+Y||%i6qWA6umC_kik~Bw{f}F)pBIz#3!+dvC`C;<B)Jm?Bc0Hs<5($Vh9<fky)lR6V0&'
    'qoE%c|F*CKc0>J;e6KoslJ4H#(+9}9Vpgo#sL>3^LitMGe$ja8|bid#9ca^yr%dXea2M|vo7mEwm_NI#P-'
    '&9(Wug%TQPS1La#Ti+$DE=F!hHrR`;cCh{A#FgZx)^({55jFibV1#3!B2H{KaYOd{tf9=F%Dz5tFw5$g&d<mWbf^2*zE0g@NgrL$'
    '=U1O2u6dL)j9@FXHE38O=V1>lWHtA8f!}9Jn@HI0S#X4b%otMf(4{eZ`R}$1O3Vbp1vgy%OC4JhD()lW#!r-6;_^!>T8`(%Z-'
    '`vnBjZD^$YD*+Zuz_MiVDRi4FQq6GX>n$HqpJ<Xr>zLIRYyqgf+|-Z%{<l2`9!fTt$WFiH<PzjZT)O96_-'
    ';^j&=S|^)?n7IU^Kvx}Vl&es@Y1Vp;*2WM5D2AvFG@WvZ%!EV+AOI4=9@V_=Z4M&3jdGC+E0JwWbXCss%7zwIHa>!&x&1ckn{hou'
    'F!^6~>=sp*k{cL;9Ci@Dopspa`WMfg4DZRU{>wdUllgo6pi$XguU5QmZ;`+FlgZKHbbo4a0${>Roz@O?7H^nL`Us|;NccOjgDF@W'
    '^#&uO$duQ?XG4wan0q>r*f0l^fLzSu3BkvIG#_{!XIovg(Wq6LwzNvD31U&#r@n8U;E^a0q6BSbk+PXdt6<jw-'
    ')37ptVDFX$pcyafYl2(E_e87(^LiFQ=#7F-A;~H$DDZ8XzpyoD`*2=KnwnTQ-'
    '#Q8MT5v2m+b+k_Ch>(&Zy>3`oj<8rho4)L0v4Czq{wVhm*!GCafe(yMp&2Y#$?0_iKt5VA*ny$Cj7h3sb&bfp5e;TV8Ml$t4=gyW'
    'OCo*gXTp*wt2NOC(*-LC;o5mf==5%eDgB(s=I;JBA%lrP6L1ZTcIkC?=1`vcl0|2+-'
    'YHZ%DvU62{zX*J_<?@VRblV+#rw&~kyp6<pv4(U7a9R$FG2$4XV?i|j^Z8<#5eS}OkRb>a0|uyt*1frt~gZ?i#5DaCLL7tft?Pza'
    'Ny!mfbsJmO=TbxV8>v~hRt0@9gAK*%S%CklF0Q14TA3C?)^tzNHvPM9nO6B6@A^=7>nMIfOt**)El+7ag>fk1`z1i1qezP+40ooA'
    'oEt|F9zfD(#-'
    't*?@rHYxdQ!eQC^P7R0jSM`EcckY2P&5V!{s<Q1<77)2O0su*LnAkDVmK*i>R+fuolI=xa?f{sfwt;r1UPF0*+60PZrI7MvtC>?Q'
    'luVg!0y8*CK-%cR=Be9l;3HqE-f3Q`b?Te-8lEJvhg&XFDkmTbK*~6hgz|U=ZA(BNC=7G0Uc(oKWqSN}rK1-'
    'W(D70l8l>cO6ZTH&Ss*^=5}(gvrtELQYSzHdyL<T{QRG_}E}Z42q3{Mwc$`OwP(Fy3E8X7N7KUKOQVLE)_YB)KICi1)u2O+Uq<o@'
    'tL=OBDb4iz#6=IR?TJLg89#AS>+n!Qn`4&^^2ht(lF>i%8yMvVH!~+>11L5XH_I80mDE`fxM;v0EQ$`NhF_7`u7F|!k;$4+i7+gf'
    '5UOwYSo%{5LbYYV#3VdY|TTt^Uw5AF=<>8@A%8`eZIaH)zOCGZyQvP5`@hi5`+W%dy(j|ngcn`UF#ULBQNf2+(35~^<YPxD)c@&!'
    ';Yf(bBbUL`&y~i80DBC8|I$ayk<Mac!fpn<3h=A_s@p}?JyGhE3UdO9uCJK8aV9oTdxrseO(_-'
    '1tD3++`7@DNxXqL8UUI*qQ7Mzw<Wq9<(b&083d<Oz{B5FW}n0?$4gv|@#cAEo~(0eB@=Hw05VCBp=6S|T6<W#J>hV;q_CY5?cKph'
    'LThS^>xm-19enI#sr#a@VD|Dlx&KEYC80+z0-%{CgEg|BFK(}s{95s$NH&L<FIXIc{xIvE>;2U9H-'
    '0X=qxIAfz4hdL>9`w1Vqzqkt<*k85bJ1oUr+eqmN%uvMu@LFRuC)hrHso{$?{9ad?%&92O7{-'
    'ZgBC7H+z8wew=N7>UbSGcb(jxvG2}L<g$xkzhbNM}QR}|j!mBEbMc<5#9Vl2u_E&3e#$bm|#2k~(z(g`J*Zb*vpUnQO}4xiTag@9'
    '`)D`&FmS@DT(jHLp=vmUgLHPN|?ZZ~4c1RV}5`Hrf>$1B23D9oj<QLDGpZq&S0u|uF&Nc=Si9ATNKATdRI^V0=UjXqDq6jB(_FfX'
    ';+=lOjW^4&(O7j0MC2J(byvJRDPpn}ZC0=>0VDpC0jzOScT9%RHQSK0NQE?RKAFlDQ01>>Poo_3+OP;1b5sm=PB)`q%gPMsBHH-'
    'J-mjuDXLB(Qi1wc8zziL6%A;1gV{Y!(r%qEZ)3kOAXI$$)g4eLXJl{YpE7#P}7pbtfYD5$%2)gTz%elc^=_AqlCqCJ{yxY)w>L3-'
    'K|rNj0(P4l@ggzQVWnYQ0@c8wb5e73rHGfnLHK_;0j3XfW$(77sp$<N2HrpT=6KqycM?MGwuuITVGWqE>>I4e~k?0X3`wB;qyQ=^'
    'Hv4P^{Ohb+T~8b;&bt>EfGoe>SUq#0uRRyusFtxKnhbR#ZCQH;iaD>W3#5D@{%=8c_i)-&-'
    '~&s=y8E>OSAf5;h~ve#DA{5Z~(BpeU^ZW5q8G|0%9)#9)eRYr&M_mt?>pfho*V^je!?wD|MMB?18TsMA}AN_Lg_1M_5RJ$7W&aIn'
    '6!=+!>gn_Fn1GA3te436{>7iK7Q>TkiiO>;L^E=cx&XQ#F^l5WwWc%zqbSBMg+unaHiM45zCcmiR=*a)|5=Bg^LT~e4hzNA3W`a6'
    'sm>+Cd}*~^+NLC1`>)Frak6z%s~J(xd9`C0`L)6V#g8^uPgmr;VP@2Q`8iIr$%tyY^bbluAX3Q2qimC+Zw*r@vtVwa&91-'
    'Kl&pwKixcJR^1vQv8;8adQpwkys0#@3MxXWUp;DTT8tWNscZ4DglCC74d|SDZ7Su7H}*#*^8^I8xD&{<_re`bH!~cc_W(9F>ocxA'
    '>=Fna?{8Kw!AdolnkLifzn|*2b2>V5jg!qK4F*-'
    'F42nD`~qTQL8&rqmKIK=Eefxl4C5TBVre%izc)a?a_u+l#C~<n|gAW7*g<4eiq}kUF%hND<9h%_$H59l#<h(<EXZh-'
    'g{Rs<El?~kfiO4lwQ~n)oN{w0d`GlR*Xoz24cK{4(cyKiDFNVV8@hNO|z<_Kejp3wAS?uF1T=+ZKXgfR2f5}M^LTQ(6O6MK>_(Sh'
    'rU8(Y76>a>u4sSo^X9pm(CUWB{Q&uOO8P{HYP(cj3@&|QF4k)4nR-'
    '{v?yr@kiy2eTBaf0Y+X$R7smgdurX%FHUl<3Ay$}#Z_pDC6(E#P<j%p5^(Gcgs2FKCB65DEfmFR7@nYi}&aAAR;mvW5QmgZFk}%w'
    '%h$|%SY6v*6exNrFp7AI=z5D~AxYwS*^9franG8#wt5iZ4z;SThoQV-'
    '}PlzX6Is*o5k^S`~Bk%yiKDn|E`p(zo7=*iWF!qwCDvoW+xD9XaG#XxR*QVv(v0d)sUVb=~6f4M;*AHB%m?IiDsCf!;6Db8_Zd{c'
    'm*OG(uL_(`c4EPf+ox=r)W>Nt*l=aQ)wuDrjmQZ5OXA5vrswBkIz!{ykQe;f^xE^kVV=AYz40rNsrS4n=l&sLk3%0?H+NQI(W3YJ'
    'FtnRI9dw#28LOjWbtit+c#UV4vQ*6s7voxw{Gb4rh1`zs*?0wY$d<_NGW=>=4lF~C7YIZAYbWQ!-'
    'DgCl#im@A0^}iupIp}OzJa1Q;l}oza#x~EQp;s<{QKPc%SpBx^%~-'
    'i%pB731AR=(<D~KFURa{epvZsz)X?A$cR=P@05K3a2**Q50aYoS?<C=kh?x$ZwY@?S`xp;i1sAOXCBVb(LaSjUtcFRP-'
    'P$Q|b=5SLd<63C$1G>FhJK|4Kbw`+XOfP0pG2O;yv?@wxIdxnot4!=bg4ahH*AFvbLk*QZoperhlff3;ID8luGojSDz=*;zA%Lkz'
    'sLh3qfsg<aDu{74SH9$cv^<qW%^-mj>~cX_;G$FFtLC53>r}KTWOVhU)_@f=NA)I49-'
    'iLOGqHCuaeSW>Fee#S{#dD4RPxU<@kWN4+@&KA&6sN51JTbHlOjSw?DZNL1P@!Ji1=!{5%hv)<h*|n6eq^;1vqTGQg2f3mNd)_d-'
    'ZVW4l%$(cHa;)iGFKaD?E)8M+g+0lEci4KA{9pMvo#fM3*V_<~1OOn=1iH<z9jlcdpf<DD_4-e7Yw>2hdd5;o-'
    'VV_4cN)sa<MsZx<^F^_6yLfE*rZHE_$(+)@r3`e8#rpMmkcur!Ms?ZMl$q2(1XE+PcJVTW*>`I&BZ8<$}z-'
    'MPe9bny7aI6blL;mM04h&!(|e3T>MaUzQcRHu^yHnSlNVYGp9mK4C4tMEXqT3ZKYYok_mZ-Eo@nr<SfZRv$`7gwU0ha*fzcY5X2c'
    '{lf1hmFZaM<St;dH@9~y<W$dIf1X^>j$NxX=RcAOj=?OJ?LLrizP$lt8d1iGA6s#qeJr@Uq}rdrZ341E={;DuJ;<tKi&+H*Kk>8B'
    'X)FQ1j~$cA2>bgf<*v%{AG0^c{*w1PnB%+H3nmuXft)(N4qL@c1rZWcCB3p63`MdT{K0-F#XYbVjPV-'
    'H$mpaNK{T9SEr#8Um=b+d{KP(o`B5f<|d!8&`9DJ!%+(_Q%wK#0I4Nv8r(OHx<1p-'
    'K|ljJr+p>`<1C9oYBfg_Qg#}>Q`j#KhO7J*Qa87QM-x4#)268tf_7Nz-2Yv|IG`D|k|XZrCrjQa4I4v%?IkK#Yve2<c6=o-P-LA-'
    'vW?5&J;=~YwL5%{A}z*z0u#nPL(~FBC2v}R^QMh=sL7O^@O0|rK*Y5m5;E*s#~6vzblt$M@3;ioN4HYc>CU_Nl~H+PaU7=BbcZy?'
    '7UWE5QK%%@3z|cR8b)m8lxjpkrFcTZPL@$NmC7WWS{+Mi(}ng|)a>S!(118w_yQ@ECa{OH!Np!W4tb@zlzFJ+sOb9x$1$m-'
    '$>VAAC6+D69iVIriHubotL7432VITr)ob3}Km6?AKb|^x@!9^%FZN&h;O?*gwg1wq{r6tjzwvV59o%~R;MTkSr`|kx<>&nmp1Jev'
    '@B7cc)4%!b!N+g=foY5?nH)2W*Z%P6{N_)0{_<PCXeW{KO2vg@djJ+kZ8RC1^}bN<;UHT*zDh=$O4ygq6pK=BTCT^|KH?|@A<g2X'
    'dCBtE1J%!Mqf1x)$c0bH@m^<>o^t-Z-<!I3d+Oe*AMhtYs?y+Zq+&aiTMaeaMer*j{v9y#3BN-'
    '8Gkle#hv^{9xW)tFtjqF>6USe@^WNY4zj=1eE6?;lcxnH&zxJPby8q#yd6Mqm{Pq5;AKdx)54Uf9>dkulfBe<wpS%DQdH>yCivn-'
    '_1<Jt7JMVwE|J;x9&3`_*|JH90KK-'
    '|YTW{{)c$J~s6KpQIFpQwQJH0p)dgO?NA3(x{Qb*sKEo)6oRy3`*hPISq1+poVvIVm|B~xpNeJ6%b=-8T-'
    'QPA?oAEHLWi++SUhSrd%mX&c>5HT(+R{+V$$b$d<<Nl2gJQ82(9z-'
    '7abpN%tnVo^h`yap6|KvyblG&W93ue#F_HR6M_a|?`Y`A^v>DwPY$-'
    'IC2*7N(X{r2FGfAn@G1MK0n$S1GY#Hy;eD8>Hz82L=Cwr&%RnG;Ze)9kon%_eY`%dTNNOnAqRB#;O1|EaOzOaQ{}<1#>ZyY7Abwl'
    'Z{P8G#MEorVS02P6mq3Pr!|J&?9=7+%=jt~bz)t5Df^VyE6Q+?<jM)`$wi7}P#eiXWQlV^Thq`iE1p9G7o~+?YFRI)pfz+_NRQHD'
    'qo*GL^|>z-7aiF6I(Yz<MAsDw^9q?W{>&_F8y1L}r`~Hpvdo&-'
    '#f$sP`rRkKp@_ozA#yk5x5BqX1B8Opj$Lq7MA4U)s8#_Wy$w=J-+r;e$6)y4{gZ`FZHD{UhXu#Jpj@n2lBkJ-'
    '#+tSD>Hkjhei)Jd7eQLTS~z`aPrsB<XK7)cL?=9D`P)>Nt*dUet;!7)P=ioNzch{wSM|q=uQivh@H;F=20rPx%Jda~*glE{{RST3'
    '4HguxV#qdfToyEn`YX>B*88l)d}zn=W}%C0n(;+}fdF`rVrCwvhqxfiNDtfhGx#frk#kMkJJMS6SzUcFQP8T4s`)1&#?1gb_5QAx'
    'A;e;b4AAO}O5SM}N3OyP+}Lq<qo?boT5MDFPwI>?ph`e46kIZG<aOy&=g!AYJW<0{6o@?N})!jrf?@Ja2255W=vW31P07gy59iTB'
    'GGe9qD(WNrSl4`TJE}V-'
    'sM}A4Y$(HOO6g=<zo15{@w7@$`_zvsv=6vm}XBs`*sg@nr3rgu#+SIEnkPFmsGc=!4BwV)YZS##d{`I{;2S1YS&2wo^`qbE6*(=L'
    'c%%TyOv;(ANg0976HR2)Wz}xfD4ND$jIsp!s632SAlL*tNL9#I42?b~3~LQA%;SMyEC=d{3>BcLypM#0iNdmq(c_T@Qq+TNMto$?'
    'Y2YFj`Z^d$9vcZ)Br^)xwN1mU@zjO*-8ZbKXsbLC409xJgoj4UHRi&TAlpsVloBqJ)I8hkbU}hV0&O$3hA5Q65WnxTa-!2tnd#-'
    'kc>O5`!HBa3mP<Ov@f<nZ&$dIN%+XMq_C;0|=w(FhGK6yL)MnCNqjgGmK_4nuarsrZdD|b)e=G!>F_=UOfq$m|CfegeV{DMj3M3k'
    ';YYyX?)g)&N;EFvP&CG*-Cz|dyL=2l6$Y4#}hy?n0vnSq$;`jHqlJe9tLO-BWn?d(<H`mDf_Y%2lv%Uqp$W&5-'
    '}(kGd88uVvDG;3?3JETp6U00XX~<#X!PBPC4OYEI&L(z|d~0Qfyy!ADBw?CjCW!Qq@{roGW^3W2MeIBw<FpZkpUrk03Y149ebWr!'
    'QUEbQokLI7ElDJ3Uwp{;D@Ud+^+i&p&y+|J=>~OCQ|+<n=r6|Dyk!KkdJAqyOo@_uu?@|D&h*<>#NgK;q%<vp4U&{|fx=-}-'
    'p})eq#y8wXFneel8`_CJ34^G}|0r({#+&3aR$&BmE3Lla7dOJTK<MbLPMkYhEKw5AEwLv?DDYJ)CzDd#59NLuRyDpE5UD7f!*cWP'
    'G-tH?+dCE7rZAV(lq%ifx}EJD9&x|W6@TcUMMGtZeF3N+dT3W5ATV*OI-aI}}^9@Ij8q}}KsiR{#p2Qf}sbxlDYf`5kFv<*`77{F'
    '<#s$H#HcHZ=Zg;?ac<P{EF3~ZeBZ&;as=mie%3n)zSyod;tZvKoF)rsNvF=H%|Zt@Hw%Mj#9k|DXw>6fit_j-'
    'r2S!bRT4pO)WDc%1V%{rF>R+m@KVkt^^YS~=!62uf)f=UbNmYs1`dMB{Kihj~NJLb~ywAMi(R<cFHSm9OVeRi`mL+&jG?kf&?)pn'
    'pZG^QprmKJmf4d^JepK&#xFIwyQQf&W+&_52RdmMiMVGu^Y?C8)#4zGg@p?~}Xh0M4P3x~Em3yIy@N?+o23GH6uQx4aL?ghth7%J'
    '?9b+g)*G<M)&<3x{|c_8V5mKDKaypeFlHg?`ZGiqhIsOe#L(<)75U4__x_dok@zSDpC-}=9K@6OxL-2L^x^>4m(=e_s(pS-gF?=P'
    'a;_Md)u@Wx;EfAa4B$1ndsPyTMeT?mKM2HiB5ars<cu5N*+2d#4752h>QQ5(ZVkbTV$=4{=>5Ff^k7Rx)<>8i>oJWw=lsgn0oGy4'
    '`cmZz9b*_Xo8LuLt76W8O7i}9yUo_;twdE(Scbm8P9D`zfVa4#8$Lc}y(-F^Dz-CzG=|JJW=e{{3|%*}&e{gE%tppW#2KimJ)2m5'
    'b6dHZiq@BjH%ci#K#?rZNIy#BA;R{y0B+_ol)5p!q^$2MC@HD!z-'
    '00}Ui9pOin*^>an1&1Qn<A%4WhX4>4;?mm~^6EdLVo#<kHB5LNs{PsZh(hY6JNC#b8NNM^6PTUmRud0Wk|!}%OghVC%{MV6b}dT3'
    'W-z;2s3cy2CgIX2eUeHkH+P3r;18*vCj#JS=-dNW4(nQ<WoH;~g&GOVQ89F=yqY@gFjHmTKN)y(KCVa6xPE&Bw`CSN%n$-'
    'OAJf*)Z218_l;+gq!j|vy`ouBi0A8U#^YER&K7IEOKimK4X)iZD_Xz*uJC1ojcE9ORB-_xRo@@KG|H(mBFIOr)l3un{6lL{R?AhF'
    'K*BgMg!qGrsAY{aT0A!s2M3EHWUAJJ1A!$vs#Dsy=(ZR%9s-'
    '^MA7c~Zd;bA;R)LK8(s1LjatJJzXFMim6>DB!kFZZ8+%gX_@{hxo(|M+){-'
    'mcc%UVeb;=Qa%D&8+LaHYV?s;h0r!$3#X(4U8VL*|7sqdE^34Ms2uG8^N4oFG0tR2;R5Yk@V#q2%f?sR{)27=2U*X6E&|=2+u<8L'
    'WSXLXxyuy4HAfh)LU4_9TL4Ju-'
    'h=<os15+S8$_9P`d__l`?2!=w;(u&V30azOCQ$WNpCCs0xe1CH&G6fxRdQ3Guo~I!7c54N53;2AF8&vuhQ0+SN*LaP-EE-'
    '96%%P70GtQaAoG-'
    '`X(Sewm&kG<(w4(^N<eCthT$mFA`OT0NfdGTj8o;KEFy6n{`DE<(=Jseb2V6M+sokbv?NZW3RMFwaG(z=#*|HBAwJomti;3i3vuI'
    'J}2`!;E4~Z&I8)Q6*5Qs%8fvt!L^8<8})A`-'
    '~l|meNB;Y@|2L+$=Z*jxkC$O$KP104qvrn@%4mY+H<jr=uXe(NJm&V7ksN>|9!3a2lG!spl?9r9f(xjHU+lYKTtNw%b5VgciWNMg'
    'xsnm>ik|Gz^ZoG8*G%N)n@|sl804Q|O|ZOKv-'
    '*=Kxu0)k&b6A$L>G5XTpS0|lTd{4TG{=@rM==UFxEj1M%*=8Y@>(fXyRS8LR^(JOk$+?w*}k&=ACWN)`H^pL`3*9WoTFZ!{Vs+K^'
    'ZqpVB*BFk5<gh?~DK}3j*^vT``?n~*^@|jboR+cYB=TAHwJ-Tx4{K+$?p{F~Y4%DXLG7%+b&F>w-'
    ';cgZs&_V)mDxK?5YrR)Nl{P7A$8I@mDh*?V7kr4<WhB{;f_V;Y#m}N>y;-'
    'eYvsO1ZmS6DDUafStciO3#9MLdmga<R{r#tt9`mVA+B*TG;&4Z>>tMLz$j1bHJKx!(o^M=Zx{|Hhfxgt`i7|O`;Wv!dWw?Iq#Wv{'
    'RCmp}^@tF3VQ?j_WogJdc&y_TH{EG#8zh$LVk2<E_<|0~qP?c0Kqw^k_$*Er*?N&swaPo%$r&{8F2<%S@E>f_#R$A=6?@}Gj1mR5'
    '?=b1P@hoVyTRJa<aVCA*sQQF{2n5hvQsuO+mwa<K@@xsh=e!xjyr{V^>(L1l73-'
    'c2TjH9!YOZuI<~HfRo+E^_<n8S9cG<nYZg1I+sg$bRB7_<$i3DV$H7T)qHH-qN}6@pxfW;g}VaXbRSS{|M<Eqkm``+xr-CR+`Kzm'
    '^xV;nF)>6fiF1PLxw^Sn>{CT`AwJy9-'
    '1){;~7_aJyfwhGC(yift~^aVcHS6SQdPsG$?nHFx$uqcvn0>$ivIxB1Jow1+>@N0ujn#LX-MXqWHDVwionZs4&7)5!1JAw|9CqO!'
    'IK5)@gU>q%onBX^l8e*R;|)m=N2_D6N&{@PNI_cAMhK_qtj2B-^k0-'
    '<|qq48vb@Hz?BFlMs!$klv20g*p^Y$8vui%|}ey$_8%{<UD3U>WCL;NPIrmSJOM$^#FOIQQx3N?ie=UyI%FW8Lh1P7f+r5qB-'
    'LtqEvFpp{28Dqw^P*63d3{wBrEBk;OZ7<t29>+p_FRms)CjL&@P8I-eu@_{z_dCr-Ty5a=|GO9Z^+#<^cpT!1z@*V|+dbkIn-'
    '`NY5p2?0C(v=vsxh%CocTp)|PC_R(>0DL423jz6>(s6V5QZT0jg(U9Qwe<`PsC>FNx-'
    '6IFt*o1)YTfA4#x`uRsbaK_>RAjWz=^%OI9>ME@`KzfErFj))nW4~Sync2A{}F;npZuUEPm136?c@75!bW~RLR9tOP|7F15#{dyb'
    'ik7Hm)LfbX7+>`&hc|`l1}}68yyzE8kqYc<MrQV&&13%PZ08rAJmkWGGPnVy9b)1bMX<a(0vXy%BUBu??v8M%Hmy2rQpEbMZv<(2'
    '5W(M<oOKNRw6Vc*rA)w=tA7k{bX@#VNJ}pp93RG%*w|Svowoavq1^%){>J6O?`g76;lkWdQn$1ax|3<-'
    '~c=*&jN2{=&*RvRm3kkamxpJb(V=>4%~-'
    '=c1FRA6+_i@`Ss6O)kiU_k_184taxTDM^v09+hozF)W`*3!U>&cNB(^6!|i^W<<_O5O)X`im9H>A%aWjBjzF0no<0qNONxG0&E;k'
    'Eg|C!Oxq-(I@u;+<JKF-jZ@6_frZ7&iD>22`IZ0uEqGKPQ&@IPrb2^kWfQX%9T|IlN%Ck6&KgRPn6sTWyJ;rEY*WP;yRX2`0zcLc'
    'I)Sb|q=H~aXlwTUfr@^&x)sqL2M_~xlRq6s87h4pcyXJf7>OFKZY0}Fsf6bg0<6PgsY8^-'
    '#C~7@Mmpf8zpKC7JGLupSV=UQUaP*q3^oT6M`y8St%pWPVGzKr#Q&~;v+f3|jUyBUjAW+^>zKvM+nb8tu%#~rx9v)EXA>BHrvtNl'
    'EsQH^@7?Hbw0C6tz8m(&<$7BdQGhR3I@PO{PR$LpQ`sH>bi20Q>RcaCNE;t0q>q-'
    'fIL;|3mv)9GmBRRJMkl{Io?&Qv<0xywc8GHO)XJA7AV;!irP{Rkc$H{-'
    'SfiGGME9kLP*eXOEI}2L|04vaEjxPG+qG=TF@V=)u~zRg2?T3`C8t76kN;~Yg5=C-M5Br^fkvM?ah7&-'
    'Uu?NSl43iouB#LjJo>~^(oc(4F1jB`uj5IlpBJWEk%yXWNrgnRizwzV8jS9DTRWYN8Z(j{Eq|0vG9mBYAUl}r<mnSD-'
    '~GQzx>ElREmw_`*wMy#z>y6QghiZ`dsnK>D1PZU%O65T?QG*Uu+93VAqJL@;7*)-'
    'Bw9Xm`kN;o8f$c~O<lcubqYaE?Q|NoCeDzm7+X2Qt8{L_{qlpji}|%LVo`-oF$oSe_V^!$sX+ZuIC<z~+WRNfjc^xxAF1BU6-'
    '(=<raulILox0t<2Z_8-'
    'W&!e7<Rh%moZs&vp0pg8+})KlYPigjMPz9_b*@|CI276VDfEA*Oiu(th83BQhCKir64oBlhZF&V!dKXF5Lv>N+~LqlsJKA6>!V*k'
    '`fCis+RStaSae1vM5Rs7$3m22Kxc6bRl-'
    'G;NMDD5@>QOG^`p1gFX2YVF{FfFgnvaq84!TYF7h$u1>37HEEEjwdyaOJ$r8H^ocW%oWF1m_k+-9@=3)_TWdSQu^CYP{K<z-'
    '>oqa1f@cQnANqb$wcf=>qWB_0DCub2O>kXC82_RPhB)I}3CZ@+**o!);4eHZE{O#2s9hOx_%0@UW!y5EFivd-'
    'H#g&MIWVuTSdN+w92`Ux>Y6e2a*12KYI=q0o?0A(h&dtt9VA&f@g~sNHB9H^KzOuTQ%`PM_~wkxF#JyRH%S8cdNrahTyEjf5TMIX'
    'xy0<viyqnqt<L5HaYIb=ObxVXCG^4-WS6dcaloZ)UneWh0jx)9F$~a=HgM$e5adhTEJT6s5T|ZgZb)ws)~ASI2`>z(Z?h-'
    'ZS#$*R7rA}YIn2jV0mU1*n5`qUYA*WqRu^88#Yk4vy~TVy?NUtW?{sUOlhycu?9|CeVbgYg<y>^~1bpVD_B;qEfQ+)>QQ#pon6S|'
    'RYXYjU6|6KE71-p~`6=c?{Jl5Io*<@a+Q}Jbe@bi*2>VBAFkD)sJqwOxr!dBG{*b#)mpX!^Id-LV45r$EqgZWO#xd*KCs|p30G1?'
    '7b0wG<`{-Yyq@VcHyHoXU&&QN2i7(xxAD4kYLkuYEdVb)|0*#I$ypfk^1$dM~I@^>}_YCa!0J+}7JVs5~!9|xss-sQiQ^|z$qu#W'
    'mBhi{c6$O3Zg`XeP60IyGdqmb7d@*d36h&C{I{oH%Oc=s0!5$jQB)syemo{V4Cm}gb=!n{+dU7pJ%p#t(pg3&&msslT#1PzF%VwW'
    'u%M&pJLFDN9++d~T)tx|VLlsyqiLxa7Eq6&i=6u{^EFL>XlOerCmx?SVZ}n5tvff0-'
    '&DOZI)8|Bj5Zb!iUxf7tqoX{)MhT%+B#NCz7mdUTov}XVVl3nB0k=wjE#bqOjPCQJt2LUQn5-'
    'uB9KEh%u`g#Y_G1{OW6<_+Dz6{mT`q@7x~tGIK@YPANY^aLe7tBu-'
    '5YC}E&qRhnJo{$%xb=1|ASUqT$GR(XiHQ<7RCKE6JBht{S*hcE5`cl_7HRRZxpY&E9qfMEg7Hiq?5uL4@-'
    'x3+)H)XbAldz9Vja`BBpUdqz!WFOPj$cdfWz;G*>zE%uI<){;8Q&<Ywg2YV)C5?>qrdY)OVN7V5~^?4(Q_fo396Zq`_p4?{GxvTT'
    'Ln(VK=R+}^-TXU~#9@Y2IxdI@37N!oD|C3UNj%UCp?HGYI^E{~o#jov$e!OGGj$y+XN<9Hx+mUv&k_Ky<EfdBB)czB`P-'
    'Pzcvku1{Xu6S#SUh$S$SXRXB;B~ZL-'
    ';?mJmPIsu!nj5he;@iLQQm4!f=KAO$*?j8_Mu;LDBi5G>V!ycE*#{IHy4?CavfqOr`f?`qc6^+cuobDeN~@6`H4X+Q>|BtG6Dx`4'
    '|VmJd1iFxL1Ej)2uJbZu8K@zEeg`TXkgycb^MKsgB(MrE8&qP1qPwqMMb%5hc1gF@Y7AST;92B<oc;e`zCDlf))YLFVgCz-_ac}r'
    '$B@*6=S7;mGgihWXI=D-wY3m#wWlJ6^M`Nx=nV>AyOza<kXI3CbN~5IT0&2X~)Nx@9z&q=C5IgVc77A!&7%G-'
    'uN;?gIY9C3llnQ$k3#th&$SWptmyf2l7RHpr%5;sBiJ5WAP&MHv9Nf@=y`&ERHH<-'
    'cTM`+rGi<Oy51AN$H+W<1uPwcT~3#f(feP!(<!!M~TsdC>=6cTsG0N^R;9~(bK)L_)N!Z@tOqsBL3YI8N3Moo<C{}gZOalP!N>IS'
    'zH=G-'
    'vIR0ui#xw>r&+5@_wUQ1ES;F^+*Lw>~&G?>MAcy@m}l_xp1pfzf^A;ui79>>(_*lBVp+h6)?EERu~4zfR`_Hq!xQj(=NFTY%MVcs'
    'DF%p{!_0T`gMgo!%Hf=T)5Ed{!<taErx;%SJ#Y~FWuTD(l&EDj$6$2uAqwJvoIgv_7QexKw98~0ur#YS;MV7f5VCe`RMQTHm4T+e'
    'B9l2KXho*QZ>D2SI}o~S0}~Zu57nZtqI7qC-'
    'C!o_e^}j_$6^W1|<Baop30mP(K8<h>ql=P8U@qyfv$M&EAV47HtYRhn3`3$E~KyvdLk>aYq%XhKVc)k|Qpqs&87=zv?oF82~$o*v'
    '>jU_!rNe4DZRU{>wdUllgn_V433gZhMRT#h+B%h9@7L)=nEQ(C71$K9(lL^23ClG}>1%RS)ux`z?jXTWIskHJaX}|5($fk!a#LP='
    'G{DDp<Y+6op&P0u~J*kQ%W83FbWQqqDNKkh5!*wsej9I%qBUo7u75sFTB#bO5j;pgoGa&v<zp!Z0Ax39yLpU=PB(yPDyM%YFy~uL'
    'AxeOTWFDqhbT?etJvF@`qKm27!d_3b2%FlYYgv6KI`WB4RHO(`-'
    'C^x^@+NwBB?D(=E_`zMF_|rOckABzak!7)_OD=uCVg`xd<d%wx}xL~^e5R2N*M0E%%9h9m!#(EL3rl4=B;u3|JH7&%D=7h+<(qwP'
    'u$sNRj@e&i%81j#OD+Djx}uI7^blf9pH@LK|W8rT%wPUekIR59*DqTw(mDHdziYSpgfG{s;vg!#d<T~0S*?yARNloV4m!&$LQFb!'
    'u~iq9mjWYB19-crKOW6RP3euVK}3Z?004Mtz-SW<xUxGx%BV#8`!gVWCsEhzx}dJQk!b=w#@$qJpF%Z#f{8v?<<$`4U=%<PKUiy)'
    'bxinY1*nrtf!{mb>9!x|}uILtz9)xv2lO}okoXax>AB7beL(=pw<A=KAvZfAF`T|wP$Dxv9Bm|8D|nu%EZtxR_dZbS>8b_!plhKz'
    'UNksw}3K+W!tn96vh-RS=ijvR?AkB&1B%boH+6p4`_CI4ei`-'
    'DH~SnFI$s6cTBWMaxELbc6J7**xEVamn`{Z~qkWk2cvI(EY5LD`>T!^#n41{{VbhM4%$HJhP{Tztw>sThO)r2w$y3`^}O+@*0*KI'
    'Lx2xR>XU#G#cEq|L|0-uCp)!tm#M|NqE-'
    'F(ZqlI&8X8_Au(yIP;mJ4;z_W5+P2Skf!uANU?yWn6J3!83I4CusRM1%+X}O@)WE7pp>GLTh0oQ%lKQ|3=px`c&zj>3e6FVnP7O2'
    'cvlznYX(U{t6w4zU-ioa21&yV0*AJ-&-afytM{O_H562LZBTL!dMD>Zti8+2S+*8$UdPgQJhArPYsoAQxVrgSj({Vi-'
    '*Kg!(o*C&c#%C|0mAny80%mirt5~0Gj(xb9+3T;zwW>E!QG$zdH?xW7rp+|H~P<h%yHENum9AW2e16R|MH7>p8b9Q`FHv^pB49Fv'
    'U7oGV`ADm*gl|BRGI#uC;EF4zXK>%Y2f?C-'
    '7d6M>qHdzR5R;$fgQG4AA&()<qjX3!gJOS*n!p;Zl3hcvP4VP$9N$OZg26}F}bUpFl-'
    '#wNoYnIJ9k{oMBpg5y2Y#<nY=7@KgPh`g1R)~v;~#reVog&)u>|Lu8i!XVmt}2A=EUtav&UPXw7yln%#&5Af5`4rZ7{S#@lDICQ2'
    'OfekSF8$$oF>ANt3X+@%5mT(#xkg<;yEuWLT3%VU^b=cj+~zxhG`7f<#-{PUg9p51@*EzFfiIT!bT`PAJf-'
    '@5zkP0YRX>IYoRkzsKrHGT8pk8p=gr8TUy9v;$AQz?KMv{93Rlt;AnX^Je}tXElDNyuw+5KrnR$m<((--'
    'rz<neiM}a7QZBRvYsdO1s}ii}vWDJaU1#u<1F&kFbLn1rN<hYm}HvIhiye(2V5yM3SW4J<+{hrEa@(v2MVhMhXV%xKbh-NO;wmXq'
    'cpt-?l7kSYfl%+KxEg;uSAXZp&V91qGyNrhr#Ly1XJ-'
    '{>F^Jo<S;&LIGZl%ODn|f>4`I>DwB|6}Pve9H2a)Kx5*Eo&d_^47KML<S-'
    'nvG2m<<98Ck$Ni^`!)i!Gw(<$&T!WuWVbO|O0mm;TAtt*0a5{SAyxAC$I6}NqVNcxJ1Bx?0_U;AH0kZZzz%#j8nTsfLz-'
    'zA{rCoCt}4ICN_Nps(^`+VoesTDC(u$1&{v5PLZfNv-eH<sFHw7NB4@~9Y;M9_GVtp(N>D!{1OX7;23R~ji|rCF$YZk`bIk_KkBd'
    'dR91u6U6%I!mTF{;>dWW7@C+OBKBV<-'
    '{9~!o&HXyV1gZ2gVPpZ`SbWiV_a7^KQDKNBQ^4a0f2Cq_{U57X?NX3S7=VCB8fM2<Dc^UEPQhf!=I}yZ4o56%R@qwZeA0b_tzVQ{'
    'rF8z&Ync;v6#e<QVE0GHSLu+m%NB`?W}ha*`>=bsGd7JQE>N08AG#oO-'
    'd0f2Q%zJpNhWWN3<xR@Nn*xsvCreC%s5hyrAXCE_*GmWVmGNsq`DpY`)P7Em97EBsCkcx(ekB+%Oy^DKFS+H18u;JoY5Xccz08@('
    '>iJX|E@<O2r58A(nM;@WdAo`Q6IyQn!GV^o5F@<k$M^LArm(-C=ra5Le1b$lod)q|4287FGHQtu!zE~-j>O_#lt{UZ)jNmXz-KyZ'
    ';0q~TBjC{ozvkdb$7j2O;D0_)g;r`L@r{JchtFN6a1P1SMTK_b+9&xnLvZnfksuGuYe2_R<Nv|dRc*TC<|`?q+WN~IRv@CLw%oz{'
    'l}q<TvEHbY54ewV1ouiYcW(<4#?#mB#lKq6cn=Db5g5r3bAhVRQwQPyjIlfQRH427jbRjxWceB|5|aAP+g;g@6TlIyT8(Zzy-'
    'L#MPv-cVi_gtXyzVWKVXhXD4r7%?!r*sSBn6I8^xb9A9&q9L`Lix<8*wUB|+KtB~dMB6|ImErNKBz#oRLLnSQgsnkvp>3`hvN<7z'
    '8z^Dv8ba4Y05}r~5F!wGm(V@ZYFEPuQ83(Bl#2y0S5-'
    '=cLT><CroW6L0n|fxylvEL4TVg|K#CKec2+OFCB4OS^2wN7fPJegv8GI<U9FNMQL5Gh+<f7!oXDB@G!uy7`oLhEky)IwKdZuoQU~'
    'Mq)3^6@l`ynQ8rK3$uMaGq*bt<Km2ta)q!yoWdMYK5%l1}^^F5~`q6dLa6irh^lsgG9n5P9T$xlpt6&7miKX3o}SNeZ?Y5&bX_TT'
    '(q|IM5I=YN$f1Qq-5|Lx%ExBD-'
    '?wg1kq`oDP1<J@G0_Vr`1`)GF2SV=#+Q<a@+y)^|i>%sTOyPtpZI#fUS?K@tn==E<rbN452?ce<M?T?<^|KqRz&y!E}Z+wVGq2K)'
    'J&R>4J|JvJ7?%>wj2e;nc|H-@Fw5)*Ts6_we7rnWnckuR4_Mf|X_t~3w-'
    'hbuuPu>9d`yV~szxj$+#!m;I{Cof1pLvs>sPo1z?>_nDozMQwD|5})-WH`N(TsL%rZ^4%oALUeeB8hBSHKN$VDuO?pm6Zqv-'
    '|)3RR5Eg?tJ>k{!9P%`6o9}#V&bw{{FZ9A3q0w>E&~P<~iB~-'
    'F@<<+n@XgV*TC=`>*_kA@rYl8qi|o@YBmLi1&Z{D^%~ld;=c1#U-Sm_h|hJiiOIR>B_O<wd!o%yZhFE-TCw#G_T$I&F7!IaQBtZ`'
    'XB%9_D47SF9E<GPDIN~=PyJUtkes=(!%li1<wQYpZ=u(-'
    'ru0p{ZC#w_~|=Pum9dJ@BaMh+aLet_N|{C{NernOaFQ2?Werx+{&q??@{#$Z3c#MIy-X5fNh28+zlmgf{C}nc1`*fE<+yO4-'
    '+3PBU<R~?s<qJn!&uO2l!Yc@YGRJ;Hj-<-Uh+$9tc9Ud`ZC-'
    '*~8HBzi_5g#VnyGU^kn~V{53vXpP}sAn+=^ybVVr#0kBk_C;@&$bEk0A$VB+)=Koq(s$tlXfXEyr<dhFiDDNnoPuI>8)<?KH3S?l'
    'Z%43kkWvB$?!~tbp1UC?nz#S6zXSgPSM}fcxc}bke6#-GjraPW;tT-RfwFgh^4$KrxAtFn>h|BB=1;dj`C0$z8!+YqCNRt0*I)A5'
    '*FEM#E(QG4f8kZ&{5v22;r6XhftPN7^y2=DzrOpE8+Tv->A~-Aaj|3juReSG)?fQC-'
    '$ZWXgF#p`p*O4kv2Jyv(y1ORT<^B2L#496Ce@Qzs8I#s_nT{VX)z<eUiAY=fLjUmyRzQJe{)fUQaFn8`M~q_R!k*O?Qt!$XN>J6p'
    'li1byYY>y)m#EJ{62<+K1QcA$9mgsM+ae~KK%3ko6j-v4qpFPi}ZJ&`mF!-&HZ2e=<d&7KKSewh>-'
    'o){;G%_V^+Y7dT84Uh1Yd;(JNB2Tw1&&&h;)5!X#c55amUCik6<KPPag@C-'
    'QkdUn<30z$z|P)L`P?XLT`qJ8cXld2x3O+m$Wc?{*OfQc9xM7TK{aR~z7x1j>bWt+O5VYKE7wVQ$WW4Dhe|dDKfc9kCz^WbMxRtt'
    '|@zwAHC?x31K3J?Cj%HPtwhK?6}&W0(m`7^cchZKji<x6y$8-'
    '3AoMb<~8{7t%#f+<*c3{m#KVKfe9ZpYQzY1z0v<ae{^9_D3+&e|z_}zrg$~>Z{{iv3vWoU-aL*ap(CT!ji>k7qG2bDsDy@5_FuN+'
    '(QwS_=q0+#-|N5I(4p8*a-s2)iA&J>Kj{lBM5CTc=t;~fToqe;2WX<>{<%qal6v2T&i`n)SG-M2yZ{-'
    '8kO~0BX1p1bdnc`0;B(y3Z@R9yzR=h93UOAD@CqDs&L|#rR96G(Ypp!6MeK?RAFMa(9Y-'
    'q*Hn7FP7bO8TgwlAKntkl)6wkK@#>^ir$VkKP=l6L+l#C%LQHwPdi0$|PmezbK+ND4`scF0XLG+AS{%6gcCE180#VU|9WAV;_q)e'
    'GaS4e#gHntVrt47grNkVkl^9phL1W61?GRt1=#qsUuK)39O7@FqJ)S(^=}MU7W{OL$p+pihIUy#J_i|&dQEg9oxdfS};`TuxQ|2d'
    '$4z*=tD=y)>(@yfOTe@^>j{oEJUXRqVcoKAbwRXhsqv{TadQ9Fu;sTkiaS=<Bx<rQEciRCV*~;~Ltx<KIvp-nr)>5Q$mgGrLe-'
    'd^K7J=2y$-H*L_Ys{<+43*5pPD$bHnb_8Z(NM;X4(;HDvGT5C+Ch_K@%*+)vtH0pvfSbM?y3^gWrUPn4OSUAmtKA{N)PzY)6F7-'
    'B$^``|jJis>$d<^0L)H+U7E4UNAt6=JnPJTp56(N-'
    '~i`6WYI|GO1kkH6p})n@DvIS)4d3ZZ$d8$)#~u1G{rAF}vKOhQq<HO%<gc>ol5%as`+lV?yem7rnc`{?~&ay?gtU*YCXli$H9;Va'
    'E-6uUDGAuT+@*mnLjHo(J`J4kRVIugnyScRqd3)PXyc5*>G2G<`0k%>@T-'
    'F=J$0Q5teZm%^8Q7M2)rzy$UQr9_Nq;d@i`>1G=6U@h+q50W;|J1vq2!ob#QMgR*_Mu4#QVdxp+>f&5+ZSZ~U^y}CYDN=kJ^zPDZ'
    'p$J>k91II^u!pa>zf)c*@Mds(g$$TCR8~~-V}1}_zSL-~!-8ijz|vA_*$6aCT;lY>0YEz>HZ*Hv$1+S4+0Br|0+zFP;BmxwG>3-'
    'x57~?h7}&9kOF_=`B4~Acp<gP`7l3jF)Ui;D4`X{wK%>yw>5=~+Y75=k1~P81(d7s_!9>F07X4krxgu4-9YZamNulCA<LA-'
    '>eYbU;I6SoScnjwe1(WWzVHq34V|BdR+pMa#V13xZa4_5TUN~byq0|9vr09mFxqx5j6-vdT)w1-'
    '1z~QLLa0Iw5=w1eFL!^*dLiJ)gy}wcg3rpAumkNabX4~D+s_!gWxyB{61W*e8bOMFA5XQH;v{UI+nckij_a>Y#Cy_@#Ei$x+iQO?'
    'BF|ZT8y{k82Xy*EGNV7m-MNDmOb)z;aiBvj-QPkaRF^;%)i4bOlJfX<p4AF9~x;MDicg=Db&qKCN@k&Au{g+<-'
    '{FB!Ye)zZL<qMDYU;1GGxtsl4AM+{$-(Vm7`6oBHLjS#A-'
    'g*D2{g;2)|HVsK`twhon=o{%jux3io8I!9<RIqaT;jfDN0)`5w&R(s5Q5TKl+G@b!3nUWIJL~FpadL~K%5wwwgGs@N2P<ni^}3$b'
    'rR2bQL5u%s{r8Li_%<c+|{1E+5p2v_Zb3eDvJ9@0Vg~Wal#q<fa+<hASs#ffjzEri9mT>%Y?MkllDNYl{YgXbhVRuM<fHSa;JtN4'
    '3ZHH(%d^`WCPg#QVkKESPAjPd#fTW#J$~nd?02{7v}~mpv8jM2jQ)flSB-'
    '>Z4Q!<E9K$8bY$v=;)<KX)Q<XDn2wKV7ZIFD23(+U3m(Q>@Qi>9X!@dd9$7j|76;0)fz||m2>78a-'
    '<0K>Y58W_9vsfsAwSQ^3bXRfta{T{ui8!^^YZ(=tg;~AEXX&<<(uP95T&B(OHo!S#r;zqEU6yClM|5YFg(dhs+T3z&64UTJUIc)s'
    'RDDVlIm$mb#-P-k#NfiXh9W#CkbdSuEv>C;Q3OoN$>FA1R!|1d0l?q?8pi=^{%rc-&Gpx>TRXt1a&PgQR~WjSFb<bkZ-'
    'H44Sx?$FsI-@<Ah9}huuh?J$eUk-'
    '`fApO+52@_q99E|4=_MgGGX12{v9nw;WwqdhpZ=i#zgaY$~_LTzPg*$ew5eHO8iQ|NUNhCiZ~bipwr&Qi@9Fa_|q7FXg>|@ru`qG'
    'aIE+b$veXeGPtXivL)prB|TT(SK|miYx2I85a|EDI%f`Q+sdYkydA8x}00z*(7BWv{O({pe#A~N+-'
    '__B5O54IRN6mQQg49Wd>m7`4GEmru2gs`kueTB*@_d^kc#72a?3<#wwS6-'
    '~k{oeujot>ua*wnu88PWI?ToiH!yZq>7fI=fof1BxVp}clOlM$<v4qjKXw4V?lp6@o%Ywe;4@ge0+y0;{9-'
    'B`_tpkLVFt*NYGJpdGkZH(`xfUq49c~BI2Q5)~jvweDmW*r9*q*buF7Sh7cyZ9hL|@8o|~k{OQr{#kx*wvBV<5pa{tA(i#zKrns1'
    'PWhvh4Y|=Qzb*I;G2xgGn({>A3_-'
    'kHiFw{C)APC%y4uk8LEo(gOxuGZzxDol*dqBb|Ei4RfR+=O0SiuRAOTgE%_dpC8or$n4eO>du5-'
    'KVWZj%jz67Dqo513v7iwC0!JkRss2cG`9yp}hEcUNu9@YR%P0R+MvzRQ^6G{N)Oi6Mqx`n;%$F$01gzXkkl@}GXMq)t}5T!QUNR!'
    '{k3*%$|^oWu}smhhZV{2y~Z(6E@WVnY?Di?`?wZZ?{ioR`GJ9Ny&~)Col={&kuanb81U;u2~t1Y+=J(8iJp0lLC?tR>nmt?gx*wg'
    'fdr%p~m9h(s+r!;(1(Yc)NP*6ods;t@p@H<jh*<7<hl8ruAVd7GSI#q1eYDp_VVbgHV8kH_koC5l37&^+@Yn`9lPo)}AK^eG&uS('
    'v%0Wm3pT`+z32I~#Y58P3@!{4}$cPs0EpjfcV&(y2lrF==XEtIkfO#O9^aZupN2@jL6j(nqv>9Os&Me<)C1%nHnj2t6(kD$dfGAi'
    'ZL71Ixn<zeA^;ocvN=#J_WEbe_2Gqc4@89nMqs-'
    '#9OD{YTjxQcFCJYgt*WJdC3=k{EEG)Y`<X54?EnOX+f`3<c|;h&2O7*%1|j*3*VL#Hf`}I6`l=#@>r`rYhzEE<39;YkVlXTA~FIX'
    '6~Bzn2P}_&FeX20<8*6Kq-ENu4T6&98#?LrZlEikYH;ljH!85S)je=l278>P%>%@E$HcemmbOj<eI$)$9Vz#1zK9=dMtSsQBqh_Q'
    'Gv%6-'
    'Qf=>d6Lyu%WI4H2L`paI=yB#3X1k647o=dH*ULOLQfmolmLh10s$+YNJB0nzvKi2P~{f#iAv=)28|_Ht2TpGs4hwoD$&4t@UOeHR'
    'xVMI#FnzTYkCWQEc9CJb(e#6(qG3ky$PyrC0AD+b`Yyfj-wewacfQNa)ww-QFnsrx4FsJq=Dh(3d@1w6}KbD2uI&sKEIfSHLbSeA'
    't{t7{x&oJbyL%4T)%FpS^|pxa$1xuYC$4uRiWN(T;6GJnL7$?+XDL*JYVvi>LgX2&`>pIi?+X+6s=_Mea!ugvqh_@iKy6MC4*3?E'
    'm*JX%Y~&V7M7WL5q+1sISv)n`lE$hyWDEj#1y7Y^HltJFY<ulPL6}5cm+1;R6B66ia?$C;VX>1J6@FPu-'
    'U1>h${ec3!s#Loig0L`&FMD6jx)b7H6uoxRx-'
    'r$0Zi2$eI?)q_NYzZ12Hg+6QJE@sGe@5P6IbLQAua#NNK>dlcKfwG&A5;PEo~{aBR?va(JWEQwM>^WA`vhqowo@An*j!6xPGHqe_'
    'f0s)D-g3*?K@weWyP{@QCwOj2NmcA`?l1P?zoc~&0(-Y~W5<qmPHycy8BlZ-'
    '}AS56jkGnD4=`nE4xqDc2@qP=kFx1S0@;p6jI&$0R*4b>5NoYrbRrp8?xZ#zqu}*#fbtc0Y`w3Iac2{`7b2+e+s~y0x>L5W%gITF'
    'ryVk=Dpq)g0^e1p$KRLMd*6oj;y#3L;cRu|iUrG4<lN-1H{)>aB-#&QZ5Bnd#>|F;*c(qplKJd=tT@T}kJoP#nZ(X-'
    'ku+{Qh|D_LZfAnH$8vZ?a<1YvA{=NV7pALTd4z=_9{Wt%(|K`Vh(}k~L!2AAhU!z;hwPSoWWdEms>p%1JV|+n_UFG>63pOBbgxvY'
    '>4;U6B4`}y4`W-g*^3DEl{sN%M{K(d6c{2q5ott^&K?(6W^vwUNCy*ql$NKL-bN45|?Z5Z4{a616AMSkiOT_Zsmjz<CUdQl6bZG|'
    'Pzj$lq^odg^&tJeF&wSXw`Ir7nzu*7y?+#x406?Oj{#WUoAHyB(|M)ou0<BU%?*9ITyT5yt+eJt9-'
    'vcRb0>b)DnEo?2;XQo4ee0(9O803PXTGoEI=Ow};D>*6p4!q)l}-)QaEq{%beTeXV_dS}_wt-F^-'
    '7AU4*XVcZZ_(dF855h+J|%>ZE?7ON64i+??1o)>bw1$zk+d{o;!H%294J1K;1j<ebE2(m4oO1y8q-'
    ';xBvdeo%esY|D&f5KK|^^hwtOizwyicpZy)__0dh>A`Xpn_sLs#{{C-#-'
    '0)RzdhYgT?|qIW!6xp!{OQ3Pcz@^Mr~iHD?PvP``Ct8)-oNvsPxs${Y5$MEy7R%0fOGMt)2E-'
    'duOGt@R`31t_TPVuM;dgWD5};gmw>*vKl(K@)ATGL3x)Ro`^Su0|LJ#%{SW@M|Fie+eD?F(f4i~&i{Bo+{;$v=w*Y+JfBLsD4ffy'
    'tE#m@kxaOVrZ^2LQ5e*x*l|BaeRZyJ@q9cN^ttgkM`Zk5N!f-'
    '=$tFF@ZxUhV~cKW!!^RkFp1y^5uCf^;{H(bB^eJUWYKuowjr^r)EAvUN<^OndcO*kO?bd|&cB33ji-'
    'K|_<W(UPQznHv7!+A9+^%`ehW0IitEl#i&YEI(m&STnY#t{NwMZ@#`80!oVy!fI9mZZBHfhS`Fsn9?JZf{^`M)KK9xuT)b5AU5y!'
    'X3U>!*-}DhlHBn%t&&It~nTAB~J@(s_o)X*HmC0Y7`+qs+^(Ss@bfmEyRx$Gfg|s;<p@cCb#Re^DZ9DPT@%{1-'
    '6hsy0s_N^JcxHzN8q+(0jKXSHO4~@C$Z5e!W?(T@%mUoppLj1A@}MwIvI~4@{RMexgscYM|EX;By8#uvn<lv~;Ln=oP1aR1jvp*~'
    '{q~+MY!*a~2!Z8-'
    '_x2jW!rCb!@Z^F?~)ljWJI8L@+tgD5m=`tB<SLK~zWWE+&gwogCsSo<@gya|18D8Ghpb2x4IPCo)P=9o)<jRz<WZmHvm)j%HV`3)'
    '|n;mWy<B#z}qQ*pfckz@?jx3mGU%Ktun`!(<t0Z3$}#`*i!GqKIxy14RxBO%#PZM%)C_r7Fim44ZI42ZiMJN6)hkw*SUoKn+I4`^'
    'FzYrD4qo^ci>tZ4GoDP@T9uypel6hD|w^VSwltQwfF*hdhsG3HZr+ZDLII^q>+|JdBlfNQ?w1E12k0zPkJ*O0cNQC!@FdtQC6uZ~'
    'h*yz=PTjiZm$O^y8^F`!BzU%HU^0?PT)?`Q*XgQPu@5``)exia!4R_$BxYYCb;y=2`rE<3sp+@RwiX^SdwO^K<b27(DF1`3L;_lX'
    'u}S>}s&$lTY4j*^KU0-4qJ}cQlY)qxHaghs%O^WlvN|5Lzs(YP337@0fBpBx#^{>7Wv-eON)v7rbO-fl&*IQIXb@?5=2|ud4A{V!'
    'fm#h2Q0sB}9C~rAiOrfkO;?eBZnK)1S+$0@YP2w#GLG^tGQHFhu~Xod3VD5kDWl_$t4^9Z&!H|A4K<{%e25z1y=l4?e}632Z{-'
    'mIJmH`_DfQQwX*SyqRGpgPr8vH~xy7Bie7k9^>H6xB74V2XAU&n}m@+U;7U+QD6IO|Hd!+Z~wUe!mAUy*ftb3Ls6NCoggzLxsW#c'
    '=CQSzBY9`Y9WJnKN}ev6r?k3!|Bx!1VpRG!*}1*=swGL+MT&0LaA_7k+F!|!4S7f8!Klz>#@L0D1uaJobLuBP#|W=o>#+(WUXUh2'
    'uI7HP(z!%>*<8V?D-lO;S5V*D-GlO%YE7XeQSkFxCr!!nw`)Lk*{t-'
    '%SM75AX85VCc1|$DCWIOyQZtC(#NBY>y|Zps6E6nWlAhhNpm~6(kNql*$r^bWq!wb!L|oK)m6};&Rgz^b<@%m-'
    'xUrZR#)twS;L5%QqAc(#>s`$wo9|Flh$8yEO;@-IT~OIKF6TP_V}%?B0RBO*`-'
    'ANn_+NYG2bIbO{5$=F^?LIMpxEU9my^M42VsgAm6MJ0R+xe%<zivAy{K(a7%vn~vDdRKh&`dDa0?wo6O{lnKT#A}RooBm(F^QzvM'
    '%&6S(i5@$+8$4c|u&vra<p7fw$Oa75@pi)kXeC+uYy+vd5YsjS0>rp$}2yI{<!fck13M{J-'
    '$R<^}>{1)OPX{3xf|8iq>{H+YTr@x?R2Aqd~(5orzEY1TLEwW`!0O$UB#E|8Hxakq(*1=&m7I1=on(2LtO(UCXu5;p-'
    'b>=}qKY?XuU@pS-'
    'u(F(C(+GPMNF(Bv!W!$3c1Q{0r*imw4J+~cDY09?fI9e6l3`h;>w_naXU2KvVt$g>w)OV*IUiqG%lHP(@li4ik3ev~`3d_SFpvbL'
    'mprXe-LKqD(zgk?A^H{|^%ZaHmpc$GCj&{1W?0Ps^Tx8Ukk|sKp|4MTDIxHi6YeU@45S>gWw&1BbShPAE2Upc{xweY6$SZ~7FfPh'
    '!AO^(zf_HMJWjYP%>l0!C^@KbTIs&#!kCv-nTF*&1409zWw|dWGpef?T82EQG{}|q2z$p_9zI`(EtTAu!XdEDR1>Wck=?<z+%2F('
    'X55ZCzy;7MWA(O`EtuL0ZM&l{1>xf7`X+wy5ICvr=il$=-'
    '!E|Bi+(RoDPFy^<bm8Qg(~G&)$EpQjEq@TM6bFWrs>Ii$jH|sp^nEVU0OIrgwyQXHNvOL>zp{2?o}?ZD2nW={;2qLLB3=jHTplr-'
    '3+QGvfC*5W9zMpDI7Bvv84piqipApMgp&)T{R0`)tjGc4LET!NDr5aM^Mcl6O>sp__&(u_OhsWl4ME>Q>F03Ci`++|o#3X<>;(rf'
    'C-'
    'P8DQA?nA&pr33gUvf1zIFHYm+pM{UvwV(!ky24+JEDhGW>JkF$!@^x&QOz523am;G9KVe5>bjs~tPz%xJ6QWtz1j{`=y9h~0ty6%'
    'Pmk3>R--gR<kr15_0+KAyOj<wjV>J;$t|d-'
    '}HGiC9jHz#fHj{I3k6tw<PN25KuQ#}{W#x6X+G);S9b20xJBz6DdWQR_I=Fd6<@Mimi`WsYbdS=SNp^o4E+TR5!m)Em`^zveVt^F'
    'y5G)H)Pw9wgZl@rC>aI?U;$M~4^DSu(@ILm5F)mL?ei;YAFr4h3n?sav@+`nVT|9k-'
    '8u1SROQJdH&hvDX%J0`pn{VNaysTuZ~5Tw&!$Pi4&*9Lh)Ztu{j6h6`*V09)>UM%4Mhn=Y2|&ous-'
    '$3F{vx+c5q3_72t)2NvuYY!J`-jp-~h%U6zUgF1J3^~VZ5C&=@Eke6jZSV01t-'
    'oA%B4y1h$6?O&>&djA=i#2i*p#MK;)&c~d>&ajadK(u{K|JOuAE+8S<F3FRmkW$)C4Ke#;&#h|5o>{-'
    'E9=vqTl^1bcXS?6w9_+FWX8wvqBPvTmpe4Ffc-B$&ze~*ped2kA%ru36PL5dBFf7<iP-e@CpeeOdRL6*8MBTlI>6Yg}Wcs-'
    'BsPyvK;2zyY87otnRMou3fwK-nAc6_iTaY=|4{~FbFd6<VMLn_kH{1H8zN0;~3OmE}d(iyW9EYi_Y0^S07(mUi@hF?iJQyvO<!x6'
    'tO{&h{F28x1GzM_bFKefRy@kitui6R9O+Zh{`on#NmVJ-arzyT_fi!rCJDjyU2?h2&LLqUdl8F2l4VS$gxEH5QJfR0Z5ju{%MBw^'
    'YqQp$4xh=xvicVM^x6w{Xq7b2elvb;u=lXooUzt3}Qrcq7+IB<HDQ)EHcI#BL0AFUD(nKqo#7y;rB1KAH3aOTx>6XBQ~(a7_h3Am'
    'yk8RIR|hKU(Gjb1x3Jc)V$qq-'
    'S7(3z73LsVYudRG}&jcz;57x_F&8=>}mDxO+a)u_t;POFuy%Gx$^b5X3UAP{NG29NiDV?|Ij{p3vj%B{wx}1ojcz?b%smXahEaZa'
    'zfO{3$*iR0e<jBwu!T2$%;nxmT;HQ_~{>K+V^fdhHKCb`d!QRYMl%J;*HAYQFc&SJI07M^pMM~V9a34RiF!{Y~M!Wui0_eG}#C#8'
    '6l#dNJSX#!eEFLUv4-m(H^DuvJsR1?Vge)59e(oqsf`w1&P$_TfUI9?EBg%rhv1YaB9>(sxAq~`3i`3to@Dek?<9opNe-wc@k_f@'
    '@|)?Wa|!8%P{yyzUR6A66sIzbRfVENtr?i-Q|dEl!wsurEa;ezYW?WY|hvI*ROm7hC7WnCnDBPX%E72^i})OyK(>;-^A^>?*S7-'
    '&)(6PE(l?{%2Ad4@tFwIB0bs)DG|b)R7;_CGHCN+$Tu85nab6MND>=Q)seYe>20Hg5?2mewCtYYjIg}y2?c3GZshsI%Z9C;7V4s4'
    'D<s?{1}UdF^|Q@dZox3!T$|tc^w+xb$muvk5DsNH3=h$0P#h(U131IEH^RCM(tMfV?Oil5<Z${L3B}2R+~>K;(y^J!3G7}p=G-'
    'OqsuKFV{JB5^MX=Yjt2xy@JhbC^X&Xk9Avbb$su8pkV4Dv4Gq`b2ongCYHBTJ~>QcTr5UUR!oaTs<PDZ*6r%P>ShKKRf5TfBwu{t'
    'aSZ?W2(rBP-'
    'B`C>HE#g?$weL~CxwU*O>PYgnbZj|B2hw`s$QQavE%=*6ldv|VoesI?d&ve1kUeP8PeS{KPugW*Vf1ZiFAqFHEgV&pz*j_=uTf1t'
    'u{217?I-b-Qk_L=In0J|A7d)2BiX}xYDvm8k_n~+j_ej2dNGXdETU;^1zOF|ZLb?&v&>x<E$f*(O(-'
    'NCxEYYW@GL*g?up49KH!G9Xyl}2%qY4cxB<6tiyy<qdL&HWxXp~bfiP727hk0l*M|DT%4&7RC=CI~}V2?U&YIf)b>~sCY_K@%2eY'
    'of@QFZ%XTN&*pW*Ze%-'
    '(p|q;%I$0zCLf)O4NxHSFX;^lpCn9q{5NRMy^w(v9d0Q<GHY}VNiP<K$EVWsEF{S_gz7I#!zGrUlF1lessTa)<X>I_4OVxzz&JW^'
    ')tO)JZU-UUQt*(IIRZErlmZ#NWh`AKHsgKLs#^F!YvSR=Gn!2L4ECbyOHrHW2tm!;zrKG|A{lO%h~rNyjz#!C6LRNkRsCOJ9VV5e'
    'd@`hYK6$&Yo-Ycp~ldR55<C%Hq7FqJ}t@mG)ZN;DHIzTjd-usSnATNo#gv6*=kJEAmw}^yJXf<MHfF-'
    '>r{sF3T+97MK`v?4;*2Q*ei1pFjS&&LHx2b7|s+GNaea|{XEK*UKuO8JMpSq9E7vgCLX1UKk}5cus!N&P~a5(*vb}F)#6R;QDN71'
    '_r@cMHy%m6>`2Cv+OSP7MukNK0ocC|b)dZ=ul`m`zx*4Cgx+m2{mFy6t!eKEkx%#073nitcHWt=hYn&`jaV>JYxLH5$<M(KSh11`'
    'cA2Np1XL<Zb|N{w*Ss47AR9v&vVxId{1nOS3F|iSW^G(GXtB!;=?5SNfz`D3(cIo!MtP3qZr56NC%z#^N}y1)(=FGsmu@%3quy9o'
    '8dp{x6RrsKs9Lzp^ChxM1^m%<MKPBGi9JLg6aZz#Y;r@GfF+zrc|no2r<7YaBE3@D*9=3VTPt(`%4PiqJlwjM6LfHox1L9{r%u8W'
    'ZTMnhyKmPetIB*VMJMHIk$rhBdc@iQ+@LrUGJbfoEGdi0E(hJVsSK+B$-'
    'U||EFnvgUW`K=!w}ZE5`DI<$Re_pNLLFH6=IT^h~72N(+WKLEi4i-'
    'ory(v^9qW8;kT>U&iUI1_rq77lwY7xOmS+(R=G7OGF>^E_bl7V<s5_bKD~kA9DuksJX4Q*^V3o0c-M%dZ=+TkI__BH4VD>Vw%-'
    'WQ!g!23R7Fg8@rhz8!4x(;Ag>;}n-'
    '1DHAPFz&xQ$2*I9d7omIe(xGg9IkrevPTzLF3kmIVtAQA{h2<uV}NQ2d}spEh{OtQYm=05VD_e)qjfFXqaP%ETdd%fyylrW<7{5~'
    'Mj8LR1${-'
    '^29>7}T#DTc57;x+^Yx@@<$#M#1(2t#HL92%6{FCZhrkP~%ZSx<e=c1+tlVPR2p00EsuynKYr<adEfq8a*P0V5w{@=bzy0xbAMq^'
    '@U|YY;%t?MbFCl*>M{&Hlk0K6+~Hw80UIb8g6KAzguUxq25^a0JQi?FNlI5qM%cDx@u#(lzhPHJ6H#)Di_^GY;n|m<=ra*&1fnH?'
    'v<Rg18~e_CN46r^28*nD+~wx`0v_dOKVHTH=3fA=~ccM%mjM*KRdRZazF%O2?=YPpWqrp8F^2*r%+q;3@$XvimRv3pVRdP?dwt2v'
    '!!`S|MH*HwlrIQb3w9p_iB|QT1Aj*h{>U-FoM(3&)U~MX<xeY+k?*>L+F7XLpwnQ4)EmU?b45B-'
    '80TV%}N(_8DY(nHmroHQ%u}u$JtgP@AgL<$u$S#d7nSqIen^q_H*Y#xqbQD<;DB_dwKE3%4hE`KSWpP_PI|mIlWzs8kcOt>?2)Er'
    'n;TzeSsvZ3t8z?&%ve-J`QeFO6b^#WroNXp2-Q-'
    '71W4E&bdeX6bNe%VswRoHaYDBzQJ8!MshwA!^T{hRspB10ly3H#cyyOuH8ZW0~nKK8QR=jx{7hB$jGLB@mmbG_3)?Fn_oH=@t*(E'
    'Rl4xMZ^ttGjGA|fK*Jbw?egcSBO6Y}62qt=>zw?AZOz&z?yubcXBb=g=+Vme7ux5(LSr?u6OD8({M)u~;{b6hKip)TS$pq{+$%;~'
    'Q*nc>=Y*lqrK_n}eD$aA+?gD^Ea6QrbYD;Ny(_(;n@fkc6;Gbyw}w%@dbThSob5qbV<Z{j*r7vQoLpZ|Dj7s_yau1S51Fd^EmphP'
    '_qet__K;*DrdpfVTxd)*YKMunQ4~T@-!|#h>SUyVE4IUW#BV?B8U)*g_=xfA&T(vm-'
    'X?8hVA}xLjB9Qz;@$wn_I!Mr(<jzm8}44F4P|%}cj+KOP*6;S9T@l>wOsJ1Ho~6o_N5d+%U&o7N)D?9J@L%l^VE0q;|IMT>{1W`8'
    '}z2vnM*Au4`{u!kO%8qF(@Q$t)P?5yO>-LCq=)+jz|ATnF45Z+i{>F@ZUsSOFrbrHZB2)+8S<OW7-'
    'rCBsy`uN*{0_?jb_)z)OA?GpL#eC)LL|-E@=>2H*QX6><pt%Khtb0`O_oxp3Xx9p}&dMiEr-'
    '<@qy>GSGUoRQu!>9)Oo`wXYlvHY?EjiV`%t)X^OX?(zm!B<kNa=>Zeoc(6iRJAQQ+$9t_1bl2>xVepx_-km(Gn#~4^lb8c;w(tHD'
    'qV++~fXBzzzPP{q@bSt=--=BIOraCp)n*c&3boIF(>{68ri8~ic&i;ZmT;nTehJteHnE4Qt4B|V1Y=?wyt}SQdWJw8*oqpeM-zZv'
    '_NwS!*`NwvXFGBde;1x&&%Y?eRE*ehE<uJyPFS@hsUDm~kCQsH#pFpzQAC96_b|Jf)pG)t!_?jI7CMc#4ioE2%x?&|H}BUi0H>|8'
    '%Poz8vK=Kt6!8%rF|IrMev3$cKJ`0K1+(E)OTaE-(gD6YovoHo>yF?Yu1^;#wk@2nV-vpL+=rQqieIkciw&BEuEh=VW4oidpI+Pd'
    'Vt&W2y*sz>&+po??>{iY9)w^Xy(MBSvUu@iek&Yl%cZtNMEoM8PmAY~Y*CLdD6{9F{x4TZ?**0DlhwDvF{78wRY0fEm5{MUF*(!$'
    'Jg^Zs(W2g|uCpP#yAj**_nugK*vQgK(a+HG#v<Hf&X4`&&Yyu-iUS3PE<X8L=O2&ZfCFkNh~j%oD`#(YE`PuB`PWWOiv_RMFMmMC'
    'y|WZC?9x?e4`e2eJtoDfz9e<AiUGUNv~OI%AmNKQ){cI}vYxHzIEBraF>LRv+aTnlQy>rH(b4v)GpoPe0{V;c-'
    'lsP^H|}GMvzs5g8So~{o?HDv;U?(>QWTg(S5L9Xy1SL)T})zfgt+h{fWfVY1NOZOyN3kr@~-'
    'iv)^$$vIhgG$Pa>ak^BhBxBP*_b`N7(;e|GNNU%mSdg7on_t9NfB^xl6Tqq}{0gA1%KehI5gS)|LQU`^!uK3%=~ZLR0K<#h_v`*H'
    'PXX6@ZU{%a~tWD#)_wT@y$XSSnPyY}P<)=f$Sil$L+cOiawGh-'
    ')+UyuBCCxN7aUY~mRMEhKgwtYjqzD|2x^8^iWH5ZZrF=V=s%s>M&q#g+6F78NO>vl633o>!k+vWv#<2N$XMBE|?HoPIjFC78!`b`'
    'ERi+5vpHyL|ElQ7pzX+Ql6vm{~hY@?x4p*&Noa-V#C6kg{f5IaiH^)8#~sSss}2(?eXN5|Pohf3QXg%pV-Pl={5MWN_MF_NGroO8'
    'm?$ryDlE@DwB(aB&4))@AweQrn{xbPDG{xgLZx%<-=v%;^JHbn;MUo=vdD%#3y1uJLR7SZ+iM@*K&tofWI-'
    'I4)$Jw=S=8BGi!_l6DK07!o=m4x0zZd9q8c*MzG+_!#oGkXB2gY&@C)04(r6svM}M)JO;M=5=azc+iG5u0$|)N9pdIh-'
    '`pk?utqFI>ABMvdMyIK0ZCO~d^qGS0R~x4|xVQ*t@P_Lvb|)vc+!%GD<uWn_-'
    'W(tW>+h<gY)1qCMZE$fLXVHqZ{0tkqVc({B{T1Wi?$t`pR64^5;)+W8d6g{_bVK|>!q)Sy{KSl^ZuHUq}Mz_w;FlG?DY}BT^;EYk'
    '99fxx}id$h2m|ZIoiv^fkX~O`jCRf$kV6#<g*!0T{^J39bO97aEFP;nhrjVTi$HOwYbP-+!k{?ykxKDg6)@Ei3BH-'
    'M!JGbpHx_F)0b>=CD38%vFB*yE3MeTD_m`pTkGZbKJs9CST`0QjW`}heX3_J~A`7t14i3kGamJ8R$-^BPz-YD-*oOf~?;rm-'
    'TJeS1=y|xixS`OH<_Wfyg{&24F_}IhSz-xCx@#mffX#>urVOa6d^5RGB^FM@yDmb+A(*+PnY}MIQp|vYlsVz7xC#L5@D>p!xM0a3'
    'LTC{fTar-z3c{e*(j@orxpF`Ugj=~X2b|B~qZ20e=-'
    'P<6ZqR0^pKhV1JKjdR9h9z!&Z9P$7z{E_T2abYoQ+AL!X~0s@u&J!z8c<Ra$9rrr9!riGQs6O=DqzhEv(qh`o=_@`u945sd{ybkY'
    'sgAHI;O0>g)x&oFm2n^4Vk2hzdE~AWPxm(Mge>lV*nR}W0$GcQL?$9a)%)dMgg#+y`|-GOkeVU-MMSuv%B)!^Uv&hb>|K;60QRL7'
    'Al2Ibzz=J`c%0xU8_#MS%Ia@OijNz-'
    '^`P5hK>vxZ%$WRbD2Yh>Npe!6wJ?;E6u4&emq|(kt!GWZ_eK4C<*4PwJLh{hMSd=9S5pLxezKP8#yyD4l_b&fG0xmM79Q%k|6H9y'
    'sel<V<9c6tU@FSfjYFQ$4{r)j~))U?>$~#ygZE8D4(1d?mW7^cH!HV8;@4LTS9X2_y-Pv!odJo%d@<AwDaQ^7%kxVm;99j-'
    'ovN0Pk-s0e!FwyzIPuYCC4cu4j6^%)NBR8JXvbZ;opTyl|W5lqHBOJ@Y?GG<yT0;?6-tQ-'
    'F5D5;&_25FAzc4>vQ2N0Z6itHRft1cwulh<pt6@7pABAVsG74^iV%P*{F*HynW_})$1o%>(gB!Ya7f-{VOCE@F-'
    '(MepeI4!+^j&v>}7QR=caa>4=S7G`*)+e!icGx6j?eNE27Sz)PPiM_1oH0ml^nes2km7CDukh$8jzoz=THF@wU5M~rLk8O2Rt%(0'
    '^vw#H*C*FWR~3e$R={knbWD%v7lIr`g!OWbr~C<SHkk(%qA{JwMaK4#ea=|Un7U!;@FM$;yzCHA2}00PFP`|G(W_aH-'
    '7hJVqH^&D#X!*Awa-gd;R&et&kb5oK7z)&jElN%!q%^dYhf;AD;UF<TAaf0|Hl4-'
    '`=u;pD!QOabGk2_ufR?t);5r+YVz2oz`0W5I7JHKY6FbU1*G$T+aYc$lzD$-'
    '{6Xd;vx10Hn*b)l*wJhgq=3GtfzyGe2#0^y&h?2+rJaT0hIL;@3ksAVogZu9sHpzfcpO5UiPKaOU3qSYhBo%_BCl%Qinqk&q`0Jh'
    'Y{@Lq)AE}NhyA==&nsDOZ75T$`fl#ATA47w~8i8we6v>XE3i2!}1ug}R)nTli1mGdXt_x_D>aW3D&T%mN>0UNw_<-'
    '_(bmxeoce{NsCjVI;m*N^ef%16I0FMR;qF{Pn=Y5yzv=eNDE>zSSV_Tx6NSyS?PG0mZa$eh+@kU=dqW`_Hl!ywpHCXl7#Bnp3dHI'
    'FXp`E4)mlIs`hm3Yh?8=72T?sld;GhS|Nt5=4FcF+F1n_|iD`&<6Gov(QtnVN16LPJB%!|o^m3%Ad<=ANBy?gsApIrQ53%MM>nbJ'
    'UEdVrJY#9xE9eg_?uV-{j$`+U(Foai}m|IW$`>HnCL@FU<5{Y;@2}4c8mBg+s&DTB%GO*Q#i#={yg&=7x<vAx=%r6hPW-VpL-'
    '^WN%LQk>G{9XnJV2Rhe$uf)^aPGldo!eRB~U<Pcp3II<ZES{zrG*wtt4%k};CuE&r2s7hac$1{L=mhpV;aAkVBFq|5Sg~ERY@wzq'
    '-tib+|85@di4#A6ba&u@Qos5LGAus;d^7wO=)^I8@GL%S%!p}Xs|M}f$TX&!w`b)WZpcV;jpMueqhs}6$D2D$F?JG<a8WmB+5R%@'
    '6ogzDGv)&})**I>-qnOB%UfLdVmb!O%0#Uy+o8-'
    '&3IpoOH+)Kt6^4M`>v%1I!G#30P>Jb#y6B6_?g5&mRyL^eAxNYaYOlW)KP`y<fF4CXLMxj1+2t>SbejcvRHp-'
    'm(l~0CpGhZqfDeGkv)6Ai&UYEd)P==cx+Fq$oxkv+@dgTOoHB>FnQ{FoK{rsLCJM-J0-Y$;MvSk^?@uG-y;1t-'
    'o{po0B&KfsfUx>wwO=g;6_F|WulrylluPbQDQ&%tF1l+69TxIwTO%)Eq-WjSlDl?T9Y<SqQ1OsPtF-'
    'W3?>B(9HmUN~`fOJ*)GZsA$0T9B{1hrG*k}wD9tSnjFL)h(M2&RkEjznji$<{y!cN`T;Hl`8;21*?Fu5!2>-'
    'WWK<6iFZG&WQcR#%&vJyp9$)Hq@*cQRQ(c;eBBanO;{g>=RqGxTB%%J9h65iymN7{&+S1@ndZzDlA3w@i=MWR@?c?i}~%lUVL`v-'
    'u(9cujT=PU?(-PU%U5Wey&z2<?EZB^0-yZ_-Gy$s`tX>;&@PD)d7W8*9vPo)8dGxpNNOGDz+9Z{ag`8kf_)L0?4+?dAug6PUgpFC'
    'nn0Q$Ys1q#IZO$yA!}mg&4eTY2IpKy@SznSGCg0mlwhwNWk+#B<g!fAc;hYuH*KW_RV?=+AO#7^+E~hxxTaR<9wO-jkYEL&K~Ocp'
    '+<QkjG&1Sg^xNw>)QG=6n=6YFo?FHGi-'
    'l|Zn8Wd5&DsJK{3%N>t~|9F~=+%jlz63<Mukxa(?F4qZ?0!=zN&~ksbqghQiJ1nn+7JZxOPV7wW)O<Y7IDb}=H38^&hLfh7}v$7i'
    'kL<~)eG5RRI%0&INx03EN{N~SVkrgNJ??kRGI_}@5MZG@pvbUrF5rAI`8Q4CmoSzmZ#ocb+9$Fb+bm3kQJL~(c#J;8?0u0EP(F@2'
    'y<1*&`6HbIC9JNjo-Am9FY<)hC#C(q+q7TOnDxda0F*|no5;D@6$ZeP2;`o*_w-'
    'Uu8fsv|{uEEfAv$lMf)rx<MWQ<%*hXDBJk(L^xxMkpMvhqi!V8wvd>6kB-'
    'anFzj%EtpS}^&`C;73M+GCOH^-!wQ8DDm8T<<J~?cH6Q<Esc&Eq2gM*%vQ6#87Gh)0Tb%bn#T$7+Ii2$QWEpnVaCkvX=kFo-xpix'
    '3B;p$&xBQ0OG(tREN0B)UU!Zt8;j2cVv|x=qhB(d{Mvbsy0O~W7S)KDOqzGR(r^c?s%F=|OVs?&l{3_m4P$-'
    'JuP+yCPx9{mauSOXMcfIfmJ)+p};v^T_yM50KI1apskA{-b&}cMdrlTMbM?-0NgwqDTj6_4Jq@$44Y-'
    '|yIiX75Vw+HWVbA|>&$y~(0uc?b<B&XZ;&}mX$z!v$PL!0y23R(=Pj@gw^e<+Et_uvoZi*o>x#Sj-cSUzXY(AMxU)Wilg;<Q{dp3'
    '6m*7YXl+SS}|8|F)gfvpnErF8d~S-NHXO*EeNERnzLs%OGALO+-PBBo+=A1R6{GxZv5x4uVRp&CE`R3(?TH-JGMOV(Kxjm?Vuu1E'
    '$x44z@+XwO6!}$sVOkoMCTyvIsWhfyfjZ{*8v_qamA0E6D+I1+!EpTZB!L1Y~M31d9p;IU%6(id9+IC2$4##({97T9Q!8*G9${MY'
    '0k6nFg0_<g&#a!el-Rjf?RWbMW5n90TpamQ<$Y>h9FNiMR|TfmYDLt-c<Iw9bU&5tCXiE1u-'
    'BPE{sa+R=LYMzbuh9W!~d*^O$JNKMOzv=nz<BcjZ@@#Is20c68PSbzf&qzBTpW-'
    '1GTlj_oZ!8@Nu@O*d<y5Ysd@Z1eZ5qHdF#3n`j60P`6)AKTpFB6`Z33xfCiS`RkXuBHI^_0~0WNLbX?loP-17?-'
    'b^fjjIDyi$r)OD2z=*rYhE1~IYOxKksW?g`hRnY3iHGNap*dzT(<hm>nHsWs}t{J;%RNGoyZ4DdoHxSoMKCuBXivgH9cXFQA;^NZ'
    '4&O^^++y$nfz7l6id#PGd$cgFoi$J;wvI3JN_<@@k{z$aEFQ}*}V~Q@-we@_|j%O^2%J4x`Gb9mjg8LE=(wKOhs-Uq>wU`>-'
    'hXj&9D(a_05%0MQLJI5lLMTCNkJYC_yIu(`FD?NK27kT}ZQHkf*Df@W1L5Pv=eF+~3AMlYp?&<g!_ev2JzjKVV8@{*9DYK8<2=3N'
    'hS3!(KvYM8CJje`Bj5qq7HtsahF54cf`0}CT(VFNc*#vzU6H?#6`oTTROK~YAu?oo%_u;0!vV7-'
    '2>5Nwf+1HJ6mllo+ojRliUdQ|7K#U<kv~K85pUK@Om&PE`uw7JpMOTZ&xU8Bj@E@|xfnD+7fXC1G7hyXXh2T(!b1$-'
    '7Kzbyeb%@1@G3iKDq#mrbil>0TL?4oVvkC}s|?-$`;j2y11-'
    '0l!Ad!=MDE;Qwa?uG*_xH&FYU0hVdG$H&P4xegKw|U`Q*a=mHQ9c=T91uD1DDh-'
    '%)(ObDv{0*xwV<_x8h|SFfM2za*tEYwtX4FTQPmNy~kHd~x;dUog<dzQ5s+;>nSC3cm718rudWpMw{BM@D9zGv}y{k<s*srwlx9T'
    'PQ!Xw>4##7<EdB-lN9f<`)jX{Axp#7>zk4RzCU_+GwA;4sVi$!{Y~Pui1r6x1(DhwBLOUkLJEzFTI&=+8vF#&0N3Ve*ar;3|`Lfc'
    'qaYa|4MMVv1HP1>C(fsi^t&+ui7Txte0^9e|a_k!nWsk?z6H6UmrRX<40JR)l*BI3&%T)i_S}DYN86Sfc?k|>VCDm<;UfF=Q~HQt'
    'lqg{<mggw@1DQz!zD;0l9;C0NTkOoe_;Fch2^Cm@mJ^5)9rh=9Rvx%a>YlfteH$F@bB9F57r)C?EL&WRlIh+y>!BZRa_~tUL}DRS'
    'lo=I(^Nc>h~wYYM-SUS9ixixebBl1lcs|dk36V`2a%!12p2R*;z^q5FSlXVG@KJh+jp<ZjVIEnB##~uRW94P@lE@|k}?pJ%fwSDn'
    'nL^Mp8@drYx&X5weNlucz5oWm}xvl0Ewql3AK3V(l4D~-'
    'qFl7ouYxq<LObgM*IB7oiC4RYb3hWU=(5qi3ulT4F8dlG0!BHuC+fu>zM=;9}%$hPU7KJfaU7dGwts`v=_=`R7>Gzl*_KZ{}VPX4'
    '?Gd00VmASlqkErc$wP0`)>QpXa1=sl4As%WGoq1Ypk9-'
    '*SY<0dGTob>kCfVMAx!Qr=7B9YLrG2Po{Y!WFE)Aj=?6=j3hBe^Gljyo>Gm+ohy%YHBzEREUDJ$d~x0jnbDNVST-'
    '`EmR<Yw^4h1jHApZjkRYIjy!<8u#EkJyM|3~KTjR_HedA-PZWY?ce{3KB*)E#yR&?e12S5nyZI_NSRWj3R+0NsiwBty`%#m(2<be'
    'Rv3W}6ci>}?f*8b|4uJJSzzEq5AcJ6&5sKDyi@8ZyvEjN<tUiMt)*R#r&iwP1lI-*us`|O;T9K}-IindQ&?p*nRi>6|<f6Y-'
    'Qc5cz-`xiT3yd$@2j*T+3O#u*h$RB;N^3kGh)p^W`F-AtW2D$^^`9&Rbg13Fl+xpu5cUL~wt|gB-sD{H}5T-'
    'EU2`VeEyE!Tdkjb=78uhX7I-'
    'kH+eh*Gu(QYap*OzVIy#vHT8E+~*5>WQT#pT6Y>VabN4jW6PJ+MA=V(r4WI>N@=CY>C$D+p};_;Kf#i@FM<T`PR_xO4ks0g(|VZi'
    ')CvN-'
    'f*@^&F7~^~g$((FEfr(@(c}`<L6=ZE23g%<eT1<nn^XV@$2gL^|ym(!ah3)YA3A=eU`6QQaXd?XxyxBv6Yd43swJDf`pql^_14V='
    'qP+)e|Pq;OEc9skL_RR_EajO^uNeu>fYwuJMm^e0Kc=#8+7>lW8&<Re8$7M*8J#WuB(Ze(`qg{OYh#H&5${bBf2D7-0l;Yb-'
    'C`0p?DIjL9U$G)K~&#_un+AKmpVDz8w=QxuuZ#p7yGvs+PR0B{Nts*EtN;+E~)T5NxM%0Im^-p;V@W1b3&-'
    '?e|ytc)2KlMJeH>jNOn%MU(SyI`}UX~CqW%#>#W_b;}8KCbB_!DmH$lusF{4_MJpPpebrV=kzy=VTW9BJLSG@FAUF?`r6P$?RexW'
    'qR@D>r?I1pJ>LO<oykdY{J{esrGrz5+p`=4U(}j&!~X;Zl5`;+pWw7Bw~yjGD@6UzNf$^4mi=RZ2RLAt9KUdoy}ZVaJ%n;L}l}I0'
    '&`+X&pd(OTE6#%f7F8TnPW*pgOzX2!L|^;JSZQJG5!MYomR`PU3dtRfP%q-dxov87RAk}qb+0176(=!ff1$(%j-x-'
    'd^ROnka26^u2PASka0|LoJmE0xd?PrE;_=eEf8xDJleOeb(X$YS$VODBQejIJGW1D7H`UoIUombhy*W?GTP3kU#sXHV}{>kA}7K5'
    '(utKv3e%kCbvDzyci6XuaO3e8Nca_Ih?`9$n98yEOhW)};_g)qMvn?vC7_1F*v3c46v@LWyK?qa=jsI=Gn5pv3ZGo7cYcL7`E<Jl'
    'SnE5Y1#uo_{-'
    'u5CQv2=|aTxlGC(@&7!2pb?#aHhCy7I$4Z}BnSHzPbIsqtIycJ8Rl9%oo51nk+7h^3Cl?c@J|W3Kb_snwe|)Jg(Zf-'
    '9}uzvHizT&Gg|_-E}8K9%(huvj!<psHhPrS{@G?OPvp?tI<;=gHOc-(mwdZ#YL312>%()b6g$J-'
    'qu5Txk_r>7>}JNe@?e<4Wh<&lR>LEtDhyW#xkaSSe=0VrD`uyK?D+_Q~&5^31GJ5XY;O9c4b<9Q6qo#9Jt3$C3=a5ib|pIr-'
    'Q_DiWh{Cd}!SXAEoaT-WfJLgI&WF6lXgj^6^(qT{!CFu-Gs`nen+aUL8_2@R8(_7ng1(s`9zXX<GRCR{3e{G@g;$ymzfcr;wh(p_'
    'zhShpH@iY|R`BVbanBQX!FyLRlK9=OBdne4_$D-'
    '!Xjjo3j#h9nt{F%d|PddJYY_bIC`B|H(Tkbts$QVBJuy*k|nq9|R3c7r)ITZbYY84qrEe*H!r4s%4wk)-'
    'D^T)TV~$|}5>5aUfV?Q2$h48-'
    'F?)Jd_Z<EmL!KRez2{9np`k8`VLk_m~Tl0ic4KL$oe)7^v$Wi>}whnGwyyt<H2ZfV&Y`)m%Xq2dZ_TH+~YUR{;w+SmW~C_~Joz(F'
    '$+R}bFygQFhpax%uuP;!)MpnK54FTKu3V0IT8&PNPt+-(nw!t}IlsfbpZQlgM%l%k5iv?D_nqr$!^Y#c0Qi~;y)-'
    '(nczB8ctSs!_^+yYFwFTFt{y3qOl%08cH|_|3i!h<F;AT*&m7jDBiHunJN$^-'
    '3u^Td77T8+C5bR_rTQPVm*TfL?uxzK|c@Ff#s>25O(BLz(_2{J+s37Cl5n|LouNzwa6Y(5UKUg_lp_>WQJWdi|^R%@ce9m49gm`X'
    'I3_>JWM&OqCaaiG*D~GMX-pB-'
    '0Z>!;@){<kKLlrpMCBG>Y93UbTZI$DKp0oCrusZ?;&;BzoJ^rC`P!&Ha}(Zfx7T{gquicJ3K`aqph}JGbxOxx;WAOt2tdLLO+bfv'
    'q`~+Z<|Im1>IyCjwm2r+6$APv)Y=cxBQ+!(NMDC*rvQGqMR<;2Y!yg0IA_p(|P~+KdduM>EdvWKu+~tX9hn%W+W=6{7+|Q8K_40a'
    '4Hn-Ar!^hnoXtDl$B5n}`dudLG_rCO$e)%MH*|GC5Goz&}`({KIQo@TV~7b<5LtCDy4u9&S5IqZEV5W|}$YR*`T}Eb8O}dwE)K8H'
    'JXSiA9Y@ZN6z_vbiI?ZcqT<gxy7R>SVdB&wF-IDuMANw<OZBn6q-'
    'e>h@NcvAhX(%jo%34x{hiWch`fkujt6b6@3f86IM>7&>pvm7g!SrfMZ4W8nQ@sa$XEqK85%HkKYujTg*<X_iMvljT&ZIFXnrCdU#'
    '9vj}DD(}foHOy$Q*Bc*g4YsE{+L@_oto=5>{A5RoZqs2JLGDk217mY~l8W_IyX0uiunywW}&9LqJCAs`X-*V$xIL>#iImhkKI1-'
    'J=qBsQdl%cjGSp%2Z$k_nOW=0rD4(M$EnF9M?3AjgTK=_aAYJ*SCLLzcB%ahR}P=q4KfDy}jpnS-'
    'hDm14M{4=E#P>`4j962&$15nzXI1IBgS$16F>3Y6tp_6QLb|ySisE2Ef5_T|PcM$1M#G}HFiA?HYUltmT!XX?A4751gu--'
    'bdIaDt<n=&QG><k|JdaN*Lj*diuy_F-aSnweW<umZ#0DM!f>+9JVP?Oj~azsNkfi_y<a6N10{uEm<Cn8(6j7I)m&&Gk26efxmd`a'
    'ZCZcRr1l#rW*Pvlt?i^d~5N<1-PB?rRhKs}qxiSm|}@R_dT-kzA)YQcyz+FayfTuBb|UC%=44E#5c$XUW4LHs9zI8h1sx)r87UiA'
    '5g*V*|U0G=Ue+s6gG$ig>Iz;XL6P=@Aotwl5;%9xpP*D#{Exl280+scZja?VMGD+Ytc6&-'
    '}X5k?46n76@z#WUws#eol4WMvHn+54jzmJif2rGCY78O2J+f>(B%n?qBjhBd|%cN8A$g+sWBCG4b6P%4vyG3~ZEb}|)0{~~Mm@Gv'
    '94JpYzu#dHW^wT6e|uqUnX?!nriN#}rEudy|jv4@bYWoiSBO=ddho-llt`3gkH`^YF4$0e_G3d*HcVDsfBbiApR;oqBDIkEyPd5X'
    '3&a$yN2>;iGQ2@4u<U<Y;M_znl)+BnTlPg~MaoB@dDA_GdNFpzq!X~h)7sAen531Vo~1lka1m2I{%&DOwlHD_V#S*V+V|L_Gh1lU'
    'pa+p3|Ds(k`7Gbc{KeSgdE+qr%3&ixj~gi0re#?whbijDF!uRQlctkf(Xe#v|}@zVTD=HA)YUfnxeGV5?aOvYY$b^33GH=jOKd}h'
    '*uCCE1qqum*hGbXw4h!J7X6b+9lHzB4aN>a=K`Xr^l^c|<1{&I^sDxIQID$HiNh+K~x5&$u@cECf?`%C@J;%sXU{lfQAs>i?Yz<='
    'X-'
    '>)H>*wHT$L$iyC4JcZsj3iFnI%o+X7Kew#@(w_i{`kQ}(4uRK!A8;s{(4OnE9<`f}LYav6NSvRaSG?HaTr}hEktn4h!@tHK?6{2>'
    'PKUN83@kEe|Der=3*lQ){G6p)ncM)mlhH#C7^KXgnR9#O^OjdBi(}7OGJvD(A|@6C9-IZoIM`t+=6iXeZn1-'
    'V*t<vrBN#Esup@(GP0x~*->l82>+rv+na0f6<XC#VJQY7sEf-4%QwI*skB!%3hZhb_ju-'
    '>j;{f#4b@6z#4$u+cgA`*+0zE7$4Fp%zV)+4@j^ev0wogdjD5K-81z71KI(js^OrpXLIyDfD6D}4zKz6=b-'
    'hf9zVLhe`GvlQ~#__lBKB?h}!dwN&@(}!E^ooEf^qthiFm>5z7NtUe-'
    '6#32&o}eX5iC(FJXHfCh7*et2<went0w#XQ!oXq)`TUSt2AJA?nLtRjRR<V3s9(oJjg_^zUGGiqw*3<H0xug=|`B#Nk+dG2WYTeZ'
    'N<<lwJLB$vqLxoO059D$<-Q$lQ83>5jUKH#LpCFTT_-4C<cc$J2cxYH?R$l*8-'
    'J&5l1t)4Sv@emBR)0*?hXttQ14WfV+7GN+ZQ#kyf8S!R;#&4Jv^Sq4U6^Qt&vC!xhd}?EL}b^~UQ}cOFfOo`^b!u(5s53on2u8p4'
    's3DCg_2Ib>q_X8~3jevgm+O=_fH!UFdf&R*`?HI1E}u*M}23Xdlm5VdEAW`csAK*LsZs8KG?g_9ukXhUX~G9uaRu00}kEg=KQsI_'
    'Lf<W1c>J27CD6h|uq<KM~y5YfzdbQEqcs0YR>T+`W!Y-'
    'Ti;vtexjS)nkNIve<I$mzh+kBU&OIc?Vwk@)f?jV!?S9YSe6&kcv0Q4TYbw-MdK9}!0+@}VH?#aWO@O0}6VNb;WJg0j|GS>rD|5k'
    'DN{F#2ix8#aO%{WN&v<@#i!P%39a^W||K4@jijojGPgq5!<zS1u0zwLHF$N)0|&K9m7i67Q#ed8OQFQdKiy<RsG2s%3a|Hs9^3_a'
    'YW4)~2ypDlQ-?AwI1!heV>5#4h2b_h7P&#l2y00QLrA?tGKtf;OiL2g-f~mXMbb*F*_vLx`(%urA&rpjrYC!$jd7-'
    'k|9m3l!tJ85K-'
    '#v{uKKEYm$RE6qw34jD|KZWjW6C*nv3miVh`A!Z8A1D1rBN$9((h%3x>g1jRP)6xI(@7%qccfGpBjHfeLY(Obj&DmR%3Z+x2gsvD'
    '=2DToCJ6mi4ku4qw8(W_>qE%^M>ne@-'
    'D!t@Xa<LC9;xvWWF#ZNUWGns2oY2IMtD0DQ;*p30d_=DNbgfnoH+4Z|bbjdyUedgS$g1l-'
    '9T0(lMlo}+)xua7VcSJ|+*)v!(zE^xwDPPmSa5O43tkGo3ykEr)I<FMaG5riNlJ17c#``x_@RTqxK-_k(;mtX4_oj<7nC47{`W9B'
    '^ddNH6^B0~bybFvt8N|;W9Z9ImM{TCvx&kJJ)n$fx$NI=^aBy=X_v*5z}9XHJ(lIXaHAMG%}GZK_T;ofeANLpIRL!&31awCQEBpv'
    'S)@J+>*}spS;U{f?Wg5C%i}|nvxVwpsZyvOnyn7C<}ixZpFySqQd}vCptseDnpV@uk-'
    'Y{C5iD#Ml>0M_V*mn6RsX{f6rsw|GYW+?;5s1Z>};hpg#RRMYK|go*UsVLMJThaRBFI<mHz)!oUW9stz9K$ET|vUjE4a=-'
    'GnuS=9t-~5k^EHUcn$wH(zc{!>MQ}Nqpe7kBY+r!#Dh7%UFbAr0SNXIbK5b6;{f?KT!ilYh;S{S|A3_Q-uFWm#Ec%U6LeVjAOJk&'
    'pI2?WHJ#ohUd&-'
    '45Zt1BEM1V`(YSHq_>O<GJT7}JAhy_8X&zWj?0)w*z#qwV^ZKpe8zJ)Ct`jd)S2ca<49?Crrr#{WxxwSbLxS@oYOBmz%2lLRsa=#'
    '7Tl0$*q@Q{3d*!T4OG&DxQz9%Kpk<&!0<894?@!b%;Hak?sPNoLT!E@XY0tANBsVz(y<KVg>B0aAt%Jm41wl!xm;KLF!^jErlVV$'
    '95?n1Id=nT-Uz~A`O*yVYc(5TKrl6;qY2a)4C7arF#Y)-'
    '#*w)~!*Y)<<N25N?>B7yT{anwEo_hL4*s+UU^WZmHia}`Kx)~LpOE0WnMHxqrR}aZDJ`CR^2HX+SQN%=A1slmC(EU@sIj4x=Uc5_'
    'DFO%Y_6|$1A74`UQRV#(piI&?qj{(~40Nb6acFqDX<ute&b5{gMkc_~5InUz^%lORSVP3z5YNg3BfUybFc^(Tp-'
    '11`pJZc8@JeB1t$-f4$D-p1hWPK;CqcMN^e`AxgR0@^f@^s=1DC1D9>`hFu`M6tLhrM@cw_b9kL-'
    '#jRLDTQUfi>HzpD=u`6fBfBnpujq-ml8TwQsRf9b6kP_nW!M=P1oWuX{f*$Po#%0T@^Qd5Zt{gk1aC^Y4y#NGe{enk@DD^05Da~X'
    'D;wC6dX)MhozY_wUJC|k~kw)K*ZfQh>L0etKec@}m|JR8=B02Poys881>^E0qeg~>AXKRprMRET(}u)tjWh&)G>a%2@-'
    'mO<fMhiB^XmK^*K3wm;uU^VoRcfROzloVTC3)z`T?8GD@frhA}&+<Y{DSQ>VGycmGnKSsUoE?K&bLL#C<^QsCKTTSiT9AH_8YA`f'
    '=Fma44E>uw*bL9YI+h!f7SVT@VZ`kr&S5Iy-SENEu%XRTgx3%j*T^O_gQ?tRO3-'
    '1+(Rcf~n4dr`w45sm!pb1^t`w>lSpy1Id&Hx{(FC3&h`4#$+`VmYZDeO)YJl>8p0y-'
    'hNVMlvZ3@UNOSEQWdL5Fmt+AnS5GcBl!?+k50!7qJY0@z1)^Tz{yN;F80$oJO3yGpoZQgRtNbsIM*L4vwLXN>ed>%t6=hio(=(38'
    ')zhtLvddXClNUVp#k~xx7%nqtQ?IoNDR(~I`oO&|pp9_p9qMLr)nLoDnyQZwik_H?av*Y205&rW`<PA)>G5G3W_|KW0FYG{TmA}8'
    'Zd)sUHV{rd#FYe4_-*~;6+Z1`dx#^F{-zaDwkJ1nc?<W@kQ-'
    '}LYi2D7ow2|M9|6WwX_Itp#kxZ|+1`S%hZ56MfPR}$#vbAwB05}v7VRGsl4A7nHZPzsqYvF)`yGl9{2-'
    '$`kgJs{}$i@J#*Q_EMR%lSzy~6ABXa2*h8VqfoipAg$2R82~+>Ym>@+~*NibT5ZZ}pb6=j-'
    '597mSzKC~sgchouVSs8lIT%Ux;IemYLeo59Y<bp@xDcUdQApT4|zm-'
    'UBm_KiQ}1|okjqI}~Sn#u47KnFf?`kQ|+`gL5E_I%e;sqUAje7PKz@&`tS_)b`Gali-'
    'aL8T8@<(h5%r-#@SBkKjsw4v(LNVn*c1i3D;QjFk2`)W9V1_4zA=DLTOU7tFHHH_}>rkWh-nx=$gnZ~R`ICr0KrYwE_UFnd-jciR'
    '__6e7rp;74(0SN<+!`a)LgEsS%ZRj31^#(TfMn$TPZHoW+#&A!#b$5qnhe(*eQN;hhgZ#n0xDwEM>_zF2_D~gyYWrYK;lb)A@6rU'
    'OQ|=Swdx_0~mjwO<FKD@^M2Qaw8ax_+?1AZoy+<$)2{qgSGQxVd5>YeO<v5mruH<!tA!Ib+@`F@Elz}?KVA1bISwpMIYD>3{nkxY'
    '(VRwJS=*Q;&zu+ij@}i|cd|+v*guLL*|0gGvzlUTj867up<`cEqY6*@lZPs)>R;<%DrjiaDlsF3Wgx4Bucu|%|@9V8p%cDxgVvUL'
    '8Y$UXXuK$Bj_p#Z4aB6VhxrWGSFy#i1932~rMa{8TEY|fJpfP7@lG=nZ?!gG9oiPnz_kvn6U-'
    '}8ZdR4(GkAY1uoyDA<$mS2~h}=B+0$=#qcBm2zEG*hpIqNio>B7s<TCk>8fS8)>L%X+E@_Y8~*tr+u-'
    'a4VqjP|wfI(NRtfNjE+%?V9qv`-vg{qSP@+%@=Z2Np9h62et1CdD!{mKWde{CXD~5uSODBd6ot=Qt5MK}4L$Q;x@-'
    ';~wj{J~~cwj<dMqcWkV^cc#5WA>f23w&OKtEH8b)WuVIH1su=X#gDoA%158BzWokI<>N79D64BUX5m6-'
    'tbKE_vv?EVQ07M?C&0ID_pWXGC^u&3$_?x(BhT|#=k}M%n@>-*kKd8stlU52d4p*H)pqy?=iE}>vm;%`g@|y-'
    '%h+%{A|i#(lmSypoPZI@kCU0;?5)n_Q!AH`tt?$1<_@s?haa}jzYA|WS01;oT=?z5rS`R-'
    'R<EBJ=AeAbi)Y&Jf9vc`axGE9Jt|2YiJ9ge(B&BBXLsXe7V3=}29XrW6ER0z;{f_MG|E6(ie+ep@{PH-)lQ&)H)CW-'
    'S{1rp!bYRiw3E+M%3T&uV%9}WXht)`iPI0vv3UI7%MUNEKEC7u1)|usGYF-#_d6G^uY8OVha6zc0jm-sGf(t0r2L4gkEQE`s2n-'
    '6Goc<VRD-!DC=)d!St*pJpAi<dyx>6BNNmalV6{AtzzcbEZ4$>JqA=n-'
    'C<hRoirBQ<Gp5`o{1+K7GYkWI#5(YT;Nd@qsR&;BWkUJgd;YSAN65875)P<f<3)x5JP>lQBE(3Lv1jCZ)4-'
    'aaKixim2A6B;F|6C##cP<B74|khe!l$hOy|<$&Y3TNdvH?8VaL<&T>g>p_wj!pJ?5+vyI&8p^Yd>HPN|V-qr59zGb(q}shh-'
    's5=A@p+xDs@5m-4#p(?VSJ0J8+led(+!{|}Rtz|1%iYoe(NvcPr5AP(-'
    'iW;zYUFYnF?WJ?L(}<KHC<(augEkm!t(E)l!uhiN_)6#WG0ac8bWS)*R1Xk_aaG38R8r(GRFF0kGLOhPHR|drNGG10#v0n^Tpw}3'
    'r;2@<IMjqw65}2V1NqQGhKdrFIwU6=8XNO_{`QI6Hj&U=N^UM)vQ?^;7GIzNtI-'
    '08p#bPjdTtknPG11*@ZLSy_k92w00f*2VmG)Ir)o20aaSffo2X2;$_-'
    'y^{OM+kq6PaC_0n9*l$jx?;5i{V)YD<Mpvb~fG+WG)eTkbEnB4wE%No=bUu;}@%c-'
    '3SNwDX)g3LJYCF>L?<t4R;zTVs}CQ!y~kU)Csv*TfyL*$4HGvLF^leNYn6>cr0O!Y|>fX>=U&ItH_Oj4oWB4&>bd2tu|N7rBv`W_'
    '+NqJCNxDcm_PO?IKDe9C;f*twd~+)K%*3_o(-'
    'HMc?F2b%yAe1s9Bzc6kw@v{h`MvI<(s|WRFDpavtrIvB2YOTVw^h$zvsoW}5rd4QHN=*rz#R^7{w$o5g;4dY^H=Sg7LRnbUkE9a3'
    'g2*sorbYGr=qTD&D7Jf^x5_i>5m?k7fdMC8G4RCW@|dv~-'
    'S7n(Df_%z9nS1(aF~NX8knfWHoOxvC#b@~kEyW{QB99#@u|@2&G$Q>+<>!h_3q8~x$oPTu690swDSJHJ4b<FpI&+UUi+tamKV=*A'
    '8^WYLTdPpOyjZ3?ek|b;rZiBt2e*tymP#B5?Xj9T04J6T?hbT)-'
    'z$smh74GAOHAA9u(}NZVlk<slGaY<QSj{e9D(9g~>ds6v7dDEs6xR>M*3ZW2CA9#f8syaB=S*%VOP}v@38L<%WlLPZuU}Z$yF1sy'
    '_n{O)ueT(oP}6uaau<P$|hQC&%#s#KXWGm}7o{|CA18jEI*7Me*B`C3x>1@-'
    '$9uN3^+_?bNxLIoFnqGyNqrXt3|YLj9pI`SxJ5*+eGi&D^2s5NENm4x5L6SBD6%jdeJ=(0hkEy>_>zONRp5PI}wcCV^(JN~9LlL{'
    'M7jw~id?f>A_9yfB%r6$?0QF%~c0h|e%B9sLoBwPEix%FVLotP@}H8<|!cKx#a~;Zty$H(T*ENNg*|udkf`p|f<J?ar2$t}WmH6j'
    ')NM+CF}=^N&-'
    'V#pCTWAFq9XdhMG}+9yw}oO%zaoTs_Y$@A@#7m*TP{;_j;iQ599vVG+!5Iqo%vB0IPYe$bV!2<dN|Ni&Ux6K4fjYK2i$+IX(vT6t'
    '16zu`~tXFs;M5rOl*z+98a!wa~Y__lcyn5$r{}q^BOlMjIqtmL?19j!hU2v0i5aSDta+qeIQ7~&%llgkN(dg2$b}&5yswYjq3Q-'
    'u2WrziT@OFD~5l@UT(pnm7B%4Xba=m0}M+u`5LgrP}9Lf`?kk3cD+;(~Ok=<{;Y-7D1rqsUno^B=^7-'
    'P>6mo_XQgoB+;cGYjTvUD8gQK1Y+XBS+xX^^&J=J%t8J5Wq=YA?Id^@46aqAC&6XxGIP<X21UX*;0_Nu^pUFEGvT1?S*c$nV{`d)'
    'sTIS&lL&q?jX5Kw)?ZwafEVNYFr{en4cA5`MSTez4R&`ETF};c<EKXy?Z-'
    'fWV?c@zPcNN>p^^{>AoJw|{$Z(s^UWW3i;HWD&<9illisb?CM|kNSp6xv8Tt;#vr+XwTIy4MkCiD3(2Wa-'
    'INKj7AKP{!-`47kE;mFogY+%^VGcQ68r50q9hzK{AG%-9BU-Jc!rSh8COL%Sbm)0bOe2SlQk{sWw@wA?s)uzKneNS(Ksl(8F7tQl'
    '(KYw(@i3MrGnqI6oW3(FR=NiC*%v+OPf_O%!LLO6EU7a^xkzL;mPz!Pns3_j2DlI~Rv6Z+L*m5zqdBF@Oxj2oCt(K5-'
    'ldw)*($^1aW26JaGg>>J=xctfnd_x<Y953AR|>Rde!n}bGYnXoJTEXvwD-vaj%+W*SawS^G2ee<59f8Y)~mrr4b4}WT3dw1nL>AS'
    'Ceh8yzA7o9uzfkW}#_y;ZildS>Hhi1~t0+>&*061PsXV+y7o@@jAcIJjSYQqQ|60F;mtGrI~rNq-KKi@}Od2b0&7BGX!Et60ro)0'
    'e~YfA-C)IIw(pbOv!-w83UcP{*kk1v^q+SjclEmvz*q<`Ti3XN`d&~l+soKhuFN-'
    '=kEwgRva3b6X5W%^Z;Zz&449(7k5{DS_llA?LZ!Ljv!0QXBSYX'
)
_ywz_mod = None
_ywz_spider = None
_ywz_lock = _ywz_threading.Lock()



# -15 央视线15台：直签票过期续票（只动 direct 模式，cast 的 CCTV15音乐不动）
def _ywz_direct15_install(mod):
    """名字带 -15 的15个直签台共用 ysp 直签链路：票缓存300秒、后台
    提前续签被禁、旧票失败后30秒冷却还一直回旧清单，官方分片一过期
    就连续403停播。这里缩短票龄、恢复后台提前续签、旧票一失效立即
    强制重签，且不让死清单一直顶着。"""
    _code = r'''
# 票有效期约 120 秒（atime=120）。签名频次再压一档：缓存 110 秒、
# 75 秒龄后台提前换票；连续失败进入 60 秒"风控退避"，期间只重拉
# 子清单不打签名，等官方限流自然解除，避免越失败越签、越签越被封。
_YSP15_TTL = 110.0
_YSP15_RENEW_AGE = 75.0
_ysp15_force_at = {}   # local -> 上次强制现签时刻，防并发惊群/签名频控
_ysp15_penalty = {}    # local -> 退避截止时刻（疑似被风控）


def _ysp15_in_penalty(local):
    return time.time() < _ysp15_penalty.get(local, 0)


def _ysp15_penalize(local, secs=60.0):
    _ysp15_penalty[local] = time.time() + secs


def _ysp15_seg_expiring(st):
    """清单里官方分片签名快到期（<25秒）就提前换票，别等 403 才转圈。"""
    txt = st.get('list_text') or ''
    now = time.time()
    best = 0.0
    for m in re.finditer(r'(?<!\d)(1[6-9]\d{8}|20\d{8})(?!\d)', txt):
        try:
            v = int(m.group(1))
        except Exception:
            continue
        if now < v < now + 86400 and (not best or v < best):
            best = v
    return bool(best and best - now < 25.0)


def _ysp_sign_entries(cid, force=False, _renew=False):
    row = next((r for r in _ysp_CHANNELS if r[0] == cid), None)
    if not row:
        return []
    with _ysp_entry_lock:
        hit = _ysp_entry_cache.get(cid)
        if hit and not force and not _renew:
            age = time.time() - hit[1]
            if age < _YSP15_TTL:
                if age > _YSP15_RENEW_AGE and cid not in _ysp_entry_renewing:
                    _ysp_entry_renewing.add(cid)
                    threading.Thread(target=_ysp_entry_renew, args=(cid,),
                                     daemon=True).start()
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


_orig_fetch_once_15 = _relay_fetch_once

def _relay_fetch_once(st, force=False):
    local = st.get('local')
    if st.get('mode') == 'direct' and not force:
        # 子清单票失效 / 分片签名快到期 -> 提前换票。
        # 关键：不清空 media，保留"重拉子清单"这条最省签名的兜底路径
        bad = _ysp15_seg_expiring(st)
        media = st.get('media')
        if media and not bad:
            try:
                _s, _t, _f = _relay_fetch_list(
                    media, {'User-Agent': 'qqlive',
                            'Referer': 'https://live.cctv.cn/'})
                if _s in (401, 403, 404):
                    bad = True
            except Exception:
                pass
        if bad and not _ysp15_in_penalty(local) \
                and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
            _ysp15_force_at[local] = time.time()
            with _ysp_entry_lock:
                _ysp_entry_cache.pop(local, None)
            st['cooldown'] = 0.0
            force = True
    try:
        return _orig_fetch_once_15(st, force=force)
    except Exception:
        if st.get('mode') == 'direct' and force:
            # 强制现签本身失败（不论由谁发起）= 疑似风控，停签60秒
            _ysp15_penalize(local)
            raise
        if st.get('mode') == 'direct' and not force \
                and not _ysp15_in_penalty(local) \
                and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
            _ysp15_force_at[local] = time.time()
            st['cooldown'] = 0.0
            with _ysp_entry_lock:
                _ysp_entry_cache.pop(local, None)
            # media 保留：万一这次现签撞频控，下轮还能重拉子清单续上
            try:
                return _orig_fetch_once_15(st, force=True)
            except Exception:
                _ysp15_penalize(local)   # 现签都失败=疑似风控，停签60秒
                raise
        raise


_orig_refresh_15 = _relay_refresh

def _relay_refresh(st, force=False):
    ok = _orig_refresh_15(st, force=force)
    if ok:
        _ysp15_penalty.pop(st.get('local'), None)   # 续上即解除退避
        return True
    if st.get('mode') != 'direct':
        return False
    # 原逻辑失败设30秒冷却且旧清单一直回200，播放器拿过期分片就转圈；
    # 这里短退避再强制换一次，media 保留，恢复不了下个轮询继续试。
    st['cooldown'] = 0.0
    local = st.get('local')
    if not _ysp15_in_penalty(local) \
            and time.time() - _ysp15_force_at.get(local, 0) >= 3.0:
        _ysp15_force_at[local] = time.time()
        with _ysp_entry_lock:
            _ysp_entry_cache.pop(local, None)
        try:
            _relay_fetch_once(st, force=True)
            _ysp15_penalty.pop(local, None)
            return True
        except Exception:
            _ysp15_penalize(local)
    st['cooldown'] = time.time() + 3.0   # 只拦重复现签，不拦子清单重拉
    return False


_orig_unified_serve_15 = _relay_unified_serve

def _relay_unified_serve(handler, path):
    parts = [urllib.parse.unquote(p) for p in path.split('/') if p]
    if len(parts) == 3 and parts[0] == 'relay' \
            and parts[2] == 'index.m3u8' \
            and parts[1] in _YSP_DIRECT_IDS:
        st = _relay_state_of(parts[1])
        age = time.time() - st['list_at']
        if st['list_text'] and age > max(45.0, st['target'] * 6):
            # 死清单顶太久：强制换票。退避期不打签名，先给宽限让
            # 后台安静重拉子清单；宽限仍续不上才 502 让壳重拉，
            # 避免一撞风控就立刻弹"链接过期"、又触发一轮新点台签名。
            st['cooldown'] = 0.0
            if not _ysp15_in_penalty(parts[1]) and age < 90.0:
                with _ysp_entry_lock:
                    _ysp_entry_cache.pop(parts[1], None)
                try:
                    _relay_fetch_once(st, force=True)
                except Exception:
                    _ysp15_penalize(parts[1])
            elif age >= 90.0:
                return handler._send(502, 'ticket expired', 'text/plain')
    return _orig_unified_serve_15(handler, path)
'''
    exec(compile(_code, 'ywz_direct15', 'exec'), mod.__dict__)


# 大连78：新动态鉴权（探针验通），只换大连 resolve
def _ywz_dl_install(mod):
    _code = "# ---------------- 大连新动态鉴权 ----------------\n_dalian_session_cache = [0, '', '', '', 0]  # timeout_ms,token,key,secret,offset_ms\n\n\ndef _dalian_request_json(url, headers, deadline, method='GET', data=None):\n    import json as _json\n    import time as _time\n    import urllib.request as _ur\n    req = _ur.Request(url, headers=headers, method=method, data=data)\n    timeout = max(0.5, min(8.0, deadline - _time.monotonic()))\n    with _ur.urlopen(req, timeout=timeout) as resp:\n        return _json.loads(resp.read(262144).decode('utf-8', 'replace'))\n\n\ndef _dalian_enc04(key, plaintext):\n    return '04' + _dalian_sm2_encrypt(key, plaintext)\n\n\ndef _dalian_decode(payload, private_scalar):\n    import json as _json\n    if int(payload.get('status') if payload.get('status') is not None\n           else -1) != 0 or not isinstance(payload.get('data'), str):\n        raise ValueError('status')\n    return _json.loads(\n        _dalian_sm2_decrypt(private_scalar, payload['data']).decode('utf-8'))\n\n\ndef _dalian_session(deadline, force=False):\n    import json as _json\n    import re as _re\n    import time as _time\n    import urllib.parse as _up\n    now_ms = int(_time.time() * 1000)\n    if not force and _dalian_session_cache[1] \\\n            and _dalian_session_cache[0] > now_ms + 30000:\n        return tuple(_dalian_session_cache)\n    private_scalar = _dalian_sm2_random_scalar()\n    public_point = _dalian_sm2_mul(private_scalar, _dalian_SM2_G)\n    public_key = '04%064x%064x' % public_point\n    base_headers = {'Accept': 'application/json',\n                    'User-Agent': _dalian_UA,\n                    'Content-Type': 'application/json'}\n    time_payload = _dalian_request_json(\n        _dalian_API_ORIGIN + '/app/time', base_headers, deadline)\n    if int(time_payload.get('status') if time_payload.get('status')\n           is not None else -1) != 0 \\\n            or not isinstance(time_payload.get('data'), int):\n        raise ValueError('time')\n    offset_ms = time_payload['data'] - int(_time.time() * 1000)\n    meta_payload = _dalian_request_json(\n        _dalian_API_ORIGIN + '/app/security/keySecret', base_headers,\n        deadline, method='POST',\n        data=_json.dumps({'publicKey': public_key}).encode())\n    meta = _dalian_decode(meta_payload, private_scalar)\n    key = str(meta.get('key') or '')\n    secret = str(meta.get('secret') or '')\n    if not _re.fullmatch(r'04[0-9a-f]{128}', key, _re.I) or not secret:\n        raise ValueError('dynamic key')\n    received_ms = int(_time.time() * 1000)\n    query = _up.urlencode({\n        'type': _dalian_enc04(key, 'app'),\n        'publicKey': _dalian_enc04(key, public_key),\n        'key': _dalian_enc04(key, _dalian_APP_KEY),\n        'secret': _dalian_enc04(key, secret),\n    })\n    token_payload = _dalian_request_json(\n        _dalian_API_ORIGIN + '/app/security/token?' + query,\n        {'Accept': 'application/json', 'User-Agent': _dalian_UA,\n         'ticketV2': 'no',\n         'Content-Type': 'application/x-www-form-urlencoded'}, deadline)\n    decoded = _dalian_decode(token_payload, private_scalar)\n    token = str(decoded.get('token') or '')\n    timeout = int(decoded.get('timeout') or 0) - offset_ms\n    expire = meta.get('expire')\n    if isinstance(expire, (int, float)) and expire > 0:\n        key_timeout = int(expire - offset_ms) if expire > 1e12 \\\n            else received_ms + int(expire * 1000)\n        timeout = min(timeout, key_timeout)\n    if not _re.fullmatch(r'app\\.[A-Za-z0-9.]+', token) \\\n            or timeout <= int(_time.time() * 1000):\n        raise ValueError('token content')\n    _dalian_session_cache[:] = [timeout, token, key, secret, offset_ms]\n    return tuple(_dalian_session_cache)\n\n\ndef _dalianresolve(local_id):\n    import json as _json\n    import re as _re\n    import time as _time\n    import urllib.parse as _up\n    try:\n        param = None\n        for row in _dalianCHANNELS:\n            if row[0] == local_id:\n                param = row[3]\n                break\n        if not param:\n            return ('', {})\n        deadline = _time.monotonic() + 12.0\n        for attempt in (0, 1):\n            _timeout, token, key, secret, offset_ms = _dalian_session(\n                deadline, force=bool(attempt))\n            timestamp = int(_time.time() * 1000) + offset_ms\n            ticket = _dalian_enc04(key, _json.dumps(\n                {'token': token, 'secret': secret,\n                 'timestamp': timestamp}, separators=(',', ':')))\n            query = _up.urlencode({\n                'type': '1', 'siteId': '1', 'siteID': '1',\n                'siteid': '1', 'appID': '1', 'timestamp': timestamp})\n            payload = _dalian_request_json(\n                _dalian_API_ORIGIN + '/app/tv/channels?' + query,\n                {'Accept': 'application/json', 'User-Agent': _dalian_UA,\n                 'Content-Type': 'application/json',\n                 'ticketV2': ticket, 'source': 'APP'}, deadline)\n            status = int(payload.get('status')\n                         if payload.get('status') is not None else -1)\n            if status == 401 and attempt == 0:\n                continue\n            if status != 0:\n                return ('', {})\n            channels = (payload.get('data') or {}).get('channels') or []\n            for channel in channels:\n                if int(channel.get('id') or 0) != int(local_id):\n                    continue\n                if int(channel.get('siteID') or 0) != 1 \\\n                        or int(channel.get('type') or 0) != 1:\n                    return ('', {})\n                if str(channel.get('name') or '').strip() != param:\n                    return ('', {})\n                url = str(channel.get('liveUrl') or '')\n                parts = _up.urlsplit(url)\n                if parts.scheme != 'https' \\\n                        or parts.hostname != 'livepull.dlrm.cn' \\\n                        or not _re.fullmatch(\n                            r'/dlrm/[0-9a-f-]{36}\\.m3u8', parts.path, _re.I):\n                    return ('', {})\n                qs = dict(_up.parse_qsl(parts.query))\n                if set(qs) != {'txSecret', 'txTime'} \\\n                        or not _re.fullmatch(r'[0-9a-f]{64}',\n                                             qs.get('txSecret', ''), _re.I) \\\n                        or not _re.fullmatch(r'[0-9a-f]{8}',\n                                             qs.get('txTime', ''), _re.I):\n                    return ('', {})\n                if int(qs['txTime'], 16) <= int(_time.time()) + 60:\n                    return ('', {})\n                return (url, {'Referer': _dalian_API_ORIGIN + '/',\n                              'User-Agent': _dalian_UA})\n            return ('', {})\n        return ('', {})\n    except Exception:\n        return ('', {})\n"
    exec(compile(_code, 'dalian78', 'exec'), mod.__dict__)
    mod._XQ_MODULES[:] = [(k, c, mod._dalianresolve if k == 'dalian' else f) for k, c, f in mod._XQ_MODULES]

def _ywz_load():
    global _ywz_mod, _ywz_spider
    if _ywz_mod is not None:
        return _ywz_mod
    with _ywz_lock:
        if _ywz_mod is not None:
            return _ywz_mod
        src = _ywz_zlib.decompress(
            _ywz_b64.b85decode(_YWZ_SRC_B85.encode())).decode('utf-8')
        mod = _ywz_types.ModuleType('_ywz54_embedded')
        _ywz_sys.modules['_ywz54_embedded'] = mod
        exec(compile(src, 'ywz54', 'exec'), mod.__dict__)
        mod._YSP_DIRECT_IDS.add('fjdnhz')  # 东南卫视源一央视线走直签中转
        mod._YSP_DIRECT_IDS.add('nxws')  # 宁夏卫视源一央视线走直签中转
        mod._YSP_DIRECT_IDS.add('xjws')  # 新疆卫视源一央视线走直签中转
        mod._YSP_DIRECT_IDS.add('lnws')  # 辽宁卫视源一央视线走直签中转
        _ywz_dl_install(mod)  # 大连3台新动态鉴权
        _ywz_gx_install(mod)  # 广西7台中转优化：缓存/预取/重试，只管广西路
        _ywz_xj_install(mod)  # 新疆62材料还原宽容版，只管新疆路
        _ywz_direct15_install(mod)  # -15央视线15台续票，只管直签路
        _ywz_spider = mod.Spider()
        _ywz_mod = mod
        return mod


def _ywz_start():
    """init 时调用：加载模块并起本机服务，不取票不预取。"""
    try:
        mod = _ywz_load()
    except Exception:
        return
    for fn in ('_relay_start', '_df_start'):
        try:
            getattr(mod, fn)()
        except Exception:
            pass


def _ywz_play_url(sid, host):
    if sid.startswith('ysp:'):
        return 'http://127.0.0.1:%d/relay/%s/index.m3u8' % (
            _ywz_mod._RELAY_PORT, sid[4:])
    if sid == 'gx:0':
        # 广西卫视点台时再查官方行：加密清单为空则走明文清单，
        # 其它广西台仍直达本机中转，不在刷名单时取票。
        return 'http://%s/ywzplay?sid=%s' % (
            host, _ywz_parse.quote(sid, safe=''))
    if sid.startswith(('qd:', 'sz:', 'gx:', 'gdy:')):
        pre, rest = sid.split(':', 1)
        return 'http://127.0.0.1:%d/%s/%s.m3u8' % (
            _ywz_mod._df_start(), pre, rest)
    return 'http://%s/ywzplay?sid=%s' % (host, _ywz_parse.quote(sid, safe=''))


def _ywz_m3u_text(host):
    mod = _ywz_load()
    lines = ['#EXTM3U']
    hb_done = False
    for x in mod._all_list():
        # 新疆省级6台89加回：62宽容版resolve探针7验通
        logo = ''
        grp = '央视频道93' if x['_grp'] == '央视频道54' else x['_grp']
        if grp == '河北' and not hb_done:
            hb_done = True
            # 河北省级除卫视外5台进河北分组（卫视只在卫视频道），组变8台
            for hb_name in _YWZ_HB_ORDER[1:]:
                disp = hb_name
                lines.append('#EXTINF:-1 tvg-logo="%s" group-title="河北",%s'
                             % (logo, disp))
                lines.append(_ywz_play_url('hb:' + hb_name, host))
        name = '东南卫视 -15' if x['vod_name'] == '东南卫视' else (
            '宁夏卫视 -15' if x['vod_name'] == '宁夏卫视' else (
                '新疆卫视 -15' if x['vod_name'] == '新疆卫视' else (
                    '辽宁卫视 -15' if x['vod_name'] == '辽宁卫视'
                    else x['vod_name'].replace(' -11', ' -15'))))
        lines.append('#EXTINF:-1 tvg-logo="%s" group-title="%s",%s'
                     % (logo, grp, name))
        if x['vod_name'] in ('东南卫视', '宁夏卫视', '新疆卫视', '辽宁卫视'):
            lines.append(_ywz_play_url(
                {'东南卫视': 'ysp:fjdnhz', '宁夏卫视': 'ysp:nxws',
                 '新疆卫视': 'ysp:xjws', '辽宁卫视': 'ysp:lnws'}[x['vod_name']],
                host))
            lines.append('#EXTINF:-1 tvg-logo="%s" group-title="%s",%s'
                         % (logo, grp, name))
        if x['vod_name'] == '河北卫视 -11':
            # 河北卫视 -15同名双线：源一央视线（主线），源二本省线
            lines.append(_ywz_play_url(x['vod_id'], host))
            lines.append('#EXTINF:-1 tvg-logo="%s" group-title="%s",%s'
                         % (logo, grp, name))
            lines.append(_ywz_play_url('hb:河北卫视', host))
        else:
            lines.append(_ywz_play_url(x['vod_id'], host))
    return '\n'.join(lines) + '\n'


def _ywz_b64e(s):
    return _ywz_b64.urlsafe_b64encode(s.encode()).decode().rstrip('=')


def _ywz_b64d(s):
    return _ywz_b64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode()


def _ywz_rewrite(text, base_url, host, header, mark=''):
    h = _ywz_b64e(_ywz_json.dumps(header or {}))
    def prox(u):
        return 'http://%s/ywzseg?u=%s&h=%s%s' % (
            host, _ywz_b64e(u), h, '&zj=1' if mark == 'zj' else '')
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % prox(
                                  _ywz_parse.urljoin(base_url, m.group(2))),
                              line))
        else:
            out.append(prox(_ywz_parse.urljoin(base_url, line)))
    return '\n'.join(out) + '\n'


def _ywz_fetch(url, header, timeout=12):
    h = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}
    h.update(header or {})
    req = _ywz_req.Request(url, headers=h)
    with _ywz_req.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get('Content-Type') or '', r.read(), r.geturl()



# 新疆62：官网包结构变化后材料还原宽容版。只换新疆 resolve，
# 脚本入口多形态、材料分包合并、轮转暴力还原（不依赖校验表达式）、
# 公钥转义形态、日期兜底；其它台不动。
def _ywz_xj_extract(mod, bundle, date):
    import json as _j, re as _re
    _id = r'[A-Za-z_$][\w$]*'
    _b = bundle.replace('\\n', '\n').replace('\\r', '\r')
    _pk = _re.search(
        r'-----BEGIN (?:RSA )?PUBLIC KEY-----\s*(?:[A-Za-z0-9+/=]{1,80}\s*)+'
        r'-----END (?:RSA )?PUBLIC KEY-----', _b)
    if not _pk:
        raise ValueError('no public key')
    _pk_text = _pk.group(0)
    if 'RSA PUBLIC KEY' in _pk_text:
        _body = ''.join(_pk_text.splitlines()[1:-1])
        _pk_text = ('-----BEGIN PUBLIC KEY-----\n' + _body +
                    '\n-----END PUBLIC KEY-----')

    def _scan_array(_start):
        _depth, _q, _esc, _i = 0, '', False, _start
        while _i < len(bundle):
            _ch = bundle[_i]
            if _q:
                if _esc:
                    _esc = False
                elif _ch == '\\':
                    _esc = True
                elif _ch == _q:
                    _q = ''
            elif _ch in ('"', "'", '`'):
                _q = _ch
            elif _ch == '[':
                _depth += 1
            elif _ch == ']':
                _depth -= 1
                if _depth == 0:
                    return bundle[_start:_i + 1]
            _i += 1
        return None

    _arrays = []
    for _m in _re.finditer(
            r'function\s+(%s)\s*\(\s*\)\s*\{\s*(?:const|let|var)\s+(%s)\s*=\s*\['
            % (_id, _id), bundle):
        _txt = _scan_array(_m.end() - 1)
        if _txt:
            _arrays.append((_m.group(1), _txt))
    for _m in _re.finditer(
            r'(?:const|let|var)\s+(%s)\s*=\s*\[' % _id, bundle):
        _txt = _scan_array(_m.end() - 1)
        if _txt and len(_txt) > 200:
            _arrays.append((_m.group(1), _txt))

    _str = r'''(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')'''
    _entries = []
    _assign_re = _re.compile(
        r'(%s)(?:\.(%s)|\[\s*(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\))\s*\])'
        r'\s*=\s*(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\)|(-?(?:0[xX][0-9a-fA-F]+|\d+)))'
        % (_id, _id, _str, _id, _str, _id))
    for _m in _assign_re.finditer(bundle):
        _g = _m.groups()
        _key = _g[1] or _g[2] or _g[3]
        _entries.append((_m.start(), _g[0], _key,
                         int(_g[4], 0) if _g[4] else None,
                         _g[5] if _g[5] is not None else _g[6],
                         int(_g[7], 0) if _g[7] else None,
                         int(_g[8], 0) if _g[8] else None))
    _pair_re = _re.compile(
        r'[{,]\s*(?:(date|random_string|random_number)'
        r'|["\'](date|random_string|random_number)["\']'
        r'|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\))\s*:\s*'
        r'(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\)|(-?(?:0[xX][0-9a-fA-F]+|\d+)))'
        % (_id, _str, _id))
    for _m in _pair_re.finditer(bundle):
        _g = _m.groups()
        _entries.append((_m.start(), '', _g[0] or _g[1],
                         int(_g[2], 0) if _g[2] else None,
                         _g[3] if _g[3] is not None else _g[4],
                         int(_g[5], 0) if _g[5] else None,
                         int(_g[6], 0) if _g[6] else None))
    _entries.sort(key=lambda x: x[0])

    def _configs_for(_vals, _rot):
        _n = len(_vals)
        def _dec(_idx):
            return _vals[(_idx + _rot) % _n]
        _out, _cur, _cur_obj, _cur_pos = [], {}, None, -10 ** 9
        def _flush():
            if len(_cur) == 3:
                _d = _cur.get('date')
                _tok = _cur.get('random_string')
                _num = _cur.get('random_number')
                if isinstance(_d, str) and _re.match(r'^\d{4}-\d{2}-\d{2}$', _d) \
                        and isinstance(_tok, str) and len(_tok) >= 16 \
                        and _re.match(r'^[A-Za-z0-9]+$', _tok) \
                        and isinstance(_num, int) and 0 <= _num < len(_tok):
                    _out.append({'date': _d, 'random_string': _tok,
                                 'random_number': _num})
        for _pos, _obj, _key, _kidx, _lit, _vidx, _num in _entries:
            _k = _dec(_kidx) if _kidx is not None else _key
            if _k not in ('date', 'random_string', 'random_number'):
                continue
            if _vidx is not None:
                _v = _dec(_vidx)
            elif _lit is not None:
                _v = mod._xinjiang_unescape(_lit)
            else:
                _v = _num
            if _k == 'random_number' and isinstance(_v, str) \
                    and _re.match(r'^-?\d+$', _v):
                _v = int(_v)
            if _obj != _cur_obj or _pos - _cur_pos > 2000 or _k in _cur:
                _flush()
                _cur, _cur_obj = {}, _obj
            _cur[_k] = _v
            _cur_pos = _pos
        _flush()
        return _out

    _all = []
    _seen = set()
    for _name, _txt in _arrays:
        _vals = mod._xinjiang_parse_array(_txt)
        if not _vals or len(_vals) < 4:
            continue
        if not ({'date', 'random_string', 'random_number'} & set(
                x for x in _vals if isinstance(x, str))):
            continue
        for _rot in range(len(_vals)):
            for _cfg in _configs_for(_vals, _rot):
                _sig = (_cfg['date'], _cfg['random_string'],
                        _cfg['random_number'])
                if _sig not in _seen:
                    _seen.add(_sig)
                    _all.append(_cfg)
    if not _all:
        # 无字符串表时试纯明文记录
        for _cfg in _configs_for(['date', 'random_string',
                                  'random_number', 'x'], 0):
            _all.append(_cfg)
    if not _all:
        raise ValueError('no signing config')
    _exact = [c for c in _all if c['date'] == date]
    if _exact:
        _pick = _exact[0]
    else:
        _past = [c for c in _all if c['date'] < date]
        _pick = (max(_past, key=lambda c: c['date']) if _past
                 else min(_all, key=lambda c: c['date']))
    _pick = dict(_pick)
    _pick['public_key'] = _pk_text
    return _pick


def _ywz_xj_install(mod):
    if getattr(mod, '_xj62_installed', False):
        return
    mod._xj62_installed = True

    def _resolve_once(local_id, _dl=None):
        import hashlib as _h, json as _j, random as _rnd, re as _re
        import time as _t, urllib.request as _u
        from urllib.parse import urlparse as _up, urljoin as _uj
        from urllib.parse import urlencode as _ue
        _row = next((r for r in mod._xinjiangCHANNELS
                     if r[0] == local_id), None)
        if not _row:
            return ('', {})
        _cid, _call, _path = _row[3]
        _page = 'https://www.xjtvs.com.cn/column/tv/434'
        _ua = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
               'AppleWebKit/537.36 (KHTML, like Gecko) '
               'Chrome/140.0.0.0 Safari/537.36')
        if _dl is None:
            _dl = _t.monotonic() + 25

        def _get(_url, _headers=None, _cap=4194304):
            _to = _dl - _t.monotonic()
            if _to <= 0.1:
                raise TimeoutError
            _hd = {'User-Agent': _ua}
            _hd.update(_headers or {})
            with _u.urlopen(_u.Request(_url, headers=_hd),
                            timeout=_to) as _r:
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
            _date = _t.strftime('%Y-%m-%d',
                                _t.gmtime(_t.time() + 28800))
            _cache = getattr(_resolve_once, '_cache', None)
            if not _cache or _cache.get('date') != _date \
                    or _cache.get('exp', 0) < _t.time():
                _html = _get(_page)
                _scripts = []
                for _src in _re.findall(
                        r'(?:src|href)=["\']([^"\']+)["\']', _html, _re.I):
                    _abs = _uj(_page, _src)
                    _sp = _up(_abs)
                    if _sp.scheme == 'https' \
                            and _sp.hostname == 'www.xjtvs.com.cn' \
                            and '/_nuxt/' in _sp.path \
                            and _sp.path.endswith('.js') \
                            and _abs not in _scripts:
                        _scripts.append(_abs)
                _bundles = [_html]
                for _surl in _scripts[:48]:
                    try:
                        _bundles.append(_get(_surl))
                    except Exception:
                        continue
                _material = None
                _cands = [b for b in _bundles
                          if 'TVChannelList' in b
                          or 'PUBLIC KEY' in b
                          or 'random_string' in b]
                for _bundle in _cands + ['\n'.join(_bundles)]:
                    try:
                        _material = _ywz_xj_extract(mod, _bundle, _date)
                    except Exception:
                        continue
                    if _material:
                        break
                if not _material:
                    return ('', {})
                _cache = {'date': _date, 'material': _material,
                          'exp': _t.time() + 21600}
                _resolve_once._cache = _cache
            _mat = _cache['material']
            _stamp_d = _j.loads(_get(
                'https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true'))
            _stamp = str(_stamp_d.get('data') or '')
            if not _re.match(r'^\d{10,16}$', _stamp):
                return ('', {})
            _now_ms = int(_t.time() * 1000)

            def _b36(_n):
                _digs = '0123456789abcdefghijklmnopqrstuvwxyz'
                _s = ''
                while _n:
                    _s = _digs[_n % 36] + _s
                    _n //= 36
                return _s or '0'

            _guid = _b36(_now_ms) + '-' + ''.join(
                _rnd.choice('0123456789abcdefghijklmnopqrstuvwxyz')
                for _ in range(7))
            _sign_guid = _guid[:8] + 'y' + _guid[9:]
            _rs, _rn = _mat['random_string'], _mat['random_number']
            _token = _rs[:_rn] + _rs[_rn + 1:]
            _endpoint = '/api/TVLiveV100/TVChannelList'
            _msg = (_token + (_sign_guid if _rn >= 15 else '')
                    + _stamp + _endpoint[1:])
            _sign = (_h.md5(_msg.encode('ascii')).hexdigest()
                     + mod._xinjiang_rsa_encrypt_b64(
                         _mat['public_key'], _token.encode('ascii')))
            _pow_ts = int(_t.time() * 1000)
            _x = 0
            while True:
                _hash = _h.sha256(
                    ('%d%d' % (_pow_ts, _x)).encode()).hexdigest()
                if _hash.startswith('000'):
                    break
                _x += 1
            _q = _ue({'type': 1, 'stamp': _stamp, 'guid': _guid,
                      'sign': _sign, 'x': _x, 'ts': _pow_ts,
                      'hash': _hash, 'json': 'true'})
            _d = _j.loads(_get(
                'https://slstapi.xjtvs.com.cn' + _endpoint + '?' + _q,
                {'Origin': 'https://www.xjtvs.com.cn',
                 'Referer': _page}, 524288))
            if _d.get('success') is not True \
                    or not isinstance(_d.get('data'), list):
                return ('', {})
            _hits = [x for x in _d['data']
                     if str(x.get('Id')) == _cid
                     and str(x.get('SimpleName') or '').strip() == _call]
            if len(_hits) != 1 or _hits[0].get('IsForbidden') is True:
                return ('', {})
            _raw = str(_hits[0].get('PlayStreamUrl') or '')
            _p = _up(_raw)
            if _p.scheme != 'https' \
                    or not (_p.hostname or '').endswith('.xjtvs.com.cn') \
                    or not _p.path.endswith('.m3u8'):
                return ('', {})
            return (_raw, {'User-Agent': _ua,
                           'Origin': 'https://www.xjtvs.com.cn',
                           'Referer': _page})
        except Exception:
            return ('', {})

    mod._xinjiangresolve_once = _resolve_once

# 广西7台中转优化：分片加密必须本机解密中转。只认广西 Referer，
# 青岛/深圳/广电云同 df 服务不波及。61版：单飞同一地址只拉一次，
# 预取全窗口按播放顺序2路并发并预解密；分片5秒超时重试3次、
# 清单4秒；子清单后台每2秒刷新、180秒无访问自停，TTL4秒。
_ywz_gx_cache = {}       # url -> (at, bytes)
_ywz_gx_dec_cache = {}   # (cid, seg_md5) -> decrypted bytes（预解密小缓存）
_ywz_gx_inflight = {}    # url -> Event（单飞）
_ywz_gx_dec_params = [None]  # 最近一次解密参数 (cid, content)
_ywz_gx_lock = _ywz_threading.RLock()
_ywz_gx_bg = {}  # 子清单url -> [headers, last_access, running]


def _ywz_gx_install(mod):
    if getattr(mod, '_gx_opt_installed', False):
        return
    mod._gx_opt_installed = True
    orig_get = mod._df_get
    orig_dec = mod._gx_dec

    def is_gx(headers):
        return bool(headers) and 'tv.gxtv.cn' in str(
            headers.get('Referer') or '')

    def fetch(url, headers, timeout, data):
        last = None
        for attempt in range(3):
            try:
                return orig_get(url, headers, timeout, data)
            except Exception as e:
                last = e
                if attempt < 2:
                    time.sleep(0.2)
        raise last

    def ttl_of(url, body):
        if b'#EXT-X-STREAM-INF' in body[:2048]:
            return 30
        if '.m3u8' in url.split('?')[0].lower():
            return 4
        return 120

    def store(url, body):
        with _ywz_gx_lock:
            _ywz_gx_cache[url] = (time.time(), body)
            while len(_ywz_gx_cache) > 12:
                oldest = min(_ywz_gx_cache,
                             key=lambda k: _ywz_gx_cache[k][0])
                del _ywz_gx_cache[oldest]

    def pre_decrypt(body):
        params = _ywz_gx_dec_params[0]
        if not params:
            return
        cid, content = params
        key = (cid, hashlib.md5(body).hexdigest())
        with _ywz_gx_lock:
            if key in _ywz_gx_dec_cache:
                return
        try:
            out = orig_dec(body, cid, content)
        except Exception:
            return
        with _ywz_gx_lock:
            _ywz_gx_dec_cache[key] = out
            while len(_ywz_gx_dec_cache) > 4:
                _ywz_gx_dec_cache.pop(next(iter(_ywz_gx_dec_cache)))

    def prefetch(urls, headers):
        todo = []
        for u in urls:  # 全窗口按播放顺序（旧到新）
            with _ywz_gx_lock:
                if u not in _ywz_gx_cache and u not in _ywz_gx_inflight:
                    todo.append(u)
        if not todo:
            return
        idx = [0]
        def run():
            while True:
                with _ywz_gx_lock:
                    if idx[0] >= len(todo):
                        return
                    u = todo[idx[0]]
                    idx[0] += 1
                try:
                    body = gx_get(u, headers, 5)
                    pre_decrypt(body)
                except Exception:
                    pass
        for _ in range(min(2, len(todo))):  # 2路并发，单飞防重复下载
            _ywz_threading.Thread(target=run, daemon=True).start()

    def seg_urls_of(url, body):
        out = []
        for raw in body.decode('utf-8', 'replace').splitlines():
            line = raw.strip()
            if line and not line.startswith('#'):
                out.append(_ywz_parse.urljoin(url, line))
        return out

    def register_bg(url, headers):
        with _ywz_gx_lock:
            ent = _ywz_gx_bg.get(url)
            if ent is None:
                ent = [headers, time.time(), True]
                _ywz_gx_bg[url] = ent
                _ywz_threading.Thread(target=_bg_loop, args=(url,),
                                      daemon=True).start()
            else:
                ent[0] = headers
                ent[1] = time.time()

    def _bg_loop(url):
        while True:
            time.sleep(2)
            with _ywz_gx_lock:
                ent = _ywz_gx_bg.get(url)
                if ent is None:
                    return
                if time.time() - ent[1] > 180:
                    del _ywz_gx_bg[url]
                    return
                headers = ent[0]
            try:
                body = fetch(url, headers, 4, None)
                store(url, body)
                if b'#EXTINF' in body:
                    prefetch(seg_urls_of(url, body), headers)
            except Exception:
                pass

    def gx_get(url, headers=None, timeout=12, data=None):
        if not is_gx(headers):
            return orig_get(url, headers, timeout, data)
        is_pl = '.m3u8' in url.split('?')[0].lower()
        timeout = 4 if is_pl else 5
        if data:
            return fetch(url, headers, timeout, data)
        while True:
            with _ywz_gx_lock:
                hit = _ywz_gx_cache.get(url)
                ev = _ywz_gx_inflight.get(url)
                if hit and time.time() - hit[0] < ttl_of(url, hit[1]):
                    body = hit[1]
                    if is_pl and b'#EXTINF' in body:
                        register_bg(url, headers)
                    return body
                if ev is not None:
                    wait_ev = ev
                else:
                    wait_ev = None
                    ev = _ywz_threading.Event()
                    _ywz_gx_inflight[url] = ev
            if wait_ev is not None:
                wait_ev.wait(20)  # 单飞：等在途拉取（含重试），不重复下载
                with _ywz_gx_lock:
                    hit = _ywz_gx_cache.get(url)
                if hit:
                    return hit[1]
                continue
            break
        try:
            body = fetch(url, headers, timeout, data)
            store(url, body)
        finally:
            with _ywz_gx_lock:
                _ywz_gx_inflight.pop(url, None)
            ev.set()
        if is_pl and b'#EXTINF' in body:
            register_bg(url, headers)
            prefetch(seg_urls_of(url, body), headers)
        return body

    def gx_dec(seg, cid, content):
        _ywz_gx_dec_params[0] = (cid, content)
        key = (cid, hashlib.md5(seg).hexdigest())
        with _ywz_gx_lock:
            hit = _ywz_gx_dec_cache.pop(key, None)
        if hit is not None:
            return hit
        return orig_dec(seg, cid, content)

    mod._df_get = gx_get
    mod._gx_dec = gx_dec


# 广东17台短票中转续签：点台建会话，清单缓存，后台过期前重签，
# 播放器只碰本机地址，刷新清单不重走取票全链。只管 gdtv: 台。
_ywz_gd_sessions = {}
_ywz_gd_locks = {}
_ywz_gd_threads = set()
_ywz_gd_guard = _ywz_threading.Lock()
_YWZ_GD_RENEW_AGE = 35      # 票龄超过此秒数后台重签（短票45-90秒）
_YWZ_GD_PLAYLIST_CACHE = 3  # 清单缓存秒数，挡播放器高频刷新
_YWZ_GD_IDLE_STOP = 180     # 无访问超过此秒数停后台续签


def _ywz_gd_lock(sid):
    with _ywz_gd_guard:
        if sid not in _ywz_gd_locks:
            _ywz_gd_locks[sid] = _ywz_threading.Lock()
        return _ywz_gd_locks[sid]


def _ywz_gd_segmap(text, base_url):
    segmap = {}
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith('#'):
            abs_url = _ywz_parse.urljoin(base_url, line)
            segmap[_ywz_parse.urlparse(abs_url).path.rsplit('/', 1)[-1]] = abs_url
    return segmap


def _ywz_gd_resolve(sid):
    """走一遍广东取票全链并拉清单验票，返回会话 dict，失败 None。"""
    _ywz_load()
    try:
        r = _ywz_spider.playerContent('', sid)
    except Exception:
        return None
    url = (r or {}).get('url') or ''
    header = (r or {}).get('header') or {}
    if not url:
        return None
    try:
        status, ctype, body, final = _ywz_fetch(url, header)
        text = body.decode('utf-8', 'replace')
        if '#EXTM3U' not in text[:2048]:
            return None
        # 主清单跟一层子清单
        if '#EXT-X-STREAM-INF' in text:
            for raw in text.splitlines():
                line = raw.strip()
                if line and not line.startswith('#'):
                    status, ctype, body, final = _ywz_fetch(
                        _ywz_parse.urljoin(final, line), header)
                    text = body.decode('utf-8', 'replace')
                    break
    except Exception:
        return None
    now = time.time()
    return {'url': final, 'header': header, 'born': now,
            'playlist': text, 'playlist_at': now,
            'segmap': _ywz_gd_segmap(text, final), 'last_access': now}


def _ywz_gd_session(sid, force=False):
    """取会话：票龄未到直接用缓存；force 时重签（5秒内刚签过不重复签）。"""
    with _ywz_gd_lock(sid):
        sess = _ywz_gd_sessions.get(sid)
        now = time.time()
        if sess and now - sess['born'] < (5 if force else _YWZ_GD_RENEW_AGE):
            sess['last_access'] = now
            return sess
        new = _ywz_gd_resolve(sid)
        if new is None:
            return sess  # 重签失败先用旧会话顶着
        _ywz_gd_sessions[sid] = new
        _ywz_gd_start_thread(sid)
        return new


def _ywz_gd_start_thread(sid):
    with _ywz_gd_guard:
        if sid in _ywz_gd_threads:
            return
        _ywz_gd_threads.add(sid)
    t = _ywz_threading.Thread(target=_ywz_gd_renew_loop, args=(sid,),
                              daemon=True)
    t.start()


def _ywz_gd_renew_loop(sid):
    try:
        while True:
            time.sleep(5)
            sess = _ywz_gd_sessions.get(sid)
            if not sess or time.time() - sess['last_access'] > _YWZ_GD_IDLE_STOP:
                return
            if time.time() - sess['born'] >= _YWZ_GD_RENEW_AGE:
                _ywz_gd_session(sid, force=True)
    finally:
        with _ywz_gd_guard:
            _ywz_gd_threads.discard(sid)


def _ywz_gd_rewrite(text, base_url, host, header, sid):
    h = _ywz_b64e(_ywz_json.dumps(header or {}))
    def prox(u):
        return 'http://%s/ywzseg?gd=%s&u=%s&h=%s' % (
            host, _ywz_parse.quote(sid, safe=''), _ywz_b64e(u), h)
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % prox(
                                  _ywz_parse.urljoin(base_url, m.group(2))),
                              line))
        else:
            out.append(prox(_ywz_parse.urljoin(base_url, line)))
    return '\n'.join(out) + '\n'


def _ywz_gd_playlist(sid):
    """取当前清单文本：3秒缓存，过期只拉清单不重取票，拉不到才重签。"""
    sess = _ywz_gd_session(sid)
    if not sess:
        return None, None
    sess['last_access'] = time.time()
    if time.time() - sess['playlist_at'] < _YWZ_GD_PLAYLIST_CACHE:
        return sess, sess['playlist']
    for attempt in range(2):
        try:
            status, ctype, body, final = _ywz_fetch(sess['url'], sess['header'])
            text = body.decode('utf-8', 'replace')
            if '#EXTM3U' in text[:2048]:
                sess['playlist'] = text
                sess['playlist_at'] = time.time()
                sess['segmap'] = _ywz_gd_segmap(text, final)
                return sess, text
        except Exception:
            pass
        sess = _ywz_gd_session(sid, force=True)
        if not sess:
            return None, None
    return sess, sess['playlist']


def _ywz_gd_serve_play(handler, sid, host):
    sess, text = _ywz_gd_playlist(sid)
    if not sess or not text:
        handler.send_response(502)
        handler.end_headers()
        return
    data = _ywz_gd_rewrite(text, sess['url'], host,
                           sess['header'], sid).encode('utf-8')
    handler.send_response(200)
    handler.send_header('Content-Type', 'application/x-mpegURL')
    handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def _ywz_gd_fetch_seg(sid, url, header):
    """分片拉取：旧票失效时重签，按分片名换新票地址重试一次。"""
    try:
        return _ywz_fetch(url, header)
    except Exception:
        sess = _ywz_gd_session(sid, force=True)
        if not sess:
            raise
        sess['last_access'] = time.time()
        name = _ywz_parse.urlparse(url).path.rsplit('/', 1)[-1]
        new_url = sess['segmap'].get(name)
        if not new_url:
            # 新清单里没有这个分片（已滚出窗口），拉一次新清单再找
            sess, text = _ywz_gd_playlist(sid)
            new_url = sess['segmap'].get(name) if sess else None
        if not new_url:
            raise
        return _ywz_fetch(new_url, sess['header'])

# 河北省级6台本省线：台表缓存4小时，签名现算，302直给不中转。
_YWZ_HB_LIST = ('https://api.cmc.hebrts.cn/cmsback/api/com/article/'
                'getArticleList?catalogId=32557&siteId=1')
_YWZ_HB_NAMES = {'河北卫视': '河北卫视', '经济生活': '河北经济生活',
                 '河北都市': '河北都市', '文旅体育': '河北文旅体育',
                 '少儿科教': '河北少儿科教', '三农频道': '河北三农'}
_YWZ_HB_ORDER = ['河北卫视', '河北经济生活', '河北都市', '河北文旅体育',
                 '河北少儿科教', '河北三农']
_ywz_hb_cache = [0, {}]
_ywz_hb_lock = _ywz_threading.Lock()


def _ywz_hb_rows():
    now = time.time()
    if _ywz_hb_cache[1] and now - _ywz_hb_cache[0] < 14400:
        return _ywz_hb_cache[1]
    with _ywz_hb_lock:
        now = time.time()
        if _ywz_hb_cache[1] and now - _ywz_hb_cache[0] < 14400:
            return _ywz_hb_cache[1]
        req = _ywz_req.Request(_YWZ_HB_LIST, data=b'', headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/124.0.0.0 Safari/537.36',
            'Referer': 'https://www.hebrts.cn/19/19js/st/xdszb/index.shtml',
            'Origin': 'https://www.hebrts.cn',
            'Accept': 'application/json',
            'Accept-Encoding': 'identity'})
        with _ywz_req.urlopen(req, timeout=10) as resp:
            payload = _ywz_json.loads(resp.read().decode('utf-8', 'replace'))
        rows = {}
        for item in (payload.get('returnData') or {}).get('news') or []:
            name = _YWZ_HB_NAMES.get(str(item.get('title', '')).strip())
            if not name:
                continue
            movie = {}
            for key in ('appCustomParams', 'appCustomParams1'):
                movie = (item.get(key) or {}).get('movie') or {}
                if movie:
                    break
            uri = str(movie.get('liveUri', '')).strip()
            live_key = str(movie.get('liveKey', '')).strip()
            if uri and live_key:
                rows[name] = (uri, live_key)
        if rows:
            _ywz_hb_cache[0] = now
            _ywz_hb_cache[1] = rows
        return rows or _ywz_hb_cache[1]


def _ywz_hb_url(name):
    uri, live_key = _ywz_hb_rows()[name]
    t = int(time.time()) + 7200  # 票2小时
    k = hashlib.md5((uri + live_key + str(t)).encode()).hexdigest()
    return 'https://tv.pull.hebtv.com%s?t=%d&k=%s' % (uri, t, k)


# 通用现签缓存77：普通台（551条刷主清单重签那批，含浙江卫视76
# 专用缓存并入，不再单独一套）点台现签结果（官方清单地址+头）
# 按台缓存，刷清单只拉官方清单不重现签。无顿续签：票龄一半
# （或到期前至少60秒，短票按比例）就后台续签，请求路径永不
# 同步等续签，旧票旧清单顶着；续签失败在旧票有效期内退避
# 重试多次；清单 stale-while-revalidate 先回上一份后台刷新，
# 新票新清单就绪才切换。无到期字段默认600秒，首次清单成功后
# 按分片窗口保守缩短续签龄（窗口小续得勤，防短票先过期）。
# 投屏/14台（ysp:）、广东（gdtv:）、青岛/深圳/广西/广电云
# （qd:/sz:/gx:/gdy:）各有后台换票/缓存，不走这里；河北直给、
# 海南/凤凰FLV/无头直给不进缓存。只点台后建会话续签，
# 不做接口加载预热预取。180秒无访问停后台续签。
_ywz_gen_cache = {}
_ywz_gen_locks = {}
_ywz_gen_resolve_locks = {}
_ywz_gen_threads = set()
_ywz_gen_guard = _ywz_threading.Lock()
_YWZ_GEN_TTL = 600
_YWZ_GEN_IDLE = 180
_YWZ_GEN_MAX = 64


def _ywz_gen_lock(sid):
    with _ywz_gen_guard:
        if sid not in _ywz_gen_locks:
            _ywz_gen_locks[sid] = _ywz_threading.Lock()
        return _ywz_gen_locks[sid]


def _ywz_gen_resolve_lock(sid):
    # 现签单飞锁与状态锁分开：后台续签现签时不占状态锁，
    # 请求路径拿旧票立刻返回，不被续签堵住（无顿关键）。
    with _ywz_gen_guard:
        if sid not in _ywz_gen_resolve_locks:
            _ywz_gen_resolve_locks[sid] = _ywz_threading.Lock()
        return _ywz_gen_resolve_locks[sid]


def _ywz_gen_ttl(url):
    """按地址里明确的到期时间戳分档；没有就默认600秒。
    返回 (ttl, explicit)：explicit=False 表示票面没写到期，
    首次清单成功后还要按分片窗口缩短续签龄。"""
    now = time.time()
    left = []
    try:
        query = _ywz_parse.urlparse(url).query
    except Exception:
        query = ''
    for _k, v in _ywz_parse.parse_qsl(query):
        for m in re.finditer(r'(?<!\d)(1[6-9]\d{8}|20\d{8})(?!\d)', v):
            epoch = int(m.group(1))
            if now < epoch < now + 86400:
                left.append(epoch - now)
    if left:
        remain = min(left)
        if remain > 150:
            return max(60, min(_YWZ_GEN_TTL, remain - 60)), True
        return max(30, remain - 15), True
    return _YWZ_GEN_TTL, False


def _ywz_gen_renew_age(ttl):
    # 无顿：票龄一半就后台续（600秒票300秒续、90秒票45秒续），
    # 到期前至少留60秒给失败重试；短票按比例，不等快过期才续。
    return max(10, min(ttl // 2, ttl - 60) if ttl > 120 else ttl // 2)


def _ywz_gen_resolve(sid):
    try:
        r = _ywz_spider.playerContent('', sid)
    except Exception:
        r = None
    url = (r or {}).get('url') or ''
    header = (r or {}).get('header') or {}
    return url, header


def _ywz_gen_direct(sid, url, header):
    return (not header or '127.0.0.1' in url
            or '.flv' in url.split('?')[0].lower()
            or sid.startswith('hnntv:'))


def _ywz_gen_session(sid, force=False, background=False):
    """取现签会话：有旧票时请求路径永不同步续签，旧票顶着，
    到续签龄只触发后台续签。force 只供后台线程同步续签。
    返回 (url, header, cached)。直给形态不进缓存。"""
    now = time.time()
    with _ywz_gen_lock(sid):
        sess = _ywz_gen_cache.get(sid)
        if sess and not force:
            if not background:
                sess['last_access'] = now
            if now - sess['born'] >= sess['renew_age']:
                _ywz_gen_start_thread(sid)  # 后台续，当前请求不等
            return sess['url'], sess['header'], True
    with _ywz_gen_resolve_lock(sid):
        now = time.time()
        with _ywz_gen_lock(sid):
            sess = _ywz_gen_cache.get(sid)
            if sess and not force:
                return sess['url'], sess['header'], True
            if sess and force and now < sess.get('next_retry', 0):
                return sess['url'], sess['header'], True
            if (sess and force and background
                    and now - sess['born'] < sess['renew_age']):
                return sess['url'], sess['header'], True
        url, header = _ywz_gen_resolve(sid)  # 状态锁外现签，不堵请求
        now = time.time()
        with _ywz_gen_lock(sid):
            sess = _ywz_gen_cache.get(sid)
            if not url:
                if sess:
                    # 续签失败退避重试多次（5/10/20/30秒），旧票顶着
                    sess['fail'] = sess.get('fail', 0) + 1
                    sess['next_retry'] = now + min(
                        30, 5 * (2 ** min(3, sess['fail'] - 1)))
                    return sess['url'], sess['header'], True
                return '', {}, False
            if _ywz_gen_direct(sid, url, header):
                _ywz_gen_cache.pop(sid, None)
                return url, header, False
            ttl, explicit = _ywz_gen_ttl(url)
            new_sess = {'url': url, 'header': header, 'born': now,
                        'ttl': ttl, 'explicit': explicit,
                        'renew_age': _ywz_gen_renew_age(ttl),
                        'last_access': sess['last_access'] if sess else now,
                        'fail': 0, 'next_retry': 0}
            if sess:  # 旧清单带过去，新票就绪前 stale 继续顶着
                for k in ('pl_body', 'pl_ctype', 'pl_final', 'pl_header',
                          'pl_at', 'pl_window', 'pl_target'):
                    if k in sess:
                        new_sess[k] = sess[k]
            if not background:
                new_sess['last_access'] = now
            if (sid not in _ywz_gen_cache
                    and len(_ywz_gen_cache) >= _YWZ_GEN_MAX):
                old = min(_ywz_gen_cache,
                          key=lambda k: _ywz_gen_cache[k]['last_access'])
                _ywz_gen_cache.pop(old, None)
            _ywz_gen_cache[sid] = new_sess
        _ywz_gen_start_thread(sid)
        return url, header, True


def _ywz_gen_start_thread(sid):
    with _ywz_gen_guard:
        if sid in _ywz_gen_threads:
            return
        _ywz_gen_threads.add(sid)
    t = _ywz_threading.Thread(target=_ywz_gen_renew_loop, args=(sid,),
                              daemon=True)
    t.start()


def _ywz_gen_renew_loop(sid):
    try:
        while True:
            time.sleep(2)
            sess = _ywz_gen_cache.get(sid)
            if not sess or time.time() - sess['last_access'] > _YWZ_GEN_IDLE:
                return
            now = time.time()
            if (now - sess['born'] >= sess['renew_age']
                    and now >= sess.get('next_retry', 0)):
                _ywz_gen_session(sid, force=True, background=True)
    finally:
        with _ywz_gen_guard:
            _ywz_gen_threads.discard(sid)


def _ywz_gen_pl_store(sid, status, ctype, body, final, header):
    """存上一份好清单；无到期字段的票按分片窗口缩短续签龄。"""
    target = 0.0
    window = 0.0
    try:
        text = body.decode('utf-8', 'replace')
        m = re.search(r'#EXT-X-TARGETDURATION:([0-9.]+)', text)
        if m:
            target = float(m.group(1))
        window = sum(float(x) for x in
                     re.findall(r'#EXTINF:([0-9.]+)', text))
    except Exception:
        pass
    with _ywz_gen_lock(sid):
        sess = _ywz_gen_cache.get(sid)
        if not sess:
            return
        sess.update({'pl_body': body, 'pl_ctype': ctype,
                     'pl_final': final, 'pl_header': header,
                     'pl_at': time.time(), 'pl_window': window,
                     'pl_target': target})
        if not sess.get('explicit'):
            # 票面没写到期：窗口越小票可能越短，续签龄保守缩到
            # 窗口量级（20~180秒），后台勤续、旧票顶着，不顿。
            cap = int(window or (target * 4) or 60)
            sess['renew_age'] = min(sess['renew_age'],
                                    max(20, min(180, cap)))


def _ywz_gen_fetch_pl(sid, url, header):
    status, ctype, body, final = _ywz_fetch(url, header, timeout=10)
    if status != 200 or b'#EXTM3U' not in body[:2048]:
        raise ValueError('gen playlist bad')
    _ywz_gen_pl_store(sid, status, ctype, body, final, header)
    return status, ctype, body, final, header, True


def _ywz_gen_bg_refresh(sid):
    """后台刷清单：失败后台强制续签再拉，旧清单全程顶着。"""
    try:
        sess = _ywz_gen_cache.get(sid)
        if not sess:
            return
        try:
            _ywz_gen_fetch_pl(sid, sess['url'], sess['header'])
            return
        except Exception:
            pass
        url, header, cached = _ywz_gen_session(sid, force=True,
                                               background=True)
        if url and cached:
            try:
                _ywz_gen_fetch_pl(sid, url, header)
            except Exception:
                pass
    finally:
        with _ywz_gen_lock(sid):
            sess = _ywz_gen_cache.get(sid)
            if sess:
                sess['pl_refreshing'] = False


def _ywz_gen_playlist(sid):
    """拉官方清单，无顿：有上一份好清单且窗口内分片仍有效时
    先回旧清单、后台刷新（stale-while-revalidate），播放器不
    等现签；新清单就绪下一次刷新自然切换。无旧清单才同步拉。
    返回 (status, ctype, body, final, header, cached)。"""
    url, header, cached = _ywz_gen_session(sid)
    if not url:
        raise ValueError('gen resolve empty')
    if not cached:
        return None, None, None, url, header, False
    sess = _ywz_gen_cache.get(sid) or {}
    pl_body = sess.get('pl_body')
    pl_age = time.time() - sess.get('pl_at', 0)
    window = sess.get('pl_window') or 60
    if pl_body and pl_age < window:
        with _ywz_gen_lock(sid):
            cur = _ywz_gen_cache.get(sid)
            start = bool(cur and not cur.get('pl_refreshing'))
            if start:
                cur['pl_refreshing'] = True
        if start:
            _ywz_threading.Thread(target=_ywz_gen_bg_refresh,
                                  args=(sid,), daemon=True).start()
        return (200, sess.get('pl_ctype'), pl_body,
                sess.get('pl_final') or url,
                sess.get('pl_header') or header, True)
    try:
        return _ywz_gen_fetch_pl(sid, url, header)
    except Exception:
        if pl_body:
            # 拉失败旧清单顶着，后台续签刷新，当前请求不顿
            with _ywz_gen_lock(sid):
                cur = _ywz_gen_cache.get(sid)
                start = bool(cur and not cur.get('pl_refreshing'))
                if start:
                    cur['pl_refreshing'] = True
            if start:
                _ywz_threading.Thread(target=_ywz_gen_bg_refresh,
                                      args=(sid,), daemon=True).start()
            return (200, sess.get('pl_ctype'), pl_body,
                    sess.get('pl_final') or url,
                    sess.get('pl_header') or header, True)
        url, header, cached = _ywz_gen_session(sid, force=True)
        if not url:
            raise
        if not cached:
            return None, None, None, url, header, False
        return _ywz_gen_fetch_pl(sid, url, header)



def _ywz_rewrite_direct(text, base_url):
    """清单中转但分片直连：相对地址补成官方绝对地址，不走ywzseg。"""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % _ywz_parse.urljoin(
                                  base_url, m.group(2)), line))
        else:
            out.append(_ywz_parse.urljoin(base_url, line))
    return '\n'.join(out) + '\n'


def _ywz_serve_play(handler, sid, host):
    """普通台点播：现签后无特殊头 302；有特殊头本机中转清单/分片。"""
    if sid.startswith('hb:'):
        try:
            url = _ywz_hb_url(sid[3:])
        except Exception:
            url = ''
        if not url:
            handler.send_response(502)
            handler.end_headers()
            return
        handler.send_response(302)
        handler.send_header('Location', url)
        handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        handler.end_headers()
        return
    if sid.startswith('gdtv:'):
        _ywz_gd_serve_play(handler, sid, host)
        return
    if sid == 'gx:0':
        try:
            mod = _ywz_load()
            row = mod._gx_rows()[0]
            if row.get('encodeM3u8'):
                url = 'http://127.0.0.1:%d/gx/0.m3u8' % mod._df_start()
            else:
                url = str(row.get('decodeM3u8') or '')
                parsed = _ywz_parse.urlparse(url)
                if parsed.scheme not in ('http', 'https') or not (
                        parsed.hostname == 'gxtv.cn'
                        or (parsed.hostname or '').endswith('.gxtv.cn')):
                    url = ''
        except Exception:
            url = ''
        if not url:
            handler.send_response(502)
            handler.end_headers()
            return
        handler.send_response(302)
        handler.send_header('Location', url)
        handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        handler.end_headers()
        return
    if sid in ('ningxia:nxgg', 'ningxia:nxwl'):
        # 宁夏公共/文旅93：换新域名，探针电视直连中转都能播；卫视不动
        _f = 'nxgg1M.m3u8' if sid.endswith('nxgg') else 'nxwl1M.m3u8'
        try:
            status, ctype, body, final = _ywz_fetch(
                'https://hls.ningxiahuangheyun.com/live/' + _f,
                {'User-Agent': 'Mozilla/5.0'}, timeout=10)
            if status != 200 or b'#EXTM3U' not in body[:2048]:
                raise ValueError('nx playlist bad')
        except Exception:
            handler.send_response(502)
            handler.end_headers()
            return
        data = _ywz_rewrite_direct(
            body.decode('utf-8', 'replace'), final).encode('utf-8')
        handler.send_response(200)
        handler.send_header('Content-Type', 'application/x-mpegURL')
        handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        handler.send_header('Content-Length', str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
        return
    if sid == 'cztv:cztv-101':
        # 浙江卫视92：点台现签，每次请求重新现签不进通用缓存续签；
        # 清单本机中转固定地址（防90直给URL变化报错），分片直连官方。
        _ywz_load()
        try:
            url, header = _ywz_gen_resolve(sid)
            if not url:
                raise ValueError('zjws resolve empty')
            status, ctype, body, final = _ywz_fetch(url, header, timeout=10)
            if status != 200 or b'#EXTM3U' not in body[:2048]:
                raise ValueError('zjws playlist bad')
        except Exception:
            handler.send_response(502)
            handler.end_headers()
            return
        data = _ywz_rewrite_direct(
            body.decode('utf-8', 'replace'), final).encode('utf-8')
        handler.send_response(200)
        handler.send_header('Content-Type', 'application/x-mpegURL')
        handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        handler.send_header('Content-Length', str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
        return
    _ywz_load()
    try:
        status, ctype, body, final, header, cached = _ywz_gen_playlist(sid)
    except Exception:
        handler.send_response(502)
        handler.end_headers()
        return
    if not cached:
        # 无头/FLV/海南等直给形态不进缓存，302直给官方
        handler.send_response(302)
        handler.send_header('Location', final)
        handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        handler.end_headers()
        return
    if b'#EXTM3U' in body[:2048]:
        data = _ywz_rewrite(body.decode('utf-8', 'replace'),
                             final, host, header, mark='zj').encode('utf-8')
        ctype = 'application/x-mpegURL'
    else:
        data = body
    handler.send_response(200)
    handler.send_header('Content-Type', ctype or 'application/octet-stream')
    handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)

def _ywz_serve_seg(handler, query, host):
    qs = _ywz_parse.parse_qs(query)
    try:
        url = _ywz_b64d(qs['u'][0])
        header = _ywz_json.loads(_ywz_b64d(qs['h'][0])) if 'h' in qs else {}
        if 'gd' in qs:
            status, ctype, body, final = _ywz_gd_fetch_seg(
                qs['gd'][0], url, header)
        elif 'zj' in qs:
            # 通用缓存台分片中转重试一次，单次10秒
            try:
                status, ctype, body, final = _ywz_fetch(
                    url, header, timeout=10)
                if status != 200:
                    raise ValueError('zj seg bad')
            except Exception:
                status, ctype, body, final = _ywz_fetch(
                    url, header, timeout=10)
        else:
            try:
                status, ctype, body, final = _ywz_fetch(
                    url, header, timeout=10)
                if status != 200:
                    raise ValueError('seg bad')
            except Exception:
                status, ctype, body, final = _ywz_fetch(
                    url, header, timeout=10)
    except Exception:
        handler.send_response(502)
        handler.end_headers()
        return
    if b'#EXTM3U' in body[:2048]:
        data = _ywz_rewrite(body.decode('utf-8', 'replace'),
                             final, host, header,
                             mark='zj' if 'zj' in qs else '').encode('utf-8')
        ctype = 'application/x-mpegURL'
    else:
        data = body
    handler.send_response(200)
    handler.send_header('Content-Type', ctype or 'application/octet-stream')
    handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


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
        try:
            _ywz_start()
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
