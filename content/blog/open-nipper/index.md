---
title: "Open-Nipper: a WhatsApp AI agent that runs on local models"
date: 2026-03-29
draft: false
tags: ["ai", "golang", "localai", "kubernetes", "mcp", "whatsapp", "agents", "rabbitmq"]
categories: ["Projects"]
summary: "A Go agent gateway for my homelab that loads only the tools each message needs, which cuts tool overhead by about 65% for local AI models."
keyDesign: "Load only the tools a message needs"
---

I wanted an AI assistant I could message on WhatsApp, running on my own hardware with my own models. The platform I tried filled the model's input with instructions before I had asked for anything, and the answers fell apart.

Open-Nipper is the one I built instead. It's written in Go, runs on my home Kubernetes cluster, and controls things like my lights and my notes. The part I'm most proud of is that it loads only the tools each message needs. In my setup, that cuts the tool overhead from about 12,300 tokens per request to about 4,300.

{{< figure src="featured.png" alt="Open-Nipper logo: a gopher with crab claws, the left half a blue cartoon and the right half a chrome robot" href="featured.png" target="_blank" nozoom=true >}}

## Too much context makes a local model worse

A language model reads its whole input again on every request, up to a limit called the context window. The size is counted in tokens, which are short pieces of words. That input includes:

- the system prompt, with the standing instructions
- a description of every tool the model may call
- the conversation so far
- the new message

The tools come through MCP (Model Context Protocol), a standard way for an agent to use outside services. I have Home Assistant (20 tools), [Joplin](/blog/go-joplin-mcp/) (13) and Google Workspace (10). Their descriptions took about 12,000 tokens before the first word of conversation, and detailed instructions added about 2,000 more.

My main local model, GPTOSS-120B, has a window of 131,000 tokens, so that should fit easily. In practice, on my hardware, quality dropped long before the hard limit. I started calling that region the Dumb Zone: garbled text, invalid tool calls, invented functions, and internal markers like `<|channel|>` leaking into replies. Qwen3 got worse as its window filled, too.

The failures weren't consistent, which made them painful to debug. A request would work, and then the next would retry a tool call eight times because the model kept writing invalid JSON. Sometimes it answered in the wrong language. I had to log everything to see what was going on.

## Load only the tools a message needs

The biggest improvement came from not sending every tool every time. Open-Nipper picks the tools for each message before the model sees it. Take "check my plants":

1. The word "plant" activates a skill called `plant-care`, which says it needs one Home Assistant tool, `GetLiveContext`.
2. The rest of the message is compared with the MCP tool descriptions. Nothing else matches.
3. The model gets 14 tools: the 13 built-in ones, such as web search and weather, plus `GetLiveContext`. Without this step it would get 56.

If the message is "tell me a joke", no MCP tools are loaded at all. These are the approximate token counts for my setup:

| Sent with each request | Every tool | Matching tools only |
|---|---|---|
| Tool descriptions | 12,000 | 3,500 |
| Tool list in the system prompt | 300 | 800 |
| Total | 12,300 | 4,300 |

The second row grows because the model still gets a one-line summary of the tools that weren't loaded. If it needs one of them, it can look it up with a built-in tool called `search_tools`.

## Matching words isn't enough in two languages

By default, a tool matches if words from its name or description appear in the message. That's fast and needs nothing else running. It also fails on "enciende la luz" (turn on the light), because Home Assistant describes its tool in English: "Turns on a device".

For that, Open-Nipper can use embeddings. An embedding model turns text into a list of numbers, and texts with similar meanings get similar numbers, even across languages. The results are blended with the word matches. If the embedding service is down, word matching carries on alone.

A small test tool in the repo checks how well this works. With the `embeddinggemma:300m` model and a cutoff of 0.30, "enciende la luz" scored like this:

| Tool | Similarity |
|---|---|
| `HassLightSet` | 0.44 |
| `HassTurnOff` | 0.41 |
| `HassTurnOn` | 0.35 |
| `GetLiveContext` | 0.32 |

The two tools that can turn on a light both pass the cutoff. So do two others, and the model makes the final choice. In the documented run, 19 of 20 test phrases passed.

## Skills add instructions the same way

A skill teaches the agent how to do one job. It's a folder with two files: `SKILL.md` has the detailed instructions, and `config.yaml` says when to use it. This is the one for plants:

```yaml
# skills/plant-care/config.yaml
name: "plant-care"
keywords: ["plant", "soil", "moisture", "water", "garden"]
mcp_tools: ["GetLiveContext"]
prompt_hint: |
  Check soil moisture via Home Assistant MCP tools.
  Steps: 1) GetLiveContext 2) get_weather 3) Sensor <= 30 = needs water.
```

When a keyword matches, the tools in `mcp_tools` are loaded and the short `prompt_hint` goes into the system prompt. Adding a skill takes no code, only a new folder and a restart.

Before this, every request carried the full `SKILL.md` of every skill, about 2,500 characters each. A hint is about 400. For eight skills, that's roughly 20,000 characters against 3,200.

I also cut the system prompt itself by about 70%. The WhatsApp formatting rules went from 28 lines to 3, because code now fixes any formatting the model gets wrong.

## Why I didn't use OpenClaw

[OpenClaw](https://github.com/openclaw/openclaw) is impressive. It's polished, it has a big feature set and a large community. If you want everything included, it might be exactly what you need. It wasn't what I wanted, for four reasons:

- **Dependencies:** it brings Node.js, npm modules and several Python packages. Each one is something that can break, and something I'd have to trust. I wanted to audit exactly what was running.
- **Memory:** my cluster doesn't have unlimited RAM. A Go program that idles at about 25 MB interests me more than a Node.js process at 200 MB.
- **Wasted context:** with my local model, every request arrived loaded with the full tool catalog, standard instructions and conversation history.
- **Curiosity:** I wanted to know what an AI agent is at the plumbing level, and the only way to really understand it is to build it.

When I started, there were no serious alternatives in Go. A few appeared a couple of weeks after my first working version. By then I had momentum and a much better idea of what I needed.

## The gateway handles messages, the agent runs the model

Open-Nipper is split into two programs. The gateway handles messages, and the agents handle AI. In this diagram, follow a message from the left to an agent, then back through the gateway to the user.

```
Channels                 Gateway                    Agents
---------           ------------------           ----------
WhatsApp  --+       | Webhook/Adapter |       +-- Agent A (alice)
Slack     --+       | -> Router       |       +-- Agent B (bob)
MQTT      --+------>| -> RabbitMQ pub |------>+-- Agent C (carol)
RabbitMQ  --+       |                 |       |
Cron      --+       | Event consumer  |<------+
                    | -> Dispatcher   |
                    | -> Adapter      |------> Response to user
                    +-----------------+
```

**The gateway only delivers messages.** It checks a message's signature, matches the phone number to a user, and checks that the user is allowed in. Then it puts the message in that user's queue. It knows nothing about AI, tools or conversations.

WhatsApp messages reach the gateway through [Wuzapi](https://github.com/asternic/wuzapi), which puts a web API on top of WhatsApp Web.

**Each user gets their own agent.** The agent takes one message at a time from its queue, loads the conversation, and runs the model. The model can ask for a tool, read the result and ask for another, until it has an answer. [Eino](https://github.com/cloudwego/eino), ByteDance's Go library for AI applications, provides that loop.

RabbitMQ, a message broker, holds the queues between the two. If an agent crashes, its messages wait until it comes back. If I want to point Alice at a different model, I change her agent's settings and restart it, and the gateway doesn't change.

Messages are plain JSON, so an agent can be written in any language that can talk to RabbitMQ. Mine is in Go, and one binary contains both programs.

## The model is the slow part

OpenTelemetry records how long each step takes. This is one request to turn off a light. The long bars are the model, and the tool calls are the tiny marks between them.

{{< figure src="tracing.png" alt="Trace of one agent request lasting 59.9 seconds: three model calls of 24.01, 26.57 and 7.10 seconds, separated by two tool calls of 27.40 and 37.67 milliseconds" caption="Turning off a light: 59.9 seconds, of which the model took 57.7." href="tracing.png" target="_blank" nozoom=true >}}

Almost a minute for a light switch. The two tool calls took 65 ms together, and the three model calls took nearly all the rest. This request had 27 tools loaded.

## Voice messages become text first

You can also send a voice note. The gateway passes along a link to the audio, and the agent program handles it before the model runs:

1. Download the audio.
2. Send it to a Whisper speech recognition server.
3. Use the transcription as the text of the message.

The model never knows the message started as audio. On a busy morning commute, that's useful. Audio is the only type handled this way so far, but the code is built so that other media can be added.

## Commands run in a separate container

The agent can run shell commands: install packages, scan the network, query APIs. That's the point, but they should run in a container, isolated from the rest of the machine, and not on the host itself.

When the agent needs to run something, it asks the host's Docker service to start a sandbox container next to its own. This is called Docker-out-of-Docker:

```
+---------------------------------------------+
|  Host                                       |
|                                             |
|  docker daemon                              |
|    +-- agent container (has docker CLI)     |
|    |     +-- /var/run/docker.sock (mount)   |
|    +-- nipper-sandbox-xxxx                  |
|    +-- stdio-mcp-yyyy                       |
+---------------------------------------------+
```

It's simpler than running a second Docker inside the first, but it has a cost. Access to `docker.sock` is equivalent to root access on the host. For production, the project's README suggests a proxy that limits which Docker calls the agent can make.

The sandbox is more limited. It starts with memory and CPU limits, `no-new-privileges`, and by default a read-only root filesystem. All Linux capabilities (the separate pieces of root's power) are dropped, except five that the `apt` package manager needs. Some network scans need one more, `NET_RAW`, which has to be granted in the settings.

With networking turned on, the sandbox can reach my local network and the internet. A blocklist refuses the most destructive commands, such as `mkfs` and `shutdown`.

One detail cost me a few hours. The host's Docker service starts the sandbox, so it looks for shared folders on the host and not inside the agent's container. The skills folder has to be at the same absolute path in both places.

## RabbitMQ was a mistake

It works, and it's efficient. But it's yet another system I have to run on the cluster, with its own storage, monitoring and occasional restarts. Every time I set up a new machine, RabbitMQ is one more thing to install.

If I started today, agents would connect straight to the gateway over WebSocket, a connection that stays open in both directions. The messages would stay the same, with two programs to run instead of three.

I'd lose the messages RabbitMQ keeps safe while an agent is down, and its protection against overload. For a personal assistant with one to three users, that's acceptable. For thousands of users, RabbitMQ's guarantees would matter more.

That replacement is on the list, along with:

- Sandboxes that run as Kubernetes pods, so nothing needs access to the Docker socket.
- Spoken replies to voice messages, possibly with a cloned voice so the agent always sounds the same.
- Conversations stored in a database. They're local files today.

The code is at [github.com/jescarri/open-nipper](https://github.com/jescarri/open-nipper).
