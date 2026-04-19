from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from sqlalchemy.orm import declarative_base
from src.core.time_utils import get_now

Base = declarative_base()

class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=get_now, index=True)
    rule_id = Column(String)
    rule_name = Column(String)
    source_ip = Column(String, index=True)
    severity = Column(String)
    description = Column(String)
    metrics = Column(JSON)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "source_ip": self.source_ip,
            "severity": self.severity,
            "description": self.description,
            "metrics": self.metrics
        }

class FlowSummary(Base):
    __tablename__ = "flow_summaries"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=get_now, index=True)
    source_ip = Column(String, index=True)
    dest_ip = Column(String)
    protocol = Column(String)
    packet_count = Column(Integer)
    byte_count = Column(Integer)
    avg_packet_size = Column(Float)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "source_ip": self.source_ip,
            "dest_ip": self.dest_ip,
            "protocol": self.protocol,
            "packet_count": self.packet_count,
            "byte_count": self.byte_count,
            "avg_packet_size": self.avg_packet_size
        }

class Log(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=get_now, index=True)
    level = Column(String)
    module = Column(String)
    message = Column(String)
    raw_data = Column(JSON, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "level": self.level,
            "module": self.module,
            "message": self.message,
            "raw_data": self.raw_data
        }
