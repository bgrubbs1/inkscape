# Inkscape website controls

The live GitHub Pages homepage publishes from the **site-pages** branch at its root. The app/workspace branches also contain a `site/` source copy. Editing that source copy alone does not publish the live homepage.

| Control | Actual file |
|---|---|
| Live page HTML, inline appearance and destination attributes | [site-pages/index.html](https://github.com/bgrubbs1/inkscape/blob/site-pages/index.html) |
| Live redirect and Copilot popup behavior | [site-pages/entry.js](https://github.com/bgrubbs1/inkscape/blob/site-pages/entry.js) |
| Live connection-help page | [site-pages/start.html](https://github.com/bgrubbs1/inkscape/blob/site-pages/start.html) |
| App/workspace branch's site source copy | [site/](../../site/) |
| Entry-page generator used by publishing helpers | [tools/native_entry.py](../../tools/native_entry.py) |
| Copilot overlay behavior inside the streamed app | [web-ui/native-assistant.js](../../web-ui/native-assistant.js) |
| Copilot overlay appearance | [web-ui/native-assistant.css](../../web-ui/native-assistant.css) |
| Installation of the overlay into the runtime | [web-ui/install.py](../../web-ui/install.py) |

For a live homepage change, review and publish the intended files to `site-pages`; keep the source copy consistent when changing it. A source-template or generator edit needs its publishing step. Overlay edits need the runtime installation/rebuild step. No automatic source-to-Pages deployment workflow was present on the inspected workspace branches.

Changing website text does not change the native application's tools or Copilot's rules. Change repository instructions or the app skill for behavior; see [tools and connections](../tools/README.md) for capabilities. Keep the native app GUI as the main interface; a static entry page does not implement the app engine.
