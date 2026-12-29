# Put the app online with Render

Render's free plan needs no payment card. You can do this on a phone.

1. Open [dashboard.render.com](https://dashboard.render.com) and sign up with the GitHub account that owns this repository.
2. Open [this setup link](https://render.com/deploy?repo=https://github.com/MohanManideep/Said-vs-signed). If it does not open, tap **New**, then **Blueprint**, and connect `Said-vs-signed`.
3. Give it any name. Paste the Sarvam key where it asks for `SARVAM_API_KEY`. Never put the key in a file or a chat.
4. Tap **Deploy Blueprint** and wait until the service says **Live**.
5. Open the `onrender.com` address at the top of the service page.

If it does not ask for the key, add it later: open the service, tap **Environment**, add `SARVAM_API_KEY`, and save.

## Good to know

- Render's free server sleeps after 15 minutes without visitors, so the app visits itself every 10 minutes. After a restart the first visitor may still wait about a minute.
- One app awake all month uses about 744 of the 750 free hours. Do not run a second free app in the same workspace.
- A restart or sleep clears results in memory and resets the daily limits.
- To change a limit, edit it under **Environment**. The names are in the [README](../README.md#put-it-online).
- To show an email address for help inside the app, add `SVS_SUPPORT` with that address. Everyone can see it.
- New code does not always go live by itself. To be sure, open the service and tap **Manual Deploy**, then **Deploy latest commit**. This also clears checks that are still running.
- To stop all paid use at once, delete the key under **Environment**. The sample keeps working.
