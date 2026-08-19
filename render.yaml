services:
  - type: web
    name: uk-policy-tracker
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn app:app --workers 2 --threads 4 --timeout 180
    healthCheckPath: /health
    envVars:
      - key: PYTHON_VERSION
        value: 3.13.5
      - key: MAX_RESULTS_PER_SOURCE
        value: 8
      - key: HTTP_TIMEOUT
        value: 55
