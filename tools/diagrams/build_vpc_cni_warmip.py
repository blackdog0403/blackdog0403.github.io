"""Builds the figures of the post "Per-instance-size node IP cache (VPC CNI warm IP) with Kyverno".

    python3 tools/diagrams/build_vpc_cni_warmip.py

Writes the build fragments to tools/diagrams/out/vpc-cni-warmip-kyverno/ (not published; tools/ is
excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, how method 2 gets per-size values into aws-node (wide + phone layout)
    fig2.en.html / .ko     Figure 2, normal operation vs DR fallback, subnet IPs (wide + phone layout)
    fig3.en.html / .ko     Figure 3, what happens when admission fails (wide + phone layout)
    preview-figN.LANG.html one figure, wide layout, light mode, for screenshots of the figures
When assets/reports/vpc-cni-warmip-kyverno.html exists, it also puts the kit block and the figures
between its <!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers.
"""
import re
from pathlib import Path

import kit
from kit import group, icon, legend_icon, legend_line, lines, mark, num, path, rect, svg, t

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/vpc-cni-warmip-kyverno.html"
FRAGS = Path(__file__).resolve().parent / "out" / "vpc-cni-warmip-kyverno"  # build fragments, not published

POD, DS, API, NODE = "k8s-pod.svg", "k8s-ds.svg", "k8s-api.svg", "k8s-node.svg"
EC2G = "EC2-instance-contents_32.svg"
CREDIT = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0", "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0)")


def credit(x, y):
    return t(x, y, *CREDIT, 12, 400, "muted")


# ============================================================================ Figure 1
FIG1_LABEL = ("Figure 1. How admission gets per-size values into aws-node. Karpenter launches a node and labels its size. "
              "When the scheduler binds the aws-node Pod, the API server sends the binding to Kyverno: a ValidatingPolicy "
              "denies it until the node has a size label, and a MutatingPolicy adds WARM_IP_TARGET and MINIMUM_IP_TARGET "
              "for that size as annotations. The API server copies them to the Pod, aws-node reads them into its "
              "environment through the downward API, and ipamd keeps max(MINIMUM, Pods + WARM) IPs",
              "그림 1. admission으로 aws-node에 크기별 값을 넣는 흐름. Karpenter가 노드를 띄우고 크기 label을 붙입니다. "
              "scheduler가 aws-node Pod를 binding하면 API 서버가 그 요청을 Kyverno로 보냅니다. ValidatingPolicy는 노드에 "
              "크기 label이 생길 때까지 막고, MutatingPolicy는 그 크기의 WARM_IP_TARGET과 MINIMUM_IP_TARGET을 annotation으로 "
              "붙입니다. API 서버가 이를 Pod로 복사하고, aws-node가 downward API로 env에 읽어 ipamd가 "
              "max(MINIMUM, Pod + WARM)개의 IP를 유지합니다")
STEPS1 = [  # (number, icon, title, two detail lines) for the phone layout
    (1, NODE, ("Karpenter launches the node", "Karpenter가 노드를 띄움"),
     [("and adds the label instance-size = large", "크기 label instance-size = large가 붙음")]),
    (2, API, ("Scheduler binds aws-node", "scheduler가 aws-node를 binding"),
     [("API server sends pods/binding to Kyverno", "API 서버가 pods/binding을 Kyverno로 보냄")]),
    (3, None, ("Gate · ValidatingPolicy", "gate · ValidatingPolicy"),
     [("No size label yet: denied, retried in seconds", "크기 label이 아직 없으면 거부, 몇 초 뒤 재시도"),
      ("Size label (or node group label): allowed", "크기 label(또는 node group label)이 있으면 통과")]),
    (4, None, ("Values · MutatingPolicy", "값 넣기 · MutatingPolicy"),
     [("large → WARM 1 / MIN 3, others → 4 / 6", "large → WARM 1 / MIN 3, 그 밖 → 4 / 6"),
      ("added as annotations on the Binding", "Binding에 annotation으로 붙임")]),
    (5, API, ("API server copies them to the Pod", "API 서버가 Pod로 복사"),
     [("Binding annotations become Pod annotations", "Binding annotation이 Pod annotation이 됨")]),
    (6, DS, ("aws-node reads them", "aws-node가 읽음"),
     [("env via downward API:", "downward API로 env에:"),
      ("WARM_IP_TARGET, MINIMUM_IP_TARGET", "WARM_IP_TARGET, MINIMUM_IP_TARGET"),
      ("ipamd keeps max(MIN, Pods + WARM) IPs", "ipamd가 max(MIN, Pod + WARM)개 IP 유지")]),
]
LINES1 = [("route", "Admission call (pods/binding)", "admission 호출(pods/binding)"),
          ("ok", "Allowed, values applied", "통과, 값 적용"),
          ("deny", "Denied until the size label is there", "크기 label이 생길 때까지 거부")]


def fig1_wide():
    s = ""
    for x, h in ((110, ("New node", "새 노드")), (330, ("Kubernetes API server", "Kubernetes API 서버")),
                 (630, ("Admission (Kyverno here)", "admission(여기서는 Kyverno)"))):
        s += t(x, 18, *h, 13, 700, "muted", "middle")
    # node
    s += group("ec2", 10, 30, 200, 318, ("m6i.large", "m6i.large"), ("launched by Karpenter", "Karpenter가 띄운 노드"), ssize=12)
    s += num(190, 46, 1, "acc")
    s += rect(22, 76, 176, 50, "card2", 6)
    s += lines(32, 96, [("Node label", "노드 label", 12, 700, "ink"), ("instance-size = large", "instance-size = large", 12, 400, "muted")])
    s += rect(22, 140, 176, 106, "card", 8) + icon(DS, 30, 148, 28)
    s += t(64, 167, "aws-node Pod", "aws-node Pod", 13, 700)
    s += lines(32, 196, [("env from annotations", "env ← annotation", 12, 400, "ink"),
                         ("(downward API)", "(downward API)", 12, 400, "muted"),
                         ("WARM 1 / MIN 3", "WARM 1 / MIN 3", 12, 700, "acc")], 16)
    s += path("M110,246 L110,266", "ok") + num(128, 256, 6, "ok", 9)
    s += rect(22, 268, 176, 68, "card", 8)
    s += lines(32, 288, [("ipamd · IP pool =", "ipamd · IP 풀 =", 13, 700, "ink"), ("max(MIN, Pods + WARM)", "max(MIN, Pod + WARM)", 12, 400, "ink"),
                         ("3 Pods → 4 IPs", "Pod 3개 → IP 4개", 12, 400, "muted")], 17)
    # API server
    s += rect(250, 30, 160, 318, "card", 10) + icon(API, 258, 38, 30) + t(296, 59, "kube-apiserver", None, 13, 700)
    s += rect(262, 86, 136, 62, "card2", 6)
    s += lines(272, 106, [("pods/binding", "pods/binding", 12, 700, "ink"), ("aws-node → node", "aws-node → 노드", 12, 400, "muted")])
    s += rect(262, 226, 136, 80, "card2", 6)
    s += lines(272, 246, [("Copies Binding", "Binding annotation을", 12, 400, "ink"), ("annotations", "Pod로 복사", 12, 400, "ink"),
                          ("to the Pod", "", 12, 400, "ink")], 17)
    # admission
    s += rect(450, 30, 360, 318, "card", 10)
    s += t(466, 56, "Kyverno", None, 14, 700) + t(536, 56, "(any admission webhook)", "(다른 admission webhook도 가능)", 12, 400, "muted")
    s += rect(466, 74, 328, 104, "card2", 8)
    s += t(478, 96, "ValidatingPolicy · size gate", "ValidatingPolicy · 크기 gate", 13, 700)
    s += lines(478, 120, [("Size label or node group label on the node?", "노드에 크기 label이나 node group label이 있나?", 12, 400, "ink"),
                          ("No: deny, scheduler retries in seconds", "없음: 거부, scheduler가 몇 초 뒤 재시도", 12, 400, "deny"),
                          ("Yes: allow", "있음: 통과", 12, 400, "ok")], 18)
    s += rect(466, 192, 328, 142, "card2", 8)
    s += t(478, 214, "MutatingPolicy · values by size", "MutatingPolicy · 크기별 값", 13, 700)
    s += lines(478, 238, [("large → WARM 1 / MIN 3", "large → WARM 1 / MIN 3", 12, 700, "acc"),
                          ("4xlarge → WARM 4 / MIN 6", "4xlarge → WARM 4 / MIN 6", 12, 400, "ink"),
                          ("other sizes → WARM 4 / MIN 6 (default)", "그 밖의 크기 → WARM 4 / MIN 6(기본값)", 12, 400, "ink"),
                          ("Adds them as annotations on the Binding", "Binding에 annotation으로 붙임", 12, 400, "muted")], 19)
    # arrows and step badges
    s += path("M398,110 L464,110", "route") + num(431, 96, 2, "acc", 9)
    s += path("M466,160 L400,160", "deny", "stop") + num(431, 174, 3, "deny", 9)
    s += path("M466,266 L400,266", "ok") + num(431, 252, 4, "ok", 9)
    s += path("M262,290 L232,290 L232,196 L200,196", "ok") + num(232, 312, 5, "ok", 9)
    # legend
    s += kit.line(10, 364, 810, 364)
    for i, r in enumerate(LINES1):
        s += legend_line(10 + i * 270, 388, *r)
    for i, r in enumerate([(EC2G, "EC2 instance", "EC2 인스턴스"), (DS, "DaemonSet (aws-node)", "DaemonSet(aws-node)"),
                           (API, "API server", "API 서버")]):
        s += legend_icon(10 + i * 240, 418, *r, size=18)
    s += credit(10, 444)
    return svg(820, 452, s, *FIG1_LABEL, cls="bdk-wide")


def fig1_narrow():
    s, y = "", 6
    for n, ic, title, rows in STEPS1:
        h = 40 + 18 * len(rows)
        k = "deny" if n == 3 else ("acc" if n in (1, 2) else "ok")
        s += rect(8, y, 344, h, "card", 8) + num(26, y + 20, n, k, 10)
        x = 44
        if ic:
            s += icon(ic, 44, y + 6, 24)
            x = 74
        s += t(x, y + 25, *title, 13, 700)
        s += lines(20, y + 46, [(en, ko, 12, 400, "muted") for en, ko in rows], 18)
        y += h
        if n < 6:
            s += path(f"M180,{y} L180,{y + 14}", "plain")
            y += 16
    y += 28
    for j, r in enumerate(LINES1):
        s += legend_line(12, y + j * 22, *r)
    s += t(12, y + 76, *CREDIT, 12, 400, "muted")
    return svg(360, y + 84, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2
FIG2_LABEL = ("Figure 2. Subnet IPs in normal operation and after a DR fallback, with 3 regular Pods per node. Normally one "
              "large node holds 8 subnet IPs. When the same CPU runs on 8 small nodes with the same values (WARM 4 / MIN 6), "
              "each holds 8 and the total is 64. With lower values on the small nodes only (WARM 1 / MIN 3), each holds 5 "
              "and the total is 40",
              "그림 2. 노드당 일반 Pod 3개일 때 평소와 DR fallback 뒤의 서브넷 IP. 평소에는 큰 노드 1대가 서브넷 IP 8개를 "
              "씁니다. 같은 CPU를 작은 노드 8대로 채우면, 같은 값(WARM 4 / MIN 6)일 때 노드마다 8개, 합계 64개입니다. 작은 "
              "노드만 낮은 값(WARM 1 / MIN 3)을 주면 노드마다 5개, 합계 40개입니다")
CELL, GAP = 8, 3


def cells(x, y, pods, warm, prim):
    """One row of IP cells: Pod IP (filled), warm IP (dashed outline), ENI primary IP (dot)."""
    s, cx = "", x
    for _ in range(pods):
        s += rect(cx, y, CELL, CELL, "fill-acc", 1.5)
        cx += CELL + GAP
    for _ in range(warm):
        s += rect(cx, y, CELL, CELL, "ghost", 1.5)
        cx += CELL + GAP
    for _ in range(prim):
        s += f'<circle cx="{cx + CELL / 2}" cy="{y + CELL / 2}" r="{CELL / 2}" class="k-fill-line"/>'
        cx += CELL + GAP
    return s


def mini_node(x, y, name, warm, w=104):
    s = rect(x, y, w, 50, "g-ec2", 4) + icon(EC2G, x, y, 18) + t(x + 24, y + 14, name, None, 12, 700)
    return s + cells(x + 8, y + 28, 3, warm, 1)


PANELS2 = [  # (title, values line, warm IPs per small node, total line, total class)
    (("DR · same values everywhere", "DR · 전체 같은 값"), ("WARM 4 / MIN 6", "WARM 4 / MIN 6"), 4,
     ("8 nodes × 8 = 64 subnet IPs", "8대 × 8개 = 서브넷 IP 64개"), "ink"),
    (("DR · small nodes only lowered", "DR · 작은 노드만 낮춤"), ("WARM 1 / MIN 3", "WARM 1 / MIN 3"), 1,
     ("8 nodes × 5 = 40 subnet IPs (−24)", "8대 × 5개 = 서브넷 IP 40개(−24)"), "ok"),
]


def legend2(x, y, step_x=None, step_y=0):
    items = [("fill-acc", ("Pod IP", "Pod IP")), ("ghost", ("Warm IP (reserved, unused)", "warm IP(예비, 미사용)")),
             ("dot", ("ENI primary IP", "ENI primary IP"))]
    s = ""
    for i, (k, lab) in enumerate(items):
        xx, yy = (x + i * step_x, y) if step_x else (x, y + i * step_y)
        if k == "dot":
            s += f'<circle cx="{xx + 6}" cy="{yy - 4}" r="6" class="k-fill-line"/>'
        else:
            s += rect(xx, yy - 10, 12, 12, k, 2)
        s += t(xx + 20, yy, *lab, 12, 400, "muted")
    return s


def fig2_wide():
    s = ""
    # normal
    s += rect(10, 10, 172, 246, "card", 10)
    s += t(24, 34, "Normal", "평소", 14, 700) + t(24, 54, "1 large node", "큰 노드 1대", 12, 400, "muted")
    s += t(24, 72, "WARM 4 / MIN 6", "WARM 4 / MIN 6", 12, 700, "acc")
    s += mini_node(24, 98, "4xlarge", 4, 144)
    s += t(24, 182, "8 subnet IPs", "서브넷 IP 8개", 12, 700)
    s += t(24, 202, "3 Pods + 4 warm", "Pod 3 + warm 4", 12, 400, "muted")
    s += t(24, 220, "+ 1 ENI primary", "+ ENI primary 1", 12, 400, "muted")
    s += path("M182,132 L206,132", "plain")
    s += t(194, 120, "DR", None, 12, 700, "muted", "middle")
    # DR panels: 2 columns x 4 rows of compact nodes
    for p, (title, vals, warm, total, k) in enumerate(PANELS2):
        x0 = 208 + p * 306
        s += rect(x0, 10, 300, 246, "card" if p == 0 else "okbox", 10)
        s += t(x0 + 14, 34, *title, 14, 700) + t(x0 + 14, 54, "8 small nodes, same CPU", "같은 CPU, 작은 노드 8대", 12, 400, "muted")
        s += t(x0 + 14, 72, *vals, 12, 700, "acc")
        for i in range(8):
            col, row = i % 2, i // 2
            nx, ny = x0 + 14 + col * 140, 84 + row * 36
            s += rect(nx, ny, 132, 30, "g-ec2", 4) + t(nx + 8, ny + 19, "large", None, 12, 700)
            s += cells(nx + 42, ny + 11, 3, warm, 1)
        s += t(x0 + 14, 238, *total, 13, 700, k)
    s += kit.line(10, 270, 810, 270)
    s += legend2(10, 294, step_x=230)
    s += legend_icon(640, 294, EC2G, "EC2 instance", "EC2 인스턴스", size=18)
    s += credit(10, 322)
    return svg(820, 330, s, *FIG2_LABEL, cls="bdk-wide")


def fig2_narrow():
    s = ""
    s += rect(8, 6, 344, 112, "card", 10)
    s += t(22, 30, "Normal · 1 large node", "평소 · 큰 노드 1대", 13, 700) + t(22, 48, "WARM 4 / MIN 6", None, 12, 700, "acc")
    s += rect(22, 60, 172, 30, "g-ec2", 4) + t(30, 79, "4xlarge", None, 12, 700) + cells(84, 71, 3, 4, 1)
    s += t(22, 108, "8 subnet IPs", "서브넷 IP 8개", 12, 700)
    y = 130
    for p, (title, vals, warm, total, k) in enumerate(PANELS2):
        s += rect(8, y, 344, 222, "card" if p == 0 else "okbox", 10)
        s += t(22, y + 24, *title, 13, 700) + t(22, y + 42, *vals, 12, 700, "acc")
        for i in range(8):
            col, row = i % 2, i // 2
            nx, ny = 22 + col * 162, y + 56 + row * 36
            s += rect(nx, ny, 154, 30, "g-ec2", 4) + t(nx + 8, ny + 19, "large", None, 12, 700)
            s += cells(nx + 52, ny + 11, 3, warm, 1)
        s += t(22, y + 208, *total, 12, 700, k)
        y += 234
    s += legend2(14, y + 14, step_y=22)
    s += legend_icon(14, y + 84, EC2G, "EC2 instance", "EC2 인스턴스", size=18)
    s += t(14, y + 110, *CREDIT, 12, 400, "muted")
    return svg(360, y + 118, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 3
FIG3_LABEL = ("Figure 3. What happens to a new node's aws-node when admission fails. Normal: values applied, Ready in about "
              "30 s. Admission unreachable with failurePolicy Fail: binding is denied and the node stays NotReady, then "
              "recovers by itself with the right values. Unreachable with Ignore, or Kyverno scaled to 0 (it removes its "
              "webhooks): the node is Ready but aws-node runs on the defaults until it is restarted. Other Pods were not "
              "affected in any case",
              "그림 3. admission 장애 때 새 노드의 aws-node. 정상이면 값이 들어가고 약 30초에 Ready. admission 응답 불가 + "
              "failurePolicy Fail이면 binding이 거부돼 노드가 NotReady로 남고, 복구되면 맞는 값으로 저절로 회복. 응답 불가 + "
              "Ignore이거나 Kyverno를 replica 0으로 내리면(webhook 삭제) 노드는 Ready지만 aws-node는 재시작 전까지 기본값으로 "
              "동작. 어느 경우든 다른 Pod는 영향 없음")
ROWS3 = [
    dict(ok=(True, True, True), s=(("Normal", "정상"), ("Admission answers", "admission 응답 정상")),
         b=(("Values added", "값이 들어감"), ("WARM 1 / MIN 3", "WARM 1 / MIN 3")),
         n=(("Ready in ~30 s", "약 30초에 Ready"), ("IP pool 4", "IP 풀 4개")),
         r=(("Nothing to recover", "회복할 것 없음"), ("", ""))),
    dict(ok=(False, False, True), s=(("Unreachable · Fail", "응답 불가 · Fail"), ("Service has no endpoints", "Service 엔드포인트 없음")),
         b=(("Denied, retried", "거부, 계속 재시도"), ("15 times in 2 min", "2분 동안 15회")),
         n=(("NotReady 2+ min", "2분 넘게 NotReady"), ("cni plugin not initialized", "cni plugin not initialized")),
         r=(("Recovers by itself", "저절로 회복"), ("bound in 4 s, Ready in 20 s", "4초에 배치, 20초에 Ready"))),
    dict(ok=(False, False, False), s=(("Unreachable · Ignore", "응답 불가 · Ignore"), ("Service has no endpoints", "Service 엔드포인트 없음")),
         b=(("No policy applied", "정책 없이 통과"), ("no annotations", "annotation 없음")),
         n=(("Ready at once", "바로 Ready"), ("defaults · IP pool 18", "기본값 · IP 풀 18개")),
         r=(("Stays on defaults", "기본값 그대로"), ("until aws-node restarts", "aws-node 재시작 전까지"))),
    dict(ok=(False, False, False), s=(("Kyverno at 0 replicas", "Kyverno replica 0"), ("Kyverno deletes webhooks", "Kyverno가 webhook 삭제")),
         b=(("No policy applied", "정책 없이 통과"), ("no annotations", "annotation 없음")),
         n=(("Ready at once", "바로 Ready"), ("defaults · IP pool 18", "기본값 · IP 풀 18개")),
         r=(("Stays on defaults", "기본값 그대로"), ("until aws-node restarts", "aws-node 재시작 전까지"))),
]
NOTE3 = ("In every case, Pods other than aws-node were scheduled as usual: the policy matches only aws-node-* bindings in kube-system.",
         "어느 경우든 aws-node가 아닌 Pod는 정상 배치됐어요. 정책이 kube-system의 aws-node-* binding만 대상으로 하기 때문이에요.")
LINES3 = [("ok", "As intended", "의도대로 동작"), ("deny", "Node unusable or wrong values", "노드를 못 쓰거나 값이 틀림")]


def card3(x, y, w, pair, ok, with_mark=True):
    (title, sub) = pair
    k = "ok" if ok else "deny"
    s = rect(x, y, w, 70, "okbox" if ok else "denybox", 8)
    tx = x + 12
    if with_mark:
        s += mark(x + 20, y + 22, ok, 10)
        tx = x + 38
    s += t(tx, y + 27, *title, 13, 700, k)
    if sub[0]:
        s += t(x + 12, y + 52, *sub, 12, 400, "ink")
    return s


def fig3_wide():
    s = ""
    for x, h in ((95, ("Situation", "상황")), (295, ("aws-node binding", "aws-node binding")),
                 (505, ("New node", "새 노드")), (715, ("After admission is back", "admission이 돌아온 뒤"))):
        s += t(x, 18, *h, 13, 700, "muted", "middle")
    for i, r in enumerate(ROWS3):
        y = 30 + i * 84
        cy = y + 35
        s += rect(10, y, 170, 70, "card", 8) + t(22, y + 27, *r["s"][0], 13, 700) + t(22, y + 52, *r["s"][1], 12, 400, "muted")
        s += path(f"M180,{cy} L198,{cy}", "plain")
        s += card3(200, y, 190, r["b"], r["ok"][0])
        s += path(f"M390,{cy} L408,{cy}", "ok" if r["ok"][0] else "deny")
        s += card3(410, y, 190, r["n"], r["ok"][1])
        s += path(f"M600,{cy} L618,{cy}", "ok" if r["ok"][1] else "deny")
        s += card3(620, y, 190, r["r"], r["ok"][2])
    y = 30 + 4 * 84
    s += t(10, y + 10, *NOTE3, 12, 400, "ink")
    s += kit.line(10, y + 26, 810, y + 26)
    for i, r in enumerate(LINES3):
        s += legend_line(10 + i * 270, y + 50, *r)
    s += credit(10, y + 76)
    return svg(820, y + 84, s, *FIG3_LABEL, cls="bdk-wide")


def fig3_narrow():
    s, y = "", 6
    for r in ROWS3:
        s += rect(8, y, 344, 168, "card", 10)
        s += t(22, y + 24, *r["s"][0], 13, 700) + t(22, y + 42, *r["s"][1], 12, 400, "muted")
        for j, key in enumerate(("b", "n", "r")):
            ok = r["ok"][j]
            yy = y + 66 + j * 34
            s += mark(32, yy - 4, ok, 9)
            s += t(48, yy, *r[key][0], 12, 700, "ok" if ok else "deny")
            if r[key][1][0]:
                s += t(48, yy + 15, *r[key][1], 12, 400, "muted")
        y += 180
    s += t(12, y + 6, "Other Pods were not affected in any case.", "어느 경우든 다른 Pod는 영향이 없었어요.", 12, 400, "ink")
    for j, r in enumerate(LINES3):
        s += legend_line(12, y + 32 + j * 22, *r)
    s += t(12, y + 84, *CREDIT, 12, 400, "muted")
    return svg(360, y + 92, s, *FIG3_LABEL, cls="bdk-narrow")


# ============================================================================ pages
PREVIEW = """<!doctype html>
<html lang="{lang}" data-lang="{lang}" data-bs-theme="light">
<head><meta charset="utf-8">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>html,body{{margin:0;background:#ffffff}} .w{{width:{w}px;box-sizing:border-box;padding:12px}}</style>
<style>
{css}
</style></head>
<body>{sprite}<div class="w">{fig}</div></body></html>
"""


def resp(*svgs):
    return '<div class="bdk-resp">' + "".join(svgs) + "</div>"


def inject(text, name, content):
    pat = re.compile(rf"(<!-- bdk:{re.escape(name)} -->)(.*?)(<!-- /bdk:{re.escape(name)} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"marker <!-- bdk:{name} --> not found in {REPORT.name}")
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(3), text, count=1)


FIGS = {1: (fig1_wide, fig1_narrow), 2: (fig2_wide, fig2_narrow), 3: (fig3_wide, fig3_narrow)}


def main():
    FRAGS.mkdir(parents=True, exist_ok=True)
    written = {}
    kit.reset()
    for lang in ("en", "ko"):
        kit.set_lang(lang)
        for n, (wide, narrow) in FIGS.items():
            written[f"fig{n}.{lang}.html"] = resp(wide(), narrow())
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    # one page per figure and language: wide layout only, light mode, for screenshots
    for lang in ("en", "ko"):
        for n, (wide, _) in FIGS.items():
            kit.reset()
            kit.set_lang(lang)
            fig = wide()
            w = int(re.search(r'viewBox="0 0 (\d+)', fig).group(1))
            written[f"preview-fig{n}.{lang}.html"] = PREVIEW.format(lang=lang, w=w + 24, css=kit.css(),
                                                                     sprite=kit.sprite(), fig=fig)
    kit.set_lang(None)
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")
    if REPORT.exists():
        rep = REPORT.read_text(encoding="utf-8")
        rep = inject(rep, "css", f"<style>\n{css}\n</style>")
        rep = inject(rep, "sprite", sprite)
        for n in FIGS:
            for lang in ("en", "ko"):
                rep = inject(rep, f"fig{n}.{lang}", written[f"fig{n}.{lang}.html"])
        REPORT.write_text(rep, encoding="utf-8")
    for f in sorted(FRAGS.iterdir()):
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
