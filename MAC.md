# Buddy on a Mac

It needs a Mac with an Apple chip (M1 or newer), macOS 14 or newer, and about 8 GB of free space.
8 GB of memory is enough for the smaller model; close what you don't need meanwhile.

## Start

1. Open **Terminal** (Cmd and Space, type "terminal") and paste this. It puts Buddy into a folder called `orbuddy` in your home folder and starts it:

   ```
   mkdir -p ~/orbuddy && curl -fsSL https://github.com/Aduneer/orbuddy/archive/refs/heads/main.tar.gz | tar -xz --strip-components 1 -C ~/orbuddy && bash ~/orbuddy/"Start Buddy.command"
   ```

   Why not a download to double-click? macOS blocks apps that aren't signed with a paid Apple account. The line does the same without the
   fight, and you can read [what it starts](Start%20Buddy.command) first.

2. A window sets up what Buddy needs, then Buddy opens: two eyes in the menu bar, and a window that says hi.
3. Press the button that gets its model and voice (about 5.4 GB, with its ears).

macOS asks once for the microphone, when you first talk to it, and for the screen, when you first ask about it.
After allowing the screen, quit Buddy and open it again.

From then on, open **Buddy** from the Applications folder in your home folder.
If you move the `orbuddy` folder, run `Start Buddy.command` from its new place once more.

## Good to know

- The pet sits above the Dock. **⌃⌥B** (control, option, B) opens its small chat from anywhere, a right click has the rest.
- The Caramel voice and pictures are best with 16 GB of memory. On a base M2 Air with 8 GB, Caramel stutters, and a small picture takes about a
  minute (close what you don't need meanwhile). Everything else ran well there.
- Buddy is in your Launchpad, like any other app.
- Not on a Mac yet: typing into other apps and pressing their buttons, and noticing games.
  Opening apps, music, volume and locking the screen work.

## Update it

Quit Buddy (the eyes in the menu bar, Quit) and paste the same line again. Your chats and settings stay.

## Remove it

```
bash ~/orbuddy/"Uninstall Buddy.command"
```

It says what goes and asks first. Your own Python and your notes in `Documents/Buddy` stay. Then drag the folder to the Trash.

## If something's wrong

**The desk buddy can't be reached**, but your phone finds it: macOS may be blocking it. Open System Settings, Privacy & Security,
Local Network, and switch on **Python** (that's Buddy) and your browser. Then quit Buddy and open it again; if that doesn't help, restart the Mac.

**Anything else:**

`brain.log` and `engine.log` in `orbuddy/brain` say what happened (`start.log` if it didn't open at all). They have parts of your chats in them.
