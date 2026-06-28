# weclaw Configuration Guide

This guide shows how to configure popular WeChat bridge tools to use the memory proxy.

## [weclaw](https://github.com/fastclaw-ai/weclaw)

Edit `~/.weclaw/config.json`:

```json
{
  "default_agent": "deepseek",
  "agents": {
    "deepseek": {
      "type": "http",
      "model": "deepseek-chat",
      "endpoint": "http://127.0.0.1:18100",
      "headers": {
        "Authorization": "Bearer sk-your-api-key-here"
      }
    }
  }
}
```

```bash
weclaw restart
```

## [wechat-agent](https://www.npmjs.com/package/wechat-agent)

Edit agents config:

```json
{
  "name": "deepseek-via-proxy",
  "type": "http",
  "endpoint": "http://127.0.0.1:18100",
  "model": "deepseek-chat",
  "apiKey": "sk-your-api-key-here"
}
```

## [cc-connect](https://github.com/jiangkuo888/cc-connect)

In your cc-connect agent config, add an OpenAI-compatible provider:

```yaml
providers:
  local-proxy:
    baseURL: http://127.0.0.1:18100
    apiKey: sk-your-api-key-here
```

## Manual test (any HTTP tool)

```bash
curl -X POST http://127.0.0.1:18100 \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer sk-xxxx" \
  -d '{
    "model": "deepseek-chat",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```
