"""
AWS Lambda Handler for FaceToHealth API
Wraps the Flask app for Lambda execution
"""
import json
import os
import sys
import base64
from io import BytesIO
from datetime import datetime

# Add parent directory to path to import from main project
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import boto3
from werkzeug.datastructures import Headers
from werkzeug.wrappers import Request, Response

# Import from main project
from video_processor import VideoProcessor
from werkzeug.utils import secure_filename

# Initialize S3 client
s3_client = boto3.client('s3')
S3_BUCKET = os.environ.get('S3_BUCKET', 'facetohealth-storage')
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def handler(event, context):
    """
    Main Lambda handler function
    Routes requests to appropriate handlers
    """
    try:
        # Debug logging
        print(f"Received event: {json.dumps(event)}")
        
        # Parse event - support both Payload Format 1.0 and 2.0
        # Format 2.0 uses requestContext.http.method and rawPath
        request_context = event.get('requestContext', {})
        
        if 'http' in request_context:
            # Payload Format 2.0
            http_method = request_context['http']['method']
            path = event.get('rawPath', '/')
        else:
            # Payload Format 1.0 (fallback)
            http_method = event.get('httpMethod', 'GET')
            path = event.get('path', '/')
        
        print(f"Parsed - Method: {http_method}, Path: {path}")
        
        headers = event.get('headers', {})
        query_params = event.get('queryStringParameters') or {}
        body = event.get('body', '')
        is_base64 = event.get('isBase64Encoded', False)
        
        # Decode base64 body if needed
        if is_base64 and body:
            body = base64.b64decode(body)
        
        # Route to handlers
        if path == '/api/v1/health' and http_method == 'GET':
            return health_check()
        
        elif path == '/api/v1/info' and http_method == 'GET':
            return api_info()
        
        elif path == '/api/v1/analyze' and http_method == 'POST':
            return analyze_video(event, body, headers)
        
        elif path.startswith('/api/v1/reports/') and http_method == 'GET':
            filename = path.split('/')[-1]
            return download_report(filename)
        
        else:
            return response(404, {
                'error': 'Not found',
                'message': 'The requested endpoint does not exist'
            })
    
    except Exception as e:
        print(f"Error in handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return response(500, {
            'error': 'Internal server error',
            'message': str(e)
        })


def response(status_code, body_dict):
    """Helper to create API Gateway response"""
    # SECURITY: Restrict CORS to specific origins
    # Change this to your UI domain in production
    allowed_origin = os.environ.get('ALLOWED_ORIGIN', '*')
    
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': allowed_origin,
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, x-api-key'
        },
        'body': json.dumps(body_dict)
    }


def health_check():
    """Health check endpoint"""
    return response(200, {
        'status': 'healthy',
        'service': 'FaceToHealth API',
        'version': '1.1.0',
        'environment': 'AWS Lambda',
        'timestamp': datetime.now().isoformat()
    })


def api_info():
    """API information endpoint"""
    return response(200, {
        'service': 'FaceToHealth Backend API',
        'version': '1.1.0',
        'description': 'REST API for health monitoring analysis using facial video',
        'environment': 'AWS Lambda',
        'endpoints': {
            'health': '/api/v1/health',
            'info': '/api/v1/info',
            'analyze': '/api/v1/analyze',
            'reports': '/api/v1/reports/<filename>'
        },
        'supported_formats': list(ALLOWED_EXTENSIONS),
        'max_file_size_mb': 100,
        'storage': 'S3',
        'note': 'Webcam capture not available in Lambda - upload videos only'
    })


def analyze_video(event, body, headers):
    """
    Analyze uploaded video for vital signs
    """
    try:
        # Parse multipart form data
        content_type = headers.get('content-type', headers.get('Content-Type', ''))
        
        if 'multipart/form-data' not in content_type:
            return response(400, {
                'error': 'Invalid content type',
                'message': 'Request must be multipart/form-data'
            })
        
        # Extract boundary
        boundary = content_type.split('boundary=')[-1]
        
        # Parse multipart data (simplified)
        # In production, use python-multipart library
        if isinstance(body, str):
            body = body.encode('latin-1')
        
        # Save to /tmp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        temp_video_path = f'/tmp/video_{timestamp}.mp4'
        
        # Extract video data from multipart (simplified)
        # This is a basic implementation - for production use proper multipart parser
        parts = body.split(f'--{boundary}'.encode())
        video_data = None
        
        for part in parts:
            if b'Content-Type: video' in part or b'filename=' in part:
                # Extract video data after headers
                if b'\r\n\r\n' in part:
                    video_data = part.split(b'\r\n\r\n', 1)[1]
                    # Remove trailing boundary
                    if b'\r\n--' in video_data:
                        video_data = video_data.split(b'\r\n--')[0]
                    break
        
        if not video_data:
            return response(400, {
                'error': 'No video data found',
                'message': 'Could not extract video from request'
            })
        
        # Write video to /tmp
        with open(temp_video_path, 'wb') as f:
            f.write(video_data)
        
        # Process video
        video_processor = VideoProcessor(reports_folder='/tmp/reports')
        os.makedirs('/tmp/reports', exist_ok=True)
        
        result = video_processor.process_and_analyze(temp_video_path)
        
        signal_data = result['signal_data']
        analysis = result['analysis']
        reports = result['reports']
        
        # Upload reports to S3
        s3_report_keys = {}
        for report_type, report_file in reports.items():
            if report_file:
                s3_key = f"reports/{report_file}"
                local_path = f"/tmp/reports/{report_file}"
                
                if os.path.exists(local_path):
                    s3_client.upload_file(local_path, S3_BUCKET, s3_key)
                    s3_report_keys[report_type] = report_file
        
        # Clean up temp files
        if os.path.exists(temp_video_path):
            os.remove(temp_video_path)
        
        # Extract analysis data
        hr_data = analysis.get('heart_rate', {})
        hrv_data = analysis.get('hrv', {})
        resp_data = analysis.get('respiratory', {})
        health_assessment = analysis.get('health_assessment', {})
        classifications = analysis.get('classifications', {})
        capture_info = analysis.get('capture_info', {})
        health_score = analysis.get('health_score', {})
        
        # Helper functions
        def get_classification_label(classification_dict):
            if not classification_dict:
                return 'Unknown'
            return classification_dict.get('label', 'Unknown')
        
        def get_status(classification_dict):
            if not classification_dict:
                return 'Unknown'
            return 'Normal' if classification_dict.get('in_normal_range', False) else 'Abnormal'
        
        # Prepare response
        response_data = {
            'success': True,
            'timestamp': datetime.now().isoformat(),
            'analysis': {
                'health_score': health_score.get('total_score', 0),
                'grade': health_score.get('grade', 'N/A'),
                'heart_rate': {
                    'value': hr_data.get('heart_rate_bpm', 0),
                    'unit': 'BPM',
                    'classification': get_classification_label(classifications.get('heart_rate', {})),
                    'range': classifications.get('heart_rate', {}).get('range', ''),
                    'status': get_status(classifications.get('heart_rate', {}))
                },
                'hrv': {
                    'sdnn': hrv_data.get('hrv_sdnn', 0),
                    'rmssd': hrv_data.get('hrv_rmssd', 0),
                    'unit': 'ms',
                    'classification': get_classification_label(classifications.get('hrv', {})),
                    'range': classifications.get('hrv', {}).get('range', ''),
                    'status': get_status(classifications.get('hrv', {}))
                },
                'respiratory_rate': {
                    'value': resp_data.get('respiratory_rate_bpm', 0),
                    'unit': 'breaths/min',
                    'classification': get_classification_label(classifications.get('respiratory_rate', {})),
                    'range': classifications.get('respiratory_rate', {}).get('range', ''),
                    'status': get_status(classifications.get('respiratory_rate', {}))
                },
                'data_quality': {
                    'percentage': capture_info.get('face_detection_rate', 0),
                    'classification': 'Good' if capture_info.get('face_detection_rate', 0) > 80 else 'Fair' if capture_info.get('face_detection_rate', 0) > 50 else 'Poor',
                    'total_frames': signal_data['total_frames'],
                    'face_detected_frames': signal_data['face_detected_frames']
                }
            },
            'conditions': analysis.get('potential_conditions', []),
            'recommendations': health_assessment.get('recommendation', ''),
            'reports': s3_report_keys
        }
        
        return response(200, response_data)
    
    except Exception as e:
        print(f"Error in analyze_video: {str(e)}")
        import traceback
        traceback.print_exc()
        return response(500, {
            'error': 'Processing error',
            'message': str(e)
        })


def download_report(filename):
    """Generate pre-signed URL for report download"""
    try:
        filename = secure_filename(filename)
        s3_key = f"reports/{filename}"
        
        # Generate pre-signed URL (valid for 1 hour)
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': S3_BUCKET,
                'Key': s3_key
            },
            ExpiresIn=3600
        )
        
        return response(200, {
            'success': True,
            'download_url': url,
            'filename': filename,
            'expires_in': 3600
        })
    
    except Exception as e:
        return response(404, {
            'error': 'File not found',
            'message': str(e)
        })
