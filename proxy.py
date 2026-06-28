#!/usr/bin/env python3
"""
Claude ↔ WeChat Memory Proxy
=============================
Sits between weclaw (WeChat bridge) and any OpenAI-compatible LLM API.
Injects local markdown memory files into the system prompt, and intercepts
[SAVE_MEMORY] directives in responses to write back to disk.

This gives you bidirectional memory sync between your WeChat conversations
and local Claude Code / Codex / any CLI coding agent.

Usage:
    python3 proxy.py [--port 18100] [--memory-dir ~/my-memory]

Requires:
    DEEPSEEK_API_KEY env var, or your LLM API key passed via config.
"""

import argparse
import glob
import http.server
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

DEFAULT_PORT = 18100
DEFAULT_MEMORY_DIR = os.path.expanduser("~/.claude/memory")
DEFAULT_LLM_ENDPOINT = "https://api.deepseek.com/v1/chat/completions"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [proxy] %(message)s",
)
log = logging.getLogger("memory-proxy")


# ---------------------------------------------------------------------------
# Memory helpers
# ---------------------------------------------------------------------------

def load_memory_files(memory_dir: str) -> str:
    """Read all `.md` files from memory_dir and concatenate into a text blob."""
    parts = []

    # MEMORY.md index first
    index_path = os.path.join(memory_dir, "MEMORY.md")
    if os.path.isfile(index_path):
        with open(index_path, encoding="utf-8") as fh:
            parts.append("=== MEMORY INDEX ===\n" + fh.read())

    # Every other .md, sorted by name
    for fpath in sorted(glob.glob(os.path.join(memory_dir, "*.md"))):
        fname = os.path.basename(fpath)
        if fname == "MEMORY.md":
            continue
        with open(fpath, encoding="utf-8") as fh:
            content = fh.read()
        # Strip frontmatter (--- … ---)
        if content.startswith("---"):
            _h, _sep, rest = content.partition("---")
            _h2, _sep2, rest = rest.partition("---")
            content = rest.strip()
        if content.strip():
            parts.append(f"=== {fname} ===\n{content.strip()}")

    return "\n\n".join(parts)


def save_memory_file(memory_dir: str, filename: str, content: str) -> str:
    """Write a memory file and return the full path."""
    os.makedirs(memory_dir, exist_ok=True)
    name = os.path.splitext(filename)[0]
    frontmatter = (
        "---\n"
        f"name: {name}\n"
        "description: Created via WeChat bridge\n"
        "metadata:\n"
        "  source: wechat\n"
        f"  created: {time.strftime('%Y-%m-%d %H:%M', time.localtime())}\n"
        "---\n"
    )
    filepath = os.path.join(memory_dir, filename)
    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(frontmatter + content.strip() + "\n")

    # Append to MEMORY.md index if not already present
    index_path = os.path.join(memory_dir, "MEMORY.md")
    if os.path.isfile(index_path):
        with open(index_path, encoding="utf-8") as fh:
            existing = fh.read()
        if filename not in existing:
            with open(index_path, "a", encoding="utf-8") as fh:
                fh.write(f"- [{name}]({filename}) — via WeChat\n")
    else:
        os.makedirs(memory_dir, exist_ok=True)
        with open(index_path, "w", encoding="utf-8") as fh:
            fh.write(f"- [{name}]({filename}) — via WeChat\n")

    return filepath


# ---------------------------------------------------------------------------
# SAVE_MEMORY directive processing
# ---------------------------------------------------------------------------

SAVE_PATTERN = re.compile(
    r"\[SAVE_MEMORY:\s*([^\]]+\.md)\]\s*(.*?)\s*\[/SAVE_MEMORY\]",
    re.DOTALL,
)

def process_save_directives(text: str, memory_dir: str):
    """
    Find all [SAVE_MEMORY:…] directives in *text*, write them to disk,
    and return (cleaned_text, list_of_saved_filenames).
    """
    saved = []
    for match in SAVE_PATTERN.finditer(text):
        filename = match.group(1).strip()
        content = match.group(2).strip()
        if content and filename.endswith(".md"):
            save_memory_file(memory_dir, filename, content)
            log.info("Saved %s", filename)
            saved.append(filename)

    clean = SAVE_PATTERN.sub("", text).strip()
    return clean, saved


def build_system_prompt(memory_text: str) -> str:
    """Build the system message injected into every LLM request."""
    return (
        "You are connected to the user's WeChat via a local memory bridge.\n\n"
        "Below is the content of the user's local memory files (notes, preferences, "
        "project info, progress):\n\n"
        f"{memory_text}\n\n"
        "---\n"
        "### Saving to local memory\n"
        "When the user says \"remember\", \"save\", \"record\", or asks you to store "
        "information, include the following directive in your response so the bridge "
        "writes it to a local file:\n\n"
        "[SAVE_MEMORY: file-name.md]\n"
        "content to save\n"
        "[/SAVE_MEMORY]\n\n"
        "Rules:\n"
        "- Use lowercase kebab-case for filenames (e.g. `my-note.md`).\n"
        "- The directive is hidden from the user — they only see your natural reply.\n"
        "- Always write to a file even if you could remember it in-context, because "
        "the conversation context is ephemeral.\n"
        "- After saving, tell the user you've saved it."
    )


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class MemoryProxyHandler(http.server.BaseHTTPRequestHandler):
    """OpenAI-compatible proxy that injects and saves memory."""

    # Shared across instances so we only parse args once
    memory_dir: str = ""
    llm_endpoint: str = ""

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    def do_OPTIONS(self):
        self._cors_headers()
        self.send_response(200)
        self.end_headers()

    # ------------------------------------------------------------------
    # POST /chat/completions
    # ------------------------------------------------------------------
    def do_POST(self):
        body = self._read_body()
        if body is None:
            return self._reply(400, {"error": "cannot read request body"})

        try:
            req = json.loads(body)
        except json.JSONDecodeError:
            return self._reply(400, {"error": "invalid json"})

        # Extract API key from the incoming Authorization header
        api_key = self._extract_api_key()

        # --------------------------------------------------------------
        # 1. Read local memory & inject system prompt
        # --------------------------------------------------------------
        memory_text = load_memory_files(self.memory_dir)
        messages = req.get("messages", [])
        system_msg = {"role": "system", "content": build_system_prompt(memory_text)}

        # Replace *all* existing system messages, or prepend one
        orig_system = [m for m in messages if m.get("role") == "system"]
        if orig_system:
            # Rebuild the prompt with the original system content as context
            orig_text = "\n".join(m.get("content", "") for m in orig_system)
            system_msg["content"] += (
                "\n\nThe user's original system instructions:\n" + orig_text
            )
        messages = [m for m in messages if m.get("role") != "system"]
        messages.insert(0, system_msg)

        # If the latest user message contains save keywords, append a hint
        for i in range(len(messages) - 1, -1, -1):
            m = messages[i]
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                if any(kw in m["content"] for kw in ("记住", "记录", "保存", "记得",
                                                      "remember", "save", "record")):
                    m["content"] += (
                        "\n\n(Remember to use the [SAVE_MEMORY: …] directive so the "
                        "bridge persists this to a local file.)"
                    )
                break

        req["messages"] = messages

        # --------------------------------------------------------------
        # 2. Forward to the real LLM API
        # --------------------------------------------------------------
        try:
            resp = self._forward(req, api_key)
        except Exception as exc:
            log.error("Forward error: %s", exc)
            return self._reply(502, {"error": str(exc)})

        # --------------------------------------------------------------
        # 3. Intercept SAVE_MEMORY directives in the response
        # --------------------------------------------------------------
        choices = resp.get("choices", [])
        if choices and "message" in choices[0]:
            raw_content = choices[0]["message"].get("content", "")
            cleaned, saved = process_save_directives(raw_content, self.memory_dir)
            if saved:
                choices[0]["message"]["content"] = cleaned
                log.info("Processed %d save directive(s): %s", len(saved), saved)

        self._reply(200, resp)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _read_body(self) -> bytes | None:
        cl = int(self.headers.get("Content-Length", 0))
        if cl == 0:
            return None
        return self.rfile.read(cl)

    def _extract_api_key(self) -> str:
        auth = self.headers.get("Authorization", "")
        return auth.replace("Bearer ", "").strip() if auth else ""

    def _forward(self, payload: dict, api_key: str) -> dict:
        """POST payload to the real LLM endpoint."""
        allowed_keys = {
            "model", "messages", "temperature", "max_tokens",
            "top_p", "frequency_penalty", "presence_penalty",
            "stream", "stop",
        }
        clean = {k: v for k, v in payload.items() if k in allowed_keys}
        data = json.dumps(clean, ensure_ascii=False).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        req = urllib.request.Request(
            self.llm_endpoint, data=data, headers=headers, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            err = exc.read().decode("utf-8", errors="replace")
            log.error("LLM API error %s: %s", exc.code, err[:300])
            raise RuntimeError(f"LLM API returned {exc.code}") from exc

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------
    def _reply(self, status: int, data: dict):
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers", "Content-Type, Authorization"
        )

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.client_address[0], fmt % args)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Claude ↔ WeChat Memory Proxy",
    )
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Listen port (default {DEFAULT_PORT})",
    )
    parser.add_argument(
        "--memory-dir",
        default=DEFAULT_MEMORY_DIR,
        help=f"Directory with .md memory files (default {DEFAULT_MEMORY_DIR})",
    )
    parser.add_argument(
        "--llm-endpoint",
        default=DEFAULT_LLM_ENDPOINT,
        help=f"LLM API endpoint to forward to (default {DEFAULT_LLM_ENDPOINT})",
    )
    args = parser.parse_args()

    MemoryProxyHandler.memory_dir = os.path.abspath(args.memory_dir)
    MemoryProxyHandler.llm_endpoint = args.llm_endpoint

    server = http.server.HTTPServer(
        ("127.0.0.1", args.port), MemoryProxyHandler,
    )
    log.info("Starting on :%d  memory=%s  llm=%s",
             args.port, MemoryProxyHandler.memory_dir, args.llm_endpoint)
    log.info("Send POST / with OpenAI-compatible chat payload")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down")
        server.shutdown()


if __name__ == "__main__":
    main()
