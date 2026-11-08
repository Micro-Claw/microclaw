# Using Microclaw with a local model

This page covers running Microclaw against a large language model served on
the same computer or on another machine on your local network, instead of the
Anthropic API. The examples use Qwen 3.8 served by llama.cpp, which
has been extensively tested, but other OpenAI-compatible servers should
also work.

## 1. Preparation

### Serve a local model and check it works

Microclaw talks to the model through an **OpenAI-compatible chat API**
(`/v1/chat/completions`). That API is provided by the program that
serves the model, not by the model itself: llama.cpp's `llama-server`,
Ollama, LM Studio, vLLM and Strata all provide one. Our testing has
been with Qwen models served by llama.cpp, with one model served by
Strata (see §6); other models and serving programs should work, but
have not been tested.

llama.cpp can be downloaded from
[GitHub](https://github.com/ggml-org/llama.cpp), and a wide range of models
are available from [Hugging Face](https://huggingface.co/). We ran it from a
shell in the folder holding the model file, with this command line:

``` sh
llama-server.exe -m Qwen3.8-27B-UD-Q4_K_XL.gguf --host 0.0.0.0 --port 8080 --jinja -c 131072 -np 1 -fa on --cache-type-k q8_0 --cache-type-v q8_0 --api-key testkey
```

What each part is for. The first three name the model file and the address
and port the server listens on; `0.0.0.0` means every active network
connection. Beware: that is a security risk, because anyone who can reach the
machine can use the model, which is what `--api-key` guards against.
`--jinja` and `-c` are needed for Microclaw to work properly. The remaining
options tune the server's memory use, which can make room for a larger
context on a given model and GPU.

| flag | why |
|---|---|
| `-m Qwen3.8-27B-UD-Q4_K_XL.gguf` | The model file. This is a 4-bit quantised Qwen 3.8, small enough to fit entirely on a 24 GB GPU; choose a different file to run a different model. |
| `--host` | `0.0.0.0` listens on every network interface, so other computers can reach the server. If Microclaw runs on the **same** computer, use `127.0.0.1` instead, so only local programs can connect. |
| `--port 8080` | The port Microclaw connects to; it must match the port in `MICROCLAW_LLM_BASE_URL` (§2). |
| `--jinja` | Uses the model's own chat template. Without it the model cannot make proper tool calls, so it chats but never operates the microscope. |
| `-c 131072` | The context size, in tokens. Microclaw's instructions and tool descriptions take about 34,000 tokens before any conversation, so a small context leaves little room; 131,072 leaves about 85,000 for the conversation. |
| `-np 1` | One request slot, so the whole context serves Microclaw's single conversation. |
| `-fa on --cache-type-k q8_0 --cache-type-v q8_0` | Flash attention and a compressed context cache, which roughly halves the cache's memory. This is what let a 131,072-token context fit on a 24 GB card with about 3 GB to spare. |
| `--api-key` | A password for the server. **Always set one when using `--host 0.0.0.0`**, or anyone on your network can use your model. Choose something sensible, not `testkey`; you will need the same key when connecting from Microclaw. |

When serving to other computers, Windows may ask whether to let `llama-server`
through the firewall; allow it on your private or domain network,
otherwise other computers will not be able to connect and use the model.

Test the server by opening a web browser at `http://127.0.0.1:8080` on the
model's computer (or `http://<that computer's name>:8080` from another one).
You should see llama.cpp's own chat page; type a simple question and check it
answers.

### Install Microclaw and check it reaches Micro-Manager

Install Microclaw as described in [Installing on
Windows](install-windows.md); on other operating systems, see
[Developing Microclaw](development.md) for a source install. The Windows
installer checks that Micro-Manager's bridge answers, so a completed install
has already confirmed that Microclaw can reach the microscope; after a source
install, `microclaw check-bridge` does the same check.

## 2. Settings Microclaw needs

Three environment variables tell Microclaw to use the local model and
how to connect to it:

| variable | what it does |
|---|---|
| `MICROCLAW_LLM_BASE_URL` | Where the model server is, e.g. `http://LLM.host:8080`, where `LLM.host` is the name or IP address of the model's computer (`localhost` if the model runs on the same computer as Microclaw). Setting it switches Microclaw to the local model; leaving it unset uses the Anthropic API. The command-line option `--llm-base-url` does the same for one launch. |
| `MICROCLAW_LLM_API_KEY` | The server's `--api-key`. Optional here: you can instead enter the key with the **key** chip at the top of the browser page, which can also save it for later sessions. |
| `MICROCLAW_LLM_REASONING_EFFORT` | The reasoning level to start with: `low`, `medium` or `high` (Qwen's template calls its highest level `xhigh`). Unset or empty means the model's own default. It can be changed during a session in the browser. |

Set them once as **user environment variables**, so that the desktop icon
picks them up and they survive reinstalling Microclaw. In PowerShell:

```powershell
[Environment]::SetEnvironmentVariable('MICROCLAW_LLM_BASE_URL', 'http://LLM.host:8080', 'User')
[Environment]::SetEnvironmentVariable('MICROCLAW_LLM_REASONING_EFFORT', 'medium', 'User')
```

They apply to programs started afterwards. To remove one, set it to `$null`.

Do not add them to `updater-launcher.ps1` in the install folder: the installer
replaces that file on every install and reinstall, and your additions would be
lost without warning.

To set them for one launch from a PowerShell window instead:

```powershell
$env:MICROCLAW_LLM_BASE_URL = 'http://LLM.host:8080'
$env:MICROCLAW_LLM_REASONING_EFFORT = 'medium'
```

## 3. Startup

Power up the microscope hardware, start Micro-Manager with its usual
configuration, then start Microclaw. On startup it prints a line such as

```
[microclaw] Local context budget: n_ctx=131072, fixed=33864, high=84920, low=63690, reasoning_effort=medium
```

which confirms the server's context size, how much of it Microclaw's fixed
instructions take, the conversation budget, and the reasoning level in force.

If you did not set the key through the environment, enter it in the
browser. Until you do, a server started with `--api-key` refuses
Microclaw's questions, so the startup line says `provisional … probe
failures: … HTTP 401`; the context budget is read again as soon as the
key is entered. The browser's model button then names the model being
used, and the control beside it changes the reasoning level.

## 4. What to expect

- **The first reply of a session takes about 40 s or more** before anything
  appears, while the server reads Microclaw's instructions for the first time.
  Later steps reuse that work and start within a second or two. These times
  depend on the hardware.
- **Most of the waiting is the model thinking, not the microscope.** In
  sessions on a real microscope, the model's generation — mostly reasoning
  you do not see — took roughly 75–90 % of the time, and hardware and tool
  calls most of the rest.
- **The reasoning level is the main speed control.** On the same microscope
  tasks, `medium` was faster than the default (`xhigh` on Qwen) and `low`
  faster again (roughly 40 % less time than the default). However, the `low`
  setting may produce erroneous results: in one session the model reported an
  image as saved that it had never acquired, so we do not currently recommend
  `low` for real work. The first switch to a new level costs one slower reply,
  about 40 s plus the model's thinking, which the browser tells you before you
  send; switching back to a level already used this session is quick.
- **Long sessions are summarised automatically.** When the conversation nears
  the budget, Microclaw folds older turns into a summary and the browser says
  so, with an estimate of how long the next reply will take to rebuild.
- **A text-only model does not see images.** Where Microclaw would show the
  model a thumbnail, a text-only model instead receives a note that the image
  was omitted, and works from the numbers Microclaw reports (intensity, signal
  to noise, focus metric). Seeing images needs a vision model, served with its
  `--mmproj` file.

## 5. Troubleshooting

| what you see | likely cause and fix |
|---|---|
| "Local server … rejected its API key" | The key is not set or is wrong: enter it in the browser, or set `MICROCLAW_LLM_API_KEY`. |
| Microclaw cannot connect from another computer | The server was started without `--host 0.0.0.0`, the firewall on the model's computer is blocking port 8080, or the address or port in `MICROCLAW_LLM_BASE_URL` is wrong. |
| The model chats but never operates the microscope | `llama-server` was started without `--jinja`. |
| "Local server … context limit is N tokens; request uses M tokens" | A single very large tool result (a full hook log, say) did not fit. Ask for fewer entries, or start the server with a larger `-c` if memory allows. |
| The startup line says `provisional … probe failures: … 401` | The server needs its key; enter it in the browser and the budget is read again. |

## 6. Models tested so far

We tested on two machines running Windows 11: one with an RTX 3070 Ti (8 GB
of VRAM), and a workstation with an RTX A5000 (24 GB of VRAM) and 256 GB of
RAM. The smaller card needs much smaller models; the workstation ran the
larger ones.

| model | engine | GPU | comment |
|---|---|---|---|
| Qwen3.5-4B-GGUF:Q8_0 | llama.cpp | RTX 3070 Ti, 8 GB | Works, but often misses continued steps of processes. |
| Qwen3.6-27B-Q4_K_M.gguf | llama.cpp | RTX A5000, 24 GB | Works pretty well but can be slow. |
| Qwen3.8-27B-UD-Q4_K_XL.gguf | llama.cpp | RTX A5000, 24 GB | Works pretty well but can be slow. On our workstation, prompt processing ran at about 600–830 tokens/s and generation at 21–30 tokens/s. |
| Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S | Strata | RTX A5000, 24 GB | Significantly faster and pretty reliable responses. |

Qwen 3.8 Flash Next is a 125-billion-parameter mixture-of-experts model: only
a few of its experts are loaded onto the 24 GB card at once, which makes it
fast yet relatively capable.
