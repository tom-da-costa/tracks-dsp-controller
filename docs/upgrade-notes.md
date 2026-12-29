# Upgrade notes

What to know or do before installing a version. A version that is not listed needs nothing special.

`packaging/release.sh` copies the section of the version being released to the top of its GitHub
release notes: write it in the pull request that makes the change, under the number of the next
version (`## X.Y.Z`, with `###` for headings inside the section). Keep each paragraph on one line:
GitHub shows the line breaks of release notes.

## 0.18.0

**The *master* role and *Take control* are gone**: no client can disconnect another one, block new logins or make the others read-only any more. Everyone logged in with the access code can change everything, and the last change wins. For someone who must only watch, give the view code (*Settings › Connected clients*); the screen lock works as before. To exclude someone, restart the server with another access code (`--pin CODE` or `TDSP_PIN=CODE`).

**If you start the server with `--lock-idle-timeout`, remove it**: the option no longer exists and the server refuses to start with it. The `TDSP_LOCK_IDLE_TIMEOUT` variable is ignored.

**If you wrote your own client**, the WebSocket requests `master.acquire`, `master.release`, `client.kick`, `logins.block`, `lock.acquire`, `lock.release` and `activity`, the `master` and `lock` messages, the `lock_idle_timeout_s` setting and the errors `master_taken`, `not_master`, `logins_blocked` and `locked` no longer exist.

**HTTPS is always on, on its own port, 8083** (`--https-port N` or `TDSP_HTTPS_PORT=N`), next to HTTP on port 8080. Without `--tls-cert` and `--tls-key`, it uses a self-signed certificate, so `--tls-self-signed` is no longer needed (it is accepted and does nothing). If another program uses port 8083, or if you run several servers on one machine, give each one its own `--https-port`: the server does not start on a busy port. It does not start either if it cannot write the self-signed certificate: set `--tls-dir` to a directory it can write to.

**If you already used HTTPS**, `--port` is now HTTP only, and it does not redirect to HTTPS any more: open `https://<server-ip>:8083`, or give your HTTPS port to `--https-port` and another number to `--port` (they must differ). Allow the HTTPS port in the firewall, and with `docker run` add `-p 8083:8083`. Type the new address in the Android app and in the *Server* field of the login screen. The app is now reachable over plain HTTP too, where the access code travels in clear: block port 8080 in the firewall if you do not want that.

**If you wrote your own client** and it reads the session cookie, its name changed: `tdsp_session` over HTTP, `__Host-tdsp_session` over HTTPS. The token in the login's answer works on both.

## 0.17.0

**The default access code `0000` only works on the server's own page and in the Android app.** Pages served from anywhere else are refused, including the page of another tracks-dsp-controller server when you use the *Server* field of the login screen. Until now, any website open in a browser on your network could log in with `0000` and control the DSP.

If you log in from another server's page or your own frontend, set an access code on the server you connect to (`--pin CODE` or `TDSP_PIN=CODE`), then restart it. Nothing changes if your server already has its own access code, or if you open its address directly in the browser.
