from fastapi import FastAPI, Depends, Request, Form, Header, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database import Base, engine, get_db
import crud, models, auth

from typing import Optional

Base.metadata.create_all(bind=engine)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Simple in-memory cart sessions
cart_sessions = {}

def get_current_user(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")
    token = authorization.split(" ")[1]
    payload = auth.decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(models.User).filter(models.User.id == payload.get("user_id")).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

# Routes
@app.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    products = crud.list_products(db)
    return templates.TemplateResponse("index.html", {"request": request, "products": products})

@app.get("/register")
def register_form(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

@app.post("/register")
def register(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    crud.create_user(db, email, password)
    return RedirectResponse(url="/login", status_code=303)

@app.get("/login")
def login_form(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
def login(email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = crud.authenticate_user(db, email, password)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    token = auth.create_access_token({"user_id": user.id})
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(key="access_token", value=f"Bearer {token}", httponly=True)
    return response

@app.post("/add-to-cart/{product_id}")
def add_to_cart(product_id: int, user: models.User = Depends(get_current_user)):
    cart = cart_sessions.get(user.id, {})
    cart[product_id] = cart.get(product_id, 0) + 1
    cart_sessions[user.id] = cart
    return RedirectResponse(url="/cart", status_code=303)

@app.get("/cart")
def view_cart(request: Request, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = cart_sessions.get(user.id, {})
    items = []
    total = 0
    for pid, qty in cart.items():
        product = db.query(models.Product).filter(models.Product.id == pid).first()
        if product:
            subtotal = product.price * qty
            total += subtotal
            items.append({"product": product, "quantity": qty, "subtotal": subtotal})
    return templates.TemplateResponse("cart.html", {"request": request, "items": items, "total": total, "user_id": user.id})

@app.post("/checkout")
def checkout(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = cart_sessions.get(user.id, {})
    if not cart:
        return RedirectResponse(url="/cart", status_code=303)
    total_price = sum(db.query(models.Product).filter(models.Product.id==pid).first().price * qty for pid, qty in cart.items())
    order = models.Order(user_id=user.id, total_price=total_price)
    db.add(order)
    db.commit()
    db.refresh(order)
    # Add order items
    for pid, qty in cart.items():
        item = models.OrderItem(order_id=order.id, product_id=pid, quantity=qty)
        db.add(item)
    db.commit()
    cart_sessions[user.id] = {}
    return RedirectResponse(url="/", status_code=303)
