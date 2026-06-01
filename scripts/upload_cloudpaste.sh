#!/usr/bin/env bash
# 上传一个 sing-box 配置文件到自建 CloudPaste，打印 raw 在线链接。
#
# 用法:
#   upload_cloudpaste.sh --base URL --key CRED --file PATH [选项]
#
# 必填:
#   --base URL      CloudPaste 后端基地址，如 https://paste.example.com（结尾不要带 /）
#   --key  CRED     凭证：API 密钥（需 TEXT_SHARE 权限）或管理员 Token
#   --file PATH     要上传的配置文件
# 可选:
#   --auth bearer|apikey   强制凭证类型（默认 apikey；管理员 Token 用 bearer）
#   --slug SLUG     自定义短链；省略则用 singbox-<时间戳>
#   --title T       标题（默认 文件名）
#   --password P    访问密码（设了的话 raw 链接需带 ?password=）
#   --expires TS    过期时间 ISO8601，如 2026-12-31T23:59:59Z（默认不过期）
#   --private       设为非公开（默认 public —— 远程配置需要 public 才能被 sing-box 拉取）
#
# 依赖: curl, jq
set -euo pipefail

BASE="" KEY="" FILE="" AUTH="apikey" SLUG="" TITLE="" PASSWORD="" EXPIRES="" PUBLIC="true"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --base) BASE="${2%/}"; shift 2;;
    --key)  KEY="$2"; shift 2;;
    --file) FILE="$2"; shift 2;;
    --auth) AUTH="$2"; shift 2;;
    --slug) SLUG="$2"; shift 2;;
    --title) TITLE="$2"; shift 2;;
    --password) PASSWORD="$2"; shift 2;;
    --expires) EXPIRES="$2"; shift 2;;
    --private) PUBLIC="false"; shift;;
    *) echo "未知参数: $1" >&2; exit 2;;
  esac
done

for v in BASE KEY FILE; do
  if [[ -z "${!v}" ]]; then echo "缺少必填参数 --${v,,}" >&2; exit 2; fi
done
[[ -f "$FILE" ]] || { echo "文件不存在: $FILE" >&2; exit 2; }
command -v jq >/dev/null || { echo "需要 jq" >&2; exit 3; }
command -v curl >/dev/null || { echo "需要 curl" >&2; exit 3; }

[[ -z "$SLUG" ]]  && SLUG="singbox-$(date +%Y%m%d-%H%M%S)"
[[ -z "$TITLE" ]] && TITLE="$(basename "$FILE")"

case "$AUTH" in
  bearer) AUTH_HEADER="Authorization: Bearer ${KEY}";;
  apikey) AUTH_HEADER="Authorization: ApiKey ${KEY}";;
  *) echo "--auth 只能是 bearer 或 apikey" >&2; exit 2;;
esac

# 用 jq 安全构造 JSON，把文件内容作为字符串注入
PAYLOAD="$(jq -n \
  --rawfile content "$FILE" \
  --arg title "$TITLE" \
  --arg slug "$SLUG" \
  --argjson is_public "$PUBLIC" \
  --arg password "$PASSWORD" \
  --arg expires "$EXPIRES" \
  '{content:$content, title:$title, slug:$slug, is_public:$is_public}
   + (if $password != "" then {password:$password} else {} end)
   + (if $expires  != "" then {expires_at:$expires} else {} end)')"

RESP="$(curl -sS -w $'\n%{http_code}' \
  -X POST "${BASE}/api/paste" \
  -H "$AUTH_HEADER" \
  -H "Content-Type: application/json" \
  --data-binary "$PAYLOAD")"

HTTP_CODE="$(printf '%s' "$RESP" | tail -n1)"
BODY="$(printf '%s' "$RESP" | sed '$d')"

if [[ "$HTTP_CODE" != 2* ]]; then
  echo "上传失败 (HTTP $HTTP_CODE):" >&2
  echo "$BODY" >&2
  exit 1
fi
# CloudPaste 也可能在 200 体里返回 success:false
if printf '%s' "$BODY" | jq -e '.success == false' >/dev/null 2>&1; then
  echo "上传被拒绝:" >&2; echo "$BODY" >&2; exit 1
fi

# 优先用响应里返回的 slug，否则用我们指定的
RET_SLUG="$(printf '%s' "$BODY" | jq -r '(.data.slug // .slug // empty)' 2>/dev/null || true)"
[[ -z "$RET_SLUG" || "$RET_SLUG" == "null" ]] && RET_SLUG="$SLUG"

RAW_URL="${BASE}/api/raw/${RET_SLUG}"
[[ -n "$PASSWORD" ]] && RAW_URL="${RAW_URL}?password=${PASSWORD}"

echo "✅ 已发布到 CloudPaste"
echo "raw 链接 (可直接作为 sing-box 远程配置 URL):"
echo "  $RAW_URL"
echo "查看页: ${BASE}/paste/${RET_SLUG}"
