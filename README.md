# singbox-config-gen

生成版本正确的 **sing-box** 配置文件，并发布到自建 **CloudPaste**，返回可直接用作远程配置 URL 的
raw 在线链接。设计为**供 Hermes Agent 调用**（也可独立运行）。

## 能做什么
- 按用户**明确的内核版本**（1.11 / 1.12+）生成匹配 schema 的配置（DNS、TUN/mixed、动作式规则）。
- 按平台区分入站：手机 → TUN 全局；电脑 → mixed 系统代理；可两者都出。
- 落实约定分流顺序：`用户自定义 > FCM > AI > Telegram > 直连(中国+局域网) > 广告拦截 > Final(代理)`。
- 节点来自 **sing-box 原生订阅**（outbounds 数组 / 完整配置 JSON）。
- 一键发布到 CloudPaste 并返回 `<base>/api/raw/<slug>`。

## 目录
```
SKILL.md                     调用契约、流程、提问清单、约定与约束
README.md                    本文件
references/
  singbox-versions.md        各内核版本 schema 差异与适配
  routing-policy.md          路由顺序与规则集来源
  cloudpaste-api.md          CloudPaste API 速查
  troubleshooting.md         故障排查目录（可由 Hermes 自增长）
templates/
  config.skeleton.jsonc      带注释骨架（手工微调参考）
scripts/
  preflight.sh               生成/上传前的环境与外部依赖预检
  build_config.py            按 spec.json 组装配置
  upload_cloudpaste.sh       上传到 CloudPaste 并打印 raw 链接
```

## 典型流程
```bash
# 0) 预检（工具/规则集可达性/CloudPaste 凭证与权限/订阅格式）
scripts/preflight.sh --base https://paste.example.com --key "$KEY" --sub-url "$SUB"

# 1) 生成
python3 scripts/build_config.py spec.json -o config.json
sing-box check -c config.json    # 有内核时

# 2) 发布
scripts/upload_cloudpaste.sh --base https://paste.example.com --key "$KEY" --file config.json
```

## 依赖
`python3`、`jq`、`curl`；可选 `sing-box`（用于真机校验）。

## 安全
凭证（CloudPaste API Key / Token）只走命令行或环境变量，**不写入** spec / 配置 / paste 内容，
交付不回显。节点订阅是敏感信息，会进入配置并上传——建议 paste 用难猜 slug，CloudPaste 实例自身可信。

## 版本依据
内核版本**以用户明确告知为准**；用户不确定时默认按 1.12 生成并明确说明。schema 细节见
`references/singbox-versions.md`。
