from contextvars import ContextVar

usage_callback = ContextVar("research_usage_callback", default=None)
