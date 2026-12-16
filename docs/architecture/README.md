# OmniBridge architecture atlas

Five historical diagrams describe the earlier research-preview architecture. The [current README](../../README.md#architecture) supersedes their Python SDK host and licensing annotations. Each has an editable Excalidraw document and a matching SVG preview for GitHub. The SVGs use the same layout and palette as the drawing source; they are static previews, not screenshots.

| Diagram | Editable source | Preview |
| --- | --- | --- |
| 01 · System architecture | [Excalidraw](01-system-architecture.excalidraw) | [SVG](01-system-architecture.svg) |
| 02 · SDK discovery & binding compiler | [Excalidraw](02-binding-pipeline.excalidraw) | [SVG](02-binding-pipeline.svg) |
| 03 · Capability routing & dispatch | [Excalidraw](03-capability-dispatch.excalidraw) | [SVG](03-capability-dispatch.svg) |
| 04 · Native runtime & ownership | [Excalidraw](04-native-runtime.excalidraw) | [SVG](04-native-runtime.svg) |
| 05 · CI & live validation lifecycle | [Excalidraw](05-validation-lifecycle.excalidraw) | [SVG](05-validation-lifecycle.svg) |

## Edit a drawing

Download the corresponding raw `.excalidraw` file, open [Excalidraw](https://excalidraw.com/), and import the file using its Open command. Boxes, text and arrows are editable elements. When changing a diagram, update the SVG preview in the same pull request and check legibility in the README.

## Reading the diagrams

- Teal: implemented components, which may be build- or fixture-verified rather than live-verified.
- Amber: live evidence pending or runtime target.
- Slate / dashed connectors: planned or unconnected integration.
- Neutral: evidence, trust or execution boundary.

Do not infer production integration from a connector between implemented components. Refer to the [evidence table in the project README](../../README.md#evidence-and-roadmap) for the actual verification stage. The diagrams describe the native execution architecture; some annotations retain historical verification scope. PR #10 subsequently proved live headless Cinema 4D native execution, mailbox, RPC, MCP and city persistence. PR #11 adds the isolated scene owner routing and generic MCP interface; refer to the updated README for current evidence. The system and validation diagrams reflect the Cinema 4D-only scope. The [agent execution roadmap](../cinema4d-agent-roadmap.md) defines the current complex-scene targets.
