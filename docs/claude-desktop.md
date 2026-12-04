# Using Microclaw from Claude Desktop

If you have a Claude subscription, you can drive the microscope from
**Claude Desktop** instead of Microclaw's own browser GUI. You need no Anthropic
API key, and that includes the first-time security setup. Desktop starts
Microclaw as a local MCP server and signs in with your Claude account. Microclaw
never sees your login.

> [!NOTE]
> This route is **experimental**, and it is tested only with Claude Desktop on
> Windows. The browser GUI (`microclaw serve`) is still the main route, and you
> need it for an API key or a [local model](local-llm-model.md). Both routes use
> the same tools, the same security bounds and the same confirmations.

## Connecting

`install.bat` registers Microclaw with Claude Desktop for you. If `claude` is on
your `PATH`, it registers Microclaw with Claude Code as well (user scope). There
is nothing to configure by hand.

1. Install Microclaw as described in [Installing on Windows](install-windows.md).
2. **Fully quit Claude Desktop and open it again.** Closing the window is not
   enough: quit it from the system tray. Desktop reads its server list only
   when it starts.
3. Open Micro-Manager with **Tools → Options → Run pycro-manager server on
   port 4827** ticked.
4. In Desktop's **Chat** tab, ask it to start Microclaw. The model calls
   `microclaw_start` first, which reads the microscope and loads Microclaw's
   instructions.

If Desktop was installed after Microclaw, or the registration was lost, run
this and then quit and reopen Desktop:

```
"%LOCALAPPDATA%\microclaw\env-a\Scripts\microclaw.exe" register-mcp
```

(Use `env-b` if `%LOCALAPPDATA%\microclaw\active-slot.txt` says `b`.) Add
`--remove` to unregister. Desktop may ask permission the first time it uses a
Microclaw tool. That is Desktop's own permission prompt, and it is not a
Microclaw confirmation.

## First-time setup in Desktop

If no security bounds exist yet, the installer offers browser setup, which
needs an API key or a local model. **If you only have a Claude subscription,**
close the installer window, then quit and reopen Claude Desktop and ask it in
Chat to set up Microclaw.

Until setup is done, Desktop gets **only the setup tools**. Hardware control and
acquisition are locked, just as in browser setup. The setup steps are the same
in both routes: move each axis to its safe endpoints in Micro-Manager, and
Microclaw reads the positions. It then shows the exact YAML and where it will
write it, in a card with **Approve** and **Decline** buttons. Only a click on
that card writes `%APPDATA%\microclaw\safety_config.yaml`, and the file is
written once. Setup never overwrites an existing file.

When the card reports that the bounds are saved, **fully quit and reopen Claude
Desktop**. The microscope tools appear only after that restart.

If a bounds file already exists but is invalid or unreviewed, setup can read
it but cannot write. Move the file aside and ask again. To change the bounds
after the microscope changes, do the same: move the file aside and run setup
again, in either route. Neither route can edit the bounds in place yet.

## Confirmations are cards in the chat

Some steps stop and ask before they run: anything irreversible, anything that
gives a dose, and any acquisition over a threshold. In Desktop, the question is
a card with **Approve** and **Decline** buttons. Only a person can answer it.
The model cannot see the card's buttons and cannot press them.

- **Use the Chat tab.** Desktop's Code tab and the Claude Code CLI cannot show
  cards securely, so Microclaw **declines** every confirmation there, with a
  reason that sends you to Chat. Everything that needs no confirmation still
  works there.
- **Each card is one decision.** There is no "allow for the rest of the
  session" in Desktop.
- **A card shows up as the result of the model's `microclaw_wait` call.** If
  the model says a card is waiting and you can't see one, ask it to call
  `microclaw_wait`. A card that does not appear within 60 seconds is declined,
  and so is one that waits too long for an answer. A job never waits on a card
  nobody can see.
- **Clicking does not start a new reply.** The chat stays quiet until your
  next message, so the model's last reply may still describe the card as
  pending.

## Long acquisitions

Desktop gives up on a single tool call after about two minutes, and an
acquisition can run for hours. So a long call becomes a **job**. It returns
after 100 s with a job id and its progress, and the model keeps calling
`microclaw_wait` until the job ends. `microclaw_jobs` lists the running job and
the last finished one, so a reply that went missing does not lose a job.

- **To stop**, press Desktop's Stop button while the model is waiting, or tell
  it "stop". Both work like **Stop after the current step** in the browser GUI.
  The stop is cooperative: Studio MDA aborts, other tools stop at the next round
  or tool boundary, and nothing shutters lasers or halts the stage. The result
  says which happened.
- **While a job runs**, any call that needs Micro-Manager is refused and names
  the job.
- **Don't quit Desktop while an acquisition is running.** Quitting kills the
  server, but Micro-Manager keeps running the events it was already given and
  may save all of them with nothing watching. Restoration and the final record
  do not run. When Microclaw next starts, it reports the last job from its
  records and asks you to count the frames before you run it again.

## Exporting a standalone script

Exporting works in Desktop too. Ask for the session to be exported, and
`export_session_script` writes the same standalone Pycro-Manager script that it
writes for the browser GUI (see
[Compiling a session](using-microclaw.md#compiling-a-session-to-a-standalone-script)).
If you export while a job is running, the script covers only the finished calls
and says so.

## What is different from the browser GUI

| | Browser GUI (`serve`) | Claude Desktop |
|---|---|---|
| Account | Anthropic API key, or a local model | Your Claude subscription, signed in to Desktop |
| Who runs the conversation | Microclaw | Claude Desktop |
| Confirmations | In the page; illumination and threshold confirmations can be granted for the session | Cards in Chat, one decision each; declined in the Code tab |
| History transcript | `*_microclaw_history.jsonl` in the working folder | Kept by Desktop. Microclaw writes only its confirmation and acquisition records, under `%LOCALAPPDATA%\microclaw\mcp` |
| Stop | **Stop after the current step** | Desktop's Stop button, or ask the model to stop |

**What leaves the machine** is the same as in
[Using Microclaw](using-microclaw.md#what-leaves-the-machine): your prompts,
every tool call and result, and preview thumbnails. Full-resolution frames are
never sent. The difference is that Desktop sends them under your Claude
account, and Microclaw opens no connection to the Anthropic API.

**Updates.** A server started by Desktop does not check for updates. Updates
are offered in the browser GUI (see
[Automatic updates](install-windows.md#automatic-updates)), or you can re-run
`install.bat`. Quit Claude Desktop before re-running `install.bat`, for the
same reason you close the browser GUI's console first: a running server keeps
the installed files locked.

There is no instrument lock, so Desktop and a running `serve`, or Desktop's Chat
and Code tabs, can reach the same microscope at once. That is no different from
opening two `serve` windows.
