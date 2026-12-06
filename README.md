# eedomus pour Home Assistant

Intégration personnalisée Home Assistant pour une box eedomus, avec configuration depuis **Paramètres → Appareils et services → Ajouter une intégration**.

## Fonctionnalités

- Découverte périodique des périphériques avec `periph.list` et lecture des valeurs courantes avec `periph.caract`.
- Découverte des périphériques et création d’entités adaptées à leur usage, avec la pièce et les informations eedomus associées.
- Les contacts de porte et de fenêtre ainsi que les détecteurs de fumée sont exposés comme capteurs binaires avec les classes Home Assistant correspondantes (`door`, `window`, `smoke`), plutôt que comme capteurs génériques ou sélecteurs.
- Les mesures usuelles reçoivent leur classe et unité Home Assistant (température, puissance, énergie) à partir des usages et unités eedomus.
- Un capteur de batterie avec la classe `battery` lorsque la box fournit ce niveau.
- Les consignes numériques eedomus de type thermostat deviennent des entités `climate` en mode chauffage, avec la température mesurée enfant lorsqu’elle existe. La consigne envoyée est rapprochée d’une valeur réellement acceptée par eedomus.
- Les actionneurs « Appareil électrique » avec des choix `On/Off` deviennent des `switch` de classe `outlet`. Les autres actionneurs reconnus, notamment le fil pilote, conservent un sélecteur de modes ; les capteurs à états discrets restent en lecture seule.
- Interrogation locale toutes les 30 secondes.

Les autres périphériques numériques restent en lecture seule. Seule la consigne de thermostat dont les valeurs sont documentées par `periph.value_list` est pilotable depuis l’entité climate.

## Installation manuelle

1. Copiez le dossier `custom_components/eedomus` dans le dossier `config/custom_components/` de Home Assistant.
2. Redémarrez Home Assistant.
3. Dans **Paramètres → Appareils et services**, sélectionnez **Ajouter une intégration**, puis recherchez **eedomus**.
4. Saisissez l’adresse de la box (par exemple `http://192.168.1.69`), l’identifiant API et le secret API.

## Installation avec HACS

HACS ne prend en charge que les dépôts **publics hébergés sur GitHub**. Un dépôt Forgejo ne peut pas être ajouté directement à HACS ; le fichier `hacs.json` ne change pas cette limitation. Pour une installation HACS, il faut publier ou maintenir un miroir public sur GitHub, puis l’ajouter comme dépôt personnalisé de type **Intégration**. Après installation, redémarrez Home Assistant et ajoutez l’intégration via l’interface graphique.

Si le code reste hébergé uniquement sur Forgejo, utilisez l’installation manuelle ci-dessus.

## Identifiants et réseau

Les identifiants API sont conservés dans l’entrée de configuration Home Assistant et transmis selon l’API officielle eedomus, qui les place dans les paramètres de requête. Utilisez cette intégration uniquement sur un réseau de confiance et n’activez pas de journalisation HTTP qui afficherait les URL complètes. L’API locale eedomus utilise HTTP.

L’accès API a été vérifié en lecture seule pendant le développement avec `auth.test`, `periph.list`, `periph.caract` et `periph.value_list`. Les commandes d’actionneurs n’ont pas été testées sur la box.
