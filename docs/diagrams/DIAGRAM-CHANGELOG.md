# Diagram changelog

| Date | Page | Change | Source |
|---|---|---|---|
| 2026-12-12 | 1 Components | New page: modder, generators, kf_t3d.py, Dev Kit, data scripts, cook, deploy, publish, client, server, Steam Workshop | `tools/*.ps1`, `tools/kf_t3d.py`, `examples/hearthstone` |
| 2026-12-12 | 2 Logical flow | New page: generate T3D, paste, edit data, cook (stops if the editor is open), deploy, server mounts, client joins | `README.md` steps 1 to 8, `tools/cook.ps1`, `tools/deploy-mod.ps1` |
| 2026-12-12 | 3 Physical deployment | New page: Windows PC, Linux game server (ssh, scp, systemd), Steam Workshop | `tools/deploy-mod.ps1` defaults, `tools/publish-workshop.ps1` |

Rebuild: `python -X utf8 docs/diagrams/build.py` (set `DRAWIO_EXE` and `AFLOW_PY` if the tools are not in their default places).
