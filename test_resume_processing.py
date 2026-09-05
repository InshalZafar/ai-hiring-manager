import os, json

# Ensure the project root is on sys.path
import sys
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from multi_agent.utils import JOB_DESCRIPTION
from backend.app.services.resume_processing import process_resume_file

# Prepare uploads directory
uploads_dir = os.path.join(BASE_DIR, 'uploads')
os.makedirs(uploads_dir, exist_ok=True)

# Create a dummy resume file
resume_path = os.path.join(uploads_dir, 'dummy_resume.txt')
with open(resume_path, 'w', encoding='utf-8') as f:
    f.write('John Doe\nExperience: 3 years Python, LangChain, FastAPI.\nEducation: BSc Computer Science.')

result = process_resume_file(JOB_DESCRIPTION, resume_path)
print('Result keys:', list(result.keys()))
print('Overall score:', result.get('overall_score'))
print('Score breakdown:', json.dumps(result.get('score_breakdown'), indent=2))
