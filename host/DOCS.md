# Resident Access setup guide

## What you need

- Home Assistant OS on an amd64 or aarch64 device and administrator access.
- An HTTPS address for the resident app, served at the root of its own hostname. You supply the reverse proxy or tunnel. A private endpoint works for devices that can reach it. Remote access without a VPN client requires a resident endpoint reachable from the internet.
- A secure channel to send an invitation and verify a new device with its owner.

## Install the host app

1. Open the Home Assistant app store, add this repository if your installation has access, refresh the list and install **Resident Access**. For a private checkout, you can instead copy the contents of the repository’s `host/` folder to `/addons/resident_access/` on HAOS and refresh the local apps list.
2. Select **Start → Open web UI** while signed into Home Assistant as an administrator. Follow **Set up Resident Access**. If an admin passphrase is already configured, enter it as before. On older Supervisors that cannot identify the administrator, set a passphrase of at least 16 characters under **Configuration**, restart and enter it in the web UI.
3. Point your HTTPS proxy at the resident service on container port **8100**. Host port mapping is disabled by default. If a separate proxy machine requires a mapped port, restrict network access to that proxy. Keep the management port **8099** behind HA Ingress.
4. To check routing, open the resident HTTPS address on the phone. You should see **Welcome home** and **Sign in**. Open the app through HA to see **Access settings**.

## Share your first light

1. Under **Permissions**, choose the Home Assistant device and its light entity. Choose **Entities without a device** for a standalone script or automation.
2. Under **Choose available actions**, select **view** and **dim**, choose the **Lights** dashboard and save.
3. Under **Set group permissions**, choose **Residents**, select the actions this group may use and save. The resident must belong to this group.
4. Optionally select an approved phone under **Limit a device**. An empty saved selection blocks all actions for that entity on that phone. **Use group permissions** restores inheritance.

Effective permissions are the intersection of the available actions, the group settings and any device limit. Unshared entities are hidden. The server checks permissions on every request.

## Invite a resident

1. Under **Residents**, enter a username, choose a group and select **Create invitation**. Send the username, HTTPS address and single-use code privately. The code expires after 24 hours.
2. On their phone the resident opens that address, enters their username, chooses a passphrase of at least 16 characters and names the phone. Under **First visit? Enter your invitation**, they enter the code and select **Sign in**.
3. Compare the matching code on their phone with the pending device in **Access settings**. Approve the matching request within 15 minutes. On the phone, select **Check approval**.
4. In Android Chrome, use **Install app** or **Add to Home screen**. If the installed app starts a separate browser session, approve its matching device code.

Each additional device requires approval. An approved session lasts up to 30 days. Use **Revoke** for a lost device or **Remove resident** to withdraw all that resident’s sessions. If someone loses their passphrase, remove and invite them again. Offline commands are never queued.

## Supported controls

| Entity | Available actions |
| --- | --- |
| Light | View, turn on, turn off, dim |
| Switch | View, turn on, turn off |
| Automation | View, run with conditions, enable, disable |
| Script | View, run |
| Other entities | View state |

For a custom service, share a fixed, parameterless Home Assistant script. A shared script, group light or automation can affect several devices. Review its effects before granting access and after changing it in Home Assistant.

## Existing installations before 0.3.0

The app ID changed to `resident_access` in 0.3.0. Home Assistant treats it as a separate app. Installing it does not automatically transfer resident accounts, device approvals or permissions. Back up the existing app before switching. Keep the existing installation available until you have configured the new one and verified access on a resident phone. Run only one instance on the resident port at a time.

## Data and upgrades

Accounts, approvals and permissions are stored in SQLite under `/data`. Include the app’s data and configuration in a protected HA backup. The phone receives a revocable browser session in a Secure, HttpOnly cookie. The Supervisor credential stays on the host.

Version 0.2 translates built-in dashboard names and stored action identifiers on startup. Existing group names, memberships and device limits are preserved, including custom names. The configuration key, session cookie and database filename are retained for compatibility. Names supplied by your Home Assistant installation appear as configured.

## Development and verification

- `host/server.py` — Home Assistant integration and authorization
- `host/admin/` — administrator interface
- `host/web/` — installable resident web app
- `tests/` — access and upgrade tests

With Python 3.12 or newer:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r host/requirements.txt
python -m unittest discover -s tests -v
```

The HTTP integration tests use a simulated Home Assistant. Before deploying to residents, verify installation on HAOS, HTTPS access from a phone, approval, a real light command and immediate revocation. A dedicated Kobo client and ownership transfer are outside the current release.
