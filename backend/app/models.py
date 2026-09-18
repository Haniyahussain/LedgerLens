import uuid
from datetime import datetime
from sqlalchemy import (
  Column, String, Text, Integer, DateTime, ForeignKey, JSON
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
  __tablename__ = "users"

  id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
  email = Column(String(255), unique=True, nullable=False)
  username = Column(String(50), nullable=False)
  password_hash = Column(String(255), nullable=False)
  created_at = Column(DateTime, default=datetime.utcnow)

  sessions = relationship("Session", back_populates="user")
  ltm = relationship("LongTermMemory", back_populates="user" , uselist=False)

class Session(Base):
  __tablename__ = "sessions"

  id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
  user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
  title = Column(String(255), default="New Session")
  created_at = Column(DateTime, default=datetime.utcnow)
  updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

  user = relationship("User", back_populates="sessions")
  messages = relationship("Message", back_populates="session", cascade="all, delete")

class Message(Base):
  __tablename__ = "messages"

  id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
  session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
  role = Column(String(50), nullable=False)
  content = Column(Text, nullable=False)

  # only shown to user
  pdf_link = Column(String(500), nullable=True)
  source = Column(JSON, nullable=True)

  # debug only - not sent to frontend
  retrieved_chunks = Column(JSON, nullable=True)
  reranked_chunks = Column(JSON, nullable=True)
  query_type = Column(String(50), nullable=True)
  years_needed = Column(JSON, nullable=True)
  hyde_query  = Column(Text, nullable=True)

  created_at = Column(DateTime, default=datetime.utcnow)

  session = relationship("Session", back_populates="messages")

class LongTermMemory(Base):
  __tablename__ = "long_term_memory"

  id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
  user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
  memory_text = Column(Text, nullable=True)
  updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

  user = relationship("User", back_populates="ltm")



