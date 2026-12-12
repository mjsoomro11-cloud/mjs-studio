#!/bin/bash
cd "$(dirname "$0")"
echo "==============================================="
echo "  MJS Studio v7.21 - Muhammad Javaid Soomro"
echo "  Ready to use - no setup needed"
echo "==============================================="
PY=$(command -v python3.11 || command -v python3)
if [ -z "$PY" ]; then
  echo "Python 3 is needed. Install it free from python.org, then open this again."
  read -p "Press Enter to close"
  exit 1
fi
if [ ! -d .venv ]; then
  echo "First run: preparing the studio (one time, a few minutes)..."
  "$PY" -m venv .venv
fi
echo "Checking components..."
.venv/bin/pip install -q --prefer-binary "faster-whisper==1.2.1" "av>=14,<19" imageio-ffmpeg certifi edge-tts
echo "Opening MJS Studio in your browser..."
echo "Keep this window open while you work. Close it to stop the studio."
.venv/bin/python app.py
