from typing import Generator
from sqlalchemy.orm import Session
from backend.models.database import engine


def get_db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
