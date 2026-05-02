from io import BytesIO

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from fastapi import UploadFile, File, Form
import pdfplumber
from docx import Document

# Load env variables
# load_dotenv()
API_KEY = os.getenv("OPENROUTER_API_KEY")

app = FastAPI()

# Enable CORS (important for React)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request body structure
class MatchRequest(BaseModel):
    resume: str
    jobDescription: str

# AI call function
def get_ai_response(resume, jd):
    prompt = f"""
You are an expert recruiter.

Compare the resume and job description.

Return ONLY JSON in this format:
{{
  "score": number out of 100,
  "matching": [],
  "missing": [],
}}

Job Description:
{jd}

Resume:
{resume}
"""

    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": "openai/gpt-oss-120b:free",
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
    )

    data = response.json()

    try:
        content = data["choices"][0]["message"]["content"]
        return content
    except:
        return {"error": data}
    
# API endpoint
@app.post("/api/match")
def match_resume(data: MatchRequest):
    result = get_ai_response(data.resume, data.jobDescription)
    return {"result": result}


@app.post("/api/match-file")
async def match_file(
    file: UploadFile = File(...),
    jobDescription: str = Form(...)
):
    text = ""

    filename = file.filename.lower()

    try:
        file_bytes = await file.read()

        if filename.endswith(".pdf"):
            with pdfplumber.open(BytesIO(file_bytes)) as pdf:
                text = "\n".join([p.extract_text() or "" for p in pdf.pages])

        elif filename.endswith(".docx"):
            doc = Document(BytesIO(file_bytes))
            text = "\n".join([p.text for p in doc.paragraphs])

        elif filename.endswith(".txt"):
            text = file_bytes.decode("utf-8")

        elif filename.endswith(".doc"):
            raise HTTPException(
                status_code=400,
                detail="Old .doc format not supported. Please upload .docx or PDF."
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type"
            )

    except Exception as e:
        print("Error parsing file:", e)
        raise HTTPException(status_code=500, detail="File processing failed")

    result = get_ai_response(text, jobDescription)

    return {"result": result}