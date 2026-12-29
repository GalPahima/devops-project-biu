#!/usr/bin/env bash
# Turn the paid part of the lab on and off. Run it in WSL, from any folder in the repository.
#
#   scripts/lab.sh up       create the cluster, then deploy main to staging and production
#   scripts/lab.sh status   show the pods, the addresses, the running version and the alarms
#   scripts/lab.sh token    save the GitHub token that the live diagram uses
#   scripts/lab.sh down     delete everything that is billed by the hour
set -euo pipefail
cd "$(dirname "$0")/.."

export AWS_PROFILE="${AWS_PROFILE:-tf}" AWS_REGION=us-east-1 AWS_PAGER=""
CLUSTER=devops-biu
ENVIRONMENTS="staging production"
TOKEN_FILE="$HOME/.config/devops-biu/github-token"

init() {
  local account
  account=$(aws sts get-caller-identity --query Account --output text)
  terraform -chdir=infra/cluster init -input=false -backend-config="bucket=devops-biu-tfstate-$account" > /dev/null
}

cluster_exists() { aws eks describe-cluster --name "$CLUSTER" > /dev/null 2>&1; }

save_token_in_cluster() {
  [ -s "$TOKEN_FILE" ] || return 0
  for ns in $ENVIRONMENTS; do
    kubectl create secret generic github -n "$ns" --from-file=token="$TOKEN_FILE" \
      --dry-run=client -o yaml | kubectl apply -f - > /dev/null
  done
}

token() {
  local value limit
  read -rsp "Paste the GitHub token (it is not shown): " value
  echo
  limit=$(curl -fsS -H "Authorization: Bearer $value" https://api.github.com/rate_limit | jq .rate.limit)
  [ "$limit" -ge 5000 ] || { echo "GitHub did not accept this token."; exit 1; }
  mkdir -p "$(dirname "$TOKEN_FILE")"
  (umask 077 && printf %s "$value" > "$TOKEN_FILE")
  if cluster_exists; then
    aws eks update-kubeconfig --name "$CLUSTER" > /dev/null
    save_token_in_cluster
    for ns in $ENVIRONMENTS; do kubectl rollout restart deployment/api -n "$ns"; done
  fi
  echo "Saved. The next 'scripts/lab.sh up' uses it too."
}

up() {
  init
  terraform -chdir=infra/cluster apply -input=false -auto-approve
  aws eks update-kubeconfig --name "$CLUSTER" > /dev/null

  for ns in $ENVIRONMENTS; do
    kubectl get namespace "$ns" > /dev/null 2>&1 || kubectl create namespace "$ns"
    if ! kubectl get secret db -n "$ns" > /dev/null 2>&1; then
      password=$(openssl rand -hex 16)
      kubectl create secret generic db -n "$ns" \
        --from-literal=password="$password" \
        --from-literal=url="postgresql://postgres:$password@postgres:5432/books"
    fi
  done

  save_token_in_cluster

  # The rollback workflow deploys an image that already exists, so nothing is rebuilt.
  tag=$(git ls-remote origin refs/heads/main | cut -f1)
  for ns in $ENVIRONMENTS; do
    gh workflow run rollback.yml -f environment="$ns" -f image_tag="$tag"
  done
  echo
  echo "Deploying ${tag:0:7}. Approve production in GitHub Actions, then run: scripts/lab.sh status"
}

status() {
  if ! cluster_exists; then
    echo "The cluster is off."
    return
  fi
  aws eks update-kubeconfig --name "$CLUSTER" > /dev/null
  for ns in $ENVIRONMENTS; do
    echo "== $ns"
    kubectl get pods -n "$ns"
    host=$(kubectl get service api -n "$ns" --ignore-not-found -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
    if [ -n "$host" ]; then
      echo "http://$host"
      curl -fsS --max-time 10 "http://$host/info" || echo "not answering yet"
      echo
    fi
  done
  echo "== alarms"
  aws cloudwatch describe-alarms --alarm-name-prefix hindsight \
    --query 'MetricAlarms[].[AlarmName,StateValue]' --output text
}

down() {
  init
  if cluster_exists; then
    aws eks update-kubeconfig --name "$CLUSTER" > /dev/null
    # Kubernetes created the load balancers, so Terraform does not know them. They go first.
    for ns in $ENVIRONMENTS; do
      kubectl delete service api -n "$ns" --ignore-not-found
    done
  fi
  terraform -chdir=infra/cluster destroy -input=false -auto-approve

  echo
  echo "Still running and billed by the hour (nothing should be listed):"
  aws eks list-clusters --query 'clusters' --output text
  aws elb describe-load-balancers --query 'LoadBalancerDescriptions[].LoadBalancerName' --output text
  aws ec2 describe-nat-gateways --filter Name=state,Values=pending,available,deleting \
    --query 'NatGateways[].NatGatewayId' --output text
  aws ec2 describe-instances --filters Name=instance-state-name,Values=pending,running \
    --query 'Reservations[].Instances[].InstanceId' --output text
  aws ec2 describe-addresses --query 'Addresses[].PublicIp' --output text
}

case "${1:-}" in
  up | status | token | down) "$1" ;;
  *) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
