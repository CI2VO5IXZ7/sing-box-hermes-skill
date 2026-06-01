# CloudPaste API 速查（文本分享）

> 项目：ling-drag0n/CloudPaste（自托管，Cloudflare Workers 或 Docker）。以下为后端 API。
> `<base>` = 后端 API 基地址（如 `https://paste.example.com`）。

## 认证

请求头二选一：

```
Authorization: Bearer <admin_token>     # 管理员令牌
Authorization: ApiKey <api_key>          # API 密钥
```

API 密钥权限位（创建文本需含 **1 = TEXT_SHARE**）：
- `1` TEXT_SHARE（创建/分享文本）★必需
- `2` FILE_SHARE，`4` TEXT_MANAGE，`8` FILE_MANAGE，`256` MOUNT_VIEW，`512` MOUNT_UPLOAD …
- `15` = 文本+文件 分享与管理全部。

认证失败 `{"code":401,...}`；权限不足 `{"code":403,...}`。

## 创建文本分享

```
POST <base>/api/paste
Authorization: ApiKey <key>   (或 Bearer <token>)
Content-Type: application/json
```
请求体：
```json
{
  "content": "要分享的文本内容",
  "title": "文本标题",
  "remark": "备注信息",
  "expires_at": "2026-12-31T23:59:59Z",
  "max_views": 0,
  "password": "访问密码",
  "slug": "custom-slug",
  "is_public": true
}
```
- `slug`：自定义短链；不传则服务端随机生成。建议传一个难猜的固定值便于复用。
- `is_public: true`：公开访问，raw 链接才能被 sing-box 直接拉取（无 Authorization）。
- `max_views: 0` 或省略 = 不限次数（远程配置会被反复拉取，**不要设小的 max_views**）。
- `password`：设了的话 raw 链接需带 `?password=...`。
- 响应：含分享信息与访问链接（`success:true`）。

## 读取

```
GET <base>/api/paste/:slug      # 带元信息（受 is_public/过期/次数/密码限制）
GET <base>/api/raw/:slug        # 纯文本原始内容 —— 用作 sing-box 远程配置 URL
GET <base>/api/raw/:slug?password=xxx   # 受密码保护时
```

**交付给用户的链接 = `<base>/api/raw/<slug>`**（确定性，可直接由自定义 slug 拼出）。

## 管理（可选）
```
GET    <base>/api/pastes            # 列表（需 TEXT_MANAGE）
PUT    <base>/api/pastes/:slug      # 更新内容/属性（含 newSlug）
DELETE <base>/api/pastes/batch-delete
GET    <base>/api/test/api-key      # 校验密钥与权限
```
更新已有配置可用 `PUT /api/pastes/:slug` 保持链接不变（适合"换节点后更新同一链接"）。

## 安全注意
- 密钥/Token 只走命令行或环境变量，**绝不**写入 paste 内容或生成的 config，交付时不回显。
- sing-box 节点订阅链接本身是敏感信息——它会出现在生成的 config 里并被上传到 paste。
  提醒用户该 paste 用难猜 slug、必要时设密码，且 CloudPaste 实例自身要在可信范围内。
