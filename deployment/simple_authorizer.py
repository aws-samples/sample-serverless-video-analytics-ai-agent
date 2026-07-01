"""
Simple Lambda Authorizer for API Gateway HTTP API
Validates API key from x-api-key header using constant-time comparison
"""
import os
import hmac

def handler(event, context):
    """
    Lambda authorizer for HTTP API (Payload Format 2.0)
    Uses constant-time comparison to prevent timing attacks
    """
    # DO NOT log the full event as it may contain API keys
    print(f"Authorizer invoked for route: {event.get('requestContext', {}).get('routeArn', 'unknown')}")
    
    # Get API key from environment variable (REQUIRED)
    valid_api_key = os.environ.get('API_KEY')
    
    if not valid_api_key:
        print("ERROR: API_KEY environment variable not set!")
        return {'isAuthorized': False}
    
    # Extract API key from headers
    headers = event.get('headers', {})
    provided_api_key = headers.get('x-api-key') or headers.get('X-Api-Key')
    
    # Validate API key using constant-time comparison to prevent timing attacks
    if provided_api_key and hmac.compare_digest(provided_api_key, valid_api_key):
        print("API key validation: SUCCESS")
        return {
            'isAuthorized': True,
            'context': {
                'authorized': 'true'
            }
        }
    else:
        print("API key validation: FAILED")
        return {'isAuthorized': False}
