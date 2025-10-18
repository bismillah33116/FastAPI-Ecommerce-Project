from sqlalchemy.orm import Session
from models import User, Product
from auth import hash_password, verify_password

def create_user(db: Session, email: str, password: str, is_admin=False):
    user = User(email=email, password=hash_password(password), is_admin=is_admin)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def authenticate_user(db: Session, email: str, password: str):
    user = db.query(User).filter(User.email == email).first()
    if user and verify_password(password, user.password):
        return user
    return None

def create_product(db: Session, name, description, price, stock):
    product = Product(name=name, description=description, price=price, stock=stock)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

def list_products(db: Session):
    return db.query(Product).all()
