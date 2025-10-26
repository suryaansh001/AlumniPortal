from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import time
import logging

logger = logging.getLogger(__name__)

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Log request
        logger.info(f"Request: {request.method} {request.url.path}")
        
        response = await call_next(request)
        
        # Log response time
        process_time = time.time() - start_time
        logger.info(f"Response: {response.status_code} - Time: {process_time:.2f}s")
        
        response.headers["X-Process-Time"] = str(process_time)
        return response

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware"""
    
    def __init__(self, app, calls: int = 100, period: int = 60):
        super().__init__(app)
        self.calls = calls
        self.period = period
        self.cache = {}
    
    async def dispatch(self, request: Request, call_next):
        # Get client IP
        client_ip = request.client.host
        current_time = time.time()
        
        # Clean old entries
        self.cache = {
            ip: timestamps 
            for ip, timestamps in self.cache.items() 
            if timestamps[-1] > current_time - self.period
        }
        
        # Check rate limit
        if client_ip in self.cache:
            timestamps = self.cache[client_ip]
            timestamps = [t for t in timestamps if t > current_time - self.period]
            
            if len(timestamps) >= self.calls:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests"}
                )
            
            timestamps.append(current_time)
            self.cache[client_ip] = timestamps
        else:
            self.cache[client_ip] = [current_time]
        
        response = await call_next(request)
        return response