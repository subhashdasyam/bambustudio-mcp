# BambuStudio MCP 0.9.0

Runtime update: Bambu Studio 2.9.2.65 Public Release (exact CLI version `02.09.02.65`).
The Ubuntu 24.04 x86-64 AppImage is the verified release asset. See [installation](installation.md).
The Ubuntu 22.04 asset was checksum-verified but did not start on the Debian 13 test host because libtiff.so.5 was absent; it is not claimed as tested here.

- Regenerate the catalog from the exact upstream release revision and native default-settings export.
- 653 options (50 additional source-derived definitions). No claim of exhaustive option or printer compatibility.
- Refresh warning-source links and preserve older quality guidance provenance.
- Continue to require exact runtime compatibility. Existing 2.8.4 installations can remain on MCP 0.8.1.
- Detect mixed old/new bundled paths during client upgrades without blocking intentional custom profile directories. Keep historic jobs and workspace isolation. All 32 MCP tools remain available.
- Explain native nozzle-layout errors and validate explicitly edited slot and capacity arrays. Reject physical slot IDs outside their configured extruder segment; allow gaps and the dense fallback. Do not infer actual hardware.
- Check all source-defined option defaults and compare 2.8.4 versus 2.9.2.65 on the same model. [Schema delta](../evidence/studio-2.9.2.65-schema-delta.json).

The Bambu Lab download retirement [notice](https://github.com/bambulab/BambuStudio/issues/13814) does not mean existing Studio installations stop working.
No Studio executable is redistributed, no printer is connected, and no physical print or GUI compatibility is claimed.
