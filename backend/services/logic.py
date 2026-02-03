import os, re, faiss, numpy as np
from groq import Groq
from sqlalchemy.orm import Session
from sqlalchemy import text
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer, CrossEncoder
import os
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


embed_model = SentenceTransformer("all-MiniLM-L6-v2")
rerank_model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


def clean_sql(sql: str) -> str:
    sql = sql.replace("```sql", "").replace("```", "")
    return sql.strip()


def load_pdf(path):
    reader = PdfReader(path)
    return "".join(page.extract_text() or "" for page in reader.pages)

def chunk_text(text, source, size=300):
    return [{"text": text[i:i+size], "source": source}
            for i in range(0, len(text), size)]

def load_docs(folder="docs"):
    chunks = []
    for f in os.listdir(folder):
        text = load_pdf(os.path.join(folder, f))
        chunks.extend(chunk_text(text, f))
    return chunks

def embed_texts(texts):
    return np.array(embed_model.encode(texts))

def build_faiss(chunks):
    embeddings = embed_texts([c["text"] for c in chunks])
    index = faiss.IndexFlatL2(embeddings.shape[1])
    index.add(embeddings)
    return index

def search_vectors(chunks, index, query, k=5):
    q_emb = embed_texts([query])
    _, ids = index.search(q_emb, k)
    return [chunks[i] for i in ids[0]]

def rerank(query, chunks):
    pairs = [[query, c["text"]] for c in chunks]
    scores = rerank_model.predict(pairs)
    ranked = sorted(zip(chunks, scores), key=lambda x: x[1], reverse=True)
    return [c for c, _ in ranked]


def route_question(q):
    q = q.lower()
    if any(w in q for w in ["insurance", "coverage", "eligible", "qualify"]):
        return "HYBRID"
    if any(w in q for w in ["policy", "guideline", "rule"]):
        return "VECTOR"
    return "SQL"

def structured_rag(db: Session, question: str):
    prompt = f"""
You are a healthcare database expert.

Tables:
patients(id, name, age)
visits(id, patient_id, visit_date)
prescriptions(id, visit_id, medication, dosage)
insurance(id, patient_id, plan_name, valid_till)

Rules:
- If question mentions "last visit", select most recent visit
- Return ONLY raw SQL
- NO markdown
- NO explanation

Question:
{question}
"""

    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )

    sql = clean_sql(resp.choices[0].message.content)

    if not sql:
        return "No relevant data found."

    try:
        result = db.execute(text(sql)).fetchall()
    except Exception as e:
        return f"Database error: {str(e)}"

    explain_prompt = f"""
Question: {question}
Result: {result}
Explain in simple words.
"""

    out = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": explain_prompt}]
    )
    return out.choices[0].message.content.strip()

def vector_rag(question):
    chunks = load_docs()
    index = build_faiss(chunks)
    retrieved = search_vectors(chunks, index, question)
    ranked = rerank(question, retrieved)

    context = "\n".join(c["text"] for c in ranked[:2])

    prompt = f"""
Answer ONLY from the context.

Context:
{context}

Question:
{question}
"""

    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    return resp.choices[0].message.content.strip()

def hybrid_rag(db: Session, question: str):
    patient = db.execute(text(
        "SELECT plan_name, valid_till FROM insurance LIMIT 1"
    )).fetchall()

    chunks = load_docs()
    index = build_faiss(chunks)
    retrieved = search_vectors(chunks, index, question)
    ranked = rerank(question, retrieved)

    policy = "\n".join(c["text"] for c in ranked[:2])

    prompt = f"""
You are a healthcare insurance assistant.

Patient Insurance Data:
{patient}

Insurance Policy Rules:
{policy}

Question:
{question}
 
Tell me in one word wheather they are eligible or not

"""
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    return resp.choices[0].message.content.strip()


def healthcare_rag(db: Session, question: str):
    route = route_question(question)

    if route == "SQL":
        return structured_rag(db, question)
    if route == "VECTOR":
        return vector_rag(question)
    return hybrid_rag(db, question)