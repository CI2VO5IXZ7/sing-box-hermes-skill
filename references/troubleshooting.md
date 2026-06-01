# 故障排查（sing-box 配置生成 + CloudPaste 发布）

> 统一格式：**现象 / 原因 / 解决 / 不要这么做**。
>
> ## 本文件可自增长（供 Hermes Agent 维护）
> Hermes 在真实使用中遇到**新的失败模式**或**验证有效的配方**时，**应主动把它按下方格式追加到这里**
> （或在 `references/` 新增专题文件并在此登记），并在交付说明里注明"已沉淀一条排查经验"。
> 追加要求：① 必须是亲历/已验证的，不臆测；② 注明触发条件（版本/平台/客户端）；
> ③ 给出可复现的解决步骤；④ 与既有条目重复则补充而非新增。

---

## F1. 规则集下载失败（GitHub 被墙 / 超时）
**现象**：启动报无法下载 `*.srs`，或规则不生效。
**原因**：`raw.githubusercontent.com` 在中国大陆常被阻断；首连尚无代理时也拉不到。
**解决**：规则集改用 jsDelivr 镜像并把 `download_detour` 设为 `direct`
（spec 里 `"ruleset": {"mirror": true}`，build_config.py 会切镜像 + direct）。
**不要**：把 `download_detour` 指向尚未连通的代理形成死锁。

## F2. `sing-box check` 报未知字段 / 弃用字段
**现象**：`unknown field "geosite"`、DNS server 字段不识别等。
**原因**：配置 schema 与内核版本不匹配（如 1.12 已移除 geosite/geoip，DNS 改 `type`+`server`）。
**解决**：按用户**明确告知**的版本重新生成（spec.version 填对）；参见
[singbox-versions.md](singbox-versions.md)。
**不要**：手动给旧内核塞新字段、或给新内核塞 geosite。

## F3. CloudPaste 上传 401 / 403
**现象**：`{"code":401}` 或 `{"code":403}`。
**原因**：401=认证头错（管理员 Token 必须 `Bearer`、API 密钥必须 `ApiKey`）；403=密钥缺
TEXT_SHARE 权限（位含 1）。
**解决**：核对 `--auth`；用 `GET /api/test/api-key` 确认 `data.permissions.text==true`
（preflight.sh 已内置该检查）。
**不要**：把密钥写进配置或 paste 内容、或在交付里回显密钥。

## F4. raw 链接打不开 / 返回密码页 / 客户端拉不到配置
**现象**：客户端订阅该链接失败，或浏览器看到输入密码界面。
**原因**：paste `is_public:false`，或设了 `password`（远程配置 URL 通常无法携带 Authorization）。
**解决**：保持 `is_public:true`；要保密改用**难猜的随机 slug**而非密码；若必须设密码，raw 链接需带
`?password=...`（部分客户端不支持 query，慎用）。
**不要**：给会被反复拉取的远程配置设很小的 `max_views`。

## F5. 远程配置更新后客户端没变化
**现象**：改了节点/规则，客户端仍是旧配置。
**原因**：CloudPaste/CDN/客户端缓存；或新建了不同 slug 导致链接变了。
**解决**：用 `PUT /api/pastes/:slug` **原地更新**保持链接不变；提示用户在客户端手动"更新订阅"。
**不要**：每次都新建 paste 让用户换链接。

## F6. TUN 模式无网络
**现象**：启用 TUN 后完全断网。
**原因**：Windows 缺管理员权限/Wintun；Linux 缺 CAP_NET_ADMIN；或 `auto_route`/`strict_route` 与
现有路由冲突。
**解决**：Windows 以管理员运行并确保 Wintun 可用；Linux 用 root 或赋 capability；排障时先临时关
`strict_route`。
**不要**：在不具备权限的环境默认派发 TUN 配置——按平台区分（手机 TUN、电脑 mixed）。

## F7. 自定义"进程"规则不生效
**现象**：强制直连/代理的进程清单没起作用。
**原因**：**桌面**用 `process_name`（如 `Telegram.exe`/`git`），**安卓**用 `package_name`
（如 `org.telegram.messenger`），两者不可混用；iOS 普遍不支持按进程分流。
**解决**：mobile 平台填 spec 的 `*_package`，pc 平台填 `*_process`（build_config.py 已分别处理）。
**不要**：给安卓写 `.exe` 进程名、或给桌面写包名。

## F8. 国内站点走了代理 / DNS 污染
**现象**：国内网站慢或被解析到国外。
**原因**：DNS 规则顺序或 CN 规则集缺失，导致国内域名用了远程 DNS。
**解决**：确保 DNS 规则里 `geosite-cn → local`；路由里 CN 直连规则在 Final 之前；
`strategy: prefer_ipv4` 视情况调整。
**不要**：把所有 DNS 都走远程代理 DNS。
