# Resident Access for Home Assistant

Give people in your home a simple phone dashboard. You choose what each person can see and control, such as dimming the living room lights or checking whether the car is charging.

## If you received an invitation

1. **Open the link** on your phone. Enter the username you received, choose a passphrase of at least 16 characters and give your phone a name.
2. **Enter your invitation code** under **First visit? Enter your invitation**, then tap **Sign in**.
3. **Show the matching code** to the person who invited you. Once they approve your phone, tap **Check approval**. Your dashboard is ready.

On Android, you can add the dashboard to your home screen from the Chrome menu.

## If you manage the home

**Install on your own Home Assistant OS:** download [the standalone installer for 0.3.0](installers/0.3.0/install-resident-access.sh) using **Download raw file**. Place it in your Home Assistant configuration folder. In the Home Assistant Terminal, run:

```sh
sh /config/install-resident-access.sh
```

It copies the bundled app, refreshes the store and installs Resident Access. The terminal needs write access to `/addons` and the Home Assistant CLI. Open **Settings → Apps → Resident Access**, set **Admin passphrase**, save and select **Start**. To connect residents’ phones, follow the [HTTPS setup instructions](host/DOCS.md#install-the-host-app).

If your Supervisor already has read access to this Git repository, you can instead [add the repository in Home Assistant](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAndyJayVee%2Fresident-access-for-home-assistant) and install from the store.

To share your first light:

1. In **Access settings → Permissions**, choose the light. Under **Choose available actions**, select **view** and **dim**, choose the **Lights** dashboard and save.
2. Under **Set group permissions**, choose **Residents**, select **view** and **dim**, then save. Phones in this group inherit those permissions. Use **Limit a device** only if a particular phone should do less.
3. Under **Residents**, enter a username, choose **Residents** and select **Create invitation**. Send the person their username, the dashboard link and the invitation code privately.
4. When they sign in, compare the code on their phone with the pending request under **Approved devices and pending requests**. Approve the matching phone.

[Supported controls, backups and technical details](host/DOCS.md#supported-controls)
