---
name: wish-architectural-cad
description: Use Blender for architectural rendering and linked revisions. Generate architectural floor plans, elevations, sections and, on Windows with the desktop apps, a SketchUp model and editable Photoshop board from one building specification. Use for spec-driven architectural revisions and coordinated SU, CAD and PS output.
---

# Wish Architectural CAD

## Drawing, modeling and rendering

- Install the [complete release](https://github.com/huchuhang666/wish-architectural-cad/releases/download/v0.4.0/su-cad-ps-v0.4.0.zip) with Start-Wish.cmd or install `.[desktop,studio]` in the repository. Keep the whole installation. A standalone skill only describes the workflow. Use the installed wish-cad executable or the wish MCP server. See the [guide](https://github.com/huchuhang666/wish-architectural-cad/blob/main/docs/studio.md).
- Check `arch_studio(action="catalog")` and `arch_studio(action="diagnose")` or run `wish-cad studio catalog` and `wish-cad studio diagnose`. Check render_ready for Blender. Resolve missing prerequisites and use the correct environment. If a write times out, inspect its folder and the active application before retrying.
- For CAD sheets use wish_check then wish_plan. For editable SketchUp output check wish_doctor and the active file, then use wish_check and wish_build with a new directory. Enable Photoshop or AutoCAD only when requested. Inspect reports, fonts, dimensions and reopened files.
- For an interior render use arch_studio with action visual, the user's absolute source and a new absolute output. Use project-specific cameras, scale, lighting, finishes and furniture. Inspect view_*.png at preview quality first. Use quality final when approved. Reserve example tea for demos. Identify any proxy geometry or limitations.
- For linked geometry use sync. Before revising, inspect plan and confirm parent files and component IDs. Work on copies only and preserve manual details. Check the result, comparison and actual images. Report any unsupported changes. Never upload projects, credentials or reports without permission.

## Coordinated drawings

- Verify the command is available with `wish-cad --help`. See the [README](README.md) for installation and CJK font setup.
- For Windows SketchUp or coordinated SU/CAD/PS work, start with the Windows desktop suite below. For 2D-only work, start from [the 2D example](examples/reading-room.json). Draw geometry at 1:1 in millimetres. Exterior walls are `EXT.0`, `EXT.1`, … in outline order. An opening's `at` is measured along its host wall from its starting vertex.
- Record meaningful dimensional assumptions and check the spec with `wish-cad check <spec.json>`. Keep revisions in the spec so the sheets stay in sync.
- Run `wish-cad plan <spec.json> --output <new-directory>`. Read `report.json`, then inspect whole-sheet PNGs and crowded annotation areas. The report surfaces missing formats and DXF structure issues. Review actual design dimensions, font appearance, and drawing completeness separately.
- Provide the DXF for editing and the PDF for printing. DXF geometry is in model space. The printed frame is rendered into PDF and PNG.

For host setup and copyable build and revision prompts, see the [AI client guide](docs/ai-clients.md).

## Windows desktop suite

- Follow [Windows setup](docs/windows-suite.md). Verify readiness with `wish_doctor` or `wish-cad doctor --output <new-directory>` and help the operator resolve any reported SketchUp or font issue.
- Start from [the bookbar specification](examples/bookbar.json), especially for requests about furnished interiors. Check the spec before building. Use `wish_build` over MCP or `wish-cad build <spec.json> --output <new-directory>` through the CLI. Start with both Photoshop and AutoCAD flags off.
- Inspect the reopened SKP, `views/iso_open.png` and the root report before claiming delivery. Return the SKP path and report; if a requested optional step fails, use `core_ok` and `files` to tell the operator which outputs are already verified.
- For revisions, change the spec and build to a new directory. Compare the same view before reporting completion. Request Photoshop output or AutoCAD DXF readback when the operator needs it.

## Troubleshooting and feedback

- Read `report.json` and reproduce the failure using the bundled example or a sanitized fixture in a new output directory. Try a targeted local fix if appropriate, then rerun the same case. If a save or a write has an unknown outcome, check the application state and existing files before retrying.
- When the published version still has a project defect, prepare an upstream report even if a local fix or workaround succeeds. Follow the [feedback guide](CONTRIBUTING.md) for deduplication and include version, environment, reproduction, expected and actual outcomes, and what was tried.
- Prepare the report as soon as the defect is confirmed. Publish only with explicit operator approval for that report or prior authorization for this session's reproducible, redacted Wish defects. Search for duplicates first and add a comment only when you have new evidence. Return the verified Issue URL. When posting is unavailable, return the redacted draft and the [Bug report form](https://github.com/huchuhang666/wish-architectural-cad/issues/new?template=bug_report.yml).
