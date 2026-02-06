from flask import Flask, render_template, jsonify, request
import pandas as pd
import json
import openai
from pdfminer.high_level import extract_text
from flask_cors import CORS
from supabase_helper import init_supabase

def load_config(file_name):
    # Load the config file
    with open(file_name) as f:
        return json.load(f)

config = load_config('config.json')
app = Flask(__name__)
CORS(app)
app.config['TEMPLATES_AUTO_RELOAD'] = True

# Initialize Supabase
supabase = init_supabase(config)
if supabase is None:
    print("⚠️  Warning: Supabase is not configured. Please update config.json")
else:
    print("✅ Flask app connected to Supabase")

def read_pdf(file_path):
    try:
        text = extract_text(file_path)
        return text
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")
        return None
    except Exception as e:
        print(f"An error occurred while reading the PDF: {e}")
        return None

# db = load_config('config.json')['db_path']
# try:
#     api_key = load_config('config.json')['OpenAI_API_KEY']
#     print("API key found")
# except:
#     print("No OpenAI API key found. Please add one to config.json")

# try:
#     gpt_model = load_config('config.json')['OpenAI_Model']
#     print("Model found")
# except:
#     print("No OpenAI Model found or it's incorrectly specified in the config. Please add one to config.json")

@app.route('/')
def home():
    jobs = read_jobs_from_db()
    return render_template('jobs.html', jobs=jobs)

@app.route('/db_viewer')
def db_viewer():
    if supabase is None:
        return "Supabase is not configured", 500

    try:
        # Get statistics from Supabase
        total_jobs = supabase.client.table("jobs").select("id", count="exact").execute().count or 0
        applied_count = supabase.client.table("jobs").select("id", count="exact").eq("applied", 1).execute().count or 0
        rejected_count = supabase.client.table("jobs").select("id", count="exact").eq("rejected", 1).execute().count or 0
        interview_count = supabase.client.table("jobs").select("id", count="exact").eq("interview", 1).execute().count or 0
        hidden_count = supabase.client.table("jobs").select("id", count="exact").eq("hidden", 1).execute().count or 0
        pending_count = supabase.client.table("jobs").select("id", count="exact").eq("applied", 0).eq("rejected", 0).eq("interview", 0).eq("hidden", 0).execute().count or 0

        # Mock columns for display (since we know the schema)
        columns = [
            (0, 'id', 'BIGINT'),
            (1, 'job_id', 'TEXT'),
            (2, 'title', 'TEXT'),
            (3, 'company', 'TEXT'),
            (4, 'location', 'TEXT'),
            (5, 'date', 'TEXT'),
            (6, 'job_url', 'TEXT'),
            (7, 'job_description', 'TEXT'),
            (8, 'applied', 'INTEGER'),
            (9, 'hidden', 'INTEGER'),
            (10, 'interview', 'INTEGER'),
            (11, 'rejected', 'INTEGER'),
            (12, 'date_loaded', 'TEXT'),
        ]

        stats = {
            'total': total_jobs,
            'applied': applied_count,
            'rejected': rejected_count,
            'interview': interview_count,
            'hidden': hidden_count,
            'pending': pending_count
        }

        return render_template('db_viewer.html', stats=stats, columns=columns)
    except Exception as e:
        print(f"Error in db_viewer: {e}")
        return f"Error: {e}", 500

@app.route('/api/db_data')
def get_db_data():
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        # Get filter parameters
        status = request.args.get('status', 'all')
        search = request.args.get('search', '')

        # Build Supabase query
        query = supabase.client.table("jobs").select("*")

        # Apply status filters
        if status == 'applied':
            query = query.eq("applied", 1)
        elif status == 'rejected':
            query = query.eq("rejected", 1)
        elif status == 'interview':
            query = query.eq("interview", 1)
        elif status == 'hidden':
            query = query.eq("hidden", 1)
        elif status == 'pending':
            query = query.eq("applied", 0).eq("rejected", 0).eq("interview", 0).eq("hidden", 0)

        # Apply search filter (Supabase supports ilike for case-insensitive search)
        if search:
            # Note: Supabase doesn't support OR across multiple columns easily in the Python client
            # We'll need to filter client-side or use multiple queries
            response = query.order("id", desc=True).execute()
            jobs = response.data

            # Filter on client side for search
            if search:
                search_lower = search.lower()
                jobs = [job for job in jobs if
                       search_lower in job.get('title', '').lower() or
                       search_lower in job.get('company', '').lower() or
                       search_lower in job.get('location', '').lower()]
        else:
            response = query.order("id", desc=True).execute()
            jobs = response.data

        return jsonify(jobs)
    except Exception as e:
        print(f"Error in get_db_data: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/job/<int:job_id>')
def job(job_id):
    jobs = read_jobs_from_db()
    return render_template('./templates/job_description.html', job=jobs[job_id])

@app.route('/get_all_jobs')
def get_all_jobs():
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        response = supabase.client.table("jobs").select("*").order("id", desc=True).execute()
        return jsonify(response.data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/job_details/<int:job_id>')
def job_details(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        response = supabase.client.table("jobs").select("*").eq("id", job_id).execute()
        if response.data:
            return jsonify(response.data[0])
        else:
            return jsonify({"error": "Job not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/hide_job/<int:job_id>', methods=['POST'])
def hide_job(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        supabase.client.table("jobs").update({"hidden": 1}).eq("id", job_id).execute()
        return jsonify({"success": "Job marked as hidden"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/mark_applied/<int:job_id>', methods=['POST'])
def mark_applied(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        print(f"Applied clicked! Job ID: {job_id}")
        supabase.client.table("jobs").update({"applied": 1}).eq("id", job_id).execute()
        return jsonify({"success": "Job marked as applied"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/mark_interview/<int:job_id>', methods=['POST'])
def mark_interview(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        print(f"Interview clicked! Job ID: {job_id}")
        supabase.client.table("jobs").update({"interview": 1}).eq("id", job_id).execute()
        return jsonify({"success": "Job marked as interview"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/mark_rejected/<int:job_id>', methods=['POST'])
def mark_rejected(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        print(f"Rejected clicked! Job ID: {job_id}")
        supabase.client.table("jobs").update({"rejected": 1}).eq("id", job_id).execute()
        return jsonify({"success": "Job marked as rejected"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/get_cover_letter/<int:job_id>')
def get_cover_letter(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    try:
        response = supabase.client.table("jobs").select("cover_letter").eq("id", job_id).execute()
        if response.data:
            return jsonify({"cover_letter": response.data[0].get('cover_letter')})
        else:
            return jsonify({"error": "Cover letter not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/get_resume/<int:job_id>', methods=['POST'])
def get_resume(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    print("Resume clicked!")
    try:
        response = supabase.client.table("jobs").select("job_description, title, company").eq("id", job_id).execute()
        if not response.data:
            return jsonify({"error": "Job not found"}), 404
        job = response.data[0]
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    resume = read_pdf(config["resume_path"])

    # Check if OpenAI API key is empty
    if not config["OpenAI_API_KEY"]:
        print("Error: OpenAI API key is empty.")
        return jsonify({"error": "OpenAI API key is empty."}), 400

    openai.api_key = config["OpenAI_API_KEY"]
    consideration = ""
    user_prompt = ("You are a career coach with a client that is applying for a job as a " 
                   + job['title'] + " at " + job['company'] 
                   + ". They have a resume that you need to review and suggest how to tailor it for the job. "
                   "Approach this task in the following steps: \n 1. Highlight three to five most important responsibilities for this role based on the job description. "
                   "\n2. Based on these most important responsibilities from the job description, please tailor the resume for this role. Do not make information up. "
                   "Respond with the final resume only. \n\n Here is the job description: " 
                   + job['job_description'] + "\n\n Here is the resume: " + resume)
    if consideration:
        user_prompt += "\nConsider incorporating that " + consideration

    try:
        completion = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "user", "content": user_prompt},
            ],
        )
        response = completion.choices[0].message.content
    except Exception as e:
        print(f"Error connecting to OpenAI: {e}")
        return jsonify({"error": f"Error connecting to OpenAI: {e}"}), 500

    try:
        print(f'Updating job {job_id} with generated resume')
        supabase.client.table("jobs").update({"resume": response}).eq("id", job_id).execute()
        return jsonify({"resume": response}), 200
    except Exception as e:
        print(f"Error updating Supabase: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/get_CoverLetter/<int:job_id>', methods=['POST'])
def get_CoverLetter(job_id):
    if supabase is None:
        return jsonify({"error": "Supabase is not configured"}), 500

    print("CoverLetter clicked!")

    def get_chat_gpt(prompt):
        try:
            completion = openai.ChatCompletion.create(
                model=config["OpenAI_Model"],
                messages=[
                    {"role": "user", "content": prompt},
                ],
            )
            return completion.choices[0].message.content
        except Exception as e:
            print(f"Error connecting to OpenAI: {e}")
            return None

    try:
        response = supabase.client.table("jobs").select("job_description, title, company").eq("id", job_id).execute()
        if not response.data:
            return jsonify({"error": "Job not found"}), 404
        job = response.data[0]
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
    resume = read_pdf(config["resume_path"])

    # Check if resume is None
    if resume is None:
        print("Error: Resume not found or couldn't be read.")
        return jsonify({"error": "Resume not found or couldn't be read."}), 400

    # Check if OpenAI API key is empty
    if not config["OpenAI_API_KEY"]:
        print("Error: OpenAI API key is empty.")
        return jsonify({"error": "OpenAI API key is empty."}), 400

    openai.api_key = config["OpenAI_API_KEY"]
    consideration = ""
    user_prompt = ("You are a career coach with over 15 years of experience helping job seekers land their dream jobs in tech. You are helping a candidate to write a cover letter for the below role. Approach this task in three steps. Step 1. Identify main challenges someone in this position would face day to day. Step 2. Write an attention grabbing hook for your cover letter that highlights your experience and qualifications in a way that shows you empathize and can successfully take on challenges of the role. Consider incorporating specific examples of how you tackled these challenges in your past work, and explore creative ways to express your enthusiasm for the opportunity. Put emphasis on how the candidate can contribute to company as opposed to just listing accomplishments. Keep your hook within 100 words or less. Step 3. Finish writing the cover letter based on the resume and keep it within 250 words. Respond with final cover letter only. \n job description: " + job['job_description'] + "\n company: " + job['company'] + "\n title: " + job['title'] + "\n resume: " + resume)
    if consideration:
        user_prompt += "\nConsider incorporating that " + consideration

    response = get_chat_gpt(user_prompt)
    if response is None:
        return jsonify({"error": "Failed to get a response from OpenAI."}), 500

    user_prompt2 = ("You are young but experienced career coach helping job seekers land their dream jobs in tech. I need your help crafting a cover letter. Here is a job description: " + job['job_description'] + "\nhere is my resume: " + resume + "\nHere's the cover letter I got so far: " + response + "\nI need you to help me improve it. Let's approach this in following steps. \nStep 1. Please set the formality scale as follows: 1 is conversational English, my initial Cover letter draft is 10. Step 2. Identify three to five ways this cover letter can be improved, and elaborate on each way with at least one thoughtful sentence. Step 4. Suggest an improved cover letter based on these suggestions with the Formality Score set to 7. Avoid subjective qualifiers such as drastic, transformational, etc. Keep the final cover letter within 250 words. Please respond with the final cover letter only.")
    if user_prompt2:
        response = get_chat_gpt(user_prompt2)
        if response is None:
            return jsonify({"error": "Failed to get a response from OpenAI."}), 500

    try:
        print(f'Updating job {job_id} with generated cover letter')
        supabase.client.table("jobs").update({"cover_letter": response}).eq("id", job_id).execute()
        return jsonify({"cover_letter": response}), 200
    except Exception as e:
        print(f"Error updating Supabase: {e}")
        return jsonify({"error": str(e)}), 500

def read_jobs_from_db():
    if supabase is None:
        return []

    try:
        response = supabase.client.table("jobs").select("*").eq("hidden", 0).order("id", desc=True).execute()
        return response.data
    except Exception as e:
        print(f"Error reading jobs from Supabase: {e}")
        return []

def verify_supabase_connection():
    """Verify Supabase connection on app startup"""
    if supabase is None:
        print("⚠️  WARNING: Supabase is not configured!")
        print("   Please update config.json with your Supabase credentials")
        print("   See SUPABASE_SETUP.md for instructions")
        return False
    else:
        print("✅ Supabase connection verified")
        return True

if __name__ == "__main__":
    verify_supabase_connection()
    app.run(debug=True, port=5001)
