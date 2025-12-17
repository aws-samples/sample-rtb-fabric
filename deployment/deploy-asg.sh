#!/bin/bash
set -e

export AWS_PAGER=""

# 环境准备
PREFIX="${1:-test1}"
REGION="${2:-us-east-1}"
STACK_NAME="${PREFIX}-rtbfabric-asg-stack"
TAG_VALUE="${PREFIX}-rtbfabric-asg"
IMAGE_NAME="rtb-server"
KEY_NAME="${3:-}"  # Optional: EC2 key pair name
ROLE_NAME="${PREFIX}-rtbfabric-asg-endpoint-role"

echo "=== RTB Auto Scaling Group Deployment ==="
echo "Prefix: $PREFIX | Region: $REGION | Stack: $STACK_NAME"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 创建 IAM 角色
echo "Creating IAM role..."
if ! aws iam get-role --role-name $ROLE_NAME &> /dev/null; then
    aws iam create-role --role-name $ROLE_NAME --tags Key=usage,Value=$TAG_VALUE Key=RTBFabricManagedEndpoint,Value=true \
        --assume-role-policy-document '{
          "Version": "2012-10-17",
          "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": ["rtbfabric.amazonaws.com", "rtbfabric-endpoints.amazonaws.com"]},
            "Action": "sts:AssumeRole"
          }]
        }'
    
    aws iam put-role-policy --role-name $ROLE_NAME --policy-name "${ROLE_NAME}-policy" \
        --policy-document "{
          \"Version\": \"2012-10-17\",
          \"Statement\": [{
            \"Effect\": \"Allow\",
            \"Action\": [
              \"autoscaling:DescribeAutoScalingGroups\",
              \"ec2:DescribeInstanceStatus\",
              \"ec2:DescribeInstances\",
              \"ec2:DescribeAvailabilityZones\"
            ],
            \"Resource\": \"*\",
            \"Condition\": {\"StringEquals\": {\"ec2:Region\": \"$REGION\"}}
          }]
        }"
fi
ROLE_ARN=$(aws iam get-role --role-name $ROLE_NAME --query 'Role.Arn' --output text)

# 构建并推送镜像
echo "Building and pushing image..."
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_URI="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/$IMAGE_NAME"

aws ecr describe-repositories --repository-names $IMAGE_NAME --region $REGION &> /dev/null || \
    aws ecr create-repository --repository-name $IMAGE_NAME --region $REGION --tags Key=usage,Value=$TAG_VALUE

aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ECR_URI
docker build -t $IMAGE_NAME $SCRIPT_DIR/.. && docker tag $IMAGE_NAME:latest $ECR_URI:latest && docker push $ECR_URI:latest

# 部署 CloudFormation
echo "Deploying CloudFormation stack..."
if [ -z "$KEY_NAME" ]; then
  aws cloudformation create-stack \
    --stack-name $STACK_NAME \
    --template-body file://$SCRIPT_DIR/cloudformation-asg.yaml \
    --capabilities CAPABILITY_IAM \
    --region $REGION \
    --tags Key=usage,Value=$TAG_VALUE
else
  aws cloudformation create-stack \
    --stack-name $STACK_NAME \
    --template-body file://$SCRIPT_DIR/cloudformation-asg.yaml \
    --parameters ParameterKey=KeyName,ParameterValue=$KEY_NAME \
    --capabilities CAPABILITY_IAM \
    --region $REGION \
    --tags Key=usage,Value=$TAG_VALUE
fi

echo "Waiting for stack creation (5-10 minutes)..."
aws cloudformation wait stack-create-complete --stack-name $STACK_NAME --region $REGION

LB_URL=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION \
  --query 'Stacks[0].Outputs[?OutputKey==`LoadBalancerURL`].OutputValue' --output text)

# 获取 ASG 信息
ASG_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION \
  --query 'Stacks[0].Outputs[?OutputKey==`AutoScalingGroupName`].OutputValue' --output text)
VPC_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION \
  --query 'Stacks[0].Outputs[?OutputKey==`VpcId`].OutputValue' --output text)
SUBNET_IDS=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION \
  --query 'Stacks[0].Outputs[?OutputKey==`SubnetIds`].OutputValue' --output text | tr ',' ' ')
SG_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION \
  --query 'Stacks[0].Outputs[?OutputKey==`SecurityGroupId`].OutputValue' --output text)

echo ""
echo "=== Deployment Complete ==="
echo "Stack: $STACK_NAME"
echo "Load Balancer URL: $LB_URL"
echo "ECR Repository: $ECR_URI"
echo ""
echo "Test: curl -X POST $LB_URL -H 'Content-Type: application/json' -d @rtb.json"

echo ""
echo "=== Generating RTB Fabric Script ==="
cat > rtb-fabric-script-asg-${PREFIX}.sh << EOF
#!/bin/bash

# Create Responder Gateway Command
aws rtbfabric create-responder-gateway \\
--vpc-id $VPC_ID \\
--subnet-ids $SUBNET_IDS \\
--security-group-ids $SG_ID \\
--port 8080 \\
--protocol HTTP \\
--managed-endpoint-configuration '{
"autoScalingGroups": {
  "autoScalingGroupNames": "$ASG_NAME",
  "roleArn": "$ROLE_ARN"
}
}' \\
--region $REGION \\
--description "$PREFIX rtbfabric asg endpoint" | tee /tmp/gateway-asg-${PREFIX}.json

# Create inbound external link Command
export GATEWAY_ID=\$(cat /tmp/gateway-asg-${PREFIX}.json | jq -r '.gatewayId')
aws rtbfabric create-inbound-external-link --gateway-id \$GATEWAY_ID \\
    --region $REGION \\
    --log-settings '{
    "applicationLogs": {
      "sampling": {
        "errorLog": 100,
        "filterLog": 100
      }
    }
  }'
EOF

chmod +x rtb-fabric-script-asg-${PREFIX}.sh
echo "RTB Fabric script generated: rtb-fabric-script-asg-${PREFIX}.sh"

