# Resident Access for Home Assistant

Give people in your home a simple phone dashboard. You choose what each person can see and control, such as dimming the living room lights or checking whether the car is charging.

[Add Resident Access to the Home Assistant app store](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAndyJayVee%2Fresident-access-for-home-assistant)

On your phone, connect to Home Assistant (use Tailscale if needed). Tap the link, confirm **Add**, then open **Resident Access → Install**. If prompted for your Home Assistant address, use the address you normally open. For a private repository, the Home Assistant Supervisor must already have GitHub read access.

## If you received an invitation

1. **Open the link** on your phone. Enter the username you received, choose a passphrase of at least 16 characters and give your phone a name.
2. **Enter your invitation code** under **First visit? Enter your invitation**, then tap **Sign in**.
3. **Show the matching code** to the person who invited you. Once they approve your phone, tap **Check approval**. Your dashboard is ready.

On Android, you can add the dashboard to your home screen from the Chrome menu.

## If you manage the home

**Already added the repository?** In the Home Assistant app store select **Resident Access → Install → Start → Open web UI**. Sign in to Home Assistant as an administrator. The setup guide inside the app walks you through sharing your first control and approving a phone. An existing admin passphrase is still required if one was configured.


For resident phone access, configure the [resident HTTPS address](host/DOCS.md#install-the-host-app).

To design the resident web app, choose a group under **Permissions → Design dashboard**. Select Android, iPhone / iPad, Kobo or Desktop. Edit the home title, initial dashboard filter, card layout, spacing, palette and photograph shading. The top bar filters by Home Assistant area. The bottom bar filters by function, such as Lights, Heating or Curtains. Both have an **All** option and combine independently. Lights appear in compact rows by Home Assistant area, falling back to their dashboard when no area is assigned. Lamp sliders are visible inline. A group dimmer always shows its own supported sliders. Its chevron opens the individually shared member lights. Membership comes from a light group’s entity list or paired enabled dimmer automations that mirror explicit on/off light targets. Curtain tiles show Open, Stop, Close and an opening percentage according to the cover’s supported features and the resident’s permissions. Import newly shared curtain tiles, or enable the actions manually in Permissions for a previously imported cover. The shaded photograph fills the screen. Use the settings icon for this device’s display preferences. Use the dashboard below the editor to simulate the shared controls. Choose **Save design for devices** when ready. Each group and platform has its own saved design.

Approved devices open the usual resident HTTPS address. The web app detects the platform and loads that group's saved design. The **Device layout** menu overrides detection. To open a specific layout directly, append `?platform=android`, `?platform=ios`, `?platform=kobo` or `?platform=desktop` to the resident address. The Kobo layout is intended for a landscape browser and requires testing on the target firmware.

To share existing dashboards in one step, open **Access settings → Permissions**, select a group (Residents is preselected), and choose **Import dashboard controls**. This imports new, explicitly referenced entities from readable Home Assistant dashboards. Existing permissions take priority. Restricted views, generated dashboards without a card configuration, and unsupported controls may be skipped. This is a one-time import. Run it again for new entities, and remove old permissions manually.

Standard light controls import brightness, a full color picker and adjustable white temperature when the lamp supports them. For previously shared lights, enable the new actions in Permissions for the light and its group.

In **Heating**, each supported single-target thermostat shows its measured temperature and an inline − / target / + control. Adjustments use half-degree steps when the thermostat supports them and respect its native increments and limits. Grant **view** and **setpoint** to enable the stepper.

Choose **Enable all dashboard controls + extras** to grant the selected group all actions supported by Resident Access for discovered dashboard entities, their member lights, existing group extras and curtains. Curtains appear under **Other**. The report lists each enabled action. Device-specific restrictions still apply.

To share your first light manually:

1. In **Access settings → Permissions**, choose the light. Under **Choose available actions**, select **view** and **dim**, choose the **Lights** dashboard and save.
2. Under **Set group permissions**, choose **Residents**, select **view** and **dim**, then save. Phones in this group inherit those permissions. Use **Limit a device** only if a particular phone should do less.
3. Under **Residents**, enter a username, choose **Residents** and select **Create invitation**. Send the person their username, the dashboard link and the invitation code privately.
4. When they sign in, compare the code on their phone with the pending request under **Approved devices and pending requests**. Approve the matching phone.

[Supported controls, backups and technical details](host/DOCS.md#supported-controls)
