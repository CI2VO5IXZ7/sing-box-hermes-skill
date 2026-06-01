# 路由策略与规则集来源

## 规则评估顺序（已与用户确认）

sing-box `route.rules` 自上而下，**首个命中即生效**。约定顺序：

```
1. 用户自定义直连  (domain/process → direct)
2. 用户自定义代理  (domain/process → proxy 选择器)
3. FCM             (→ fcm 选择器，默认 proxy)
4. AI              (→ ai 选择器，默认 proxy)
5. Telegram        (→ telegram 选择器，默认 proxy)
6. Direct          (geosite-cn + geoip-cn + 私有/局域网 → direct)
7. 广告拦截 reject  (ad rule-set → action: reject)
8. route.final     (其余 → proxy 选择器)
```

> 用户原话把"代理"列在"reject"之前。默认实现把"其余走代理"放在 `route.final` 兜底，把 reject 放在
> final 之前以保证广告拦截有效。生成前确认一次；若用户坚持 reject 在 proxy 之后则照办并说明国外广告可能不被拦截。

## 出站结构

- `proxy`：`type: selector`，候选包含 `auto`（urltest）与所有订阅节点 tag，便于手动切换。
- `auto`：`type: urltest`，对订阅节点自动测速选优。
- `fcm` / `ai` / `telegram`：各自 `type: selector`，候选 `["proxy","auto","direct", ...节点]`，
  默认选 `proxy`，让用户能为单类服务单独指定节点。
- `direct`：`type: direct`。
- 拦截用规则动作 `action: reject`，**不再**声明 block 出站（1.11+）。

## 规则集来源（sing-box 二进制 .srs）

默认采用 **MetaCubeX/meta-rules-dat**（sing 分支），社区最常用、更新及时：

```
geosite: https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo/geosite/<name>.srs
geoip:   https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo/geoip/<name>.srs
```

常用 `<name>`：

| 用途 | 类型 | name | 备注 |
|---|---|---|---|
| 中国大陆域名 | geosite | `cn` | 配合 geoip cn |
| 中国大陆 IP | geoip | `cn` | |
| 私有/局域网 IP | geoip | `private` | 局域网直连 |
| Telegram 域名 | geosite | `telegram` | |
| Telegram IP | geoip | `telegram` | |
| AI 服务 | geosite | `category-ai-!cn` | OpenAI/Claude/Gemini 等聚合（不含国内） |
| 广告拦截 | geosite | `category-ads-all` | |
| Google（FCM 依赖） | geosite | `google` | FCM 走 Google 基础设施 |

### FCM 特别说明
没有干净的独立 "fcm" 规则集。FCM 推送依赖 Google 基础设施，建议二选一或叠加：
- 用 geosite `google` 兜住；或
- 内联自定义域名规则（更精准）：
  `fcm.googleapis.com`、`mtalk.google.com`、`mtalk4.google.com`、`alt*-mtalk.google.com`、
  `android.googleapis.com`、`*.gcm.google.com`、`firebaseinstallations.googleapis.com`。
build_config.py 默认为 FCM 内联上述域名（可在 spec 里覆盖）。

## 镜像与 download_detour

- GitHub raw 在中国大陆常需代理。规则集 `download_detour` 默认设为 `proxy`，让规则集通过代理下载。
- 若用户首连即无代理而拉不到规则集，可改用 jsDelivr 镜像：
  `https://cdn.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@sing/geo/geosite/<name>.srs`
  并把 `download_detour` 设为 `direct`。
- 每个 rule_set 形如：
  ```json
  {"type":"remote","tag":"geosite-cn","format":"binary","url":"<srs-url>","download_detour":"proxy"}
  ```

## clash_mode（可选增强）
启用 `experimental.clash_api` 后，可在 DNS/route 规则加：
`{"clash_mode":"Direct","outbound":"direct"}`、`{"clash_mode":"Global","outbound":"proxy"}`
放在规则链最前，便于用面板一键全局直连/全局代理。默认开启。
