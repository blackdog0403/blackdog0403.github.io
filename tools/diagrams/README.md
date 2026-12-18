# Blog diagram kit

Inline SVG figures for blog posts and reports. They follow the blog's light/dark mode and the EN/KO switch with CSS only. `tools/` is in the Jekyll `exclude` list, so nothing under `tools/` is published, including the build fragments in `out/`.

## Run

```bash
python3 tools/diagrams/build_tgw_sgref.py
```

Python 3 only, no packages. This one command rebuilds every figure of the TGW security group referencing post. It writes two published files:

| Published file | What it is |
|---|---|
| `assets/reports/tgw-sg-referencing-pods.html` | The report. The script replaces the kit block and the six figures between the `<!-- bdk:NAME -->` and `<!-- /bdk:NAME -->` markers and leaves the rest alone |
| `assets/reports/tgw-sg-referencing-pods-assets/fig1-detailed.html` | Figure 1, detailed, as a standalone page (`?lang=en\|ko`, light/dark) |

It also writes a copy of each injected block to `tools/diagrams/out/tgw-sg-referencing-pods/`, so a figure change shows up as a readable diff. These fragments are not published:

| Fragment | What it is |
|---|---|
| `kit.html` | Kit `<style>` and sprite (icons and arrowheads). One copy per page |
| `fig1.en.html`, `fig1.ko.html` | Figure 1, concept: a wide SVG plus a phone SVG |
| `fig2.en.html`, `fig2.ko.html` | Figure 2, strict vs standard mode: a wide SVG plus a phone SVG |
| `fig3.en.html`, `fig3.ko.html` | Figure 3, without vs with a Network Firewall endpoint on the path: a wide SVG plus a phone SVG |

Edit the figures in the build script and never in the report. Rebuild after changing `_data/design-tokens.yml` or an icon.

For a new post, copy `build_tgw_sgref.py`, keep `kit.py` shared, add the same markers to the new report, and write the fragments to a new folder under `out/`.

## Files

- `kit.py`: the kit. It provides primitives (`t`, `rect`, `group`, `path`, `attach`, `num`, `tag`, `mark`, `legend_*`), `svg()` for one figure, `css()`, `sprite()` and `LANG_SCRIPT`.
- `build_tgw_sgref.py`: the figures for the TGW post.
- `build_istio_in_one_hour.py`: the twelve figures for the Istio post (`assets/reports/istio-in-one-hour.html`, fragments in `out/istio-in-one-hour/`). Each figure function also returns the caption the report prints under it.
- `build_vpc_cni_warmip.py`: the figures for the per-instance-size node IP cache (VPC CNI warm IP) with Kyverno post, including the test order figure (`fig4`, shown as Figure 2 in the report). It also writes one light-mode preview page per figure and language (`preview-figN.LANG.html`) to `out/vpc-cni-warmip-kyverno/`. That report's text is generated too: `python3 tools/reports/vpc-cni-warmip-kyverno/assemble.py` rebuilds the report and then runs this builder (see `tools/reports/README.md`).
- `build_sgpp_scale.py`: the five figures for the security groups for Pods at scale post (`assets/reports/sgpp-scale-pod-start.html`, fragments in `out/sgpp-scale-pod-start/`): what happens when a Pod is created and deleted, with which steps the docs cover; the test setup; a chart of Pod waits before and after the limit raise; why a rollout restart waits on the per-node branch ENI limit; and a chart of branch ENIs during the rollout. The chart data is copied into the script from the masked results. Chart series use the kit's `s1`/`s2` colors (`SERIES` in `kit.py`).
- `icons/`: icon files, unchanged copies of the originals. The Kubernetes icons are the labeled SVGs from the [Kubernetes community icon set](https://github.com/kubernetes/community/tree/master/icons) (CC BY 4.0).

## Conventions

- **AWS group styles.** VPC, subnet and EC2 instance boxes use the AWS Architecture Icons group styles: the group icon sits flush in the top-left corner, the title sits next to it, and the border uses the group color (VPC `#8C4FFF`, private subnet `#00A4A6`, public subnet `#7AA116`, EC2 instance `#ED7100`). In dark mode the colors are slightly brighter so the strokes stay readable. Use `group()`.
- **Official icons only.** AWS icons come from the official [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/) asset package. Do not use npm repackages or redrawn icons. Services and resources use the 48 px SVG (`Arch_*_48.svg`, `Res_*_48.svg`). Groups use the 32 px group SVGs from `Architecture-Group-Icons_*`. Kubernetes icons come from the [Kubernetes community icon set](https://github.com/kubernetes/community/tree/master/icons) (CC BY 4.0), labeled SVGs copied unchanged: `k8s-pod.svg` (`resources/labeled/pod.svg`), `k8s-ds.svg` (`resources/labeled/ds.svg`), `k8s-node.svg` (`infrastructure_components/labeled/node.svg`), `k8s-api.svg` (`control_plane_components/labeled/api.svg`).
  - Current package: **Icon-package_07312026**, the release of **July 31, 2026**. It was downloaded from the AWS page on 2026-11-25 (SHA-256 of the zip: `d2d166c453526471749d520e0db022c459abef759d2946cf2dd1d1c992dc6526`). Every AWS file in `icons/` is a byte-for-byte copy from it.
- **Legend with icon credits.** Every figure has a legend. It names each icon used, shows each line style, and ends with the credit line "Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0".
- **CSS variables for light/dark.** Colors are `--k-*` variables that resolve to `var(--bd-<token>, <value from _data/design-tokens.yml>)`. Dark mode applies on `html[data-bs-theme="dark"]`, or under `prefers-color-scheme: dark` when `data-bs-theme` is not set. This is the same rule as `assets/css/design-tokens.css`. Kit classes are prefixed with `k-` so page styles do not leak in.
- **EN/KO.** `t(x, y, en, ko)` writes an `l-en`/`l-ko` pair that `html[data-lang]` switches. Inside a report's `l-en`/`l-ko` block, call `kit.set_lang("en")` or `kit.set_lang("ko")` to write that language only.
- **Accessibility.** Every figure SVG has `role="img"` and an `aria-label` plus `<title>` in its language. A bilingual SVG carries `data-label-en`/`data-label-ko`, and `LANG_SCRIPT` swaps the label when `data-lang` changes. Color is never the only signal:
  - Allowed: a solid line and a check badge.
  - Blocked: a dashed line, a stop bar, a cross badge and a dashed box.
- **Density.** The figure in the post body is the concept version. No text may render under 11 px. Give each figure a wide and a phone layout: put a `bdk-wide` and a `bdk-narrow` SVG in a `.bdk-resp` box. A container query shows the wide SVG only when the box is at least `WIDE_MIN` (760 px) wide, so a wide viewBox of 800-820 units with text of at least 12 units never renders under about 11 px. Below 760 px the narrow SVG (360 units wide, text of at least 12 units, at most 420 px wide) is shown. Link the detailed version from under the figure as a standalone page. It is denser, keeps text at 11 px or more, and scrolls sideways on phones.
