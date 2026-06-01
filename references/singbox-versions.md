# sing-box 版本 schema 差异速查

> 来源：sing-box 官方 Migration / Deprecated / Changelog 文档。生成配置前先确认用户内核版本，
> 因为 DNS、TUN、规则动作、geosite/geoip 在版本间有破坏性变更。不确定时默认按 **1.12** 生成并告知。

## 速判表

| 主题 | ≤1.10（遗留） | 1.11 | 1.12+（当前默认） |
|---|---|---|---|
| DNS server | `{"tag","address","detour"}` | 同左 | **新格式** `{"tag","type","server","detour"}` |
| 规则动作 | `outbound` 字段 + `block`/`dns` 出站 | 引入 `action`（route/reject/hijack-dns…），`block`/`dns` 出站弃用 | 同 1.11；继续用 `action` |
| geosite / geoip | 可用但弃用 | 弃用 | **已移除**，必须用 rule-set(.srs) |
| TUN 地址 | `inet4_address`/`inet4_route_address` | `address`/`route_address`（推荐） | 仅 `address`/`route_address` |
| 编译要求 | — | — | 需 Go 1.23+ |

## 1. DNS

### ≤1.11（遗留 server 格式）
```json
"dns": {
  "servers": [
    {"tag": "local",  "address": "223.5.5.5",            "detour": "direct"},
    {"tag": "remote", "address": "https://1.1.1.1/dns-query", "detour": "proxy"}
  ],
  "rules": [{"rule_set": "geosite-cn", "server": "local"}],
  "final": "remote",
  "strategy": "prefer_ipv4"
}
```

### 1.12+（新 server 格式：`type` + `server`）
```json
"dns": {
  "servers": [
    {"tag": "local",  "type": "udp",   "server": "223.5.5.5"},
    {"tag": "remote", "type": "https", "server": "1.1.1.1", "detour": "proxy"}
  ],
  "rules": [{"rule_set": "geosite-cn", "server": "local"}],
  "final": "remote",
  "strategy": "prefer_ipv4"
}
```
`type` 取值：`udp`/`tcp`/`tls`/`https`/`quic`/`h3`/`dhcp`/`hosts`/`fakeip` 等。`detour` 指向某出站 tag。

## 2. 路由 / DNS 规则动作（1.11+）

- 路由到出站：`{"...匹配...", "action": "route", "outbound": "proxy"}`（`"outbound":"x"` 简写仍受支持）。
- 拦截：`{"...匹配...", "action": "reject"}`（**不要**再用 `"outbound":"block"`）。
- DNS 劫持入站 53：`{"action": "hijack-dns"}`（取代旧的 `dns` 出站）。

≤1.10 遗留写法：在 `outbounds` 里声明 `{"type":"block","tag":"block"}`，规则里 `"outbound":"block"`。

## 3. TUN 入站

### ≤1.10（遗留）
```json
{"type":"tun","tag":"tun-in","inet4_address":"172.19.0.1/30","auto_route":true,"strict_route":true}
```

### 1.11+
```json
{
  "type": "tun", "tag": "tun-in",
  "address": ["172.19.0.1/30", "fdfe:dcba:9876::1/126"],
  "auto_route": true,
  "strict_route": true,
  "stack": "mixed"
}
```
`route_address` 用于自定义被接管的路由网段（默认 auto_route 已接管全局）。

## 4. mixed 入站（电脑/系统代理，各版本一致）
```json
{"type":"mixed","tag":"mixed-in","listen":"127.0.0.1","listen_port":7890}
```

## 5. 其他注意
- `geoip`/`geosite` 在 1.12 移除——全部改用 `rule_set`（见 routing-policy.md）。
- `clash_mode`（Rule/Global/Direct）配合 `experimental.clash_api` 可做面板切换，DNS/路由规则里都能引用。
- 生成后务必 `sing-box check -c config.json` 验证；不同小版本仍可能有字段微调，校验报错以本机内核为准。
