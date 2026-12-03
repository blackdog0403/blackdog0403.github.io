"""Builds every figure of the post "Splitting one AWS resource between owners with ACK
ignore-field-drift" and puts them into the report.

    python3 tools/diagrams/build_ack_ifd.py

Copies the kit block and the six figure blocks into assets/reports/ack-ignore-field-drift.html
between the <!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/ack-ignore-field-drift/ (not published; tools/ is excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, one TargetGroup with two owners, before and after (wide + phone)
    fig2.en.html / .ko     Figure 2, the two kinds of conflict (wide + phone)
    fig3.en.html / .ko     Figure 3, the read-only and adoption branches in Sync (wide + phone)
All three are concept figures; there is no detailed page.
"""
import re
from pathlib import Path

import kit
from kit import icon, legend_icon, legend_line, mark, num, path, rect, svg, t

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/ack-ignore-field-drift.html"
FRAGS = Path(__file__).resolve().parent / "out" / "ack-ignore-field-drift"  # build fragments, not published

POD, ALB = "k8s-pod.svg", "Res_Elastic-Load-Balancing_Application-Load-Balancer_48.svg"
CREDIT = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0", "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0)")


def credit_narrow(y):
    return (t(180, y, "Icons: AWS Architecture Icons;", "아이콘: AWS Architecture Icons,", 12, 400, "muted", "middle")
            + t(180, y + 16, "Kubernetes icons, CC BY 4.0", "Kubernetes 아이콘(CC BY 4.0)", 12, 400, "muted", "middle"))


def card(x, y, w, h, rows, cls="card"):
    """A card with text rows: (en, ko, size, weight, cls). Rows start 22 below the top, 18 apart."""
    s = rect(x, y, w, h, cls, 8)
    for i, (en, ko, size, weight, c) in enumerate(rows):
        s += t(x + 12, y + 22 + i * 18, en, ko, size, weight, c)
    return s


def pods(x, y, n=2, size=22):
    return "".join(icon(POD, x + i * (size + 4), y, size) for i in range(n))


# ============================================================================ Figure 1
# One TargetGroup, two owners. Panel layout is shared by the wide (two panels side by side) and the
# phone (stacked) versions; only the panel width changes.
def fig1_panel(x0, y0, w, after):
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
    s += card(lx, y0 + 44, cw, 88, [
        ("LBC", "LBC", 14, 700, "ink"),
        ("TargetGroupBinding", "TargetGroupBinding", 12, 400, "muted"),
        ("app platform team", "앱 플랫폼 팀", 12, 400, "muted"),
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
        s += t(x0 + 56, y0 + 311, "Each controller writes only its part", "컨트롤러마다 자기 부분만 써요", 12.5, 700, "ok")
        s += t(x0 + 56, y0 + 330, "Health check edits in Git still apply", "Git의 health check 변경은 반영돼요", 12, 400, "muted")
    else:
        s += t(x0 + 56, y0 + 311, "ACK deregisters the pod IPs LBC added", "LBC가 넣은 pod IP를 ACK가 지워요", 12.5, 700, "deny")
        s += t(x0 + 56, y0 + 330, "on its next reconcile of the TG", "TG를 다음에 reconcile할 때", 12, 400, "muted")
    return s


FIG1_LABEL = ("Figure 1. One TargetGroup with two owners. ACK owns the settings and LBC owns the target list. Without "
              "ignore-field-drift, ACK deregisters the pod IPs that LBC registered. With ignore-field-drift on spec.targets, "
              "each controller writes only its part",
              "그림 1. 주인이 둘인 TargetGroup 하나. 설정은 ACK가, target 목록은 LBC가 맡아요. ignore-field-drift가 없으면 "
              "LBC가 등록한 pod IP를 ACK가 지워요. spec.targets에 ignore-field-drift를 걸면 컨트롤러마다 자기 부분만 써요")
FIG_LINES = [("ok", "Writes the part it owns", "자기 부분을 씀"),
             ("deny", "Deregisters targets it did not add", "자기가 넣지 않은 target을 지움")]


def fig1_wide():
    s = fig1_panel(12, 12, 390, False) + fig1_panel(418, 12, 390, True)
    s += kit.line(12, 378, 808, 378)
    for i, r in enumerate(FIG_LINES):
        s += legend_line(12 + i * 300, 402, *r)
    s += legend_icon(12, 430, ALB, "Elastic Load Balancing (target group)", "Elastic Load Balancing (target group)", size=18)
    s += legend_icon(340, 430, POD, "Pod", "Pod", size=18)
    s += t(12, 454, *CREDIT, 12, 400, "muted")
    return svg(820, 464, s, *FIG1_LABEL, cls="bdk-wide")


def fig1_narrow():
    s = fig1_panel(8, 8, 344, False) + fig1_panel(8, 372, 344, True)
    for i, r in enumerate(FIG_LINES):
        s += legend_line(12, 748 + i * 22, *r)
    s += legend_icon(12, 800, ALB, "Target group (ELB)", "Target group (ELB)", size=18)
    s += legend_icon(200, 800, POD, "Pod", "Pod", size=18)
    s += credit_narrow(828)
    return svg(360, 852, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2
def fig2_panel(x0, y0, w, multi):
    cw = (w - 48) / 2
    ax, bx = x0 + 16, x0 + 32 + cw
    s = rect(x0, y0, w, 346, "card2", 10)
    if multi:
        s += t(x0 + 16, y0 + 28, "LBC vs LBC", "LBC와 LBC", 14, 700)
        s += t(x0 + 16, y0 + 46, "Two clusters, for example blue/green", "클러스터가 둘일 때(블루그린 등)", 12, 400, "muted")
        rows_a = [("LBC · blue", "LBC · blue", 14, 700, "ink"), ("blue cluster", "blue 클러스터", 12, 400, "muted"),
                  ("default: false", "기본값: false", 12, 700, "deny")]
        rows_b = [("LBC · green", "LBC · green", 14, 700, "ink"), ("green cluster", "green 클러스터", 12, 400, "muted"),
                  ("default: false", "기본값: false", 12, 700, "deny")]
    else:
        s += t(x0 + 16, y0 + 28, "ACK vs LBC", "ACK와 LBC", 14, 700)
        s += t(x0 + 16, y0 + 46, "Happens even with one cluster", "클러스터가 하나여도 생겨요", 12, 400, "muted")
        rows_a = [("ACK", "ACK", 14, 700, "ink"), ("TargetGroup CR", "TargetGroup CR", 12, 400, "muted"),
                  ("spec.targets: empty", "spec.targets: 비어 있음", 12, 700, "deny")]
        rows_b = [("LBC", "LBC", 14, 700, "ink"), ("TargetGroupBinding", "TargetGroupBinding", 12, 400, "muted"),
                  ("registers its pods", "자기 pod를 등록", 12, 400, "muted")]
    s += card(ax, y0 + 60, cw, 70, rows_a) + card(bx, y0 + 60, cw, 70, rows_b)
    s += rect(x0 + 16, y0 + 176, w - 32, 92, "card", 8) + icon(ALB, x0 + 24, y0 + 240, 22)
    s += t(x0 + 52, y0 + 256, "Target list of one TG", "TG 하나의 target 목록", 13, 700)
    zl, zr, zw = x0 + 24, x0 + 40 + cw, cw - 8
    if multi:
        for zx, en, ko in ((zl, "blue pod IPs", "blue pod IP"), (zr, "green pod IPs", "green pod IP")):
            s += rect(zx, y0 + 184, zw, 48, "card2", 8) + pods(zx + 8, y0 + 197, 1)
            s += t(zx + 36, y0 + 213, en, ko, 12, 600, "ink")
        # each LBC registers its own pods and deregisters the other cluster's
        s += path(f"M{ax + 30},{y0 + 130} L{ax + 30},{y0 + 182}", "ok")
        s += path(f"M{bx + cw - 30},{y0 + 130} L{bx + cw - 30},{y0 + 182}", "ok")
        # Two lanes: blue's deny runs at y+144 to the middle of the green zone, green's at y+162 to the blue zone.
        s += path(f"M{ax + cw - 30},{y0 + 130} L{ax + cw - 30},{y0 + 144} L{zr + zw / 2},{y0 + 144} L{zr + zw / 2},{y0 + 180}",
                  "deny", "stop")
        s += path(f"M{bx + 30},{y0 + 130} L{bx + 30},{y0 + 162} L{zl + zw / 2},{y0 + 162} L{zl + zw / 2},{y0 + 180}",
                  "deny", "stop")
        fix = (("Fix: multiClusterTargetGroup: true", "해결: multiClusterTargetGroup: true"),
               ("on every TGB that uses this TG", "이 TG를 쓰는 모든 TGB에"))
    else:
        s += rect(zl, y0 + 184, w - 48, 48, "card2", 8) + pods(zl + 8, y0 + 197, 3)
        s += t(zl + 90, y0 + 213, "pod IPs that LBC registered", "LBC가 등록한 pod IP", 12, 600, "ink")
        s += path(f"M{bx + cw / 2},{y0 + 130} L{bx + cw / 2},{y0 + 182}", "ok")
        s += path(f"M{ax + 30},{y0 + 130} L{ax + 30},{y0 + 180}", "deny", "stop")
        fix = (("Fix: ignore-field-drift: spec.targets", "해결: ignore-field-drift: spec.targets"),
               ("on the ACK TargetGroup CR", "ACK TargetGroup CR에"))
    s += rect(x0 + 16, y0 + 282, w - 32, 50, "okbox", 8) + mark(x0 + 36, y0 + 307, True)
    s += t(x0 + 56, y0 + 302, *fix[0], 12.5, 700, "ok") + t(x0 + 56, y0 + 321, *fix[1], 12, 400, "muted")
    return s


FIG2_LABEL = ("Figure 2. The two kinds of conflict over one TargetGroup's target list. ACK vs LBC happens even with one "
              "cluster and is fixed with ignore-field-drift on the ACK CR. LBC vs LBC happens with two clusters such as "
              "blue/green and is fixed with multiClusterTargetGroup: true on every TargetGroupBinding",
              "그림 2. TargetGroup 하나의 target 목록을 두고 생기는 두 종류의 다툼. ACK와 LBC의 다툼은 클러스터가 하나여도 "
              "생기고, ACK CR에 ignore-field-drift를 걸어 풀어요. LBC와 LBC의 다툼은 블루그린처럼 클러스터가 둘일 때 생기고, "
              "모든 TargetGroupBinding에 multiClusterTargetGroup: true를 켜서 풀어요")
FIG2_LINES = [("ok", "Registers its own targets", "자기 target을 등록"),
              ("deny", "Deregisters targets it did not register", "자기가 등록하지 않은 target을 지움")]


def fig2_wide():
    s = fig2_panel(12, 12, 390, False) + fig2_panel(418, 12, 390, True)
    s += kit.line(12, 372, 808, 372)
    for i, r in enumerate(FIG2_LINES):
        s += legend_line(12 + i * 300, 396, *r)
    s += legend_icon(12, 424, ALB, "Elastic Load Balancing (target group)", "Elastic Load Balancing (target group)", size=18)
    s += legend_icon(340, 424, POD, "Pod", "Pod", size=18)
    s += t(12, 448, *CREDIT, 12, 400, "muted")
    return svg(820, 458, s, *FIG2_LABEL, cls="bdk-wide")


def fig2_narrow():
    s = fig2_panel(8, 8, 344, False) + fig2_panel(8, 366, 344, True)
    for i, r in enumerate(FIG2_LINES):
        s += legend_line(12, 736 + i * 22, *r)
    s += legend_icon(12, 788, ALB, "Target group (ELB)", "Target group (ELB)", size=18)
    s += legend_icon(200, 788, POD, "Pod", "Pod", size=18)
    s += credit_narrow(816)
    return svg(360, 840, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 3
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
         "위에서부터 처음 맞는 칸으로 가요. adopt + read-only는 1번, adopt-or-create + read-only는 2번이에요."),
        ('"First pass" means the CR has no ACK finalizer yet. Steps 1 and 3 add it.',
         '"첫 reconcile"은 CR에 ACK finalizer가 아직 없는 상태예요. 1번과 3번이 finalizer를 달아요.')]
FIG3_LABEL = ("Figure 3. Branches in ACK runtime Sync. Before ReadOne: a malformed ignore path stops, the adoption path runs "
              "only without an ACK finalizer, and read-only skips EnsureTags. If AWS has no resource: adopt gives "
              "AdoptedResourceNotFound, read-only gives ReadOnlyResourceNotFound, otherwise create. If AWS has it, the first "
              "match wins: adopt, then read-only, then adopt-or-create, then update",
              "그림 3. ACK runtime Sync의 분기. ReadOne 전: ignore 경로가 잘못되면 멈추고, adoption 경로는 ACK finalizer가 없을 때만 "
              "타고, read-only면 EnsureTags를 건너뛰어요. AWS에 없으면 adopt는 AdoptedResourceNotFound, read-only는 "
              "ReadOnlyResourceNotFound, 그 밖은 생성이에요. AWS에 있으면 adopt, read-only, adopt-or-create, update 순서로 처음 맞는 칸으로 가요")


def pill(x, y, label, writes):
    w = 104
    return (rect(x, y - 15, w, 22, "card" if writes else "pill", 11)
            + t(x + w / 2, y, *label, 12, 700, "ink" if writes else "acc", "middle"))


def fig3_wide():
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
    return svg(820, 588, s, *FIG3_LABEL, cls="bdk-wide")


def fig3_narrow():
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
    foot = [("First match wins: adopt + read-only", "위에서부터 처음 맞는 칸으로 가요."),
            ("takes 1; adopt-or-create + read-only takes 2.", "adopt + read-only는 1번,"),
            ("First pass: no ACK finalizer yet.", "adopt-or-create + read-only는 2번."),
            ("Steps 1 and 3 add the finalizer.", "첫 reconcile: ACK finalizer가 아직 없음.")]
    for i, (en, ko) in enumerate(foot):
        s += t(8, 772 + i * 17, en, ko, 12, 400, "muted")
    s += legend_line(8, 852, "plain", "Checked in this order", "이 순서로 확인")
    return svg(360, 862, s, *FIG3_LABEL, cls="bdk-narrow")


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
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for n in ("fig1.en", "fig1.ko", "fig2.en", "fig2.ko", "fig3.en", "fig3.ko"):
        rep = inject(rep, n, written[f"{n}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
