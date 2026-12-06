// 蓝光 · CatPawOpen(猫源) JS 版试点
// 逻辑移植自 蓝光.py v4.0/v3.2: 列表/分类/详情/搜索走 MacCMS JSON 接口;
// 播放走 vv00 验证流程在源内取真 m3u8(parse=0), 失败回退演示站嗅探(parse=1)。
// 自包含单文件: 只用运行时自带的 fetch, 无第三方依赖。

const CONFIG = {
    api: 'https://lgapi.xyz/api.php/provide/vod/',
    parse: 'https://vv00.xyz/?url=',
    playerHost: 'https://lgvideo.xyz/',
    demo: 'https://yanshi.lgzyz.xyz',
    referer: 'https://lgzyz.xyz/',
};

const UA = 'Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 ' +
    '(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36';
const HEADER = { 'User-Agent': UA, 'Referer': CONFIG.referer };

const CANVAS_FP = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAARgAAAA8CAIAAAAypjJPAADFNklEQVR4nAAFQPq/AOfu52Fe818w5JtILhXK51AHIB4SYXsP7afhZHeW/wIr6o7QKoKhdZMPIzfNN5TFIggAbWsa8MDL1iVliqwsn6oH0TxEfjMFHu75WmDlYUPWxDvK12';
const CANVAS_NOISE = 'RMvhsO7Qt5UCH2vXuc6vVoEWejUSPQ0YzPxAJj7/kDHgBMcZa8i+dHt3KSwO93BWeBr1RSi3gC3N5cD6pVZ3isroJ9GLOxt98TSNncFnnLbCugh7EtxO3HQeEOhu9Sj3mvwXs+5GBhRzruMAAAAASUVORK5CYII=';
const GPU = 'ANGLE (ARM, Mali-G78, OpenGL ES 3.2)';
const SCREEN = '1080x2400x24';

// ---------- 基础请求 ----------
async function getJson(params) {
    const qs = new URLSearchParams(params).toString();
    const resp = await fetch(CONFIG.api + '?' + qs, {
        headers: HEADER,
        signal: AbortSignal.timeout(20000),
    });
    return await resp.json();
}

function vodBrief(v) {
    return {
        vod_id: String(v.vod_id ?? ''),
        vod_name: v.vod_name ?? '',
        vod_pic: v.vod_pic ?? '',
        vod_remarks: v.vod_remarks || v.vod_time || '',
    };
}

// ---------- 站点接口 ----------
async function init(inReq, outResp) {
    return {};
}

async function home(inReq, outResp) {
    const result = { class: [], list: [], filters: {} };
    try {
        const data = await getJson({ ac: 'list', pg: 1 });
        const seen = new Set();
        for (const c of data.class || []) {
            const tid = String(c.type_id ?? '');
            if (tid && !seen.has(tid)) {
                seen.add(tid);
                result.class.push({ type_id: tid, type_name: c.type_name ?? '' });
            }
        }
    } catch (e) {}
    try {
        const data = await getJson({ ac: 'detail', pg: 1 });
        result.list = (data.list || []).map(vodBrief);
    } catch (e) {}
    return result;
}

async function category(inReq, outResp) {
    const body = inReq.body || {};
    const tid = String(body.id ?? '');
    const pg = parseInt(body.page ?? 1, 10) || 1;
    try {
        const data = await getJson({ ac: 'detail', t: tid, pg: pg });
        return {
            list: (data.list || []).map(vodBrief),
            page: parseInt(data.page ?? pg, 10),
            pagecount: parseInt(data.pagecount ?? 1, 10),
            limit: parseInt(data.limit ?? 20, 10),
            total: parseInt(data.total ?? 0, 10),
        };
    } catch (e) {
        return { list: [], page: pg, pagecount: 1, limit: 20, total: 0 };
    }
}

async function detail(inReq, outResp) {
    const body = inReq.body || {};
    let vid = body.id;
    if (Array.isArray(vid)) vid = vid[0];
    try {
        const data = await getJson({ ac: 'detail', ids: String(vid ?? '') });
        const lst = data.list || [];
        if (!lst.length) return { list: [] };
        const v = lst[0];
        const vod = {
            vod_id: String(v.vod_id ?? ''),
            vod_name: v.vod_name ?? '',
            vod_pic: v.vod_pic ?? '',
            vod_remarks: v.vod_remarks ?? '',
            vod_year: v.vod_year ?? '',
            vod_area: v.vod_area ?? '',
            vod_lang: v.vod_lang ?? '',
            vod_actor: v.vod_actor ?? '',
            vod_director: v.vod_director ?? '',
            type_name: v.type_name || v.vod_class || '',
            vod_content: String(v.vod_content || v.vod_blurb || '').replace(/<[^>]+>/g, ''),
            vod_play_from: '',
            vod_play_url: '',
        };
        // 原始播放列表: 第1集$https://lgvideo.xyz/player/xxxx#第2集$...
        const raw = String(v.vod_play_url || '').split('$$$')[0];
        const eps = [];
        for (const part of raw.split('#')) {
            const i = part.indexOf('$');
            if (i >= 0) eps.push([part.slice(0, i).trim(), part.slice(i + 1).trim()]);
            else if (part.trim()) eps.push([part.trim(), '']);
        }
        const vodId = String(v.vod_id ?? '');
        const line = [];
        eps.forEach(([name, purl], idx) => {
            if (!purl) return;
            const demoUrl = `${CONFIG.demo}/index.php/vod/play/id/${vodId}/sid/1/nid/${idx + 1}.html`;
            line.push(`${name}$${purl}@@@${demoUrl}`);
        });
        if (line.length) {
            vod.vod_play_from = '蓝光直链';
            vod.vod_play_url = line.join('#');
        }
        return { list: [vod] };
    } catch (e) {
        return { list: [] };
    }
}

async function search(inReq, outResp) {
    const body = inReq.body || {};
    const wd = String(body.wd ?? '');
    const pg = parseInt(body.page ?? 1, 10) || 1;
    try {
        const data = await getJson({ ac: 'detail', wd: wd, pg: pg });
        return {
            list: (data.list || []).map(vodBrief),
            page: parseInt(data.page ?? pg, 10),
            pagecount: parseInt(data.pagecount ?? 1, 10),
            total: parseInt(data.total ?? 0, 10),
        };
    } catch (e) {
        return { list: [], page: pg, pagecount: 1, total: 0 };
    }
}

// ---------- 播放: vv00 验证取真流 (移植 py _resolve_once) ----------
function deviceId() {
    const raw = `${CANVAS_FP}|ARM, Mali-G78, OpenGL ES 3.2|${SCREEN}|8|-480`;
    let h = 0;
    for (let i = 0; i < raw.length; i++) {
        h = ((h << 5) - h + raw.charCodeAt(i)) | 0;
    }
    return String(h);
}

// proof 算法每次会话随机, 必须从这次的 hishow JS 里现解析 (同 py _proof_fn)
function buildProof(js) {
    const m = js.match(/proof:\s*\(function\(\)\{([\s\S]*?)\}\)\(\)/);
    if (!m) return null;
    const code = m[1];
    const seedm = code.match(/var\s+(\w+)\s*=\s*(0x[0-9a-fA-F]+)/);
    if (!seedm) return null;
    const varName = seedm[1];
    const seed = parseInt(seedm[2], 16);
    let body = code.slice(seedm.index + seedm[0].length);
    let finalXor = 0;
    const retm = body.match(new RegExp('return\\s*\\(\\((' + varName + ')\\s*\\^\\s*(0x[0-9a-fA-F]+)\\)'));
    if (retm) finalXor = parseInt(retm[2], 16);
    const ridx = body.indexOf('return');
    if (ridx >= 0) body = body.slice(0, ridx);
    const esc = varName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const ops = [];
    for (const stmt of body.split(';')) {
        const mm = stmt.match(new RegExp(esc + '\\s*=\\s*([\\s\\S]*)$'));
        if (!mm) continue;
        const rhs = mm[1];
        if (rhs.includes('charCodeAt')) ops.push(['char', 0]);
        else if (rhs.includes('Math.imul')) {
            const im = rhs.match(/Math\.imul\([^,]+,\s*(0x[0-9a-fA-F]+)\)/);
            if (im) ops.push(['mul', parseInt(im[1], 16)]);
        } else if (rhs.includes('<<') && rhs.includes('>>>')) {
            const rm = rhs.match(/<<\s*(\d+)/);
            if (rm) ops.push(['rotl', parseInt(rm[1], 10)]);
        } else if (new RegExp(esc + '\\s*\\+\\s*0x').test(rhs)) {
            const am = rhs.match(/\+\s*(0x[0-9a-fA-F]+)/);
            if (am) ops.push(['add', parseInt(am[1], 16)]);
        } else if (new RegExp(esc + '\\s*-\\s*0x').test(rhs)) {
            const sm = rhs.match(/-\s*(0x[0-9a-fA-F]+)/);
            if (sm) ops.push(['sub', parseInt(sm[1], 16)]);
        } else if (rhs.includes('^')) {
            let v = 0;
            for (const c of rhs.match(/0x[0-9a-fA-F]+/g) || []) v ^= parseInt(c, 16);
            ops.push(['xor', v >>> 0]);
        }
    }
    return function (host) {
        let s = seed >>> 0;
        for (const ch of host) {
            for (const [op, val] of ops) {
                if (op === 'char') s = (s ^ (ch.charCodeAt(0) & 255)) >>> 0;
                else if (op === 'mul') s = Math.imul(s, val) >>> 0;
                else if (op === 'add') s = (s + val) >>> 0;
                else if (op === 'sub') s = (s - val) >>> 0;
                else if (op === 'xor') s = (s ^ val) >>> 0;
                else if (op === 'rotl' && val) s = (((s << val) | (s >>> (32 - val))) >>> 0);
            }
        }
        return ((s ^ finalXor) >>> 0).toString(16);
    };
}

class CookieJar {
    constructor() { this.map = new Map(); }
    absorb(resp) {
        let sc = [];
        try { sc = resp.headers.getSetCookie ? resp.headers.getSetCookie() : []; } catch (e) {}
        if (!sc || !sc.length) {
            const h = resp.headers.get('set-cookie');
            if (h) sc = [h];
        }
        for (const line of sc || []) {
            const kv = String(line).split(';')[0];
            const i = kv.indexOf('=');
            if (i > 0) this.map.set(kv.slice(0, i).trim(), kv.slice(i + 1).trim());
        }
    }
    header() {
        return [...this.map.entries()].map(([k, v]) => `${k}=${v}`).join('; ');
    }
}

async function resolveOnce(playerUrl) {
    const jar = new CookieJar();
    async function fetchRaw(url, opts = {}) {
        const headers = { 'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9', ...(opts.headers || {}) };
        const ck = jar.header();
        if (ck) headers['Cookie'] = ck;
        const resp = await fetch(url, {
            method: opts.method || 'GET',
            body: opts.body,
            headers: headers,
            redirect: 'follow',
            signal: AbortSignal.timeout(25000),
        });
        jar.absorb(resp);
        const text = await resp.text();
        return { status: resp.status, url: resp.url, text: text };
    }
    const host = 'yanshi.lgzyz.xyz';
    const origin = 'https://' + host;
    const pageUrl = 'https://vv00.xyz/?url=' + playerUrl;
    // 1. 播放页
    let r = await fetchRaw(pageUrl, { headers: { 'Accept': 'text/html,application/xhtml+xml' } });
    if (r.status !== 200) return null;
    const msess = r.text.match(/hishow\.php\?session=([a-f0-9]+)/);
    const mvideo = r.text.match(/videoUrl:\s*"([^"]+)"/);
    if (!msess || !mvideo) return null;
    const session = msess[1];
    const videoRel = mvideo[1].replace(/\\\//g, '/');
    // 2. 验证脚本
    r = await fetchRaw('https://vv00.xyz/godoo/hishow.php?session=' + session, {
        headers: { 'Accept': '*/*', 'Sec-Fetch-Dest': 'script', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Site': 'same-origin', 'Referer': pageUrl },
    });
    const js = r.text;
    if (r.status !== 200 || js.length < 1000) return null;
    const grab = (pat) => { const mm = js.match(pat); return mm ? mm[1] : ''; };
    const nonce = grab(/var NONCE = '([^']+)'/);
    const channel = grab(/var VERIFY_CHANNEL = '([^']+)'/);
    const devtok = grab(/var DEVICE_TOKEN\s*=\s*['"]([^'"]+)['"]/) || grab(/"deviceToken":"([a-f0-9]{64})"/);
    let randKeys = [], coreKeys = [];
    try { randKeys = JSON.parse(grab(/var RANDOM_INDICATORS = (\[[^\]]*\])/)); } catch (e) {}
    try { coreKeys = JSON.parse(grab(/var CORE_INDICATORS = (\[[^\]]*\])/)); } catch (e) {}
    const proofFn = buildProof(js);
    if (!nonce || !channel || !proofFn) return null;
    const allInd = {
        'webglRenderer': 'Google Inc. (ARM) / ' + GPU,
        'webglVendor': 'Google Inc. (ARM)',
        'platform': 'Linux armv8l', 'language': 'zh-CN',
        'touchSupport': 1, 'screenInfo': SCREEN,
        'fontList': 'Roboto', 'plugins': '', 'mimeTypes': 2,
        'timezone': -480, 'deviceMemory': 8, 'hardwareConcurrency': 8,
        'audioFingerprint': '48000:2', 'canvasNoise': CANVAS_NOISE,
    };
    const pick = (keys) => { const o = {}; for (const k of keys) o[k] = (k in allInd ? allInd[k] : ''); return o; };
    const payload = {
        'sessionId': session, 'isTop': true, 'isRealBrowser': true,
        'isTrusted': false, 'deviceId': deviceId(),
        'deviceToken': devtok, 'domain': host, 'channel': channel,
        'proof': proofFn(host), 'origin': origin, 'ancestors': origin,
        'coreIndicators': pick(coreKeys),
        'randomIndicators': pick(randKeys),
        'probe': {
            'webdriver': false, 'cdp': false, 'autoGlobals': '', 'brave': false,
            'uaBrands': 'Not/A)Brand/8,Chromium/126,Google Chrome/126',
            'uaPlatform': 'Android', 'featMissing': 0, 'canvasKat': 'ok',
            'fonts': 'Roboto,Noto Sans CJK SC', 'tzOff': -480,
            'tzName': 'Asia/Shanghai', 'h264': 'probably', 'cores': 8,
            'glHash': '9f3ac41d',
        },
    };
    // 3. 验证
    r = await fetchRaw('https://vv00.xyz/godoo/boom.php', {
        method: 'POST',
        body: JSON.stringify({ payload: payload, nonce: nonce }),
        headers: { 'Content-Type': 'application/json', 'Referer': pageUrl, 'Origin': 'https://vv00.xyz', 'Accept': '*/*', 'Sec-Fetch-Dest': 'empty', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Site': 'same-origin' },
    });
    let ok = false;
    try { ok = !!JSON.parse(r.text).success; } catch (e) {}
    if (!ok) return null;
    // 4. 取播放流
    const pb = new URL(videoRel, 'https://vv00.xyz/').toString();
    r = await fetchRaw(pb, { headers: { 'Accept': '*/*', 'Referer': pageUrl } });
    const body = r.text;
    let mm = body.match(/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/);
    if (mm) return mm[0].replace(/\\\//g, '/');
    if (r.url.includes('.m3u8')) return r.url;
    if (body.trimStart().startsWith('#EXTM3U')) return pb;
    mm = body.match(/["'](https?:\/\/[^"']+?\.m3u8[^"']*)["']/);
    if (mm) return mm[1].replace(/\\\//g, '/');
    return null;
}

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// 同 py _resolve_direct: 单趟验证, 失败换新会话重试, 最多 3 次
async function resolveDirect(playerUrl) {
    for (let attempt = 1; attempt <= 3; attempt++) {
        try {
            const r = await resolveOnce(playerUrl);
            if (r) return r;
        } catch (e) {}
        if (attempt < 3) await sleep(1500);
    }
    return null;
}

async function play(inReq, outResp) {
    const body = inReq.body || {};
    const flag = String(body.flag ?? '');
    const raw = String(body.id ?? '').trim();
    let fallbackDemo = '';
    let url = raw;
    if (raw.includes('@@@')) {
        const parts = raw.split('@@@');
        url = parts[0];
        fallbackDemo = parts[1] || '';
    }
    const low = url.toLowerCase();
    // 蓝光自家播放页: 地址虽带 .m3u8 后缀, 实测直取 403, 必须先走验证取真流
    // (py 版靠同名判断落入直链分支, 此处按域名优先, 与 py 实际生效路径一致)
    if (low.includes('lgvideo.') || flag.includes('蓝光直链')) {
        const direct = await resolveDirect(url);
        if (direct) {
            return { parse: 0, jx: 0, playUrl: '', url: direct, header: { 'User-Agent': UA, 'Referer': 'https://vv00.xyz/' } };
        }
        if (fallbackDemo) {
            const header = { ...HEADER, 'Referer': CONFIG.demo + '/' };
            return { parse: 1, jx: 1, playUrl: '', url: fallbackDemo, flag: flag, header: header };
        }
    }
    if (low.includes('.m3u8') || low.includes('.mp4') || low.includes('.mkv')) {
        return { parse: 0, jx: 0, playUrl: '', url: url, header: HEADER };
    }
    let playPage = '';
    const header = { ...HEADER };
    if (low.includes('yanshi.') || low.includes('/index.php/vod/play/')) {
        playPage = url;
        header['Referer'] = CONFIG.demo + '/';
    } else if (low.includes('vv00.')) {
        playPage = url;
    } else if (url.startsWith('http')) {
        playPage = CONFIG.parse + url;
    } else if (url) {
        playPage = CONFIG.parse + CONFIG.playerHost + 'player/' + url.replace(/^\/+/, '');
    }
    return { parse: 1, jx: 1, playUrl: '', url: playPage, flag: flag, header: header };
}

// ---------- CatPawOpen 源导出 (官方 spider 结构: meta + api) ----------
export default {
    meta: {
        key: 'languang',
        name: '蓝光',
        type: 3,
    },
    api: async (fastify) => {
        fastify.post('/init', init);
        fastify.post('/home', home);
        fastify.post('/category', category);
        fastify.post('/detail', detail);
        fastify.post('/play', play);
        fastify.post('/search', search);
    },
};
