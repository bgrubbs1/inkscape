# Inkscape Browser Editor

Official personal Copilot integration for the independent client-side Inkscape application. The named photo import, native transform, editable SVG creation, actual window view, save/reopen and full browser reload persistence tests passed; see `native/verification/browser-status.json` in the repository.

Usage: install the included VSIX in the official VS Code browser editor, run **Inkscape: Open Browser Editor**, then select **Connect Copilot** in the app. Start a new chat after connecting. Tools use the personal Copilot client and its normal confirmations. No provider API key is stored.

Eight tools inspect the document, view actual pixels, execute approved native actions, create checked SVG, list saved projects, save, open and import the attributed public sample. Projects remain in browser storage; export backups for important work. Installing the extension alone does not launch the application or sign into Copilot.
