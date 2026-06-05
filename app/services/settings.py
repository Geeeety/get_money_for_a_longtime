from app.models import Settings, UserProfile


def get_setting(db, key, default=""):
    s = db.query(Settings).filter(Settings.key == key).first()
    return s.value if s else default


def set_setting(db, key, value):
    s = db.query(Settings).filter(Settings.key == key).first()
    if s:
        s.value = value
    else:
        db.add(Settings(key=key, value=value))
    db.commit()


def get_or_create_profile(db):
    profile = db.query(UserProfile).first()
    if not profile:
        profile = UserProfile()
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile

