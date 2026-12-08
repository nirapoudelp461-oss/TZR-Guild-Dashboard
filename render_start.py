import asyncio
import json
import os
import sys
import time
import uuid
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

# Resolve templates from the deployed project root explicitly. This avoids
# relative-working-directory mismatches that produced "dashboard.html not found".
templates_dir = project_dir / "templates"
required_templates = ("dashboard.html", "login.html", "index.html", "admin.html")
missing_templates = [name for name in required_templates if not (templates_dir / name).is_file()]
if missing_templates:
    raise SystemExit(
        "Deployment package is missing template file(s): "
        + ", ".join(missing_templates)
        + f". Expected them under: {templates_dir}"
    )
main.TEMPLATES_DIR = str(templates_dir)
print(f"TZR templates directory: {main.TEMPLATES_DIR}", flush=True)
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


async def save_send_request(request):
    """Record a request using already-registered accounts; never generate accounts."""
    try:
        body = await request.json()
        clan_id = str(body.get("clan_id", "")).strip()
        region = str(body.get("region", "BD")).upper().strip()
        requested = body.get("account_uids", [])
        if not clan_id:
            return web.json_response({"ok": False, "error": "Guild UID is required."}, status=400)
        if not isinstance(requested, list) or not requested:
            return web.json_response({"ok": False, "error": "Select at least one existing account."}, status=400)
        if len(requested) > 4:
            return web.json_response({"ok": False, "error": "You can select up to four existing accounts."}, status=400)
        allowed_regions = {"BD", "IND", "PK", "SG", "ID", "ME", "EU", "US", "BR"}
        if region not in allowed_regions:
            return web.json_response({"ok": False, "error": "Unsupported region."}, status=400)

        registered = getattr(main.bot_state, "accounts", {})
        available = {}
        if isinstance(registered, dict):
            for key, account in registered.items():
                if isinstance(account, dict):
                    uid = str(account.get("uid") or account.get("account_id") or key)
                    available[uid] = account
        selected = []
        for value in requested:
            uid = str(value).strip()
            if uid not in available:
                return web.json_response(
                    {"ok": False, "error": f"Account {uid} is not in the current saved account list."},
                    status=400
                )
            selected.append({"uid": uid, "nickname": str(available[uid].get("nickname") or available[uid].get("name") or "")})

        queue_file = data_dir / "send_requests.json"
        try:
            requests = json.loads(queue_file.read_text(encoding="utf-8")) if queue_file.exists() else []
            if not isinstance(requests, list):
                requests = []
        except Exception:
            requests = []
        request_id = uuid.uuid4().hex[:12]
        requests.append({
            "request_id": request_id,
            "created_at": int(time.time()),
            "guild_uid": clan_id,
            "region": region,
            "accounts": selected,
            "status": "pending_manual_review"
        })
        queue_file.write_text(json.dumps(requests[-500:], ensure_ascii=False, indent=2), encoding="utf-8")
        return web.json_response({
            "ok": True,
            "request_id": request_id,
            "queued": len(selected),
            "message": f"Saved request for {len(selected)} existing account(s). No account was created or automatically sent."
        })
    except Exception as exc:
        print(f"[send-request] {exc}", flush=True)
        return web.json_response({"ok": False, "error": "Could not save send request."}, status=500)

async def run():
    app = main.create_web_app()
    app.router.add_post('/api/send-request', save_send_request)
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
