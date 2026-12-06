#!/bin/bash
# idempotent: bring up local Ollama and the Z-RB queue after any restart
curl -sf localhost:11434/api/version >/dev/null || (OLLAMA_MODELS=/opt/ollama/models OLLAMA_HOST=127.0.0.1:11434 setsid nohup /opt/ollama/bin/ollama serve >> /opt/zrb/ollama.log 2>&1 < /dev/null &)
pgrep -f queue2.sh >/dev/null || (cd /opt/zrb && setsid nohup ./queue2.sh >> queue.out 2>&1 < /dev/null &)
pgrep -f checkpoint.sh >/dev/null || (cd /opt/zrb && setsid nohup ./checkpoint.sh >> checkpoint.out 2>&1 < /dev/null &)
