#!/bin/bash

# ELARA RDS Cleanup Script
# This script removes the failed RDS setup resources

echo "🧹 Cleaning up failed RDS resources..."

# Delete DB subnet group
echo "🗑️ Deleting DB subnet group..."
aws rds delete-db-subnet-group --db-subnet-group-name elara-subnet-group

# Delete security group
echo "🗑️ Deleting security group..."
aws ec2 delete-security-group --group-id sg-0f5b50d36f60374fb

echo "✅ Cleanup complete!"