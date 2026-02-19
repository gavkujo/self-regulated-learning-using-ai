#!/bin/bash

# ELARA RDS Setup Script
# This script creates a PostgreSQL RDS instance for the ELARA application

# Configuration
DB_INSTANCE_IDENTIFIER="elara-db"
DB_NAME="elara"
DB_USERNAME="elara_admin"
DB_PASSWORD="REDACTED_DB_PASSWORD"  # Change this to a secure password
DB_INSTANCE_CLASS="db.t3.micro"  # Free tier eligible
ALLOCATED_STORAGE="20"
ENGINE="postgres"
ENGINE_VERSION="15.16"
SECURITY_GROUP_NAME="elara-rds-sg"
VPC_ID=""  # Will be auto-detected

echo "🚀 Setting up RDS for ELARA..."

# Get default VPC ID
echo "📡 Getting default VPC..."
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=is-default,Values=true" --query "Vpcs[0].VpcId" --output text)
echo "Using VPC: $VPC_ID"

# Create security group for RDS
echo "🔒 Creating security group..."
SECURITY_GROUP_ID=$(aws ec2 create-security-group \
    --group-name $SECURITY_GROUP_NAME \
    --description "Security group for ELARA RDS PostgreSQL" \
    --vpc-id $VPC_ID \
    --query "GroupId" --output text)

echo "Security Group ID: $SECURITY_GROUP_ID"

# Allow PostgreSQL access (port 5432) from anywhere (you may want to restrict this)
echo "🔓 Adding inbound rule for PostgreSQL..."
aws ec2 authorize-security-group-ingress \
    --group-id $SECURITY_GROUP_ID \
    --protocol tcp \
    --port 5432 \
    --cidr 0.0.0.0/0

# Create DB subnet group (using default subnets)
echo "🌐 Creating DB subnet group..."
SUBNET_IDS=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" --query "Subnets[*].SubnetId" --output text)
SUBNET_ARRAY=($SUBNET_IDS)

aws rds create-db-subnet-group \
    --db-subnet-group-name elara-subnet-group \
    --db-subnet-group-description "Subnet group for ELARA RDS" \
    --subnet-ids ${SUBNET_ARRAY[@]}

# Create RDS instance
echo "🗄️ Creating RDS PostgreSQL instance..."
aws rds create-db-instance \
    --db-instance-identifier $DB_INSTANCE_IDENTIFIER \
    --db-instance-class $DB_INSTANCE_CLASS \
    --engine $ENGINE \
    --engine-version $ENGINE_VERSION \
    --master-username $DB_USERNAME \
    --master-user-password $DB_PASSWORD \
    --allocated-storage $ALLOCATED_STORAGE \
    --db-name $DB_NAME \
    --vpc-security-group-ids $SECURITY_GROUP_ID \
    --db-subnet-group-name elara-subnet-group \
    --publicly-accessible \
    --no-multi-az \
    --storage-type gp2 \
    --backup-retention-period 7 \
    --storage-encrypted

echo "⏳ RDS instance is being created. This may take 10-15 minutes..."
echo "📊 You can check the status with: aws rds describe-db-instances --db-instance-identifier $DB_INSTANCE_IDENTIFIER"

# Wait for RDS to be available
echo "⏳ Waiting for RDS instance to be available..."
aws rds wait db-instance-available --db-instance-identifier $DB_INSTANCE_IDENTIFIER

# Get RDS endpoint
echo "🔗 Getting RDS endpoint..."
RDS_ENDPOINT=$(aws rds describe-db-instances \
    --db-instance-identifier $DB_INSTANCE_IDENTIFIER \
    --query "DBInstances[0].Endpoint.Address" \
    --output text)

echo "✅ RDS Setup Complete!"
echo ""
echo "📋 Database Details:"
echo "   Endpoint: $RDS_ENDPOINT"
echo "   Port: 5432"
echo "   Database: $DB_NAME"
echo "   Username: $DB_USERNAME"
echo "   Password: $DB_PASSWORD"
echo ""
echo "🔧 Add this to your Elastic Beanstalk environment variables:"
echo "   DATABASE_URL=postgresql://$DB_USERNAME:$DB_PASSWORD@$RDS_ENDPOINT:5432/$DB_NAME"
echo ""
echo "💡 To set the environment variable in EB:"
echo "   eb setenv DATABASE_URL=postgresql://$DB_USERNAME:$DB_PASSWORD@$RDS_ENDPOINT:5432/$DB_NAME"