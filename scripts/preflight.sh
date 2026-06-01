#!/usr/bin/env bash
# singbox-config-gen 预检：在生成/上传前验证环境与外部依赖，把失败点前移。
# 彩色 PASS/WARN/FAIL；有 FAIL 则 exit 1。
#
# 用法:
#   preflight.sh --base URL --key CRED [--auth apikey|bearer] [--sub-url URL] [--mirror]
#
#   --base URL    CloudPaste 后端基地址 (省略则跳过 CloudPaste 检查)
#   --key  CRED   CloudPaste 凭证 (API 密钥或管理员 Token)
#   --auth        凭证类型, 默认 apikey；管理员 Token 用 bearer
#   --sub-url URL 节点订阅链接 (可选, 检查可达性与是否为 sing-box JSON)
#   --mirror      规则集走 jsDelivr 镜像 (默认 GitHub raw)
#
# 注意: 内核版本以用户明确告知为准, 本脚本不探测/覆盖版本。
set -uo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
ERRORS=0; WARNINGS=0
pass() { echo -e "  ${GREEN}PASS${NC}: $1"; }
warn() { echo -e "  ${YELLOW}WARN${NC}: $1"; WARNINGS=$((WARNINGS+1)); }
fail() { echo -e "  ${RED}FAIL${NC}: $1"; ERRORS=$((ERRORS+1)); }

BASE="" KEY="" AUTH="apikey" SUB_URL="" MIRROR=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --base) BASE="${2%/}"; shift 2;;
    --key)  KEY="$2"; shift 2;;
    --auth) AUTH="$2"; shift 2;;
    --sub-url) SUB_URL="$2"; shift 2;;
    --mirror) MIRROR=1; shift;;
    *) echo "未知参数: $1" >&2; exit 2;;
  esac
done

echo "=== singbox-config-gen 预检 ==="
echo ""

echo "[本机工具]"
for t in python3 jq curl; do
  command -v "$t" &>/dev/null && pass "$t 已安装" || fail "$t 未安装 (生成/上传必需)"
done
if command -v sing-box &>/dev/null; then
  pass "sing-box 在: $(sing-box version 2>/dev/null | head -1)"
else
  warn "未发现 sing-box 二进制 —— 将无法 'sing-box check' 真机校验, 只能做 JSON 合法性检查"
fi
echo ""

# 规则集可达性 (名称会随上游漂移, HEAD 命中才可靠)
echo "[规则集可达性]"
if [[ "$MIRROR" -eq 1 ]]; then
  RS_BASE="https://cdn.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@sing/geo"
else
  RS_BASE="https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/sing/geo"
fi
RULESETS=(
  "geosite/google" "geosite/category-ai-!cn" "geosite/telegram"
  "geoip/telegram" "geosite/cn" "geoip/cn" "geosite/category-ads-all"
)
for rs in "${RULESETS[@]}"; do
  url="${RS_BASE}/${rs}.srs"
  code=$(curl -sL -o /dev/null -w '%{http_code}' --max-time 15 -r 0-0 "$url" 2>/dev/null || echo 000)
  if [[ "$code" == 2* ]]; then pass "rule-set ${rs}"
  else fail "rule-set ${rs} 不可达 (HTTP $code) —— 名称可能已变更或网络受限, 换镜像/改名"; fi
done
echo ""

# CloudPaste 连通性 + 凭证/权限预检
if [[ -n "$BASE" ]]; then
  echo "[CloudPaste]"
  vcode=$(curl -sL -o /dev/null -w '%{http_code}' --max-time 15 "${BASE}/api/version" 2>/dev/null || echo 000)
  [[ "$vcode" == 2* ]] && pass "服务可达 ${BASE} (/api/version HTTP $vcode)" \
                       || fail "服务不可达 ${BASE} (/api/version HTTP $vcode)"
  if [[ -n "$KEY" ]]; then
    if [[ "$AUTH" == "bearer" ]]; then
      warn "使用管理员 Token (Bearer)，默认拥有文本权限，跳过 api-key 权限检查"
    else
      resp=$(curl -sL --max-time 15 -H "Authorization: ApiKey ${KEY}" "${BASE}/api/test/api-key" 2>/dev/null || echo '')
      if echo "$resp" | jq -e '.success == true' &>/dev/null; then
        if echo "$resp" | jq -e '.data.permissions.text == true' &>/dev/null; then
          pass "API 密钥有效且具备文本分享权限 (TEXT_SHARE)"
        else
          fail "API 密钥有效但缺少文本分享权限 (TEXT_SHARE) —— 无法创建 paste"
        fi
      else
        fail "API 密钥校验失败: $(echo "$resp" | jq -r '.message // "无响应"' 2>/dev/null)"
      fi
    fi
  else
    warn "未提供 --key, 跳过凭证/权限预检"
  fi
  echo ""
fi

# 订阅可达性与格式
if [[ -n "$SUB_URL" ]]; then
  echo "[节点订阅]"
  body=$(curl -sL --max-time 20 "$SUB_URL" 2>/dev/null || echo '')
  if [[ -z "$body" ]]; then
    fail "订阅拉取失败或为空: $SUB_URL"
  elif echo "$body" | jq -e '(.outbounds // .) | type == "array" or type == "object"' &>/dev/null; then
    pass "订阅为合法 JSON (疑似 sing-box 原生格式)"
  else
    fail "订阅不是 JSON —— 可能是 clash/v2ray/base64 分享链, 需先转换为 sing-box outbounds JSON"
  fi
  echo ""
fi

echo "=== 汇总 ==="
echo -e "  错误: ${RED}${ERRORS}${NC}   警告: ${YELLOW}${WARNINGS}${NC}"
if [[ "$ERRORS" -gt 0 ]]; then
  echo -e "${RED}存在错误, 请先修复再生成/上传。${NC}"; exit 1
elif [[ "$WARNINGS" -gt 0 ]]; then
  echo -e "${YELLOW}可继续, 但请留意以上警告。${NC}"; exit 0
else
  echo -e "${GREEN}环境就绪。${NC}"; exit 0
fi
