# G.O.U.R.I.

**Global Operations & Unified Remote Intelligence** — a single-file terminal client for remotely controlling the status of an AlwaysData-hosted website.

Developer: **Pranav Krishna**
Version: **2.1.0**

---

## Overview

G.O.U.R.I. is an interactive command-line client that sends authenticated control requests to a website's backend API. It lets an operator switch the public-facing state of a site between four modes — **KILL**, **SECURE**, **RESTART**, and **RECOVER** — using a private PIN.

The tool stores its configuration and an operation history locally under the user's home directory. No data is transmitted anywhere except the target website you configure.

---

## Core Functionalities

### 1. Website Status Control
Send one of four operations to the configured target website:

| Operation | Effect |
|-----------|--------|
| **KILL**    | Put the site into the killed / maintenance state |
| **SECURE**  | Put the site into the locked state |
| **RESTART** | Mark the site as restarted |
| **RECOVER** | Restore the site to the recovered / normal state |

Each operation is confirmed via a panel before it is sent, and the server response is displayed afterwards.

### 2. PIN Authentication
Every operation requires a private PIN, entered through a secure prompt (input is hidden). Empty PINs are rejected and logged as failed attempts. The PIN is never written to disk.

### 3. Configurable Target Website
The target URL is entered once (must be a valid `https://` address) and saved to a local config file. On subsequent runs, you are asked whether to reuse the saved target or enter a new one. A **SETTINGS** menu option lets you clear the saved target at any time.

### 4. Operation History
Every attempt — successful or failed — is recorded locally with a timestamp, the operation name, the result, and the server's response message. The **HISTORY** menu option displays the 15 most recent entries in a table.

### 5. Persistent Local Storage
| File | Purpose | Permissions |
|------|---------|-------------|
| `~/.config/gouri/config.json`        | Saved target URL | `600` |
| `~/.local/state/gouri/history.jsonl` | Append-only operation log | `600` |

Both files are created with owner-only permissions.

### 6. Fast Mode
Set the `GOURI_FAST` environment variable to skip all terminal effects. Useful for scripting, slow terminals, or CI environments.

python3 -m pip install --user rich

```bash
export GOURI_FAST=1
