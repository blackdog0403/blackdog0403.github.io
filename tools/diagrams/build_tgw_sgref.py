"""Builds every figure of the post "Transit Gateway security group referencing works with security
groups for Pods" and puts them into the report.

    python3 tools/diagrams/build_tgw_sgref.py

Writes the published page
    assets/reports/tgw-sg-referencing-pods-assets/fig1-detailed.html
                           Figure 1, detailed, as a standalone page (?lang=en|ko, light/dark)
copies the kit block and the six figures into assets/reports/tgw-sg-referencing-pods.html
between the <!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/tgw-sg-referencing-pods/ (not published; tools/ is excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, concept (wide + phone layout), one per language block
    fig2.en.html / .ko     Figure 2, strict vs standard mode (wide + phone layout)
    fig3.en.html / .ko     Figure 3, without vs with a Network Firewall endpoint on the path (wide + phone layout)
"""
import re
from pathlib import Path

import kit
from kit import attach, group, icon, legend_icon, legend_line, lines, mark, num, path, rect, svg, t, tag

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/tgw-sg-referencing-pods.html"
PAGES = REPO / "assets/reports/tgw-sg-referencing-pods-assets"  # published
FRAGS = Path(__file__).resolve().parent / "out" / "tgw-sg-referencing-pods"  # build fragments, not published
POST_URL = "/networking/tgw-sg-referencing-pods/"

POD, ENI, TGW = "k8s-pod.svg", "Res_Amazon-VPC_Elastic-Network-Interface_48.svg", "Arch_AWS-Transit-Gateway_48.svg"
ATT, EKS, EC2 = "Res_AWS-Transit-Gateway_Attachment_48.svg", "Arch_Amazon-Elastic-Kubernetes-Service_48.svg", "Arch_Amazon-EC2_48.svg"
RT, NAT, FL = "Res_Amazon-VPC_Router_48.svg", "Res_Amazon-VPC_NAT-Gateway_48.svg", "Res_Amazon-VPC_Flow-Logs_48.svg"
VPC, SUB, EC2G = "Virtual-private-cloud-VPC_32.svg", "Private-subnet_32.svg", "EC2-instance-contents_32.svg"
NFW = "Res_AWS-Network-Firewall_Endpoints_48.svg"
# Short aliases for the tests, the same as in the report text: (EN, KO)
ALIAS = {1: ("Pod with sg-pod", "sg-pod가 붙은 Pod"), 2: ("Pod without a Pod SG", "Pod SG가 없는 Pod"),
         3: ("Referencing turned off", "참조를 끈 경우"),
         "4a": ("Standard mode, sg-pod rule only", "standard 모드, sg-pod 규칙만"),
         "4b": ("Standard mode, node SG rule added", "standard 모드, 노드 SG 규칙 추가"),
         "nfw": ("NFW endpoint path inside the VPC", "VPC 안 NFW endpoint 경로")}
NAME = {"nfw": ("NFW test", "NFW 테스트")}  # tests without a number


def label(n, lang):
    """Full test label as used in the report, e.g. "Test 1 · Pod with sg-pod"."""
    en, ko = NAME.get(n, (f"Test {n}", f"테스트 {n}"))
    return f"{en} · {ALIAS[n][0]}" if lang == "en" else f"{ko} · {ALIAS[n][1]}"


CREDIT = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0", "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0)")


def credit_narrow(y):
    return (t(180, y, "Icons: AWS Architecture Icons;", "아이콘: AWS Architecture Icons,", 12, 400, "muted", "middle")
            + t(180, y + 16, "Kubernetes icons, CC BY 4.0", "Kubernetes 아이콘(CC BY 4.0)", 12, 400, "muted", "middle"))


# ============================================================================ Figure 1, detailed
def fig1_detailed():
    s = group("vpc", 16, 16, 624, 540, ("VPC A", "VPC A"), ("10.50.0.0/16", "10.50.0.0/16"))
    s += icon(EKS, 300, 22, 26) + t(332, 34, "Amazon EKS 1.35 cluster", "Amazon EKS 1.35 클러스터", 12.5, 700)
    s += t(332, 50, "strict mode · EXTERNALSNAT=true", "strict 모드 · EXTERNALSNAT=true", 11, 400, "muted")

    s += group("ec2", 28, 84, 214, 330, ("EKS node", "EKS 노드"), ("m5.large · trunk ENI on", "m5.large · trunk ENI 사용"))
    # Each Pod card starts with its test badge and alias; the arrow below leaves the card.
    s += rect(44, 128, 182, 112, "card", 6) + num(60, 145, 1, "ok", 9) + t(75, 149.5, *ALIAS[1], 11.5, 700, "ok")
    s += icon(POD, 52, 162, 34)
    s += lines(94, 176, [("with-sg Pod", "with-sg Pod", 14, 700, "ink"),
                          ("SecurityGroupPolicy:", "SecurityGroupPolicy:", 11, 400, "muted"),
                          ("sg-pod", "sg-pod", 11, 600, "ink"), ("10.50.1.67", "10.50.1.67", 11, 400, "muted")], 16)
    s += rect(44, 278, 182, 112, "card", 6) + num(60, 295, 2, "deny", 9) + t(75, 299.5, *ALIAS[2], 11.5, 700, "deny")
    s += icon(POD, 52, 312, 34)
    s += lines(94, 326, [("no-sg Pod", "no-sg Pod", 14, 700, "ink"),
                          ("no SecurityGroupPolicy", "SecurityGroupPolicy 없음", 11, 400, "muted"),
                          ("node SG only", "노드 SG만", 11, 600, "ink"), ("10.50.1.22", "10.50.1.22", 11, 400, "muted")], 16)
    s += rect(28, 440, 214, 96, "ghost", 6) + icon(NAT, 38, 456, 30)
    s += lines(76, 466, [("NAT gateway", "NAT 게이트웨이", 12.5, 700, "ink"),
                         ("public subnet, image pulls", "퍼블릭 서브넷, 이미지 받기용", 11, 400, "muted"),
                         ("not on the test path", "테스트 경로와 무관", 11, 400, "muted")], 17)

    s += group("subnet", 298, 84, 196, 452, ("Private subnet", "프라이빗 서브넷"), ("10.50.1.0/24", "10.50.1.0/24"))
    s += rect(310, 132, 172, 124, "card", 6) + t(396, 148, "Trunk ENI", "Trunk ENI", 11.5, 700, "ink", "middle")
    s += rect(318, 158, 156, 90, "branch", 6) + icon(ENI, 323, 166, 28)
    s += lines(356, 176, [("Branch ENI", "Branch ENI", 13, 700, "ink"),
                          ("with-sg Pod IP", "with-sg Pod IP", 11, 400, "muted"),
                          ("SG: sg-pod", "SG: sg-pod", 11, 600, "ink"),
                          ("+ cluster SG", "+ 클러스터 SG", 11, 600, "ink")], 16)
    s += rect(310, 282, 172, 112, "card", 6) + icon(ENI, 316, 290, 28)
    s += lines(350, 304, [("Node ENI", "노드 ENI", 13, 700, "ink"),
                          ("node IP 10.50.1.9", "노드 IP 10.50.1.9", 11, 400, "muted"),
                          ("+ secondary IPs", "+ 보조 IP", 11, 400, "muted"),
                          ("(no-sg Pod uses one)", "(no-sg Pod가 사용)", 11, 400, "muted"),
                          ("SG: node SG", "SG: 노드 SG", 11, 600, "ink")], 16)
    s += rect(310, 420, 172, 100, "card", 6) + icon(RT, 316, 428, 26)
    s += lines(348, 446, [("Route table", "라우팅 테이블", 12.5, 700, "ink"),
                          ("10.60.0.0/16 → TGW", "10.60.0.0/16 → TGW", 11, 400, "muted"),
                          ("0.0.0.0/0 → NAT", "0.0.0.0/0 → NAT", 11, 400, "muted")], 18)
    s += attach(310, 146, 242) + attach(310, 296, 242)
    # Centred in the 54-unit gap between the node and subnet borders, above the port.
    s += t(270, 128, "attached", "연결됨", 11, 600, "line-t", "middle")

    s += group("subnet", 504, 176, 120, 236, ("TGW subnet", "TGW 서브넷"), ("10.50.100.0/28", "10.50.100.0/28"))
    s += icon(ATT, 544, 214, 40)
    s += t(564, 272, "Attachment A", "Attachment A", 12, 700, "ink", "middle")
    s += t(564, 288, "SG referencing on", "보안 그룹 참조 켬", 11, 400, "muted", "middle")
    # Test 3 badge and alias, two lines. The pill starts right of the test 2 path's vertical (x=512).
    s += rect(520, 312, 98, 52, "pill", 6) + num(532, 338, 3, "acc", 9)
    s += t(545, 334, "Referencing", "참조를", 11, 700, "acc")
    s += t(545, 350, "turned off", "끈 경우", 11, 700, "acc")

    s += icon(TGW, 666, 206, 56)
    s += t(694, 282, "Transit Gateway", "Transit Gateway", 12.5, 700, "ink", "middle")
    s += t(694, 298, "SG referencing on", "보안 그룹 참조 켬", 11, 400, "muted", "middle")

    s += group("vpc", 748, 16, 436, 540, ("VPC B", "VPC B"), ("10.60.0.0/16", "10.60.0.0/16"))
    s += group("subnet", 764, 176, 120, 236, ("TGW subnet", "TGW 서브넷"), ("10.60.100.0/28", "10.60.100.0/28"))
    s += icon(ATT, 804, 214, 40)
    s += t(824, 272, "Attachment B", "Attachment B", 12, 700, "ink", "middle")
    s += t(824, 288, "SG referencing on", "보안 그룹 참조 켬", 11, 400, "muted", "middle")

    s += group("subnet", 900, 84, 270, 452, ("Private subnet", "프라이빗 서브넷"), ("10.60.1.0/24", "10.60.1.0/24"))
    s += rect(912, 186, 112, 104, "card", 6) + icon(ENI, 917, 194, 28)
    s += lines(950, 212, [("ENI", "ENI", 13, 700, "ink"), ("10.60.1.15", "10.60.1.15", 11, 400, "muted")], 16)
    s += t(920, 254, "SG: sg-db", "SG: sg-db", 11, 600, "ink")
    s += t(920, 272, "target ENI", "대상 ENI", 11, 400, "muted")
    s += group("ec2", 1042, 150, 116, 150, ("Target", "대상"), ("t4g.nano", "t4g.nano"))
    s += lines(1056, 222, [(":8080", ":8080", 15, 700, "ink"), ("python3", "python3", 11, 400, "muted"),
                           ("http.server", "http.server", 11, 400, "muted")], 18)
    s += attach(1024, 204, 1042)
    s += rect(912, 318, 246, 112, "card2", 6)
    s += lines(926, 342, [("sg-db inbound rules", "sg-db 인바운드 규칙", 13, 700, "ink"),
                          ("TCP 8080 ← source sg-pod", "TCP 8080 ← 출발지 sg-pod", 12.5, 600, "ink"),
                          ("(SG ID in VPC A, across TGW)", "(VPC A의 보안 그룹 ID, TGW 너머)", 11, 400, "muted"),
                          ("No CIDR rule", "CIDR 규칙 없음", 11, 400, "muted")], 21)
    s += rect(912, 444, 246, 76, "card", 6) + icon(FL, 920, 460, 32)
    s += lines(962, 468, [("VPC Flow Logs", "VPC Flow Logs", 12.5, 700, "ink"),
                          ("on this subnet:", "이 서브넷에서 기록:", 11, 400, "muted"),
                          ("srcaddr, action", "srcaddr, action", 11, 400, "muted")], 17)

    s += path("M226,198 L316,198", "ok")
    s += path("M226,350 L308,350", "deny")
    s += path("M474,228 L542,228", "ok")
    # x=512 keeps the vertical left of the "Attachment A" labels (they start at about x=517).
    s += path("M482,356 L512,356 L512,240 L542,240", "deny")
    s += path("M586,234 L664,234", "route") + path("M724,234 L802,234", "route") + path("M846,234 L910,234", "route")
    s += t(694, 178, "same route for", "세 테스트 모두", 11, 400, "muted", "middle")
    s += t(694, 192, "tests 1–3", "같은 경로", 11, 400, "muted", "middle")

    cards = [(16, 1, True, ("Allowed", "허용"),
              ("with-sg Pod, from its branch ENI (sg-pod)", "with-sg Pod, branch ENI(sg-pod)에서 출발"),
              ("HTTP 200 · Flow Logs: Pod IP, ACCEPT", "HTTP 200 · Flow Logs: Pod IP, ACCEPT")),
             (408, 2, False, ("Blocked", "차단"),
              ("no-sg Pod, from the node ENI (node SG only)", "no-sg Pod, 노드 ENI(노드 SG만)에서 출발"),
              ("timeout · Flow Logs: Pod IP, REJECT", "timeout · Flow Logs: Pod IP, REJECT")),
             (800, 3, False, ("Blocked", "차단"),
              ("with-sg Pod, referencing off on attachment A", "with-sg Pod, attachment A에서 참조를 끔"),
              ("timeout · Flow Logs: Pod IP, REJECT", "timeout · Flow Logs: Pod IP, REJECT"))]
    for x, n, ok, res, l1, l2 in cards:
        k = "ok" if ok else "deny"
        s += rect(x, 572, 384, 84, "okbox" if ok else "denybox", 8) + mark(x + 24, 598, ok)
        s += t(x + 44, 603, label(n, "en"), label(n, "ko"), 14, 700, k) + t(x + 368, 603, *res, 14, 700, k, "end")
        s += t(x + 16, 627, *l1, 12, 400, "ink") + t(x + 16, 645, *l2, 12, 600, "muted")
    s += t(600, 680, "Return traffic is allowed by connection tracking, so sg-db needs no outbound rule.",
           "응답 트래픽은 연결 추적으로 허용되므로 sg-db에 아웃바운드 규칙이 필요 없습니다.", 12, 400, "muted", "middle")

    s += kit.line(16, 700, 1184, 700)
    row1 = [(VPC, "VPC", "VPC"), (SUB, "Private subnet", "프라이빗 서브넷"), (EC2G, "EC2 instance", "EC2 인스턴스"),
            (EKS, "Amazon EKS", "Amazon EKS"), (POD, "Pod", "Pod"), (ENI, "ENI", "ENI")]
    row2 = [(TGW, "Transit Gateway", "Transit Gateway"), (ATT, "TGW attachment", "TGW attachment"),
            (RT, "Route table", "라우팅 테이블"), (FL, "VPC Flow Logs", "VPC Flow Logs"), (NAT, "NAT gateway", "NAT 게이트웨이")]
    for i, r in enumerate(row1):
        s += legend_icon(16 + i * 196, 726, *r, fs=11.5)
    for i, r in enumerate(row2):
        s += legend_icon(16 + i * 196, 754, *r, fs=11.5)
    lns = [("ok", "Allowed path (test 1)", "허용 경로(테스트 1)"), ("deny", "Blocked path (tests 2, 3)", "차단 경로(테스트 2, 3)"),
           ("route", "Shared route through TGW", "TGW를 지나는 공통 경로"), ("attach", "ENI attached to the node (■ = port)", "노드에 연결된 ENI(■ = 포트)")]
    for i, r in enumerate(lns):
        s += legend_line(16 + i * 294, 782, *r, fs=11.5)
    s += t(16, 806, *CREDIT, 11, 400, "muted")
    return svg(1200, 816, s, "Figure 1, detailed. Test setup: VPC A with an EKS node and two Pods, a Transit Gateway, and VPC B "
               "with the target EC2 instance. Test 1 · Pod with sg-pod is allowed; Test 2 · Pod without a Pod SG and "
               "Test 3 · Referencing turned off are blocked",
               "그림 1 자세히 보기. 테스트 구성: EKS 노드와 Pod 두 개가 있는 VPC A, Transit Gateway, 대상 EC2 인스턴스가 있는 VPC B. "
               "테스트 1 · sg-pod가 붙은 Pod는 허용되고, 테스트 2 · Pod SG가 없는 Pod와 테스트 3 · 참조를 끈 경우는 차단됩니다")


# ============================================================================ Figure 1, concept
LANES = [  # (test, ok, title, sub, extra, result, detail)
    (1, True, ("with-sg Pod", "with-sg Pod"), ("SG: sg-pod (branch ENI)", "SG: sg-pod (branch ENI)"), None,
     ("Allowed", "허용"), ("HTTP 200", "HTTP 200")),
    (2, False, ("no-sg Pod", "no-sg Pod"), ("SG: node SG (node ENI)", "SG: 노드 SG (노드 ENI)"), None,
     ("Blocked", "차단"), ("timeout", "timeout")),
    (3, False, ("with-sg Pod", "with-sg Pod"), ("SG: sg-pod (branch ENI)", "SG: sg-pod (branch ENI)"),
     ("attachment A: referencing off", "attachment A: 참조 끔"), ("Blocked", "차단"), ("timeout", "timeout")),
]
FIG1_LABEL = ("Figure 1. Test setup: three tests from Pods in VPC A through the Transit Gateway to the target in VPC B. "
              "Test 1 · Pod with sg-pod is allowed; Test 2 · Pod without a Pod SG and Test 3 · Referencing turned off are blocked",
              "그림 1. 테스트 구성: VPC A의 Pod에서 Transit Gateway를 지나 VPC B의 대상으로 가는 세 테스트. "
              "테스트 1 · sg-pod가 붙은 Pod는 허용되고, 테스트 2 · Pod SG가 없는 Pod와 테스트 3 · 참조를 끈 경우는 차단됩니다")


def fig1_wide():
    s = group("vpc", 12, 12, 272, 488, ("VPC A", "VPC A"), ("10.50.0.0/16", "10.50.0.0/16"), ssize=12)
    s += icon(EKS, 28, 64, 34) + t(70, 79, "Amazon EKS", "Amazon EKS", 14, 700)
    s += t(70, 96, "strict mode, EXTERNALSNAT=true", "strict 모드, EXTERNALSNAT=true", 12, 400, "muted")
    s += rect(302, 20, 124, 472, "card2", 12) + icon(TGW, 340, 30, 48)
    s += t(364, 98, "Transit Gateway", "Transit Gateway", 13, 700, "ink", "middle")
    s += t(364, 114, "SG referencing on", "보안 그룹 참조 켬", 12, 400, "muted", "middle")
    s += group("vpc", 444, 12, 364, 488, ("VPC B", "VPC B"), ("10.60.0.0/16", "10.60.0.0/16"), ssize=12)
    s += rect(604, 60, 190, 426, "g-ec2", 0) + icon(EC2G, 604, 60, 28)
    s += t(640, 78, "Target EC2", "대상 EC2", 13, 700) + t(640, 95, "t4g.nano · :8080", "t4g.nano · :8080", 12, 400, "muted")
    s += rect(616, 132, 166, 140, "card2", 8)
    s += lines(628, 156, [("sg-db inbound", "sg-db 인바운드", 13, 700, "ink"), ("TCP 8080", "TCP 8080", 13, 400, "ink"),
                          ("← sg-pod only", "← sg-pod만", 14, 700, "ok"), ("no CIDR rule", "CIDR 규칙 없음", 12, 400, "muted")], 26)
    s += icon(FL, 616, 300, 34) + lines(658, 314, [("Flow Logs", "Flow Logs", 12.5, 700, "ink"),
                                                    ("Pod IP, ACCEPT", "Pod IP, ACCEPT", 12, 400, "muted"),
                                                    ("or REJECT", "또는 REJECT", 12, 400, "muted")], 16)
    for i, (n, ok, title, sub, extra, res, res2) in enumerate(LANES):
        y = 140 + i * 120
        cy = y + 59
        k = "ok" if ok else "deny"
        s += rect(28, y, 240, 100, "card", 8) + num(44, y + 17, n, k, 11) + t(62, y + 22, *ALIAS[n], 13, 700, k)
        s += icon(POD, 38, y + 38, 42)
        s += t(90, y + 54, *title, 15, 700) + t(90, y + 72, *sub, 12, 400, "muted")
        if extra:
            s += t(90, y + 89, *extra, 12, 700, "acc")
        s += path(f"M268,{cy} L602,{cy}", "ok") if ok else path(f"M268,{cy} L590,{cy}", "deny", "stop")
        if extra:
            s += rect(338, cy - 12, 52, 24, "pill", 12) + t(364, cy + 5, "off", "off", 12, 700, "acc", "middle")
        s += mark(470, cy - 22, ok, 10) + t(488, cy - 17, *res, 13.5, 700, "ok" if ok else "deny")
        s += t(488, cy + 20, *res2, 12, 400, "muted")
    s += t(410, 522, "Return traffic is allowed by connection tracking.", "응답 트래픽은 연결 추적으로 허용됩니다.", 12, 400, "muted", "middle")
    items = [(VPC, "VPC", "VPC"), (EKS, "Amazon EKS", "Amazon EKS"), (POD, "Pod", "Pod"),
             (TGW, "Transit Gateway", "Transit Gateway"), (EC2G, "EC2 instance", "EC2 인스턴스"), (FL, "Flow Logs", "Flow Logs")]
    for i, r in enumerate(items):
        s += legend_icon(12 + i * 134, 552, *r, size=18)
    s += t(12, 576, *CREDIT, 12, 400, "muted")
    return svg(820, 586, s, *FIG1_LABEL, cls="bdk-wide")


def fig1_narrow():
    s = ""
    cols = [(60, POD, ("VPC A", "VPC A"), ("EKS Pods", "EKS Pod")), (180, TGW, ("Transit Gateway", "Transit Gateway"), ("SG ref on", "참조 켬")),
            (300, EC2, ("VPC B", "VPC B"), ("EC2 :8080", "EC2 :8080"))]
    for x, ic, l1, l2 in cols:
        s += icon(ic, x - 20, 10, 40) + t(x, 68, *l1, 13, 700, "ink", "middle") + t(x, 85, *l2, 12, 400, "muted", "middle")
    s += rect(12, 100, 336, 54, "card2", 8)
    s += t(24, 122, "sg-db inbound: TCP 8080 ← sg-pod", "sg-db 인바운드: TCP 8080 ← sg-pod", 13, 700)
    s += t(24, 142, "No CIDR rule. VPC Flow Logs on the target subnet.", "CIDR 규칙 없음. 대상 서브넷에 Flow Logs 설정.", 12, 400, "muted")
    for i, (n, ok, title, sub, extra, res, res2) in enumerate(LANES):
        y = 168 + i * 138
        s += rect(12, y, 336, 124, "okbox" if ok else "denybox", 10)
        s += num(34, y + 22, n, "ok" if ok else "deny", 11)
        s += t(54, y + 27, *ALIAS[n], 14, 700, "ok" if ok else "deny")
        s += t(24, y + 48, f"{title[0]} · {sub[0]}", f"{title[1]} · {sub[1]}", 12, 400, "muted")
        cy = y + 76
        s += icon(POD, 22, cy - 15, 30)
        s += path(f"M56,{cy} L296,{cy}", "ok") if ok else path(f"M56,{cy} L292,{cy}", "deny", "stop")
        s += icon(TGW, 166, cy - 13, 26)
        if extra:
            s += rect(104, cy - 11, 40, 22, "pill", 11) + t(124, cy + 4.5, "off", "off", 12, 700, "acc", "middle")
        s += mark(318, cy, ok, 12)
        s += t(24, y + 112, f"{res[0]} · {res2[0]}" + (" · attachment A referencing off" if extra else ""),
               f"{res[1]} · {res2[1]}" + (" · attachment A 참조 끔" if extra else ""), 12.5, 700, "ok" if ok else "deny")
    s += t(180, 600, "Return traffic: allowed by connection tracking.", "응답 트래픽은 연결 추적으로 허용됩니다.", 12, 400, "muted", "middle")
    s += credit_narrow(624)
    return svg(360, 650, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2
# rows: strict (test 1), standard 4a, standard 4b. n is the ALIAS key
ROWS = [
    dict(tag="1", n=1, ok=True, title=("with-sg Pod", "with-sg Pod"), mode=("strict mode (default)", "strict 모드(기본값)"),
         snat=("EXTERNALSNAT=true", "EXTERNALSNAT=true"), src=("Pod IP", "Pod IP"), ip="10.50.1.67",
         how=("no SNAT, branch ENI", "SNAT 없음, branch ENI"), judge=("Judged by sg-pod", "출발지 SG: sg-pod"),
         rule=("rule: 8080 ← sg-pod", "규칙: 8080 ← sg-pod"), match=("match", "규칙과 일치"),
         res=("Allowed", "허용"), r1=("HTTP 200", "HTTP 200"), r2=("Flow Logs: ACCEPT", "Flow Logs: ACCEPT"),
         n_who=("Pod: with-sg Pod · strict mode (default)", "Pod: with-sg Pod · strict 모드(기본값)"),
         n_src=("Leaves as: Pod IP 10.50.1.67, no SNAT", "출발지: Pod IP 10.50.1.67, SNAT 없음"),
         n_rule=("sg-db: 8080 ← sg-pod, match", "sg-db: 8080 ← sg-pod 규칙과 일치"),
         n_res=("Allowed · HTTP 200 · ACCEPT", "허용 · HTTP 200 · ACCEPT")),
    dict(tag="4a", n="4a", ok=False, title=("with-sg Pod", "with-sg Pod"), mode=("standard mode", "standard 모드"),
         snat=("EXTERNALSNAT=false", "EXTERNALSNAT=false"), src=("Node IP", "노드 IP"), ip="10.50.1.9",
         how=("SNAT to node eth0", "노드 eth0으로 SNAT"), judge=("Judged by node SG", "출발지 SG: 노드 SG"),
         rule=("rule: 8080 ← sg-pod only", "규칙: 8080 ← sg-pod만"), match=("no match", "맞는 규칙 없음"),
         res=("Blocked", "차단"), r1=("timeout", "timeout"), r2=("Flow Logs: REJECT", "Flow Logs: REJECT"),
         n_who=("Pod: with-sg Pod · EXTERNALSNAT=false", "Pod: with-sg Pod · EXTERNALSNAT=false"),
         n_src=("Leaves as: node IP 10.50.1.9, SNAT to eth0", "출발지: 노드 IP 10.50.1.9 (eth0으로 SNAT)"),
         n_rule=("sg-db: 8080 ← sg-pod only, no match", "sg-db: 8080 ← sg-pod 규칙만 있어 맞지 않음"),
         n_res=("Blocked · timeout · REJECT", "차단 · timeout · REJECT")),
    dict(tag="4b", n="4b", ok=True, title=("Both Pods", "Pod 두 개"), mode=("standard mode", "standard 모드"),
         snat=("with-sg and no-sg", "with-sg, no-sg 모두"), src=("Node IP", "노드 IP"), ip="10.50.1.9",
         how=("SNAT to node eth0", "노드 eth0으로 SNAT"), judge=("Judged by node SG", "출발지 SG: 노드 SG"),
         rule=("added: 8080 ← node SG", "추가: 8080 ← 노드 SG"), match=("match", "규칙과 일치"),
         res=("Allowed", "허용"), r1=("HTTP 200 for both", "둘 다 HTTP 200"), r2=("Flow Logs: ACCEPT", "Flow Logs: ACCEPT"),
         n_who=("Pods: with-sg and no-sg · EXTERNALSNAT=false", "Pod: with-sg, no-sg 모두 · EXTERNALSNAT=false"),
         n_src=("Leaves as: node IP 10.50.1.9, SNAT to eth0", "출발지: 노드 IP 10.50.1.9 (eth0으로 SNAT)"),
         n_rule=("sg-db: + 8080 ← node SG, match", "sg-db: 8080 ← 노드 SG 규칙 추가, 일치"),
         n_res=("Allowed for every Pod on the node", "그 노드의 모든 Pod 허용")),
]
FIG2_LABEL = ("Figure 2. What sg-db sees by mode. In strict mode, Test 1 · Pod with sg-pod keeps the Pod IP and is judged by "
              "sg-pod: allowed. Standard mode with EXTERNALSNAT=false SNATs to the node IP: Test 4a · Standard mode, sg-pod "
              "rule only is blocked; Test 4b · Standard mode, node SG rule added allows every Pod on the node",
              "그림 2. 모드에 따라 sg-db에 보이는 출발지. strict 모드의 테스트 1 · sg-pod가 붙은 Pod는 Pod IP가 그대로 "
              "유지되어 sg-pod 규칙으로 허용됩니다. standard 모드에서 EXTERNALSNAT=false이면 노드 IP로 SNAT되므로, "
              "테스트 4a · standard 모드, sg-pod 규칙만에서는 차단되고, 테스트 4b · standard 모드, 노드 SG 규칙 추가에서는 "
              "그 노드의 모든 Pod가 허용됩니다")


def fig2_wide():
    s = ""
    heads = [(93, ("Pod in VPC A", "VPC A의 Pod")), (276, ("Leaves VPC A as", "VPC A를 나갈 때 출발지")),
             (396, ("TGW", "TGW")), (524, ("sg-db in VPC B", "VPC B의 sg-db")), (723, ("Result", "결과"))]
    for x, h in heads:
        s += t(x, 20, *h, 13, 700, "muted", "middle")
    s += group("vpc", 2, 34, 362, 450, ("VPC A", "VPC A"), ("10.50.0.0/16", "10.50.0.0/16"), ssize=12)
    s += group("vpc", 428, 34, 192, 450, ("VPC B", "VPC B"), ("10.60.0.0/16", "10.60.0.0/16"), ssize=12)
    for i, r in enumerate(ROWS):
        y = 116 + i * 130
        cy = y + 46
        k = "ok" if r["ok"] else "deny"
        # row header: test badge and alias, above the row's cards
        s += tag(34, y - 15, r["tag"], k, 20, 12.5) + t(54, y - 10.5, *ALIAS[r["n"]], 12.5, 700, k)
        # Pod
        s += rect(14, y, 158, 92, "card", 8) + icon(POD, 22, y + 8, 30)
        if r["tag"] == "4b":
            s += icon(POD, 34, y + 12, 30)
        s += t(70 if r["tag"] == "4b" else 58, y + 28, *r["title"], 14, 700)
        s += t(22, y + 60, *r["mode"], 12, 700, "acc") + t(22, y + 78, *r["snat"], 12, 400, "muted")
        # source as it leaves VPC A
        s += path(f"M172,{cy} L198,{cy}", "plain")
        s += rect(200, y, 152, 92, "card", 8) + icon(ENI, 318, y + 8, 26)
        s += t(212, y + 28, *r["src"], 14, 700) + t(212, y + 58, r["ip"], None, 12, 600, "ink")
        s += t(212, y + 76, *r["how"], 12, 400, "muted")
        # across the TGW to sg-db
        s += path(f"M352,{cy} L438,{cy}", k) + icon(TGW, 382, cy - 14, 28)
        s += rect(440, y, 168, 92, "card2", 8)
        s += t(452, y + 28, *r["judge"], 13, 700) + t(452, y + 54, *r["rule"], 12, 400, "muted")
        s += t(452, y + 76, *r["match"], 12, 700, k)
        # result
        s += path(f"M608,{cy} L646,{cy}", "ok") if r["ok"] else path(f"M608,{cy} L640,{cy}", "deny", "stop")
        s += rect(648, y, 150, 92, "okbox" if r["ok"] else "denybox", 8) + mark(670, y + 24, r["ok"], 11)
        s += t(688, y + 29, *r["res"], 14, 700, k)
        s += t(660, y + 58, *r["r1"], 12, 600, "ink") + t(660, y + 76, *r["r2"], 12, 400, "muted")
    s += kit.line(2, 500, 798, 500)
    lns = [("plain", "Inside VPC A, before any judgement", "VPC A 안의 구간"),
           ("ok", "Allowed: HTTP 200, ACCEPT", "허용: HTTP 200, ACCEPT"),
           ("deny", "Blocked: timeout, REJECT", "차단: timeout, REJECT")]
    for i, r in enumerate(lns):
        s += legend_line(2 + i * 266, 524, *r)
    items = [(VPC, "VPC", "VPC"), (POD, "Pod", "Pod"), (ENI, "ENI", "ENI"), (TGW, "Transit Gateway", "Transit Gateway")]
    for i, r in enumerate(items):
        s += legend_icon(2 + i * 150, 552, *r, size=18)
    s += t(2, 576, *CREDIT, 12, 400, "muted")
    return svg(800, 584, s, *FIG2_LABEL, cls="bdk-wide")


def fig2_narrow():
    s = ""
    for i, r in enumerate(ROWS):
        y = 8 + i * 176
        k = "ok" if r["ok"] else "deny"
        s += rect(8, y, 344, 164, "okbox" if r["ok"] else "denybox", 10)
        s += tag(32, y + 22, r["tag"], k, 22, 13) + t(56, y + 27, *ALIAS[r["n"]], 14, 700, k)
        cy = y + 58
        s += icon(POD, 18, cy - 14, 28) + path(f"M48,{cy} L78,{cy}", "plain")
        s += rect(80, cy - 12, 84, 24, "card", 12) + t(122, cy + 4.5, *r["src"], 12, 700, "ink", "middle")
        s += path(f"M164,{cy} L302,{cy}", "ok") if r["ok"] else path(f"M164,{cy} L298,{cy}", "deny", "stop")
        s += icon(TGW, 218, cy - 13, 26) + mark(326, cy, r["ok"], 12)
        s += lines(20, y + 96, [(*r["n_who"], 12, 400, "muted"), (*r["n_src"], 12, 400, "ink"),
                                (*r["n_rule"], 12, 400, "ink")], 18)
        s += t(20, y + 152, *r["n_res"], 13, 700, k)
    y = 550
    lns = [("plain", "Inside VPC A, before any judgement", "VPC A 안의 구간"),
           ("ok", "Allowed: HTTP 200, ACCEPT", "허용: HTTP 200, ACCEPT"),
           ("deny", "Blocked: timeout, REJECT", "차단: timeout, REJECT")]
    for j, r in enumerate(lns):
        s += legend_line(20, y + j * 22, *r)
    s += legend_icon(20, 628, POD, "Pod", "Pod", size=18) + legend_icon(100, 628, TGW, "Transit Gateway", "Transit Gateway", size=18)
    s += credit_narrow(656)
    return svg(360, 680, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 3
# rows: test 1 (no firewall on the path) and the NFW test. n is the ALIAS key
ROWS3 = [
    # The two rows ran on different days (the environment was rebuilt), hence different Pod IPs.
    dict(tag="1", n=1, ok=True, ip="10.50.1.67", fw=False, date=("Run on 2026-11-24", "2026-11-24 테스트"),
         judge=("Judged by sg-pod", "출발지 SG: sg-pod"), match=("match", "규칙과 일치"),
         res=("Allowed", "허용"), r1=("HTTP 200", "HTTP 200"), r2=("Flow Logs: ACCEPT", "Flow Logs: ACCEPT"),
         n_path=("Path: Pod IP 10.50.1.67 → TGW", "경로: Pod IP 10.50.1.67 → TGW"),
         n_rule=("sg-db: 8080 ← sg-pod, match", "sg-db: 8080 ← sg-pod 규칙과 일치"),
         n_res=("Allowed · HTTP 200 · ACCEPT", "허용 · HTTP 200 · ACCEPT")),
    dict(tag="NFW", n="nfw", ok=False, ip="10.50.1.123", fw=True, date=("Run on 2026-12-03", "2026-12-03 테스트"),
         judge=("Same sg-pod rule", "같은 sg-pod 규칙"), match=("no match", "맞는 규칙 없음"),
         res=("Blocked", "차단"), r1=("timeout", "timeout"), r2=("Flow Logs: REJECT", "Flow Logs: REJECT"),
         n_path=("Path: Pod IP 10.50.1.123 → NFW endpoint → TGW", "경로: Pod IP 10.50.1.123 → NFW endpoint → TGW"),
         n_rule=("sg-db: same 8080 ← sg-pod rule, no match", "sg-db: 같은 8080 ← sg-pod 규칙과 맞지 않음"),
         n_res=("Blocked · timeout · REJECT", "차단 · timeout · REJECT")),
]
FIG3_LABEL = ("Figure 3. The same sg-pod rule without and with a Network Firewall endpoint on the path. Test 1 · Pod with "
              "sg-pod goes from the Pod IP through the TGW and is judged by sg-pod: allowed. NFW test · NFW endpoint path "
              "inside the VPC goes from the Pod IP through a Network Firewall endpoint inside VPC A and the TGW, and the "
              "same sg-pod rule does not match: blocked",
              "그림 3. 경로에 Network Firewall endpoint가 없을 때와 있을 때 같은 sg-pod 규칙의 결과. 테스트 1 · sg-pod가 "
              "붙은 Pod는 Pod IP로 TGW를 지나 sg-pod 규칙으로 허용됩니다. NFW 테스트 · VPC 안 NFW endpoint 경로는 Pod "
              "IP로 VPC A 안의 Network Firewall endpoint와 TGW를 지나며, 같은 sg-pod 규칙과 맞지 않아 차단됩니다")
FIG3_LINES = [("plain", "Inside VPC A, before any judgement", "VPC A 안의 구간"),
              ("ok", "Allowed: HTTP 200, ACCEPT", "허용: HTTP 200, ACCEPT"),
              ("deny", "Blocked: timeout, REJECT", "차단: timeout, REJECT")]


def fig3_wide():
    s = ""
    heads = [(80, ("Pod in VPC A", "VPC A의 Pod")), (224, ("Source IP", "출발지 IP")),
             (369, ("Firewall endpoint", "방화벽 endpoint")), (471, ("TGW", "TGW")),
             (580, ("sg-db in VPC B", "VPC B의 sg-db")), (746, ("Result", "결과"))]
    for x, h in heads:
        s += t(x, 20, *h, 13, 700, "muted", "middle")
    s += group("vpc", 2, 34, 446, 320, ("VPC A", "VPC A"), ("10.50.0.0/16", "10.50.0.0/16"), ssize=12)
    s += group("vpc", 494, 34, 172, 320, ("VPC B", "VPC B"), ("10.60.0.0/16", "10.60.0.0/16"), ssize=12)
    for i, r in enumerate(ROWS3):
        y = 116 + i * 130
        cy = y + 46
        k = "ok" if r["ok"] else "deny"
        # row header: test badge and alias, above the row's cards
        w = 12 + len(r["tag"]) * 12.5 * 0.62
        s += tag(24 + w / 2, y - 15, r["tag"], k, 20, 12.5) + t(round(34 + w), y - 10.5, *ALIAS[r["n"]], 12.5, 700, k)
        s += t(816, y - 10.5, *r["date"], 12, 400, "muted", "end")
        # Pod: the same Pod settings in both rows
        s += rect(14, y, 132, 92, "card", 8) + icon(POD, 22, y + 8, 30)
        s += t(58, y + 28, "with-sg Pod", None, 14, 700)
        s += t(22, y + 60, "strict mode (default)", "strict 모드(기본값)", 12, 700, "acc") + t(22, y + 78, "EXTERNALSNAT=true", None, 12, 400, "muted")
        # source as it leaves the node
        s += path(f"M146,{cy} L164,{cy}", "plain")
        s += rect(166, y, 116, 92, "card", 8) + icon(ENI, 248, y + 8, 26)
        s += t(178, y + 28, "Pod IP", None, 14, 700) + t(178, y + 58, r["ip"], None, 12, 600, "ink")
        s += t(178, y + 76, "no SNAT", "SNAT 없음", 12, 400, "muted")
        # firewall endpoint inside VPC A (NFW test only)
        if r["fw"]:
            s += path(f"M282,{cy} L300,{cy}", "plain")
            s += rect(302, y, 134, 92, "card", 8) + icon(NFW, 310, y + 10, 28)
            s += t(346, y + 22, "Firewall", "방화벽", 13, 700) + t(346, y + 38, "endpoint", None, 13, 700)
            s += t(314, y + 60, "inside VPC A", "VPC A 안", 12, 600, "ink") + t(314, y + 78, "no rules: pass", "규칙 없음: 통과", 12, 400, "muted")
        else:
            s += path(f"M282,{cy} L436,{cy}", "plain", "none")
            s += t(369, cy - 10, "no firewall", "방화벽 없음", 12, 400, "muted", "middle")
        # across the TGW to sg-db
        s += path(f"M436,{cy} L502,{cy}", k) + icon(TGW, 457, cy - 14, 28)
        s += rect(504, y, 152, 92, "card2", 8)
        s += t(516, y + 28, *r["judge"], 13, 700) + t(516, y + 54, "rule: 8080 ← sg-pod", "규칙: 8080 ← sg-pod", 12, 400, "muted")
        s += t(516, y + 76, *r["match"], 12, 700, k)
        # result
        s += path(f"M656,{cy} L674,{cy}", "ok") if r["ok"] else path(f"M656,{cy} L668,{cy}", "deny", "stop")
        s += rect(676, y, 140, 92, "okbox" if r["ok"] else "denybox", 8) + mark(698, y + 24, r["ok"], 11)
        s += t(716, y + 29, *r["res"], 14, 700, k)
        s += t(688, y + 58, *r["r1"], 12, 600, "ink") + t(688, y + 76, *r["r2"], 12, 400, "muted")
    s += kit.line(2, 370, 818, 370)
    for i, r in enumerate(FIG3_LINES):
        s += legend_line(2 + i * 272, 394, *r)
    items = [(VPC, "VPC", "VPC", 2), (POD, "Pod", "Pod", 112), (ENI, "ENI", "ENI", 222),
             (NFW, "Network Firewall endpoint", "Network Firewall endpoint", 332), (TGW, "Transit Gateway", "Transit Gateway", 562)]
    for ic, en, ko, x in items:
        s += legend_icon(x, 422, ic, en, ko, size=18)
    s += t(2, 446, *CREDIT, 12, 400, "muted")
    return svg(820, 456, s, *FIG3_LABEL, cls="bdk-wide")


def fig3_narrow():
    s = ""
    for i, r in enumerate(ROWS3):
        y = 8 + i * 194
        k = "ok" if r["ok"] else "deny"
        s += rect(8, y, 344, 182, "okbox" if r["ok"] else "denybox", 10)
        w = 12 + len(r["tag"]) * 13 * 0.62
        s += tag(20 + w / 2, y + 22, r["tag"], k, 22, 13) + t(round(28 + w), y + 27, *ALIAS[r["n"]], 14, 700, k)
        cy = y + 58
        s += icon(POD, 18, cy - 14, 28) + path(f"M48,{cy} L78,{cy}", "plain")
        s += rect(80, cy - 12, 84, 24, "card", 12) + t(122, cy + 4.5, "Pod IP", None, 12, 700, "ink", "middle")
        if r["fw"]:
            s += path(f"M164,{cy} L194,{cy}", "plain") + icon(NFW, 197, cy - 13, 26)
        else:
            s += path(f"M164,{cy} L226,{cy}", "plain", "none") + t(198, cy - 9, "no firewall", "방화벽 없음", 12, 400, "muted", "middle")
        s += path(f"M226,{cy} L302,{cy}", "ok") if r["ok"] else path(f"M226,{cy} L298,{cy}", "deny", "stop")
        s += icon(TGW, 250, cy - 13, 26) + mark(326, cy, r["ok"], 12)
        s += lines(20, y + 96, [("Pod: with-sg Pod · strict mode (default)", "Pod: with-sg Pod · strict 모드(기본값)", 12, 400, "muted"),
                                (*r["n_path"], 12, 400, "ink"), (*r["n_rule"], 12, 400, "ink"),
                                (*r["date"], 12, 400, "muted")], 18)
        s += t(20, y + 170, *r["n_res"], 13, 700, k)
    y = 410
    for j, r in enumerate(FIG3_LINES):
        s += legend_line(20, y + j * 22, *r)
    s += legend_icon(20, 488, POD, "Pod", "Pod", size=18) + legend_icon(100, 488, TGW, "Transit Gateway", "Transit Gateway", size=18)
    s += legend_icon(20, 512, NFW, "Network Firewall endpoint", "Network Firewall endpoint", size=18)
    s += credit_narrow(540)
    return svg(360, 564, s, *FIG3_LABEL, cls="bdk-narrow")


# ============================================================================ pages and report
DETAILED_PAGE = """<!doctype html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Figure 1, detailed: Transit Gateway security group referencing with security groups for Pods</title>
<meta name="robots" content="noindex">
<script>
/* Generated by tools/diagrams/build_tgw_sgref.py. Language: ?lang=en|ko, then localStorage 'blog-lang', else English.
   Theme: localStorage 'theme' (the key Chirpy and the report use), else the system setting. */
(function(){{
  var r=document.documentElement,q=null,l=null,t=null;
  try{{q=new URLSearchParams(location.search).get('lang')}}catch(e){{}}
  try{{l=localStorage.getItem('blog-lang');t=localStorage.getItem('theme')}}catch(e){{}}
  var lang=(q==='en'||q==='ko')?q:(l==='ko'?'ko':'en');
  r.setAttribute('data-lang',lang);r.setAttribute('lang',lang);
  if(t==='dark'||t==='light')r.setAttribute('data-bs-theme',t);
}})();
</script>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="/assets/css/design-tokens.css">
<style>
:root{{--bg:var(--bd-bg,#ffffff);--surface:var(--bd-surface,#ffffff);--ink:var(--bd-ink,#16191f);--muted:var(--bd-muted,#5a6573);
  --line:var(--bd-border,#d8dee4);--accent:var(--bd-accent-text,#0869c6);--on-accent:var(--bd-on-accent,#ffffff);color-scheme:light}}
@media (prefers-color-scheme: dark){{:root:not([data-bs-theme]){{--bg:var(--bd-bg,#0f1419);--surface:var(--bd-surface,#161c23);
  --ink:var(--bd-ink,#e6edf3);--muted:var(--bd-muted,#9ba8b5);--line:var(--bd-border,#2d3843);--accent:var(--bd-accent-text,#539fe5);
  --on-accent:var(--bd-on-accent,#0f1419);color-scheme:dark}}}}
:root[data-bs-theme="dark"]{{--bg:var(--bd-bg,#0f1419);--surface:var(--bd-surface,#161c23);--ink:var(--bd-ink,#e6edf3);
  --muted:var(--bd-muted,#9ba8b5);--line:var(--bd-border,#2d3843);--accent:var(--bd-accent-text,#539fe5);
  --on-accent:var(--bd-on-accent,#0f1419);color-scheme:dark}}
*{{box-sizing:border-box}}
html{{background:var(--bg)}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:var(--bd-font-sans,"Pretendard Variable",Pretendard,-apple-system,BlinkMacSystemFont,system-ui,"Apple SD Gothic Neo","Noto Sans KR",sans-serif);font-size:15px;line-height:1.6;word-break:keep-all}}
a{{color:var(--accent);text-decoration:none;text-underline-offset:3px}} a:hover{{text-decoration:underline}}
:where(a,button):focus-visible{{outline:2px solid var(--accent);outline-offset:2px;border-radius:2px}}
html[data-lang="ko"] .l-en,html[data-lang="en"] .l-ko{{display:none !important}}
.wrap{{max-width:1280px;margin:0 auto;padding:0 24px 40px}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 0;border-bottom:1px solid var(--line);flex-wrap:wrap}}
.seg{{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;background:var(--surface)}}
.seg button{{border:0;background:transparent;color:var(--muted);font:inherit;font-size:13px;padding:5px 12px;cursor:pointer}}
.seg button[aria-pressed="true"]{{background:var(--accent);color:var(--on-accent);font-weight:700}}
.tog{{display:flex;gap:8px}}
h1{{font-size:20px;line-height:1.4;margin:20px 0 12px}}
.fig{{margin:0;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px;overflow-x:auto;-webkit-overflow-scrolling:touch}}
.fig svg.bdk{{min-width:1200px}}
.cap{{font-size:13px;color:var(--muted);margin:8px 0 0}}
@media (max-width:640px){{.wrap{{padding:0 16px 32px}} h1{{font-size:18px}}}}
/* Without JavaScript the buttons do nothing, so hide them. */
@media (scripting:none){{.tog{{display:none}}}}
</style>
<style>
{css}
</style>
</head>
<body>
{sprite}
<div class="wrap">
<nav class="top">
  <a href="{post}" id="back"><span class="l-en">← Back to the post</span><span class="l-ko" lang="ko">← 글로 돌아가기</span></a>
  <div class="tog">
    <div class="seg" id="langSeg"><button type="button" data-v="en">English</button><button type="button" data-v="ko">한국어</button></div>
    <div class="seg" id="themeSeg"><button type="button" data-v="light">Light</button><button type="button" data-v="dark">Dark</button></div>
  </div>
</nav>
<h1><span class="l-en">Figure 1, detailed: test setup</span><span class="l-ko" lang="ko">그림 1 자세히 보기: 테스트 구성</span></h1>
<figure class="fig">
{fig}
</figure>
<p class="cap"><span class="l-en">{cap_en}</span><span class="l-ko" lang="ko">{cap_ko}</span></p>
</div>
<script>
{lang_script}
(function(){{
  var r=document.documentElement,back=document.getElementById('back');
  function put(k,v){{try{{localStorage.setItem(k,v)}}catch(e){{}}}}
  function mark(id,v){{document.getElementById(id).querySelectorAll('button').forEach(function(b){{b.setAttribute('aria-pressed',b.getAttribute('data-v')===v?'true':'false')}})}}
  function theme(){{var t=r.getAttribute('data-bs-theme');return t||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}}
  function backHref(v){{back.setAttribute('href','{post}?lang='+v)}}
  mark('langSeg',r.getAttribute('data-lang'));mark('themeSeg',theme());backHref(r.getAttribute('data-lang'));
  document.getElementById('langSeg').addEventListener('click',function(e){{var b=e.target.closest('button');if(!b)return;var v=b.getAttribute('data-v');
    r.setAttribute('data-lang',v);r.setAttribute('lang',v);mark('langSeg',v);backHref(v);put('blog-lang',v)}});
  document.getElementById('themeSeg').addEventListener('click',function(e){{var b=e.target.closest('button');if(!b)return;var v=b.getAttribute('data-v');
    r.setAttribute('data-bs-theme',v);mark('themeSeg',v);put('theme',v)}});
}})();
</script>
</body>
</html>
"""
CAP1D_EN = ("<b>Figure 1, detailed.</b> Test setup with the subnets, the trunk and branch ENIs, the TGW attachments and the sg-db rule. "
            "Solid green: allowed path; dashed red: blocked paths; blue: the route all three tests share.")
CAP1D_KO = ("<b>그림 1 자세히 보기.</b> 서브넷, trunk ENI와 branch ENI, TGW attachment, sg-db 규칙까지 그린 테스트 구성입니다. "
            "초록 실선은 허용된 경로, 빨간 점선은 차단된 경로, 파란 선은 세 테스트가 같이 지나는 경로입니다.")


def resp(*svgs):
    return '<div class="bdk-resp">' + "".join(svgs) + "</div>"


def inject(text, name, content):
    pat = re.compile(rf"(<!-- bdk:{re.escape(name)} -->)(.*?)(<!-- /bdk:{re.escape(name)} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"marker <!-- bdk:{name} --> not found in {REPORT.name}")
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(3), text, count=1)


def main():
    PAGES.mkdir(parents=True, exist_ok=True)
    FRAGS.mkdir(parents=True, exist_ok=True)
    written = {}

    # report: one kit block, per-language copies of the figures
    kit.reset()
    for lang in ("en", "ko"):
        kit.set_lang(lang)
        written[f"fig1.{lang}.html"] = resp(fig1_wide(), fig1_narrow())
        written[f"fig2.{lang}.html"] = resp(fig2_wide(), fig2_narrow())
        written[f"fig3.{lang}.html"] = resp(fig3_wide(), fig3_narrow())
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"

    # detailed Figure 1 page (bilingual, switches in place)
    kit.reset()
    fig = fig1_detailed()
    detailed = PAGES / "fig1-detailed.html"
    detailed.write_text(DETAILED_PAGE.format(css=kit.css(), sprite=kit.sprite(), fig=fig, post=POST_URL,
                                             cap_en=CAP1D_EN, cap_ko=CAP1D_KO, lang_script=kit.LANG_SCRIPT) + "\n",
                        encoding="utf-8")
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for n in ("fig1.en", "fig1.ko", "fig2.en", "fig2.ko", "fig3.en", "fig3.ko"):
        rep = inject(rep, n, written[f"{n}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [detailed, REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
