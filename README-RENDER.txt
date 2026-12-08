# TZR Guild Bot — Render deployment package

## Important
- This project runs the existing TZR Python bot and its web control panel.
- Use an always-on paid Render web service for continuous background operation. Free services can sleep and are not suitable for a continuously running bot.
- Attach a persistent disk mounted at `/var/data`; set `DATA_DIR=/var/data`. Without a persistent disk, local JSON state may be lost on redeploy/restart.
- Set a strong `ADMIN_PASSWORD` in Render Environment. Do not use `ZX24`.
- The dashboard API is protected by an admin-session middleware in `render_start.py`. Keep this service private to people you trust.
- The uploaded archive's per-device and local state JSON files were deliberately not copied into this deployment package.

## Render steps
1. Extract this ZIP on your phone or computer.
2. Upload the extracted folder to a new private GitHub repository.
3. On Render, choose **New +** → **Web Service**.
4. Connect GitHub and select that repository.
5. Runtime: **Python 3**. Build command: `pip install -r requirements.txt`.
6. Start command: `python render_start.py`.
7. Choose an always-on paid instance. Add a persistent disk mounted at `/var/data` (1 GB is enough for the JSON state files).
8. In **Environment**, add `ADMIN_PASSWORD` with a long unique password, and `DATA_DIR` with `/var/data`.
9. Click **Create Web Service** and wait until the deploy says **Live**.
10. Open the `onrender.com` URL. The login page is the admin password screen. After login, use the dashboard.

## How it runs
Render sets `PORT` automatically. `render_start.py` binds the dashboard to `0.0.0.0:$PORT`, starts the web app, then runs the bot in autoload mode. No Termux storage command is needed on Render.

## Version 5 UI changes
- The Send Bots page selects only accounts already present in the live account list.
- The Send Bots button does not call the account-generation endpoint.
- Send requests are saved to DATA_DIR/send_requests.json with status pending_manual_review. This queue does not automatically deploy bots into the game.
- Account registration/addition remains in the separate Create section.
