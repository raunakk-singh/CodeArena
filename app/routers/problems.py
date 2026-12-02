from fastapi import APIRouter,status,HTTPException,Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .. import models
from app.database import get_db
from app.schemas import ProblemCreate


router = APIRouter(
    prefix="/problems",
    tags=["Problems"]
)

  
@router.get("/")
def get_problems(db:Session=Depends(get_db)):
  
  problems=db.query(models.Problems).all()
  return {"data":problems}

@router.post("/",status_code=status.HTTP_201_CREATED)
def create_problem(problems:ProblemCreate,db:Session=Depends(get_db)):
  source = problems.source.strip().lower()
  original_id = problems.original_id.strip() if problems.original_id else None
  if not source:
    raise HTTPException(
      status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
      detail="Source cannot be blank.",
    )

  if original_id and db.query(models.Problems).filter(
    models.Problems.source == source,
    models.Problems.original_id == original_id,
  ).first():
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="A problem with this source and original ID already exists.",
    )

  new_problem = models.Problems(
        title=problems.title,
        description=problems.description,
        difficulty=problems.difficulty,
        constraints=problems.constraints,
        input_format=problems.input_format,
        output_format=problems.output_format,
        source=source,
        source_url=str(problems.source_url) if problems.source_url else None,
        original_id=original_id,
        tags=problems.tags,
        time_limit=problems.time_limit,
        memory_limit=problems.memory_limit,
        execution_mode=problems.execution_mode,
        starter_code=problems.starter_code,
    )
  db.add(new_problem)
  try:
    db.commit()
  except IntegrityError as error:
    db.rollback()
    if original_id and db.query(models.Problems).filter(
      models.Problems.source == source,
      models.Problems.original_id == original_id,
    ).first():
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A problem with this source and original ID already exists.",
      ) from error
    raise
  db.refresh(new_problem)

  return {"data": new_problem}

@router.get("/{id}")
def get_problem(id: int, db: Session = Depends(get_db)):
    problem = db.query(models.Problems).filter(
        models.Problems.id == id
    ).first()

    if not problem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Problem not found"
        )

    return {"data": problem}