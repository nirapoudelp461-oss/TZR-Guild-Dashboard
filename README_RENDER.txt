TZR GUILD CONTROL - RENDER + TERMUX

WHAT IS INCLUDED
- Original bot engine, account generator, protobuf definitions and saved JSON data.
- Decompressed main.py source (the original main.py was a Base64 + zlib wrapper).
- New integrated web dashboard at /, /dashboard and /admin-panel.
- Admin login, overview, account actions, squad creation, guild tracker, logs, users, credits, coupons and notices.
- Render Blueprint, requirements.txt and Termux setup script.

RENDER DEPLOY
1. Upload the contents of this ZIP to a GitHub repository (keep the files at the repository root; main.py, br_engine.py, guest_generator.py, etc. must be together).
2. In Render choose New -> Blueprint and connect that repository. Render reads render.yaml.
3. Set ADMIN_PASSWORD to a strong private password in the service environment. Do not use ZX24.
4. Deploy. Build command: pip install -r requirements.txt
   Start command: python main.py --render
5. Open the service URL. It serves the admin login and dashboard.

The included render.yaml uses a Starter web service and a 1 GB persistent disk mounted at /var/data. This is a paid Render configuration. If you remove the disk or use an ephemeral/free instance, account, team, user, coupon, and history files can be lost on restart/redeploy.

TERMUX
- Extract the ZIP.
- In Termux cd into the extracted TZR folder.
- Run: bash setup.sh
- The original interactive Termux wizard remains the default when running python main.py.
- To start only the web dashboard locally: python main.py --render
- On Android, open http://127.0.0.1:20000 (unless PORT is set).

IMPORTANT RUNTIME LIMITS
- The game engine uses UDP sockets for match traffic. Render documents public HTTP web services and outbound networking, but its docs do not explicitly guarantee the arbitrary outbound UDP behavior this game protocol requires. The web dashboard can deploy, but actual Free Fire login/matchmaking may fail on Render due to network/platform restrictions. Test before relying on it; Termux or a VPS with suitable UDP networking may be required for the bot workers.
- The dashboard's guild tracker calls the existing GetClanMainPageInfo API and displays totalActivity / weeklyActivity. It marks a result as live-verified only when the upstream endpoint returns a parseable guild response. These protobuf field names are shown as activity/glory as in the original code; confirm in-game semantics before treating them as an official reward total.
- The local bot glory counter increments on match-finish/idle detection in the original code. It is not the official guild reward and is labelled separately.
- The original game integration targets OB55. Game updates can break authentication, packets, protobuf parsing or matchmaking. No live game session was executed during packaging.
- Set a strong ADMIN_PASSWORD. Admin endpoints are protected by the dashboard's admin session. Keep this service private and do not share the URL/password.
