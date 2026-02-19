#!/bin/bash

# Set production environment variables for ELARA
echo "Setting production environment variables..."

aws elasticbeanstalk update-environment \
    --environment-name Vision-lms-env \
    --option-settings \
        Namespace=aws:elasticbeanstalk:application:environment,OptionName=DATABASE_URL,Value=postgresql://elara_admin:REDACTED_DB_PASSWORD@REDACTED_RDS_HOST:5432/elara \
        Namespace=aws:elasticbeanstalk:application:environment,OptionName=FLASK_ENV,Value=production \
        Namespace=aws:elasticbeanstalk:application:environment,OptionName=SECRET_KEY,Value=REDACTED_SECRET_KEY \
        Namespace=aws:elasticbeanstalk:application:environment,OptionName=AWS_REGION,Value=us-east-1 \
        Namespace=aws:elasticbeanstalk:application:environment,OptionName=BEDROCK_MODEL_ID,Value=anthropic.claude-3-sonnet-20240229-v1:0

echo "Environment variables set! The application will restart automatically."