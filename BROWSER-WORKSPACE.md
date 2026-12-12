# Inkscape in a browser

[Customize this app: website, AI rules, skills and project notes](customize/README.md)

[Open your existing workspace](https://github.com/codespaces?repository_id=1493626210) · [Create another workspace](https://codespaces.new/bgrubbs1/inkscape/tree/browser-workspace?devcontainer_path=.devcontainer%2Fbrowser%2Fdevcontainer.json)

This branch adds a browser environment to the upstream source fork. It runs the native Inkscape application using the maintained [LinuxServer streaming image](https://docs.linuxserver.io/images/docker-inkscape/). It does not compile this source checkout. Optional Copilot integration is documented in [COPILOT-WORKSPACE.md](COPILOT-WORKSPACE.md); it uses a separate repository-owned MCP bridge. The image supplies its own packaged version of Inkscape. The `latest` image tag can change; check the version shown by the application when starting a new environment.

## Verified browser workflow

On December 12, 2026, a two-core Codespaces session opened the native editor, edited and saved a synthetic project, and downloaded its `.svg` file. The startup check returned HTTP 200, and saving the project left Git status clean. The session was stopped after testing. This is a basic editing and file-flow check, not certification of every format, plugin or feature.

## Open and edit

1. Open the existing-workspace link above and select this app. To make another environment, use the create link and keep `browser-workspace` selected. Choose **Inkscape in your browser + Copilot** if asked to select a dev container.
2. Check your remaining included Codespaces compute and storage and that no paid overages are enabled. Start with the smallest offered machine meeting 2 cores and 8 GB RAM. Creating the environment downloads the app image.
3. After startup, open **Ports**, confirm port **3000** is **Private**, and choose **Open in Browser**. GitHub signs you into the private HTTPS address. The app should also request opening its browser tab automatically.
4. In the app page, open the file panel to upload a file. Files are in `/workspace/.browser-projects`; use the application's normal **File > Open** and **Save As** commands there. Use the file panel to download saved files. This is remote editing, not an in-browser preview.
5. Stop the codespace after use. It does not provide permanent always-on website hosting.

The normal editor, layers/objects and file formats belong to the packaged native application. Browser keyboard shortcuts, plugins, peripherals and CPU rendering can differ from a local workstation. This does not add Box integration, concurrent document coauthoring or GPU rendering.

## Storage and privacy

Projects in `.browser-projects/` survive stopping/restarting this codespace, as does the named browser-profile volume. A container rebuild preserves the repository's workspace bind mount and named volume; deleting the codespace deletes its storage. Download backups before deletion. Each of the three app codespaces has its own files; transfer a file between them using download/upload.

The setup adds `/.browser-projects/` to this checkout's local Git exclude file. It never commits your uploads, settings or outputs. No documents or personal photos are included. User-selected uploads go to GitHub's Codespaces storage. Keep corporate files on their approved systems.

Only port 3000 is forwarded. GitHub's **Private** port visibility provides authentication and HTTPS; a VM-loopback-only port mapping, no Docker socket and no privileged mode are requested. The port is published only on the VM loopback interface for the Codespaces gateway. Do not change the forwarded port to Public: this desktop includes a terminal and file access. A standalone Docker deployment needs its own authenticated HTTPS reverse proxy and is not enabled by this configuration.

## Check startup

Inside the codespace terminal (Linux):

```bash
python3 .devcontainer/browser/check.py
```

This checks HTTP startup, not a complete visual editing session. Then create, save, reopen and download a small project to verify the browser input and file flow. If Inkscape is closed, use the session's application menu to reopen it, or restart the codespace.

Codespaces compute and storage use the account's included allowance. No payment method, credit activation, overage setting, prebuild or scheduled job is configured. The workstation CLI lacks the `codespace` scope. Use the existing signed-in GitHub browser to create the session. Included usage and a $0 Codespaces overage budget were verified in account settings on December 12, 2026; no billing setting was changed.

[Codespaces private ports](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace) · [Included usage](https://docs.github.com/en/codespaces/troubleshooting/troubleshooting-included-usage)

For the browser-first upstream integration, use [COPILOT-WORKSPACE.md](COPILOT-WORKSPACE.md). That page supersedes the older four-tool bridge instructions for this branch.
