# Customize Inkscape

Start here to adjust this application's site, Copilot guidance and workflows. These files belong to this app's repository.

| I want to change… | Open this |
|---|---|
| The live homepage, buttons or redirect | [Website controls](site/README.md) |
| Rules Copilot follows in this repository | [Copilot instructions](../.github/copilot-instructions.md) |
| How Copilot performs a native edit | [Inkscape workflow skill](../.github/skills/inkscape-preserve-geometry/SKILL.md) |
| Project dimensions, units, style and output requirements | [Project brief template](projects/brief.template.md) |
| A reusable request to paste into chat | [Example request](examples/edit-request.md) |
| Which MCP server, plug-in or runtime is connected | [Tools and connections](tools/README.md) |
| Local project notes that stay out of normal Git commits | [Ignored project notes](private/README.md) |

```text
customize/
  README.md                     This index
  site/README.md                Website files and publishing branch
  projects/brief.template.md     Blank project context
  examples/edit-request.md      Editable request example
  tools/README.md                Connections and capability controls
  private/                      Ignored notes, except README and .gitignore
.github/
  copilot-instructions.md        Repository rules
  skills/inkscape-preserve-geometry/SKILL.md
```

Edit the existing rules rather than making a second conflicting rules file. For a repeatable workflow, edit the skill. For a one-time project requirement, attach a brief or state it in chat. Rules guide behavior; tool permissions and the runtime govern execution.

In VS Code, run **Chat: Open Customizations** and inspect Instructions or Skills. Start a fresh chat and check the included references and actual tool calls after changing guidance. Copilot project skills use `.github/skills/<name>/SKILL.md`; [supported locations](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference).

The `web-app` branch keeps AI features disabled by default. The `web-copilot` branch enables the official Copilot client. These folders do not enable an AI provider, change approval settings or configure cloud memory. Native projects normally belong in `/workspace/.browser-projects/`; save and back them up separately from source-code commits.

Copy only nonsensitive project context into a brief. Git-ignore is not encryption or an AI privacy boundary. Attaching ignored notes to chat can send their contents to the active AI service. Use normal tool approvals and verify the resulting native document or export.
