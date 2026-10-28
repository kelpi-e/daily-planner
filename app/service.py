from datetime import datetime,date
from .models import User

def today():
    from datetime import UTC
    return datetime.now(UTC).date()

def register(email,password):
    u=User(email=email.lower())
    u.set_password(password)
    u.save()
    return u
