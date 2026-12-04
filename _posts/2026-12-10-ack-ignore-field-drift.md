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
excerpt: "When ACK manages a TargetGroup and LBC attaches pods with a TargetGroupBinding, two controllers reconcile one TargetGroup. ignore-field-drift lets ACK keep the settings and leave the target list to LBC. This post reads the code behind that, tests it on two EKS clusters, and covers the LBC target cache and how read-only, adopt and adopt-or-create behave in migrations and blue/green."
excerpt_ko: "ACK가 TargetGroup을 관리하고 LBC가 TargetGroupBinding으로 pod를 붙이면 TargetGroup 하나를 두 컨트롤러가 reconcile하게 됩니다. ignore-field-drift를 쓰면 설정은 ACK가, target 목록은 LBC가 맡을 수 있습니다. 그 동작을 코드로 살펴보고 EKS 클러스터 두 개로 테스트한 결과를 정리했습니다. LBC의 target 캐시와, 마이그레이션과 블루그린에서 read-only, adopt, adopt-or-create가 동작하는 방식도 다룹니다."
---

When the platform team manages a TargetGroup with ACK (AWS Controllers for Kubernetes) and the app platform team attaches pods with an LBC (AWS Load Balancer Controller) TargetGroupBinding, two controllers reconcile the same TargetGroup. The `services.k8s.aws/ignore-field-drift` annotation lets ACK keep the TargetGroup settings and leave the target list to LBC. This post reads the ACK and LBC code to explain the conflict and the fix, tests it on two EKS clusters, and covers how `read-only`, `adopt` and `adopt-or-create` behave in migrations and cluster blue/green.
