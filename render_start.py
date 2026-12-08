import asyncio
import os
import sys
from pathlib import Path

# Render must provide a strong password; never expose the source default.
if not os.environ.get("ADMIN_PASSWORD"):
    raise SystemExit("Missing ADMIN_PASSWORD environment variable. Set it in Render > Environment.")

# Keep bot state across deploys/restarts when a Render disk is mounted at /var/data.
data_dir = Path(os.environ.get("DATA_DIR", "./data")).resolve()
data_dir.mkdir(parents=True, exist_ok=True)
project_dir = Path(__file__).resolve().parent

file_defaults = {
    "accounts.json": "[]",
    "token_cache.json": "{}",
    "devices.json": "{}",
    "glory.json": '{"glory":0}',
    "clan_history.json": "{}",
    "users.json": "{}",
    "coupons.json": "{}",
    "notices.json": "[]",
}
for filename, default in file_defaults.items():
    target = data_dir / filename
    if not target.exists():
        target.write_text(default, encoding="utf-8")
    link = project_dir / filename
    if link.exists() or link.is_symlink():
        if link.is_symlink():
            link.unlink()
        elif link.is_file():
            # Preserve any state already created in the project directory.
            if target.stat().st_size == 0 and link.stat().st_size:
                target.write_bytes(link.read_bytes())
            link.unlink()
    if not link.exists():
        link.symlink_to(target)

for dirname in ("teams",):
    target = data_dir / dirname
    target.mkdir(exist_ok=True)
    link = project_dir / dirname
    if link.exists() and not link.is_symlink():
        # Move existing local files into persistent storage once.
        for item in link.iterdir():
            dest = target / item.name
            if not dest.exists():
                if item.is_dir():
                    import shutil
                    shutil.copytree(item, dest)
                else:
                    import shutil
                    shutil.copy2(item, dest)
        import shutil
        shutil.rmtree(link)
    if not link.exists():
        link.symlink_to(target, target_is_directory=True)

sys.argv.append("--autoload")

import main
from aiohttp import web

@web.middleware
async def admin_only_api(request, handler):
    # Login endpoint is the only API route available before authentication.
    if request.path.startswith("/api/") and request.path not in ("/api/admin/login", "/api/ping"):
        session = main._current_user(request)
        if not session or not session.get("is_admin"):
            print(f"[dashboard-auth] rejected {request.method} {request.path}", flush=True)
            return web.json_response(
                {"ok": False, "error": "Admin login required. Please log in again."},
                status=401
            )
    try:
        response = await handler(request)
        if request.path.startswith("/api/"):
            print(f"[dashboard-api] {request.method} {request.path} -> {response.status}", flush=True)
        return response
    except Exception as exc:
        import traceback
        print(f"[dashboard-api] ERROR {request.method} {request.path}: {exc}", flush=True)
        traceback.print_exc()
        if request.path.startswith("/api/"):
            return web.json_response(
                {"ok": False, "error": "Dashboard API failed. Check Render Logs for the traceback."},
                status=500
            )
        raise

async def run():
    app = main.create_web_app()
    app.middlewares.append(admin_only_api)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"TZR dashboard listening on port {port}", flush=True)
    try:
        await main.main()
    finally:
        await runner.cleanup()

if __name__ == "__main__":
    asyncio.run(run())
