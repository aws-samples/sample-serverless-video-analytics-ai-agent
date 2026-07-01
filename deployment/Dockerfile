# AWS Lambda Container Image for FaceToHealth API
FROM public.ecr.aws/lambda/python:3.12

# Install system dependencies for OpenCV
RUN dnf install -y \
    mesa-libGL \
    libgomp \
    && dnf clean all

# Copy requirements from parent directory
COPY requirements.txt ${LAMBDA_TASK_ROOT}/

# Install Python dependencies
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

# Install additional Lambda dependencies
RUN pip install --no-cache-dir boto3>=1.34.0 werkzeug>=3.0.0

# Copy application code from src directory
COPY src/api.py ${LAMBDA_TASK_ROOT}/
COPY src/config.py ${LAMBDA_TASK_ROOT}/
COPY src/video_processor.py ${LAMBDA_TASK_ROOT}/
COPY src/face_detector.py ${LAMBDA_TASK_ROOT}/
COPY src/vitals_analytics.py ${LAMBDA_TASK_ROOT}/
COPY src/report_generator.py ${LAMBDA_TASK_ROOT}/

# Copy Lambda handler from deployment folder
COPY deployment/lambda_handler.py ${LAMBDA_TASK_ROOT}/

# Set the CMD to Lambda handler
CMD ["lambda_handler.handler"]
