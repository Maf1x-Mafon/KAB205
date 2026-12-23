"""Shared student identity images; the protected endpoint reads the current DB avatar."""
def face(account):
    value=int(account or 0)
    return (f'<span class="student-face" aria-hidden="true">'
            f'<img class="face-light" src="/account-ui/avatar/{value}?theme=light" alt="" loading="lazy" decoding="async">'
            f'<img class="face-dark" src="/account-ui/avatar/{value}?theme=dark" alt="" loading="lazy" decoding="async"></span>')

def status(account):
 return '<span class="student-state '+('auth-ok' if account else 'auth-missing')+'">'+('Аутентифицирован' if account else 'Не аутентифицирован')+'</span>'
