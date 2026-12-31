---
title: "go-joplin: MCP server, write permissions and semantic search"
date: 2026-03-23T22:00:00-07:00
draft: false
tags: ["ai", "mcp", "joplin", "golang", "rag"]
categories: ["Projects"]
summary: "go-joplin now has an MCP server with 13 tools, search by meaning, and a write policy: AI agents can read my Joplin notes but change only what I allow."
keyDesign: "Agents can't write until I say so"
---

I wanted AI agents to work with my [Joplin](https://joplinapp.org/) notes, without trusting them to change whatever they like. A month ago I wrote about [go-joplin](/blog/go-joplin/), a Go server that puts those notes on the network. Now agents can connect to it.

By default an agent can read notes and change nothing. I open individual folders and tags for writing, and the agent can ask what it's allowed to do before it tries. Search also works by meaning now, and lists of notes are roughly 70-80% smaller, which leaves the model more room to work.

{{< figure src="featured.png" alt="go-joplin logo: a blue gopher with round glasses writing in a spiral notebook" href="featured.png" target="_blank" nozoom=true >}}

## Any MCP client can connect

MCP (Model Context Protocol) is a standard way for an AI agent to use outside tools. A server offers a list of tools, and the agent calls the ones it needs. go-joplin offers 13:

| Area | Tools |
|---|---|
| Notes | `list_notes`, `get_note`, `create_note`, `update_note`, `search_notes` |
| Folders | `list_folders`, `get_folder`, `create_folder` |
| Tags | `list_tags`, `get_note_tags` |
| Attachments | `list_resources` |
| Server | `trigger_sync`, `get_capabilities` |

They're served at `/mcp`, on the same port as the web clipper API and behind the same key, sent as a Bearer token. The connection uses SSE (Server-Sent Events), an HTTP response that stays open so the server can keep sending. Claude Desktop, Cursor and custom agents can connect if they speak MCP over SSE.

Long-lived connections have a catch. Reverse proxies and load balancers close them after 30-60 seconds of silence, and a long agent session breaks without an error. go-joplin sends a small keep-alive message every 20 seconds to prevent that.

## Agents can't write until I say so

This is what I wanted most before connecting an agent with write access. All writes are denied, except the ones these settings allow:

```bash
GOJOPLIN_MCP_ALLOW_FOLDERS=work,inbox   # only these folders are writable
GOJOPLIN_MCP_ALLOW_TAGS=ai-generated    # only this tag can be applied
GOJOPLIN_MCP_ALLOW_CREATE_TAG=false     # agents cannot create new tags
GOJOPLIN_MCP_ALLOW_CREATE_FOLDER=false  # agents cannot create new folders
```

For folders and tags, `*` allows all of them. The same policy covers the web clipper API, so clipping a page into a folder that isn't on the list is refused too.

An agent can read the current policy with the `get_capabilities` tool, or from the MCP resource `joplingo://capabilities`. It knows what it can do before it attempts a write.

## Search finds notes by meaning

Keyword search on notes is frustrating. You write a note about "Kubernetes node pressure eviction" and later search for "pod OOMKilled troubleshooting". The two share no words, but they're about the same problem.

The fix is embeddings. An embedding model turns a piece of text into a list of numbers, and texts with similar meanings get similar numbers. go-joplin does this for every note, then compares your search with the results. This kind of lookup is the first half of RAG (retrieval-augmented generation), where a model answers from documents it has looked up.

It's off by default, and `search_notes` uses Joplin's keyword search. To turn it on, set `GOJOPLIN_RAG_ENABLED=true` and point it at an embedding service that speaks the OpenAI format: LocalAI, Ollama, vLLM or OpenAI itself. If that service can't be reached, search falls back to keywords.

The index stays on your machine, in a local database that uses [sqlite-vec](https://github.com/asg017/sqlite-vec). The text of your notes does go to the embedding service, so where that service runs decides who sees it. With a local model, search is local and free.

Notes are indexed at startup, by as many workers as you configure. Progress goes to the log, so you can see it working rather than guess whether it hung.

## Smaller answers leave the model more room

A language model can only consider a limited amount of text at once, its context window. Tool descriptions and tool results use up the same space as the conversation. Two changes cut that use.

**Lists no longer include everything.** Listing notes used to return each note's full text, plus encryption and sync details. Now `list_notes` and `search_notes` return only this for each note:

```
{id, title, parent_id, is_todo, updated_time}
```

Folders, tags and attachments got the same treatment, for responses roughly 70-80% smaller. When the agent needs the text, it calls `get_note`.

**Agents only see the tools they need.** The model receives every tool's description on every call. An agent that only captures notes can do without most of them:

```bash
GOJOPLIN_MCP_ENABLED_TOOLS=create_note,list_folders,list_tags
```

## It runs without the Joplin desktop app

The first version read its settings from Joplin's own file, which a container or a virtual machine doesn't have. go-joplin now accepts a YAML file as well:

```yaml
# from config.yaml.example
sync:
  target: 8   # S3
  s3:
    bucket: "notes"
    url: "https://s3.example.com"
    region: "us-west-2"
api:
  token: "${GOJOPLIN_API_TOKEN}"
```

The file holds the structure and the secrets stay in environment variables. Pass it with `--config config.yaml` or `GOJOPLIN_CONFIG_PATH`. A path ending in `.yaml` or `.yml` is read as YAML, and anything else as Joplin's JSON.

## You can see what it's doing

go-joplin sends OpenTelemetry traces, which record how long each step of a request took, including sync and encryption. It also publishes Prometheus metrics on a separate port, 9091 by default. The `http_request_duration_seconds` metric splits response times by method and route, and `docs/prometheus-recording-rules.yaml` has example rules for p50, p95 and p99 latency.

Next come more options for embedding models and tighter handling of Joplin Server logins. The code is at [github.com/jescarri/go-joplin](https://github.com/jescarri/go-joplin/tree/main).
