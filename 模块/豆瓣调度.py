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
豆瓣界面本身无任何变化。调度版央卫浙全省模块调度：
/ywz.m3u 出772台777条线35分组，与合并名单分开，
点台读仓库省模块现签，不预热不预取。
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
                _ywz_serve_seg(self, self.path, host)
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
    # 先起本地服务让咪咕就绪、名单能首出，咕噜预热排在后面延迟启动，
    # 不在启动瞬间和咪咕抢 CPU/网络。
    try:
        srv = _MgServer(("0.0.0.0", _MG_PORT), _MgHandler)
        srv.daemon_threads = True
        t = _mg_threading.Thread(target=srv.serve_forever)
        t.daemon = True
        t.start()
        _mg_server_started = True
    except Exception:
        # 18977被93旧服务占：不假装已起，后台每10秒重试，
        # 旧服务退出后自动接管（诊断探针能看出谁占端口）
        def _retry():
            for _ in range(30):
                time.sleep(10)
                if _mg_server_started:
                    return
                try:
                    s2 = _MgServer(("0.0.0.0", _MG_PORT), _MgHandler)
                except Exception:
                    continue
                s2.daemon_threads = True
                globals()['_mg_server_started'] = True
                s2.serve_forever()
                return
        _mg_threading.Thread(target=_retry, daemon=True).start()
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
    m = re.match(r"^CCTV(\d+\+?)(.*)$", s)
    if m:
        num, rest = m.group(1), m.group(2)
        # 欧洲/美洲是另一套节目单，4K/8K 是另一台，不能并进本台：
        # 旧逻辑只取数字，CCTV-4欧洲、CCTV-4K 全堆到 CCTV-4
        # 名下变 9 条线，换源换到欧洲版/4K 版还分不出来。
        # CCTV4K超高清 与爬虫 CCTV-4K 同归 CCTV4K；
        # CCTV16 4K 归 CCTV164K，与 CCTV16 分开。
        for region in ("欧洲", "美洲"):
            if rest.startswith(region):
                return "CCTV" + num + region
        if rest.startswith("K"):
            return "CCTV" + num + "K"
        if "4K" in rest:
            return "CCTV" + num + "4K"
        if "8K" in rest:
            return "CCTV" + num + "8K"
        return "CCTV" + num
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


def _hy_flv_first_codec(first):
    """看首包里第一个视频 tag 的编码，认不出回空。

    39 版无画换节点用：同房 AL 节点可能给 HEVC、原节点给
    AVC（女神系列就是这样，AL 连得上却出不了画、女神2 的
    AL 直接 403 反而落到 AVC 能播）。首包 64KB 里一般已有
    序列头，够认编码，不必等关键帧。
    """
    if not first or first[:3] != b"FLV" or len(first) < 13:
        return ""
    pos = 13
    while pos + 11 <= len(first):
        t = first[pos]
        size = int.from_bytes(first[pos + 1:pos + 4], "big")
        if t not in (8, 9, 18) or size > 10485760:
            return ""
        if pos + 11 + size > len(first):
            return ""
        if t == 9 and size > 0:
            return _hy_video_kind(first[pos + 11:pos + 11 + size])[0]
        pos += 11 + size + 4
    return ""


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
    38 版按回退探针统一水位修法补单调：水位只升不降，
    重连短突发没追上水位就断时不把水位拉低，免得下一
    段误判空洞重排时间轴、已播内容重复放行回退。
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
        self.media_out = 0
        self.key_out = 0
        self.resets = 0
        self.gaps = 0
        self.pts_bad = 0
        self.res = ''

    def new_segment(self):
        # 66/72 口径：上一段最后见到的时间戳成为本段冻结
        # 水位，整段不推进，音视频同时间戳/交错都不误丢。
        # 38 版补单调：水位只升不降。重连段起点倒退约
        # 4.8 秒，短突发没追上水位就断时，整段 tag 全被
        # 跳过、seg_last_in 低于已播水位；旧写法直接覆盖
        # last_in 把水位拉低，下一段起点高于被拉低的水位
        # 就被误判时间空洞、重排 offset，已播内容换新
        # 时间戳重复放行，就是回退。合并取每类最大值，
        # 短段追不上只等下一段起点自然推进，不回退。
        # 断裂重置时 last_in 已清空，合并结果仍是新时间轴
        # 的水位，不受影响。
        for t, v in self.seg_last_in.items():
            if v > self.last_in.get(t, -1):
                self.last_in[t] = v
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
            # 成为水位；段内时间戳偶有倒退也只记最大值，
            # 不让水位被单个倒退 tag 拉低（38 版单调水位）
            if ts > self.seg_last_in.get(t, -1):
                self.seg_last_in[t] = ts
            prev_max = max(self.last_in.values()) if self.last_in else -1
            if ts <= prev_max:
                continue                # 已发过的内容，跳过
            out_ts = ts + self.offset
            if out_ts <= self.last_out.get(t, -1):
                continue                # 单调护栏
            self.last_out[t] = out_ts
            self.sent_any = True
            self.media_out += 1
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
    39 版无画换节点：旧逻辑只在连不上时换节点，首选节点
    连得上但出不了画（女神系列 AL 给 HEVC、关键帧迟迟
    不来）就被钉死，预缓冲不足又跳回同一条流的中转，
    源一放不出来。改：出画前逐个候选试，HEVC/AV1 先
    让给 AVC 候选（全是 HEVC 才用它），一段没放行关键
    帧就记坏节点换下一候选，不钉、不记好节点；出画后
    仍钉住重连，段间重叠跳过不误判换节点。
    """
    splicer = _HyFlvSplicer()
    fails = 0
    empty_segs = 0
    pinned_host = None
    pinned_url = None
    pinned_fails = 0
    bad_hosts = set()   # 本会话出画前试过没关键帧的节点

    def put(item):
        q.put(item)
        queued[0] += len(item) if item else 0
        while queued[0] > 16777216 and not stop.is_set():
            time.sleep(0.2)             # 背压：队列超 16MB 暂停拉取

    def run_segment(resp, first):
        media_before = splicer.media_out
        key_before = splicer.key_out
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
        return (splicer.media_out - media_before,
                splicer.key_out - key_before)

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
                try:
                    media_delta, _key_delta = run_segment(resp, b'')
                except Exception:
                    media_delta = 0
                finally:
                    try:
                        resp.close()
                    except Exception:
                        pass
                if media_delta > 0:
                    _HY_FLV_GOOD[rid] = (time.time(), pinned_host)
                if note_empty(media_delta > 0):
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
                elif splicer.key_out == 0:
                    cands = [u for u in cands
                             if urllib.parse.urlparse(u).netloc
                             not in bad_hosts]
                trial = list(cands)
                deferred = []   # 出画前让给 AVC 的 HEVC/AV1 候选
                idx = 0
                while not stop.is_set():
                    if idx >= len(trial):
                        if not deferred:
                            break
                        trial, deferred, idx = deferred, [], 0
                    url = trial[idx]
                    idx += 1
                    host = urllib.parse.urlparse(url).netloc
                    if splicer.key_out == 0 and host in bad_hosts:
                        continue
                    try:
                        resp, first = _hy_open_flv(url)
                    except Exception:
                        if pinned_host == host:
                            pinned_fails += 1
                        continue        # 这个节点没货，换下一
                    if splicer.key_out == 0 and not pinned_host:
                        codec = _hy_flv_first_codec(first)
                        rest = trial[idx:] + deferred
                        if codec in ("HEVC/H265", "AV1") and any(
                                urllib.parse.urlparse(u).netloc
                                not in bad_hosts
                                and urllib.parse.urlparse(u).netloc
                                != host for u in rest):
                            # 连得上但大概率出不了画，先试 AVC
                            # 候选；AVC 全灭再回来用这条
                            try:
                                resp.close()
                            except Exception:
                                pass
                            deferred.append(url)
                            continue
                    if pinned_host and pinned_host != host:
                        splicer.force_reset()
                    try:
                        media_delta, key_delta = run_segment(
                            resp, first)
                    except Exception:
                        media_delta, key_delta = 0, 0
                    finally:
                        try:
                            resp.close()
                        except Exception:
                            pass
                    if splicer.key_out == 0 and key_delta == 0 \
                            and not pinned_host:
                        # 一段没关键帧：记坏节点换下一候选，
                        # 不钉、不记好节点（旧逻辑只看头和
                        # metadata 就算产出，钉死无画节点）
                        bad_hosts.add(host)
                        hit = _HY_FLV_GOOD.get(rid)
                        if hit and hit[1] == host:
                            _HY_FLV_GOOD.pop(rid, None)
                        splicer.force_reset()
                        continue
                    _HY_FLV_GOOD[rid] = (time.time(), host)
                    pinned_host = host
                    pinned_url = url
                    pinned_fails = 0
                    got = True
                    if note_empty(media_delta > 0):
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
    39 版：3 秒内没关键帧不硬发只有头/metadata 的无画
    流，再等最多 4 秒让生产者换节点出画；仍无关键帧
    才跳中转。已出关键帧的起播口径不变，不拖慢好台。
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
    hard_deadline = deadline + 4
    ended = False
    while time.time() < hard_deadline:
        if has_key and (pre_bytes >= 524288
                        or (time.time() >= deadline
                            and pre_bytes >= 65536)):
            break
        wait_until = hard_deadline if not has_key else deadline
        try:
            item = q.get(
                timeout=max(0.1, wait_until - time.time()))
        except Exception:
            break
        if item is None:
            ended = True
            break
        pre.append(item)
        pre_bytes += len(item)
        if not has_key and len(item) > 11 and item[0] == 9:
            has_key = _hy_video_kind(item[11:])[2]
    if pre_bytes < 65536 or not has_key:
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

# ================= 全省模块调度：772台777条线 =================
# 原央卫浙54压缩底子已删除，拆成每省一模块文件放仓库 模块/，
# 点台时读对应省模块现签，坏哪个省换哪个文件，本文件不动。
# 央视投屏/青岛/深圳/广西/广电云走公共中转模块本机服务；
# 直签15台走直签模块；浙江卫视92点台现签、宁夏公共文旅93新域名、
# 新疆62宽容版、河北6台、大连78鉴权都在各自省模块里。
# 普通台通用缓存续签77：点台现签缓存，票龄一半后台提前续签，
# 刷清单只拉官方清单不重现签，清单本机中转固定地址、分片中转。
import base64 as _mod_b64
import json as _mod_json
import threading as _mod_threading
import time as _mod_time
import sys as _mod_sys
import types as _mod_types
import urllib.parse as _mod_parse
import urllib.request as _mod_req
import os as _mod_os

_MOD_BASE = 'https://manyingtv.github.io/manying-config/'
_MOD_CACHE = {}
_MOD_LOCK = _mod_threading.Lock()
# (分组, 显示名, sid) 全名单772台777条线35分组，与93一致
_MOD_CHANNELS = [['央视频道39', 'CCTV1综合', 'ysp:cctv1'], ['央视频道39', 'CCTV2财经', 'ysp:cctv2'], ['央视频道39', 'CCTV3综艺', 'ysp:cctv3'], ['央视频道39', 'CCTV4中文国际', 'ysp:cctv4'], ['央视频道39', 'CCTV5体育', 'ysp:cctv5'], ['央视频道39', 'CCTV5+体育赛事', 'ysp:cctv5p'], ['央视频道39', 'CCTV6电影 -15', 'ysp:cctv6'], ['央视频道39', 'CCTV7国防军事', 'ysp:cctv7'], ['央视频道39', 'CCTV8电视剧', 'ysp:cctv8'], ['央视频道39', 'CCTV9纪录', 'ysp:cctv9'], ['央视频道39', 'CCTV10科教', 'ysp:cctv10'], ['央视频道39', 'CCTV11戏曲', 'ysp:cctv11'], ['央视频道39', 'CCTV12社会与法', 'ysp:cctv12'], ['央视频道39', 'CCTV13新闻', 'ysp:cctv13'], ['央视频道39', 'CCTV14少儿', 'ysp:cctv14'], ['央视频道39', 'CCTV15音乐', 'ysp:cctv15'], ['央视频道39', 'CCTV16奥林匹克', 'ysp:cctv16'], ['央视频道39', 'CCTV16 4K', 'ysp:cctv164k'], ['央视频道39', 'CCTV17农业农村', 'ysp:cctv17'], ['央视频道39', 'CCTV4K超高清', 'ysp:cctv4k'], ['央视频道39', 'CCTV8K超高清', 'ysp:cctv8k'], ['央视频道39', 'CCTV风云剧场 -15', 'ysp:cctvfyjc'], ['央视频道39', 'CCTV第一剧场 -15', 'ysp:cctvdyjc'], ['央视频道39', 'CCTV怀旧剧场 -15', 'ysp:cctvhjjc'], ['央视频道39', 'CETV1 -15', 'ysp:cetv1'], ['央视频道39', 'CGTN', 'ysp:cgtn'], ['央视频道39', 'CGTN法语', 'ysp:cgtnfy'], ['央视频道39', 'CGTN俄语', 'ysp:cgtney'], ['央视频道39', 'CGTN阿拉伯语', 'ysp:cgtnalby'], ['央视频道39', 'CGTN西班牙语', 'ysp:cgtnxby'], ['央视频道39', 'CGTN纪录', 'ysp:cgtnwyjl'], ['卫视频道', '安徽卫视', 'anhui:anhui-ahwssx'], ['卫视频道', '江苏卫视', 'jstv:jstv-1'], ['卫视频道', '江苏卫视4K', 'jstv:jstv-2'], ['卫视频道', '东方卫视', 'kankanews:kankanews-1'], ['卫视频道', '东南卫视 -15', 'ysp:fjdnhz'], ['卫视频道', '东南卫视 -15', 'fjtv:province-665248966136664064'], ['卫视频道', '海峡卫视', 'fjtv:province-665248523855695872'], ['卫视频道', '广东卫视', 'gdtv:43'], ['卫视频道', '大湾区卫视', 'gdtv:51'], ['卫视频道', '大湾区卫视（海外版）', 'gdtv:46'], ['卫视频道', '海南卫视', 'hnntv:13'], ['卫视频道', '三沙卫视', 'hnntv:5'], ['卫视频道', '河南卫视', 'hntv:145'], ['卫视频道', '江西卫视', 'jxntv:satellite'], ['卫视频道', '贵州卫视', 'gzstv:satellite'], ['卫视频道', '云南卫视', 'yunnan:satellite'], ['卫视频道', '陕西卫视', 'shaanxi:satellite'], ['卫视频道', '农林卫视', 'shaanxi:nonglin'], ['卫视频道', '甘肃卫视', 'gansu:1'], ['卫视频道', '青海卫视', 'qinghai:qhws'], ['卫视频道', '安多卫视', 'qinghai:amdo'], ['卫视频道', '宁夏卫视 -15', 'ysp:nxws'], ['卫视频道', '宁夏卫视 -15', 'ningxia:nxws'], ['卫视频道', '西藏卫视', 'xizang:satellite'], ['卫视频道', '西藏藏语卫视', 'xizang:tibetan'], ['卫视频道', '内蒙古卫视', 'nmtv:satellite'], ['卫视频道', '内蒙古蒙古语卫视', 'nmtv:mongolian-satellite'], ['卫视频道', '新疆卫视 -15', 'ysp:xjws'], ['卫视频道', '新疆卫视 -15', 'xinjiang:xjtv-1'], ['卫视频道', '天津卫视', 'tianjin:satellite'], ['卫视频道', '山西卫视', 'shanxi:satellite'], ['卫视频道', '黑龙江卫视', 'heilongjiang:hljws_own'], ['卫视频道', '吉林卫视', 'jlntv:satellite'], ['卫视频道', '延边卫视', 'jlntv:yanbian'], ['卫视频道', '辽宁卫视 -15', 'ysp:lnws'], ['卫视频道', '辽宁卫视 -15', 'liaoning:c077b260424404846285cba1e1759280'], ['卫视频道', '山东卫视', 'iqilu:sdtv'], ['卫视频道', '浙江卫视', 'cztv:cztv-101'], ['卫视频道', '香港卫视', 'hkstv:hkstv-live'], ['卫视频道', '澳门莲花卫视', 'lotustv:lotustv-live'], ['卫视频道', '湖南卫视 -15', 'ysp:hnws'], ['卫视频道', '北京卫视 -15', 'ysp:bjws'], ['卫视频道', '湖北卫视 -15', 'ysp:hbws'], ['卫视频道', '广西卫视', 'gx:0'], ['卫视频道', '重庆卫视 -15', 'ysp:cqws'], ['卫视频道', '深圳卫视', 'sz:7867'], ['卫视频道', '四川卫视 -15', 'ysp:scws'], ['卫视频道', '河北卫视 -15', 'ysp:hbws2'], ['卫视频道', '河北卫视 -15', 'hb:河北卫视'], ['卫视频道', '深圳卫视4K', 'sz:24725'], ['北京', '昌平综合', 'gdy:3341:3698'], ['天津', '天津新闻', 'tianjin:news'], ['天津', '天津文艺', 'tianjin:arts'], ['天津', '天津影视', 'tianjin:film'], ['天津', '天津都市', 'tianjin:city'], ['天津', '天津体育', 'tianjin:sports'], ['天津', '天津教育', 'tianjin:education'], ['河北', '河北经济生活', 'hb:河北经济生活'], ['河北', '河北都市', 'hb:河北都市'], ['河北', '河北文旅体育', 'hb:河北文旅体育'], ['河北', '河北少儿科教', 'hb:河北少儿科教'], ['河北', '河北三农', 'hb:河北三农'], ['河北', '冀州综合', 'gdy:732:1724'], ['河北', '武强综合', 'gdy:3654:1425'], ['河北', '饶阳综合', 'gdy:3817:2562'], ['山西', '黄河电视台', 'shanxi:huanghe'], ['山西', '山西经济与科技', 'shanxi:economy-tech'], ['山西', '山西影视', 'shanxi:film'], ['山西', '山西社会与法治', 'shanxi:society-law'], ['山西', '山西文体生活', 'shanxi:culture-sports-life'], ['山西', '太原-1', 'shanxi:taiyuan-1'], ['山西', '朔州-1', 'shanxi:shuozhou-1'], ['山西', '忻州综合', 'shanxi:xinzhou-general'], ['山西', '阳泉新闻综合', 'shanxi:yangquan-news'], ['山西', '吕梁-1', 'shanxi:lvliang-1'], ['山西', '晋中综合', 'shanxi:jinzhong-general'], ['山西', '长治-1', 'shanxi:changzhi-1'], ['山西', '晋城新闻综合', 'shanxi:jincheng-news'], ['山西', '临汾-1', 'shanxi:linfen-1'], ['山西', '运城-1', 'shanxi:yuncheng-1'], ['山西', '侯马电视台', 'gdy:2125:2556'], ['山西', '曲沃新闻综合', 'gdy:1203:2653'], ['山西', '吕梁新闻综合', 'gdy:2652:2268'], ['山西', '吕梁影视生活', 'gdy:2653:2268'], ['山西', '交城电视台', 'gdy:3406:1779'], ['山西', '潞州融媒', 'gdy:3407:1723'], ['山西', '芮城综合', 'gdy:2511:3580'], ['内蒙古', '内蒙古新闻综合', 'nmtv:news'], ['内蒙古', '内蒙古经济生活', 'nmtv:economy'], ['内蒙古', '内蒙古少儿', 'nmtv:kids'], ['内蒙古', '内蒙古文体娱乐', 'nmtv:culture'], ['内蒙古', '内蒙古农牧', 'nmtv:agriculture'], ['内蒙古', '内蒙古蒙古语文化频道', 'nmtv:mongolian-culture'], ['内蒙古', '呼和浩特', 'nmtv:hohhot'], ['内蒙古', '包头', 'nmtv:baotou'], ['内蒙古', '乌海', 'nmtv:wuhai'], ['内蒙古', '赤峰', 'nmtv:chifeng'], ['内蒙古', '呼伦贝尔', 'nmtv:hulunbuir'], ['内蒙古', '兴安盟', 'nmtv:hinggan'], ['内蒙古', '通辽', 'nmtv:tongliao'], ['内蒙古', '锡林郭勒', 'nmtv:xilingol'], ['内蒙古', '乌兰察布', 'nmtv:ulanqab'], ['内蒙古', '鄂尔多斯', 'nmtv:ordos'], ['内蒙古', '巴彦淖尔', 'nmtv:bayannur'], ['内蒙古', '阿拉善', 'nmtv:alxa'], ['辽宁', '辽宁都市', 'liaoning:10d3de0d03c62e85a1a281bbde8b6952'], ['辽宁', '辽宁影视剧', 'liaoning:918510749a0f319ec12ff695b1c95230'], ['辽宁', '辽宁教育青少', 'liaoning:854e7044de9fef5163ae36fabb72de56'], ['辽宁', '辽宁生活', 'liaoning:078ce87dcf5384d51e4655cb962fda18'], ['辽宁', '辽宁体育休闲', 'liaoning:e0bb9a7fd9afa954658bc50d0681cd49'], ['辽宁', '辽宁北方', 'liaoning:8e95535378bd3e5f7494bc23ab1cb117'], ['辽宁', '新动漫', 'liaoning:7ff8ce0d226f2eb92e332be0cb13b406'], ['辽宁', '辽宁移动电视', 'liaoning:fb3cf5af7cd3bcbde56c280cad2e64cb'], ['辽宁', '家庭理财', 'liaoning:7e29bde4f41ca08642b7fc3ce4eb1ae4'], ['辽宁', '沈阳新闻综合', 'liaoning:d447fcc472f14c7f14872d4e26b12d8f'], ['辽宁', '沈阳经济', 'liaoning:eaecc3f39a6e94f2ac6197c229b4cd6b'], ['辽宁', '沈阳公共', 'liaoning:acb1a5713531ac7feb7836b1b4db442c'], ['辽宁', '大连新闻综合', 'dalian:7'], ['辽宁', '大连生活', 'dalian:8'], ['辽宁', '大连文体', 'dalian:9'], ['辽宁', '金普新闻综合', 'gdy:1066:1332'], ['辽宁', '金普生活服务', 'gdy:2598:1332'], ['吉林', '吉林都市', 'jlntv:city'], ['吉林', '吉林生活', 'jlntv:life'], ['吉林', '吉林影视', 'jlntv:movies'], ['吉林', '吉林乡村', 'jlntv:rural'], ['吉林', '吉林综艺文化', 'jlntv:variety-culture'], ['吉林', '长春综合', 'jlntv:changchun'], ['吉林', '吉林新闻综合', 'jlntv:jilin-city'], ['吉林', '四平新闻综合', 'jlntv:siping'], ['吉林', '辽源新闻综合', 'jlntv:liaoyuan'], ['吉林', '通化新闻综合', 'jlntv:tonghua'], ['吉林', '白山新闻综合', 'jlntv:baishan'], ['吉林', '白城新闻综合', 'jlntv:baicheng'], ['吉林', '松原新闻综合', 'jlntv:songyuan'], ['黑龙江', '黑龙江都市', 'heilongjiang:dushi_hd'], ['黑龙江', '黑龙江新闻法治', 'heilongjiang:hljxw_hd'], ['黑龙江', '黑龙江文体', 'heilongjiang:hljwy_hd'], ['黑龙江', '黑龙江少儿', 'heilongjiang:hljse_hd'], ['黑龙江', '黑龙江影视', 'heilongjiang:hljys_hd'], ['黑龙江', '黑龙江农业科教', 'heilongjiang:hljgg_hd'], ['黑龙江', '大庆新闻综合', 'gdy:2281:1463'], ['黑龙江', '大庆教育', 'gdy:2283:1463'], ['上海', '松江融媒慢直播', 'songjiang:songjiang-slow-live'], ['上海', '上海新闻综合', 'kankanews:kankanews-2'], ['上海', '魔都眼', 'kankanews:kankanews-11'], ['上海', '第一财经', 'kankanews:kankanews-5'], ['上海', '新纪实', 'kankanews:kankanews-12'], ['上海', '五星体育', 'kankanews:kankanews-10'], ['上海', '上海都市', 'kankanews:kankanews-4'], ['上海', '哈哈炫动', 'kankanews:kankanews-9'], ['江苏', '江苏城市', 'jstv:jstv-3'], ['江苏', '江苏综艺', 'jstv:jstv-4'], ['江苏', '江苏影视', 'jstv:jstv-5'], ['江苏', '江苏新闻', 'jstv:jstv-6'], ['江苏', '江苏教育', 'jstv:jstv-7'], ['江苏', '江苏体育休闲', 'jstv:jstv-8'], ['江苏', '优漫卡通', 'jstv:jstv-9'], ['江苏', '江苏国际', 'jstv:jstv-10'], ['江苏', '南京新闻综合', 'njtv:njtv-1'], ['江苏', '南京教育科技', 'njtv:njtv-2'], ['江苏', '南京十八·生活', 'njtv:njtv-3'], ['江苏', '南京文旅纪录', 'njtv:njtv-4'], ['江苏', '南通新闻综合', 'nantong:nantong-1'], ['江苏', '南通社教', 'nantong:nantong-2'], ['江苏', '南通公共', 'nantong:nantong-3'], ['江苏', '无锡新闻综合', 'wuxi:wuxi-news'], ['江苏', '无锡娱乐', 'wuxi:wuxi-ent'], ['江苏', '无锡都市资讯', 'wuxi:wuxi-city'], ['江苏', '无锡生活', 'wuxi:wuxi-life'], ['江苏', '无锡经济', 'wuxi:wuxi-economy'], ['江苏', '扬州新闻', 'yangzhou:yangzhou-235'], ['江苏', '扬州民生', 'yangzhou:yangzhou-291'], ['江苏', '江都频道', 'yangzhou:yangzhou-290'], ['江苏', '邗江频道', 'yangzhou:yangzhou-292'], ['江苏', '盐城电视一套', 'yancheng:yancheng-1'], ['江苏', '盐城电视二套', 'yancheng:yancheng-2'], ['江苏', '淮安综合', 'gdy:2778:1610'], ['江苏', '新沂综合', 'gdy:3177:1812'], ['江苏', '淮安公共', 'gdy:3886:1610'], ['浙江', '宁波新闻综合', 'zj:nb1'], ['浙江', '宁波经济生活', 'zj:nb2'], ['浙江', '宁波都市文体', 'zj:nb3'], ['浙江', '宁波影视剧', 'zj:nb4'], ['浙江', '天台和合频道', 'zj:tz1'], ['浙江', '杭州综合', 'zj:hz1'], ['浙江', '西湖明珠', 'zj:hz2'], ['浙江', '杭州生活', 'zj:hz3'], ['浙江', '杭州影视', 'zj:hz4'], ['浙江', '杭州青少体育', 'zj:hz5'], ['浙江', '嘉兴新闻综合', 'zj:jx1'], ['浙江', '嘉兴文化影视', 'zj:jx2'], ['浙江', '嘉兴公共频道', 'zj:jx3'], ['浙江', '绍兴新闻综合', 'zj:sx1'], ['浙江', '绍兴公共', 'zj:sx2'], ['浙江', '绍兴文化影视', 'zj:sx3'], ['浙江', '东阳新闻综合', 'zj:zj1'], ['浙江', '衢江综合', 'zj:zj2'], ['浙江', '江山电视一套', 'zj:zj3'], ['浙江', '钱江都市', 'cztv:cztv-102'], ['浙江', '浙江经济生活', 'cztv:cztv-103'], ['浙江', '浙江教科影视', 'cztv:cztv-104'], ['浙江', '浙江民生休闲', 'cztv:cztv-106'], ['浙江', '浙江新闻', 'cztv:cztv-107'], ['浙江', '浙江少儿', 'cztv:cztv-108'], ['浙江', '浙江国际', 'cztv:cztv-110'], ['浙江', '之江纪录', 'cztv:cztv-112'], ['浙江', '富阳新闻综合', 'gdy:1181:1482'], ['浙江', '临平新闻', 'gdy:2513:3767'], ['浙江', '建德综合', 'gdy:187:1176'], ['浙江', '乐清综合', 'gdy:170:1356'], ['浙江', '乐清新闻', 'gdy:171:1356'], ['浙江', '永嘉新闻综合', 'gdy:1335:2768'], ['浙江', '温岭新闻综合', 'gdy:911:1639'], ['浙江', '温岭民生休闲', 'gdy:1287:1639'], ['浙江', '仙居新闻综合', 'gdy:1603:2515'], ['浙江', '新昌新闻', 'gdy:1361:2840'], ['浙江', '新昌生活', 'gdy:1362:2840'], ['浙江', '宁海新闻综合', 'gdy:1423:1329'], ['浙江', '奉化新闻综合', 'gdy:3152:3512'], ['浙江', '安吉新闻综合', 'gdy:1499:1253'], ['浙江', '金华新闻综合', 'gdy:3711:4099'], ['浙江', '义乌新闻', 'gdy:1796:3071'], ['浙江', '义乌商贸', 'gdy:2133:3071'], ['浙江', '义乌文艺', 'gdy:3090:3071'], ['浙江', '桐乡新闻综合', 'gdy:1511:1043'], ['浙江', '兰溪新闻综合', 'gdy:1185:1324'], ['浙江', '临安电视台', 'gdy:2747:3568'], ['浙江', '桐庐综合', 'gdy:3566:1163'], ['浙江', '慈溪新闻综合', 'gdy:3697:1346'], ['浙江', '永康新闻综合', 'gdy:4051:1358'], ['浙江', '永康华溪', 'gdy:4050:1358'], ['安徽', '安徽经济生活', 'anhui:anhui-jjshtv'], ['安徽', '安徽影视', 'anhui:anhui-ystv'], ['安徽', '安徽公共', 'anhui:anhui-ggtv'], ['安徽', '安徽农业科教', 'anhui:anhui-nykjtv'], ['安徽', '安徽综艺体育', 'anhui:anhui-zytytv'], ['安徽', '安徽国际', 'anhui:anhui-gjtv'], ['安徽', '宁国新闻综合', 'gdy:1588:2465'], ['安徽', '宿松新闻综合', 'gdy:3390:4180'], ['安徽', '桐城综合', 'gdy:3350:4104'], ['安徽', '阜阳新闻综合', 'gdy:2851:2577'], ['安徽', '阜阳生活', 'gdy:2853:2577'], ['安徽', '蚌埠新闻', 'gdy:2201:2593'], ['安徽', '阜南新闻综合', 'gdy:3216:1469'], ['福建', '福建综合', 'fjtv:province-665248990102917120'], ['福建', '福建新闻', 'fjtv:province-665248914378952704'], ['福建', '福建文旅体育', 'fjtv:province-665248752898248704'], ['福建', '福建少儿', 'fjtv:province-665248553475870720'], ['福建', '厦视一套', 'fjtv:xiamen-16'], ['福建', '厦视二套', 'fjtv:xiamen-17'], ['福建', '厦视三套', 'fjtv:xiamen-18'], ['福建', '福州综合', 'fjtv:fuzhou-1'], ['福建', '福州生活', 'fjtv:fuzhou-3'], ['福建', '福州少儿', 'fjtv:fuzhou-4'], ['福建', '漳州新闻综合', 'gdy:175:1116'], ['福建', '三明综合', 'fjtv:city-727216678547394560'], ['福建', '泉州新闻综合', 'fjtv:city-727572738755977216'], ['福建', '南平综合', 'fjtv:city-727216450918322176'], ['福建', '龙岩综合', 'fjtv:city-727212352215093248'], ['福建', '莆田新闻综合', 'fjtv:city-727213694589505536'], ['福建', '平潭综合', 'fjtv:city-727574414028103680'], ['福建', '宁德新闻综合', 'fjtv:city-727213159174017024'], ['福建', '宁德文化旅游', 'ningde:20'], ['福建', '莆田文旅生活', 'putian:5'], ['福建', '仙游电视台', 'putian:6'], ['福建', '晋江电视台', 'quanzhoucounty:jinjiang'], ['福建', '石狮新闻综合', 'quanzhoucounty:shishi'], ['福建', '泉州闽南语', 'quanzhouminnan:mny'], ['福建', '福清综合', 'gdy:699:1945'], ['福建', '闽侯综合', 'gdy:2068:2656'], ['福建', '平潭新闻综合', 'gdy:907:1118'], ['福建', '平潭旅游文化', 'gdy:908:1118'], ['福建', '永安综合', 'gdy:2597:3454'], ['福建', '沙县综合', 'gdy:425:1567'], ['福建', '尤溪综合', 'gdy:765:2055'], ['福建', '泉港一套', 'gdy:2333:3708'], ['福建', '永春综合', 'gdy:1792:2311'], ['福建', '集美综合', 'gdy:3102:4113'], ['福建', '漳浦综合', 'gdy:2803:3350'], ['福建', '霞浦新闻', 'gdy:3952:4744'], ['江西', '江西都市', 'jxntv:city'], ['江西', '江西经济生活', 'jxntv:economy-life'], ['江西', '江西公共农业', 'jxntv:public-agriculture'], ['江西', '江西少儿', 'jxntv:kids'], ['江西', '江西新闻', 'jxntv:news'], ['江西', '江西移动电视', 'jxntv:mobile'], ['江西', '江西陶瓷', 'jxntv:ceramics'], ['江西', '鹰潭新闻综合', 'gdy:2574:3313'], ['山东', '齐鲁频道', 'iqilu:qlpd'], ['山东', '山东新闻', 'iqilu:ggpd'], ['山东', '山东体育休闲', 'iqilu:typd'], ['山东', '山东生活', 'iqilu:shpd'], ['山东', '山东综艺', 'iqilu:zypd'], ['山东', '山东农科', 'iqilu:nkpd'], ['山东', '山东文旅', 'iqilu:yspd'], ['山东', '山东少儿', 'iqilu:sepd'], ['山东', '五四广场', 'qtv:014282221'], ['山东', '奥帆中心', 'qtv:014282223'], ['山东', '快速路大润发方向', 'qtv:014283886'], ['山东', '胶宁高架福州路口', 'qtv:014283895'], ['山东', '胶宁高架银川西路口', 'qtv:014283894'], ['山东', '长清综合', 'shandongcounties:171-2'], ['山东', '长清生活', 'shandongcounties:171-20'], ['山东', '济铁频道', 'shandongcounties:303-1'], ['山东', '济阳综合', 'shandongcounties:85-1'], ['山东', '济阳影视', 'shandongcounties:85-2'], ['山东', '历城新闻综合', 'shandongcounties:261-1'], ['山东', '平阴综合', 'shandongcounties:257-1'], ['山东', '商河综合', 'shandongcounties:97-1'], ['山东', '商河影视', 'shandongcounties:97-2'], ['山东', '章丘综合', 'shandongcounties:195-1'], ['山东', '章丘二套', 'shandongcounties:195-2'], ['山东', '城阳电视台', 'shandongcounties:403-5'], ['山东', '黄岛综合', 'shandongcounties:227-1'], ['山东', '黄岛生活', 'shandongcounties:227-3'], ['山东', '即墨综合', 'shandongcounties:221-2'], ['山东', '即墨生活服务', 'shandongcounties:221-3'], ['山东', '胶州综合', 'shandongcounties:305-1'], ['山东', '胶州生活', 'shandongcounties:305-3'], ['山东', '李沧频道', 'shandongcounties:173-1'], ['山东', '崂山频道', 'shandongcounties:295-1'], ['山东', '莱西综合', 'shandongcounties:253-1'], ['山东', '莱西生活', 'shandongcounties:253-3'], ['山东', '平度综合', 'shandongcounties:45-4'], ['山东', '平度生活服务', 'shandongcounties:45-5'], ['山东', '张店一套', 'shandongcounties:101-1'], ['山东', '张店二套', 'shandongcounties:101-6'], ['山东', '淄川新闻', 'shandongcounties:75-1'], ['山东', '淄川生活', 'shandongcounties:75-2'], ['山东', '博山新闻', 'shandongcounties:17-8'], ['山东', '博山图文', 'shandongcounties:17-9'], ['山东', '临淄新闻综合', 'shandongcounties:151-6'], ['山东', '临淄生活服务', 'shandongcounties:151-7'], ['山东', '周村新闻', 'shandongcounties:259-1'], ['山东', '周村生活', 'shandongcounties:259-3'], ['山东', '桓台一套', 'shandongcounties:23-15'], ['山东', '桓台二套', 'shandongcounties:23-16'], ['山东', '高青一套', 'shandongcounties:61-1'], ['山东', '高青二套', 'shandongcounties:61-2'], ['山东', '沂源综合', 'shandongcounties:203-6'], ['山东', '沂源生活', 'shandongcounties:203-7'], ['山东', '淄博高新', 'shandongcounties:401-1'], ['山东', '枣庄市中', 'shandongcounties:233-1'], ['山东', '薛城新闻综合', 'shandongcounties:37-8'], ['山东', '峄城综合', 'shandongcounties:209-1'], ['山东', '台儿庄新闻综合', 'shandongcounties:185-2'], ['山东', '山亭综合', 'shandongcounties:243-1'], ['山东', '滕州新闻综合', 'shandongcounties:103-2'], ['山东', '东营新闻综合', 'shandongcounties:537-1'], ['山东', '东营公共', 'shandongcounties:537-3'], ['山东', '东营科教', 'shandongcounties:537-7'], ['山东', '东营区新闻综合', 'shandongcounties:163-5'], ['山东', '东营区科教影视', 'shandongcounties:163-7'], ['山东', '垦利新闻综合', 'shandongcounties:269-3'], ['山东', '利津综合', 'shandongcounties:153-1'], ['山东', '利津文化生活', 'shandongcounties:153-3'], ['山东', '广饶新闻综合', 'shandongcounties:237-1'], ['山东', '广饶科教文艺', 'shandongcounties:237-5'], ['山东', '牟平综合', 'shandongcounties:281-1'], ['山东', '莱山综合', 'shandongcounties:245-4'], ['山东', '莱山影视', 'shandongcounties:245-6'], ['山东', '福山综合', 'shandongcounties:189-4'], ['山东', '福山生活', 'shandongcounties:189-5'], ['山东', '蓬莱综合', 'shandongcounties:109-1'], ['山东', '蓬莱综艺', 'shandongcounties:109-2'], ['山东', '长岛电视台', 'shandongcounties:175-1'], ['山东', '龙口综合', 'shandongcounties:57-1'], ['山东', '龙口生活', 'shandongcounties:57-2'], ['山东', '莱阳新闻综合', 'shandongcounties:241-4'], ['山东', '莱阳民生综艺', 'shandongcounties:241-7'], ['山东', '莱州综合', 'shandongcounties:239-1'], ['山东', '招远综合', 'shandongcounties:55-2'], ['山东', '招远综艺', 'shandongcounties:55-4'], ['山东', '栖霞综合', 'shandongcounties:165-12'], ['山东', '栖霞苹果', 'shandongcounties:165-14'], ['山东', '海阳综合', 'shandongcounties:255-1'], ['山东', '潍坊新闻综合', 'shandongcounties:635-1'], ['山东', '潍坊经济生活', 'shandongcounties:635-5'], ['山东', '潍坊影视综艺', 'shandongcounties:635-7'], ['山东', '潍坊科教文旅', 'shandongcounties:635-9'], ['山东', '潍城电视台', 'shandongcounties:15-3'], ['山东', '寒亭新闻', 'shandongcounties:133-1'], ['山东', '坊子新闻综合', 'shandongcounties:285-1'], ['山东', '奎文电视台', 'shandongcounties:127-17'], ['山东', '潍坊高新区', 'shandongcounties:421-14'], ['山东', '潍坊滨海新闻综合', 'shandongcounties:199-1'], ['山东', '青州综合', 'shandongcounties:125-2'], ['山东', '青州文化旅游', 'shandongcounties:125-3'], ['山东', '诸城新闻综合', 'shandongcounties:115-23'], ['山东', '诸城生活娱乐', 'shandongcounties:115-25'], ['山东', '寿光综合', 'shandongcounties:279-1'], ['山东', '寿光蔬菜', 'shandongcounties:279-3'], ['山东', '安丘新闻综合', 'shandongcounties:137-3'], ['山东', '安丘民生', 'shandongcounties:137-4'], ['山东', '高密新闻综合', 'shandongcounties:71-24'], ['山东', '高密党建农科', 'shandongcounties:71-38'], ['山东', '昌邑新闻综合', 'shandongcounties:47-1'], ['山东', '昌邑经济生活', 'shandongcounties:47-2'], ['山东', '临朐新闻', 'shandongcounties:205-39'], ['山东', '昌乐电视台', 'shandongcounties:1-3'], ['山东', '任城新闻综合', 'shandongcounties:73-8'], ['山东', '任城影视娱乐', 'shandongcounties:73-9'], ['山东', '兖州综合', 'shandongcounties:231-1'], ['山东', '兖州生活', 'shandongcounties:231-3'], ['山东', '曲阜综合', 'shandongcounties:13-1'], ['山东', '邹城综合', 'shandongcounties:181-1'], ['山东', '邹城文化生活', 'shandongcounties:181-4'], ['山东', '微山综合', 'shandongcounties:53-4'], ['山东', '微山二套', 'shandongcounties:53-5'], ['山东', '鱼台综合', 'shandongcounties:63-5'], ['山东', '鱼台生活', 'shandongcounties:63-15'], ['山东', '金乡综合', 'shandongcounties:129-2'], ['山东', '金乡生活', 'shandongcounties:129-4'], ['山东', '嘉祥新闻综合', 'shandongcounties:273-1'], ['山东', '嘉祥生活', 'shandongcounties:273-3'], ['山东', '汶上综合', 'shandongcounties:301-1'], ['山东', '泗水综合', 'shandongcounties:117-5'], ['山东', '泗水生活', 'shandongcounties:117-6'], ['山东', '梁山综合', 'shandongcounties:89-1'], ['山东', '泰山频道', 'shandongcounties:263-1'], ['山东', '岱岳电视台', 'shandongcounties:293-1'], ['山东', '新泰综合', 'shandongcounties:59-2'], ['山东', '新泰乡村', 'shandongcounties:59-3'], ['山东', '肥城综合', 'shandongcounties:51-18'], ['山东', '肥城生活', 'shandongcounties:51-6'], ['山东', '宁阳综合', 'shandongcounties:123-1'], ['山东', '宁阳二套', 'shandongcounties:123-7'], ['山东', '东平综合', 'shandongcounties:187-9'], ['山东', '东平民生', 'shandongcounties:187-11'], ['山东', '威海新闻综合', 'shandongcounties:157-1'], ['山东', '威海都市生活', 'shandongcounties:157-3'], ['山东', '威海海洋', 'shandongcounties:157-12'], ['山东', '环翠综合', 'shandongcounties:213-5'], ['山东', '文登一台', 'shandongcounties:91-7'], ['山东', '文登二台', 'shandongcounties:91-8'], ['山东', '荣成综合', 'shandongcounties:77-10'], ['山东', '荣成生活', 'shandongcounties:77-11'], ['山东', '乳山综合', 'shandongcounties:143-8'], ['山东', '乳山生活', 'shandongcounties:143-9'], ['山东', '岚山电视台', 'shandongcounties:289-1'], ['山东', '莒县综合', 'shandongcounties:159-23'], ['山东', '莒县生活', 'shandongcounties:159-27'], ['山东', '五莲综合', 'shandongcounties:299-10'], ['山东', '五莲文化旅游', 'shandongcounties:299-12'], ['山东', '兰山电视台', 'shandongcounties:201-1'], ['山东', '罗庄综合', 'shandongcounties:147-1'], ['山东', '罗庄影视', 'shandongcounties:147-17'], ['山东', '河东综合', 'shandongcounties:191-1'], ['山东', '河东影视', 'shandongcounties:191-2'], ['山东', '沂水综合', 'shandongcounties:145-1'], ['山东', '沂水生活', 'shandongcounties:145-2'], ['山东', '兰陵综合', 'shandongcounties:113-131'], ['山东', '兰陵公共', 'shandongcounties:113-133'], ['山东', '郯城一套', 'shandongcounties:83-1'], ['山东', '郯城二套', 'shandongcounties:83-2'], ['山东', '沂南综合', 'shandongcounties:177-6'], ['山东', '沂南红色影视', 'shandongcounties:177-7'], ['山东', '平邑综合', 'shandongcounties:345-4'], ['山东', '平邑生活', 'shandongcounties:345-14'], ['山东', '费县综合', 'shandongcounties:41-119'], ['山东', '费县生活', 'shandongcounties:41-117'], ['山东', '蒙阴综合', 'shandongcounties:161-13'], ['山东', '蒙阴二套', 'shandongcounties:161-15'], ['山东', '莒南综合', 'shandongcounties:105-4'], ['山东', '莒南影视', 'shandongcounties:105-5'], ['山东', '临沭一套', 'shandongcounties:167-3'], ['山东', '临沭二套', 'shandongcounties:167-4'], ['山东', '德州新闻综合', 'shandongcounties:179-1'], ['山东', '德州经济生活', 'shandongcounties:179-2'], ['山东', '陵城综合', 'shandongcounties:215-6'], ['山东', '乐陵新闻综合', 'shandongcounties:267-1'], ['山东', '乐陵城市生活', 'shandongcounties:267-5'], ['山东', '临邑一套', 'shandongcounties:49-3'], ['山东', '宁津综合', 'shandongcounties:193-1'], ['山东', '平原综合', 'shandongcounties:19-2'], ['山东', '齐河综合', 'shandongcounties:251-8'], ['山东', '庆云综合', 'shandongcounties:5-9'], ['山东', '庆云生活', 'shandongcounties:5-7'], ['山东', '武城综合', 'shandongcounties:33-4'], ['山东', '武城综艺影视', 'shandongcounties:33-6'], ['山东', '夏津综合', 'shandongcounties:223-1'], ['山东', '夏津公共', 'shandongcounties:223-2'], ['山东', '禹城综合', 'shandongcounties:235-1'], ['山东', '禹城综艺', 'shandongcounties:235-3'], ['山东', '东昌综合', 'shandongcounties:265-1'], ['山东', '茌平综合', 'shandongcounties:31-6'], ['山东', '茌平生活', 'shandongcounties:31-8'], ['山东', '临清综合', 'shandongcounties:65-2'], ['山东', '临清经济信息', 'shandongcounties:65-5'], ['山东', '莘县综合', 'shandongcounties:183-1'], ['山东', '莘县二台', 'shandongcounties:183-5'], ['山东', '阳谷综合', 'shandongcounties:81-1'], ['山东', '阳谷影视', 'shandongcounties:81-10'], ['山东', '东阿新闻综合', 'shandongcounties:95-22'], ['山东', '东阿综合信息', 'shandongcounties:95-29'], ['山东', '冠县综合', 'shandongcounties:79-1'], ['山东', '高唐综合', 'shandongcounties:43-1'], ['山东', '高唐综艺', 'shandongcounties:43-5'], ['山东', '滨城电视台', 'shandongcounties:249-35'], ['山东', '邹平综合', 'shandongcounties:11-15'], ['山东', '邹平民生', 'shandongcounties:11-16'], ['山东', '惠民综合', 'shandongcounties:211-2'], ['山东', '惠民公共文化', 'shandongcounties:211-3'], ['山东', '阳信新闻', 'shandongcounties:217-1'], ['山东', '无棣综合', 'shandongcounties:169-1'], ['山东', '无棣综艺', 'shandongcounties:169-21'], ['山东', '沾化综合', 'shandongcounties:277-1'], ['山东', '沾化综艺', 'shandongcounties:277-9'], ['山东', '博兴综合', 'shandongcounties:207-3'], ['山东', '博兴生活', 'shandongcounties:207-4'], ['山东', '牡丹区新闻综合', 'shandongcounties:219-6'], ['山东', '牡丹区综艺', 'shandongcounties:219-17'], ['山东', '定陶综合', 'shandongcounties:27-7'], ['山东', '定陶综艺', 'shandongcounties:27-8'], ['山东', '曹县综合', 'shandongcounties:87-2'], ['山东', '单县新闻综合', 'shandongcounties:155-2'], ['山东', '单县经典剧场', 'shandongcounties:155-13'], ['山东', '成武综合', 'shandongcounties:131-1'], ['山东', '成武综艺', 'shandongcounties:131-2'], ['山东', '巨野综合', 'shandongcounties:139-1'], ['山东', '郓城综合', 'shandongcounties:135-3'], ['山东', '郓城民生综艺', 'shandongcounties:135-2'], ['山东', '鄄城综合', 'shandongcounties:141-186'], ['山东', '鄄城综艺', 'shandongcounties:141-274'], ['山东', '东明新闻综合', 'shandongcounties:111-2'], ['山东', '青岛新闻综合', 'qd:qtv1at'], ['山东', '青岛生活服务', 'qd:qtv2at'], ['山东', '青岛影视', 'qd:qtv3at'], ['山东', '青岛都市', 'qd:qtv4at'], ['山东', '青岛教育', 'qd:qtv6at'], ['山东', '淄博新闻综合', 'gdy:2308:3185'], ['山东', '菏泽一套', 'gdy:3492:4042'], ['山东', '菏泽二套', 'gdy:3493:4042'], ['河南', '国学频道', 'hntv:194'], ['河南', '河南新闻', 'hntv:149'], ['河南', '河南都市', 'hntv:141'], ['河南', '河南民生', 'hntv:146'], ['河南', '河南法治', 'hntv:147'], ['河南', '河南公共', 'hntv:151'], ['河南', '河南乡村', 'hntv:152'], ['河南', '河南电视剧', 'hntv:148'], ['河南', '梨园频道', 'hntv:154'], ['河南', '文物宝库', 'hntv:155'], ['河南', '武术世界', 'hntv:156'], ['河南', '睛彩中原', 'hntv:157'], ['河南', '南阳新闻综合', 'gdy:142:1081'], ['河南', '南阳公共', 'gdy:295:1081'], ['河南', '南阳科教', 'gdy:296:1081'], ['河南', '濮阳新闻综合', 'gdy:3662:3616'], ['河南', '濮阳公共', 'gdy:3017:3616'], ['河南', '鹤壁新闻综合', 'gdy:340:1465'], ['河南', '新乡新闻综合', 'gdy:3706:4436'], ['河南', '新乡公共', 'gdy:3708:4436'], ['湖北', '湖北综合', 'hbtv:hbzh'], ['湖北', '湖北经视', 'hbtv:hbjs'], ['湖北', '湖北影视', 'hbtv:hbys'], ['湖北', '湖北教育', 'hbtv:hbjy'], ['湖北', '湖北垄上', 'hbtv:hbls'], ['湖北', '襄阳综合', 'gdy:3061:1500'], ['湖北', '襄阳经济生活', 'gdy:2675:1500'], ['湖北', '随州综合', 'gdy:304:1487'], ['湖北', '随州农村', 'gdy:305:1487'], ['湖北', '仙桃综合', 'gdy:509:1832'], ['湖北', '蔡甸新闻综合', 'gdy:1982:3165'], ['湖北', '新洲综合', 'gdy:2904:3951'], ['湖北', '黄石新闻综合', 'gdy:3031:3065'], ['湖北', '黄石都市', 'gdy:3032:3065'], ['湖北', '黄石公共', 'gdy:3623:3065'], ['湖北', '恩施文旅', 'gdy:1811:3179'], ['湖北', '巴东综合', 'gdy:3522:3179'], ['湖北', '咸丰综合', 'gdy:3567:3179'], ['湖北', '荆门新闻综合', 'gdy:3612:1936'], ['湖北', '孝感新闻', 'gdy:64:1114'], ['湖北', '孝感生活', 'gdy:3683:1114'], ['湖北', '监利综合', 'gdy:2199:2013'], ['湖北', '恩施综合', 'gdy:3724:3179'], ['湖北', '阳新综合', 'gdy:3831:1887'], ['湖北', '房县综合', 'gdy:3947:4736'], ['湖北', '郧阳电视台', 'gdy:3820:3659'], ['湖南', '金鹰卡通', 'mgtv:mgtv-287'], ['湖南', '湖南经视', 'mgtv:mgtv-280'], ['湖南', '湖南娱乐', 'mgtv:mgtv-344'], ['湖南', '湖南电影', 'mgtv:mgtv-221'], ['湖南', '湖南都市', 'mgtv:mgtv-346'], ['湖南', '湖南电视剧', 'mgtv:mgtv-484'], ['湖南', '金鹰纪实', 'mgtv:mgtv-316'], ['湖南', '湖南爱晚', 'mgtv:mgtv-261'], ['湖南', '湖南国际', 'mgtv:mgtv-229'], ['湖南', '快乐垂钓', 'mgtv:mgtv-218'], ['湖南', '长沙新闻综合', 'gdy:346:1648'], ['湖南', '长沙政法', 'gdy:348:1648'], ['湖南', '浏阳电视台', 'gdy:1788:3275'], ['湖南', '岳阳新闻综合', 'gdy:1699:2193'], ['湖南', '岳阳文旅都市', 'gdy:1701:2193'], ['湖南', '株洲新闻综合', 'gdy:2053:1366'], ['湖南', '南县新闻', 'gdy:1724:1632'], ['湖南', '宜章新闻综合', 'gdy:3088:4100'], ['湖南', '道县综合', 'gdy:1343:2502'], ['湖南', '株洲公共', 'gdy:2134:1366'], ['湖南', '长沙文旅', 'gdy:3830:1648'], ['湖南', '湘西综合', 'gdy:3991:4802'], ['湖南', '湘西文化旅游', 'gdy:3990:4802'], ['湖南', '长沙移动电视', 'gdy:356:1648'], ['广东', '广东珠江', 'gdtv:44'], ['广东', '广东新闻', 'gdtv:45'], ['广东', '广东民生', 'gdtv:48'], ['广东', '广东体育', 'gdtv:47'], ['广东', '广东影视', 'gdtv:53'], ['广东', '广东4K超高清', 'gdtv:16'], ['广东', '广东少儿', 'gdtv:54'], ['广东', '嘉佳卡通', 'gdtv:66'], ['广东', '岭南戏曲', 'gdtv:15'], ['广东', '广东移动', 'gdtv:74'], ['广东', '广东台经典剧', 'gdtv:100'], ['广东', '广东纪录片', 'gdtv:94'], ['广东', '广东健康', 'gdtv:99'], ['广东', 'GRTN生活', 'gdtv:102'], ['广东', '江门综合', 'jiangmen:1'], ['广东', '梅州客家生活', 'meizhouhakka:1'], ['广东', '深圳都市', 'sz:7868'], ['广东', '深圳电视剧', 'sz:7880'], ['广东', '深圳少儿', 'sz:7881'], ['广东', '深圳移动电视', 'sz:7869'], ['广东', '深圳国际', 'sz:7944'], ['广东', '信宜综合', 'gdy:643:1629'], ['广东', '开平综合', 'gdy:1434:1132'], ['广西', '广西综艺旅游', 'gx:1'], ['广西', '广西都市', 'gx:2'], ['广西', '广西影视', 'gx:3'], ['广西', '广西新闻', 'gx:4'], ['广西', '广西国际', 'gx:5'], ['广西', '广西乐思购', 'gx:6'], ['广西', '柳州新闻综合', 'gdy:1902:3370'], ['广西', '柳州科教', 'gdy:1808:3370'], ['广西', '玉林新闻综合', 'gdy:3289:4042'], ['海南', '海南自贸', 'hnntv:1'], ['海南', '海南新闻', 'hnntv:3'], ['海南', '海南社会与法', 'hnntv:4'], ['海南', '海南文旅', 'hnntv:6'], ['海南', '海南少儿', 'hnntv:7'], ['海南', '儋州电视台', 'gdy:1330:1669'], ['重庆', 'CQTV新闻', 'chongqing:6'], ['四川', '成都新闻综合', 'chengdu:cdtv1'], ['四川', '成都经济资讯', 'chengdu:cdtv2'], ['四川', '成都都市生活', 'chengdu:cdtv3'], ['四川', '成都影视文艺', 'chengdu:cdtv4'], ['四川', '成都公共', 'chengdu:cdtv5'], ['四川', '成都少儿', 'chengdu:cdtv6'], ['四川', '成都蓉城先锋', 'chengdu:cdrcxf'], ['四川', '简阳新闻综合', 'chengdu:jy'], ['四川', '彭州电视台', 'chengdu:pz'], ['四川', '青白江电视台', 'chengdu:qbj'], ['四川', '蒲江电视台', 'chengdu:pj'], ['四川', '大邑综合', 'chengdu:dy'], ['四川', '金堂电视台', 'chengdu:jt'], ['四川', '邛崃综合', 'chengdu:ql'], ['四川', '郫都新闻综合', 'chengdu:pd'], ['四川', '双流综合', 'chengdu:sl'], ['四川', '温江电视台', 'chengdu:wj'], ['四川', '新都电视台', 'chengdu:xd'], ['四川', '成华有线电视', 'chengdu:ch'], ['四川', '武侯电视台', 'chengdu:wh'], ['四川', '金牛电视台', 'chengdu:jn'], ['四川', '青羊电视台', 'chengdu:qy'], ['四川', '锦江电视', 'chengdu:jj'], ['四川', '成都高新电视台', 'chengdu:gx'], ['四川', '绵阳新闻综合', 'sichuancities:mytv1'], ['四川', '泸州新闻综合', 'sichuancities:lztv1'], ['四川', '泸州科教生活', 'sichuancities:lztv3'], ['四川', '遂宁综合', 'sichuancities:sntv1'], ['四川', '内江综合', 'sichuancities:njtv1'], ['四川', '达州新闻综合', 'sichuancities:dztv1'], ['四川', '达州文化生活', 'sichuancities:dztv2'], ['四川', '达州通川', 'sichuancities:tctv'], ['四川', '巴中综合', 'sichuancities:bztv1'], ['四川', '巴中文旅生活', 'sichuancities:bztv2'], ['四川', '甘孜综合', 'sichuancities:gztv1'], ['四川', '阿坝新闻综合', 'sichuancities:abtv1'], ['四川', '阿坝藏语综合', 'sichuancities:abtv2'], ['四川', '广元新闻综合', 'sichuancities:gytv1'], ['四川', '宜宾新闻综合', 'sichuancities:ybtv1'], ['四川', '宜宾科教文旅', 'sichuancities:ybtv2'], ['四川', '凉山新闻综合', 'sichuancities:lstv1'], ['四川', '凉山彝语综合', 'sichuancities:lstv2'], ['四川', '雅安新闻综合', 'sichuancities:yatv1'], ['四川', '乐山新闻综合', 'sichuancities:lshantv1'], ['四川', '眉山综合', 'sichuancities:mstv1'], ['四川', '资阳新闻综合', 'sichuancities:zytv1'], ['四川', '德阳新闻综合', 'sichuancities:dytv1'], ['四川', '攀枝花新闻综合', 'sichuancities:pzhtv1'], ['四川', '南充综合', 'sichuancities:nctv1'], ['四川', '南江电视台', 'gdy:1670:1822'], ['四川', '绵竹电视台', 'gdy:3686:3277'], ['四川', '射洪综合', 'gdy:391:1743'], ['贵州', '贵州公共', 'gzstv:public'], ['贵州', '贵州影视文艺', 'gzstv:film-arts'], ['贵州', '贵州大众生活', 'gzstv:life'], ['贵州', '贵州生态乡村', 'gzstv:eco-rural'], ['贵州', '贵州科教健康', 'gzstv:science-health'], ['贵州', '贵州经济', 'gzstv:economy'], ['贵州', '贵州移动电视', 'gzstv:mobile'], ['贵州', '广州综合', 'gztv:3001'], ['贵州', '广州新闻', 'gztv:3002'], ['贵州', '广州南国都市4K', 'gztv:3003'], ['贵州', '印江电视台', 'gdy:3043:4088'], ['贵州', '贵阳新闻综合', 'gdy:4007:4814'], ['云南', '云南都市', 'yunnan:urban'], ['云南', '云南康旅', 'yunnan:travel'], ['云南', '澜湄国际', 'yunnan:lancang'], ['云南', '临沧综合', 'yunnan:lincang'], ['云南', '怒江综合', 'yunnan:nujiang'], ['云南', '昭通综合', 'yunnan:zhaotong'], ['西藏', '西藏影视文化', 'xizang:film'], ['陕西', '陕西新闻资讯频道', 'shaanxi:news'], ['陕西', '陕西都市青春频道', 'shaanxi:urban'], ['陕西', '陕西银龄频道', 'shaanxi:silver'], ['陕西', '陕西秦腔频道', 'shaanxi:qinqiang'], ['陕西', '陕西体育休闲频道', 'shaanxi:sports'], ['陕西', '陕西移动电视', 'shaanxi:mobile'], ['甘肃', '甘肃文化影视', 'gansu:2'], ['甘肃', '甘肃移动电视', 'gansu:3'], ['甘肃', '甘肃少儿', 'gansu:4'], ['甘肃', '甘肃科教', 'gansu:5'], ['甘肃', '甘肃公共应急', 'gansu:6'], ['青海', '青海经济生活', 'qinghai:qhsh'], ['青海', '青海都市', 'qinghai:qhds'], ['青海', '格尔木新闻综合', 'qinghai:geermu'], ['青海', '海东综合频道', 'qinghai:haidong'], ['宁夏', '宁夏公共', 'ningxia:nxgg'], ['宁夏', '宁夏文旅', 'ningxia:nxwl'], ['新疆', '维吾尔语新闻综合', 'xinjiang:xjtv-2'], ['新疆', '哈萨克语新闻综合', 'xinjiang:xjtv-3'], ['新疆', '新疆汉语综艺', 'xinjiang:xjtv-4'], ['新疆', '维吾尔语影视', 'xinjiang:xjtv-5'], ['新疆', '新疆体育健康', 'xinjiang:xjtv-7'], ['新疆', '新疆少儿', 'xinjiang:xjtv-8'], ['新疆', '阿克苏汉语综合', 'gdy:2229:3643'], ['新疆', '阿克苏维语综合', 'gdy:2233:3643'], ['新疆', '阿克苏党员教育', 'gdy:2234:3643'], ['新疆', '布尔津哈萨克语', 'gdy:3377:4239'], ['新疆', '布尔津汉语', 'gdy:3366:4239'], ['香港', '凤凰资讯', 'fengshows:fengshows-info'], ['香港', '凤凰中文', 'fengshows:fengshows-chinese'], ['香港', '凤凰香港', 'fengshows:fengshows-hongkong'], ['澳门', '澳视澳门', 'tdm:tdm-ctvp'], ['澳门', '澳视葡文', 'tdm:tdm-ptvp'], ['澳门', '澳门体育', 'tdm:tdm-sports'], ['澳门', '澳门资讯', 'tdm:tdm-info'], ['澳门', '澳门综艺', 'tdm:tdm-variety'], ['澳门', '澳门-Macau', 'tdm:tdm-satellite']]
_MOD_SID_SET = set(r[2] for r in _MOD_CHANNELS)
_MOD_DIRECT15 = {'ysp:cctv6','ysp:cctvfyjc','ysp:cctvdyjc','ysp:cctvhjjc',
                 'ysp:cetv1','ysp:hnws','ysp:bjws','ysp:hbws','ysp:cqws',
                 'ysp:scws','ysp:hbws2','ysp:fjdnhz','ysp:nxws','ysp:xjws',
                 'ysp:lnws'}
_MOD_PREFIX_PROV = {
 'zj':'浙江','cztv':'浙江','anhui':'安徽','jstv':'江苏','njtv':'江苏',
 'nantong':'江苏','wuxi':'江苏','yangzhou':'江苏','yancheng':'江苏',
 'songjiang':'上海','kankanews':'上海','fjtv':'福建','bestvfj':'福建',
 'ningde':'福建','putian':'福建','quanzhoucounty':'福建',
 'quanzhouminnan':'福建','gdtv':'广东','jiangmen':'广东',
 'meizhouhakka':'广东','gztv':'广东','hnntv':'海南','hntv':'河南',
 'mgtv':'湖南','jxntv':'江西','chongqing':'重庆','gzstv':'贵州',
 'sichuan':'四川','chengdu':'四川','sichuancities':'四川','yunnan':'云南',
 'shaanxi':'陕西','gansu':'甘肃','qinghai':'青海','ningxia':'宁夏',
 'xizang':'西藏','nmtv':'内蒙古','xinjiang':'新疆','tianjin':'天津',
 'shanxi':'山西','heilongjiang':'黑龙江','jlntv':'吉林','liaoning':'辽宁',
 'dalian':'辽宁','iqilu':'山东','qtv':'山东','shandongcounties':'山东',
 'fengshows':'香港','hkstv':'香港','lotustv':'澳门','tdm':'澳门',
 'hb':'河北','hbtv':'湖北','ysp':'央视',
}
_MOD_NAME = {}
for _g, _n, _sid in _MOD_CHANNELS:
    _MOD_NAME.setdefault(_sid, _n.replace(' -15', ''))


def _mod_load(name):
    if name in _MOD_CACHE:
        return _MOD_CACHE[name]
    with _mod_threading.Lock():
        pass
    with _MOD_LOCK:
        if name in _MOD_CACHE:
            return _MOD_CACHE[name]
        # 8版：带时间戳绕Pages/电视HTTP缓存，模块修了电视别还拉旧版
        url = (_MOD_BASE + _mod_parse.quote('模块/' + name + '.py')
               + '?v=%d' % int(_mod_time.time()))
        # 分段Range下载：大模块单连接可能被截断，60KB一段拼齐
        chunks = []
        total = None
        offset = 0
        while total is None or offset < total:
            req = _mod_req.Request(url, headers={
                'User-Agent': 'Mozilla/5.0',
                'Accept-Encoding': 'identity',
                'Range': 'bytes=%d-%d' % (offset, offset + 59999)})
            with _mod_req.urlopen(req, timeout=20) as r:
                try:
                    data = r.read()
                except Exception as _e:
                    data = getattr(_e, 'partial', b'') or b''
                cr = r.headers.get('Content-Range') or ''
                if '/' in cr:
                    total = int(cr.rsplit('/', 1)[1])
                elif total is None:
                    total = int(r.headers.get('Content-Length') or len(data))
            if not data:
                break
            chunks.append(data)
            offset += len(data)
            if len(data) < 60000 and offset >= (total or 0):
                break
        src = b''.join(chunks).decode('utf-8')
        mod = _mod_types.ModuleType('_mod_' + name)
        # 13版补__file__持久目录：模块身份存档落HOME/.ysp_cast12，不随缓存换身份
        try:
            _home = _mod_os.path.expanduser('~')
            mod.__file__ = _mod_os.path.join(_home if _home and _home != '~' else _mod_os.getcwd(), name + '.py')
        except Exception:
            mod.__file__ = name + '.py'
        _mod_sys.modules['_mod_' + name] = mod
        exec(compile(src, name + '.py', 'exec'), mod.__dict__)
        _MOD_CACHE[name] = mod
        return mod


def _ywz_m3u_text(host):
    # 36/93同款：公共中转台名单直达relay，不经ywzplay302。
    # 生成名单时加载公共中转起relay/df服务（只起服务不现签）。
    relay_mod = None
    try:
        relay_mod = _mod_load('公共中转')
        relay_mod.start()
    except Exception:
        relay_mod = None
    lines = ['#EXTM3U']
    for grp, name, sid in _MOD_CHANNELS:
        lines.append('#EXTINF:-1 tvg-logo="" group-title="%s",%s' % (grp, name))
        pref = sid.split(':', 1)[0]
        url = ''
        if relay_mod is not None:
            try:
                # 照93 _ywz_play_url：ysp直达relay，qd/sz/gx/gdy直达df，
                # gx:0及其余（含zj宁波/杭州）走ywzplay通用缓存。
                if pref == 'ysp' and sid not in _MOD_DIRECT15:
                    url = relay_mod.play_url(sid)
                elif pref in ('qd', 'sz', 'gx', 'gdy') and sid != 'gx:0':
                    url = relay_mod.play_url(sid)
            except Exception:
                url = ''
        lines.append(url or ('http://%s/ywzplay?sid=%s'
                             % (host, _mod_parse.quote(sid, safe=''))))
    return '\n'.join(lines) + '\n'


def _mod_fetch(url, header, timeout=12):
    h = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}
    h.update(header or {})
    req = _mod_req.Request(url, headers=h)
    with _mod_req.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get_content_type(), r.read(), r.geturl()


def _mod_b64e(s):
    return _mod_b64.urlsafe_b64encode(s.encode()).decode().rstrip('=')


def _mod_b64d(s):
    return _mod_b64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode()


def _mod_rewrite(text, base_url, host, header):
    h = _mod_b64e(_mod_json.dumps(header or {}))
    def prox(u):
        return 'http://%s/ywzseg?u=%s&h=%s' % (host, _mod_b64e(u), h)
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % prox(
                                  _mod_parse.urljoin(base_url, m.group(2))),
                              line))
        else:
            out.append(prox(_mod_parse.urljoin(base_url, line)))
    return '\n'.join(out) + '\n'


def _mod_rewrite_direct(text, base_url):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            out.append(re.sub(r'URI=(["\'])([^"\']+)\1',
                              lambda m: 'URI="%s"' % _mod_parse.urljoin(
                                  base_url, m.group(2)), line))
        else:
            out.append(_mod_parse.urljoin(base_url, line))
    return '\n'.join(out) + '\n'


# ---- 通用缓存续签77（普通台）----
_GEN_CACHE = {}
_GEN_LOCKS = {}
_GEN_GUARD = _mod_threading.Lock()
_GEN_TTL = 600


def _gen_lock(sid):
    with _GEN_GUARD:
        if sid not in _GEN_LOCKS:
            _GEN_LOCKS[sid] = _mod_threading.Lock()
        return _GEN_LOCKS[sid]


def _mod_resolve(sid):
    pref = sid.split(':', 1)[0]
    if sid in _MOD_DIRECT15:
        mod = _mod_load('直签')
        return mod.resolve(_MOD_NAME[sid]), getattr(mod, 'HEADERS', {})
    prov = _MOD_PREFIX_PROV.get(pref)
    if not prov:
        return '', {}
    mod = _mod_load(prov)
    if hasattr(mod, 'resolve_sid'):
        return mod.resolve_sid(sid)
    return mod.resolve(_MOD_NAME.get(sid, '')), getattr(mod, 'HEADERS', {})


def _gen_session(sid, force=False):
    now = _mod_time.time()
    ent = _GEN_CACHE.get(sid)
    ttl = 90 if sid.startswith('gdtv:') else _GEN_TTL
    if ent and not force and now - ent['at'] < ttl:
        if now - ent['at'] > ttl / 2 and not ent.get('renewing'):
            ent['renewing'] = True
            _mod_threading.Thread(target=_gen_renew, args=(sid,),
                                  daemon=True).start()
        return ent
    with _gen_lock(sid):
        ent = _GEN_CACHE.get(sid)
        now = _mod_time.time()
        if ent and not force and now - ent['at'] < ttl:
            return ent
        url, header = _mod_resolve(sid)
        if not url:
            if ent:
                return ent
            raise ValueError('resolve empty')
        ent = {'url': url, 'header': header or {}, 'at': now,
               'pl': None, 'pl_at': 0, 'renewing': False}
        _GEN_CACHE[sid] = ent
        if len(_GEN_CACHE) > 64:
            old = min(_GEN_CACHE, key=lambda k: _GEN_CACHE[k]['at'])
            if old != sid:
                del _GEN_CACHE[old]
        return ent


def _gen_renew(sid):
    try:
        url, header = _mod_resolve(sid)
        if url:
            ent = _GEN_CACHE.get(sid)
            if ent:
                ent.update(url=url, header=header or {},
                           at=_mod_time.time(), pl=None, pl_at=0)
    except Exception:
        pass
    finally:
        ent = _GEN_CACHE.get(sid)
        if ent:
            ent['renewing'] = False


def _send(handler, status, data, ctype='application/x-mpegURL'):
    handler.send_response(status)
    handler.send_header('Content-Type', ctype)
    handler.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def _ywz_serve_play(handler, sid, host):
    if sid not in _MOD_SID_SET:
        handler.send_response(502); handler.end_headers(); return
    pref = sid.split(':', 1)[0]
    try:
        # 公共中转台：央视投屏/青岛/深圳/广西/广电云
        if pref in ('qd', 'sz', 'gx', 'gdy') or (
                pref == 'ysp' and sid not in _MOD_DIRECT15):
            if sid == 'gx:0':
                mod = _mod_load('公共中转')
                row = mod.gx_rows()[0]
                if not row.get('encodeM3u8'):
                    url = str(row.get('decodeM3u8') or '')
                    hostn = _mod_parse.urlparse(url).hostname or ''
                    if hostn == 'gxtv.cn' or hostn.endswith('.gxtv.cn'):
                        handler.send_response(302)
                        handler.send_header('Location', url)
                        handler.end_headers(); return
                url = mod.play_url(sid)
            else:
                url = _mod_load('公共中转').play_url(sid)
            handler.send_response(302)
            handler.send_header('Location', url)
            handler.send_header('Cache-Control', 'no-cache')
            handler.end_headers(); return
        # 河北/海南/凤凰直给，不进缓存
        if pref in ('hb', 'hnntv', 'fengshows'):
            url, header = _mod_resolve(sid)
            if not url:
                raise ValueError('empty')
            handler.send_response(302)
            handler.send_header('Location', url)
            handler.send_header('Cache-Control', 'no-cache')
            handler.end_headers(); return
        # 浙江卫视92点台现签不进缓存，清单中转固定分片直连
        if sid == 'cztv:cztv-101':
            url, header = _mod_resolve(sid)
            status, ctype, body, final = _mod_fetch(url, header, timeout=10)
            if status != 200 or b'#EXTM3U' not in body[:2048]:
                raise ValueError('zjws bad')
            _send(handler, 200, _mod_rewrite_direct(
                body.decode('utf-8', 'replace'), final).encode())
            return
        # 宁波4台/沈阳3台：清单改写分片直连官方，不走ywzseg本机中转拖慢。
        # 沈阳云盛京主清单只挂一条变体、变体清单只有1个4秒分片，
        # 清单+分片双层本机中转整包下载，老转圈加载（23版改直连）。
        if sid.startswith('zj:nb') or sid in (
                'liaoning:d447fcc472f14c7f14872d4e26b12d8f',
                'liaoning:eaecc3f39a6e94f2ac6197c229b4cd6b',
                'liaoning:acb1a5713531ac7feb7836b1b4db442c'):
            url, header = _mod_resolve(sid)
            if not url:
                raise ValueError('nb empty')
            status, ctype, body, final = _mod_fetch(url, header, timeout=10)
            if status != 200 or b'#EXTM3U' not in body[:2048]:
                raise ValueError('nb bad')
            _send(handler, 200, _mod_rewrite_direct(
                body.decode('utf-8', 'replace'), final).encode())
            return
        # 湖北5台24版：清单在湖北模块同一Cookie会话现取，调度只改写
        # 分片走ywzseg中转，不用无Cookie新会话重拉清单（23版同错-1008）。
        if sid.startswith('hbtv:'):
            text, final, header = _mod_load('湖北').manifest_sid(sid)
            if not text or '#EXTM3U' not in text[:2048]:
                raise ValueError('hbtv bad')
            _send(handler, 200, _mod_rewrite(
                text, final, host, header).encode())
            return
        ent = _gen_session(sid)
        now = _mod_time.time()
        if ent['pl'] and now - ent['pl_at'] < 3:
            status, ctype, body, final = ent['pl']
        else:
            try:
                status, ctype, body, final = _mod_fetch(
                    ent['url'], ent['header'], timeout=12)
                if status != 200:
                    raise ValueError('pl bad')
            except Exception:
                ent = _gen_session(sid, force=True)
                status, ctype, body, final = _mod_fetch(
                    ent['url'], ent['header'], timeout=12)
            ent['pl'] = (status, ctype, body, final)
            ent['pl_at'] = now
        if b'#EXTM3U' not in body[:2048]:
            handler.send_response(302)
            handler.send_header('Location', final)
            handler.end_headers(); return
        _send(handler, 200, _mod_rewrite(
            body.decode('utf-8', 'replace'), final, host,
            ent['header']).encode())
    except Exception:
        try:
            handler.send_response(502); handler.end_headers()
        except Exception:
            pass


def _ywz_serve_seg(handler, path, host):
    try:
        qs = _mod_parse.parse_qs(_mod_parse.urlparse(path).query)
        url = _mod_b64d(qs['u'][0])
        header = _mod_json.loads(_mod_b64d(qs['h'][0])) if 'h' in qs else {}
        try:
            status, ctype, body, final = _mod_fetch(url, header, timeout=10)
            if status != 200:
                raise ValueError('seg bad')
        except Exception:
            status, ctype, body, final = _mod_fetch(url, header, timeout=10)
        if b'#EXTM3U' in body[:2048]:
            _send(handler, 200, _mod_rewrite(
                body.decode('utf-8', 'replace'), final, host, header).encode())
        else:
            _send(handler, 200, body, ctype or 'application/octet-stream')
    except Exception:
        try:
            handler.send_response(502); handler.end_headers()
        except Exception:
            pass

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
