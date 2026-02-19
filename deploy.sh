#!/bin/bash
set -e

echo "Creating deployment package..."
zip -r vision-learning-deploy.zip . -x "*.git*" "deploy.sh" "*.DS_Store"

echo "Uploading to S3..."
TIMESTAMP=$(date +%s)
S3_KEY="$TIMESTAMP-vision-learning-deployment.zip"
aws s3 cp vision-learning-deploy.zip s3://elasticbeanstalk-us-east-1-127214193186/$S3_KEY

echo "Creating new application version..."
VERSION_LABEL="v-$TIMESTAMP"
aws elasticbeanstalk create-application-version \
    --application-name vision-lms \
    --version-label $VERSION_LABEL \
    --source-bundle S3Bucket="elasticbeanstalk-us-east-1-127214193186",S3Key="$S3_KEY"

echo "Deploying to environment..."
aws elasticbeanstalk update-environment \
    --environment-name Vision-lms-env \
    --version-label $VERSION_LABEL

echo "Cleaning up..."
rm vision-learning-deploy.zip

echo "Deployment initiated! Check status with: aws elasticbeanstalk describe-environments --environment-names Vision-lms-env"
