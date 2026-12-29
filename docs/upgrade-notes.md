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

**HTTPS is now turned on with `--https`** (`TDSP_HTTPS=true`), on its own port, 8083 (`--https-port N` or `TDSP_HTTPS_PORT=N`), next to HTTP on port 8080. Nothing changes if you do not use HTTPS.

**If you use HTTPS**, add `--https` and rename the options: `--tls-cert`, `--tls-key`, `--tls-names` and `--tls-dir` are now `--https-cert`, `--https-key`, `--https-names` and `--https-dir`, and `--https` replaces `--tls-self-signed`. The variables follow: `TDSP_HTTPS_CERT`, `TDSP_HTTPS_KEY`, `TDSP_HTTPS_NAMES`, `TDSP_HTTPS_DIR`, and `TDSP_HTTPS=true` in place of `TDSP_TLS_SELF_SIGNED=true`. The server refuses to start with an old name and gives the new one. With Docker Compose, change them in `.env`: the new `compose.yaml` ignores the old names without a message.

Then open `https://<server-ip>:8083`, also in the Android app and in the *Server* field of the login screen, and allow that port in the firewall (with `docker run`, add `-p 8083:8083`). To keep your present HTTPS port, give it to `--https-port` and another number to `--port`: they must differ.

**The HTTP port now always serves the app** and does not redirect to HTTPS any more: the access code travels in clear there. Block port 8080 in the firewall if you do not want that.

**With Docker Compose**, the new `compose.yaml` publishes port 8083 even without HTTPS. If another program on that machine uses it, set another `TDSP_HTTPS_PORT` in `.env`.

**If you wrote your own client** and it reads the session cookie, its name changed: `tdsp_session` over HTTP, `__Host-tdsp_session` over HTTPS. The token in the login's answer works on both.

## 0.17.0

**The default access code `0000` only works on the server's own page and in the Android app.** Pages served from anywhere else are refused, including the page of another tracks-dsp-controller server when you use the *Server* field of the login screen. Until now, any website open in a browser on your network could log in with `0000` and control the DSP.

If you log in from another server's page or your own frontend, set an access code on the server you connect to (`--pin CODE` or `TDSP_PIN=CODE`), then restart it. Nothing changes if your server already has its own access code, or if you open its address directly in the browser.
