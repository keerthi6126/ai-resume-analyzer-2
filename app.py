import os
import re
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
from werkzeug.utils import secure_filename
import PyPDF2
import google.generativeai as genai
from dotenv import load_dotenv
from authlib.integrations.flask_client import OAuth
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "supersecretkey")

# OAuth Setup
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    access_token_url='https://accounts.google.com/o/oauth2/token',
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/auth',
    authorize_params=None,
    api_base_url='https://www.googleapis.com/oauth2/v1/',
    userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',
    client_kwargs={'scope': 'openid email profile'},
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration'
)

# Gemini Setup
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'txt'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(filepath):
    ext = filepath.rsplit('.', 1)[1].lower()
    text = ""
    if ext == 'pdf':
        try:
            with open(filepath, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text += page.extract_text()
        except Exception as e:
            print(f"Error extracting PDF: {e}")
    elif ext == 'txt':
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                text = f.read()
        except Exception as e:
            print(f"Error extracting TXT: {e}")
    
    return clean_text(text)

def clean_text(text):
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

SKILL_DICTIONARY = {
    'Data Scientist': [
        'python', 'r', 'sql', 'machine learning', 'deep learning', 'statistics', 
        'pandas', 'numpy', 'scikit learn', 'tensorflow', 'pytorch', 'data visualization', 
        'tableau', 'power bi', 'matplotlib', 'seaborn', 'nlp', 'big data', 'hadoop', 'spark'
    ],
    'AI Engineer': [
        'python', 'pytorch', 'tensorflow', 'keras', 'nlp', 'computer vision', 'deep learning', 
        'neural networks', 'transformers', 'gpt', 'bert', 'reinforcement learning', 
        'opencv', 'llm', 'langchain', 'ai ethics', 'mlops', 'aws', 'azure', 'google cloud'
    ],
    'Web Developer': [
        'html', 'css', 'javascript', 'react', 'angular', 'vue', 'node js', 'express', 
        'django', 'flask', 'php', 'laravel', 'ruby on rails', 'mysql', 'postgresql', 
        'mongodb', 'aws', 'docker', 'kubernetes', 'typescript', 'tailwind', 'bootstrap'
    ],
    'Machine Learning Engineer': [
        'python', 'sql', 'machine learning', 'scikit learn', 'xgboost', 'lightgbm', 
        'mlflow', 'dvc', 'kubernetes', 'docker', 'tensorflow', 'pytorch', 
        'feature engineering', 'model deployment', 'aws sagemaker', 'cloud computing', 'distributed systems'
    ],
    'Data Analyst': [
        'sql', 'excel', 'python', 'tableau', 'power bi', 'statistics', 'data cleaning', 
        'data visualization', 'pandas', 'numpy', 'matplotlib', 'seaborn', 'business intelligence', 
        'google analytics', 'sas', 'spss', 'etl'
    ]
}

def calculate_score(text, role):
    # Suggest closest match if role not found
    if role not in SKILL_DICTIONARY:
        # Simple heuristic: find role with most skill matches or just default to Data Scientist
        best_role = 'Data Scientist'
        max_matches = 0
        for r, skills in SKILL_DICTIONARY.items():
            matches = sum(1 for s in skills if re.search(r'\b' + re.escape(s) + r'\b', text))
            if matches > max_matches:
                max_matches = matches
                best_role = r
        role = best_role

    skills = SKILL_DICTIONARY.get(role, [])
    found_skills = []
    for skill in skills:
        # Use regex for word boundaries to avoid partial matches (e.g., 'r' in 'senior')
        if re.search(r'\b' + re.escape(skill) + r'\b', text):
            found_skills.append(skill)
    
    missing_skills = [s for s in skills if s not in found_skills]
    
    # Skill Match (40 marks)
    skill_match_score = (len(found_skills) / len(skills)) * 40 if skills else 0
    
    # Keyword Optimization (20 marks) - basic density check
    words = text.split()
    keyword_density = (len(found_skills) / len(words)) * 100 if words else 0
    keyword_score = min(20, (len(found_skills) / 5) * 20) # Max 20 if 5+ keywords found
    
    # Experience Relevance (20 marks)
    experience_level = "Fresher"
    experience_score = 10
    if any(word in text for word in ['senior', 'experienced', 'lead', 'manager', 'years experience', '5+ years']):
        experience_level = "Experienced"
        experience_score = 20
    elif any(word in text for word in ['intern', 'internship', 'trainee']):
        experience_level = "Intern"
        experience_score = 15

    # Grammar & Formatting (20 marks) - basic rule-based
    grammar_score = 20
    if len(text) < 100: grammar_score -= 10
    if text.count(' ') < 10: grammar_score -= 10

    total_score = skill_match_score + keyword_score + experience_score + grammar_score
    
    return {
        'score': round(total_score, 2),
        'skill_match': round(skill_match_score, 2),
        'keyword_score': round(keyword_score, 2),
        'experience_score': round(experience_score, 2),
        'grammar_score': round(grammar_score, 2),
        'found_skills': found_skills,
        'missing_skills': missing_skills,
        'experience_level': experience_level,
        'ats_compatibility': round(min(100, total_score * 1.1), 2), # Simplified ATS calc
        'job_match': round(skill_match_score * 2.5, 2) # Normalized to 100
    }

def get_career_roadmap(role, missing_skills):
    prompt = f"""
    Generate a detailed career roadmap for a {role}.
    The user is currently missing these skills: {', '.join(missing_skills)}.
    
    Provide the response in the following structured format (JSON-like, but just text blocks):
    1. Role-based learning path (3-4 steps)
    2. Project suggestions (2 ideas)
    3. Interview topics (3-4 topics)
    4. Recommended Courses (3 course names)
    
    Ensure it is professional and encouraging.
    """
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini API error: {e}")
        return "Roadmap generation currently unavailable."

@app.route('/')
def index():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        # Basic mock login
        if email and password:
            session['user'] = {'name': email.split('@')[0], 'email': email}
            return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/login/google')
def login_google():
    redirect_uri = url_for('authorize', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/authorize')
def authorize():
    token = google.authorize_access_token()
    resp = google.get('userinfo')
    user_info = resp.json()
    session['user'] = user_info
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

@app.route('/analyze', methods=['POST'])
def analyze():
    if 'user' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    if 'resume' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['resume']
    role = request.form.get('role')
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        text = extract_text(filepath)
        analysis = calculate_score(text, role)
        roadmap = get_career_roadmap(role, analysis['missing_skills'])
        
        analysis['roadmap'] = roadmap
        analysis['target_role'] = role
        
        session['analysis_results'] = analysis
        
        return jsonify({'redirect': url_for('dashboard')})
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/dashboard')
def dashboard():
    if 'user' not in session or 'analysis_results' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard.html', data=session['analysis_results'])

@app.route('/download_report')
def download_report():
    if 'analysis_results' not in session:
        return redirect(url_for('index'))
    
    data = session['analysis_results']
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    p.setFont("Helvetica-Bold", 16)
    p.drawString(100, 750, "AI Smart Resume Analysis Report")
    
    p.setFont("Helvetica", 12)
    p.drawString(100, 720, f"Target Role: {data['target_role']}")
    p.drawString(100, 700, f"Resume Score: {data['score']}%")
    p.drawString(100, 680, f"ATS Compatibility: {data['ats_compatibility']}%")
    p.drawString(100, 660, f"Job Match: {data['job_match']}%")
    p.drawString(100, 640, f"Experience Level: {data['experience_level']}")
    
    p.drawString(100, 610, "Found Skills:")
    p.drawString(120, 590, ", ".join(data['found_skills'][:10]))
    
    p.drawString(100, 560, "Missing Skills:")
    p.drawString(120, 540, ", ".join(data['missing_skills'][:10]))
    
    p.drawString(100, 510, "Career Roadmap Highlights:")
    roadmap_snippet = data['roadmap'][:500] + "..." if len(data['roadmap']) > 500 else data['roadmap']
    y = 490
    for line in roadmap_snippet.split('\n'):
        if y < 50: break
        p.drawString(120, y, line[:80])
        y -= 15

    p.showPage()
    p.save()
    
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="resume_analysis.pdf", mimetype='application/pdf')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
