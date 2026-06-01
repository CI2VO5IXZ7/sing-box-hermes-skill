---
name: singbox-config-gen
description: >-
  生成 sing-box 配置文件并发布到自建 CloudPaste，返回可直接用作远程配置 URL 的 raw 在线链接。
  供 Hermes Agent 调用（也可独立运行）。当需要"按内核版本/平台与直连·代理清单·节点订阅生成 sing-box
  配置并上传 CloudPaste 拿在线链接"时使用。输入可以是调用方已备好的结构化 spec，也可在缺信息时由本技能
  通过提问补齐。
---

# singbox-config-gen — 生成 sing-box 配置并发布到 CloudPaste

本技能是一个**能力单元**：把"内核版本 + 平台 + 自定义直连/代理清单 + sing-box 原生节点订阅 +
CloudPaste 发布参数"转成一份**版本正确**的 sing-box 配置，并发布到用户自建 CloudPaste，返回 raw 在线链接。

## 调用契约（被 Hermes Agent 调用时）

- **首选：调用方传入结构化 spec**（见 `scripts/build_config.py` 头部）。spec 齐全时**跳过提问**，直接
  执行第 3~5 步。CloudPaste 凭证由调用方以参数/环境变量传入，**不要**写入 spec 或配置。
- **兜底：信息不全时本技能自行提问**补齐（见下方"提问清单"）。Hermes Agent 若已与用户澄清过，
  把结论直接给本技能即可，避免重复打扰用户。
- **输出**：在线 raw 链接 + 本地 `config.json` 路径 + 关键决策摘要；以纯文本/结构化形式回给调用方。

工作目录约定：在 `/root/Ruleset/singbox/` 下为每次生成建一个子目录（如 `out/<slug>/`）放 spec 与产物。

---

## 流程（按顺序）

1. **信息齐备性检查** — spec 是否含：版本、平台、自定义清单、订阅、CloudPaste 参数。缺则提问补齐。
2. **预检** — 跑 `scripts/preflight.sh`（工具、规则集可达性、CloudPaste 凭证/权限、订阅格式）。
   有 FAIL 先修复再继续。
3. **生成 spec** — 落成 `spec.json`（结构见脚本头部注释）。
4. **生成配置** — `scripts/build_config.py` 产出版本正确的 `config.json`；有 `sing-box` 则
   `sing-box check -c config.json` 校验。
5. **上传发布** — `scripts/upload_cloudpaste.sh` 上传 CloudPaste，取 raw 链接。
6. **交付** — 在线链接 + 本地路径 + 决策摘要 + 后续自助调整指引；如实说明任何降级/假设。

### 核心原则

- **版本以用户明确告知为准**（不靠探测覆盖）；用户不确定时才默认 **1.12** 并明确说明。
- **不发明事实**：API 字段、规则集来源以 `references/` 为准；不确定先读参考文件，必要时用 WebFetch
  核对官方文档，**不凭记忆编 schema**。
- **不臆造规则集名**：geosite/geoip 名称会随上游漂移，以 preflight 的可达性校验结果为准；404 就换名/换镜像。

### Do NOT
- 不把 CloudPaste 凭证写进 spec / 配置 / paste 内容；交付不回显密钥。
- 不给新内核（1.12）塞 geosite/geoip，也不给旧内核塞新版 DNS 字段。
- 不在桌面用 `package_name`、安卓用 `process_name`（见提问清单 B）。
- 订阅不是 sing-box 原生 JSON（clash/v2ray/base64）就**停下**告知用户转换，不强行猜测解析。
- 不给会被反复拉取的远程配置设小 `max_views` 或加密码（除非用户坚持）。

### 错误→快修（详见 [references/troubleshooting.md](references/troubleshooting.md)）

| 现象 | 快修 |
|---|---|
| 规则集 `.srs` 下载失败 | spec `ruleset.mirror=true`（jsDelivr + `download_detour:direct`）|
| `sing-box check` 报未知/弃用字段 | 版本不匹配，按用户版本重新生成 |
| CloudPaste 401 / 403 | 401=认证前缀错(Bearer/ApiKey)；403=密钥缺 TEXT_SHARE |
| raw 链接返回密码页/拉不到 | paste 需 `is_public:true`；保密改用难猜 slug 而非密码 |
| 改了配置客户端没更新 | 用 `PUT /api/pastes/:slug` 原地更新保持链接不变 |
| 自定义进程规则不生效 | 桌面 `process_name`、安卓 `package_name`，勿混用 |

### 知识自增长
Hermes 在真实使用中遇到新失败模式或验证有效的配方，**应主动按既定格式追加到**
[references/troubleshooting.md](references/troubleshooting.md)（亲历/已验证、注明版本与平台、可复现），
并在交付说明里注明已沉淀经验。

---

## 提问清单（spec 不全时才问；调用方已给的别再问）

建议用结构化提问（AskUserQuestion），一次问全。

**A. 环境**
- 内核版本：`sing-box version` 输出或大版本号（1.10 / 1.11 / 1.12+）。**最关键**——决定 schema，见
  [references/singbox-versions.md](references/singbox-versions.md)。不确定让用户跑 `sing-box version`；
  仍无法确定默认按 **1.12** 生成并明确告知。
- 目标平台：手机（默认 TUN 全局）/ 电脑（默认 mixed 系统代理）/ 两者都要。

**B. 流量规则（核心三项）**
1. 强制直连清单：域名 和/或 进程。**进程按平台区分**——桌面用进程名（`git`、`Thunder.exe`，→ spec
   `direct_process`），安卓用应用包名（`org.telegram.messenger`，→ spec `direct_package`）。iOS 一般不支持按进程分流。
2. 强制代理清单：同上（`proxy_domains` / `proxy_process` / `proxy_package`）。
3. 节点订阅链接：默认订阅返回 **sing-box 原生格式**（outbounds 数组或完整配置 JSON），拉取后抽取
   节点出站。若发现是 clash/v2ray/base64 分享链，**停下告知用户**需先转换（本技能不内置通用订阅转换）。

**C. 服务分流偏好（默认顺序已定，确认每项走向即可）**
- FCM / AI / Telegram 各走"代理选择器"还是直连？默认全代理。
- 是否启用：局域网直连、中国大陆直连、广告拦截。默认全开。

**D. CloudPaste 发布参数**
- 后端 API 基地址（如 `https://paste.example.com`，链接形如 `<base>/api/raw/<slug>`）。
- 凭证：具 TEXT_SHARE 权限（位含 1）的 API Key，或管理员 Token。
- 可选：自定义 slug、访问密码、过期时间。**提醒**：远程配置 URL 通常无法带 Authorization，故 paste 应
  `is_public:true`、用 raw 链接；设密码则 raw 链接需带 `?password=`，介意泄露就别设密码、改用难猜随机 slug。

---

## 约定的路由顺序（first-match，顺序即优先级）

```
用户自定义(直连+代理) > FCM > AI > Telegram > Direct(中国大陆 + 局域网/私有IP) > 广告拦截(reject) > Final(其余走代理)
```

注意（生成前确认一次）：
- 用户原述把 `proxy` 列在 `reject` 前。默认把"其余走代理"落在 `route.final` 兜底、reject 置于 final 之前，
  以保证广告拦截有效；若用户坚持原序则照办并说明国外广告可能不被拦截。
- 自定义清单永远最前；FCM/AI/Telegram 各指向自己的 selector，便于单独换节点。

规则集来源、各服务对应 geosite/geoip 名称、镜像与 `download_detour` 见
[references/routing-policy.md](references/routing-policy.md)。

---

## 第 2 步：预检

生成前先验证环境与外部依赖（有 FAIL 先修复）：

```bash
.claude/skills/singbox-config-gen/scripts/preflight.sh \
  --base "https://paste.example.com" \
  --key  "API_KEY_OR_TOKEN" \
  --sub-url "https://.../sub"   # 可选；--mirror 用 jsDelivr 镜像校验规则集
```

检查项：`python3/jq/curl` 是否在、`sing-box` 是否可真机校验、各规则集 `.srs` 可达性、CloudPaste
`/api/version` 连通与 `/api/test/api-key` 文本权限、订阅是否为 sing-box JSON。

---

## 第 4 步：生成配置

```bash
python3 .claude/skills/singbox-config-gen/scripts/build_config.py spec.json -o config.json
```

脚本覆盖 sing-box **1.11 / 1.12** 现代写法（动作式规则、新版 DNS、TUN `address`/`route_address`）。
**1.10 及更早**为遗留 schema，脚本会拒绝，此时参照
[references/singbox-versions.md](references/singbox-versions.md) 与
[templates/config.skeleton.jsonc](templates/config.skeleton.jsonc) 手工调整。

校验：有 sing-box 则 `sing-box check -c config.json && sing-box format -c config.json -w`；
无则至少 `python3 -m json.tool config.json` 确认合法 JSON 并人工对照参考文档复核。

---

## 第 5 步：上传到 CloudPaste

```bash
.claude/skills/singbox-config-gen/scripts/upload_cloudpaste.sh \
  --base   "https://paste.example.com" \
  --key    "API_KEY_OR_TOKEN" \
  --file   config.json \
  --slug   "singbox-mobile-20260601" \   # 可选
  --expires "2026-12-31T23:59:59Z"        # 可选
```

脚本自动判断凭证类型（管理员 Token→`Bearer`，普通密钥→`ApiKey`），创建文本分享并打印 raw 链接
`<base>/api/raw/<slug>`。API 细节见 [references/cloudpaste-api.md](references/cloudpaste-api.md)。

> 凭证只走命令行/环境变量，**不要**写进配置或 paste 内容；交付不回显密钥。

---

## 第 6 步：交付

回给调用方/用户：
1. **在线 raw 链接**（可直接作为 sing-box 远程配置 URL / 订阅地址）。
2. 本地 `config.json` 路径。
3. 关键决策回顾：内核版本、平台/入站模式、分流顺序、各服务走向。
4. 后续自助调整：换节点（换订阅重跑）、加/改自定义清单、调整广告/AI 规则集等。
5. 如实说明任何降级/假设（版本未确认按 1.12、订阅需转换、reject 顺序调整等）。

---

## 参考资料

- [references/singbox-versions.md](references/singbox-versions.md) — 版本 schema 差异与适配
- [references/routing-policy.md](references/routing-policy.md) — 路由顺序与规则集来源
- [references/cloudpaste-api.md](references/cloudpaste-api.md) — CloudPaste API 速查
- [templates/config.skeleton.jsonc](templates/config.skeleton.jsonc) — 带注释骨架（手工微调参考）
