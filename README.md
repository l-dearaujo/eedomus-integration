# eedomus pour Home Assistant

Intégration personnalisée Home Assistant pour une box eedomus, avec configuration depuis **Paramètres → Appareils et services → Ajouter une intégration**.

## Fonctionnalités

- Découverte périodique des périphériques avec `periph.list` et lecture des valeurs courantes avec `periph.caract`.
- Un capteur Home Assistant par périphérique, avec le nom de la pièce et l’usage eedomus en attributs.
- Les contacts de porte et de fenêtre ainsi que les détecteurs de fumée sont exposés comme capteurs binaires avec les classes Home Assistant correspondantes (`door`, `window`, `smoke`), plutôt que comme capteurs génériques ou sélecteurs.
- Les mesures usuelles reçoivent leur classe et unité Home Assistant (température, puissance, énergie) à partir des usages et unités eedomus.
- Un capteur de batterie avec la classe `battery` lorsque la box fournit ce niveau.
- Des sélecteurs de commande uniquement pour les périphériques de type `list` reconnus comme actionneurs (chauffage, thermostat, appareil électrique, etc.). Les capteurs à états discrets restent en lecture seule. Choisir une option envoie la valeur à eedomus avec `set periph.value`.
- Interrogation locale toutes les 30 secondes.

Les périphériques numériques sont exposés en lecture seule. La plage/commande spécifique des actionneurs numériques ne peut pas être déduite de façon sûre des identifiants fournis, et n’est donc pas exposée comme commande générique.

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

L’authentification de la box n’a pas pu être validée pendant le développement (réponse `Authentification error`). Vérifiez les identifiants API dans le compte eedomus et assurez-vous que l’accès API local est autorisé. L’intégration vérifiera les identifiants lorsqu’elle sera ajoutée dans Home Assistant.
