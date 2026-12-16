# BambuStudio MCP 0.8.1

Bug-fix release. No tools, resources or settings were added or removed.

- **Rotation keeps the part on the plate.** `edit_regions` rotate turned the instance about the world origin, so a part at the plate centre could end up far off the plate. It now keeps the instance's XY bounding-box centre where it was, then places the part on the bed.
- **Revision history is in edit order.** `inspect_project` sorted history records by their random revision IDs. It now follows parent links from the head, so the list runs oldest first in the order the edits were made.
- **Failed exports leave no file.** `export_project` with a comparison `job_id` created an empty file at the destination before failing, and a retry to the same path then failed because the file existed. It now rejects comparison jobs and jobs without a sliced project before it touches the destination, and removes a partial file if the copy fails.

Regression tests cover each fix. See [verification](verification.md#version-081-checks). Source package and lock report 0.8.1.
