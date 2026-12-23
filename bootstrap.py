"""Create one local instance. Never reset an existing owner."""
import os
from getpass import getpass
from pathlib import Path
import secrets
import shutil

def main():
    os.umask(0o077)
    import admin_login, owner_accounts, portal, management, academic
    if portal.DB_PATH.exists():
        raise SystemExit("База уже существует. Инициализация отменена.")
    secret = getpass("Пароль portalowner (от 14 символов): ")
    error = portal.new_password_error(secret, getpass("Повторите пароль: "))
    if error or len(secret)<14:
        raise SystemExit(error or 'Пароль слишком короткий')
    admin_login.setup()
    management.setup()
    academic.setup()
    salt=secrets.token_bytes(16)
    with portal.database() as db:
        db.execute("UPDATE administrators SET salt=?,verifier=? WHERE login=? AND verifier IS NULL",
                   (salt,portal.password_hash(secret,salt),owner_accounts.OWNER))
    folder=portal.ROOT/'private/courses'
    folder.mkdir(exist_ok=True)
    target=folder/(academic.LINUX+'.html')
    if not target.exists():
        shutil.copyfile(portal.ROOT/'examples/linux.html',target)
    print("Готово. Запустите python admin_login.py")

if __name__=='__main__':
    main()
