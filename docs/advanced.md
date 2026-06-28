# Advanced Usage

## Multi-project memory directories

Run multiple proxy instances for different projects:

```bash
# Project A
python3 proxy.py --port 18101 --memory-dir ~/project-alpha/memory &

# Project B
python3 proxy.py --port 18102 --memory-dir ~/project-beta/memory &
```

Configure each bridge agent to point to the corresponding port.

## Using with local LLMs (Ollama, LM Studio)

```bash
python3 proxy.py --llm-endpoint http://localhost:11434/v1/chat/completions
```

The proxy is compatible with any OpenAI-compatible API.

## Using with Claude API directly

```bash
python3 proxy.py --llm-endpoint https://api.anthropic.com/v1/messages
```

> **Note:** The proxy uses OpenAI-compatible request format. For non-OpenAI APIs (like Anthropic's native API), you may need a translation layer. The proxy works best with OpenAI-compatible endpoints.

## Using with Codex CLI

Codex CLI uses `~/.codex/memory/` for its memory files. Symlink or point the proxy there:

```bash
python3 proxy.py --memory-dir ~/.codex/memory
```

## Docker usage

```dockerfile
FROM python:3.11-slim
COPY proxy.py /app/
EXPOSE 18100
CMD ["python3", "/app/proxy.py"]
```

```bash
docker build -t claude-wechat-bridge .
docker run -d -p 18100:18100 \
  -v ~/.claude/memory:/memories \
  -e DEEPSEEK_API_KEY=sk-... \
  claude-wechat-bridge \
  python3 /app/proxy.py --memory-dir /memories
```

## Memory file format

Your `.md` files can have frontmatter (optional):

```markdown
---
name: my-note
description: A sample note
metadata:
  type: reference
  created: 2026-06-28
---

Actual content here.
```

Files without frontmatter work just fine too.
