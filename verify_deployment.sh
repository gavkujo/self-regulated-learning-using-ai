#!/usr/bin/env bash
set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
ENV_NAME="${EB_ENV_NAME:-Vision-lms-env}"
REGION="${AWS_REGION:-us-east-1}"
BASE_URL="https://Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com"

echo -e "${BLUE}🔍 ELARA Post-Deployment Verification${NC}"
echo "======================================"

# Check environment status
echo -e "${BLUE}Checking environment status...${NC}"
ENV_STATUS=$(aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" --query 'Environments[0].Status' --output text)
ENV_HEALTH=$(aws elasticbeanstalk describe-environments --environment-names "$ENV_NAME" --region "$REGION" --query 'Environments[0].Health' --output text)

echo "Environment Status: $ENV_STATUS"
echo "Environment Health: $ENV_HEALTH"

if [[ "$ENV_STATUS" != "Ready" ]]; then
    echo -e "${RED}❌ Environment is not ready. Current status: $ENV_STATUS${NC}"
    exit 1
fi

if [[ "$ENV_HEALTH" == "Red" ]]; then
    echo -e "${RED}❌ Environment health is Red. Check logs for issues.${NC}"
    exit 1
elif [[ "$ENV_HEALTH" == "Yellow" ]]; then
    echo -e "${YELLOW}⚠️  Environment health is Yellow. Some issues may exist.${NC}"
fi

echo -e "${GREEN}✅ Environment is ready${NC}"

# Test basic connectivity
echo -e "${BLUE}Testing basic connectivity...${NC}"
if curl -s --max-time 10 "$BASE_URL" >/dev/null; then
    echo -e "${GREEN}✅ Application is responding${NC}"
else
    echo -e "${RED}❌ Application is not responding${NC}"
    echo "URL: $BASE_URL"
    exit 1
fi

# Test specific endpoints
echo -e "${BLUE}Testing application endpoints...${NC}"

# Test home page
echo -n "Home page (/)... "
if curl -s --max-time 10 "$BASE_URL/" | grep -q "ELARA\|Vision-Learning"; then
    echo -e "${GREEN}✅${NC}"
else
    echo -e "${RED}❌${NC}"
fi

# Test login page
echo -n "Login page (/login)... "
if curl -s --max-time 10 "$BASE_URL/login" | grep -q "login\|Login"; then
    echo -e "${GREEN}✅${NC}"
else
    echo -e "${RED}❌${NC}"
fi

# Test register page
echo -n "Register page (/register)... "
if curl -s --max-time 10 "$BASE_URL/register" | grep -q "register\|Register"; then
    echo -e "${GREEN}✅${NC}"
else
    echo -e "${RED}❌${NC}"
fi

# Check for common error patterns
echo -e "${BLUE}Checking for common errors...${NC}"
HOME_CONTENT=$(curl -s --max-time 10 "$BASE_URL/" || echo "")

if echo "$HOME_CONTENT" | grep -q "500\|Internal Server Error"; then
    echo -e "${RED}❌ 500 Internal Server Error detected${NC}"
elif echo "$HOME_CONTENT" | grep -q "404\|Not Found"; then
    echo -e "${RED}❌ 404 Not Found error detected${NC}"
elif echo "$HOME_CONTENT" | grep -q "Database\|Connection"; then
    echo -e "${YELLOW}⚠️  Possible database connection issue${NC}"
else
    echo -e "${GREEN}✅ No obvious errors detected${NC}"
fi

# Check recent logs for errors
echo -e "${BLUE}Checking recent application logs...${NC}"
echo "Requesting recent logs..."

# Request logs (this may take a moment)
aws elasticbeanstalk request-environment-info \
    --environment-name "$ENV_NAME" \
    --info-type tail \
    --region "$REGION" >/dev/null 2>&1

sleep 5

# Retrieve logs
LOG_INFO=$(aws elasticbeanstalk retrieve-environment-info \
    --environment-name "$ENV_NAME" \
    --info-type tail \
    --region "$REGION" \
    --query 'EnvironmentInfo[0].Message' \
    --output text 2>/dev/null || echo "")

if [[ -n "$LOG_INFO" && "$LOG_INFO" != "None" ]]; then
    echo "Recent log entries:"
    echo "$LOG_INFO" | tail -20
    
    # Check for specific error patterns
    if echo "$LOG_INFO" | grep -q "ERROR\|Exception\|Traceback"; then
        echo -e "${YELLOW}⚠️  Errors found in logs - check above output${NC}"
    else
        echo -e "${GREEN}✅ No errors in recent logs${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  Could not retrieve logs${NC}"
fi

# Database connectivity test
echo -e "${BLUE}Testing database connectivity...${NC}"
DB_TEST_RESPONSE=$(curl -s --max-time 15 "$BASE_URL/dashboard" || echo "")

if echo "$DB_TEST_RESPONSE" | grep -q "Please log in\|login"; then
    echo -e "${GREEN}✅ Database connection appears to be working (redirected to login)${NC}"
elif echo "$DB_TEST_RESPONSE" | grep -q "Database\|Connection\|500"; then
    echo -e "${RED}❌ Possible database connection issue${NC}"
else
    echo -e "${YELLOW}⚠️  Database status unclear${NC}"
fi

# Environment variables check
echo -e "${BLUE}Checking environment configuration...${NC}"
ENV_CONFIG=$(aws elasticbeanstalk describe-configuration-settings \
    --application-name "vision-lms" \
    --environment-name "$ENV_NAME" \
    --region "$REGION" \
    --query 'ConfigurationSettings[0].OptionSettings[?Namespace==`aws:elasticbeanstalk:application:environment`]' \
    --output json 2>/dev/null || echo "[]")

if echo "$ENV_CONFIG" | grep -q "DATABASE_URL"; then
    echo -e "${GREEN}✅ DATABASE_URL is configured${NC}"
else
    echo -e "${RED}❌ DATABASE_URL not found in environment${NC}"
fi

if echo "$ENV_CONFIG" | grep -q "SECRET_KEY"; then
    echo -e "${GREEN}✅ SECRET_KEY is configured${NC}"
else
    echo -e "${RED}❌ SECRET_KEY not found in environment${NC}"
fi

if echo "$ENV_CONFIG" | grep -q "AWS_REGION"; then
    echo -e "${GREEN}✅ AWS_REGION is configured${NC}"
else
    echo -e "${YELLOW}⚠️  AWS_REGION not explicitly set${NC}"
fi

# Summary
echo ""
echo -e "${BLUE}📊 Verification Summary${NC}"
echo "======================="
echo "Environment URL: $BASE_URL"
echo "Environment Status: $ENV_STATUS"
echo "Environment Health: $ENV_HEALTH"
echo ""

if [[ "$ENV_HEALTH" == "Green" ]]; then
    echo -e "${GREEN}🎉 Deployment verification completed successfully!${NC}"
    echo -e "${GREEN}Your ELARA application should be accessible at:${NC}"
    echo -e "${GREEN}$BASE_URL${NC}"
else
    echo -e "${YELLOW}⚠️  Deployment verification completed with warnings.${NC}"
    echo "Check the issues noted above and monitor the application."
fi

echo ""
echo "Useful commands for monitoring:"
echo "  aws elasticbeanstalk describe-environments --environment-names $ENV_NAME --region $REGION"
echo "  aws elasticbeanstalk describe-events --environment-name $ENV_NAME --region $REGION"
echo "  aws logs describe-log-groups --log-group-name-prefix '/aws/elasticbeanstalk/$ENV_NAME'"