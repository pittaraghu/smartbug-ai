from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from database import Base


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    target_url = Column(String, nullable=False)
    github_repo = Column(String, nullable=True)
    local_file_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Bug(Base):
    __tablename__ = "bugs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    status = Column(String, default="Open", nullable=False)
    error_log = Column(Text, nullable=False)
    stack_trace = Column(Text, nullable=True)
    screenshot_path = Column(String, nullable=True)
    ai_explanation = Column(Text, nullable=True)
    ai_root_cause = Column(Text, nullable=True)
    ai_code_fix = Column(Text, nullable=True)
    pr_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)