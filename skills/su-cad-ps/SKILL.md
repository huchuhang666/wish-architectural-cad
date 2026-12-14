---
name: su-cad-ps
description: Use Wish for architectural design, SketchUp, CAD, Photoshop boards, Blender rendering, component revisions and delivery. 适用于建筑建模、效果图、展板和局部改稿。
---

# SU CAD PS

## Drawing, modeling and rendering

- Install the [complete release](https://github.com/huchuhang666/wish-architectural-cad/releases/download/v0.4.0/su-cad-ps-v0.4.0.zip) with Start-Wish.cmd or install `.[desktop,studio]` in the repository. Keep the whole installation. A standalone skill only describes the workflow. Use the installed wish-cad executable or the wish MCP server. See the [guide](https://github.com/huchuhang666/wish-architectural-cad/blob/main/docs/studio.md).
- Check `arch_studio(action="catalog")` and `arch_studio(action="diagnose")` or run `wish-cad studio catalog` and `wish-cad studio diagnose`. Check render_ready for Blender. Resolve missing prerequisites and use the correct environment. If a write times out, inspect its folder and the active application before retrying.
- For CAD sheets use wish_check then wish_plan. For editable SketchUp output check wish_doctor and the active file, then use wish_check and wish_build with a new directory. Enable Photoshop or AutoCAD only when requested. Inspect reports, fonts, dimensions and reopened files.
- For an interior render use arch_studio with action visual, the user's absolute source and a new absolute output. Use project-specific cameras, scale, lighting, finishes and furniture. Inspect view_*.png at preview quality first. Use quality final when approved. Reserve example tea for demos. Identify any proxy geometry or limitations.
- For linked geometry use sync. Before revising, inspect plan and confirm parent files and component IDs. Work on copies only and preserve manual details. Check the result, comparison and actual images. Report any unsupported changes. Never upload projects, credentials or reports without permission.
