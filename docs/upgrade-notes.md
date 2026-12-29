# Upgrade notes

What to know or do before installing a version. A version that is not listed needs nothing special.

`packaging/release.sh` copies the section of the version being released to the top of its GitHub
release notes: write it in the pull request that makes the change, under the number of the next
version (`## X.Y.Z`, with `###` for headings inside the section). Keep each paragraph on one line:
GitHub shows the line breaks of release notes.

## 0.18.0

**The *master* role is gone**: no client can disconnect another one or block new logins any more. *Take control* (the others are read-only while it is active) and the screen lock work as before. To exclude someone, restart the server with another access code (`--pin CODE` or `TDSP_PIN=CODE`).

**If you wrote your own client**, the WebSocket requests `master.acquire`, `master.release`, `client.kick` and `logins.block`, the `master` message and the errors `master_taken`, `not_master` and `logins_blocked` no longer exist.

## 0.17.0

**The default access code `0000` only works on the server's own page and in the Android app.** Pages served from anywhere else are refused, including the page of another tracks-dsp-controller server when you use the *Server* field of the login screen. Until now, any website open in a browser on your network could log in with `0000` and control the DSP.

If you log in from another server's page or your own frontend, set an access code on the server you connect to (`--pin CODE` or `TDSP_PIN=CODE`), then restart it. Nothing changes if your server already has its own access code, or if you open its address directly in the browser.
