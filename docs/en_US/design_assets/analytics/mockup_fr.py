"""French interface strings for the BI mockups (language-switch review; ANALYTICS_JOB_MODEL 11b, N12).

EXACT maps a whole text node (or tooltip) to its translation; FRAGMENTS maps a phrase found inside a longer text node.
Only interface text is translated. Fixture data (job, collection, connection, table and column names, user names) is
author or database content and is never translated, as in the application. Numbers and dates are shown in the
French locale to check width. Licence: PostgreSQL Licence.
"""

EXACT = {
    # shell, menus, status
    'Applications': 'Applications', 'Window': 'Fenêtre', 'Help': 'Aide', 'Library': 'Bibliothèque', 'Edit': 'Édition',
    'View': 'Affichage', 'Query': 'Requête', 'Share': 'Partage', 'Light': 'Clair', 'Dark': 'Sombre', 'Settings': 'Paramètres',
    'MOCKUP': 'MAQUETTE', 'Job Navigator': 'Navigateur des tâches', 'Analytics Library': 'Bibliothèque Analytics', 'Properties': 'Propriétés',
    'Analytics #1': 'Analytics n° 1',
    # navigator
    'Favourites': 'Favoris', 'Recent': 'Récents', 'Collections': 'Collections', 'Personal': 'Personnel', 'Shared': 'Partagé',
    'Models': 'Modèles', 'Metrics': 'Mesures', 'Data Sources': 'Sources de données', 'Trash': 'Corbeille',
    'My jobs': 'Mes tâches', 'This job': 'Cette tâche', 'Private local': 'Privé local', 'Private common': 'Privé commun',
    'Private shared': 'Privé partagé', 'Public common': 'Public commun', 'Connections': 'Connexions',
    'DataSources': 'Sources de données', 'Displays': 'Affichages', 'Shared (Our analytics)': 'Partagé (Nos analyses)',
    # statuses
    'WIP': 'EN COURS', 'DRAFT': 'BROUILLON', 'PENDING': 'EN ATTENTE', 'APPROVED': 'APPROUVÉ', 'DEPRECATED': 'OBSOLÈTE',
    'Dashboard': 'Tableau de bord', 'Question': 'Question', 'Model': 'Modèle', 'Metric': 'Mesure',
    # library list and filters
    'Name': 'Nom', 'Type': 'Type', 'Collection': 'Collection', 'Owner': 'Propriétaire', 'Owners': 'Propriétaires',
    'Version': 'Version', 'Last edited': 'Dernière modification', 'Job': 'Tâche', 'Status': 'Statut', 'Project': 'Projet',
    'Tags': 'Étiquettes', 'Certified': 'Certifié', 'Used by': 'Utilisé par', 'Description': 'Description',
    'Dashboards ✕': 'Tableaux de bord ✕', 'Owner: any': 'Propriétaire : tous', 'Tag': 'Étiquette', 'Type: all': 'Type : tous',
    'Status: any': 'Statut : tous', 'Project: any': 'Projet : tous', 'Owner: me': 'Propriétaire : moi',
    'Certified by Finance · 2026-11-20': 'Certifié par Finance · 2026-11-20',
    'Sort: Last edited': 'Tri : dernière modification', 'Filter: Dashboards': 'Filtre : tableaux de bord', 'Trash: 2': 'Corbeille : 2',
    '24 items · 3 selected': '24 éléments · 3 sélectionnés', 'Dashboard · v12 · Accepted': 'Tableau de bord · v12 · Accepté',
    '2 subscriptions · 1 publication · 0 alerts': '2 abonnements · 1 publication · 0 alerte',
    '12 · Accepted': '12 · Accepté', '7 · Draft': '7 · Brouillon', '3 · Accepted': '3 · Accepté', '5 · In review': '5 · En révision',
    '4 · Accepted': '4 · Accepté', '2 · Accepted': '2 · Accepté', '2 · Draft': '2 · Brouillon',
    # ribbon tabs, groups, buttons (tooltips)
    'Job': 'Tâche', 'DataSource': 'Source de données', 'Display': 'Affichage', 'Create': 'Créer', 'Open': 'Ouvrir',
    'Organise': 'Organiser', 'Exchange': 'Échange', 'Run': 'Exécuter', 'Cache': 'Cache', 'Combine': 'Combiner',
    'Where it lives': 'Emplacement', 'New ▾': 'Nouveau ▾', 'New collection': 'Nouvelle collection', 'New job': 'Nouvelle tâche',
    'Open in new tab': 'Ouvrir dans un nouvel onglet', 'Move to...': 'Déplacer vers…', 'Duplicate': 'Dupliquer',
    'Pin': 'Épingler', 'Bookmark': 'Marque-page', 'Tags...': 'Étiquettes…', 'Move to trash': 'Mettre à la corbeille',
    'Restore': 'Restaurer', 'Delete permanently': 'Supprimer définitivement', 'Import...': 'Importer…', 'Export...': 'Exporter…',
    'Import': 'Importer', 'Export': 'Exporter', 'Move status ▾': 'Changer le statut ▾', 'New revision': 'Nouvelle révision',
    'Send back': 'Renvoyer', 'Move to type ▾': 'Changer de type ▾', 'Attach to project': 'Rattacher à un projet', 'Git…': 'Git…',
    'Refresh caches': 'Actualiser les caches', 'Run as…': 'Exécuter en tant que…', 'Choose open connections…': 'Choisir parmi les connexions ouvertes…',
    'Test': 'Tester', 'Open in Data Navigator': 'Ouvrir dans le navigateur de données', 'Remove': 'Retirer',
    'New datasource…': 'Nouvelle source de données…', 'Edit…': 'Modifier…', 'Preview': 'Aperçu', 'Refresh now': 'Actualiser maintenant',
    'Cache options…': 'Options du cache…', 'Clear cache': 'Vider le cache', 'Join builder…': 'Assistant de jointure…',
    'Kafka source…': 'Source Kafka…', 'New display': 'Nouvel affichage', 'Open designer': 'Ouvrir le concepteur', 'Delete': 'Supprimer',
    'Refresh': 'Actualiser', 'Join builder': 'Assistant de jointure',
    # job properties and status dialog
    'Job properties': 'Propriétés de la tâche', 'Private local ▾': 'Privé local ▾', 'Project setting (override: none)': 'Paramètre du projet (surcharge : aucune)',
    'Run as': 'Exécuter en tant que', 'Current user ▾': 'Utilisateur courant ▾', 'Git': 'Git',
    'Job status: Sales overview': 'Statut de la tâche : Sales overview', 'Current status': 'Statut actuel', 'Move to': 'Passer à',
    'Move to PENDING': 'Passer à EN ATTENTE', 'PENDING ▾': 'EN ATTENTE ▾', 'Comment': 'Commentaire', 'Cancel': 'Annuler',
    'Checks before PENDING': 'Vérifications avant EN ATTENTE', 'Check': 'Vérification', 'Result': 'Résultat', 'After APPROVED': 'Après APPROUVÉ',
    'Every display resolves to a datasource': 'Chaque affichage correspond à une source de données',
    'Cached datasources have a refresh rule': 'Les sources en cache ont une règle d’actualisation',
    'No credentials in the job file': 'Aucun identifiant dans le fichier de la tâche',
    'Filter “Product” mapped to every card': 'Le filtre « Product » est associé à chaque carte',
    'passed': 'réussi', 'warning: 3 cards unmapped': 'avertissement : 3 cartes non associées',
    'Ready for finance review': 'Prête pour la révision financière', 'Regional sales': 'Regional sales',
    'Allowed by the Common Store policy for your role.': 'Autorisé par la politique du magasin commun pour votre rôle.',
    'Kept in git history with the change.': 'Conservé dans l’historique git avec la modification.',
    'Deprecate approved job (project record)': 'Rendre obsolète une tâche approuvée (enregistrement du projet)', 'Deprecate': 'Rendre obsolète',
    'Status in the project': 'Statut dans le projet', 'Reason': 'Motif', 'Replaced by revision 2': 'Remplacée par la révision 2',
    'What happens to it': 'Ce qu’il advient d’elle', '(revision 2, APPROVED) ▾': '(révision 2, APPROUVÉE) ▾', 'Replaced by': 'Remplacée par',
    '○ Archive': '○ Archiver', '◉ Replaced by': '◉ Remplacée par',
    'Job list behind the dialog.': 'Liste des tâches derrière la boîte de dialogue.',
    'Project components behind the dialog.': 'Composants du projet derrière la boîte de dialogue.', 'Project: Company': 'Projet : Company',
    'Project: Regional sales': 'Projet : Regional sales', 'Regional sales ▾': 'Regional sales ▾',
    'My jobs / Private local': 'Mes tâches / Privé local', 'Shared / Sales': 'Partagé / Sales',
    # connections dialog
    'Connections for this job': 'Connexions de cette tâche', 'Use selected': 'Utiliser la sélection', 'Connection': 'Connexion', 'Engine': 'Moteur',
    'State': 'État', 'Default account': 'Compte par défaut', 'Opened in': 'Ouvert dans', 'open': 'ouverte', 'not connected': 'non connectée',
    'Data Navigator #1': 'Navigateur de données n° 1', 'Data Navigator #2': 'Navigateur de données n° 2',
    'Connection list behind the dialog.': 'Liste des connexions derrière la boîte de dialogue.',
    # datasource dialog
    'Datasource: orders': 'Source de données : orders', 'Save datasource': 'Enregistrer la source de données',
    'Source': 'Source', 'Columns': 'Colonnes', 'Filter & sort': 'Filtre et tri', 'Account': 'Compte', 'Mode & cache': 'Mode et cache',
    'Security': 'Sécurité', 'Database': 'Base de données', 'Object type': 'Type d’objet', 'Object': 'Objet',
    'Name in this job': 'Nom dans cette tâche', 'Preview (first 5 rows, read-only)': 'Aperçu (5 premières lignes, lecture seule)',
    'Displays and joins refer to this name.': 'Les affichages et les jointures utilisent ce nom.',
    'Browse tables, views and procedures of the connection.': 'Parcourir les tables, vues et procédures de la connexion.',
    '◉ Table  ○ View  ○ Selectable procedure': '◉ Table  ○ Vue  ○ Procédure sélectionnable',
    'public.orders (table)': 'public.orders (table)', 'OPEN_WORK_ORDERS (view)': 'OPEN_WORK_ORDERS (vue)', 'CUSTOMERS (table)': 'CUSTOMERS (table)',
    'targets (table)': 'targets (table)', 'Mode': 'Mode', 'Sharing': 'Partage', 'Last refresh': 'Dernière actualisation', 'Rows': 'Lignes',
    'cached': 'en cache', 'live': 'en direct', 'current': 'à jour', 'queried on use': 'interrogée à l’usage', 'n/a': 's.o.',
    'stale since 08:00': 'périmée depuis 08:00', 'DataSources': 'Sources de données',
    'Remote filter before the copy': 'Filtre distant avant la copie', 'First pull limit': 'Limite de la première extraction',
    'Retention and size': 'Conservation et taille', 'Keep rows for': 'Conserver les lignes', 'Maximum size': 'Taille maximale',
    'At the limit': 'À la limite', 'Drop oldest ▾': 'Supprimer les plus anciennes ▾', 'History': 'Historique',
    'Keep 7 snapshots ▾': 'Conserver 7 instantanés ▾', 'Keep snapshots for': 'Conserver les instantanés', 'Stale after': 'Périmé après',
    '400 days ▾': '400 jours ▾', '30 days ▾': '30 jours ▾', '6 hours ▾': '6 heures ▾', '7 days ▾': '7 jours ▾',
    '500,000 rows': '500 000 lignes', '2,000,000 rows / 1.5 GB': '2 000 000 lignes / 1,5 Go', 'Local structure': 'Structure locale',
    'Remote column': 'Colonne distante', 'Type here': 'Type ici', 'Note': 'Remarque',
    'time zone dropped: choose UTC or keep as text': 'fuseau horaire perdu : choisir UTC ou conserver en texte',
    'When the remote table changes shape': 'Quand la table distante change de forme', 'Stop and ask ▾': 'Arrêter et demander ▾',
    'Protection': 'Protection', '☑ Encrypt cached data at rest   ☑ Never cache redacted columns': '☑ Chiffrer les données en cache au repos   ☑ Ne jamais mettre en cache les colonnes masquées',
    'Then continue in the background.': 'Puis continuer en arrière-plan.', 'Full snapshots; also limited by age.': 'Instantanés complets ; également limités par l’âge.',
    'Displays show a stale marker after this age.': 'Les affichages montrent un marqueur « périmé » après cet âge.',
    'A shared cache is identified by connection, object, columns and filter.': 'Un cache partagé est identifié par la connexion, l’objet, les colonnes et le filtre.',
    'Filter and sort run on the remote engine, so only needed rows are pulled.': 'Le filtre et le tri s’exécutent sur le moteur distant : seules les lignes utiles sont extraites.',
    'The local table is created from the remote metadata. A lossy mapping needs an explicit choice.': 'La table locale est créée à partir des métadonnées distantes. Une conversion avec perte exige un choix explicite.',
    'The preview runs on the remote engine with the account chosen on the Account tab. Procedure parameters are entered on the Filter & sort tab.': 'L’aperçu s’exécute sur le moteur distant avec le compte choisi dans l’onglet Compte. Les paramètres de procédure se saisissent dans l’onglet Filtre et tri.',
    '○ Live (query the remote engine on use)  ◉ Cached (copy into the local Analytics database)  ○ Local (cache-only table, editable)': '○ Direct (interroger le moteur distant à l’usage)  ◉ En cache (copie dans la base Analytics locale)  ○ Local (table de cache seul, modifiable)',
    '◉ Private to this job  ○ Shareable with other jobs': '◉ Privé à cette tâche  ○ Partageable avec d’autres tâches',
    # refresh
    'Trigger': 'Déclencheur', 'Setting': 'Réglage', 'Interval': 'Intervalle', 'Schedule': 'Planification', 'Server event': 'Événement serveur',
    'Kafka topic': 'Sujet Kafka', 'Manual': 'Manuel', '(beta)': '(bêta)', 'not available': 'non disponible', 'listening': 'à l’écoute',
    'every 15 minutes': 'toutes les 15 minutes', 'next 09:57': 'prochaine 09:57', 'next Tue 06:00': 'prochaine mar. 06:00',
    'weekdays 06:00, time zone Toronto': 'jours ouvrés 06:00, fuseau Toronto', 'Refresh method': 'Méthode d’actualisation',
    '◉ Replace all rows  ○ Add and update by key (key: order_id, column: updated_at)': '◉ Remplacer toutes les lignes  ○ Ajouter et mettre à jour par clé (clé : order_id, colonne : updated_at)',
    'When a refresh fails': 'En cas d’échec d’actualisation', 'Keep the last good copy, show stale, retry 3 times, back off 5 min ▾': 'Garder la dernière bonne copie, signaler périmée, réessayer 3 fois, attendre 5 min ▾',
    'Pause while the connection is closed': 'Suspendre tant que la connexion est fermée', 'Alert after': 'Alerter après', '3 failed refreshes ▾': '3 échecs d’actualisation ▾',
    'ORDERS_CHANGED (raised by server-side code on pg-prod)': 'ORDERS_CHANGED (levé par du code serveur sur pg-prod)',
    # account / security
    'Run as': 'Exécuter en tant que', '◉ Current user: the account of whoever opens the job': '◉ Utilisateur courant : le compte de la personne qui ouvre la tâche',
    '○ As user (service account):': '○ En tant qu’utilisateur (compte de service) :', 'Account (pre-filled from the connection)': 'Compte (prérempli depuis la connexion)',
    'Credentials': 'Identifiants', 'Saved in the vault for this connection  [Change…]': 'Enregistrés dans le coffre pour cette connexion  [Modifier…]',
    'Row and column security (Domain level)': 'Sécurité des lignes et des colonnes (niveau domaine)', 'Rule': 'Règle', 'Applies to': 'S’applique à',
    'Expression': 'Expression', 'Where enforced': 'Appliquée par', 'Region rows': 'Lignes par région', 'Hide amount': 'Masquer le montant',
    'role Sales': 'rôle Sales', 'role Interns': 'rôle Interns', 'column amount': 'colonne amount', 'engine (SBsql) / cache (local)': 'moteur (SBsql) / cache (local)',
    'cache (local)': 'cache (local)',
    # kafka
    'Kafka datasource': 'Source de données Kafka', 'Topic': 'Sujet', 'Consumer group': 'Groupe de consommateurs', 'Start from': 'Démarrer à partir de',
    'Latest ▾  (Earliest · From time…)': 'Dernier ▾  (Plus ancien · À partir de l’heure…)', 'Key format': 'Format de la clé', 'Value format': 'Format de la valeur',
    'JSON ▾  (Avro · Protobuf · Text)': 'JSON ▾  (Avro · Protobuf · Texte)', 'Text ▾': 'Texte ▾', 'Schema': 'Schéma',
    'Message fields to columns': 'Champs du message vers colonnes', 'Message field': 'Champ du message', 'Column': 'Colonne',
    'Keep messages for': 'Conserver les messages', 'Warn when lag exceeds': 'Avertir quand le retard dépasse', '10,000 messages': '10 000 messages',
    '1,000,000 rows': '1 000 000 lignes', 'Forms for review in the alpha. Receiving messages is a beta feature.': 'Formulaires à examiner dans l’alpha. La réception des messages est une fonction bêta.',
    'Indicators shown on the datasource: lag, last message time, messages per minute, last error.': 'Indicateurs affichés sur la source : retard, heure du dernier message, messages par minute, dernière erreur.',
    # join builder
    'Left': 'Gauche', 'Right': 'Droite', 'Join type': 'Type de jointure', 'On': 'Sur', 'Cardinality': 'Cardinalité', 'many to one (safe) ▾': 'plusieurs à un (sûr) ▾',
    'Output columns': 'Colonnes de sortie', 'From': 'Depuis', 'Local query (FirebirdSQL)': 'Requête locale (FirebirdSQL)', 'Result is': 'Le résultat est',
    '◉ A new datasource “orders_vs_targets” (local)  ○ Used only by one display': '◉ Une nouvelle source « orders_vs_targets » (locale)  ○ Utilisé par un seul affichage',
    'cache current for both inputs': 'cache à jour pour les deux entrées', 'Create datasource': 'Créer la source de données',
    'A join across connections runs on the local cache. Every input must be cached; a live input is shown as an error.': 'Une jointure entre connexions s’exécute sur le cache local. Chaque entrée doit être en cache ; une entrée en direct est signalée comme erreur.',
    'Generated from the join builder. SBsql in the beta changes this text only slightly.': 'Générée par l’assistant de jointure. SBsql dans la bêta ne change ce texte que légèrement.',
    'LEFT ▾': 'GAUCHE ▾',
    # captions
    'Owner: me': 'Propriétaire : moi', 'yesterday 23:00': 'hier 23:00', '(file)': '(fichier)',
}

FRAGMENTS = {
    'Jobs are grouped by type in the navigator: Private local, Private common, Private shared, Public common. DEPRECATED is kept in the project, with a pointer to the replacement or to the archive; it is not part of the job file.':
        'Les tâches sont regroupées par type dans le navigateur : Privé local, Privé commun, Privé partagé, Public commun. OBSOLÈTE est conservé dans le projet, avec un renvoi vers le remplacement ou l’archive ; il ne fait pas partie du fichier de la tâche.',
    'WIP: partly implemented. DRAFT: implemented far enough to share. PENDING: in review; may be sent back to DRAFT. APPROVED: ready for use and production; frozen.':
        'EN COURS : partiellement réalisée. BROUILLON : assez avancée pour être partagée. EN ATTENTE : en révision ; peut être renvoyée en BROUILLON. APPROUVÉ : prête pour l’usage et la production ; figée.',
    'An approved job cannot be edited. Use': 'Une tâche approuvée ne peut pas être modifiée. Utilisez',
    'to make a copy that goes through WIP, DRAFT, PENDING and APPROVED again. When the revision is approved, the project marks the old job':
        'pour en faire une copie qui repasse par EN COURS, BROUILLON, EN ATTENTE et APPROUVÉ. Quand la révision est approuvée, le projet marque l’ancienne tâche',
    'and records either its replacement or Archive.': 'et enregistre soit son remplacement, soit l’archivage.',
    'The project stores this status and the pointer. The job’s SBN keeps only its current display status; git holds its history, which was frozen when it was approved.':
        'Le projet conserve ce statut et le renvoi. Le SBN de la tâche ne garde que son statut d’affichage courant ; git conserve son historique, figé à l’approbation.',
    'Only connections currently open in a Data Navigator are listed. Choosing one saves its settings in the configuration store (the account, database and engine); passwords stay in the vault.':
        'Seules les connexions actuellement ouvertes dans un navigateur de données sont listées. En choisir une enregistre ses réglages dans le magasin de configuration (compte, base de données et moteur) ; les mots de passe restent dans le coffre.',
    'A job opened later with a connection that is not open shows it as': 'Une tâche ouverte plus tard avec une connexion non ouverte l’affiche comme',
    'and offers to open it; it never runs on another connection.': 'et propose de l’ouvrir ; elle ne s’exécute jamais sur une autre connexion.',
    'A cached datasource refreshes when any of these happens. Refresh runs while ScratchBird Studio is open in the alpha.':
        'Une source en cache s’actualise quand l’un de ces événements survient. Dans l’alpha, l’actualisation s’exécute tant que ScratchBird Studio est ouvert.',
    'Event names come from the engine: Firebird events now, SBsql events in the beta. A server-published event is raised by code on the server; ScratchBird Studio only listens.':
        'Les noms d’événements viennent du moteur : événements Firebird aujourd’hui, événements SBsql dans la bêta. Un événement publié par le serveur est levé par du code serveur ; ScratchBird Studio ne fait qu’écouter.',
    'Available only on an APPROVED job attached to an approved project. Service accounts are registered by an administrator and hold their own credentials.':
        'Disponible uniquement pour une tâche APPROUVÉE rattachée à un projet approuvé. Les comptes de service sont enregistrés par un administrateur et possèdent leurs propres identifiants.',
    'Rules are policy, held outside the job file and referenced by name. On a cached datasource the rule is applied locally when a viewer reads the cache; engines with their own row and column security apply it on the remote query.':
        'Les règles relèvent de la politique, sont conservées hors du fichier de la tâche et référencées par nom. Sur une source en cache, la règle s’applique localement quand un lecteur lit le cache ; les moteurs dotés de leur propre sécurité des lignes et colonnes l’appliquent sur la requête distante.',
    'Drag an item onto a collection in the navigator to move it. Press Enter to open, Ctrl+Enter to open in a new tab.':
        'Faites glisser un élément sur une collection du navigateur pour le déplacer. Entrée pour ouvrir, Ctrl+Entrée pour ouvrir dans un nouvel onglet.',
    'MOCKUP · fixture data ·': 'MAQUETTE · données fictives ·',
    'Connections dialog: choose among the open connections': 'Boîte de dialogue Connexions : choisir parmi les connexions ouvertes',
    'Cross-connection join builder, run locally on the cache': 'Assistant de jointure entre connexions, exécuté localement sur le cache',
    'Datasource dialog, Account and Security tabs: current user or service account, row and column rules': 'Boîte de dialogue Source de données, onglets Compte et Sécurité : utilisateur courant ou compte de service, règles de lignes et colonnes',
    'Datasource dialog, Mode & cache tab': 'Boîte de dialogue Source de données, onglet Mode et cache',
    'Datasource dialog, Refresh tab: interval, schedule, server event, Kafka, manual': 'Boîte de dialogue Source de données, onglet Actualisation : intervalle, planification, événement serveur, Kafka, manuel',
    'Datasource dialog, Source tab': 'Boîte de dialogue Source de données, onglet Source',
    'Deprecate: stored in the project, with a pointer to the replacement or Archive': 'Obsolescence : enregistrée dans le projet, avec renvoi vers le remplacement ou l’archive',
    'Job library grouped by type, with status and project': 'Bibliothèque des tâches regroupée par type, avec statut et projet',
    'Kafka datasource form': 'Formulaire de source de données Kafka',
    'Status dialog: move, checks, revision rule': 'Boîte de dialogue de statut : changement, vérifications, règle de révision',
    'The same screen in the dark tone': 'Le même écran en ton sombre',
    'Library surface, Library tab': 'Surface Bibliothèque, onglet Bibliothèque',
    'last refresh': 'dernière actualisation', ' connections': ' connexions', ' datasources': ' sources de données',
    ' (beta)': ' (bêta)',
}

# Analytics module mockups (pages 24 to 31); existing entries win
from mockup_fr_analytics import EXACT as _AE, FRAGMENTS as _AF  # noqa: E402
for _k, _v in _AE.items():
    EXACT.setdefault(_k, _v)
for _k, _v in _AF.items():
    FRAGMENTS.setdefault(_k, _v)
