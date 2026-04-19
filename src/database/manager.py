import os
import logging
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.database.models import Base, Alert, FlowSummary, Log

class DatabaseManager:
    def __init__(self, db_path: str = "data/netsentryx.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.logger = logging.getLogger("DatabaseManager")

    @contextmanager
    def session_scope(self):
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            self.logger.error(f"Database error: {e}")
            raise
        finally:
            session.close()

    def add_alert(self, data: dict):
        with self.session_scope() as session:
            alert = Alert(**data)
            session.add(alert)
            return alert.to_dict()

    def add_flow_summary(self, data: dict):
        with self.session_scope() as session:
            flow = FlowSummary(**data)
            session.add(flow)
            return flow.to_dict()

    def add_log(self, data: dict):
        with self.session_scope() as session:
            log = Log(**data)
            session.add(log)
            return log.to_dict()

    def get_recent_alerts(self, limit=50):
        with self.session_scope() as session:
            alerts = session.query(Alert).order_by(Alert.timestamp.desc()).limit(limit).all()
            return [a.to_dict() for a in alerts]

    def get_recent_logs(self, limit=100):
        with self.session_scope() as session:
            logs = session.query(Log).order_by(Log.timestamp.desc()).limit(limit).all()
            return [l.to_dict() for l in logs]

    def get_recent_flows(self, limit=50):
        with self.session_scope() as session:
            flows = session.query(FlowSummary).order_by(FlowSummary.timestamp.desc()).limit(limit).all()
            return [f.to_dict() for f in flows]
