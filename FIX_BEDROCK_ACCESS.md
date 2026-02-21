# Fix Quiz Generation (Bedrock Access Issue)

## Problem
Quiz generation fails with Internal Server Error because the EC2 instance needs AWS Bedrock permissions.

## Solution: Add Bedrock Permissions to EC2 Instance

### Step 1: Find the Instance Profile Role

```bash
# Get the instance profile attached to your environment
aws elasticbeanstalk describe-configuration-settings \
  --application-name vision-lms \
  --environment-name Vision-lms-env \
  --query "ConfigurationSettings[0].OptionSettings[?Namespace=='aws:autoscaling:launchconfiguration' && OptionName=='IamInstanceProfile'].Value" \
  --output text
```

### Step 2: Add Bedrock Policy to the Role

1. Go to AWS IAM Console: https://console.aws.amazon.com/iam/
2. Click "Roles" in left sidebar
3. Search for the instance profile name (usually starts with `aws-elasticbeanstalk-ec2-role`)
4. Click on the role
5. Click "Add permissions" → "Attach policies"
6. Search for "Bedrock" and attach: **AmazonBedrockFullAccess**
7. Click "Add permissions"

### Step 3: Enable Bedrock Model Access

1. Go to AWS Bedrock Console: https://console.aws.amazon.com/bedrock/
2. Click "Model access" in left sidebar
3. Click "Manage model access" button
4. Check the box for **"Claude 3 Sonnet"** (anthropic.claude-3-sonnet-20240229-v1:0)
5. Click "Save changes"
6. Wait for status to change to "Access granted" (usually takes 1-2 minutes)

### Step 4: Restart App (force new instance to pick up IAM changes)

```bash
# Option A: Redeploy (picks up new changes + IAM role)
./deploy.sh

# Option B: Restart app servers
aws elasticbeanstalk restart-app-server --environment-name Vision-lms-env
```

### Step 5: Test Quiz Generation

After restarting, try generating a quiz again. You should now see:
- Either a successful quiz generation
- Or a specific error message indicating what's wrong

## Alternative: Create Custom IAM Policy (More Secure)

Instead of `AmazonBedrockFullAccess`, create a minimal policy:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "bedrock:InvokeModel"
            ],
            "Resource": [
                "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0"
            ]
        }
    ]
}
```

1. Go to IAM → Policies → Create policy
2. Switch to JSON tab and paste above
3. Name it "ElasticBeanstalBedrockAccess"
4. Attach this policy to your EC2 instance role

## Verify It's Working

After fixes, check logs for quiz generation:

```bash
aws elasticbeanstalk request-environment-info --environment-name Vision-lms-env --info-type tail
sleep 3
aws elasticbeanstalk retrieve-environment-info --environment-name Vision-lms-env --info-type tail
```

Look for either:
- ✅ "Successfully generated quiz"
- ❌ Specific error message (AccessDeniedException, etc.)
