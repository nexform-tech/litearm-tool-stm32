"""末端 TCP 速度测量与压力测试核心（吸收 litearm-ee-velocity）。"""
from .analysis import PeakResult, analyze, tcp_speed_jacobian, summarize, write_csv

__all__ = ["PeakResult", "analyze", "tcp_speed_jacobian", "summarize", "write_csv"]
