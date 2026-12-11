"""Builds every figure of the post "Splitting one AWS resource between owners with ACK
ignore-field-drift" and puts them into the report.

    python3 tools/diagrams/build_ack_ifd.py

Copies the kit block and the ten figure blocks into assets/reports/ack-ignore-field-drift.html
between the <!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/ack-ignore-field-drift/ (not published; tools/ is excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, the path from the ALB to the pods and who owns each step (wide + phone)
    fig2.en.html / .ko     Figure 2, what one ACK reconcile does to the pod IPs (wide + phone)
    fig3.en.html / .ko     Figure 3, one TargetGroup with two owners, before and after (wide + phone)
    fig4.en.html / .ko     Figure 4, the two kinds of conflict (wide + phone)
    fig5.en.html / .ko     Figure 5, the read-only and adoption branches in Sync (wide + phone)
All five are concept figures; there is no detailed page.
"""
import re
from pathlib import Path

import kit
from kit import icon, legend_icon, legend_line, mark, num, path, rect, svg, t

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/ack-ignore-field-drift.html"
FRAGS = Path(__file__).resolve().parent / "out" / "ack-ignore-field-drift"  # build fragments, not published

POD, ALB = "k8s-pod.svg", "Res_Elastic-Load-Balancing_Application-Load-Balancer_48.svg"
ACKL = "ack-logo.svg"  # ACK project logo (aws-controllers-k8s/community docs/static/safari-pinned-tab.svg)
CREDIT = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0; ACK project logo",
          "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0), ACK 프로젝트 로고")


def credit_narrow(y):
    return (t(180, y, "Icons: AWS Architecture Icons;", "아이콘: AWS Architecture Icons,", 12, 400, "muted", "middle")
            + t(180, y + 16, "Kubernetes icons, CC BY 4.0; ACK project logo", "Kubernetes 아이콘(CC BY 4.0), ACK 프로젝트 로고", 12, 400, "muted", "middle"))


def card(x, y, w, h, rows, cls="card"):
    """A card with text rows: (en, ko, size, weight, cls). Rows start 22 below the top, 18 apart."""
    s = rect(x, y, w, h, cls, 8)
    for i, (en, ko, size, weight, c) in enumerate(rows):
        s += t(x + 12, y + 22 + i * 18, en, ko, size, weight, c)
    return s


def pods(x, y, n=2, size=22):
    return "".join(icon(POD, x + i * (size + 4), y, size) for i in range(n))


# ============================================================================ Figure 1
# The path from the ALB to the pods, and who owns each step. One row in the wide layout, a column on phones.
ELB = "Arch_Elastic-Load-Balancing_48.svg"
TARGET_IPS = ("10.0.1.10:8080", "10.0.2.20:8080")
F1_ALB = [("ALB", "ALB", 14, 700, "ink"), ("load balancer", "로드 밸런서", 12, 400, "muted")]
F1_LIS = [("Listener", "Listener", 14, 700, "ink"), ("rule: forward", "규칙: forward", 12, 400, "muted"),
          ("to the TargetGroup", "TargetGroup으로", 12, 400, "muted")]
F1_TG = [("TargetGroup", "TargetGroup", 14, 700, "ink"), ("settings: health check,", "설정: health check,", 12, 400, "muted"),
         ("port, protocol", "포트, 프로토콜", 12, 400, "muted")]
F1_PLAT = (("Platform team · ACK", "플랫폼 팀 · ACK"),
           ("creates the ALB, Listener and TargetGroup", "ALB, Listener, TargetGroup을 만듦"))
F1_APP = (("App team · LBC", "앱 팀 · LBC"), ("(TargetGroupBinding)", "(TargetGroupBinding)"))
F1_OVERLAP = ("spec.targets: the overlap", "spec.targets: 겹치는 곳")
FIG1_LABEL = ("Figure 1. The path from the ALB to the pods and who owns each step. A request goes from the ALB through a "
              "Listener rule to the TargetGroup and then to a pod IP target. The platform team creates the ALB, Listener and "
              "TargetGroup with ACK; the app team's LBC registers the pod IPs through a TargetGroupBinding. The two teams "
              "overlap only at spec.targets, the target list",
              "그림 1. ALB에서 pod까지의 경로와 각 단계를 맡는 주체. 요청은 ALB에서 Listener 규칙을 거쳐 TargetGroup으로 가고, "
              "target인 pod IP에 닿습니다. ALB, Listener, TargetGroup은 플랫폼 팀이 ACK로 만들고, pod IP는 앱 팀의 LBC가 "
              "TargetGroupBinding으로 등록합니다. 두 팀은 target 목록인 spec.targets에서만 겹칩니다")


def f1_targets(x, y, w):
    """Targets box: two pod IP:port rows, with the collision badge on its top-right corner."""
    s = rect(x, y, w, 100, "card", 8) + t(x + 12, y + 24, "Targets", "Target 목록", 14, 700)
    for i, ip in enumerate(TARGET_IPS):
        s += icon(POD, x + 12, y + 34 + i * 30, 24) + t(x + 42, y + 52 + i * 30, ip, ip, 12.5, 600, "ink")
    return s + num(x + w - 6, y + 6, "!", "deny", 11)


def fig1_wide():
    xs, ws, y = (12, 188, 384, 600), (140, 160, 180, 208), 74
    s = rect(12, 12, 552, 50, "card2", 8) + icon(ACKL, 526, 22, 30) + t(26, 32, *F1_PLAT[0], 14, 700) + t(26, 51, *F1_PLAT[1], 12, 400, "muted")
    s += rect(600, 12, 208, 50, "card2", 8) + t(614, 32, *F1_APP[0], 14, 700) + t(614, 51, *F1_APP[1], 12, 400, "muted")
    s += rect(xs[0], y, ws[0], 100, "card", 8) + icon(ALB, xs[0] + 12, y + 12, 34)
    s += kit.lines(xs[0] + 54, y + 28, F1_ALB, 18)
    s += rect(xs[1], y, ws[1], 100, "card", 8) + kit.lines(xs[1] + 12, y + 28, F1_LIS, 20)
    s += rect(xs[2], y, ws[2], 100, "card", 8) + kit.lines(xs[2] + 12, y + 28, F1_TG, 20)
    s += f1_targets(xs[3], y, ws[3])
    for i in range(3):
        s += path(f"M{xs[i] + ws[i]},{y + 50} L{xs[i + 1] - 2},{y + 50}", "route")
    s += t(xs[3], y + 124, *F1_OVERLAP, 12.5, 700, "deny")
    s += kit.line(12, 216, 808, 216)
    s += legend_line(12, 240, "route", "Request path", "요청 경로")
    s += num(208, 236, "!", "deny", 9) + t(224, 240, "Where the two owners collide", "두 주인이 부딪히는 곳", 12, 400, "muted")
    s += legend_icon(12, 268, ALB, "Application Load Balancer", "Application Load Balancer", size=18)
    s += legend_icon(260, 268, POD, "Pod", "Pod", size=18)
    s += t(12, 292, *CREDIT, 12, 400, "muted")
    return svg(820, 302, s, *FIG1_LABEL, cls="bdk-wide")


def fig1_narrow():
    s = rect(8, 8, 344, 270, "card2", 10) + icon(ACKL, 318, 16, 26) + t(20, 30, *F1_PLAT[0], 14, 700) + t(20, 48, *F1_PLAT[1], 12, 400, "muted")
    s += rect(20, 60, 320, 56, "card", 8) + icon(ALB, 30, 71, 34) + kit.lines(74, 83, F1_ALB, 18)
    s += path("M180,116 L180,132", "route")
    s += rect(20, 134, 320, 56, "card", 8) + t(32, 157, *F1_LIS[0][:2], 14, 700)
    s += t(32, 177, "rule: forward to the TargetGroup", "규칙: TargetGroup으로 forward", 12, 400, "muted")
    s += path("M180,190 L180,206", "route")
    s += rect(20, 208, 320, 56, "card", 8) + t(32, 231, *F1_TG[0][:2], 14, 700)
    s += t(32, 251, "settings: health check, port, protocol", "설정: health check, 포트, 프로토콜", 12, 400, "muted")
    s += rect(8, 292, 344, 186, "card2", 10) + t(20, 314, *F1_APP[0], 14, 700) + t(20, 332, *F1_APP[1], 12, 400, "muted")
    s += path("M300,264 L300,342", "route")
    s += f1_targets(20, 344, 320)
    s += t(20, 466, *F1_OVERLAP, 12.5, 700, "deny")
    s += legend_line(12, 506, "route", "Request path", "요청 경로")
    s += num(18, 530, "!", "deny", 9) + t(34, 534, "Where the two owners collide", "두 주인이 부딪히는 곳", 12, 400, "muted")
    s += legend_icon(12, 562, ALB, "Application Load Balancer", "Application Load Balancer", size=18)
    s += legend_icon(240, 562, POD, "Pod", "Pod", size=18)
    s += credit_narrow(590)
    return svg(360, 614, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2
# One ACK reconcile without the annotation: read from AWS, compare with the empty spec, deregister.
F2_CR = [("TargetGroup CR", "TargetGroup CR", 14, 700, "ink"), ("declared in Git", "Git에 선언", 12, 400, "muted"),
         ("healthCheckPath: /healthz", "healthCheckPath: /healthz", 12, 400, "ink"),
         ("spec.targets: (empty)", "spec.targets: (비어 있음)", 12, 700, "deny")]
F2_NOTE = [("spec.targets is never filled in", "spec.targets는 AWS 값으로"),
           ("from AWS (no late-init)", "채워지지 않습니다(late-init 없음)")]
F2_ACK = ("ACK controller: one reconcile", "ACK 컨트롤러: reconcile 한 번")
F2_STEPS = [(("Read targets from AWS", "AWS에서 target을 읽음"), ("DescribeTargetHealth", "DescribeTargetHealth")),
            (("Compare declared and observed", "선언값과 관측값을 비교"),
             ("declared 0 vs observed 2 pod IPs", "선언 0개, 관측 pod IP 2개")),
            (("Deregister the 2 pod IPs", "pod IP 2개를 등록 해제"), ("DeregisterTargets", "DeregisterTargets"))]
F2_TG = (("TargetGroup in AWS", "AWS의 TargetGroup"), ("registered by LBC", "LBC가 등록한 pod IP"))
F2_REMOVED = ("removed", "지워짐")
FIG2_LABEL = ("Figure 2. One ACK reconcile without the annotation. The TargetGroup CR in Git leaves spec.targets empty, and "
              "ACK never fills it in from AWS. On each reconcile ACK reads the registered targets with DescribeTargetHealth, "
              "compares the declared 0 targets with the 2 observed pod IPs, and deregisters both pod IPs with DeregisterTargets",
              "그림 2. annotation이 없을 때 ACK의 reconcile 한 번. Git의 TargetGroup CR은 spec.targets를 비워 두고, ACK는 이 "
              "값을 AWS에서 채우지 않습니다. ACK는 reconcile마다 DescribeTargetHealth로 등록된 target을 읽고, 선언한 0개와 관측한 "
              "pod IP 2개를 비교한 뒤, DeregisterTargets로 pod IP 2개를 등록 해제합니다")
F2_LINES = [("plain", "Read or compare", "읽기와 비교"), ("deny", "Deregisters targets it did not add", "자기가 넣지 않은 target을 삭제")]


def f2_step(x, y, w, i):
    (en, ko), (en2, ko2) = F2_STEPS[i]
    return (rect(x, y, w, 56, "card", 8) + num(x + 18, y + 20, i + 1, "acc", 10)
            + t(x + 36, y + 25, en, ko, 12.5, 700) + t(x + 36, y + 44, en2, ko2, 12, 400, "muted"))


def f2_tg(x, y, w, h, rows_y, bracket=False):
    """AWS TargetGroup with the two pod IPs that LBC registered, both being removed. rows_y: first row, from the top.
    bracket: indent the rows and draw one bracket over both, for an arrow that comes in from the left."""
    s = rect(x, y, w, h, "card", 8) + icon(ELB, x + 12, y + 12, 30)
    s += t(x + 50, y + 26, *F2_TG[0], 13, 700) + t(x + 50, y + 44, *F2_TG[1], 12, 400, "muted")
    dx = 14 if bracket else 0
    for i, ip in enumerate(TARGET_IPS):
        yy = y + rows_y + i * 46
        s += rect(x + 10 + dx, yy, w - 20 - dx, 38, "denybox", 6) + icon(POD, x + 18 + dx, yy + 7, 24)
        s += t(x + 48 + dx, yy + 17, ip, ip, 12, 600, "ink") + t(x + 48 + dx, yy + 32, *F2_REMOVED, 12, 700, "deny")
    if bracket:  # "[" from the top of the first row to the bottom of the second
        y0, y1 = y + rows_y, y + rows_y + 84
        s += (f'<path d="M{x + 19},{y0} L{x + 13},{y0} L{x + 13},{y1} L{x + 19},{y1}" '
              'style="fill:none;stroke:var(--k-deny);stroke-width:2.5;stroke-linejoin:round"/>')
    return s


def fig2_wide():
    # Step rows are centred at y 78, 146 and 214; each arrow runs at its row's centre.
    s = card(12, 94, 200, 104, F2_CR)
    s += kit.lines(12, 222, [(en, ko, 12, 400, "muted") for en, ko in F2_NOTE], 17)
    s += rect(268, 12, 284, 250, "card2", 10) + icon(ACKL, 520, 18, 24) + t(282, 36, *F2_ACK, 14, 700)
    for i in range(3):
        s += f2_step(280, 50 + i * 68, 260, i)
    s += f2_tg(608, 40, 200, 214, 112, bracket=True)
    s += path("M608,78 L542,78", "plain")                         # 1: AWS -> ACK
    s += path("M212,146 L278,146", "plain")                       # 2: declared spec -> compare
    s += path("M540,214 L621,214", "deny", "none")                # 3: ACK -> the bracket over both pod IPs, deregister
    s += kit.line(12, 282, 808, 282)
    for i, r in enumerate(F2_LINES):
        s += legend_line(12 + i * 300, 306, *r)
    s += legend_icon(12, 334, ELB, "Elastic Load Balancing (target group)", "Elastic Load Balancing (target group)", size=18)
    s += legend_icon(340, 334, POD, "Pod", "Pod", size=18)
    s += t(12, 358, *CREDIT, 12, 400, "muted")
    return svg(820, 368, s, *FIG2_LABEL, cls="bdk-wide")


def fig2_narrow():
    s = card(8, 8, 322, 150, F2_CR) + kit.line(20, 104, 318, 104)
    s += kit.lines(20, 126, [(en, ko, 12, 400, "muted") for en, ko in F2_NOTE], 17)
    s += path("M170,158 L170,180", "plain")                       # 2: declared spec -> ACK
    s += rect(8, 182, 322, 236, "card2", 10) + icon(ACKL, 298, 188, 24) + t(20, 205, *F2_ACK, 14, 700)
    for i in range(3):
        s += f2_step(18, 218 + i * 64, 302, i)
    s += path("M170,402 L170,438", "deny", "stop")                # 3: deregister
    s += f2_tg(8, 442, 322, 160, 62)
    s += path("M330,470 L346,470 L346,246 L322,246", "plain")     # 1: AWS -> ACK
    for i, r in enumerate(F2_LINES):
        s += legend_line(12, 630 + i * 22, *r)
    s += legend_icon(12, 682, ELB, "Target group (ELB)", "Target group (ELB)", size=18)
    s += legend_icon(200, 682, POD, "Pod", "Pod", size=18)
    s += credit_narrow(710)
    return svg(360, 734, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 3
# One TargetGroup, two owners. Panel layout is shared by the wide (two panels side by side) and the
# phone (stacked) versions; only the panel width changes.
def fig3_panel(x0, y0, w, after):
    cw = (w - 48) / 2
    ax, lx = x0 + 16, x0 + 32 + cw          # ACK card, LBC card
    sx, tx = x0 + 24, x0 + 40 + cw          # settings zone, targets zone
    zw = cw - 8
    k = "ok" if after else "deny"
    s = rect(x0, y0, w, 352, "card2", 10)
    if after:
        s += t(x0 + 16, y0 + 28, "After: ignore-field-drift", "적용 후: ignore-field-drift", 14, 700, "ok")
    else:
        s += t(x0 + 16, y0 + 28, "Before: no ignore-field-drift", "적용 전: ignore-field-drift 없음", 14, 700, "deny")
    s += card(ax, y0 + 44, cw, 88, [
        ("ACK", "ACK", 14, 700, "ink"),
        ("TargetGroup CR", "TargetGroup CR", 12, 400, "muted"),
        ("platform team", "플랫폼 팀", 12, 400, "muted"),
        ("ignore: spec.targets", "ignore: spec.targets", 12, 700, "acc") if after else
        ("spec.targets: empty", "spec.targets: 비어 있음", 12, 700, "deny")])
    s += icon(ACKL, ax + cw - 34, y0 + 52, 24)
    s += card(lx, y0 + 44, cw, 88, [
        ("LBC", "LBC", 14, 700, "ink"),
        ("TargetGroupBinding", "TargetGroupBinding", 12, 400, "muted"),
        ("app team", "앱 팀", 12, 400, "muted"),
        ("pod IPs only", "pod IP만", 12, 400, "muted")])
    # The TargetGroup: one ARN, a settings part and a target list part.
    # Zones on top, the TargetGroup label at the bottom, so the arrows from above cross no text.
    s += rect(x0 + 16, y0 + 162, w - 32, 118, "card", 8)
    s += card(sx, y0 + 172, zw, 72, [("Settings", "설정", 12.5, 700, "ink"),
                                      ("health check, port,", "health check, 포트,", 12, 400, "muted"),
                                      ("protocol, attributes", "프로토콜, attributes", 12, 400, "muted")], "card2")
    s += rect(tx, y0 + 172, zw, 72, "card2", 8) + t(tx + 12, y0 + 194, "Targets", "Target 목록", 12.5, 700)
    s += pods(tx + 10, y0 + 200) + t(tx + 64, y0 + 216, "pod IPs", "pod IP", 12, 400, "muted")
    s += t(tx + 12, y0 + 236, *(("kept, ACK ignores", "유지, ACK는 무시") if after else ("removed by ACK", "ACK가 지움")), 12, 700, k)
    s += icon(ALB, x0 + 24, y0 + 250, 22) + t(x0 + 52, y0 + 266, "TargetGroup (one ARN)", "TargetGroup (ARN 하나)", 13, 700)
    # ACK writes settings; LBC writes the target list; before the fix, ACK also deregisters targets.
    s += path(f"M{sx + zw / 2},{y0 + 132} L{sx + zw / 2},{y0 + 170}", "ok")
    s += path(f"M{tx + zw - 30},{y0 + 132} L{tx + zw - 30},{y0 + 170}", "ok")
    if not after:
        s += path(f"M{ax + cw - 16},{y0 + 132} L{ax + cw - 16},{y0 + 150} L{tx + 24},{y0 + 150} L{tx + 24},{y0 + 168}",
                  "deny", "stop")
    s += rect(x0 + 16, y0 + 292, w - 32, 48, "okbox" if after else "denybox", 8) + mark(x0 + 36, y0 + 316, after)
    if after:
        s += t(x0 + 56, y0 + 311, "Each controller writes only its part", "컨트롤러마다 자기 부분만 씀", 12.5, 700, "ok")
        s += t(x0 + 56, y0 + 330, "Health check edits in Git still apply", "Git의 health check 변경은 반영됨", 12, 400, "muted")
    else:
        s += t(x0 + 56, y0 + 311, "ACK deregisters the pod IPs LBC added", "LBC가 넣은 pod IP를 ACK가 삭제", 12.5, 700, "deny")
        s += t(x0 + 56, y0 + 330, "on its next reconcile of the TG", "TG를 다음에 reconcile할 때", 12, 400, "muted")
    return s


FIG3_LABEL = ("Figure 3. One TargetGroup with two owners. ACK owns the settings and LBC owns the target list. Without "
              "ignore-field-drift, ACK deregisters the pod IPs that LBC registered. With ignore-field-drift on spec.targets, "
              "each controller writes only its part",
              "그림 3. 주인이 둘인 TargetGroup 하나. 설정은 ACK가, target 목록은 LBC가 맡습니다. ignore-field-drift가 없으면 "
              "LBC가 등록한 pod IP를 ACK가 삭제합니다. spec.targets에 ignore-field-drift를 걸면 컨트롤러마다 자기 부분만 씁니다")
FIG_LINES = [("ok", "Writes the part it owns", "자기 부분을 씀"),
             ("deny", "Deregisters targets it did not add", "자기가 넣지 않은 target을 삭제")]


def fig3_wide():
    s = fig3_panel(12, 12, 390, False) + fig3_panel(418, 12, 390, True)
    s += kit.line(12, 378, 808, 378)
    for i, r in enumerate(FIG_LINES):
        s += legend_line(12 + i * 300, 402, *r)
    s += legend_icon(12, 430, ALB, "Elastic Load Balancing (target group)", "Elastic Load Balancing (target group)", size=18)
    s += legend_icon(340, 430, POD, "Pod", "Pod", size=18)
    s += t(12, 454, *CREDIT, 12, 400, "muted")
    return svg(820, 464, s, *FIG3_LABEL, cls="bdk-wide")


def fig3_narrow():
    s = fig3_panel(8, 8, 344, False) + fig3_panel(8, 372, 344, True)
    for i, r in enumerate(FIG_LINES):
        s += legend_line(12, 748 + i * 22, *r)
    s += legend_icon(12, 800, ALB, "Target group (ELB)", "Target group (ELB)", size=18)
    s += legend_icon(200, 800, POD, "Pod", "Pod", size=18)
    s += credit_narrow(828)
    return svg(360, 852, s, *FIG3_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 4
def fig4_panel(x0, y0, w, multi, shift=16):
    cw = (w - 48) / 2
    ax, bx = x0 + 16, x0 + 32 + cw
    y1 = y0 + shift
    s = rect(x0, y0, w, 346 + shift, "card2", 10)
    if multi:
        s += t(x0 + 16, y0 + 28, "LBC vs LBC", "LBC와 LBC", 14, 700)
        # Two subtitle lines, so everything below the header sits 16 lower (y1). Side by side, the
        # other panel takes the same shift to stay aligned; stacked on phones it keeps shift=0.
        s += t(x0 + 16, y0 + 46, "Two clusters, for example during", "클러스터가 둘일 때", 12, 400, "muted")
        s += t(x0 + 16, y0 + 62, "a blue/green cluster upgrade", "(블루그린 클러스터 업그레이드 등)", 12, 400, "muted")
        rows_a = [("LBC · blue", "LBC · blue", 14, 700, "ink"), ("blue cluster", "blue 클러스터", 12, 400, "muted"),
                  ("default: false", "기본값: false", 12, 700, "deny")]
        rows_b = [("LBC · green", "LBC · green", 14, 700, "ink"), ("green cluster", "green 클러스터", 12, 400, "muted"),
                  ("default: false", "기본값: false", 12, 700, "deny")]
    else:
        s += t(x0 + 16, y0 + 28, "ACK vs LBC", "ACK와 LBC", 14, 700)
        s += t(x0 + 16, y0 + 46, "Happens even with one cluster", "클러스터가 하나여도 생김", 12, 400, "muted")
        rows_a = [("ACK", "ACK", 14, 700, "ink"), ("TargetGroup CR", "TargetGroup CR", 12, 400, "muted"),
                  ("spec.targets: empty", "spec.targets: 비어 있음", 12, 700, "deny")]
        rows_b = [("LBC", "LBC", 14, 700, "ink"), ("TargetGroupBinding", "TargetGroupBinding", 12, 400, "muted"),
                  ("registers its pods", "자기 pod를 등록", 12, 400, "muted")]
    s += card(ax, y1 + 60, cw, 70, rows_a) + card(bx, y1 + 60, cw, 70, rows_b)
    if not multi:
        s += icon(ACKL, ax + cw - 34, y1 + 68, 24)
    s += rect(x0 + 16, y1 + 176, w - 32, 92, "card", 8) + icon(ALB, x0 + 24, y1 + 240, 22)
    s += t(x0 + 52, y1 + 256, "Target list of one TG", "TG 하나의 target 목록", 13, 700)
    zl, zr, zw = x0 + 24, x0 + 40 + cw, cw - 8
    if multi:
        for zx, en, ko in ((zl, "blue pod IPs", "blue pod IP"), (zr, "green pod IPs", "green pod IP")):
            s += rect(zx, y1 + 184, zw, 48, "card2", 8) + pods(zx + 8, y1 + 197, 1)
            s += t(zx + 36, y1 + 213, en, ko, 12, 600, "ink")
        # each LBC registers its own pods and deregisters the other cluster's
        s += path(f"M{ax + 30},{y1 + 130} L{ax + 30},{y1 + 182}", "ok")
        s += path(f"M{bx + cw - 30},{y1 + 130} L{bx + cw - 30},{y1 + 182}", "ok")
        # Two lanes: blue's deny runs at y+144 to the middle of the green zone, green's at y+162 to the blue zone.
        s += path(f"M{ax + cw - 30},{y1 + 130} L{ax + cw - 30},{y1 + 144} L{zr + zw / 2},{y1 + 144} L{zr + zw / 2},{y1 + 180}",
                  "deny", "stop")
        s += path(f"M{bx + 30},{y1 + 130} L{bx + 30},{y1 + 162} L{zl + zw / 2},{y1 + 162} L{zl + zw / 2},{y1 + 180}",
                  "deny", "stop")
        fix = (("Fix: multiClusterTargetGroup: true", "해결: multiClusterTargetGroup: true"),
               ("on every TGB that uses this TG", "이 TG를 쓰는 모든 TGB에"))
    else:
        s += rect(zl, y1 + 184, w - 48, 48, "card2", 8) + pods(zl + 8, y1 + 197, 3)
        s += t(zl + 90, y1 + 213, "pod IPs that LBC registered", "LBC가 등록한 pod IP", 12, 600, "ink")
        s += path(f"M{bx + cw / 2},{y1 + 130} L{bx + cw / 2},{y1 + 182}", "ok")
        s += path(f"M{ax + 30},{y1 + 130} L{ax + 30},{y1 + 180}", "deny", "stop")
        fix = (("Fix: ignore-field-drift: spec.targets", "해결: ignore-field-drift: spec.targets"),
               ("on the ACK TargetGroup CR", "ACK TargetGroup CR에"))
    s += rect(x0 + 16, y1 + 282, w - 32, 50, "okbox", 8) + mark(x0 + 36, y1 + 307, True)
    s += t(x0 + 56, y1 + 302, *fix[0], 12.5, 700, "ok") + t(x0 + 56, y1 + 321, *fix[1], 12, 400, "muted")
    return s


FIG4_LABEL = ("Figure 4. The two kinds of conflict over one TargetGroup's target list. ACK vs LBC happens even with one "
              "cluster and is fixed with ignore-field-drift on the ACK CR. LBC vs LBC happens with two clusters, for example "
              "during a blue/green cluster upgrade, and is fixed with multiClusterTargetGroup: true on every TargetGroupBinding",
              "그림 4. TargetGroup 하나의 target 목록에서 생기는 두 가지 충돌. ACK와 LBC의 충돌은 클러스터가 하나여도 "
              "생기고, ACK CR에 ignore-field-drift를 걸어 풉니다. LBC와 LBC의 충돌은 블루그린 클러스터 업그레이드처럼 클러스터가 둘일 때 생기고, "
              "모든 TargetGroupBinding에 multiClusterTargetGroup: true를 켜서 풉니다")
FIG4_LINES = [("ok", "Registers its own targets", "자기 target을 등록"),
              ("deny", "Deregisters targets it did not register", "자기가 등록하지 않은 target을 삭제")]


def fig4_wide():
    s = fig4_panel(12, 12, 390, False) + fig4_panel(418, 12, 390, True)
    s += kit.line(12, 388, 808, 388)
    for i, r in enumerate(FIG4_LINES):
        s += legend_line(12 + i * 300, 412, *r)
    s += legend_icon(12, 440, ALB, "Elastic Load Balancing (target group)", "Elastic Load Balancing (target group)", size=18)
    s += legend_icon(340, 440, POD, "Pod", "Pod", size=18)
    s += t(12, 464, *CREDIT, 12, 400, "muted")
    return svg(820, 474, s, *FIG4_LABEL, cls="bdk-wide")


def fig4_narrow():
    s = fig4_panel(8, 8, 344, False, 0) + fig4_panel(8, 366, 344, True)
    for i, r in enumerate(FIG4_LINES):
        s += legend_line(12, 752 + i * 22, *r)
    s += legend_icon(12, 804, ALB, "Target group (ELB)", "Target group (ELB)", size=18)
    s += legend_icon(200, 804, POD, "Pod", "Pod", size=18)
    s += credit_narrow(832)
    return svg(360, 856, s, *FIG4_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 5
PRE = [("Malformed ignore-field-drift path: ACK.Terminal, stop", "ignore-field-drift 경로가 잘못됨: ACK.Terminal, 중단"),
       ("Adoption path only with adoption-policy set and no ACK finalizer yet",
        "adoption 경로는 adoption-policy가 있고 ACK finalizer가 아직 없을 때만"),
       ('read-only: "true": skip EnsureTags', 'read-only: "true"면 EnsureTags를 건너뜀')]
PRE_NARROW = [("Malformed ignore path: ACK.Terminal, stop", "ignore 경로가 잘못됨: ACK.Terminal, 중단"),
              ("Adoption path only with adoption-policy", "adoption 경로는 adoption-policy가 있고"),
              ("  and no ACK finalizer yet", "  ACK finalizer가 아직 없을 때만"),
              ('read-only: "true": skip EnsureTags', 'read-only: "true"면 EnsureTags 건너뜀')]
NOT_FOUND = [(("adopt, or already adopted", "adopt, 또는 이미 adopted"),
              ("AdoptedResourceNotFound, no create", "AdoptedResourceNotFound, 만들지 않음")),
             (("read-only", "read-only"), ("ReadOnlyResourceNotFound, no create", "ReadOnlyResourceNotFound, 만들지 않음")),
             (("otherwise", "그 밖"), ("Create from spec", "spec으로 생성"))]
FOUND = [(("adopt, first pass", "adopt, 첫 reconcile"), ("Finalizer + adopted, spec ← AWS", "finalizer + adopted, spec ← AWS 값"), False),
         (("read-only", "read-only"), ("Log the filtered diff, return", "걸러진 diff를 로그로 남기고 끝"), False),
         (("adopt-or-create, first pass", "adopt-or-create, 첫 reconcile"), ("Finalizer + adopted, requeue", "finalizer + adopted, requeue"), False),
         (("otherwise", "그 밖"), ("Update from the filtered delta", "걸러진 delta로 update"), True)]
NOWRITE = ("no AWS write", "AWS 쓰기 없음")
WRITE = ("writes to AWS", "AWS에 씀")
FOOT = [("First match wins. adopt + read-only takes step 1; adopt-or-create + read-only takes step 2.",
         "위에서부터 처음 맞는 칸으로 감. adopt + read-only는 1번, adopt-or-create + read-only는 2번."),
        ('"First pass" means the CR has no ACK finalizer yet. Steps 1 and 3 add it.',
         '"첫 reconcile": CR에 ACK finalizer가 아직 없는 상태. 1번과 3번에서 finalizer 추가.')]
FIG5_LABEL = ("Figure 5. Branches in ACK runtime Sync. Before ReadOne: a malformed ignore path stops, the adoption path runs "
              "only without an ACK finalizer, and read-only skips EnsureTags. If AWS has no resource: adopt gives "
              "AdoptedResourceNotFound, read-only gives ReadOnlyResourceNotFound, otherwise create. If AWS has it, the first "
              "match wins: adopt, then read-only, then adopt-or-create, then update",
              "그림 5. ACK runtime Sync의 분기. ReadOne 전: ignore 경로가 잘못되면 멈추고, adoption 경로는 ACK finalizer가 없을 때만 "
              "타고, read-only면 EnsureTags를 건너뜁니다. AWS에 없으면 adopt는 AdoptedResourceNotFound, read-only는 "
              "ReadOnlyResourceNotFound, 그 밖은 생성입니다. AWS에 있으면 adopt, read-only, adopt-or-create, update 순서로 처음 맞는 칸으로 갑니다")


def pill(x, y, label, writes):
    w = 104
    return (rect(x, y - 15, w, 22, "card" if writes else "pill", 11)
            + t(x + w / 2, y, *label, 12, 700, "ink" if writes else "acc", "middle"))


def fig5_wide():
    s = rect(12, 12, 796, 92, "card2", 8) + t(26, 34, "Before ReadOne", "ReadOne 전에", 13, 700)
    for i, (en, ko) in enumerate(PRE):
        s += t(26, 56 + i * 18, "• " + en, "• " + ko, 12, 400, "ink")
    s += path("M410,104 L410,124", "plain")
    s += rect(290, 126, 240, 40, "pill", 20) + t(410, 151, "ReadOne: does AWS have it?", "ReadOne: AWS에 있나?", 13, 700, "ink", "middle")
    s += path("M290,146 L167,146 L167,188", "plain") + t(230, 140, "No", "없음", 12, 700, "muted", "middle")
    s += path("M530,146 L577,146 L577,188", "plain") + t(553, 140, "Yes", "있음", 12, 700, "muted", "middle")
    s += t(12, 208, "AWS: not found", "AWS에 없음", 13, 700, "muted")
    for i, ((c_en, c_ko), (r_en, r_ko)) in enumerate(NOT_FOUND):
        y = 218 + i * 72
        s += rect(12, y, 310, 58, "card", 8) + num(30, y + 18, i + 1, "acc", 9)
        s += t(46, y + 23, c_en, c_ko, 12.5, 700) + t(24, y + 45, r_en, r_ko, 12, 400, "muted")
        if i < 2:
            s += path(f"M167,{y + 58} L167,{y + 70}", "plain")
    s += t(346, 208, "AWS: found", "AWS에 있음", 13, 700, "muted")
    for i, ((c_en, c_ko), (r_en, r_ko), writes) in enumerate(FOUND):
        y = 218 + i * 72
        s += rect(346, y, 462, 58, "card", 8) + num(364, y + 18, i + 1, "acc", 9)
        s += t(380, y + 23, c_en, c_ko, 12.5, 700) + t(358, y + 45, r_en, r_ko, 12, 400, "muted")
        s += pill(692, y + 34, WRITE if writes else NOWRITE, writes)
        if i < 3:
            s += path(f"M577,{y + 58} L577,{y + 70}", "plain")
    for i, (en, ko) in enumerate(FOOT):
        s += t(12, 524 + i * 18, en, ko, 12, 400, "muted")
    s += kit.line(12, 556, 808, 556)
    s += legend_line(12, 578, "plain", "Checked in this order", "이 순서로 확인")
    return svg(820, 588, s, *FIG5_LABEL, cls="bdk-wide")


def fig5_narrow():
    s = rect(8, 8, 344, 104, "card2", 8) + t(20, 30, "Before ReadOne", "ReadOne 전에", 13, 700)
    for i, (en, ko) in enumerate(PRE_NARROW):
        # A row that starts with two spaces continues the bullet above it, indented under its text.
        cont = en.startswith("  ")
        s += t(29 if cont else 20, 52 + i * 17, en.strip() if cont else "• " + en,
               ko.strip() if cont else "• " + ko, 12, 400, "ink")
    s += path("M180,112 L180,128", "plain")
    s += rect(60, 130, 240, 40, "pill", 20) + t(180, 155, "ReadOne: does AWS have it?", "ReadOne: AWS에 있나?", 13, 700, "ink", "middle")
    y = 196
    s += path("M180,170 L180,184", "plain") + t(8, y, "No: AWS not found", "없음: AWS에 없음", 13, 700, "muted")
    for i, ((c_en, c_ko), (r_en, r_ko)) in enumerate(NOT_FOUND):
        yy = y + 10 + i * 66
        s += rect(8, yy, 344, 56, "card", 8) + num(26, yy + 18, i + 1, "acc", 9)
        s += t(42, yy + 23, c_en, c_ko, 12.5, 700) + t(20, yy + 44, r_en, r_ko, 12, 400, "muted")
    y = 420
    s += t(8, y, "Yes: AWS found", "있음: AWS에 있음", 13, 700, "muted")
    for i, ((c_en, c_ko), (r_en, r_ko), writes) in enumerate(FOUND):
        yy = y + 10 + i * 82
        s += rect(8, yy, 344, 72, "card", 8) + num(26, yy + 18, i + 1, "acc", 9)
        s += t(42, yy + 23, c_en, c_ko, 12.5, 700) + t(20, yy + 43, r_en, r_ko, 12, 400, "muted")
        s += t(20, yy + 62, *(WRITE if writes else NOWRITE), 12, 700, "ink" if writes else "acc")
    foot = [("First match wins: adopt + read-only", "위에서부터 처음 맞는 칸으로 감."),
            ("takes 1; adopt-or-create + read-only takes 2.", "adopt + read-only는 1번,"),
            ("First pass: no ACK finalizer yet.", "adopt-or-create + read-only는 2번."),
            ("Steps 1 and 3 add the finalizer.", "첫 reconcile: ACK finalizer가 아직 없음.")]
    for i, (en, ko) in enumerate(foot):
        s += t(8, 772 + i * 17, en, ko, 12, 400, "muted")
    s += legend_line(8, 852, "plain", "Checked in this order", "이 순서로 확인")
    return svg(360, 862, s, *FIG5_LABEL, cls="bdk-narrow")


# ============================================================================ report
def resp(*svgs):
    return '<div class="bdk-resp">' + "".join(svgs) + "</div>"


def inject(text, name, content):
    pat = re.compile(rf"(<!-- bdk:{re.escape(name)} -->)(.*?)(<!-- /bdk:{re.escape(name)} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"marker <!-- bdk:{name} --> not found in {REPORT.name}")
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(3), text, count=1)


def main():
    FRAGS.mkdir(parents=True, exist_ok=True)
    written = {}
    kit.reset()
    for lang in ("en", "ko"):
        kit.set_lang(lang)
        written[f"fig1.{lang}.html"] = resp(fig1_wide(), fig1_narrow())
        written[f"fig2.{lang}.html"] = resp(fig2_wide(), fig2_narrow())
        written[f"fig3.{lang}.html"] = resp(fig3_wide(), fig3_narrow())
        written[f"fig4.{lang}.html"] = resp(fig4_wide(), fig4_narrow())
        written[f"fig5.{lang}.html"] = resp(fig5_wide(), fig5_narrow())
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for n in [f"fig{i}.{lang}" for i in range(1, 6) for lang in ("en", "ko")]:
        rep = inject(rep, n, written[f"{n}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
