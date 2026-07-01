#!/bin/bash
# Step 5: Create S3 Bucket for Storage

set -e

echo "=========================================="
echo "Step 5: Create S3 Bucket"
echo "=========================================="
echo ""

S3_BUCKET="${S3_BUCKET:-facetohealth-storage-$(whoami)}"
REGION="${AWS_REGION:-us-east-1}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "Configuration:"
echo "  Bucket: $S3_BUCKET"
echo "  Region: $REGION"
echo ""

if aws s3 ls s3://$S3_BUCKET 2>/dev/null; then
    echo -e "${YELLOW}Bucket already exists${NC}"
else
    echo "Creating S3 bucket..."
    if [ "$REGION" == "us-east-1" ]; then
        aws s3 mb s3://$S3_BUCKET
    else
        aws s3 mb s3://$S3_BUCKET --region $REGION
    fi
    echo -e "${GREEN}✓ Bucket created${NC}"
fi
echo ""

echo "Blocking public access..."
aws s3api put-public-access-block \
  --bucket $S3_BUCKET \
  --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
echo -e "${GREEN}✓ Public access blocked${NC}"
echo ""

echo "=========================================="
echo -e "${GREEN}Step 5 Complete${NC}"
echo "=========================================="
echo ""
echo "S3 Bucket: $S3_BUCKET"
echo ""
echo "Save this for next steps:"
echo "  export S3_BUCKET=$S3_BUCKET"
echo ""
echo "Next step: Run step6_create_iam_role.sh"
