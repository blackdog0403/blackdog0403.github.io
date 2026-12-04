# Report sources

Sources for report posts whose HTML is generated. `tools/` is in the Jekyll `exclude` list, so nothing here is published.

| Report | Source folder | Build |
|---|---|---|
| `assets/reports/vpc-cni-warmip-kyverno.html` | `vpc-cni-warmip-kyverno/` | `python3 tools/reports/vpc-cni-warmip-kyverno/assemble.py` |

`assemble.py` takes the page shell (head script and CSS, top nav, footer, script) from `assets/reports/tgw-sg-referencing-pods.html` and the content from its folder, then runs the post's figure builder in `tools/diagrams/` to fill the `<!-- bdk:NAME -->` markers. Edit the content files, never the generated report. Run it twice; the second run must leave `git status` unchanged.

The TGW report (`assets/reports/tgw-sg-referencing-pods.html`) is written by hand and has no source folder here.
