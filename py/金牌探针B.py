# -*- coding: utf-8 -*-
"""
@header({
  searchable: 0,
  filterable: 0,
  quickSearch: 0,
  title: '金牌探针B',
  lang: 'hipy',
})
================================================================================
金牌探针B — 最小探针, 与探针A 一字不差, 只多 init 与 getName。

探针A 无 init、无 getName; 此探针有 init(extend='') 与 getName。
如果 A 不出、B 出, 说明电视壳(曼影视) 要求 py 必须有 init/getName,
金牌.py、瓜子.py 正好缺这两个方法, 这就是电视空分类的根因, 修法是
给两份成品 py 补上 init 与 getName。
如果 A、B 都出, 说明 init 不是问题, 根因在金牌.py 文件本身或缓存。
如果 A、B 都不出, 说明电视壳没拉到新文件(缓存/加载路径问题)。
================================================================================
"""

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):

    def __init__(self):
        self._mark = 'probeB'

    def getName(self):
        return '金牌探针B'

    def init(self, extend=''):
        return None

    def homeContent(self, filter):
        return {'class': [{'type_id': '1', 'type_name': '探针电影'},
                          {'type_id': '2', 'type_name': '探针剧集'}],
                'filters': {}}

    def homeVideoContent(self):
        return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        return {'page': 1, 'pagecount': 0, 'limit': 20, 'total': 0, 'list': []}
