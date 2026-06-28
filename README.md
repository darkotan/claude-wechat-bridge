# Claude ↔ WeChat Memory Bridge

**Bidirectional local-memory sync between WeChat and your local AI coding agents (Claude Code, Codex, etc.)**

<p align="center">
  <a href="README.zh.md">🇨🇳 中文</a> •
  <a href="https://github.com/darkotan/claude-wechat-bridge">GitHub</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue?logo=python">
  <img src="https://img.shields.io/badge/license-MIT-green">
  <img src="https://img.shields.io/badge/weclaw-ready-orange">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen">
</p>

---

## The Problem

You chat with DeepSeek / ChatGPT / other LLMs on WeChat via [weclaw](https://github.com/fastclaw-ai/weclaw) or similar bridges. But the **LLM lives in the cloud** — it can't read your local notes, project context, or Claude Code memory files. Every conversation starts from scratch.

## The Solution

A **local proxy** that sits between your WeChat bridge and the LLM API:

```
WeChat → weclaw → Memory Proxy (:18100) → injects local .md files → LLM API (DeepSeek / OpenAI / etc.)
                        ↑
              Detects [SAVE_MEMORY:…] directives
              in responses and writes them to disk
```

### Read memory
The proxy reads all `.md` files from `~/.claude/memory/` (or your chosen directory) and injects them into every LLM request as a system prompt. The LLM sees your notes, preferences, project progress, and can answer from them.

### Save memory
When you say *"remember X"* or *"save this"* on WeChat, the LLM includes a hidden `[SAVE_MEMORY: …]` directive in its response. The proxy intercepts it, writes a local `.md` file, and strips the directive so you never see it.

Bidirectional. Real-time. No manual syncing.

---

## Quick Start

### 1. Prerequisites

- **weclaw** (or any WeChat ↔ LLM bridge that supports HTTP agents)
  ```bash
  curl -sSL https://raw.githubusercontent.com/fastclaw-ai/weclaw/main/install.sh | sh
  ```
- **Python 3.10+**

### 2. Install

```bash
git clone https://github.com/YOUR_USER/claude-wechat-bridge.git
cd claude-wechat-bridge
chmod +x proxy.sh
```

### 3. Configure your LLM API key

Set the environment variable used by your LLM:

```bash
# For DeepSeek
export DEEPSEEK_API_KEY="sk-..."

# Or you can pass the key via the Authorization header in your bridge config
```

### 4. Start the proxy

```bash
./proxy.sh start
# ✅ Proxy started (PID 12345) on :18100
```

### 5. Configure weclaw

Edit `~/.weclaw/config.json`:

```json
{
  "default_agent": "deepseek-proxied",
  "agents": {
    "deepseek-proxied": {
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

### 6. Start weclaw

```bash
weclaw start
```

Now every WeChat message goes through the proxy, gets local memory injected, and the LLM can read from/write to your local files.

---

## Create your first memory file

On your local machine:

```bash
mkdir -p ~/.claude/memory
```

Add a file `~/.claude/memory/notes.md`:

```markdown
## My Notes

- Project: building a trading bot
- Prefer concise replies
- Timezone: Asia/Shanghai
```

Now ask on WeChat: *"what do I have in my notes?"* — the LLM will read the file and answer correctly.

To save something from WeChat: *"remember that my favorite number is 42"* → the LLM writes it to a local file automatically.

---

## Advanced

### Custom memory directory

```bash
python3 proxy.py --memory-dir ~/my-project/memory
```

### Custom LLM endpoint (OpenAI, local Ollama, etc.)

```bash
python3 proxy.py --llm-endpoint https://api.openai.com/v1/chat/completions
```

### Custom port

```bash
PROXY_PORT=19100 ./proxy.sh start
```

### With WeChat Work / corporate WeChat

The proxy is LLM-agnostic — use it with any OpenAI-compatible API. Combine with [cc-connect](https://github.com/jiangkuo888/cc-connect), [wechat-agent](https://www.npmjs.com/package/wechat-agent), or any bridge that supports HTTP agent mode.

---

## How It Works

```
┌─────────────┐     WeChat API      ┌──────────┐    HTTP POST     ┌──────────────┐    HTTPS     ┌───────────┐
│  WeChat App │ ◄─────────────────► │  weclaw  │ ──────────────► │ Memory Proxy │ ──────────► │ LLM API  │
│  (Phone)    │                     │          │                  │  (:18100)    │             │ (Cloud)  │
└─────────────┘                     └──────────┘                  └──────┬───────┘             └───────────┘
                                                                        │
                                                            ┌───────────▼───────────┐
                                                            │  ~/.claude/memory/    │
                                                            │  ├── MEMORY.md         │
                                                            │  ├── notes.md          │
                                                            │  ├── project-alpha.md  │
                                                            │  └── ...               │
                                                            └───────────────────────┘
```

**On every request:**
1. weclaw receives a WeChat message, POSTs it to `http://127.0.0.1:18100`
2. Memory Proxy reads all `.md` files from the memory directory
3. Injects them into the LLM request as a system prompt
4. Forwards to the real LLM API (DeepSeek, OpenAI, etc.)
5. Checks the response for `[SAVE_MEMORY: …]` directives
6. Writes new memory files to disk
7. Returns the cleaned response to weclaw → WeChat

---

## Project Structure

```
claude-wechat-bridge/
├── proxy.py      # The memory proxy server (single file, ~200 lines)
├── proxy.sh      # Management script (start/stop/status/logs/test)
├── README.md     # This file
└── LICENSE       # MIT
```

---

## Why not just use …?

| Alternative | Limitation |
|-------------|------------|
| **chatgpt-on-wechat** | Targets ChatGPT API, not Claude Code / CLI agents. No local file injection. |
| **cc-connect** | Full platform bridge with memory, but no bidirectional file sync with Claude Code workspace. |
| **weclaw alone** | No memory injection — each message starts a blank context. |
| **Claude Code alone** | Terminal-only, no WeChat mobile access. |

This project fills the gap: **mobile WeChat ↔ CLI coding agent with persistent local memory**.

---

## Related

- [weclaw](https://github.com/fastclaw-ai/weclaw) — WeChat ↔ AI agent bridge (Go)
- [wechat-agent](https://www.npmjs.com/package/wechat-agent) — Another WeChat ↔ CLI agent bridge
- [cc-connect](https://github.com/jiangkuo888/cc-connect) — Multi-platform agent bridge

---

## License

MIT
