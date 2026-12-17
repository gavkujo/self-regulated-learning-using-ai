#!/usr/bin/env bash
set -euo pipefail

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration - matches your actual AWS resources
APP_NAME="${EB_APP_NAME:-vision-lms}"
ENV_NAME="${EB_ENV_NAME:-Vision-lms-env}"
REGION="${AWS_REGION:-us-east-1}"
PACKAGE_NAME="${DEPLOY_ZIP_NAME:-elara-deploy.zip}"

echo -e "${BLUE}🚀 ELARA Deployment Script${NC}"
echo "=================================="

# Verify required tools
echo -e "${BLUE}Checking prerequisites...${NC}"
if ! command -v aws >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: aws CLI is required.${NC}" >&2
  exit 1
fi

if ! command -v zip >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: zip is required.${NC}" >&2
  exit 1
fi

# Verify AWS credentials
echo -e "${BLUE}Verifying AWS credentials...${NC}"
if ! aws sts get-caller-identity >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: AWS credentials not configured or invalid.${NC}" >&2
  echo "Run: aws configure"
  exit 1
fi

ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
echo -e "${GREEN}✅ AWS Account: ${ACCOUNT_ID}${NC}"

# Calculate S3 bucket name
S3_BUCKET="${EB_S3_BUCKET:-elasticbeanstalk-${REGION}-${ACCOUNT_ID}}"

# Verify AWS resources exist
echo -e "${BLUE}Verifying AWS resources...${NC}"

# Check if EB application exists
if ! aws elasticbeanstalk describe-applications --application-names "$APP_NAME" --region "$REGION" >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: Elastic Beanstalk application '${APP_NAME}' not found.${NC}" >&2
  echo "Available applications:"
  aws elasticbeanstalk describe-applications --region "$REGION" --query 'Applications[*].ApplicationName' --output table
  exit 1
fi
echo -e "${GREEN}✅ EB Application: ${APP_NAME}${NC}"

# Check if EB environment exists
if ! aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: Elastic Beanstalk environment '${ENV_NAME}' not found.${NC}" >&2
  echo "Available environments for ${APP_NAME}:"
  aws elasticbeanstalk describe-environments --application-name "$APP_NAME" --region "$REGION" --query 'Environments[*].EnvironmentName' --output table
  exit 1
fi
echo -e "${GREEN}✅ EB Environment: ${ENV_NAME}${NC}"

# Check if S3 bucket exists
if ! aws s3 ls "s3://${S3_BUCKET}" >/dev/null 2>&1; then
  echo -e "${RED}❌ Error: S3 bucket '${S3_BUCKET}' not accessible.${NC}" >&2
  echo "Available S3 buckets:"
  aws s3 ls | grep elasticbeanstalk || echo "No elasticbeanstalk buckets found"
  exit 1
fi
echo -e "${GREEN}✅ S3 Bucket: ${S3_BUCKET}${NC}"

# Check environment health before deployment
ENV_HEALTH=$(aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" --query 'Environments[0].Health' --output text)
if [[ "$ENV_HEALTH" != "Green" && "$ENV_HEALTH" != "Yellow" ]]; then
  echo -e "${YELLOW}⚠️  Warning: Environment health is '${ENV_HEALTH}'. Deployment may fail.${NC}"
  read -p "Continue anyway? (y/N): " -n 1 -r
  echo
  if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Deployment cancelled."
    exit 1
  fi
fi
echo -e "${GREEN}✅ Environment Health: ${ENV_HEALTH}${NC}"

# Generate version info
TIMESTAMP="$(date +%Y%m%d%H%M%S)"
VERSION_LABEL="${EB_VERSION_LABEL:-v-${TIMESTAMP}}"
S3_KEY="${TIMESTAMP}-${PACKAGE_NAME}"

echo ""
echo -e "${BLUE}Deployment Configuration:${NC}"
echo "  Application: ${APP_NAME}"
echo "  Environment: ${ENV_NAME}"
echo "  Region: ${REGION}"
echo "  Version: ${VERSION_LABEL}"
echo "  S3 Bucket: ${S3_BUCKET}"
echo "  S3 Key: ${S3_KEY}"
echo ""

# Create deployment package
echo -e "${BLUE}📦 Creating deployment package...${NC}"
if [[ -f "$PACKAGE_NAME" ]]; then
  rm -f "$PACKAGE_NAME"
fi

# Create zip with proper exclusions
zip -r "$PACKAGE_NAME" . \
  -x "*.git*" \
     "*.DS_Store" \
     "venv/*" \
     ".venv/*" \
     "__pycache__/*" \
     "*.pyc" \
     "latest/*" \
     "var/*" \
     "instance/*" \
     "*.zip" \
     ".env" \
     "test_exports/*" \
     "feature_audit_checklist.md" \
     "software_requirements_doc.md" \
     "node_modules/*" \
     ".pytest_cache/*" \
     "*.log" \
  >/dev/null

PACKAGE_SIZE=$(du -h "$PACKAGE_NAME" | cut -f1)
echo -e "${GREEN}✅ Package created: ${PACKAGE_NAME} (${PACKAGE_SIZE})${NC}"

# Upload to S3
echo -e "${BLUE}☁️  Uploading to S3...${NC}"
if ! aws s3 cp "$PACKAGE_NAME" "s3://${S3_BUCKET}/${S3_KEY}" --region "$REGION"; then
  echo -e "${RED}❌ Failed to upload to S3${NC}" >&2
  rm -f "$PACKAGE_NAME"
  exit 1
fi
echo -e "${GREEN}✅ Uploaded to s3://${S3_BUCKET}/${S3_KEY}${NC}"

# Create application version
echo -e "${BLUE}📋 Creating application version...${NC}"
if ! aws elasticbeanstalk create-application-version \
  --application-name "$APP_NAME" \
  --version-label "$VERSION_LABEL" \
  --source-bundle S3Bucket="$S3_BUCKET",S3Key="$S3_KEY" \
  --region "$REGION" >/dev/null; then
  echo -e "${RED}❌ Failed to create application version${NC}" >&2
  rm -f "$PACKAGE_NAME"
  exit 1
fi
echo -e "${GREEN}✅ Application version '${VERSION_LABEL}' created${NC}"

# Deploy to environment
echo -e "${BLUE}🚀 Deploying to environment...${NC}"
if ! aws elasticbeanstalk update-environment \
  --environment-name "$ENV_NAME" \
  --version-label "$VERSION_LABEL" \
  --region "$REGION" >/dev/null; then
  echo -e "${RED}❌ Failed to start deployment${NC}" >&2
  rm -f "$PACKAGE_NAME"
  exit 1
fi

# Clean up local package
rm -f "$PACKAGE_NAME"

echo -e "${GREEN}✅ Deployment initiated successfully!${NC}"
echo ""
echo -e "${BLUE}📊 Monitoring deployment...${NC}"
echo "Environment URL: https://Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com"
echo ""
echo "Track deployment status:"
echo "  aws elasticbeanstalk describe-environments --environment-names ${ENV_NAME} --region ${REGION}"
echo ""
echo "View logs:"
echo "  aws elasticbeanstalk request-environment-info --environment-name ${ENV_NAME} --info-type tail --region ${REGION}"
echo ""

# Optional: Wait for deployment to complete
read -p "Wait for deployment to complete? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
  echo -e "${BLUE}⏳ Waiting for deployment...${NC}"
  
  while true; do
    STATUS=$(aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" --query 'Environments[0].Status' --output text)
    HEALTH=$(aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" --query 'Environments[0].Health' --output text)
    
    echo "Status: $STATUS, Health: $HEALTH"
    
    if [[ "$STATUS" == "Ready" ]]; then
      if [[ "$HEALTH" == "Green" ]]; then
        echo -e "${GREEN}🎉 Deployment completed successfully!${NC}"
        break
      elif [[ "$HEALTH" == "Red" ]]; then
        echo -e "${RED}❌ Deployment failed - environment is unhealthy${NC}"
        echo "Check logs for details:"
        echo "  aws logs describe-log-groups --log-group-name-prefix '/aws/elasticbeanstalk/Vision-lms-env'"
        exit 1
      fi
    fi
    
    sleep 10
  done
fi

echo -e "${GREEN}🚀 Deployment script completed!${NC}"