#!/usr/bin/env python3
"""
build_config.py — 按 spec.json 组装版本正确的 sing-box 配置 (面向 1.11 / 1.12+)。

用法:
    python3 build_config.py spec.json -o config.json
    cat spec.json | python3 build_config.py - -o config.json

spec.json 结构:
{
  "version": "1.12",                 # "1.11" 或 "1.12"(默认)。<=1.10 请手工改 (见 references)
  "platform": "mobile",              # "mobile"(TUN) | "pc"(mixed) | "both"
  "subscription": {
    "url": "https://.../sub",        # 可选: 脚本拉取, 期望返回 sing-box 原生 JSON
    "outbounds": [ { ... } ]         # 或直接内联 sing-box 节点出站对象数组
  },
  "custom": {
    "direct_domains":  ["intra.corp"],         # 强制直连域名 (按 domain_suffix 匹配子域)
    "direct_process":  ["git"],                # 强制直连: 桌面进程名 (route 字段 process_name)
    "direct_package":  ["com.example.app"],    # 强制直连: 安卓应用包名 (route 字段 package_name)
    "proxy_domains":   ["medium.com"],          # 强制代理域名
    "proxy_process":   ["Telegram.exe"],        # 强制代理: 桌面进程名
    "proxy_package":   ["org.telegram.messenger"]  # 强制代理: 安卓应用包名
  },
  # 说明: sing-box 在桌面按 process_name 匹配, 在安卓按 package_name 匹配。
  # 二者独立, 谁非空就生成谁; platform 含 mobile 时填 *_package, 含 pc 时填 *_process。
  "services": { "fcm": "proxy", "ai": "proxy", "telegram": "proxy" },  # 每类走向: proxy|direct
  "features": { "cn_direct": true, "lan_direct": true, "ad_block": true, "clash_api": true },
  "ruleset": { "download_detour": "proxy", "mirror": false },  # mirror=true 用 jsDelivr+direct
  "dns": { "local": "223.5.5.5", "remote": "1.1.1.1" },
  "fcm_domains": [ ... ]             # 可选, 覆盖默认 FCM 内联域名
}

注意: 本脚本只产出 1.11/1.12 现代 schema。生成后请务必 `sing-box check -c config.json` 校验。
"""
import argparse, json, sys, urllib.request

NODE_TYPES_EXCLUDE = {"selector", "urltest", "direct", "block", "dns"}
DEFAULT_FCM_DOMAINS = [
    "fcm.googleapis.com", "mtalk.google.com", "mtalk4.google.com",
    "android.googleapis.com", "firebaseinstallations.googleapis.com",
    "gcm.google.com",
]
MC = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo"
JD = "https://cdn.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@sing/geo"


def die(msg):
    print(f"[build_config] 错误: {msg}", file=sys.stderr)
    sys.exit(1)


def load_spec(path):
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        die(f"spec 不是合法 JSON: {e}")


def fetch_outbounds(sub):
    """返回节点出站对象列表。"""
    obs = sub.get("outbounds")
    if not obs and sub.get("url"):
        try:
            with urllib.request.urlopen(sub["url"], timeout=20) as r:
                data = r.read().decode("utf-8", "replace")
        except Exception as e:
            die(f"拉取订阅失败: {e}")
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError:
            die("订阅返回的不是 JSON。本技能只支持 sing-box 原生订阅；"
                "若是 clash/v2ray/base64 分享链，请先转换为 sing-box outbounds JSON。")
        obs = parsed.get("outbounds", parsed) if isinstance(parsed, dict) else parsed
    if not isinstance(obs, list):
        die("未找到节点出站。请在 subscription.outbounds 内联，或提供返回 sing-box JSON 的 url。")
    nodes = [o for o in obs if isinstance(o, dict)
             and o.get("type") not in NODE_TYPES_EXCLUDE and o.get("tag")]
    if not nodes:
        die("订阅里没有可用的节点出站（已排除 selector/urltest/direct 等）。")
    return nodes


def srs(detour, mirror, kind, name):
    base = JD if mirror else MC
    return {
        "type": "remote", "tag": f"{kind}-{name}", "format": "binary",
        "url": f"{base}/{kind}/{name}.srs",
        "download_detour": "direct" if mirror else detour,
    }


def build(spec):
    version = str(spec.get("version", "1.12"))
    if version.startswith("1.10") or version.startswith(("1.0", "1.9", "1.8")):
        die(f"version {version} 为遗留 schema，本脚本不支持；请参照 references/singbox-versions.md 手工生成。")
    is_112 = not version.startswith("1.11")

    platform = spec.get("platform", "mobile")
    custom = spec.get("custom", {})
    services = {**{"fcm": "proxy", "ai": "proxy", "telegram": "proxy"}, **spec.get("services", {})}
    feat = {**{"cn_direct": True, "lan_direct": True, "ad_block": True, "clash_api": True},
            **spec.get("features", {})}
    rs = spec.get("ruleset", {})
    detour = rs.get("download_detour", "proxy")
    mirror = bool(rs.get("mirror", False))
    dns_cfg = {**{"local": "223.5.5.5", "remote": "1.1.1.1"}, **spec.get("dns", {})}
    fcm_domains = spec.get("fcm_domains", DEFAULT_FCM_DOMAINS)

    nodes = fetch_outbounds(spec.get("subscription", {}))
    node_tags = [n["tag"] for n in nodes]

    # ---------- 出站 ----------
    outbounds = []
    outbounds.append({"type": "urltest", "tag": "auto", "outbounds": node_tags,
                      "url": "https://www.gstatic.com/generate_204", "interval": "5m"})
    outbounds.append({"type": "selector", "tag": "proxy", "outbounds": ["auto"] + node_tags,
                      "default": "auto"})
    for svc in ("fcm", "ai", "telegram"):
        default = services.get(svc, "proxy")
        outbounds.append({"type": "selector", "tag": svc,
                          "outbounds": ["proxy", "auto", "direct"] + node_tags,
                          "default": default})
    outbounds.append({"type": "direct", "tag": "direct"})
    outbounds.extend(nodes)

    # ---------- 规则集 ----------
    rule_sets = []
    def add_rs(kind, name):
        tag = f"{kind}-{name}"
        if not any(r["tag"] == tag for r in rule_sets):
            rule_sets.append(srs(detour, mirror, kind, name))
        return tag

    # ---------- 路由规则 (顺序即优先级) ----------
    rules = [{"action": "sniff"}, {"protocol": "dns", "action": "hijack-dns"}]
    if feat["clash_api"]:
        rules += [{"clash_mode": "Direct", "outbound": "direct"},
                  {"clash_mode": "Global", "outbound": "proxy"}]

    def field_rule(field, values, outbound):
        return {field: list(values), "action": "route", "outbound": outbound}

    # 1-2 用户自定义 (域名 / 桌面进程名 / 安卓包名 各自成条, 谁非空生成谁)
    for field, key, ob in (
        ("domain_suffix", "direct_domains", "direct"),
        ("process_name",  "direct_process", "direct"),
        ("package_name",  "direct_package", "direct"),
        ("domain_suffix", "proxy_domains",  "proxy"),
        ("process_name",  "proxy_process",  "proxy"),
        ("package_name",  "proxy_package",  "proxy"),
    ):
        if custom.get(key):
            rules.append(field_rule(field, custom[key], ob))

    # 3 FCM (内联域名 OR google 兜底 —— 必须分两条, 同一条规则内不同字段是 AND 关系)
    rules.append({"domain_suffix": list(fcm_domains), "action": "route", "outbound": "fcm"})
    rules.append({"rule_set": [add_rs("geosite", "google")], "action": "route", "outbound": "fcm"})
    # 4 AI
    rules.append({"rule_set": [add_rs("geosite", "category-ai-!cn")],
                  "action": "route", "outbound": "ai"})
    # 5 Telegram
    rules.append({"rule_set": [add_rs("geosite", "telegram"), add_rs("geoip", "telegram")],
                  "action": "route", "outbound": "telegram"})
    # 6 Direct: 局域网 + 中国大陆
    if feat["lan_direct"]:
        rules.append({"ip_is_private": True, "action": "route", "outbound": "direct"})
    if feat["cn_direct"]:
        rules.append({"rule_set": [add_rs("geosite", "cn"), add_rs("geoip", "cn")],
                      "action": "route", "outbound": "direct"})
    # 7 广告拦截 (置于 final 之前以保证有效)
    if feat["ad_block"]:
        rules.append({"rule_set": [add_rs("geosite", "category-ads-all")], "action": "reject"})

    route = {"rules": rules, "rule_set": rule_sets, "final": "proxy",
             "auto_detect_interface": True}

    # ---------- DNS ----------
    if is_112:
        servers = [
            {"tag": "local",  "type": "udp",   "server": dns_cfg["local"], "detour": "direct"},
            {"tag": "remote", "type": "https", "server": dns_cfg["remote"], "detour": "proxy"},
        ]
    else:
        servers = [
            {"tag": "local",  "address": dns_cfg["local"], "detour": "direct"},
            {"tag": "remote", "address": f"https://{dns_cfg['remote']}/dns-query", "detour": "proxy"},
        ]
    dns_rules = []
    if feat["clash_api"]:
        dns_rules += [{"clash_mode": "Direct", "server": "local"},
                      {"clash_mode": "Global", "server": "remote"}]
    cn_rs = [t for t in (f"geosite-cn",) if any(r["tag"] == t for r in rule_sets)]
    if cn_rs:
        dns_rules.append({"rule_set": cn_rs, "server": "local"})
    dns = {"servers": servers, "rules": dns_rules, "final": "remote", "strategy": "prefer_ipv4"}

    # ---------- 入站 ----------
    inbounds = []
    want_tun = platform in ("mobile", "both")
    want_mixed = platform in ("pc", "both")
    if want_tun:
        inbounds.append({
            "type": "tun", "tag": "tun-in",
            "address": ["172.19.0.1/30", "fdfe:dcba:9876::1/126"],
            "auto_route": True, "strict_route": True, "stack": "mixed",
        })
    if want_mixed:
        inbounds.append({"type": "mixed", "tag": "mixed-in",
                         "listen": "127.0.0.1", "listen_port": 7890})

    config = {
        "log": {"level": "info", "timestamp": True},
        "dns": dns,
        "inbounds": inbounds,
        "outbounds": outbounds,
        "route": route,
        "experimental": {"cache_file": {"enabled": True}},
    }
    if feat["clash_api"]:
        config["experimental"]["clash_api"] = {
            "external_controller": "127.0.0.1:9090", "default_mode": "Rule"}
    return config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", help="spec.json 路径，或 - 表示 stdin")
    ap.add_argument("-o", "--output", default="config.json")
    args = ap.parse_args()
    config = build(load_spec(args.spec))
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"[build_config] 已写出 {args.output}  "
          f"(节点 {len([o for o in config['outbounds'] if o['type'] not in NODE_TYPES_EXCLUDE])} 个, "
          f"规则集 {len(config['route']['rule_set'])} 个)")
    print("[build_config] 下一步: sing-box check -c " + args.output)


if __name__ == "__main__":
    main()
