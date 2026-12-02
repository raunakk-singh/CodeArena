from pydantic import AnyHttpUrl, BaseModel, EmailStr, Field
from typing import Literal,Optional
from datetime import datetime


CodeLanguage = Literal[
    "javascript",
    "typescript",
    "python",
    "java",
    "cpp",
    "c",
    "go",
    "rust",
]


class ProblemCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    constraints: str
    input_format: str
    output_format: str
    source: str = Field(default="custom", min_length=1, max_length=100)
    source_url: Optional[AnyHttpUrl] = None
    original_id: Optional[str] = Field(default=None, max_length=255)
    tags: list[str] = Field(default_factory=list)
    time_limit: float = Field(default=2.0, gt=0, le=30)
    memory_limit: int = Field(default=128000, gt=0, le=1048576)
    execution_mode: Literal["stdin", "function"] = "stdin"
    starter_code: Optional[dict[CodeLanguage, str]] = None


class UserCreate(BaseModel):
    first_name: str = Field(min_length=2, max_length=50)
    second_name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserOut(BaseModel):
    first_name: str = Field(min_length=2, max_length=50)
    second_name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    class Config:
        from_attributes = True
        
class SubmissionCreate(BaseModel):
    problem_id: int
    source_code: str = Field(min_length=1, max_length=50000)
    language: CodeLanguage
    
class SubmissionOut(BaseModel):
    id: int
    user_id: int
    problem_id: int
    source_code: str
    language: str
    status: str
    execution_time: Optional[float] = None
    memory_used: Optional[float] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    compile_output: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class SubmissionResult(BaseModel):
    submission_id: int
    status: str
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    compile_output: Optional[str] = None
    execution_time: Optional[float] = None
    memory_used: Optional[float] = None
    test_cases_passed: int
    test_cases_total: int


class CodeRunCreate(BaseModel):
    problem_id: int
    source_code: str = Field(min_length=1, max_length=50000)
    language: CodeLanguage
    stdin: str = Field(default="", max_length=10000)
    expected_output: Optional[str] = Field(default=None, max_length=10000)


class CodeRunResult(BaseModel):
    status: str
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    compile_output: Optional[str] = None
    execution_time: Optional[float] = None
    memory_used: Optional[float] = None
    passed: Optional[bool] = None


class TestCaseCreate(BaseModel):
    problem_id: int
    input_data: str
    expected_out: str
    is_hidden: bool = False


class TestCaseOut(BaseModel):
    id: int
    problem_id: int
    input_data: str
    expected_out: str
    is_hidden: bool

    class Config:
        from_attributes = True
class Token(BaseModel):
    access_token:str
    token_type:str
class TokenData(BaseModel):
    id: Optional[int]=None
 