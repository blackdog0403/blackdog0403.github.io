---
layout: report
title: "Transit Gateway security group referencing works with security groups for Pods"
title_ko: "Transit Gateway 보안 그룹 참조는 Pod 보안 그룹에서도 동작합니다"
date: 2026-11-24 18:00:00 +0900
last_modified_at: 2026-12-04 18:00:00 +0900
categories: networking
# Post list icon, see _data/post-icons.yml.
icon: aws-transit-gateway
tags: [Transit Gateway, Security group referencing, Amazon EKS, Security groups for Pods, Amazon VPC CNI, AWS Network Firewall]
report_src: /assets/reports/tgw-sg-referencing-pods.html
read_time: false
toc: false
excerpt: "In strict mode, a rule whose only source was the Pod security group allowed the connection across the TGW. In standard mode with AWS_VPC_K8S_CNI_EXTERNALSNAT=false, the traffic left with the node IP, and the node security group decided whether to allow it."
excerpt_ko: "서울 리전에서 직접 테스트해 봤습니다. strict 모드에서는 Pod 보안 그룹 하나만 출발지로 적은 규칙으로 TGW 너머의 접속이 허용됐습니다. standard 모드에 AWS_VPC_K8S_CNI_EXTERNALSNAT=false를 쓰면 트래픽의 출발지가 노드 IP로 바뀌고, 노드 보안 그룹 규칙이 허용 여부를 정했습니다."
---

With security group referencing turned on in AWS Transit Gateway (TGW), an inbound rule can name a security group from another VPC attached to the same TGW as its source. The documentation does not say whether this also works for a security group attached to a Pod's own branch ENI, which is how Amazon EKS security groups for Pods work. I tested it in the Seoul Region. In strict mode, a rule whose only source was the Pod security group allowed the connection across the TGW. In standard mode with `AWS_VPC_K8S_CNI_EXTERNALSNAT=false`, the traffic left with the node IP, and the node security group decided whether to allow it. With a Network Firewall endpoint inside VPC A on the path, the same Pod security group rule no longer allowed the connection.
