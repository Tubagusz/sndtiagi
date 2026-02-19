
import os

key = "AIzaSyD3JVWrKxJi4HtqwjtWimCWHruhEbm5Yws"
with open('.env', 'w', encoding='utf-8') as f:
    f.write(f"GEMINI_API_KEY={key}\n")
    f.write(f"GEMINI_MODEL=gemini-2.0-flash\n")
print(".env created successfully")
