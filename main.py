from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date

from database import SessionLocal, engine, Base
import models
import schemas
import crud
from auth import create_access_token, decode_access_token
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import io
from fastapi.responses import StreamingResponse , FileResponse, RedirectResponse
from pathlib import Path

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Personal Finance Tracker")
BASE_DIR = Path(__file__).resolve().parent



def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    username = payload.get("sub")
    user = crud.get_user_by_username(db, username)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


@app.get("/")
def root():
    return RedirectResponse(url="/login.html")


@app.get("/health")
def health():
    return {"message": "Finance Tracker API is running"}


@app.get("/login.html", include_in_schema=False)
def login_page():
    return FileResponse(BASE_DIR / "login.html")


@app.get("/dashboard.html", include_in_schema=False)
def dashboard_page():
    return FileResponse(BASE_DIR / "dashboard.html")


@app.post("/signup", response_model=schemas.UserOut)
def signup(user: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = crud.get_user_by_username(db, user.username)
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")
    return crud.create_user(db, user)


@app.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = crud.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/transactions", response_model=schemas.TransactionOut)
def create_transaction(transaction: schemas.TransactionCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if crud.get_category(db, transaction.category_id, current_user.id) is None:
        raise HTTPException(status_code=400, detail="Invalid category")
    return crud.create_transaction(db, transaction, user_id=current_user.id)

@app.get("/transactions", response_model=list[schemas.TransactionOut])
def list_transactions(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return crud.get_transactions(db, user_id=current_user.id)

@app.put("/transactions/{transaction_id}", response_model=schemas.TransactionOut)
def update_transaction(transaction_id: int, transaction: schemas.TransactionCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if crud.get_category(db, transaction.category_id, current_user.id) is None:
        raise HTTPException(status_code=400, detail="Invalid category")
    updated = crud.update_transaction(db, transaction_id, transaction, user_id=current_user.id)
    if not updated:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return updated

@app.delete("/transactions/{transaction_id}")
def delete_transaction(transaction_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    success = crud.delete_transaction(db, transaction_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"message": "Transaction deleted"}

@app.get("/summary")
def get_summary(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return crud.get_summary(db, user_id=current_user.id)

@app.post("/categories", response_model=schemas.CategoryOut)
def create_category(category: schemas.CategoryCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if crud.get_category_by_name(db, category.name, current_user.id):
        raise HTTPException(status_code=409, detail="Category already exists")
    return crud.create_category(db, category, user_id=current_user.id)

@app.get("/categories", response_model=list[schemas.CategoryOut])
def list_categories(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return crud.get_categories(db, user_id=current_user.id)

@app.delete("/categories/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    category = crud.get_category(db, category_id, current_user.id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    if crud.category_has_transactions(db, category_id):
        raise HTTPException(status_code=409, detail="Category has transactions and cannot be deleted")
    crud.delete_category(db, category_id, user_id=current_user.id)
    return {"message": "Category deleted"}



@app.get("/analytics/spending-chart")
def spending_chart(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    transactions = crud.get_transactions(db, user_id=current_user.id)

    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found")

    data = [{
        "category": t.category.name,
        "type": t.category.type,
        "amount": float(t.amount)
    } for t in transactions]
    df = pd.DataFrame(data)

    expenses = df[df["type"] == "expense"]
    category_totals = expenses.groupby("category")["amount"].sum()

    if category_totals.empty:
        raise HTTPException(status_code=404, detail="No expense data to chart")

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(category_totals.index, category_totals.values, color="#4C9AFF")
    ax.set_title("Spending by Category")
    ax.set_ylabel("Amount")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)

    return StreamingResponse(buf, media_type="image/png")

@app.get("/analytics/insights")
def spending_insights(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    transactions = crud.get_transactions(db, user_id=current_user.id)
    expenses = [t for t in transactions if t.category.type == "expense"]

    if not expenses:
        raise HTTPException(status_code=404, detail="No expense data found")

    amounts = np.array([float(t.amount) for t in expenses])
    mean = float(np.mean(amounts))
    std = float(np.std(amounts))

    unusual = []
    if std > 0:
        z_scores = (amounts - mean) / std
        for index in np.where(z_scores > 2)[0]:
            t = expenses[int(index)]
            unusual.append({
                "id": t.id,
                "note": t.note,
                "category": t.category.name,
                "amount": float(t.amount),
                "z_score": round(float(z_scores[index]), 2),
            })

    largest = expenses[int(np.argmax(amounts))]

    return {
        "expense_count": int(amounts.size),
        "average": round(mean, 2),
        "median": round(float(np.median(amounts)), 2),
        "std_deviation": round(std, 2),
        "largest_expense": {
            "id": largest.id,
            "note": largest.note,
            "category": largest.category.name,
            "amount": float(largest.amount),
        },
        "unusual_expenses": unusual,
    }