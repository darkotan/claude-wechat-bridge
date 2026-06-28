# Claude ↔ WeChat Memory Bridge 中文文档

**微信 ↔ 本地 AI 编程助手（Claude Code、Codex 等）双向记忆同步方案**

---

## 概述

在微信上通过 [weclaw](https://github.com/fastclaw-ai/weclaw) 等桥接工具与 DeepSeek / Claude 等 AI 聊天时，**AI 在云端**，无法读取你本地的笔记、项目上下文或 Claude Code 的记忆文件。每次对话都是冷启动。

本方案通过一个**本地代理**，在微信消息转发到 AI 之前注入本地记忆文件，并在 AI 回复时检测保存指令，自动写入本地文件，实现双向记忆同步：

```
微信 → weclaw → 记忆代理(:18100) → 注入本地.md文件 → AI API (DeepSeek/OpenAI/...)
                       ↑
              检测 [SAVE_MEMORY:…] 指令并写入磁盘
```

---

## 快速开始

### 1. 安装

```bash
git clone https://github.com/darkotan/claude-wechat-bridge.git
cd claude-wechat-bridge

# 直接运行
chmod +x proxy.sh
./proxy.sh start
```

或通过 pip 安装：

```bash
pip install git+https://github.com/darkotan/claude-wechat-bridge.git
python -m claude_wechat_bridge
```

### 2. 配置 weclaw

编辑 `~/.weclaw/config.json`：

```json
{
  "default_agent": "deepseek",
  "agents": {
    "deepseek": {
      "type": "http",
      "model": "deepseek-chat",
      "endpoint": "http://127.0.0.1:18100",
      "headers": {
        "Authorization": "Bearer sk-xxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

### 3. 启动全套

```bash
# 终端1: 启动记忆代理
./proxy.sh start

# 终端2: 启动微信桥
weclaw start
```

### 4. 创建记忆目录

```bash
mkdir -p ~/.claude/memory
echo "## 我的笔记\n\n时区: Asia/Shanghai" > ~/.claude/memory/notes.md
```

现在在微信发消息，AI 就能读取这些文件了！

---

## 保存记忆到本地

在微信端说以下内容即可自动保存：

> *"记住我的幸运数字是42"*
> *"帮我记录今天完成了项目部署"*

AI 回复中会隐藏 `[SAVE_MEMORY: 文件名.md]` 指令，代理自动解析写入文件，电脑端立即可见。

---

## 管理命令

```bash
./proxy.sh start    # 启动代理
./proxy.sh stop     # 停止代理
./proxy.sh restart  # 重启代理
./proxy.sh status   # 查看状态
./proxy.sh logs     # 查看日志
./proxy.sh test     # 测试连接
```

---

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PROXY_PORT` | `18100` | 代理监听端口 |
| `PYTHON` | `python3` | Python 解释器路径 |
| `DEEPSEEK_API_KEY` | - | DeepSeek API 密钥 |

---

## 自定义参数

```bash
# 自定义端口
PROXY_PORT=19500 ./proxy.sh start

# 自定义记忆目录
python3 proxy.py --memory-dir ~/Documents/my-notes

# 自定义 AI 端点（OpenAI、本地 Ollama 等）
python3 proxy.py --llm-endpoint https://api.openai.com/v1/chat/completions

# 全部参数
python3 proxy.py --port 19500 --memory-dir ~/notes --llm-endpoint https://...
```

---

## 与其他桥接工具配合

本代理兼容任何 HTTP 模式的代理桥接工具：

- **weclaw** — `endpoint` 指向 `http://127.0.0.1:18100`
- **wechat-agent** — 同理设置 HTTP agent
- **cc-connect** — 配置 OpenAI-compatible 端点
- 手动 curl — 直接 POST 到代理

详情见 [weclaw 配置指南](docs/weclaw-setup.md)。

---

## 项目结构

```
claude-wechat-bridge/
├── proxy.py         # 核心代理（单文件，~200行）
├── proxy.sh         # 管理脚本
├── README.md        # 英文文档
├── README.zh.md     # 中文文档
├── setup.py         # pip 安装
├── pyproject.toml   # 现代 Python 打包
├── LICENSE          # MIT
└── docs/
    ├── weclaw-setup.md   # weclaw 配置指南
    └── advanced.md       # 高级用法
```

---

## License

MIT
