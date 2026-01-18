# WSGI entrypoint for production servers (gunicorn + eventlet)
from app import app, socketio

# Wrap the Flask WSGI app with the Socket.IO WSGI middleware
application = socketio.WSGIApp(socketio.server, app.wsgi_app)
