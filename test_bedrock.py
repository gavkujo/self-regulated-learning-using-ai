#!/usr/bin/env python3
"""
Test Bedrock service separately to identify quiz generation issue
"""
import os
import sys
import json
import boto3
from botocore.exceptions import ClientError, NoCredentialsError

# Test 1: Check AWS credentials
print("=" * 60)
print("Test 1: AWS Credentials")
print("=" * 60)

try:
    session = boto3.Session()
    credentials = session.get_credentials()
    if credentials:
        print("✅ AWS credentials found")
        print(f"   Access Key: {credentials.access_key[:10]}...")
    else:
        print("❌ No AWS credentials found")
        sys.exit(1)
except Exception as e:
    print(f"❌ Error getting credentials: {e}")
    sys.exit(1)

# Test 2: Check Bedrock client connection
print("\n" + "=" * 60)
print("Test 2: Bedrock Client Connection")
print("=" * 60)

try:
    bedrock = boto3.client(
        service_name='bedrock-runtime',
        region_name='us-east-1'
    )
    print("✅ Bedrock client created successfully")
except Exception as e:
    print(f"❌ Failed to create Bedrock client: {e}")
    sys.exit(1)

# Test 3: List available models
print("\n" + "=" * 60)
print("Test 3: Check Bedrock Model Access")
print("=" * 60)

try:
    # Try to list foundation models (requires bedrock client, not bedrock-runtime)
    bedrock_control = boto3.client('bedrock', region_name='us-east-1')
    response = bedrock_control.list_foundation_models()
    
    claude_models = [m for m in response.get('modelSummaries', []) if 'claude' in m.get('modelId', '').lower()]
    
    if claude_models:
        print(f"✅ Found {len(claude_models)} Claude models available")
        for model in claude_models[:3]:
            print(f"   - {model.get('modelId')}")
    else:
        print("⚠️  No Claude models found, but may still work")
        
except Exception as e:
    print(f"⚠️  Could not list models (may not have permission): {e}")
    print("   This is OK - proceeding with inference test...")

# Test 4: Try simple inference
print("\n" + "=" * 60)
print("Test 4: Bedrock Inference Test")
print("=" * 60)

model_id = "anthropic.claude-3-sonnet-20240229-v1:0"
print(f"Using model: {model_id}")

try:
    # Test with a simple prompt
    test_prompt = "Generate 2 multiple-choice questions about Python programming. Return ONLY valid JSON in this format: [{\"question\": \"...\", \"options\": [\"A\", \"B\", \"C\", \"D\"], \"answer\": 0}]"
    
    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1000,
        "messages": [
            {
                "role": "user",
                "content": test_prompt
            }
        ]
    })
    
    print("\n📤 Sending request to Bedrock...")
    response = bedrock.invoke_model(
        modelId=model_id,
        body=body
    )
    
    response_body = json.loads(response.get('body').read())
    
    print("✅ Bedrock API call successful!")
    print(f"   Stop reason: {response_body.get('stop_reason')}")
    print(f"   Usage: {response_body.get('usage')}")
    
    # Extract content
    if 'content' in response_body and len(response_body['content']) > 0:
        content = response_body['content'][0].get('text', '')
        print(f"\n📝 Response preview (first 500 chars):")
        print(content[:500])
        
        # Try to parse as JSON
        import re
        json_match = re.search(r'\[\s*\{.*\}\s*\]', content, re.DOTALL)
        if json_match:
            try:
                questions = json.loads(json_match.group(0))
                print(f"\n✅ Successfully parsed {len(questions)} questions from response")
            except json.JSONDecodeError as e:
                print(f"\n⚠️  JSON in response but failed to parse: {e}")
        else:
            print("\n⚠️  No JSON array found in response")
    
    print("\n" + "=" * 60)
    print("🎉 All tests passed! Bedrock is working.")
    print("=" * 60)
    
except ClientError as e:
    error_code = e.response.get('Error', {}).get('Code', 'Unknown')
    error_message = e.response.get('Error', {}).get('Message', str(e))
    
    print(f"❌ Bedrock API Error ({error_code}):")
    print(f"   {error_message}")
    
    if error_code == 'AccessDeniedException':
        print("\n💡 Solution: You need to enable model access in Bedrock console")
        print("   1. Go to: https://console.aws.amazon.com/bedrock")
        print("   2. Click 'Model access' in left sidebar")
        print("   3. Click 'Manage model access'")
        print("   4. Enable 'Claude 3 Sonnet' model")
        print("   5. Wait for access to be granted")
    
    sys.exit(1)
    
except NoCredentialsError:
    print("❌ No AWS credentials configured")
    print("\n💡 Solution: Configure AWS credentials")
    print("   Run: aws configure")
    sys.exit(1)
    
except Exception as e:
    print(f"❌ Unexpected error: {type(e).__name__}")
    print(f"   {str(e)}")
    import traceback
    print("\nFull traceback:")
    traceback.print_exc()
    sys.exit(1)
