# Security

## Reporting a vulnerability

Report privately through GitHub's
[security advisory form](https://github.com/code-and-crypto/inkscape-mcp-server/security/advisories/new).
Please do not open a public issue for a vulnerability.

This is a small project maintained by one person, so there is no response-time
guarantee. Expect an acknowledgement within a week.

## Supported versions

The latest release on `main` is supported. Older tags are not patched.

## What this server does on your machine

Worth knowing before you run it:

- It launches the Inkscape binary found at `INKSCAPE_BIN`, on `PATH`, or in a standard
  install location, as a subprocess.
- It reads and writes the file paths given to it by the caller. It does not restrict
  those paths, so a caller can read or overwrite any file the user running the server
  can read or overwrite.
- `action_run` and `extension_run` pass caller-supplied strings to Inkscape as actions
  and bundled extension scripts.
- It makes no network requests.

Treat the MCP client as trusted. Do not expose this server to input you would not run
as yourself.
