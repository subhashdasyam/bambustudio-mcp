# BambuStudio MCP 0.8.0

- **Protect cosmetic faces.** Use saved seam paint or a seam profile, then check inferred outer-wall joins against explicit front and hidden regions on the exact slice. Unknown evidence is not a pass.
- **Prepare hybrid magnet pockets.** Follow the scallop and compliant-clip CAD workflow, then stage and verify one native Bambu pause at the user-confirmed roof layer. The MCP does not model a pocket, choose a closing layer, or operate a printer.
- **Tune one print defect at a time.** Print guidance proposes revision-scoped overhang, scarf seam, retraction, initial-layer bed temperature and flow trials. It checks the declared setup against the saved profile and leaves ambiguous settings unchanged.

Validated using the pinned Studio CLI on synthetic controls: 25 rear joins and zero front joins, a deliberate front-painted negative control, one pause before model extrusion at the confirmed layer, and a scoped two-band speed change retained by a fresh slice. Physical fit and finish still require a coupon. The supported Studio runtime and Glama maintainer configuration are unchanged. Source package, lock and MCP handshake report 0.8.0.
