# Security

Found a way to make Buddy leak something, or do something it shouldn't? Please tell me privately, not in a public issue:
open the [Security tab](https://github.com/Aduneer/orbuddy/security) and press **Report a vulnerability**. It stays private.

Useful to know:

- what someone could do with it, and what they'd need first (the same WiFi, a website you open, a message on Discord)
- the steps, as short as you can make them
- Windows or Mac, and when you downloaded Buddy

Please don't paste your own chats, `discord_token.txt`, `secrets.h` or `config.json`. If a log is needed, take out what's personal.

**Which version:** the [latest release](https://github.com/Aduneer/orbuddy/releases/latest) and `main`. Older ones don't get fixes, so please check there first.

## What counts

- a website, or another device on the network, reaching Buddy's pages, microphone, camera or files without being allowed to
- chats, recordings, passwords or tokens ending up somewhere the [Privacy](README.md#privacy) part doesn't mention
- Buddy pressing, typing or opening something without the yes it should have waited for
- something in a message, a web page or a file that makes it run code
- a download that's installed although it isn't the file it should be

## What doesn't

- the model saying things that are wrong, rude or odd: that's what small models do. An ordinary issue is fine
- the limits the [Privacy](README.md#privacy) part already names, like the ESP32's page being open to your own WiFi
- anything that needs someone to be at your unlocked computer already

A problem in the software Buddy downloads (llama.cpp, for example) is best reported to its makers. If Buddy makes it worse, tell me too.
