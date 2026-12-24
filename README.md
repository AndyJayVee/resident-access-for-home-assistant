# Resident Access for Home Assistant

Give people in your home a simple phone dashboard. You choose what each person can see and control, such as dimming the living room lights or checking whether the car is charging.

## If you received an invitation

1. **Open the link** on your phone. Enter the username you received, choose a passphrase of at least 16 characters and give your phone a name.
2. **Enter your invitation code** under **First visit? Enter your invitation**, then tap **Sign in**.
3. **Show the matching code** to the person who invited you. Once they approve your phone, tap **Check approval**. Your dashboard is ready.

On Android, you can add the dashboard to your home screen from the Chrome menu.

## If you manage the home

**First time?** Install Resident Access in Home Assistant OS and set up a secure web address for residents. The [installation guide](host/DOCS.md#install-the-host-app) covers both steps.

To share your first light:

1. In **Access settings → Permissions**, choose the light. Under **Choose available actions**, select **view** and **dim**, choose the **Lights** dashboard and save.
2. Under **Set group permissions**, choose **Residents**, select **view** and **dim**, then save. Phones in this group inherit those permissions. Use **Limit a device** only if a particular phone should do less.
3. Under **Residents**, enter a username, choose **Residents** and select **Create invitation**. Send the person their username, the dashboard link and the invitation code privately.
4. When they sign in, compare the code on their phone with the pending request under **Approved devices and pending requests**. Approve the matching phone.

[Supported controls, backups and technical details](host/DOCS.md#supported-controls)
