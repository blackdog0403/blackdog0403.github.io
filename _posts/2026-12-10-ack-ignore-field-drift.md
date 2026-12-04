---
layout: report
title: "Splitting one AWS resource between owners with ACK ignore-field-drift"
title_ko: "ACK ignore-field-drift로 AWS 리소스 하나를 여러 주인이 나눠 관리하기"
date: 2026-12-10 18:00:00 +0900
categories: kubernetes
# Post list icon, see _data/post-icons.yml.
icon: aws-elastic-load-balancing
tags: [AWS Controllers for Kubernetes, ignore-field-drift, AWS Load Balancer Controller, TargetGroupBinding, Amazon EKS, Blue/green deployment]
report_src: /assets/reports/ack-ignore-field-drift.html
read_time: false
toc: false
excerpt: "When several teams share EKS, the platform team often manages the ALB and TargetGroup with ACK while app teams attach pods with an LBC TargetGroupBinding. Two controllers then reconcile the same TargetGroup, so I tested on two EKS clusters whether ACK's ignore-field-drift annotation can split ownership by field. Without the annotation, ACK removed the pod IPs LBC had registered within 3 seconds; with spec.targets ignored, it stopped."
excerpt_ko: "EKS를 여러 팀이 함께 쓰다 보면 ALB와 TargetGroup은 플랫폼 팀이 ACK로 관리하고, pod 연결은 앱 팀이 LBC의 TargetGroupBinding으로 맡는 경우가 많습니다. 그러면 TargetGroup 하나를 두 컨트롤러가 각자 reconcile하게 되는데요, ACK에 있는 ignore-field-drift annotation으로 이 둘을 필드 단위로 나눌 수 있는지 EKS 클러스터 두 개로 직접 테스트해 봤습니다. annotation이 없으면 ACK는 LBC가 등록한 pod IP를 3초 안에 지웠고, spec.targets를 무시하게 하자 더는 지우지 않았습니다."
---

When the platform team manages a TargetGroup with ACK (AWS Controllers for Kubernetes) and the app platform team attaches pods with an LBC (AWS Load Balancer Controller) TargetGroupBinding, two controllers reconcile the same TargetGroup. The `services.k8s.aws/ignore-field-drift` annotation lets ACK keep the TargetGroup settings and leave the target list to LBC. This post reads the ACK and LBC code to explain the conflict and the fix, tests it on two EKS clusters, and covers how `read-only`, `adopt` and `adopt-or-create` behave in migrations and blue/green cluster upgrades.
