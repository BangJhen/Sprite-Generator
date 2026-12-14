# Comparative Study Paper Workspace (`paper/`)

## Research Focus & Scope
- **Paper Type**: Comparative Study Paper (IEEE Conference format via `\documentclass[conference]{IEEEtran}`).
- **Character Scope**:
  1. **Humanoid with props (weapons)** — e.g., sword, rifle, bow, magic staff.
  2. **Humanoid without props** — unarmed characters (idle, walk, run, jump, punch, kick, block, hurt, etc.).
  - *(Out of scope for this paper: non-humanoid creatures and pet/companion pairs; application/system paper deferred for later.)*
- **Citation & Bibliography Style**: `IEEEtran.bst` + `IEEEabrv.bib` sourced from `../IEEEtranBST2/`.

## Build Commands (Local LaTeX)
```bash
cd paper
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```
