# Mijn huis · home-assistant-external

Een Home Assistant OS-app op de huisserver en een installeerbare Android-webapp uit één repository. De host publiceert de bestanden van de telefoonapp en controleert alle toegang tot HA. De bewonersinterface bevat geen Supervisor-token. Versie 0.1.0.

## Installatie

1. Voeg deze repository toe aan de Home Assistant App Store als je installatie toegang heeft tot de repository. Voor een privé-repository kun je de map `host` uit je eigen checkout kopiëren naar `/addons/mijn_huis` op HAOS. Vernieuw de lijst met lokale apps en installeer **Mijn huis**.
2. Stel in de appconfiguratie een unieke beheerwachtzin van minimaal 16 tekens in en start de app. Open **Webinterface** vanuit Home Assistant. Beheer gebruikt HA Ingress plus de beheerwachtzin en accepteert uitsluitend de Supervisor-ingresspeer. Deel deze wachtzin alleen met beheerders.
3. De residentenpoort 8100 is standaard niet op de host gepubliceerd. Routeer uitsluitend de bewonersinterface via een vertrouwde HTTPS-reverse-proxy naar de app. Gebruik voor externe toegang bijvoorbeeld een afzonderlijke HTTPS-ingang van een tunnel. Houd poort 8099, Home Assistant en de beheerinterface privé. Als de proxy op een andere machine draait, beperk een eventuele poortmapping met netwerkregels tot die proxy. De repository configureert geen openbaar adres of tunnel. Gebruik een eigen HTTPS-hostnaam waarvan deze app de root bedient.
4. Open beheer, kies onder **Toegangen** eerst het fysieke apparaat of **Zonder gekoppeld apparaat**, dan de entiteit. Kies de acties en het dashboard en sla laag 1 op. Vink vervolgens de toegestane acties aan bij de gewenste gebruikersgroep en sla laag 2 op.
5. Maak een uitnodiging met een unieke gebruikersnaam en groep. Deel de gebruikersnaam, het bewonersadres en de eenmalige code privé. De bewoner opent dit adres op de telefoon, kiest een wachtzin en toestelnaam en vult de code in onder **Eerste keer?**. Uitnodigingen zijn 24 uur geldig en kunnen voor nog niet geactiveerde gebruikers opnieuw worden uitgegeven.
6. Vergelijk de toestelcode op de telefoon met de code in **Gekoppelde en nieuwe toestellen**. Keur vanuit HA uitsluitend het bedoelde toestel goed. De aanvraag vervalt na 15 minuten. Op de telefoon: **Goedkeuring controleren**. Kies in Chrome **App installeren** of **Toevoegen aan startscherm**. Als Chrome een eigen appsessie aanmaakt, keur dan de daarin getoonde toestelcode goed.
7. Een aanvullend toestel meldt zich aan met de bestaande wachtzin en heeft een eigen goedkeuring nodig. Een goedkeuring geeft maximaal 30 dagen toegang. Groepswijzigingen en intrekking werken bij het volgende API-verzoek. De telefoon vernieuwt de weergave elke 15 seconden wanneer het scherm actief is. Offline opdrachten worden niet bewaard.

## Toegangsmodel

- Laag 1 stelt een concrete HA-entiteit met benoemde acties open. Nieuwe entiteiten zijn standaard gesloten.
- Laag 2 beperkt deze set voor de gebruikersgroep. Een nieuwe groep heeft geen rechten.
- Laag 3 is optioneel. Een toestel volgt zijn groep. Een opgeslagen lege selectie blokkeert alles voor die toegang. **Groepsrechten volgen** verwijdert de uitzondering.
- De server berekent de doorsnede opnieuw. Een weggelaten of gewijzigd UI-element kan nooit extra rechten verlenen. Regels en sessies staan in SQLite onder `/data`.
- **Bekijken** deelt alleen de naam en de toestand. Aan/uit voor lampen en schakelaars, dimmen voor lampen, scripts starten en automatiseringen starten of in-/uitschakelen zijn geïmplementeerd. Automatiseringen starten met voorwaarden ingeschakeld. Andere domeinen kunnen in deze versie worden bekeken. Voor aanvullende HA-diensten kan de eigenaar een vast, parameterloos HA-script openstellen.
- Een groepslamp, script of automatisering is één expliciet toegekende huisactie. Controleer bij het openstellen welke onderliggende apparatuur deze aanstuurt. De host beperkt de gekozen ingang, niet de interne effecten van code in Home Assistant. Maak afzonderlijke scripts per gewenste reikwijdte. Een wijziging aan een HA-script of hergebruik van een entity-ID vraagt hercontrole door de beheerder.
- Toesteltoegang gebruikt een intrekbare browsersessie met een Secure, HttpOnly cookie. Goedkeuring is geen hardwarebinding. Het beheer is gescheiden van de bewonerspoort. Gebruik het gewone HA-beheer met MFA. De bewonersapp gebruikt wachtzin plus onafhankelijke toestelgoedkeuring.
- Bij verlies van toegang kan de HA-beheerder een toestel intrekken of een bewoner verwijderen en opnieuw uitnodigen. Neem appdata en hostconfiguratie op in de beveiligde HA-back-up.

## Project

`host/server.py` bevat HA-koppeling en toegangscontrole; `host/admin/` het beheer; `host/web/` de zelfstandig installeerbare telefoonapp. De dashboardinhoud komt uit vrijgegeven entiteiten. De eerder ontworpen vaste maatwerkschermen, installatie op de Kobo en eigendomsoverdracht vallen buiten deze eerste versie.

## Verificatie

Installeer lokaal Python 3.12+ en de afhankelijkheid uit `host/requirements.txt`. Voer vanaf de hoofdmap `python -m unittest discover -s tests -v` uit. De integratietests gebruiken twee echte HTTP-testservers, SQLite en een gesimuleerde Home Assistant. Test bij de eerste installatie op HAOS een echte lamp, toestelgoedkeuring en intrekking via de HTTPS-ingang.
