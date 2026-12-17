
import os
import json
import time
import fitz

from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from groq import Groq
from groq import APIStatusError, APIConnectionError
from werkzeug.exceptions import RequestEntityTooLarge


# ==========================================
# 1. CONFIGURATION
# ==========================================

load_dotenv()

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

API_KEY = os.getenv("GROQ_API_KEY")

MODEL_NAME = os.getenv(
    "AI_MODEL",
    "openai/gpt-oss-20b"
)

client = Groq(api_key=API_KEY) if API_KEY else None


# ==========================================
# 2. RESPONSE SCHEMAS
# ==========================================

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {
            "type": "integer"
        },
        "feedback": {
            "type": "string"
        },
        "strengths": {
            "type": "array",
            "items": {"type": "string"}
        },
        "weaknesses": {
            "type": "array",
            "items": {"type": "string"}
        },
        "skills": {
            "type": "array",
            "items": {"type": "string"}
        },
        "suggestions": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": [
        "score",
        "feedback",
        "strengths",
        "weaknesses",
        "skills",
        "suggestions"
    ],
    "additionalProperties": False
}


CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "is_resume": {
            "type": "boolean"
        },
        "reason": {
            "type": "string"
        }
    },
    "required": [
        "is_resume",
        "reason"
    ],
    "additionalProperties": False
}


# ==========================================
# 3. COMMON GROQ API FUNCTION
# ==========================================

def generate_ai_response(prompt, schema, retries=2):

    if not client:
        raise RuntimeError(
            "Groq API key is not configured."
        )

    for attempt in range(retries + 1):

        try:

            print(
                f"Groq request: Attempt {attempt + 1}/{retries + 1}"
            )

            completion = client.chat.completions.create(

                model=MODEL_NAME,

                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],

                temperature=0.2,

                max_completion_tokens=3000,

                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "resumely_response",
                        "strict": True,
                        "schema": schema
                    }
                }
            )

            content = completion.choices[0].message.content

            if not content:
                raise RuntimeError(
                    "Groq returned an empty response."
                )

            return json.loads(content)

        except APIStatusError as error:

            status = error.status_code

            if status not in [429, 500, 502, 503, 504]:
                raise

            print(
                f"Groq API error {status}. "
                f"Retry {attempt + 1}/{retries + 1}"
            )

            if attempt == retries:
                raise

            time.sleep(2 ** (attempt + 1))

        except APIConnectionError:

            print("Groq connection error.")

            if attempt == retries:
                raise

            time.sleep(2 ** (attempt + 1))


# ==========================================
# 4. EXTRACT TEXT FROM PDF
# ==========================================

def extract_resume_text(pdf_bytes):

    try:

        document = fitz.open(
            stream=pdf_bytes,
            filetype="pdf"
        )

        try:

            if document.is_encrypted:

                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            if document.page_count > 20:

                raise ValueError(
                    "Resume must not exceed 20 pages."
                )

            extracted_text = []

            for page in document:

                extracted_text.append(
                    page.get_text()
                )

            resume_text = "\n".join(
                extracted_text
            ).strip()

        finally:

            document.close()

        if not resume_text:

            raise ValueError(
                "No readable text found. "
                "Please upload a text-based PDF."
            )

        print("\n========== EXTRACTED RESUME TEXT ==========")
        print(resume_text[:1000])
        print("===========================================\n")

        return resume_text[:30000]

    except ValueError:
        raise

    except Exception:

        raise ValueError(
            "Unable to read the uploaded PDF."
        )


# ==========================================
# 5. RESUME DOCUMENT CLASSIFICATION
# ==========================================

def is_resume_document(resume_text):

    print("STEP 1: Starting document classification")

    prompt = f"""
You are a professional document classification system.

Determine whether the provided document is a resume
or CV intended for employment or professional applications.

A resume may contain:

- Personal and contact information
- Career objective or professional summary
- Education
- Technical or professional skills
- Work experience or internships
- Projects
- Certifications
- Achievements

Important:

1. A person's name alone does not make a document a resume.
2. Academic assignments, marksheets, invoices,
   bank statements and research papers are NOT resumes.
3. Student and fresher resumes are valid.
4. Classify based on the overall document content.

Return the classification in the required JSON schema.

Document content:

{resume_text[:12000]}
"""

    result = generate_ai_response(
        prompt,
        CLASSIFICATION_SCHEMA
    )

    if not isinstance(result.get("is_resume"), bool):

        raise ValueError(
            "Invalid document classification response."
        )

    print("STEP 2: Classification completed")

    print(
        "Document type:",
        "Resume" if result["is_resume"] else "Non-resume"
    )

    return result


# ==========================================
# 6. GEMINI REPLACED WITH GROQ RESUME ANALYSIS
# ==========================================

def analyze_resume(resume_text):

    print("STEP 3: Starting resume analysis")

    prompt = f"""
You are an experienced professional resume analyst
and Applicant Tracking System (ATS) evaluator.

Analyze the following resume carefully.

Evaluate:

1. Resume structure and formatting.
2. Professional summary.
3. Technical and professional skills.
4. Education and qualifications.
5. Projects and work experience.
6. Achievements and measurable results.
7. ATS keyword optimization.
8. Grammar, clarity and readability.

Provide an overall ATS-style score between 0 and 100.

Scoring instructions:

- Be realistic, objective and constructive.
- Consider the candidate's experience level.
- Do not automatically give a high score.
- Do not invent qualifications, experience or skills.
- Only identify skills supported by the resume.
- Do not penalize freshers simply for lacking experience.
- Verify dates carefully before identifying date issues.
- Provide concise, useful recommendations.

Return the response using the required JSON schema.

Resume Content:

{resume_text}
"""

    print("STEP 4: Sending resume to Groq")

    result = generate_ai_response(
        prompt,
        RESPONSE_SCHEMA
    )

    score = result.get("score")

    if (
        not isinstance(score, int)
        or isinstance(score, bool)
        or not 0 <= score <= 100
    ):

        raise ValueError(
            "Invalid analysis score received."
        )

    for field in [
        "strengths",
        "weaknesses",
        "skills",
        "suggestions"
    ]:

        if not isinstance(result.get(field), list):

            raise ValueError(
                "Invalid analysis response format."
            )

    if not isinstance(result.get("feedback"), str):

        raise ValueError(
            "Invalid feedback received."
        )

    print("STEP 5: Resume analysis completed successfully")

    return result


# ==========================================
# 7. HOME ROUTE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# 8. RESUME ANALYSIS API
# ==========================================

@app.route("/api/analyze", methods=["POST"])
def analyze():

    try:

        if "resume" not in request.files:

            return jsonify({
                "error": "Please upload a resume."
            }), 400

        file = request.files["resume"]

        if not file.filename:

            return jsonify({
                "error": "No file selected."
            }), 400

        if not file.filename.lower().endswith(".pdf"):

            return jsonify({
                "error": "Only PDF files are allowed."
            }), 400

        pdf_bytes = file.read()

        if not pdf_bytes:

            return jsonify({
                "error": "The uploaded file is empty."
            }), 400

        if not pdf_bytes.startswith(b"%PDF-"):

            return jsonify({
                "error": "Invalid PDF file."
            }), 400

        print("\n========== NEW ANALYSIS REQUEST ==========")

        print("Extracting PDF text...")

        resume_text = extract_resume_text(pdf_bytes)

        # Classify document

        classification = is_resume_document(
            resume_text
        )

        if not classification["is_resume"]:

            print(
                "Document rejected:",
                classification.get("reason")
            )

            return jsonify({

                "error": (
                    "Invalid document. "
                    "Please upload a valid resume or CV."
                ),

                "document_type": "non_resume",

                "reason": classification.get(
                    "reason",
                    "The uploaded document does not appear to be a resume."
                )

            }), 400

        # Analyze valid resume

        result = analyze_resume(resume_text)

        print("========== ANALYSIS SUCCESSFUL ==========\n")

        return jsonify(result), 200

    except RequestEntityTooLarge:

        return jsonify({
            "error": "File size must be below 5 MB."
        }), 413

    except APIStatusError as error:

        app.logger.exception("Groq API error")

        status = error.status_code

        if status == 429:

            return jsonify({
                "error": "AI request limit reached. Please try again shortly."
            }), 429

        if status in [500, 502, 503, 504]:

            return jsonify({
                "error": "AI service is temporarily unavailable. Please try again shortly."
            }), 503

        return jsonify({
            "error": "AI service request failed. Please check your API configuration."
        }), 502

    except APIConnectionError:

        app.logger.exception("Groq connection error")

        return jsonify({
            "error": "Unable to connect to AI service. Please try again."
        }), 503

    except ValueError as error:

        return jsonify({
            "error": str(error)
        }), 400

    except Exception:

        app.logger.exception("Resume analysis failed")

        return jsonify({
            "error": "Resume analysis failed. Please try again."
        }), 500


# ==========================================
# 9. FILE SIZE ERROR HANDLER
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "error": "File size must be below 5 MB."
    }), 413


# ==========================================
# 10. RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        debug=True,
        port=5000
    )
