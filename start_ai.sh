#!/usr/bin/env bash
set -euo pipefail
mkdir -p .models
if [ ! -s .models/reviewer.gguf ]; then
  curl --fail --location --retry 2 --max-time 300 https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/7c41481f57cb95916b40956ab2f0b139b296d974/Qwen3-8B-Q4_K_M.gguf -o .models/reviewer.tmp
  mv .models/reviewer.tmp .models/reviewer.gguf
fi
docker run -d --name reviewer --cpus=4 --memory=12g -p 127.0.0.1:8080:8080 -v "$PWD/.models:/models:ro" ghcr.io/ggml-org/llama.cpp:server -m /models/reviewer.gguf --alias retro-reviewer --host 0.0.0.0 --port 8080 -c 16384 -t 4 --parallel 1 --jinja --chat-template-kwargs '{"enable_thinking":false}'
for attempt in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8080/health; then exit 0; fi
  sleep 2
done
docker logs --tail 30 reviewer
exit 1
