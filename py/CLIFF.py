# -*- coding: utf-8 -*-
# CLIFF
# 后端：https://watchcliff.com（官方网页版接口）
# 试验上站，成品下站。免费集现取签名 m3u8，付费集后端锁只标金币。
# v5 详情多域名竞速重试+种子兜底出集；播放低码率+分片代理竞速预取；首页种子秒出。
import json
import re
import sys
import threading
import time

sys.path.append('..')
from base.spider import Spider  # noqa: E402


class Spider(Spider):
    host = 'https://api.watchcliff.com'
    hosts = ['https://api.watchcliff.com', 'https://watchcliff.com',
             'https://www.watchcliff.com', 'http://api.watchcliff.com',
             'http://watchcliff.com']
    headers = {
        'User-Agent': 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36',
        'Origin': 'https://watchcliff.com',
        'Referer': 'https://watchcliff.com/',
        'Accept': 'application/json',
        'Accept-Encoding': 'gzip',
    }
    _cache = {}
    _refreshing = set()
    _lock = threading.Lock()
    _genres = ['BL', 'Drama', 'Historical', 'Mystery', '로맨스']
    _seed = [{"slug": "no-way-out", "title": "NO WAY OUT", "posterUrl": "/api/assets/2fb4b24c-3db0-4c5e-8306-a013e9658b27", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "work-878d8b", "title": "亚当x夏娃", "posterUrl": "/api/assets/531b81aa-d46b-47dc-a33a-51dd223a17b1", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "Black Latte"}}, {"slug": "out-of-line", "title": "OUT OF LINE", "posterUrl": "/api/assets/0df6598e-092e-467a-b546-93a1963484de", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "CLIFF STUDIO"}}, {"slug": "work-5guuvs", "title": "侵蚀2", "posterUrl": "/api/assets/2fd2ebbf-5c66-44d6-a8e0-b64e600133ca", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "love-at-first-lie", "title": "始于初谎的爱恋", "posterUrl": "/api/assets/86685d02-f269-4353-b8e3-7a3b14598796", "episodeCount": 34, "year": 2026, "genres": ["BL"], "channel": {"name": "itsnormalla"}}, {"slug": "bedside-rivals", "title": "枕边对手", "posterUrl": "/api/assets/4b08104e-27d4-40c7-96a3-e996234eef40", "episodeCount": 3, "year": 2026, "genres": ["BL"], "channel": {"name": "WENSI"}}, {"slug": "buddy-bloody-my-buddy", "title": "BUDDY, BLOODY, MY BUDDY", "posterUrl": "/api/assets/3f83b924-6066-4e05-b765-cd3f527e3293", "episodeCount": 5, "year": 2026, "genres": ["BL"], "channel": {"name": "PRIME BEFORE DAWN"}}, {"slug": "minhaicore", "title": "Minh Ai Core Exclusive 밍아이코어 익스클루시브", "posterUrl": "/api/assets/d13f8e6d-b9f9-4b3c-b12e-c595448a9711", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "Minh Ai Core 밍아이코어"}}, {"slug": "work-003215", "title": "侵蚀", "posterUrl": "/api/assets/22dbe7d4-b25c-4930-96fa-c47f22f72319", "episodeCount": 7, "year": 2026, "genres": ["BL"], "channel": {"name": "RIMO"}}, {"slug": "call-my-bluff", "title": "CALL MY BLUFF", "posterUrl": "/api/assets/f076bba5-0547-44c1-b928-7c7e0402a6d1", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "CLIFF STUDIO"}}, {"slug": "last-call", "title": "LAST CALL", "posterUrl": "/api/assets/b6d696f1-fe90-4632-bbdc-1358731edf79", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "FLOTCAT"}}, {"slug": "return-the-favor", "title": "施惠", "posterUrl": "/api/assets/4cf47df6-6e15-4fee-a76b-51781dd6e8da", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "MOONLAN  FILM"}}, {"slug": "bare", "title": "BARE", "posterUrl": "/api/assets/db9b75df-98a1-4198-b5d3-be31cf345669", "episodeCount": 11, "year": 2026, "genres": ["BL"], "channel": {"name": "wuc-dc"}}, {"slug": "physical", "title": "肉体劳动契约关系", "posterUrl": "/api/assets/1cd73e8e-f357-4218-9b35-f4c3bcfa5e9d", "episodeCount": 11, "year": 2026, "genres": ["BL"], "channel": {"name": "D.FAULT in the COZY BIN"}}, {"slug": "xxdd", "title": "DO or DIE（镜外：绯簪）", "posterUrl": "/api/assets/dc12755a-cafb-4cdd-9221-a0e989aa5008", "episodeCount": 30, "year": 2026, "genres": ["BL"], "channel": {"name": "XXDD"}}, {"slug": "my-seat", "title": "MY SEAT", "posterUrl": "/api/assets/17843364-227a-47ac-b926-6eb692308fe0", "episodeCount": 16, "year": 2026, "genres": ["BL"], "channel": {"name": "BELLSCENE(벨씬)"}}, {"slug": "offside", "title": "OFFSIDE", "posterUrl": "/api/assets/8c0af970-cc9a-4cb9-acb5-849b8ac498d0", "episodeCount": 9, "year": 2026, "genres": ["BL"], "channel": {"name": "studio kiwi"}}, {"slug": "work-2l9wv2", "title": "CRACK", "posterUrl": "/api/assets/d6863c5f-4aa4-43c4-8063-32631662f4b1", "episodeCount": 6, "year": 2026, "genres": ["BL"], "channel": {"name": "NUOYE-ii"}}, {"slug": "work-h1d4n7", "title": "NOCTIS", "posterUrl": "/api/assets/c27b423a-8f95-4918-a3fa-0f221f2f4405", "episodeCount": 8, "year": 2026, "genres": ["BL"], "channel": {"name": "AILUB STUDIO"}}, {"slug": "work-qcy47q", "title": "出口EXIT", "posterUrl": "/api/assets/6bec6098-e1c2-4123-98b9-b329fe967557", "episodeCount": 24, "year": 2026, "genres": ["BL"], "channel": {"name": "Maruru"}}]

    _seed_cat = {'popular': [{'slug': 'no-way-out', 'title': 'NO WAY OUT', 'posterUrl': '/api/assets/2fb4b24c-3db0-4c5e-8306-a013e9658b27', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'work-878d8b', 'title': '亚当x夏娃', 'posterUrl': '/api/assets/531b81aa-d46b-47dc-a33a-51dd223a17b1', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Black Latte'}}, {'slug': 'out-of-line', 'title': 'OUT OF LINE', 'posterUrl': '/api/assets/0df6598e-092e-467a-b546-93a1963484de', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CLIFF STUDIO'}}, {'slug': 'work-5guuvs', 'title': '侵蚀2', 'posterUrl': '/api/assets/2fd2ebbf-5c66-44d6-a8e0-b64e600133ca', 'episodeCount': 6, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'love-at-first-lie', 'title': '始于初谎的爱恋', 'posterUrl': '/api/assets/86685d02-f269-4353-b8e3-7a3b14598796', 'episodeCount': 34, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'itsnormalla'}}, {'slug': 'bedside-rivals', 'title': '枕边对手', 'posterUrl': '/api/assets/4b08104e-27d4-40c7-96a3-e996234eef40', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'WENSI'}}, {'slug': 'buddy-bloody-my-buddy', 'title': 'BUDDY, BLOODY, MY BUDDY', 'posterUrl': '/api/assets/3f83b924-6066-4e05-b765-cd3f527e3293', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'PRIME BEFORE DAWN'}}, {'slug': 'minhaicore', 'title': 'Minh Ai Core Exclusive 밍아이코어 익스클루시브', 'posterUrl': '/api/assets/d13f8e6d-b9f9-4b3c-b12e-c595448a9711', 'episodeCount': 9, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Minh Ai Core 밍아이코어'}}, {'slug': 'work-003215', 'title': '侵蚀', 'posterUrl': '/api/assets/22dbe7d4-b25c-4930-96fa-c47f22f72319', 'episodeCount': 7, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'RIMO'}}, {'slug': 'call-my-bluff', 'title': 'CALL MY BLUFF', 'posterUrl': '/api/assets/f076bba5-0547-44c1-b928-7c7e0402a6d1', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CLIFF STUDIO'}}], 'updated': [{'slug': 'work-cpvntr', 'title': '我的搭档是爱神|Arrow & Thread', 'posterUrl': '/api/assets/e8b74bb1-e8a2-4fa7-a625-cb55e9b11f97', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'missdavid'}}, {'slug': 'work-3nooej', 'title': '〈刻印〉 IMPRINT', 'posterUrl': '/api/assets/d29f8b02-0c89-45a6-ba39-74eba3061f85', 'episodeCount': 4, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'KROCKET'}}, {'slug': 'corss-the-line', 'title': 'CROSS THE LINE', 'posterUrl': '/api/assets/e0d06574-e3ee-4de6-98a1-321c75eef306', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CROSS THE LINE|边界之外'}}, {'slug': 'pure-obsession', 'title': '纯粹执念', 'posterUrl': '/api/assets/80652a0e-d232-443f-8249-29855f392674', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '성경김'}}, {'slug': 'side-effect', 'title': 'SIDE EFFECT', 'posterUrl': '/api/assets/b64035bc-bc62-404d-b018-726bcb9a6b0f', 'episodeCount': 8, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'whatif'}}, {'slug': 'off-guard', 'title': 'Off Guard', 'posterUrl': '/api/assets/ae5e1b15-fb11-4896-8708-7b86c448e084', 'episodeCount': 11, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'IJO'}}, {'slug': 'crunch-the-mint', 'title': 'Crunch the Mint', 'posterUrl': '', 'episodeCount': 24, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Halomarg Studio'}}, {'slug': 'work-24wtmi', 'title': 'BLIND SPOT', 'posterUrl': '/api/assets/a307064d-f2d4-4043-8e28-53d006d507e6', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NOLLE'}}, {'slug': 'work-9ll93i', 'title': '下一句', 'posterUrl': '/api/assets/91e18d1c-fcdf-400a-8dc4-6b885badd35f', 'episodeCount': 19, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '七月安'}}, {'slug': 'work-jms9sm', 'title': '교전 : ENGAGEMENT', 'posterUrl': '/api/assets/fa733eac-9871-47f5-87bd-b770c5c1ffe7', 'episodeCount': 5, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'MACAfilms'}}], 'BL': [{'slug': 'work-3nooej', 'title': '〈刻印〉 IMPRINT', 'posterUrl': '/api/assets/d29f8b02-0c89-45a6-ba39-74eba3061f85', 'episodeCount': 4, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'KROCKET'}}, {'slug': 'corss-the-line', 'title': 'CROSS THE LINE', 'posterUrl': '/api/assets/e0d06574-e3ee-4de6-98a1-321c75eef306', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'CROSS THE LINE|边界之外'}}, {'slug': 'runren', 'title': 'RUN, REN', 'posterUrl': '/api/assets/b671a14b-767c-435a-9705-6c0406dd6eb6', 'episodeCount': 2, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Donhanaa'}}, {'slug': 'work-sdd08c', 'title': 'The Forbidden Touch 唯你可触', 'posterUrl': '/api/assets/56593b30-d21c-4f83-869c-aa112e26fead', 'episodeCount': 17, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'ZH泓'}}, {'slug': 'detour', 'title': 'DETOUR', 'posterUrl': '/api/assets/fd0be941-ba10-4009-a724-5f8bf4d17507', 'episodeCount': 2, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'MUREMUR'}}, {'slug': 'work-24wtmi', 'title': 'BLIND SPOT', 'posterUrl': '/api/assets/a307064d-f2d4-4043-8e28-53d006d507e6', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NOLLE'}}, {'slug': 'byathread', 'title': '一线生机 [By a Thread]', 'posterUrl': '/api/assets/4faeeea0-b27b-4f0a-847c-bc40913d1510', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'Corundum Tales'}}, {'slug': 'a-summer-in-blue', 'title': 'A SUMMER IN BLUE', 'posterUrl': '/api/assets/053bf9e3-1ef0-41c6-bcf8-ebe055b5ae54', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'BLUVOID'}}, {'slug': 'work-ce8aac', 'title': '无面之夜 veil', 'posterUrl': '/api/assets/ff66dc2f-6aba-4a31-ad55-8e40c065476b', 'episodeCount': 3, 'year': 2026, 'genres': ['BL'], 'channel': {'name': '로베'}}, {'slug': 'the-last-prayer', 'title': 'THE LAST PRAYER', 'posterUrl': '/api/assets/45bd9bb4-df8e-4e02-b0ba-f477be0aa5ec', 'episodeCount': 1, 'year': 2026, 'genres': ['BL'], 'channel': {'name': 'NORTHFIELD PICTURES'}}], 'Drama': [{'slug': 'debut-or-deleted', 'title': '出道失败，数据将被删除', 'posterUrl': '/api/assets/43188fa8-0d96-41c8-a2d1-eee46a80b384', 'episodeCount': 2, 'year': 2026, 'genres': ['Drama'], 'channel': {'name': '무적함대'}}, {'slug': 'work-97bae1', 'title': '救赎少年', 'posterUrl': '/api/assets/f24c3b82-7479-4d76-a026-ace84e41bdeb', 'episodeCount': 8, 'year': 2026, 'genres': ['Drama'], 'channel': {'name': 'lobeCAT'}}], 'Historical': [{'slug': 'the-assassin-s-last-dance', 'title': '刺客的最后一支舞', 'posterUrl': '/api/assets/039bbcf3-5b7c-427d-9b38-de71aaa9b35f', 'episodeCount': 2, 'year': 2026, 'genres': ['Historical'], 'channel': {'name': 'Afterglow Studios'}}], 'Mystery': [{'slug': 'summererror', 'title': 'SUMMER ERROR', 'posterUrl': '/api/assets/251f3037-e1f0-492e-b57d-29a7b4bdd82d', 'episodeCount': 4, 'year': 2026, 'genres': ['Mystery'], 'channel': {'name': 'CHARNA'}}, {'slug': 'work-752462', 'title': '禁忌男鬼（MY TABOO GHOST）第二季', 'posterUrl': '/api/assets/db2d694d-6218-40c9-9988-d23d55208b46', 'episodeCount': 8, 'year': 2026, 'genres': ['Mystery'], 'channel': {'name': '黑化的老六'}}], '로맨스': [{'slug': 'after-work-us', 'title': '下班后的我们', 'posterUrl': '/api/assets/c9f1d2c6-99bd-43f9-9458-3e69f7b73049', 'episodeCount': 0, 'year': 2026, 'genres': ['BL', '로맨스'], 'channel': {'name': 'GAMBIT STUDIO'}}]}
    _seed_total = {'popular': 142, 'updated': 132, 'BL': 134, 'Drama': 2, 'Historical': 1, 'Mystery': 2, '로맨스': 1}
    _pic_cache = {}
    _seed_detail_blob = 'c-o!4d6QkmnJ4^JPB`N2c1Li`$@OIRKNA89qp=o3673=UIwo>8H5OG&Ny1hPZ$t?YD(w<T2#FG6(ZZ?)gteoHnQvn1-nwOQ&>!LbJ$Y`Gs_I^u>5e971G<@cGM{{&-|yM-fBnMMyY{^Na+;|pr)s}*Px{5b{_YnWs_idq-aN6b+PI~9YSRl7zj)#oPr6qopLDx+rQN%pY?ScXCQ-ALn_9A<Yag<ylTVFOUb&>?FP;!j{O)(Zkd1V{k*dyKx3zS(t*wf(4vH}@veYgGj6U)FuUNHkd$u=spm*_j@8V~R=iVHAdu#FaJNS>!ZkxagruOXI`THj@B5#yuEY?CPn!GWXJc>H1lmbtzZIbUs<Q2y1&wnv8g!fWK!)2Yd7qtwT*Pc6HGs&dNoN?RAZU|BJ=MQ2P3%8H<P8`9aXpI*?TRY<KfB(cUyqhUI_tb`M>vt=9>su9bZH;4Cu*HHE7VMK?Aq%Orw!e6SG1{)cv$tG?T50?VsY9x5D^#t6S1jg+8QGMTRSg^Ytk6VlIQBy%h98TlYLl?x4U0;elp=4<@W*`Q$0|FcX-~MPGu4f+O<=NaRpWzj%$v{-e=J6R95wz3SE|No<CGIVz#8uBm>kRA$jn<m{IMMQF*B*PZA`T=5&IKtQ#;XcNKE8GizXZAhCf!L->kLw-m01hgJnn6)~;<We$1SWS~;HO@W*=eo0E>Q!D18F_;Hg(?L1et6;@}_*eu-gvfGg#^Wa@*TS$$E=u6Go+Ba6$F}5~K-vnji@W*E4$1ZAVLr!&S41R2|Yd&BNIYfN63fko5AKTGo<BNmg5fUUVW)`V7xe>K-jn|pPD$x-we)(m^nri9&x2o5w-ux$nYajF;ez9=p#OS9em07@*O4eZ?40h5pgC#|LU>h<^Zn%kTRO%8wztv4shZZs}8;1RhZCeMNTnpJrZKUt-T|eGCc%?Ug_a7{!T%;6tO+pxECSP?schQyVe{g#6-JRaGJN<))*Ig}avtf-)HE*F)WD}rWv=jIatGSRVWx6g!5jEBr1BrrUxBx}OTy2`h)m*AZ<TgNM(K4Uvrmwb@>9KK80u8HrpPgI0d%61Gx2he_O;npVY}>YR!>=c*=QljPV`M{cUn7$yLnH&;VU4Tq41=7oMp)@{j*p!QD(mEf!NU{KH2r;lS$HsyJ)>DSR6BmVar=&H>$BCf8+J^L-XX5FV+q&5GaLdFxV=XEIt0$3444Z-JZ?@=^^SkufA8ATzK2Wie~OuV`@dQI<{nM^UthqS+n<}*v}0o1#x1|Dp53-}bJ>Ay8#ZnkS%k%rN9=jsN-Id$bLjde)gj8jHDgLkx<-qqKkr?9w`yoxPu%Oz9UmOJvH0!P(W@;WL0s6n)yhLJL@1S{7)(c$N=66aH>-!^)n8}l`*SA;A06o(`V<;_;k$=_ojpHB#P-Cv7q)JC8vpNQ{4e_FqP$;t=9w3tfW_OomHz+c7pwAb)(M@+MnFl+S~prl*)^*6SRy`CWX0PgxW!&85;~)^meFVYx1#!esC||Z3dTcgsKA=mb~m+Yx_i1~V#D@{ZDTAJ{-ig&#(6?tWNfX2zN#IxpNvhTjpd!i8fO?hk1<EslE66Bb1NEH75qA+9Av=#*4ZxqdekyxSO8};Y*JRPmOfa>7R-uBs(}^vSdm=*^{8o((1(ym{Lpy<00G(^imIktAi2aDGrj!lQQM%R7lte*{%o<GkO4s^riq>fmppIV<zJ664#oz}asMEf5#Nm+z)AT!Lw*$VR&Y;KKD~A8Z#GVh-MPdWlbEA!I5tgUK<H`jYH023xqujInt%KA6Hjm4u&MgjYV+1@6SyH8wsca2|F&uC)4!Q`W|ggU&Kj8NI^s;}s^T!XgkFO3)<GxZ%62{)^6BTc;p%VRu>FZ@>z0Y?#fc5us!dP=+r~)tUbp+DndBl#GoZ@i-G_^(F7%;vfA`eh%2hkcfBgM=Et*|Q31@=c#6`={iUym7FO`jDA~MC6wWzaB>ZC(0aw71BKkuXzwGFUliZkpi;S=bQ-o^Q!?jKpaH@9&2*x<_L#gDHOq`P%~@$$Vf8k2Ms3~#`0L&6}W&e~XK%c8MOYH}t!+`Iq!((9KO?%o|4K(|h2gWDCP!$E6or;VJ~$#IvBN)TF->)wf@y|2!U3V3SUoFFESBuzqj*R}zSY5}^MhM)i^W4sl*u!bhyzI(<^{UOc#^R8<9OD<0T>8Ja1+y3dP#e;MG`7eLEe{l3zg4?;XD4Lyna;Bqsdc&qoMZIi#;n`=`okngTqTT^ZDGB+Ifz{A9w3;?Gvf)lg$f=>zNZHxY@?19|M>4$$cMG7HJC}9xit~bFd;5;#uffAx3%3s~zI(0r)hGhU&{M$}QEO%(0uG?WCO|-Mt!PBbu}O(;%7*P5w`?8xb)%9p4ZxdHf<r1Wglim)qgrhm3!Fkyv18lB_UAWj-#%)+e9~C2t~n2cKX8yn<y;#M-2^R}M5OQ7^um@6J2pN&Dn3wvELc{zbh!cNVf<`_&S<pL7HlCH5})lmUU>R9t1cvCO;L_XL)aiOI_d<}4B@sOgDDXOFr^_#j$b`9v0>BdAB*zi)``rOlsEwk$;~Z5nb&j-(pdaAr6LL5QyZSCpc9@Mot;OPp+jKRpeM0)T#$N%Hh{);4){p~(n=&R#p15~oOkml1!F4#zCfsGe(YStBA~Z?3w0e?D&X@4{QkMEFKnL}9fGsix(v*Z-{AW*Ad)c{2Qt*+Qb01AA(|9qqIwTL8@zvb1v+%PbJeKbpvlI}Lu_yctY}^^tPGqARU)J|0a%fBgUXRX<>Lm8!9}PfQ!7J*3J8pW=)n*PiBkk9Zig$?BZKPELAw)7(z)P4vA`c8do3=W2?>Z&2jZ4Ofy~eyDxh`o;GN#w7mL>pVAK`0Tn$zA>aA^>?&43+?AlfDeks*EC#MQOe0tl~?b{24+O%=YdZw6~*k~MRodi}OW6~XG6r6<?^cI{1wz3e#6qL2V*91b!AI+qLBd!4FG6xGlO!jc;<2QRJ4{iRpdfUV^nDN)o?RahN3SI-WUOatd;m%=zs8O1NJ@!mO4+tk|7GQe^^~ii|oG=izvN_++o|t&PVfAo(&b_&K@&4k$&tCicp*uf(^XA`A&sRUb`QZ;=-v55~<p1^TW&39KOof-q{=GaowY%(J`BxSGRkfM^)f2yfbV%Bf)^hOd0Kt`B!3IEO`UFzOp&Nix0KOcV>fX8ggLmH?9KAL2v0&pQMh034zm=e_5U;H2ta%QJ*_P`<WZwRA@#ABU86yJaU=&>9kO}f|+(%(Zqkz(i*tE&FKQ~5bE%O@JFewczAHbtM03Jw0_F!aEs=~(bA&(zJH<>jW`w$2!N)2UfB8*$(6D$LaWN!1%tpmUZR|=?`0RhwiObKQYlvUyHCW|(J_5a)$!nT;Z(Y04ZRa+ofm@IJS;2eM}7de=p`<84a@Cnp1HU=uvDDWv^fqk)?ru9(w9Xj|&>(E%SV-d*J1wt4AT~4Z4H@M;vgcruL869K!I;&3CwkEf*Cp7>e=#BC~lLov_#<poe?1D3T^jnt4kev#15wMx;1&k8Twt;*E4`s$-znC)kAp7`rbQ+7i3o>Giwv`w|8i)M=nl~;3iWzd(#Ge~O1|2x$3oJbmamLQL0AYo4hPcA&n4BN~EyH!RE`o#U8b*uO0pQ^kh-cI>1?^<(&Cjj_;03r(@j4n0ITgTcAoM_fjo>Pzrpea++_^XfQ>$_DnM~M82{U6EG^6kkS%4z2U-kGgx^sb{4=m`m#^oR<1_aH+sMO?(i%|hcgy!eIg_Bam?`xJJ;b1mUmI3Aj$P_DM7(b?;l`)sO<wSMBe(^V)vIPvSQwRaT0*BlD?4BAStTj+N0=x~91vF)GlkqqFJxT@z-v0bLv=imF!t`K2pb+s9u1;+O3ed{Xda+KKt~0CP#=w*iFe7L~A)h|AxPMuJB!Iaw&VKGgl*Y|uQPeG0L|Y{(<lsmTfPS@rNWwpUj3H*=M%cy^rXfLh7K$))+!z~}fL7MHwcQxw1|TC8li#zuo}Q^=+L?BzLallS?k??nr+4wj;N~T;oc`(S{i9cV*WVg^{6%l>!=<wq*E1}^uwn=O8*yJG!`*j4el=(pbhDxR29?f>%K#K86NFQ##f`|gP*9i+d5bgXveSae6~n%G@W80LG*NR7ARH~Al5B#i0mBpdR2|f%V$eYyN@4{ioj5X>yU^QzqyO!(!i6_)-16)HzJ2S~Evo=_XmFTV33udJ_7Ow6Ce;lHyl!07E)9p|H009Pe_6V5fAQ?S-u&IMLw4J`dwS0dZRRr*JGQ>CZ9NN$FjW>O?j0l7Yy$<=a#<_TybOxgDsstoJEn283<g2B8uvfL*7*zwEt=3ky|}>i(8JKM>aVk>s=<Mqz3UfyR}WUde0J-$>ctl}Z26Z_&jUn7MCkZN!Su+a88M;=u-V4IwFJ|R!%=w|b>a5m{+Ayu+__Nwa?8Yj+fnV<xOw7V#()fkowJE>TOfl-#y#Vfg9qrQRm>>5oShq}T3+z2YlBM<d)H4@zufe~(;Fu?jgBiD!K{V;W0^<tgOgXmn>y$Q0GBDiLcMC-Zpq8LFlGnnh<3VNyKCaEbV{2xfc_G1U3XAGDjF1-)j5%A)F6O_QfelYX$4C_8qnanxL{iueH1N>pTRA#5%@huD0}?C0<Pc#*vdh@R`tHSx^VmG;4k0cs!`-+4DaUw)R=*`;u-;7WRL*|+f!%T*cg*#I=PiYdaW8<d9ycncJ#&sBRz$uj02380x%l?f}jQ$4GdAs+GPO}80Bx*&;EG+X7#rlw|}_&<qx0T9Cf#0Lkf??Szr_kZVv0lYtEp8gBFshq0<Un=e6pG!xw)%JpV-X_ajFz;27r}k1fm~>?#2T<`U@+Un|X8(1ON6RS!o~v}?C+F5Npuu9q*rT)2B=Bv@5AX8?9;6zIAk=+S~ZBnj>SBB;0l-V)2AtubQ%?7806(XWJk=fI{Q?Eu`6WQMyM0Ir}5m~ITvGE2peH9XDZuMcM57<~I?|J}1=0uYjmws=#?a}47^&L_}CZnJMq0@7f^vFIEZZeLuu{dw=`T<_xidJkI>-04@bNxSPjIRgpaIa!!j@5<qYyT^KS=Lgr15k;B1(ciZ|o?x^#DpKr;lROE6nkK;jfe10FEYKMwK@`3LBM*L^c->eFBOeq#UF3oZ9XB`>R-CGf-yK`H{Qwg#ojtO6>cTiFhCxl);^H_4?kAHB(0Ty;kz8+3IwqIU+xFdV@2GSH4KOSiNDCm3l;pht#;hCON-)7_6r)x2=T4GC{NCaIo5x3;oQ!3xoERkePgKGfOhhmz;~L!n-1=gxOO${Dp!0W^=D+S=zuA9d|Kk1kM#eJ@%mfE#fE;Kt7nuT{*iXZBP7t@8X}qP^Kf!o|>-&DXe__nc<}6AmFzq4wP+<||gE@R$YE<@tb#Xn4%f36`|MKI7+s78}y^G!L&Aqj7cQoW1GGty05Nc0e4yPckUN&`(CT3=U1Ue#e;*I{9&z3Hp=$$w-ZdpzOX|s&2q6-b{Y-($<@k#*y0=@bi%Ca7OxcJqn-rZA!hX-)<qr*VaC#E512G<aGhcrZnDS+%HuA^-|-JQjIXK`?g^M^-WUdBVcQM|{IE5rc(VtcS#k$m3xm&H8(V)32J3->QC+}`*2jdrk*!Z+mkA(cni$btpb&RgcPNZHGR^yaSj?jBmWeW-Wr-WdO#OVG5w)~X@sic8^5Yw9fUB?9P;H^e5Mn|?Ws&YzSA9c5iS11vq&1~#h}!RTa~lp0CD{p;*}@9JOvI(vTU{0I0SqcRL+6`_AXnmy~-zacHD9q_96iDyMv5i&vnt}z4f2JAd=oUDcXOV4qW$)TF@ci3!lFS$<OC{zZ~{qWYflWm*qbPEoF%R^oWm^a_>re;tIsa4>2C9sQQ?HxbUy9j;o)~G&UxrJ)Uwa^LQLS6tPVKxISYSTy@u`Ax}qaWdLAAhnDu$_Td)!0UyEU7h5QIr7gP230si_F?@VBq(>Ty5Vy{mSS~md;S983<Al<uwuqOQs0A+HkF+cSXmY+25bt*FSir)2QnMKmaw2QW_G}l=MK5E?NNcq?o`q3)m6-h|4EOW9-JmdU^<!vklpWMD7F7)M$iHAxmIdRZjJj-tk*M-9NW@@8;s&Z~E_E8{Lecm6cG>4DcVDLGEDy$2w#tWv~*bF1mB+zkjn+DT9Y+yF<op9>sCsXIyy5Da0F=f>Fi;>9`2E=>$x5i5b9lLYeg6_y&q);oj`Row;!*<=d8<2%`rSN9hxQF*ssXL;ngZwPD;W3(f5P-gjp(*y8JV`iH(4ocMI~OIymi!0ihL8bxwVBu-#uDsbh%-7+s1`o;$^hooM{NO4dWW~FUwoH&KBO;eiyh1Y=EXNmj3ORQ}BOVfW!GvmG}2t{@Y*iMkorX=aK8kp3RL*7BTH*U3l!Xj|P2PeN=ym)^kW?Rf0uoDYSi6xU^Zpm1}u6SbYxdF^AJM`7P{;`9=;Qg;Z!X3qSFMcz+IDix1GUzzKN7yH>K(Q3yOT%rl8kWcM;&eE11jY_PW1P)~V1l54p9Dj87X%541A^KLCo>~|U0WOmAAJBo27w&B{W_pFh4sJwXmH}e7!1mxfnc~@rpp>yC`61@t0*;NywR4ap?n^G2!ZU+9>dr54t+3&xWHf=n95W}0`0`Lx1ny^CVI{sbW(92UVfd1IXK&Y^C2zk%wLwyjDfNc^TdJbI5(6v;cX3|OhG>l7RwSCdQnA}9xR<51)35_z!D?@u*N2d+!8m4wT5ZunQ)C7Ub^0`uNUtf2ZicgJ=c5do8H4W#wo@SVNDeIR12`6bRnk|uQjf41cCw6kHsB5N9>m9ZGZmr-u^Fp_h-SB`&YmHe)izf+aE8UxY@sds(0!5D(u*HZXf|b3m6QTL9P>W69VKW&<h8Gg01AmeLJ}Ob#MOD{`uDz4}OMS`|18%@6tDePxe2*)9vj7fNO_^wh^qP$iUiSSkiut%XJ`*#Es=i(k^!5PtNcY$9l(40xcHWb9h}~f%Kw={v}f#G+|E-%kM%4;EJtPF-cgVG#a${_Y23~te%}osiGCH%EB2Nw0wDT>LoWBrn|hh&G@Hk!({a|{<)g?bJ)3O*W|0I`r-P~A5XstI`rd%Q$N0Yv-<J;w?7`b`1gG`fB586keVNEA6cIa$3!*>Jl)%DX@`Mz8Eh>yjv`m4Z7Idb62Rt^js{{^rwDQahGxkOv~|l=0EPDWqoFAOL;W+C1`kj44t?6YdZd5tboJZmnLkeN*<C#|Jv9b!2&1_Gi;9$lC&{oF3MEBQ<VLmts>*aRjs7>+d-wj*yLzC1<l6VMC;M}6FYSMuBnzaf+LB&PGu1OQlT&}3occqx;SX+dYK;91m<}WmiiS9XD;EH?H#I(ZNCOBVe)PN5GyNX4{Kn$dGlR?f2H#$XE`!3y|A2Md1U_E<c5>HCqlke6W61>KtH^!nh(Q?eU=fAQCgSeKG4m`Q`J(#G<nG;j$7Cs(l0aucLOeNDMWR541svkQ&$xL}OFcSbcM4_ytF3!>k4ebz6xeNR06tAtlXZa-kYXFKJsvliM(xIXa^bs^gJTDOUlDt`_ay<hHy`%CI#F%jTlwixF2rpU1i@&XP2mgx)Ge+CfSpWjYDJWG{K=lWws7yg{=0X2_m5Z4yS*=`somA)wELy$I2uWy$Qx)toov7)mI4u3a!Qso9vC)?lC3!0nD1xzEzh!#Jcj$<z$U$ac=7Cm!Oc&r=VzvOr!iuqg5oN{1VDKb<&VGv&_FdTsE{6T#TRNl`XLMV?)46R1i7!KA)Aw<!VfN{GuUiRDLsH2t)k=tN?K&0O=ROK)nom!cEk1#eYkY`;o`x$N8?v7Oa<Jte@ipFCa0&yQSq1e*1M7`p}Wm5R@)~w>{zD|fK;Rqnk-D~DE=C{6;VEb<pN4KVMVMskYKX|pg4@ACBJ&f;iF_?;zCZ6OR%9&9!^xfR&8fhNtONU>^ozUi!AgDYf=mQ(NI*UWQ~|yH-I>~i7dqs#|@`wI6DRss-#<B9`6WZCL@T{Q7WZ?Nv5noBgPEJKn_ON2FnVT4207ZR7n9m%i0K&A;EHtQmS~iRt?6h@max6LGH=D(*#QFC5N)hpuZxv;0K_0-llOQjV6LMu3<7jBArZ*5_N$rTL)-pHH8`|QAUp&X*4OUO<AbM0|~U0%#~YFTMZ`MfI!0l^90;6ZX`Jdpm+ryLTKK&k``8bK_VeqkSJ>#Q-Zc5BdJlN3cbXv<pgdh4GIhDTm&&`4MeAGEFp`Lq4XI0%#>l8h-hnxjY_h2*r`VHRu|n_!dfFkwX24*-AD@Nk~2yP;1U>~Je-BoX%LpkpcND!H<B4mHDNY30k*Ujid@7ExULaJM+%^-kh4-_zt653%9N3W%sMji+_n^>XcW0l!BUwCt;qtnAdlPhqFUDN6fsgm-zOzdfV3`Bf}O4%NRVp;DFHujC^oWFAYuRuxOAB^$e|4&Q!Q+5)?7nqah_U^8;OrD%6VXs7MeX73O-~oc}IS00iDccRzMD_I7pcoBSxyleZcP;&?G1+++l|ut~p~lM&L`8)Y^5tlES3hx$NwJ4tyN6Dow!>&Frp5FEqJ*S%h$z7$~$BNF)MofY*)@9gSt9AC0p-0gX;h#L88hVD@*WYST0&vW*&2&kakA$ZaG?J*cP)j>4+YyDeCESoaB!@?wS`v2gnU0n9_MS0yO)#;0S76>tdv*lQsvdhD><#)GCrXcW=<kc3{VmH_7dd3W{f^voX;8RyYO3xGoA$-@^YC=aA<RTntJr3P_z-gjh!fW+M^3lENVL5AM-<DEYk$a~@TcO$V-rW*1dsG4g5Ii*m$XT;C6&MAlB?K-vh+=fk?w*GcvV#}D!pka8`G~`>2wSYc=<)J7L^S)N(ZnLe1Raz^nFK&II+P-1qGu4X|+eainC7v~YMQKCWO45b^nS|QN=NVFV%~~C?X=2AeZ?86Q_{~JMp?Ye=Q!lQLdUlj02Nxl&P|k|Lx1o;);jJmNJxCy(s8(yR-o<wp?te&<@ZGWg$CuZ{*Sk&3#+gL7J6ejdFxc9}aKjofH)H9}uHD3qyQ&>8x!r{Io|~SIlj*;VL8%$g$N>%2%##o$x(amlQnE=au+CVVhs&dOsp4Jw7G-h%$)}l_z15b<KfJVi*EsYtHC_M7?XAHj2*7OFTK#szi`CW_)?*k>R+IyDi|EN2K>iy6h6;NrlEp$iZ-*(Hs&PUZD{Ex~IWkI)K^yAiRRGI}+1I?d8Sixw-Z5D@&P2+A;hd7HJ*<?Yn2^M`;@ZmG8HANg@O9crQ+!9^R_liBB?Aew5ojQ4-@2$N-C3<p1z)cj!I6T{ZJn(nbBoV)s^lgCnkp8+blK`$@by0j_5=XowIDYDz!#*d#q63fC>$O|6Z7Mf!J*n32$7{^OY%mtNInu+A%#)Bbg7kobu#$6$r%?=+!?H>WZYOv1#pqqj4?1I9aWQ7)~?40n|6jm^|4MFI$he}C=WgWO5?JyhKsDs^6%R*zfYmTg$x3yf}9I2kp_;FP!<LwdMz?rIXN?K{%9Te5wEq2l%{PRt|U%gr#4{yI2autC6130`stkOKkRWcC4*sW&egBWKdcpHvb)SPs@DTKgQSA2wv-F)jSe8_si91Tu2`+r9(qSn(qSy#5(y{>J?VhNU1Nm`q8Y}X?tKZG4%*y5c(gZnZg6Ga()o{jC$5Zh9kvNTD}i8fNo5~VIv5{-^uz=O!WzlCw4!78$ZvG@FBoQwGam?q5^yv*3?#*)J@%+>8c11d4Aw`IvNS&nmfip0bnoI#EM@TUJ@V~$|8nl+Sih#BfOczY@M@9)*hohO9mY3-ls4-^b-njLT)2IA;lYQ4tDg;B%7;G0B>l6e7vI0SI6vwti%~?EKyA1p%}oT;Q5KSnT4k=B5t1#(@$Pn><c0g^dh?%BsEO<u#b(BCCm=guBQA|FZFk`v6}kn=;L|Oo<B}Jp^C$jv{|F6v=h(vCw;mG#YlGB60r5p%$}b%ZE~Rd(R!Jk<6j*UoE}s8r@%(J($yhveZE)qyaSpwP>bE4Pa!1~DK^H4?1R20qG6z~0N{Zp!7yVP;_3qDh#=ENnTQ^ecH5V;ZzsBiE5h;Nk->SeUdB)8N1xI4HddELsoIi}kk@$@N#>8z%8V4*aE2&tKl7<YCO&=XDZ4+E^uhH%g?talfvv2V5SpWQ`;z<3hfA-TcQT!mBD5j5MycEiZ&cF=@*Kb8OEbtPrn?H<Udf%O);*Ixj_7B~_LNN(8@B7);$KGiw=qfk**=M(Jd}e)0u?daK6rl{k5@#bP8Yok3r1g{wX-#Z~{x(>THnjLwER<>zwW9JODppls5J0|7pe-Ey<q$!qUk>N{m*pBcBE_QW-~OzB;Z&E<TmAB>w0C+cR==5?ic@LVuF<rW+(sFlf&eszQ{|z8P6L+BE@qBXQ?3}XZqD^nN}5tvy@zjf4(#5otG|3M0W|L-=TkMEtL=NI!kE;a2-O4z4LnPCO(sC;5ERgEW4*<t&LtUi{G@HQeNXsfnyH?rMC37Y$c2=S0)F&CmR#QCQ)mhN2bdTh!{ay6R3xDDpZ4GQW+hrwy*4Ju2s#rTr8pW`{x&ucb}g`p5Txk1&i?TqU@QE4O1i%L)-Ru)nTD9el1{y8aw?6<SAvw_B2m;3s0K`y3ZN1t@Z$djVTQ-=6&0VJx!FH<segKZ|IOpoFSktZuC`BC8$y80PVII(N9S|6sKHsv;-*Ah8?b*=^v8UFpp=3u_1O7XwfOK}Z|?fSZ2<Y%rH{TP&3O1gpAx5byfjJ~T8I}A6onTh6%SJi3;Bbs<01iya~8#84~y}te+^gv!=?AW?p>rXKLoM*<%X&1g{fj@v9CoMM?bQ)Eihc5=!~UUGnAEcM9iac09UY7fxz`}zTtGsrRcqjpD&)8AEOE=OEIq$8UUqIwdj~C17IwzECi>qM7ecKT1aXttYcuV(BhP*TIv@;Fx!SAwn2$N<z5o(N~#*l3i=r&2yBfM;l<AuPhD7=eZ6;Lu0M}Gxzq*O7w(Uy`e^T38!3Y@MaoQvz5#-4L17!`9OOBaiWMyXscjP*elyNBEnA!tU?2fLa`}KcMvTBh&Z)_;L6$(|_7|Rc1{CZW0RQJk?Kt;>JCG3NXb+sWwV@(KuNtWwV4f3xRm#`)ja#>j0hF4nU<y_u(@Gc8!zw~~Nsw2AzlpRe&+DnJ+n$-&Haw7ZaRMzH$QuZRBJP?%<BTgE1H331`=Uv!a=c0r#b_muNHI9z9Ez_IZ7;DEhPw(f2<om<7jEnF>z3;aU#pg0|Adg)*>gY;s|W3TJuzWNBz9ZMOd_BYE+nKj8{Q@^v`R(S{O9UpUU_NnuF2p^g5luxg9{Jd=^grp;y9O1F5bP|)giC<7gG>0L3%R<fysLWkp$AqFw;I{rvM+90cylbxdN}w<Uj4Qbqv{H)<WiV4vl`4aJX>q7`9<Bdt~YCQSt|zx-~BDD<gDX%NbQc5Q%Ut334du-jLu7cB57@4i~@rZt=m_-N%fYKKz2Ulxt=wHbgE}aDNE^C^L+2@X50k5$s)l6E<P+@Blz06gS21mc8+71CE`40XQXSfJV?tO_z+)gS056{oLjlLeqp5$?UzgADX4V?=Opoz8uH7gwKN4+!I10T;)6q<oswT_^YzYE0Wne{>9L}GQQB#Tbm?V56{R^(NYToV<{~qx52^i1}|3<4|{JP8O-kMpMQuiT|EBP!tJld7$+Qn7rF-f_Y^0AE-68($V_g1n*<xyHN$KZ4j<;q93kj8|7q`?&pY(D)}2DY$WgsXsoF0!u8^XHyBS;1L{QwcoW5zQ-h+F+yQlkKUtT(Ut3$YJ2Lr?gau2y~6g2~AaV8e`xdx{6it;cMU%r!;8ldz~-|SL0*A4?irHq%X1}>(A45}@l=p5G$=H3SF((p@RbbAkv4rWgfg#T`C;m-cm&Yey?JZk{_cm}7UWH?LxPr$!x-au0rBZ6#(q6d>&VDd?z(xo>Z^sk*7eD}uKF@v&Fl0#BRRT69>ITl)&3T_eyb917E&L4BjE2^&j@3aF%4&T1ee`7y{d_(oj<V*^?tLG+nj|8bpf`M;hB6m22aY!6%+i+WpjJquzWwX-m{_c@pns^0w{r8m^I(>?>a`EPsr88eqisqS5dnb;KF*!1d0QJ&#F(*kS<<1i))q)2TSj>iQ{qHva+wZH*ZrAQK^U5R)*}qmm9o289r*`djQ@bap=pV<Vz>%v;M<weNDQ-!nU)ErXl#R~7lb&bYh5J^%qu~_od+=fZ)L$qCa_;(2|CYKtx`4+nfP;?t66!(0b3;`+gs(W2)@v9~#S~}Cs*EKpe@XAsgWg-W#xP2O>qeecL)~*UL0s1czzG0c%Z*OH4Dr<T)Sg{s!^Q6j!BqBte^+%^x&ur7am^WC*)x;sX}=3}fkKKf42yTKEq;BcfAC80;kWDAO`{d3N`%O%@K_3}83shfXDOA1<(dkh3zSi;2_UMmW~CQ^4NYxKrXC330tto#HyfirkLjzeE7Om0IqCo@cdqN#BB^bVr+fyE4Yj&)Ms+=7UilTS&YQ={F-i#?qe+vRSt{oib(C3C1`&huY9UxKO+LVoH|5kZ5DdxuVPcxNfN!7dT|Bq;0<MTrgf-T*8Ik-`k#q#rk+-5a0BoCl?gkWO>^ieQ`1TfE@as1ywYRtu#%3hq+q}+{!cIM2bW^HLsq8;+D9I2)7Z7>nSCR@!y0p38#d&}VXxo+MNg#*4F_zFaE*b@93Q;GskR?^(0}Kg91yxkPW4qB|VvgQeI{R7Sm-C|tNGcy;6a<Jnd95Qaz#4S2rN}W8MwB)vYY%zZdHrOyc<*L!KSn-R{hu?{()+i17rz*@&kp;X8Fe?p>67*({8{|Cp#`vJo)tv2GT8q)(+yP(J~|4ROkHr6ZTE_gcSPX;eFch$mV{Wz$XDp`w+OpLb&O1wz89;LcqqGPbZa9ht`Cq=PZp9AdreCr&PI#Oo7|dGa`A5)f3sujHu~yK6C0nc{<Z7zG68tF9shn!ctCW>Z6@vBGc#36bF+JOx)k#C-+j=3<HPl(PXUOWyskP?6=_bXc2uSh>;tYEfs>;fIw0^55f)q4ZM1YnO~e%iMrcE}0!vr9aKGMFO4aDLjv_d39qoVl(bB#HFdV(PdrO~xy7bOholl@QcYa((YJ}0$k-7vZ3hy~X00Q8)0X}9P90Ue&1r|~k=$9Y$kA6(};rylE?W^O`L8DWd7%}W~z-7iK!#+z2msl?Gy;^g*0t@>GXBX~WD%p4MkbCUjSx8Cm`dEjf)r==9>*u2QwLBFjQpQZN;oe9U+#{6u&ZUy4eR`-Vz=VqzVe!+$xOZdI?32ljqdFl@7e+}!0uboP0PB?tR2ljRC|-In#7_IpeLws9;{Ge7l&;+@_U2yqFGu4QEPy0Y21{tE1b}*bB;1=8%1%WfOHkew07>4D+n2kYCauw_rQ3I*lW-1H^D*9GCsLr&YOqsICDV!Y6D|s+WOAz8Zd;ii0ZZ%>EF1pXcMgB=<{5l+q~Pi?C*Xt90q7jsHBdVz07KtUp9xq{oPiL-u4)7_f4OqC|D{?v;Lf+&KlreJc>h|!$-C-Psd1kf29ByUHh}IkHo-Qr#sU<l#=E?NILQTk{~X{`|Kx!#ogLfWyZ(T7?cgj<zB`4ng?u1GK-tu|uhcPXlBOo&Z>?`kf-&-1t)S6$-$D(z%F%Z+MQHHrk5(w!*y)U8GT}PaE$kv?j{={QFP@5Qg8(COCH1?1;Y8Q*uTy6fH3ofrX=ZZQ?w8%J<?!_=RG8T_HIoWN*!IGfC!nvkjMS#JRPE~PR<|W<*iqjj>ZS+FOL-WeN5dk*24=$p*;9We%CjiRA8jNq?g+kmz=V=u{7LWr@yCSbRMQe`1BJ`vxo;@zgJFxY<DBxjjqsgbq0U#A{?h;Y4n;wZ?0?+$m1aAf912!Y6AeplTd-M{ahDu8Fg~vvk5|3hZ!Fy2_t<L7(o!wu3@lCiRoqGw&ptcx^p24&lZ{Z+rz#M0EZ;zdCAdT|Bi3n8r5q)c*-(X~Clpyi#G1<7I4*`WmdfUYlqD9pT3wG~$(F&u;hVr3Xdp*r{XkP9N9D8yFI123cPOcnp6nw9q$wD~sLlv7W(2UGv=qO7Y`?>d>x}EB>l`SDC2C3+Nz@oC1?IF&QT>B{hh9n6aEjegA{u!{Or#`vg*^_8n)<27_B&J*>1&gsJRGWdr#PO2sNqz7Fb$y|_4s~=4P#N@27`4_a|o>{bBcz^9y`{?HZC_y)YUI1{=7R)#T5T##6zGdbRHq5u)>rpNr7CBtC3Y3jm-FO!<Jy<S|2torCn3#v4q!H@gQdEE<w#gJj`A8<69pVSuE{F)67hV8it)lC$??dy1odQE0zV7L?lM3Yviu<SRdfMYw5a1Lq!%{_m9YP1iqpFMrazO1eXLChSKzNY!qM7(xZYDnP?KDbTmz_9Fk;9UuK<eooB7=>YI!89`)TZ4YG!*sMQg*4FMc%5|w(31bYp7n3rwO7(ues+=}`o1u7$;L@3(|Uz!y9&_HeGl~U2isR`;`U~y`-rWRUcNT^Sqt#xA?hWkwR;}KRoajbXs;^?6eki)LyugR%;S6xbfqnip{>Eztq-qnu@z|YTO0CH2Dx;B{mV7+5mSnop?weqBHIZnz_UPeq%!;Z8C`HG6VwLmW|qd(dd&1`Ll4`N6<*<@vq#j(8H3~}k~(S_Ti<q1h~VJJsQIBK`z72qw63ghpo+M($hc=o=V?Z0=549xo<^xio-{_D#pzcS<YrXrT5MGe(FKfi6mixcZ5lZXaBR@PwtlzTz7Rn%<(z_0bG0f(cuw#5l4VSH4CiUV(^gkfq=A;Gu-;!SA?<BAh<biQ?K{L}QzA8RT{W~y{|`|jJpx!Ls>hDV>M6{hEeRV?+E(}Wg5syHWK0y)ImqP>GQUV#OJGji%bLIq5T)ghZ)>PDNA2=e$u6i8RYD22x|0(RhmwX=rRI%lh`x6zb#7u`Aw{~yy{PZ@Ak>by&FX-TEqre)Y0p}_({fEv@T8H10>Rg2hP7$DVBG$2xqD3o*Ewi%$RX)-4pzj_&?w~#4INtxsYAs-JJAmA_T1-M<3F}JRC%ULys9E}Eun3R^%b{$A1HGFh{Z?u|LF$*wJD#BI`GA2jGs(^)4&S*hQno|yOqUL~^QU4Dx%(WX*jmbXExPHKM6rwLUgzBWg(`#rYPqp1Z<h*Ow&@R3I)>_lBB57RyY4^*Mr7Py9ja#0nwm-jhJyvj{X&cII&AfD91@9(TA9YS^8p@|>lOFaB)E;mPn?PN*sILj-okwTuWK?w2jVN&vmPb?lgI1WvYKn;fv>HLlnJrb<gER{2i^IwIvh_m|<QmgP7rRO&-Vs`w+7YzG<J(#o0YPrEhG>l$h>!ECIqqVD;c-M-Wem3V<j|)KcIp=)8cPzh`2N?6uish8m)!8exb~1BOt9h-YZ1OH4fYfdjg&CNDZ$K*?9|}lg)aGE#S1ue2CQmw^XOoA+CRO@yIy1)N<+Lg^*LnBf}$c4>i8u9?@U7-G`SWGEEaprhV2|+=YiaS0&vmsM@>tq1(v>?K`6+4v1Mx7)JykH4nF#1Ttvk|;WyZCKuk7lcjYMH+%!t#ZmZ;$)1uf<_vc=5GrRHs57yhCes1g5P1Q3SUL1vX5;zQ2xlV~JGB^l$A+96f7Gxjea%tC&$Z5pQFIJm3jCQrvJOI>?%f6vL&&*R}K>!VM^-w!6@L2n(p9%&no$}uJv^Vz_jY`bv(t~Q^RX1Aa(F7(0@NOLvb-o6%hZO<+0MOPpQq^BxZe?CSzhT>s(NA?OOB({YF)62;Nvh|d_G3CqoC@rVAHp8-OZw1Xv45$1Zyg<6p(x1MHGyh2F{em{jh^Ta#l-Q=F@Wu6ov1-6d3THO{JwYm`r?T<ddK!Z^05DP_MNJ1M%jW<s_rDHEij!85<pFXhk7bU06qvJHHta~bk6QF!}qf%yFPwD-9I-taI=5<%WC^?Hf$b6VS=?hYti8!NqOleQY{H!T@Vzhq&$~3!!AcG2j881jI|Y0)6?mH&{g?<cCI&fuXptN_p=A9jhmm}wsFgPZ3txxAO|4OP?uOx8E7a+-HSnip(!;hF#_3<O+`r|RBoaa`J#P?eyFKVn-vd@$z2`eqe)AL{K2(bOJ~RdwNmv>nX)U(S?9O_9#XilRM$%Bk`7iaV10zDX*Eui^!4?#@T!06PVe}83wPh@YM=kX6g;U0#>Rs2QYe5?lN=kc1<s_*ajd@NF=Gny$<5sxP9dtrw=VQwFXgarUKm_C_z$LVEICWLlF}ERW`{MO63_uigU8l|F<&98{+SQ^-<)1N@z&tVCu_!EAA~MPt^TlQ&#Sv00V_U|;u|@%U9MH2HYMPTpqZeHz}E>d1^1Zza78bMV89Kj6#)op*T~CQ@Rt}{r3eZ{mLE$+s8xPzfh4V_CUcpxA3eZhkP(J2so41DALQo(3kz=r)nnMw{K-*yrKlV5IwmRUX-E&p=jT!j1x*beUFoJ@`cy?p83~#awZSuNTAiP}-gq^RN}roj98|n0scQtm66Ovq6n&8YAVb$^Wg26t2MMvE271lV>j$D0fjr-oj!L>`!wbKE%#CfK+jTK+i<kHH9v)ddb!+L%`%ubI?mIR-wRLOt>*uy^-vPxuY>)HRCnK*l@Te(zpi8H1d~!|Q)F{G)%gP($sqnElKq!rcDM6*9*k>uhcN_&tv{RZX%7-q?9bL(@Tem&6v1F$#ucn4&Tsm`e;lbIZ`2+YvY+SU{8`xM5zJZN&)Tx$Hmt$LMv#HJ+<SG9r=i}q%12%(NqRb#pL1zoRMw?SZ%`$530tt2h$@#>%`7#7uyF`(cOhFH*ZzqDN8QnA?Jk`DYC+Cyn<^#?GLcpm-Kz7`<tf-_08oPDeQvpd+@^}8P=7Tj^JahWd$*nB_7l23(=DcoAc_X0(&w(m{P-&un0{X-KhiBqzXX?^*Y~y{K1K^XUR?5_S)KEFFW|C1KX6OO+AD&5!`zDryp^$M6gH5fTsosISlhpqN=B<%kxbZ(WlUzHKU8SK7<;?k_q3@pSJ$UEO^ia&FZ>+n%6u~jfIpAgLWd!UE84?c6E=H=DU@hU-5)rn!CBGZhGLRq6XNpna&%<m1gk}|kG^^W@&7JRm`O)J0x0m)E7^C{2GCb55NLM80MlW-Cr>OSJaV1@rEpJw}BI}>{VDZD-D`~y!M{AYyt^oqiZJWBjsTNAG2Bm5Qk48$FSLLVmP8{jo*x$Q9+q-gjOzR`XVLMc<DG!LU!6~m7bWi}AG}?n|s#R%fD=z(Ymy?4pX$Wp3C~?s?sdiv0HKpo%$gi|ItV&U%$k4;HT@K){ezm5x<FLL6bcwp(b)98A1=L$_sUXS;(2ih@UcLGIZY|Cq?oPaS@ka01J?bWZ^?L8&TmOBf72>~Nc<;uTy@VFlu~Y(vlEf%swMjUl<d{~3+|@h}r&^a<g^6kI&oA|leLQyh(N9a%%T(cmv?*#+Q?DC<BB)Z4l})T!m4*jNIQUub#%U_6ruA?6_0sA2-o=}}6LV|1`N}yo)OQ15AJ>_#9YB!<^`<Ho#_@51l`78C>tS6|-uJVI7LQ%0^x{&Hu@Y_he)jNV%&El<Nvy<nPoErod#rc;Wbe++^{pB?rQSh8TS<<f*izvW*HpD(a1Q{$=|QGqF=GZpkBT}0GwMwPyIN8=b5N-T0;c|19ZFw0R3P>4S&#m`j|Oj^?0t2D`jEZx&En;IkoRF!aQ=G#-8&SLeE()|?s^vs#@$-D_wHY3FPFd0kE^f-4}ofMf?RltoW9g-)EEO)35M60)qOGt55DYub$RjBm;fOds*AYls`SBiidu}eC5I<!$XwHuO2*~xn1fqy^$$}|!<Efk-^nU5pcqygO%5$8Lv|%oj%TYuMDt3Q^U{xf;o()RtAA$y;G-j>sccHO)<L@wi-zbka17~yCOyQ2a~N>OSG8g9e|#A`J2HyL)Gmuyr<RC5MIS79N}ZHZD$t7q?Xa1<qEQwv%`INKHCm<ULBuujGEdl&M{<p&wiZ}oPzHC=vsK;O7w&(!bmrdZT9^YlHmr_RCQ!;*d?b&dZ!86IfX7z(wm=#?!6o0w@^-HskltR3)I8tQLr_wI+509y%>}`tm4b^>^?(6Q*`lKd2M=!z&Kw^ZD3j4Ml)%GDWhX)JGdXG?2+Sy2aJrHJ*Cm@^VGH;6^}qdWoE{mb{87ObEJqE5NnILY47}xS4f19pxq*{umNT{b53cs_JnRx~R*yLLPVd}l#bozD2&KvQj$c}Lp)E_yL>9_xRMdOb5iXLo1^}gIZL#?AS;^UOCJRY<U=3w<K*2S&A>T9LsPN1(FxrlH9~#Vl)1SY)bl}KJaxL`EV|o@4_zKd?x^<D_)Ur6IIS!p9j)G*iqppW+`~T1fU%R$&|J?F;d`!xkhT^r65+13lt)b*K>Z<@u8B?o_FSH2b5x0Kho33nYaP?yE09A2;XD^RErk6pZT|+o1F^Z{YoRe#*Odq=xr2)c=T|b#az2n#W^Iu{Is0S2`<MB(&qmBj%sVAYKhKGg$5K9j|Wxb+g8zJc#5NAwUSuwSCgrvWBZPh~6xJOcqXmCKn6y?k4dAJm*Ig=#^WniV3({K|g?}A$0!CVX;KIqEfmdDm(#%2L90vLnSfiVidft}Y4WJv|kUoVEsC5?UO0;Rp&y^KY#8g(?zs3Aj{gX<(l?~;)(v;?|@1uOLpG*QW3q7~mhx_Ii--djf(zd8uT|KyhGYBO~z`mLMXP3?J>=P)CI(9pU--f0-n(t1==E2V}u8rmtrj%yW$b95Dqr3hnb|LrF?ELYM0*W`9i@7Y!Dn2v7m@=SJQCJRF;$+fD<NlwLbUFx`_$8&%X!EoftOmvY?pQWC{=Px~3iuQL*Pf^NhH~yMd3VNvPB`6>uR4Toz8hnF~)P$Df%V2|G=7uufJ9u>A-o5_YAHYfi5a545Iq~OebHd%PwxmA~rx^Fvo5<Q~D#wv+D(~!2Hh2^3z(kNKW~0j~mQT1up~m+=Sm~k$EcoQp(=XF$P$Niu&mYq6m(tAgY<%R41Qe$u2c$0V+^JBCMsgiOCOVaqANKP(gt1A(AHPgfJvh2>`ySNGlVzGM(|@WqPKBL&V%k-`IK5|iIx#|MJWL10UqEO|6qx#q*#b@zJrO6p&7D{75T$MGzg5}=9DeetG?m=$;gb|@*B_TBkR#t?B(R0S1yoHbI)R12!Be4Ymei$ENwusguAdy-x&ZjnKXz$w<#Hzg8~%j9Jv%e~a`oKg%geK<5e5h%Lu4=4Ici23W8|bVxI>y=v|(8Q6fE!B`N7TeKixk<ZOc!5*<q$9pK^Zh6O^gEx0El%>V;j)lj)I9O58>$ed?n~&wI*9(Kn%Ll{1yH;K=;4(5-T}J~@)y(?QU+J^3x8o~i~)yXzsy8hTC++XdX=g%+xNrIS$YWvT^+QR#yt96vmGI8Wu1uisg<Z<+RO^WN&I>Ajggr+m+7yA>N<Qq&jB1ll|aW^1XxfKQQop>(inXn2+`ebu`$yY$Ji{x=^#`OM_hROtrhUUn;^o3*>OVt@gQoeKq2pZO4?)Frc4ucpbJ>ydS)gai(aQLeNTtajuvHc2+2(Mq=34+Cr_+m=)F<c$AB3K-}k^V0vZ<&+iEwO|FZergkSyjndo=+&B($}uekLDwW14Z@Pr1ndv!eT^A|;jmMwIA(tL)FwcYuRnr{9K3mZB?GuxhS1;79$7p;JNRTj)mPsD?KnEB@l_k5SDbv-rYl!94&TBR&@?Q6GCZuzbml`$GyH}jy2cd4R>$|xQDW%%ONC+|eQb(Vo47Or^JRK;fgX^smb&rc`s0=w{Ac^P`9wD#_4oYfNbl}xD1*n%^yutgd39=cmn_?rGN1UW{}Hu8UYxtJc<F=JHq6XGU;WeYp|<tU0~y~+4{1#FLKKh&42Y&z)4Wm%QVKBK4#lAbZ%EXSQW<LPt9(mkJJ6&d8miWpO`E!OHc%{T+OlObq-ytc^)jqLwRd{Ym={aA#P#zqzU1F+6m>7a#di`!3Ah(<yje9OCtdr`u)w4i{q(L~PgE3tni|t>MhK}aWeGA(?bl1LbFlOjM{be{rQh<Zkwx|VOxnGBZ?%2TV-W63EXt|2>)7%1j*Z*bZDZgqSSSD$b;6*uF++{J9f<&EnP+^E8uC@yI@Xf^9PEcMxB;9mu73eg$LL+M^44%SO|{JEJNVQca98gzwmol~MXQK^0u*%brg|509dYNQ0=N%F^j3{cexu&y*ZUvLFWjRfoX+3VyMBXGSigFYDw<AyJT}Xh`xX)nlh9HNUQY3W3=#(V<+M}K8^w;SnyNUJ_J7(xbbpw<`r)l{11pm#bPImjO3H&{<dMeT=%E}DTLs3~t{qrbzguyy{GKA=rQn?~Y{5KT>sCr%K5}qy^`qY0+a)pg@XCj+_*yzlMg8!6Y(w4B6E>16{;540s0xb^dL6pw(^f4&ty=&+F>rZb@8UVYeoCY*nZXNpzo7QaUHb8QAKh?j=tR>7Y^7^TWn3zOdP|`e-%@)BpZMCTb@jWypFREK2bcbS<OEIqw_CS=c;iy_!{IwW9{%v}r|18^{|LP*@V9S1tbRQFmmkl}{rK+9AJ3io)#%)<r^dIz)vOh`-bPqz0s~~EL2w)htuM-B)!gm6xqm!=^M?!cdO`KW>o@;)eYX1H%G{6VkI=&gKc0T@_tQ6jyfXXa2k%mI&vU0n7XbFDqKvHO^u(3qvLVJ-5)v7VMBB>s`)<}P;D>K+4nOpV!xw+}?E09G%z>+<O0NP+)2B`o_<Ie^9HMC2$X8#G*Q(8Xc1?!r*~y(RSAU&-kD3Slb@uG8P64@{l*@*H9_LY$fu2sI4qcQqr2se`gO+Vo+Zw?X6i|BnJYX8Hq?wl|ODW0t2{0IS0nIgQD9#Y6yLvJjm<iW1;=7EB|6qcx)%J~>CbsOTw$S@+-4x^0-v4-cm)-R;slC5_d*a6r->m+%n%MH|4Zoh)JTVfi&eW1DIil4qp?L~@v>p=NLXiWw<xCg1s{yC?6IGk3MJp+OO&K0oeKypdgBl%|9;RELeRg9hDBiJc1C~3Qx07R_7f!GXo?19l=T}RPcduFNDThIpCv2(l?Y`0e{ZwwND5@X4#3~Gxk*F-O>V$PG-uP073aUD|{rTwJnoCmT(0E<nAw%vSSqrA4wT`J&IPKudTZ?xej&Xf652O=n>JLqiRN?$6?gkiU1okhvg4?M&cT979t6O>r3s;3v$EDoR(_<j^Do|fKa>5&eG)o7LF3o;C=J8#k=7lBFLvBUO2$gE;F_&P1952Q0BY>J5%NI`c?%eEf_hUrne}=uX{hz}Zje5sFnfPxT*Gr1_39AGcODyp2fl6zr4K&D7PWU)QdD7hze8xo)Jw6pQk#)fr!)URvXENuOw}neTCZRBEoGPvxU?shM6%92TD9vYq%3~{XTbd0};P&<`uvgvN55sYMOfg8p-bl)KbJTBz+Kvb5YuF>nT`&fOdpOSBBW0Y6?*a@z=82gGDpgY<D+P<X1F#886P(;q)Mu@<(=MwzSVr4-VDQ!D-nCI{DSZP>DX1w8wSBOSrG=5%fOu+8@1!=}P`&rxFGJ0}wRq#+2vN0=K2J%4lsiYw3y7o$Q&Y&Q;aXVXo8=EY)s6E-=Pm~(85s?CKU!$*TGPX~GU9GHda6oO>m|!w%yzi#z5QR6(T?uJ!j|5?FuE|Nj1n-vs&pnKce7QB+WR`LA*$pMd*qz02UlJnd^_5Nn^8p}&p?`#U<+=HtM1FoKAHZ{d*#9-k8F{G`)5bjqC86sbg_}-j&;D7HjxjNb1oRPF<agwOQZBZJg{)@)@b0ikyJvb@kNx&5fk8=^S(}?LncepYCH7pv!;B~wbP5IJ{=jxXiINMQpaz48ZNfb0YJUAVohwY$_%AD9EO!|Dk!f5k$^s<eaaglT1StTdRz1vr_uv}Q>7tQNn0tGmqo0oUU+b}fBUmhj|Ua?)5F%r*z#JXfj~xC(?d+c2Q9i>LmEbuVIH3EAG)}3|AWyF<bqTG?7B77(2yKlF5pvnV4NG@G^rUn_ZdYR>cy|_EPl9eWEf5jH&do`!?rwBPVbGv?x(;VPMtn%82ezV40B~)|I4q(y%x}jhBD71Z8y`@<Wy080(M$b_XstVAg0UV1FFy6D30DER0KPBV|8z+wH^Xc1!k#>YD3XoNjcrlDncd6LO5BBVz@-ylZD%FlzqE>xc~K-SUtYTlU)HNqq=W;a$7QbqdY)!CEGM&St^R8_s^Z_%+uOoveKH`0oRnKjQdiWsZc^aG+lHALv<bw(~0`cdxKloMw_})Ii@87Qt})D;%cLzHX*l0b1u1B76x8Ky+1#@aQExM!;>qDbM1IA0j;M-9oEV6LM`k)^?l)~H4srIx@S9Sydv}c)8OszF5DjTybKk}s0{ntxYCQ9L%2$XrB)_u?Id3wX(;Wbj`_jS#Rpd@oO@-y|IPKq%inbddhyzUktBoCT@UguDDf&#vRP{-CAO=&4Vp5Q*`x3jFL$AL=QcRkV0QnQ6s{&ndc4nN!jmm9pVyXZk}b})byk$;#Au{)7kbx^FTH<!aQqO~x^&^Q-gk!|v(QIbRtYAIqHwveu1L=rMtZyxdJRY4xY9mo>5KOkZhwW*sp5G4?oap64b=+0J@a0Fjygn?_|ND6e&O?Pe!9O8e~qbh%Ha19%0!kQM4cYUX$iehM>QT)YsSp=*V$9}t9RsH50>!Kfx*K&<HiQA2XK>A?M3aERD>NPH;f2^<%A8F<<<7lvHR~)s}^v@rL&)R#iHYe*WeK?^~S>J!-Pzym8_%Ty1^-!Ty)Y?E)KiNuit0kVbC1qTUl}r0RrM`;+{3ZMb<hW5-*mqbQP_a_P^abaixoI_0Avfef3%Q(E3_2i$2i{BbpwAqbMO&j&Z=0XxeCC)+M)obvvEGcPA-Uczbs6?JX*@J#wc1?Jar`Z~pMo`=6JR)qP|7OEt_A(6CeoC9|hal`_|)KB25A+*+OhSsAQ+!3r(@_Y3FF{QHHs&paj(XIBJ9DE>?8Zt?8&jGv4#O;tOl_k@?K-l=P)$=<cWmCNgMbF>09fw_t0QPE5d(lxdEa*WZlSGl;nSSe3|84`)GGVnd+^F}B&$QwN(YB;^9q=&70$a(eCgZUlB`#x3u_ND3S>FGT?V`&zg($1>O*T8B9R}MbDuaBnZ7aOXF4U~%Q%BA&`ik&5+hMjR(z};|~uJjB(fCDD?LGhdazq@G(&(BPPXI7KDs?Ed*r~WYJaX^E=sBDj3_>m1kdn)~947R{K8FlLNXgVLv#Vftr`yt@{L+@bO<9ag)z~;8WPElLx?#((!)lgh1&3MH3q%Pg0kyv>D-~oD&<``8wuUhc-o$i%g!w|;Iu9wzV+mfeW2p)hfKw^oFlQ$Umh|(Ut5RfP@)o|Sk(+o%XXYi2}X43BAhtU3Cd9QbEY@u~X)O|gdj<WQm5(uKBj=oep!yD-OJS<6UG@Zcl&-?QSJ3s&8srjyh=Wk!yTWy`%Ngb}YzwCDItaeZ{mj5z(2#FvHy=&eO#Dtlo#zEz+I?{8Y32j$)*R+`Gg{fVyO#cxQJ`D8jtp?X_lFzMhCc5rl9PC|wdrbbM^1O6gphgr>)6}RNcU>`9_avyP^iZY@N$`w&<&_lwX-ArhB}fJ#`t9_dsaTPLxOcL5<M86UXBO^X9Hl7S;>K%gKO92W_sey!{;I5lCx`m5PS|3eu4a7c+;@XdXBX}qUOIQ8Ohq4=+#j9anTBUJ=79r<ns0!09CcgCKt0A&F?q<09vYE4bU9nBS$#z)2zc@vT)_UD7jQ<~CN^#Sw~6iz_#Incc>1|9kCz)|TW~DiQZ)@VzK6}RHG>YP&WBvaE@6wYYVgK`-mwdV>-$#_+pkM|@X{!J^3^moE~sqiWi%qRxapbNtnrxYoDDs~)F$h@`@%SRa+hA89bCJ$GWu^PAys>)_f#9FUY*>H>ypNaawDZHx;=S%qMH+Kut1@@iCDdCTItNNfqdz&^xa(d<XE+_+Bx}0=#Smit7&F$_41xEEhaM{qoP{+OaXUEZ=H|=rJB(epqIRXUDXJa)#AI?`UmfH=TMpvy)gCC<R4P3CU!>ZVOehfn1(D3J@76;R0|erpcYHFWuHx=3gi@rGpMTb+YbHR$3CNafnlWj349H`h(wWqF-eI@yWn8#S)wUeLuogjyik@p<r6UIrqI>Kzs|mgUEiG?><jju{OdPfFDVH}hRthEpY6JGtmA-W>H}mbBx;C99g~fqo-NdF9@-XMveQ|tt@>9V0;ZFKn!n%w=JR1o%o5-4b_t8vMQfN@I}Mq|KmR$FrpnK3E$^aioFF7eX?*XNH|ee|UjMv9a%&RJL5<qNjvc+z7N}tsz5Gqj1A~q^)ljyAXi7LI3+aNPh8FZ1W+*Ky=`l;wG)fs0LMaRU+4<Ln1=^?;C7GsHl?rn5GEo{Y(4}H2tCe1M<8pMMzFJO?KC+mpV=-0!E1<3D6xWGoNT^?3sj$9{Ff>$Vjv_0|wS$2Q-kPXGklwiE=at9h+;}UpqaT8dQ>`R*wRO6wo0gt9WAw5>7+0q-?2ZQoBFKX%C^K5Z+|)J+@Gj>Z;CjP^j^nBnhOTdDZ6B4d>8epoh~B8?)O=qF)_@2b*^X-?K5V^~0bW26VcImYEFmd=z@ghp6pS`Bj%y;`g~TKCLD2*E84D#1Tx!ilt-&`U{ztYZj%y*VhM57%C)ZGcCOw}<&S;<M(H-nK_6$ZZtTaHkBXc|BnDNx<p%kkLY8xU9y)aGgf2K`qmrF~=WvApAT7uw>A{#|7Qo8a|H%u`HgfYx6ubho(Tc3Q(bvGqVZYZag9-?f0tD~ag8^2tbvL=zF`*14gpjx4t8Pb@En#%f?f!jfYMr%UL?eee1$kH2poTRr8ET_n)@tJCRaRvs0By6ihUhezO#?%E<*^h330(47QgC0+}xjg>XT20Rcnw5&4HQ5|P71m<Ysry0T1)tD6gBdqpP^*6q0Wd2SIcw50hB=Aes}Lzw+fpW9q(*-XyVy1|(@XMgT<&zVHW{Kjae6>UN9uCnshTHKfvloeXd=0E6eZ3rck5r1?9lQ5#FTBQBO6FH?_5H@#f`C%qLBbbEnoTd=o2$Gz(xY-*I@gUM4fcWQ-iYP60nwWyIe$7@n+=LjcN=uD4>a;@RYIi@+7A#n|ajqN}gZ-Zq7!2-Db^ks32v6T!)70P@vK%w3(o8@$0-?#l-o@uN4nQfy~yaH20-0w+`Z42c{!4)T5zY)=gZDoEWwKZ5b6M2db)oQlU0`nO<+?IWk9`VwZm{$2~p+sN7K5fmDV0X+qP2B;CV~<N81P@X^$v&^ia**Va0dsA_r;i!yedP}s<r8=b}SuSatLQ#2Y3u9O5&OA#ssrb_(iTIxUR+OS;BTJh0bKfnO6i$D*56ThIeFUy3f!DJc89t2?JaR+Y3beV!IM>?`B$R#34QzU3QU@g|*2$Nh^ZQPD|a5q><PeDMRQAcDf09>5a3>PdUWsPc=cdfi=us%e?yrrgfic!fPrzRAF?mL$r2A;)6mexU^-WVLZvEs%UQ?5x}^r-(63A>D}yq20N<t+)%xKW*B@xz;oA0GphUOm!EKdE66VAE)-*_G4_qclkNU3v=^m^0PemzKTz&h^fI*8li&*X;lCD^sAVgh=YtP!HKaY>6ICRU9`o%A{@a0i{=%>>WG`S}|^Eol4=6<yK2sQ@dkAWUMyUQ~!T2V0~L^M@FHvLpK(`y~@_qR&-Bzq=u!0KTq$D(W9JX_o-dHpk%Qea%q&+{hW`?Zd#b$NKabOyI0au*JlCVggcs5n_HpErP#9l+23|9kujD?0U*TE<|xrC9Ldx50FL1i^nqDevo7qvG6o-QQ`l(IOOhV+qkJkDFqm;7Y=ABT<Us3^qW5SFL4{@HC7lXO2gt2C()X8@-VOiX{|_&qs4M'
    _seed_detail = None
    _plist_cache = {}
    _seg_cache = {}
    _seg_order = {}
    _play_ready = {}
    _prefetching = set()
    _play_locks = {}
    _seg_locks = {}

    def init(self, extend=''):
        pass  # 首页纯种子零网络, 不预拉不占带宽

    def getName(self):
        return 'CLIFF'

    def _ctx(self, tls12=False):
        import ssl
        ctx = ssl._create_unverified_context()
        try:
            ctx.set_ciphers('DEFAULT@SECLEVEL=1')
        except Exception:
            pass
        if tls12:
            try:
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                ctx.maximum_version = ssl.TLSVersion.TLSv1_2
            except Exception:
                pass
        try:
            ctx.set_alpn_protocols(['http/1.1'])
        except Exception:
            pass
        return ctx

    def _raw(self, url, method='GET', timeout=8):
        # 自带传输绕开壳fetch的SSLError: unverified+TLS1.2优先, 再默认TLS
        import gzip as _gz
        import urllib.request
        headers = dict(self.headers)
        if method == 'POST':
            headers['Content-Type'] = 'application/json'
        last = None
        for tls12 in (True, False):
            try:
                req = urllib.request.Request(
                    url, headers=headers,
                    data=b'{}' if method == 'POST' else None, method=method)
                with urllib.request.urlopen(req, timeout=timeout,
                                            context=self._ctx(tls12)) as r:
                    try:
                        body = r.read()
                    except Exception as e:
                        body = getattr(e, 'partial', b'') or b''
                        if not body:
                            raise
                if body[:2] == b'\x1f\x8b':
                    body = _gz.decompress(body)
                return json.loads(body.decode('utf-8', 'ignore'))
            except Exception as e:
                last = e
        raise last or Exception('raw fail')

    def _req(self, path, method='GET', timeout=8, max_hosts=5):
        last = None
        hosts = [self.host] + [h for h in self.hosts if h != self.host]
        for host in hosts[:max_hosts]:
            url = host + path
            try:
                data = self._raw(url, method, timeout)
                if data:
                    if host.startswith('https://'):
                        self.host = host
                    return data
            except Exception as e:
                last = e
            try:  # 壳fetch兜底
                if method == 'POST':
                    resp = self.post(url, data='{}', headers=dict(
                        self.headers, **{'Content-Type': 'application/json'}), timeout=timeout)
                else:
                    resp = self.fetch(url, headers=self.headers, timeout=timeout)
                data = resp.json()
                if data:
                    if host.startswith('https://'):
                        self.host = host
                    return data
            except Exception as e:
                last = e
        raise last or Exception('empty response')

    def _bg_refresh(self, params, offset=0, delay=0):
        key = (tuple(sorted(params.items())), offset)
        with self._lock:
            if key in self._refreshing:
                return
            hit = self._cache.get(key)
            if hit and time.time() - hit[0] < 600:
                return
            self._refreshing.add(key)
        def run():
            if delay:
                time.sleep(delay)
            try:
                self._page(params, offset)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._refreshing.discard(key)
        threading.Thread(target=run, daemon=True).start()

    def _page(self, params, offset=0):
        key = (tuple(sorted(params.items())), offset)
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        from urllib.parse import quote
        q = '&'.join('%s=%s' % (k, quote(str(v))) for k, v in params.items())
        data = self._req('/api/catalog?locale=zh-Hans&%s&offset=%d&limit=10' % (q, offset)).get('data') or {}
        if data.get('genres'):
            self._genres = data['genres']
        self._cache[key] = (time.time(), data)
        return data

    def _pic(self, w):
        pic = w.get('posterUrl') or w.get('heroUrl') or ''
        if pic.startswith('/'):
            pic = 'https://api.watchcliff.com' + pic
        if pic:
            try:  # 海报走本机代理同路(unverified TLS), 壳直连SSL破图
                from urllib.parse import quote
                return self.getProxyUrl() + '&url=' + quote(pic, safe='')
            except Exception:
                pass
        return pic

    def _vod(self, w):
        pic = self._pic(w)
        ch = (w.get('channel') or {}).get('name') or ''
        remarks = '%s集' % w.get('episodeCount') if w.get('episodeCount') else ''
        if ch:
            remarks = (remarks + ' ' + ch).strip()
        return {'vod_id': w.get('slug'), 'vod_name': (w.get('title') or '').strip(),
                'vod_pic': pic, 'vod_remarks': remarks, 'vod_year': w.get('year')}

    def homeContent(self, filter):
        classes = [{'type_id': 'all', 'type_name': '全部'},
                   {'type_id': 'recent', 'type_name': '最新更新'}]
        classes += [{'type_id': 'genre:' + g, 'type_name': g} for g in self._genres]
        return {'class': classes, 'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        works = self._seed_cat.get('updated') or self._seed
        return {'list': [self._vod(w) for w in works]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, int(pg or 1))
        if tid == 'recent':
            params, seed_key = {'sort': 'updated'}, 'updated'
        elif str(tid).startswith('genre:'):
            params, seed_key = {'genre': str(tid)[6:]}, str(tid)[6:]
        else:
            params, seed_key = {'sort': 'popular'}, 'popular'
        key = (tuple(sorted(params.items())), (pg - 1) * 10)
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < 600:
            works = hit[1].get('works') or []
            total = hit[1].get('total') or len(works)
        elif pg == 1:
            # 分类种子秒出, 后台延迟刷新供下次进入, 不堵首屏和海报
            self._bg_refresh(params, 0, delay=3)
            works = self._seed_cat.get(seed_key) or self._seed
            total = self._seed_total.get(seed_key) or len(works)
        else:
            try:
                data = self._page(params, (pg - 1) * 10)
                works = data.get('works') or []
                total = data.get('total') or len(works)
            except Exception:
                works, total = [], self._seed_total.get(seed_key) or 0
        return {'list': [self._vod(w) for w in works], 'page': pg,
                'pagecount': max(1, (total + 9) // 10), 'total': total}

    def searchContent(self, key, quick, pg='1'):
        pg = max(1, int(pg or 1))
        try:
            data = self._page({'q': key}, (pg - 1) * 10)
            works = data.get('works') or []
            total = data.get('total') or len(works)
        except Exception:
            k = str(key).lower()
            works = [w for w in self._seed if k in (w.get('title') or '').lower()]
            total = len(works)
        return {'list': [self._vod(w) for w in works], 'page': pg,
                'pagecount': max(1, (total + 9) // 10), 'total': total}

    def _seed_detail_map(self):
        if self._seed_detail is None:
            try:
                import base64 as _b64
                import zlib as _zl
                self._seed_detail = json.loads(_zl.decompress(
                    _b64.b85decode(self._seed_detail_blob)).decode('utf-8'))
            except Exception:
                self._seed_detail = {}
        return self._seed_detail

    def _detail_fetch(self, slug):
        from urllib.parse import quote
        path = '/api/works/%s?locale=zh-Hans' % quote(slug)
        last = None
        for timeout in (12, 15):
            results = {}
            def run(host):
                try:
                    data = self._raw(host + path, 'GET', timeout)
                    if (data.get('data') or {}).get('work'):
                        results[host] = data
                        return
                except Exception as e:
                    results.setdefault('err', e)
                try:
                    resp = self.fetch(host + path, headers=self.headers, timeout=timeout)
                    data = resp.json()
                    if (data.get('data') or {}).get('work'):
                        results[host] = data
                except Exception as e:
                    results.setdefault('err', e)
            threads = [threading.Thread(target=run, args=(h,), daemon=True)
                       for h in self.hosts]
            for t in threads:
                t.start()
            deadline = time.time() + timeout + 2
            while time.time() < deadline:
                for h in self.hosts:
                    if h in results:
                        if h.startswith('https://'):
                            self.host = h
                        return results[h]
                if not any(t.is_alive() for t in threads):
                    break
                time.sleep(0.1)
            last = results.get('err') or Exception('detail timeout')
        raise last

    def detailContent(self, ids):
        slug = ids[0] if isinstance(ids, (list, tuple)) else ids
        slug = str(slug or '').strip()
        try:
            data = self._detail_fetch(slug).get('data') or {}
            if not data.get('work'):
                raise Exception('no work')
        except Exception as e:
            sd = self._seed_detail_map().get(slug)
            if sd and sd[3]:
                eps = []
                for ep_id, name, state, coins in sd[3]:
                    name = re.sub(r'[$#]', ' ', name or '')
                    if state == 'FREE':
                        eps.append('%s$%s' % (name, ep_id))
                    else:
                        label = '%s（%s金币）' % (name, coins) if coins else name + '（需解锁）'
                        eps.append('%s$locked:%s' % (label, ep_id))
                w = {'slug': slug, 'title': sd[0] or slug, 'posterUrl': sd[1] or ''}
                return {'list': [{
                    'vod_id': slug, 'vod_name': w['title'],
                    'vod_pic': self._pic(w),
                    'vod_remarks': '%s集' % sd[2] if sd[2] else '',
                    'vod_content': '详情接口连不上（%s），种子兜底出集' % type(e).__name__,
                    'vod_play_from': 'CLIFF', 'vod_play_url': '#'.join(eps),
                }]}
            seed = next((w for w in self._seed if w.get('slug') == slug), {})
            vod = self._vod(seed) if seed else {'vod_id': slug, 'vod_name': slug,
                                                'vod_pic': '', 'vod_remarks': ''}
            vod.update({'vod_content': '详情接口连不上（%s），开 VPN 再试' % type(e).__name__,
                        'vod_play_from': 'CLIFF', 'vod_play_url': '连不上$locked:x'})
            return {'list': [vod]}
        w = data.get('work') or {}
        eps = []
        for ep in (data.get('episodes') or []) + (data.get('specials') or []):
            name = (ep.get('title') or ('第%s集' % ep.get('number'))).strip()
            name = re.sub(r'[$#]', ' ', name)
            acc = ep.get('access') or {}
            if acc.get('state') == 'FREE':
                eps.append('%s$%s' % (name, ep.get('id')))
            else:
                coins = acc.get('priceCoins')
                label = '%s（%s金币）' % (name, coins) if coins else name + '（需解锁）'
                eps.append('%s$locked:%s' % (label, ep.get('id')))
        pic = self._pic(w)
        return {'list': [{
            'vod_id': w.get('slug'), 'vod_name': (w.get('title') or '').strip(),
            'vod_pic': pic, 'vod_year': w.get('year'),
            'vod_remarks': '%s集' % w.get('episodeCount') if w.get('episodeCount') else '',
            'type_name': '/'.join(w.get('genres') or []),
            'vod_actor': (data.get('creator') or {}).get('name') or '',
            'vod_content': w.get('synopsis') or '',
            'vod_play_from': 'CLIFF', 'vod_play_url': '#'.join(eps),
        }]}

    @staticmethod
    def _find_url(obj):
        if isinstance(obj, str):
            return obj if '.m3u8' in obj or '.mp4' in obj else ''
        if isinstance(obj, dict):
            for k in ('url', 'playbackUrl', 'hlsUrl', 'source'):
                u = Spider._find_url(obj.get(k))
                if u:
                    return u
            for v in obj.values():
                u = Spider._find_url(v)
                if u:
                    return u
        if isinstance(obj, list):
            for v in obj:
                u = Spider._find_url(v)
                if u:
                    return u
        return ''

    def _fetch_bytes(self, url, timeout=8):
        import gzip as _gz
        import urllib.request
        last, partial = None, b''
        for tls12 in ((True, True) if timeout <= 8 else (True, False)):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=timeout,
                                            context=self._ctx(tls12)) as r:
                    body = r.read()
                if body[:2] == b'\x1f\x8b':
                    body = _gz.decompress(body)
                if body:
                    return body
                last = Exception('empty body')
            except Exception as e:
                last = e
                part = getattr(e, 'partial', b'') or b''
                if len(part) > len(partial):
                    partial = part
        if len(partial) > 1024:
            return partial
        raise last or Exception('fetch fail')

    @staticmethod
    def _allowed(url):
        from urllib.parse import urlparse
        host = (urlparse(str(url)).hostname or '').lower()
        return host.endswith('watchcliff.com') or host.endswith('mux.com')

    def _proxy(self, url, kind):
        from urllib.parse import quote
        u = self.getProxyUrl() + '&kind=' + kind + '&url=' + quote(url, safe='')
        if kind in ('master', 'plist'):
            u += '&name=play.m3u8'
        return u

    @staticmethod
    def _playlist_urls(text, base):
        from urllib.parse import urljoin
        urls = []
        for line in text.splitlines():
            line = line.strip()
            for m in re.finditer(r'URI="([^"]+)"', line):
                urls.append(urljoin(base, m.group(1)))
            if line and not line.startswith('#'):
                urls.append(urljoin(base, line))
        return urls

    def _rewrite_playlist(self, text, base):
        from urllib.parse import urljoin
        self._seg_order[base] = self._playlist_urls(text, base)
        out = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if 'URI="' in line:
                line = re.sub(r'URI="([^"]+)"',
                              lambda m: 'URI="%s"' % self._proxy(urljoin(base, m.group(1)), 'seg'),
                              line)
            elif not line.startswith('#'):
                line = self._proxy(urljoin(base, line), 'seg')
            out.append(line)
        return ('\n'.join(out) + '\n').encode()

    def _get_playlist(self, url):
        hit = self._plist_cache.get(url)
        if hit and time.time() - hit[0] < 1800:
            return hit[1]
        text = self._fetch_bytes(url, timeout=10).decode('utf-8', 'ignore')
        if '#EXTM3U' not in text:
            raise Exception('not playlist')
        body = self._rewrite_playlist(text, url)
        self._plist_cache[url] = (time.time(), body)
        return body

    def _seg_fetch(self, url):
        hit = self._seg_cache.get(url)
        if hit:
            return hit[1]
        with self._lock:
            lock = self._seg_locks.setdefault(url, threading.Lock())
        with lock:  # 预取与播放器请求同一分片只拉一趟
            hit = self._seg_cache.get(url)
            if hit:
                return hit[1]
            return self._seg_fetch_locked(url)

    def _seg_fetch_locked(self, url):
        body = self._fetch_bytes(url, timeout=8)
        with self._lock:
            if len(self._seg_cache) > 160:
                for k in sorted(self._seg_cache, key=lambda k: self._seg_cache[k][0])[:80]:
                    self._seg_cache.pop(k, None)
            self._seg_cache[url] = (time.time(), body)
        return body

    def _prefetch_urls(self, urls):
        todo = []
        with self._lock:
            for u in urls:
                if u not in self._seg_cache and u not in self._prefetching:
                    self._prefetching.add(u)
                    todo.append(u)
        def run(u):
            try:
                self._seg_fetch(u)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._prefetching.discard(u)
        for u in todo:
            threading.Thread(target=run, args=(u,), daemon=True).start()

    def _trigger_next(self, url):
        for order in list(self._seg_order.values()):
            if url in order:
                i = order.index(url)
                self._prefetch_urls(order[i + 1:i + 4])
                return

    def _build_proxy_master(self, master_url):
        # 选低码率档(<=900k最高, 如480p761k), 三家CDN竞速取最快, 清单/分片全走localProxy
        from urllib.parse import urljoin, urlparse, parse_qs
        hit = self._plist_cache.get('master:' + master_url)
        if hit and time.time() - hit[0] < 240:
            return self._proxy(master_url, 'master')
        text = self._fetch_bytes(master_url, timeout=8).decode('utf-8', 'ignore')
        audios, variants, pending = {}, [], None
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('#EXT-X-MEDIA:') and 'TYPE=AUDIO' in line:
                g = re.search(r'GROUP-ID="([^"]+)"', line)
                u = re.search(r'URI="([^"]+)"', line)
                if g and u:
                    audios[g.group(1)] = (line, urljoin(master_url, u.group(1)))
            elif line.startswith('#EXT-X-STREAM-INF'):
                pending = line
            elif line and not line.startswith('#') and pending:
                bw = re.search(r'BANDWIDTH=(\d+)', pending)
                variants.append({'bw': int(bw.group(1)) if bw else 0,
                                 'line': pending, 'url': urljoin(master_url, line)})
                pending = None
        if not variants:
            raise Exception('no variant')
        under = [v for v in variants if 0 < v['bw'] <= 900000]
        target = max(v['bw'] for v in under) if under else min(v['bw'] for v in variants)
        cands, seen = [], set()
        for v in variants:
            if v['bw'] != target:
                continue
            host = urlparse(v['url']).hostname or ''
            fam = next((f for f in ('edgemv', 'fastly', 'cfcdn') if f in host), host)
            cdn = (parse_qs(urlparse(v['url']).query).get('cdn') or [''])[0]
            want = {'edgemv': 'edgemv', 'fastly': 'fastly', 'cfcdn': 'cloudflare'}.get(fam)
            if fam in seen and cdn != want:
                continue
            cands = [c for c in cands if c[0] != fam] + [(fam, v)]
            seen.add(fam)
        results = {}
        def race(fam, v):
            t0 = time.time()
            try:
                rtext = self._fetch_bytes(v['url'], timeout=8).decode('utf-8', 'ignore')
                results[fam] = (time.time() - t0, v, rtext)  # 清单先通先用, 分片后台预取
            except Exception:
                pass
        threads = [threading.Thread(target=race, args=(f, v), daemon=True) for f, v in cands[:3]]
        for t in threads:
            t.start()
        deadline = time.time() + 15
        while not results and time.time() < deadline:
            time.sleep(0.1)  # 首家CDN先通先用, 不等最慢那家
        if not results:
            raise Exception('all cdn fail')
        _, win, rtext = min(results.values(), key=lambda x: x[0])
        self._plist_cache[win['url']] = (time.time(), self._rewrite_playlist(rtext, win['url']))
        self._prefetch_urls(self._seg_order.get(win['url'], [])[:7])
        audio_line = ''
        g = re.search(r'AUDIO="([^"]+)"', win['line'])
        if g and g.group(1) in audios:
            aline, aurl = audios[g.group(1)]
            def _audio_pre():
                try:
                    self._get_playlist(aurl)
                    self._prefetch_urls(self._seg_order.get(aurl, [])[:7])
                except Exception:
                    pass
            threading.Thread(target=_audio_pre, daemon=True).start()
            audio_line = re.sub(r'URI="[^"]+"', 'URI="%s"' % self._proxy(aurl, 'plist'), aline)
        master = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-INDEPENDENT-SEGMENTS\n'
        if audio_line:
            master += audio_line + '\n'
        master += win['line'] + '\n' + self._proxy(win['url'], 'plist') + '\n'
        self._plist_cache['master:' + master_url] = (time.time(), master.encode())
        return self._proxy(master_url, 'master')

    def _prepare_play(self, vid):
        with self._lock:
            lock = self._play_locks.setdefault(str(vid), threading.Lock())
        with lock:  # 详情预取与点播共用一趟, 不重复抢带宽
            return self._prepare_play_locked(vid)

    def _prepare_play_locked(self, vid):
        hit = self._play_ready.get(str(vid))
        if hit and time.time() - hit[0] < 240:
            return hit[1]
        data = self._req('/api/episodes/%s/playback?locale=zh-Hans' % vid,
                         method='POST', timeout=12, max_hosts=3)
        url = self._find_url(data)
        if not url:
            return ''
        if '.m3u8' in url:
            try:
                proxy_url = self._build_proxy_master(url)
                self._play_ready[str(vid)] = (time.time(), proxy_url)
                return proxy_url
            except Exception:
                return url  # 代理构建失败回原主清单, 不缓存
        return url

    def playerContent(self, flag, vid, vip_flags):
        if str(vid).startswith('locked:'):
            return {'jx': 0, 'parse': 0, 'url': ''}
        try:
            url = self._prepare_play(vid)
        except Exception:
            url = ''
        return {'jx': 0, 'parse': 0, 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'],
                           'Origin': self.host, 'Referer': self.host + '/'}}

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4)(\?|$)', str(url), re.I)) or 'kind=master' in str(url) or 'play.m3u8' in str(url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        import urllib.request
        from urllib.parse import unquote
        url = unquote((param or {}).get('url') or '')
        kind = (param or {}).get('kind') or ''
        if kind in ('master', 'plist', 'seg'):
            if not self._allowed(url):
                return None
            try:
                if kind == 'master':
                    hit = self._plist_cache.get('master:' + url)
                    if not hit or time.time() - hit[0] >= 240:
                        self._build_proxy_master(url)
                        hit = self._plist_cache.get('master:' + url)
                    return [200, 'application/vnd.apple.mpegurl', hit[1]]
                if kind == 'plist':
                    return [200, 'application/vnd.apple.mpegurl', self._get_playlist(url)]
                body = self._seg_fetch(url)
                self._trigger_next(url)
                mime = 'video/MP2T' if '.ts' in url else 'audio/aac' if '.aac' in url else 'video/mp4'
                return [200, mime, body]
            except Exception:
                return None
        if 'watchcliff.com' not in url:
            return None
        hit = self._pic_cache.get(url)
        if hit and time.time() - hit[0] < 3600:
            return [200, 'image/jpeg', hit[1]]
        for u in (url, url.replace('api.watchcliff.com', 'watchcliff.com')):
            try:
                req = urllib.request.Request(u, headers=self.headers)
                with urllib.request.urlopen(req, timeout=8,
                                            context=self._ctx(True)) as r:
                    try:
                        body = r.read()
                    except Exception as e:  # IncompleteRead 用已读部分
                        body = getattr(e, 'partial', b'') or b''
                    if body:
                        if len(self._pic_cache) > 200:
                            self._pic_cache.clear()
                        self._pic_cache[url] = (time.time(), body)
                        return [200, 'image/jpeg', body]
            except Exception:
                continue
        return None
