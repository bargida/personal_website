import bcrypt

plain = b"password"
hashed = bcrypt.hashpw(plain, bcrypt.gensalt()).decode('utf-8')

print("Hashed:", hashed)
print("Verify:", bcrypt.checkpw(plain, hashed.encode('utf-8')))
