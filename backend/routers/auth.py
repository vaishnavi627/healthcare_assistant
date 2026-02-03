
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database.deps import get_db
from services.logic import healthcare_rag

router = APIRouter()

@router.post("/ask")
def ask(question: str, db: Session = Depends(get_db)):
    """
    Main API endpoint that calls RAG logic
    """
    answer = healthcare_rag(db, question)
    return {
        "question": question,
        "answer": answer
    }

