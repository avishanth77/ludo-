Set-Location $PSScriptRoot
$env:DATABASE_URL = "sqlite+aiosqlite:///D:/vibe code work/LODU/ludo_local.db"
$env:JWT_PLAYER_SECRET_KEY = "local-dev-player-secret-key-change-me-32chars!"
$env:JWT_ADMIN_SECRET_KEY = "local-dev-admin-secret-key-change-me-32chars!!"
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 0.0.0.0 --port 8000
