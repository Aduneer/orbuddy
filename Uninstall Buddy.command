#!/bin/bash
# Takes Buddy off this Mac. It says what goes and asks first. Your notes (Documents/Buddy) stay.
HERE="$(cd "$(dirname "$0")" && pwd)"
B="$HOME/.buddy"
HUB="$HOME/.cache/huggingface/hub"
echo
echo "This removes Buddy from this Mac:"
echo "  - Buddy.app from your Applications"
echo "  - the models, voices and Python it downloaded: $B ($(du -sh "$B" 2>/dev/null | cut -f1))"
echo "  - its speech recognition: $HUB/models--Systran--faster-whisper-*"
echo "  - its packages, chats, settings and Discord token: $HERE/brain"
echo "  - what its window kept: $HOME/Library/WebKit, Caches and Preferences, com.orbuddy.window"
echo
echo "It keeps $HOME/Documents/Buddy (its notes about you, the diary, drawings),"
echo "and this folder itself, which you can drag to the Trash afterwards."
echo
if [ "$1" != "--yes" ]; then
  read -r -p "Remove it? Type yes: " a
  [ "$a" = yes ] || { echo "Nothing was removed."; exit 0; }
fi
pkill -f "$HERE/brain/.venv/bin/python" 2>/dev/null
pkill -f "$HOME/Applications/Buddy.app" 2>/dev/null
pkill -f "$B/" 2>/dev/null
sleep 2
rm -rf "$HOME/Applications/Buddy.app" "$B" "$HUB"/models--Systran--faster-whisper-{tiny.en,base.en,small}
(cd "$HERE/brain" && rm -rf .venv __pycache__ chats *.log *.log.1 config.json personalities.json discord_token.txt buddy.ico first.json dream.json live_memory.json live_times.json)
rm -rf "$HUB"/.locks/models--Systran--faster-whisper-{tiny.en,base.en,small} "$HOME"/Library/{WebKit,Caches,HTTPStorages}/com.orbuddy.window "$HOME/Library/Saved Application State/com.orbuddy.window.savedState"
defaults delete com.orbuddy.window >/dev/null 2>&1; rm -f "$HOME/Library/Preferences/com.orbuddy.window.plist"
for s in Microphone Camera ScreenCapture Accessibility; do tccutil reset $s com.orbuddy.buddy >/dev/null 2>&1; done
echo "Done. Buddy is gone; drag this folder to the Trash to finish."
