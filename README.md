# WeChat 4.1.13 Anti-Recall for macOS

为 Apple Silicon macOS 微信 `4.1.13 (269579)` 创建独立测试副本，实现：

- 对方撤回后保留原消息；
- 在同一会话显示灰色提示“对方撤回了一条消息（已拦截）”；
- 自己撤回仍保持微信原生行为；
- 测试副本使用独立数据容器，不修改 `/Applications/WeChat.app`。

## 安全边界

仓库不包含微信 App、聊天数据、账号信息或测试日志。安装脚本只复制并修改项目目录中的测试副本。

防撤回属于非官方二进制补丁，可能触发微信风控，微信升级后也会失效。请只用于个人研究和测试账号，并自行承担风险。

## 环境要求

- Apple Silicon Mac；
- 已安装官方 `/Applications/WeChat.app`；
- 微信版本必须为 `4.1.13`，build 必须为 `269579`；
- Xcode Command Line Tools，含 `git`、`swift`、`clang`、`codesign`；
- 安装时需要网络访问 GitHub，以下载固定版本的上游 MIT 项目。

## 使用

完全退出微信后运行：

```bash
./scripts/setup.sh
```

安装完成后启动隔离副本：

```bash
./scripts/launch_anti_revoke.sh
```

首次启动需要给测试副本登录一个微信账号。测试副本的数据位于独立容器 `com.tencent.xinWXTest`。

停止测试副本：

```bash
./scripts/stop_anti_revoke.sh
```

运行项目测试：

```bash
./scripts/test.sh
```

只检查环境，不创建副本：

```bash
./scripts/setup.sh --check
```

自定义提示文案：

```bash
./scripts/setup.sh --phrase '对方撤回了一条消息（已拦截）'
```

## 实现方式

安装流程：

1. 复制官方微信到项目 `artifacts/`；
2. 从固定 commit 构建 [fzlzjerry/wechat-antirecall](https://github.com/fzlzjerry/wechat-antirecall)；
3. 在副本上安装 build `269579` 的 runtime-tip 补丁；
4. 将副本标识等长替换为 `com.tencent.xinWXTest`；
5. 重签名副本并通过严格签名校验；
6. 启动时用 sandbox 明确拒绝访问正式微信容器。

技术设计和原始验收证据位于 [`docs/`](docs/)。

## 恢复与清理

- 正式微信始终未修改，无需恢复。
- 测试副本可通过 `scripts/stop_anti_revoke.sh` 停止。
- 若不再使用，可移走项目中的 `artifacts/WeChatAntiRevokeTest.app`。
- 独立容器可能包含测试账号数据，删除前请自行确认是否需要保留。

## 第三方来源

现代防撤回补丁和运行时来自 MIT 项目 `fzlzjerry/wechat-antirecall`，固定 commit 见 `scripts/setup.sh`。其许可证副本位于 `THIRD_PARTY_LICENSES/`。

本仓库未包含腾讯或微信的任何二进制文件，也不隶属于腾讯。
