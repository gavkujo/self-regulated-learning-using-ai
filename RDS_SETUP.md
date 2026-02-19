# ELARA RDS Setup - Step by Step Commands

## 1. Get your default VPC ID
```bash
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=is-default,Values=true" --query "Vpcs[0].VpcId" --output text)
echo "VPC ID: $VPC_ID"
```

## 2. Create security group for RDS
```bash
SECURITY_GROUP_ID=$(aws ec2 create-security-group \
    --group-name elara-rds-sg \
    --description "Security group for ELARA RDS PostgreSQL" \
    --vpc-id $VPC_ID \
    --query "GroupId" --output text)
echo "Security Group ID: $SECURITY_GROUP_ID"
```

## 3. Allow PostgreSQL access (port 5432)
```bash
aws ec2 authorize-security-group-ingress \
    --group-id $SECURITY_GROUP_ID \
    --protocol tcp \
    --port 5432 \
    --cidr 0.0.0.0/0
```

## 4. Create DB subnet group
```bash
SUBNET_IDS=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" --query "Subnets[*].SubnetId" --output text)
SUBNET_ARRAY=($SUBNET_IDS)

aws rds create-db-subnet-group \
    --db-subnet-group-name elara-subnet-group \
    --db-subnet-group-description "Subnet group for ELARA RDS" \
    --subnet-ids ${SUBNET_ARRAY[@]}
```

## 5. Create RDS PostgreSQL instance
```bash
aws rds create-db-instance \
    --db-instance-identifier elara-db \
    --db-instance-class db.t3.micro \
    --engine postgres \
    --engine-version 15.4 \
    --master-username elara_admin \
    --master-user-password "REDACTED_DB_PASSWORD" \
    --allocated-storage 20 \
    --db-name elara \
    --vpc-security-group-ids $SECURITY_GROUP_ID \
    --db-subnet-group-name elara-subnet-group \
    --publicly-accessible \
    --no-multi-az \
    --storage-type gp2 \
    --backup-retention-period 7 \
    --storage-encrypted
```

## 6. Wait for RDS to be ready (10-15 minutes)
```bash
aws rds wait db-instance-available --db-instance-identifier elara-db
```

## 7. Get RDS endpoint
```bash
RDS_ENDPOINT=$(aws rds describe-db-instances \
    --db-instance-identifier elara-db \
    --query "DBInstances[0].Endpoint.Address" \
    --output text)
echo "RDS Endpoint: $RDS_ENDPOINT"
```

## 8. Set Elastic Beanstalk environment variable
```bash
eb setenv DATABASE_URL=postgresql://elara_admin:REDACTED_DB_PASSWORD@$RDS_ENDPOINT:5432/elara
```

## Database Connection Details
- **Endpoint**: Will be provided after creation
- **Port**: 5432
- **Database**: elara
- **Username**: elara_admin
- **Password**: REDACTED_DB_PASSWORD (change this!)

## Cost Information
- **db.t3.micro**: Free tier eligible (750 hours/month)
- **Storage**: 20GB (free tier: 20GB)
- **Backup**: 7 days retention
- **Estimated cost**: $0 (within free tier limits)

## Security Notes
- Change the default password before production use
- Consider restricting the security group to specific IP ranges
- Enable encryption at rest (already included)