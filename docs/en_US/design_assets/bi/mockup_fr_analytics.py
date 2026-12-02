"""French interface strings for the Analytics mockups, pages 24 to 31 (docs/ANALYTICS_MODULE.md).

Merged into mockup_fr.EXACT and FRAGMENTS (existing entries win).  Only interface text is translated: job, display, dashboard,
datasource and column names, SQL, user names and other fixture content are author or database content and stay as they are,
as in the application.  Terms follow mockup_fr.py (Job = Tâche).  Licence: PostgreSQL Licence.
"""

EXACT = {
    # menus, navigator, library
    'Share & Deliver': 'Partage et diffusion', 'Analytics Navigator': 'Navigateur Analytics', 'Analytics Library': 'Bibliothèque Analytics',
    'Analytics Monitor': 'Surveillance Analytics', 'Analytics Job #1': 'Tâche Analytics n° 1', 'Display #1': 'Affichage n° 1',
    'Dashboard #1': 'Tableau de bord n° 1', 'Recents': 'Récents', 'Shared with me': 'Partagé avec moi', 'Kind': 'Type',
    'Kind: all ▾': 'Type : tous ▾', 'Tag: any ▾': 'Étiquette : toutes ▾', '★ Bookmarked': '★ Favoris', 'Sort: edited ▾': 'Tri : modifié ▾',
    'Edited': 'Modifié', 'Size': 'Taille', 'Rev.': 'Rév.', 'Revision': 'Révision', 'Rename': 'Renommer', 'Tags…': 'Étiquettes…',
    'Delete…': 'Supprimer…', 'Empty…': 'Vider…', 'Limits…': 'Limites…', 'Import…': 'Importer…', 'Export…': 'Exporter…',
    'Share…': 'Partager…', 'Job · Private local': 'Tâche · Privé local', 'Job · Sales analysis': 'Tâche · Sales analysis',
    'in Sales analysis': 'dans Sales analysis', 'Tags': 'Étiquettes', 'Last refresh': 'Dernière actualisation',
    '6 items · 1 selected': '6 éléments · 1 sélectionné', 'Trash: 2 · 1.1 of 256 MB': 'Corbeille : 2 · 1,1 sur 256 Mo',
    'Analytics · Regional sales': 'Analytics · Regional sales', 'Library list behind the dialog.': 'Liste de la bibliothèque derrière la boîte de dialogue.',
    'One library for jobs, and for the displays and dashboards inside them. Search finds names, keys and tags (all words). Pinned items sort first. Moving, tagging, trashing a display or dashboard acts on its job. An approved job is archived, never deleted.':
        'Une seule bibliothèque pour les tâches, et pour les affichages et tableaux de bord qu’elles contiennent. La recherche trouve les noms, clés et étiquettes (tous les mots). Les éléments épinglés passent en premier. Déplacer, étiqueter ou mettre à la corbeille un affichage ou un tableau de bord agit sur sa tâche. Une tâche approuvée est archivée, jamais supprimée.',
    # query builder
    'Stages': 'Étapes', 'Add stage': 'Ajouter une étape', 'Final select': 'Sélection finale', 'Select from ranked': 'Sélectionner depuis ranked',
    'Columns and expressions': 'Colonnes et expressions', 'Group by': 'Regrouper par', 'Where': 'Où', 'Join': 'Jointure', 'From': 'Depuis',
    'Builder': 'Assistant', 'SQL': 'SQL', 'SQL text': 'Texte SQL', 'Preview SQL': 'Aperçu SQL', 'Preview SQL (what runs)': 'Aperçu SQL (ce qui s’exécute)',
    'Open in SQL Editor': 'Ouvrir dans l’éditeur SQL', 'Check': 'Vérifier', 'Explain': 'Expliquer', 'Lineage': 'Lignage', 'Parameters': 'Paramètres',
    'Expressions': 'Expressions', 'Windows': 'Fenêtres', 'Recursive: off': 'Récursif : non', 'Materialize: engine default': 'Matérialisation : défaut du moteur',
    'Structured ▾': 'Structuré ▾', 'Runs: on pg-prod ▾': 'Exécution : sur pg-prod ▾', 'Stage preview (20 rows)': 'Aperçu de l’étape (20 lignes)',
    '3 stages': '3 étapes', 'timeout 60 s': 'délai 60 s', 'row cap 10,000': 'limite 10 000 lignes', 'Format & Layout': 'Format et mise en page',
    'Share & Export': 'Partage et export', 'Name': 'Nom', 'Expression': 'Expression',
    'Each stage is a WITH item. A later stage may use an earlier one. Mark a stage recursive to allow it to reference itself.':
        'Chaque étape est un élément WITH. Une étape peut utiliser une étape précédente. Marquez une étape comme récursive pour qu’elle puisse se référencer elle-même.',
    'Filters nest with AND / OR. Values are parameters (:start) and are never pasted into the SQL. Options this engine lacks are shown disabled with the reason.':
        'Les filtres s’imbriquent avec ET / OU. Les valeurs sont des paramètres (:start) et ne sont jamais collées dans le SQL. Les options absentes de ce moteur sont désactivées, avec la raison.',
    # windows
    'Function': 'Fonction', 'Argument': 'Argument', 'Partition by': 'Partitionner par', 'Order by': 'Trier par', 'Frame': 'Cadre',
    'Output': 'Sortie', 'Exclude': 'Exclure', 'Ignore nulls': 'Ignorer les NULL', 'Frame kind GROUPS': 'Type de cadre GROUPS',
    'Window specification': 'Spécification de fenêtre', 'Name (reusable)': 'Nom (réutilisable)', 'Qualify': 'Qualifier',
    '1 named': '1 nommée', '3 windows': '3 fenêtres', 'Named windows: 1': 'Fenêtres nommées : 1',
    'Keep rows where the window result…  (QUALIFY)': 'Garder les lignes où le résultat de la fenêtre…  (QUALIFY)',
    'Ranking, offset, value and aggregate functions': 'Fonctions de classement, de décalage, de valeur et d’agrégat',
    'Available on PostgreSQL, DuckDB': 'Disponible sur PostgreSQL, DuckDB',
    'Offset and value functions; not on this engine for SUM': 'Fonctions de décalage et de valeur ; pas pour SUM sur ce moteur',
    'disabled: MariaDB 12.2 has no GROUPS frames': 'désactivé : MariaDB 12.2 n’a pas de cadres GROUPS',
    'Qualify: rank_in_region ≤ 3': 'Qualifier : rank_in_region ≤ 3', 'PostgreSQL (wrapped)': 'PostgreSQL (enveloppé)', 'DuckDB (native QUALIFY)': 'DuckDB (QUALIFY natif)',
    'A window function in WHERE, GROUP BY or HAVING is refused with the reason: use Qualify.':
        'Une fonction de fenêtre dans WHERE, GROUP BY ou HAVING est refusée, avec la raison : utilisez Qualifier.',
    'Top 3 per region. Native QUALIFY on DuckDB; on this engine the builder wraps the select in a derived table. Preview SQL shows exactly what runs.':
        'Les 3 premiers par région. QUALIFY natif sur DuckDB ; sur ce moteur, l’assistant enveloppe la sélection dans une table dérivée. L’aperçu SQL montre exactement ce qui s’exécute.',
    # dashboard designer
    'Design': 'Conception', 'Filters & Interaction': 'Filtres et interaction', 'Layout & Format': 'Disposition et format', 'Review & Approve': 'Révision et approbation',
    'Cards': 'Cartes', 'Add display': 'Ajouter un affichage', 'Add text': 'Ajouter un texte', 'Add metric panel': 'Ajouter un panneau de mesures',
    'Add action': 'Ajouter une action', 'Layout': 'Disposition', 'Grid': 'Grille', 'Tabs': 'Onglets', 'Presets ▾': 'Préréglages ▾', 'History': 'Historique',
    'Undo': 'Annuler', 'Redo': 'Rétablir', 'Card': 'Carte', 'Title': 'Titre', 'Tab': 'Onglet', '+ Tab': '+ Onglet', 'Position': 'Position',
    'Click': 'Clic', 'Link': 'Lien', 'Cross-filter ▾ (inherit)': 'Filtre croisé ▾ (hérité)', '24 columns': '24 colonnes', 'Snap to grid': 'Aligner sur la grille',
    'Preset: 3 columns ▾': 'Préréglage : 3 colonnes ▾', '7 cards': '7 cartes', '3 tabs': '3 onglets', 'Notes (text)': 'Notes (texte)',
    'Selected: Revenue by region and channel': 'Sélection : Revenue by region and channel', 'Table of 300 rows': 'Tableau de 300 lignes',
    'Markdown text card. Safe markdown: no raw HTML.': 'Carte de texte Markdown. Markdown sûr : pas de HTML brut.',
    # delivery
    'Deliver': 'Diffuser', 'Data': 'Données', 'Alerts': 'Alertes', 'Alert': 'Alerte', 'Subscriptions': 'Abonnements', 'Subscription': 'Abonnement',
    'Embeds': 'Intégrations', 'Embed': 'Intégration', 'Embed (signed)': 'Intégration (signée)', 'Publication': 'Publication', 'Publish': 'Publier',
    'New alert': 'Nouvelle alerte', 'New subscription': 'Nouvel abonnement', 'New embed': 'Nouvelle intégration', 'Test': 'Tester', 'Mute ▾': 'Mettre en sourdine ▾',
    'Re-arm': 'Réarmer', 'Run now': 'Exécuter maintenant', 'Rotate key': 'Renouveler la clé', 'Revoke': 'Révoquer', 'Mint device token': 'Créer un jeton d’appareil',
    'Revoke device': 'Révoquer l’appareil', 'Condition': 'Condition', 'Compared with': 'Comparé à', 'Fire': 'Déclencher', 'State now': 'État actuel',
    'Schedule': 'Planification', 'Repeat': 'Répéter', 'Time zone': 'Fuseau horaire', 'Channels': 'Canaux', 'Channel': 'Canal', 'To': 'Vers', 'Format': 'Format',
    'In-app': 'Dans l’application', 'Email': 'Courriel', 'Webhook (signed)': 'Webhook (signé)', 'Save alert': 'Enregistrer l’alerte', 'Save embed': 'Enregistrer l’intégration',
    'Alert: Revenue below target': 'Alerte : Revenue below target', 'Embed: Sales overview': 'Intégration : Sales overview', 'History ': 'Historique',
    'Usage': 'Utilisation', 'Preview': 'Aperçu', 'Kind ': 'Type', 'State': 'État', 'On': 'Sur', 'Last': 'Dernier', 'Today': 'Aujourd’hui', 'Key slots': 'Emplacements de clé',
    'Signing key': 'Clé de signature', 'Slot': 'Emplacement', 'Retire': 'Retirer', 'Rotate': 'Renouveler', 'Parameter': 'Paramètre', 'Mode': 'Mode', 'Value': 'Valeur',
    'Theme': 'Thème', 'Token lifetime': 'Durée du jeton', 'Downloads': 'Téléchargements', 'Item': 'Élément', 'Where it may be shown': 'Où il peut être affiché',
    'Allowed origins (exact)': 'Origines autorisées (exactes)', 'Dashboard server': 'Serveur de tableaux de bord', 'Device token': 'Jeton d’appareil',
    'enabled': 'activée', 'enabled (reviewed by a manager)': 'activée (vérifiée par un gestionnaire)', 'published': 'publié', 'off': 'désactivé',
    'auto ▾': 'auto ▾', 'locked ▾': 'verrouillé ▾', 'editable ▾': 'modifiable ▾', 'hidden ▾': 'masqué ▾', 'CSV ▾': 'CSV ▾', 'weekdays ▾': 'jours ouvrés ▾',
    'on transition (edge) ▾': 'à la transition (front) ▾', 'or every evaluation': 'ou à chaque évaluation', 'constant 100,000 ▾': 'constante 100 000 ▾',
    'sum of revenue ▾': 'somme de revenue ▾', 'Is': 'Est', 'Value ': 'Valeur', 'minimum 30 s': 'minimum 30 s', 'ok · last checked 08:00': 'ok · dernière vérification 08:00',
    'paused: credential expired': 'suspendu : identifiants expirés', 'delegation expired: paused': 'délégation expirée : suspendu', 'breach': 'dépassement', 'ok': 'ok',
    'previous (accepts until retired)': 'précédente (acceptée jusqu’au retrait)', 'active': 'active', 'active, previous': 'active, précédente',
    'expires 2027-01-15': 'expire le 15/01/2027', 'last seen 09:41': 'vue à 09:41', 'host not on the allow-list': 'hôte absent de la liste autorisée',
    'finance@example.org (allow-listed)': 'finance@example.org (liste autorisée)', 'in-app, email': 'application, courriel', 'in-app, webhook': 'application, webhook',
    'email': 'courriel', 'email (PDF)': 'courriel (PDF)', 'hourly': 'toutes les heures', 'every 15 min': 'toutes les 15 min', 'daily 06:00': 'tous les jours 06:00',
    'Mon 07:30': 'lun. 07:30', 'weekdays 08:00 Europe/Paris': 'jours ouvrés 08:00 Europe/Paris', 'Firebird event': 'événement Firebird',
    'fixed filter: Region = North': 'filtre fixe : Region = North', '412 views · 0 errors': '412 affichages · 0 erreur', '3 devices': '3 appareils',
    'claim region': 'revendication region', 'claim cost_centre': 'revendication cost_centre',
    'needs the server switch, the embed and the display policy': 'exige l’interrupteur serveur, l’intégration et la politique de l’affichage',
    '3 delivery items': '3 éléments de diffusion', '1 in breach': '1 en dépassement', '1 paused': '1 suspendu', '1 embed': '1 intégration', 'no public links': 'aucun lien public',
    'Outward effects: off until switched on': 'Effets externes : désactivés jusqu’à activation',
    'Approving a job switches on nothing outward. Each alert, subscription, embed and publication is its own reviewed switch. Delivery is at most once; an unknown outcome is recorded, not retried.':
        'Approuver une tâche n’active rien vers l’extérieur. Chaque alerte, abonnement, intégration et publication est son propre interrupteur vérifié. La diffusion a lieu au plus une fois ; un résultat inconnu est consigné, sans nouvel essai.',
    'No public links in the alpha: embeds use signed, short-lived tokens only; a dashboard server device can only narrow the view with fixed filters. Server mode only for embeds.':
        'Pas de liens publics en alpha : les intégrations n’utilisent que des jetons signés à courte durée ; un appareil du serveur de tableaux de bord ne peut que restreindre la vue avec des filtres fixes. Mode serveur uniquement pour les intégrations.',
    'Test evaluate checks the condition and shows what would be sent; nothing is sent. The message shows at most 5 rows.':
        'Tester l’évaluation vérifie la condition et montre ce qui serait envoyé ; rien n’est envoyé. Le message montre au plus 5 lignes.',
    'The secret is shown once when a key is created. Runs use the owner’s delegated credentials; if the owner loses manage access the embed turns itself off.':
        'Le secret n’est affiché qu’une fois, à la création d’une clé. Les exécutions utilisent les identifiants délégués du propriétaire ; s’il perd l’accès de gestion, l’intégration se désactive d’elle-même.',
    # share
    'People': 'Personnes', 'Audit': 'Audit', 'Close': 'Fermer', 'Done': 'Terminé', 'Who': 'Qui', 'Role': 'Rôle', 'User': 'Utilisateur', 'Level': 'Niveau',
    'From': 'Depuis', 'Inheritance': 'Héritage', 'Add': 'Ajouter', 'Ownership and history': 'Propriété et historique', 'Transfer ownership to': 'Transférer la propriété à',
    'choose a user ▾': 'choisir un utilisateur ▾', 'Type the job name to confirm.': 'Saisissez le nom de la tâche pour confirmer.',
    'Share: Sales analysis': 'Partager : Sales analysis', 'search users and roles you share a role with…': 'rechercher des utilisateurs et rôles avec lesquels vous partagez un rôle…',
    '◉ From collection “Regional sales”  ○ This item only': '◉ Depuis la collection « Regional sales »  ○ Cet élément seulement',
    'grant, change, remove, ownership: 14 entries': 'octroi, changement, retrait, propriété : 14 entrées', 'view': 'lecture', 'edit': 'modification', 'manage': 'gestion',
    'view ▾': 'lecture ▾', 'edit ▾': 'modification ▾', 'manage (owner)': 'gestion (propriétaire)', 'owner': 'propriétaire', 'collection': 'collection', 'direct': 'directe',
    'project': 'projet', 'by project role': 'selon le rôle dans le projet', 'Levels:': 'Niveaux :', 'opens and runs (SQL redacted);': 'ouvre et exécute (SQL masqué) ;',
    'changes;': 'modifie ;', 'also shares, deletes and switches on outward effects.': 'partage aussi, supprime et active les effets externes.',
    'Project “Regional sales” members': 'Membres du projet « Regional sales »', '3 people': '3 personnes',
    'Shared content runs with the runner’s own connection and credentials. A card without access shows “no access”. Row and column security waits for SBsql.':
        'Le contenu partagé s’exécute avec la connexion et les identifiants de l’exécutant. Une carte sans accès affiche « aucun accès ». La sécurité des lignes et colonnes attend SBsql.',
    # monitor
    'Monitor': 'Surveillance', 'Refresh': 'Actualiser', 'Refresh state': 'État des actualisations', 'Retry': 'Réessayer', 'Schedules': 'Planifications', 'Queue': 'File',
    'Pause': 'Suspendre', 'Resume': 'Reprendre', 'Delivery': 'Diffusion', 'Failures': 'Échecs', 'Notifications': 'Notifications', 'Allowance': 'Quota', 'Results': 'Résultats',
    'Refreshes': 'Actualisations', 'Failed': 'Échecs', 'Deliveries': 'Diffusions', 'Devices online': 'Appareils en ligne', 'Delivery failures': 'Échecs de diffusion',
    'Last 24 h ▾': '24 dernières h ▾', 'Mine ▾': 'Les miens ▾', 'When': 'Quand', 'Reason': 'Raison', 'Trigger': 'Déclencheur', 'Datasource': 'Source de données',
    'Trash (256 MB)': 'Corbeille (256 Mo)', 'Result sets (256 MB)': 'Jeux de résultats (256 Mo)', 'Refresh state ': 'État',
    'current · 300 rows': 'à jour · 300 lignes', 'stale since 06:00 (connection closed)': 'périmée depuis 06:00 (connexion fermée)', '2 failures': '2 échecs', '1 stale': '1 périmée',
    'Today ': 'Aujourd’hui',
    'At': 'À', 'Engine: PostgreSQL 18.3': 'Moteur : PostgreSQL 18.3', 'Search: sales': 'Recherche : sales', 'Stage 2: region_totals': 'Étape 2 : region_totals',
    'Windows (stage 3: ranked)': 'Fenêtres (étape 3 : ranked)', 'last 30 days': '30 derniers jours',
    'Sales analysis / Deliver': 'Sales analysis / Diffuser', 'Sales analysis / Deliver / Embeds and publication': 'Sales analysis / Diffuser / Intégrations et publication',
    'Sales analysis / Revenue by region / Query': 'Sales analysis / Revenue by region / Requête',
    'Sales analysis / Revenue by region / Query / Windows': 'Sales analysis / Revenue by region / Requête / Fenêtres',
    'Sales analysis / Sales overview / Design': 'Sales analysis / Sales overview / Conception',
}

FRAGMENTS = {}
