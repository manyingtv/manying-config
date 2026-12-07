var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/index.config.js
var index_config_exports = {};
__export(index_config_exports, {
  default: () => index_config_default
});
module.exports = __toCommonJS(index_config_exports);
var index_config_default = {
  ali: {
    token: "",
    token280: ""
  },
  quark: {
    cookie: ""
  },
  uc: {
    cookie: "",
    token: "",
    ut: ""
  },
  y115: {
    cookie: ""
  },
  muou: {
    // 框架兜底 mo.666291.xyz 已死; 用还活着的 123.666291.xyz (用户可在配置中心「木偶域名」自改)
    url: "https://123.666291.xyz"
  },
  wogg: {
    url: ""
  },
  leijing: {
    url: ""
  },
  tgsou: {
    tgPic: false,
    count: 0,
    url: "",
    channelUsername: ""
  },
  tgchannel: {},
  livetovod: {
    // 直播站不预置地址; 节目单地址完全以配置页「通用设置 → 直播设置」里保存的值为准
    url: ""
  },
  sites: {
    list: []
  },
  pans: {
    list: []
  },
  alist: [],
  color: []
};
