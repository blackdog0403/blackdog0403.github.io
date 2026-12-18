# Tag vocabulary

Not published (`tools/` is in `exclude:`). Reuse these names for new posts.

Rules:

- 3 to 6 tags per post, only for what the post actually covers.
- English, the product's or concept's canonical name and casing (`kubectl`,
  `macOS`, `ConfigMap`, `PersistentVolume`). One name per concept: no `k8s`,
  `K8S` or `kube` next to `Kubernetes`.
- Most specific first: the post list card shows only the first 4 tags.
- Chirpy and jekyll-archives build the tag page URL with `slugify`, so two names
  that differ only in case or punctuation would share one page. Check the list
  below before adding a near-duplicate.
- Tags are not part of post URLs (`/:categories/:title/`), so adding or renaming
  a tag only moves its `/tags/<slug>/` page.

## Vocabulary

| Area | Tags |
| --- | --- |
| Kubernetes | Kubernetes, kubectl, Helm, Deployment, Service, ConfigMap, Secret, PersistentVolume, Labels, Annotations, Ingress NGINX, Container registry, Environment variables, Time zone, Kyverno, Karpenter |
| AWS | Amazon EKS, Amazon VPC CNI, Transit Gateway, Security group referencing, Security groups for Pods, VPC Flow Logs, AWS Network Firewall, ELB for Envoy, AWS Controllers for Kubernetes, ignore-field-drift, AWS Load Balancer Controller, TargetGroupBinding, EC2 API throttling |
| Deployment | Blue/green deployment |
| Service mesh and gateways | Istio, Envoy, Service mesh, Gateway API |
| Containers and CI/CD | Docker, Jenkins, CI/CD |
| Linux and shell | Linux, Ubuntu, CentOS, Shell, zsh, grep, find, wget, systemd, SSH, User management |
| macOS | macOS, iTerm2 |
| Networking and security | DNS, Proxy, TLS certificates |
| Automation and VMs | Ansible, Vagrant |
| Languages and libraries | Java, Spring, Dependency injection, Retrofit, HTTP client, REST API, Velocity, Template engine, Python, pip |
| Testing | Apache Bench, Performance testing |
| Ways of working | Agile, Code review, GitHub, Slack, Remote work, Samsung CNCT |
| Travel | Travel, Seattle, San Jose, San Francisco, Coffee, Craft beer |

## Per post

| Post | Tags |
| --- | --- |
| 2017-04-28-Day-2-Visiting-San-Jose.md | Travel, San Jose, San Francisco, Samsung CNCT |
| 2017-05-04-Setup-dev-env-for-mac.md | macOS, Shell, zsh, iTerm2 |
| 2017-05-11-Day-15-Ansible-GO-GCE-K8S.md | Ansible, SSH, Ubuntu, Vagrant, User management, Linux |
| 2017-05-28-Work-From-Home.md | Remote work, Agile, Samsung CNCT, Slack, GitHub |
| 2017-06-19-Travel-Around-Seattle.md | Travel, Seattle, Coffee, Craft beer |
| 2017-07-10-How-CNCT-Work.md | Agile, Code review, GitHub, Samsung CNCT |
| 2017-08-19-docker-proxy-setup.md | Docker, Proxy, systemd, Linux |
| 2017-08-22-ca-certificates-on-linux.md | TLS certificates, Linux, Ubuntu, CentOS |
| 2017-08-22-kubernetes-kubectl-basic.md | Kubernetes, kubectl, Deployment, Service |
| 2017-08-23-linux-wget-tips.md | Linux, Shell, wget, TLS certificates |
| 2017-08-24-jenkins-kubernetes-plugin-tips.md | Jenkins, Kubernetes, CI/CD |
| 2017-09-03-mac-os-sierra-dns-rest.md | macOS, DNS, Shell |
| 2017-09-07-how-to-install-docker-ce-on-ubuntu-xenial-16-04.markdown | Docker, Ubuntu, Linux |
| 2017-09-07-linux-grep-find.md | Linux, Shell, grep, find |
| 2017-09-08-how-to-add-user.markdown | Linux, User management, Ubuntu, CentOS |
| 2017-09-12-add-certificates-for-python-through-https.markdown | Python, pip, TLS certificates, Linux |
| 2017-09-19-add-kubernetes-secret.markdown | Kubernetes, kubectl, Secret, Container registry |
| 2017-11-03-setting-up-nginx-ingress-request-body-size.markdown | Kubernetes, Ingress NGINX, Annotations |
| 2017-11-03-timezone-for-pod.markdown | Kubernetes, Helm, Time zone, Environment variables |
| 2017-12-22-retrofit2-samples.markdown | Java, Retrofit, HTTP client, REST API |
| 2017-12-22-velocity-sample.markdown | Java, Velocity, Template engine, Docker |
| 2017-12-26-add-labels-to-pv.markdown | Kubernetes, kubectl, PersistentVolume, Labels |
| 2018-01-12-create-configmap.markdown | Kubernetes, kubectl, ConfigMap |
| 2018-01-12-spring-–-inject-value-into-static-variables.markdown | Java, Spring, Dependency injection |
| 2018-03-29-spring-–-instralling-vagrant-on-windows10home.markdown | Apache Bench, Performance testing, Linux, Ubuntu |
| 2026-11-24-tgw-sg-referencing-pods.md | Transit Gateway, Security group referencing, Amazon EKS, Security groups for Pods, Amazon VPC CNI, AWS Network Firewall |
| 2026-12-03-vpc-cni-warmip-kyverno.md | Amazon VPC CNI, Kyverno, Karpenter, Amazon EKS, Security groups for Pods |
| 2026-12-04-istio-in-one-hour.md | Istio, Envoy, Service mesh, ELB for Envoy, Gateway API, Kubernetes |
| 2026-12-12-ack-ignore-field-drift.md | AWS Controllers for Kubernetes, ignore-field-drift, AWS Load Balancer Controller, TargetGroupBinding, Amazon EKS, Blue/green deployment |
| 2026-12-18-sgpp-scale-pod-start.md | Security groups for Pods, EC2 API throttling, Amazon VPC CNI, Amazon EKS, Karpenter |

Notes on a few posts whose file names mislead:

- `2017-05-11-Day-15-Ansible-GO-GCE-K8S.md` covers only Ansible SSH and user
  troubleshooting, so no Go, GCE or Kubernetes tags.
- `2018-03-29-spring-–-instralling-vagrant-on-windows10home.markdown` is about
  Apache Bench (`ab`), not Spring or Vagrant.
