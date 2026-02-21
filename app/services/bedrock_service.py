import boto3
import json
from botocore.exceptions import ClientError
import logging

logger = logging.getLogger(__name__)

class BedrockService:
    """Service for AWS Bedrock AI interactions"""
    
    def __init__(self, region_name='us-east-1', model_id='anthropic.claude-3-sonnet-20240229-v1:0'):
        """Initialize Bedrock client"""
        self.bedrock = boto3.client('bedrock-runtime', region_name=region_name)
        self.model_id = model_id
    
    def invoke_model(self, user_message, system_prompt=None, history=None, max_tokens=2048):
        """
        Invoke AI model with message and context
        
        Args:
            user_message: User's message
            system_prompt: System instructions
            history: Previous conversation history
            max_tokens: Maximum tokens in response
            
        Returns:
            str: Model response or error message
        """
        try:
            full_prompt = self._build_prompt(user_message, system_prompt, history)
            
            body = json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": full_prompt}]
            })
            
            response = self.bedrock.invoke_model(
                body=body,
                modelId=self.model_id
            )
            
            response_body = json.loads(response['body'].read())
            return response_body['content'][0]['text']
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_message = e.response['Error'].get('Message', '')
            logger.error(f"AWS Bedrock error: {error_code} - {error_message}")
            logger.exception("Full Bedrock error:")
            
            if error_code == 'ThrottlingException':
                return "API overloaded. Please wait and try again."
            elif error_code == 'AccessDeniedException':
                return f"Access denied to Bedrock. Please enable model access in AWS console."
            return f"Service error: {error_code} - {error_message}"
            
        except Exception as e:
            logger.error(f"Unexpected error in Bedrock service: {str(e)}")
            logger.exception("Full traceback:")
            return f"An unexpected error occurred: {str(e)}"
    
    def _build_prompt(self, user_message, system_prompt=None, history=None):
        """Build complete prompt from components"""
        full_prompt = ""
        
        if system_prompt:
            full_prompt += system_prompt.strip() + "\n\n"
        
        if history:
            for turn in history:
                role = turn.get("role", "user").capitalize()
                content = turn.get("content", "")
                full_prompt += f"{role}: {content.strip()}\n\n"
        
        full_prompt += f"User: {user_message.strip()}\n\nAssistant:"
        return full_prompt
