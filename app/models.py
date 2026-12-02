from .database import Base
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.sql.sqltypes import TIMESTAMP
from sqlalchemy.sql import func, text


class Problems(Base):
  __tablename__="problems"
  __table_args__ = (
    UniqueConstraint("source", "original_id", name="uq_problems_source_original_id"),
  )
  id=Column(Integer,primary_key=True,nullable=False)
  title=Column(String(200),nullable=False)
  description=Column(String,nullable=False)
  difficulty=Column(String,nullable=False)
  constraints=Column(Text,nullable=False)
  input_format = Column(Text, nullable=False)
  output_format = Column(Text, nullable=False)
  source = Column(String(100), nullable=False, default="custom", server_default=text("'custom'"))
  source_url = Column(Text, nullable=True)
  original_id = Column(String(255), nullable=True)
  tags = Column(JSON, nullable=False, default=list, server_default=text("'[]'"))
  time_limit = Column(Float, nullable=False, default=2.0, server_default=text("2.0"))
  memory_limit = Column(Integer, nullable=False, default=128000, server_default=text("128000"))
  execution_mode = Column(String(20), nullable=False, default="stdin", server_default=text("'stdin'"))
  starter_code = Column(JSON, nullable=True)
  created_at=Column(DateTime(timezone=True),server_default=func.now(),nullable=False)
  
class Users(Base):
  __tablename__="users"
  id=Column(Integer,primary_key=True,nullable=False)
  first_name=Column(String,nullable=False)
  second_name=Column(String,nullable=False)
  email=Column(String,nullable=False,unique=True)
  password=Column(String,nullable=False)
  created_at = Column(TIMESTAMP(timezone=True),nullable=False,server_default=func.now())
  
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, Float
from sqlalchemy.sql import func
from .database import Base


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)

    # Foreign Keys
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)

    # Submission Details
    source_code = Column(Text, nullable=False)
    language = Column(String, nullable=False)

    # Execution Results
    status = Column(String, default="Pending")
    execution_time = Column(Float, nullable=True)
    memory_used = Column(Float, nullable=True)

    stdout = Column(Text, nullable=True)
    stderr = Column(Text, nullable=True)
    compile_output = Column(Text, nullable=True)

    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now())
  
class TestCases(Base):
  __tablename__="test_cases"
  id=Column(Integer,primary_key=True,nullable=False)
  problem_id=Column(Integer,ForeignKey("problems.id"), nullable=False)
  input_data=Column(Text,nullable=False)
  expected_out=Column(Text,nullable=False)
  is_hidden = Column(Boolean, default=False, nullable=False)
