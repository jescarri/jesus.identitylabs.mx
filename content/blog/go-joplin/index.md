---
title: "go-joplin: a Joplin Web Clipper server in Go"
date: 2026-02-26T00:00:00-08:00
draft: false
tags: ["ai", "mcp", "joplin", "golang"]
categories: ["Projects"]
summary: "A Joplin Web Clipper server in a single Go binary: it syncs notes with Joplin Server or S3 and gives AI agents a network API, without Node.js."
keyDesign: "It implements the web clipper API"
---

I keep my notes in [Joplin](https://joplinapp.org/), an open-source note-taking app, and I want AI agents to work with them. The existing connectors run as a local process next to the agent. They often need the Joplin app, or its command-line version, running too.

go-joplin is one Go program that does the job over the network. It keeps a synced copy of my notes and offers them over HTTP, so an agent on another machine can reach them. Joplin itself doesn't have to be running, and there's no Node.js to install.

{{< figure src="featured.png" alt="go-joplin logo: a blue gopher with round glasses writing in a spiral notebook" href="featured.png" target="_blank" nozoom=true >}}

## Why I built it

**AI agents need a network connection to my notes.** MCP (Model Context Protocol) is a standard way for an AI agent to use outside tools, such as a notes app. Existing Joplin MCP servers talk over stdio, which means the agent starts them as a local process. I wanted a small HTTP server that any agent can call, local or remote.

**I want fewer runtimes on my machine.** I prefer programs that ship as a single binary. With Go there's no Node.js or npm to install, and only one file to deploy.

## It implements the web clipper API

Joplin's web clipper is a browser extension that saves web pages as notes. It sends them to a small HTTP service, normally run by the Joplin desktop app. go-joplin implements that same API, on the same default port, 41184:

| Endpoint | What it's for |
|---|---|
| `/notes`, `/folders`, `/tags` | Read and change notes and how they're organized |
| `/resources` | Attachments |
| `/search` | Find notes |
| `/events` | See what changed |

## Notes stay in sync with Joplin

Joplin keeps devices in step through a sync target, a shared place where every device stores and fetches changes. go-joplin supports two of them, and the numbers are the ones Joplin uses in its settings:

| Sync target | Number | What it is |
|---|---|---|
| S3 | 8 | A storage bucket on AWS S3, MinIO, Backblaze B2 or anything compatible |
| Joplin Server | 9 | Joplin's own sync server, over HTTP |

In S3 it uses the same file layout as Joplin, so both can share a bucket. It also uses Joplin's existing end-to-end encryption, with no changes to the crypto model.

## Build it

You need Go 1.24 or later and a C compiler, because the SQLite library that stores the notes is written in C.

```bash
go build -o go-joplin .
```

Or install it into `$HOME/go/bin`:

```bash
go install .
```

## Point it at your Joplin settings

go-joplin reads the settings file of the Joplin desktop app, by default `~/.config/joplin-desktop/settings.json`. If you already sync with Joplin, most of the setup is done. To use a different file, set `GOJOPLIN_CONFIG_PATH`.

These are the settings it needs:

| Setting | Joplin Server | S3 |
|---|---|---|
| Location | `sync.9.path` (server URL) | `sync.8.path` (bucket), `sync.8.url` (endpoint), `sync.8.region` |
| Credentials | `sync.9.username`, `sync.9.password` | Joplin's settings, or `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` |
| Optional | | `sync.8.forcePathStyle`, for MinIO |

If the S3 credentials are in both places, the environment variables win. The clipper also needs `api.token`, which Joplin creates when you authorize its web clipper.

## Run it

This starts the HTTP server and syncs in the background:

```bash
export AWS_ACCESS_KEY_ID=your_key      # when using S3
export AWS_SECRET_ACCESS_KEY=your_secret
./go-joplin serve --api-key YOUR_JOPLIN_API_KEY
```

It listens on `localhost:41184`. `GOJOPLIN_PORT` changes the port, and `GOJOPLIN_LISTEN_HOST` lets other machines connect. Callers have to send the API key as a Bearer token.

Current versions refuse every write, including clipped pages, until you list the folders that can be changed. The [next post](/blog/go-joplin-mcp/) shows those settings, along with the MCP server that agents connect to.

Two more commands help with scripts and troubleshooting:

```bash
./go-joplin sync     # sync once and exit, no HTTP server
./go-joplin config   # print the settings it ended up with
```

## Where things are in the code

- `cmd/`: the commands (`serve`, `sync`, `config`)
- `internal/config`: loads and checks the Joplin settings
- `internal/store`: the SQLite database with notes, folders, tags, attachments and sync state
- `internal/sync`: the sync engine, for Joplin Server and S3
- `internal/s3`: the S3 client, built on AWS SDK v2
- `internal/clipper`: the web clipper HTTP API
- `internal/e2ee` and `internal/models`: encryption and shared data types

The code is at [github.com/jescarri/go-joplin](https://github.com/jescarri/go-joplin/tree/main).
