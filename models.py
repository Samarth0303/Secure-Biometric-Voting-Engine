from sqlalchemy import Column, Integer, String, Boolean, JSON
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    voter_id = Column(String, unique=True, index=True)
    password_hash = Column(String)
    face_encoding = Column(JSON)  
    has_voted = Column(Boolean, default=False)
    # NEW: Store which party they voted for
    voted_party = Column(String, nullable=True)