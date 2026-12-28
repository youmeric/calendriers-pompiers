# Calendriers des pompiers — Courzieu & Brussieu

Site web pour organiser la distribution des calendriers des sapeurs-pompiers
sur Courzieu et Brussieu (69690).

- **Page admin (`/admin`)**, protégée par mot de passe : vous créez vous-même
  les secteurs, vous les nommez et leur donnez une couleur.
- **Comptes et rôles** (onglet « Comptes & journal ») : en plus du compte
  principal (mot de passe `ADMIN_PASSWORD` du fichier `.env`, tous les droits,
  connexion avec l'identifiant vide), chacun peut avoir **son compte**
  (identifiant + mot de passe) avec un **rôle** qui donne des droits :
  *Secteurs*, *Équipes*, *Suivi*, *Dons et caisse*, *Réglages*, *Journal*,
  *Comptes*. Rôles prêts à l'emploi : **Administrateur** (tout),
  **Trésorier** (dons, caisse, export, bilan de l'année, journal), **Chef de
  tournée** (secteurs, équipes, suivi) ; on peut en créer d'autres et cocher
  leurs droits (effet immédiat). Chacun ne voit que les onglets et les blocs
  permis ; le serveur refuse le reste. Désactiver un compte ou changer son mot
  de passe coupe ses sessions ; chacun peut changer son propre mot de passe
  (clic sur son nom en haut). Mots de passe chiffrés (PBKDF2).
- **Journal des modifications** (même onglet) : qui a fait quoi et quand —
  statuts des maisons, dons (ajout, paiement validé/refusé, suppression, avec
  qui l'avait saisi), remises de caisse et confirmations, équipes, personnes et
  codes, envois WhatsApp, secteurs et adresses, signalements, notes,
  réglages (avant → après), comptes et rôles, connexions (y compris les
  mots de passe faux). Depuis l'admin ou le terrain, avec filtres (type
  d'action, personne), recherche et export Excel.
  - **Par hameaux** (le plus simple) : en cliquant une maison, tout son hameau
    entre dans le secteur (et sort de l'autre secteur s'il y était) ; recliquer
    le retire. Un secteur peut ainsi être en plusieurs morceaux, ou avoir une
    enclave (hameau retiré au milieu).
  - **En dessinant** : les tracés **s'aimantent aux routes** OSM et aux bords
    des secteurs voisins.
  - L'outil **alerte** si un hameau est coupé (avec un bouton pour le remettre
    en entier d'un côté), si des adresses ne sont dans aucun secteur, ou si
    deux secteurs se chevauchent. Ces alertes **n'empêchent jamais
    d'enregistrer**.
  - **Exclure une adresse** (cimetière, bâtiment sans habitant…) : clic sur
    l'adresse → « Exclure ». Elle disparaît des comptes et du site public ;
    on peut la réintégrer.
  - **🛣 Recaler toutes les limites sur les routes** : redécoupe la commune en
    îlots délimités par les routes et la limite communale, et redessine chaque
    secteur avec ses îlots ; aucune maison ne change de secteur, et toute la
    commune se retrouve couverte (↶ pour annuler).
  - **✂ Couper** un secteur par une ligne (aimantée aux routes) et
    **fusionner** deux secteurs.
  - Les secteurs de **l'autre commune** sont affichés en pointillé (et
    aimantables) pour bien caler les limites à la frontière.
  - Une proposition automatique (4 secteurs équilibrés, bourg à pied depuis la
    mairie) peut servir de point de départ.
  - **Équilibre** : pour chaque secteur, nombre d'adresses, km de routes,
    temps estimé et écart à la moyenne (minutes par porte réglables).
  - **↶ / ↷** (Ctrl+Z / Ctrl+Y) pour annuler ou rétablir, et **versions** :
    chaque enregistrement garde une copie (30 dernières) qu'on peut recharger.
  - **Tournée des entreprises** : une seule tournée « E Entreprises » pour
    Courzieu et Brussieu ensemble, avec sa propre équipe, sa caisse et son suivi,
    qui ne contient que les adresses marquées entreprise (des deux communes). Onglet Secteurs : clic sur une adresse →
    « 🏢 Entreprise » (avec son nom), liste des entreprises, et « + Ajouter une
    entreprise absente de la carte ». Sur le terrain, une équipe peut signaler
    « C'est une entreprise » (ou cocher « entreprise » pour une maison manquante) ;
    l'admin la passe dans la tournée d'un clic depuis les signalements.
    Une entreprise retirée retourne d'elle-même dans le secteur dessiné où elle
    se trouve ; statut, note et dons suivent l'adresse dans les deux sens.
  - **Pourcentage d'avancement** (onglet « Réglages ») : au choix,
    maisons *passées* (faites + refus + absents à repasser, par défaut),
    *terminées* (faites + refus : un absent à repasser reste à faire) ou
    *faites* seulement. S'applique à l'appli des équipes, à l'aperçu du
    superviseur, à la carte en direct et au tableau de l'admin.
    Quand les absents ne sont pas comptés, le pourcentage provisoire (absents
    à repasser compris) et le nombre de maisons à repasser s'affichent à côté,
    en transparence.
  - **Modifier les secteurs en pleine tournée** : le statut d'une maison (fait,
    absent, refus, avec l'heure), sa note et ses logements la suivent dans son
    nouveau secteur. Les dons déjà reçus restent dans la caisse de l'équipe qui
    les a encaissés ; la nouvelle équipe les voit « reçu par C2 » pour
    information. Avant d'enregistrer, un avertissement liste les maisons déjà
    passées qui changent de secteur et les secteurs supprimés qui ont une équipe
    ou des dons (tout est aussi noté au journal). Un marquage fait hors réseau
    avant le changement (jusqu'à 7 jours), ou dans le quart d'heure qui suit
    (liste pas encore rafraîchie), reste accepté pour l'ancienne équipe.
    Préférez modifier le tracé plutôt que supprimer un secteur : la suppression
    retire son équipe.
  - **Suivi des maisons et dons** : désactivés par défaut (le site sert
    uniquement de plan) ; voir « Suivi, trésorerie et réglages » plus bas.
  - **Année de la tournée** : affichée dans le titre du site et sur les plans
    (« Tournée des calendriers 2027 »). Par défaut, l'année qui suit à partir
    de juillet ; à changer dans « Page publique » si besoin.
- **Aux couleurs de la caserne** : l'écusson des sapeurs-pompiers de Courzieu
  apparaît dans l'en-tête, sur la connexion admin, sur les plans imprimés et
  comme icône de l'application. Pour le remplacer, changer
  `frontend/img/logo-courzieu.png` (et les icônes de `frontend/icons/`).
- **Suivi, trésorerie et réglages (admin)** — tout est optionnel. Trois onglets :
  **Suivi** (carte en direct, avancement, signalements, tableau par secteur),
  **Trésorerie** (l'argent du terrain à la banque, voir plus bas) et **Réglages**
  (suivi, dons, reçus, SumUp, sauvegardes, RGPD, mentions légales) :
  - **Accès protégé** : chaque personne de l'onglet Équipes a un **code
    personnel** (bouton 🔑 : code, lien à envoyer par WhatsApp ou SMS, « changer
    le code » pour couper un accès). Sur son téléphone, elle ouvre le lien
    (`/equipe#acces=CODE`, ou saisit le code dans « Espace équipe ») et arrive
    dans l'**espace équipe** (voir plus bas), limité à **ses secteurs**. Sans
    code, personne ne voit les statuts ni les montants.
    10 codes faux d'affilée bloquent les essais pendant 10 minutes.
  - **📲 Envoyer les accès en masse** (onglet Équipes) : on coche les personnes
    (tous, jamais envoyé, responsables, l'équipe d'un secteur, ou à la main),
    on ajuste le message (`{prenom}`, `{code}`, `{lien}`, `{secteurs}`…, avec
    l'aperçu façon WhatsApp) et le site envoie chaque message **directement
    par le bot WhatsApp** (wppconnect, son `POST /send`), sans passer par n8n
    ni par le site de programmation. Un message toutes les 2 à 3 secondes,
    progression et ✓/✕ par personne ; l'envoi s'arrête de lui-même si le bot
    est déconnecté. La date du dernier envoi est gardée (📲 dans la liste) et
    s'efface quand on change le code. Réglage une fois pour toutes dans la même
    fenêtre → *Bot WhatsApp* : l'adresse du bot **vue depuis le serveur du
    site** (ex. `http://192.168.1.20:3000`, ou `http://host.docker.internal:3000`
    si le bot tourne sur la même machine) et, si le bot en demande une, une clé
    envoyée dans l'en-tête `X-API-Key`.
  - **Suivi des maisons** : ✓ fait / ⏳ absent / ✕ refus, partagé en direct
    entre les membres de l'équipe (actualisé chaque minute), fonctionne sans
    réseau (envoi au retour du réseau).
  - **Dons** : bouton € sur chaque maison, montant (raccourcis 5/10/15/20/30 €),
    espèces, chèque ou carte ; la maison passe « faite ». Chaque don garde qui
    l'a saisi. Les équipiers ne voient que leurs propres montants ; le
    **responsable du secteur** et l'admin voient tout et les totaux.
  - **Carte avec SumUp** (« Payment Switch » de SumUp) : « Payer par carte avec
    SumUp » ouvre l'appli SumUp avec le montant ; après le paiement, SumUp revient
    sur `/sumup-retour/…` qui valide le don (accepté / refusé). Il faut l'appli
    SumUp installée et connectée sur le téléphone, et une **clé d'affiliation**
    (me.sumup.com → Développeurs) à coller dans les réglages avec l'identifiant
    d'application associé. SumUp présente cette méthode comme ancienne (plus
    développée) mais toujours disponible ; sur iPhone, elle marche depuis Safari
    (pas toujours depuis l'appli installée sur l'écran d'accueil). Solution de
    secours toujours possible : encaisser dans l'appli SumUp puis « saisir à la
    main » (montant + n° de transaction). Les paiements restés sans réponse
    apparaissent « en attente » : le responsable ou l'admin les valide ou les
    annule.
  - **Bilan** : maisons faites, dons et totaux (espèces / chèques / carte) par
    secteur et au total, export de tous les dons (Excel). Les dons sont classés
    par année de tournée.
  - **💶 Trésorerie** (onglet « Trésorerie », droit *Dons et caisse*) : où est
    l'argent en un coup d'œil — encaissé, **encore chez les équipes**, **chez le
    trésorier (à déposer)**, **déposé en banque**, et la carte versée par SumUp.
    Les remises déclarées par les équipes sont **à confirmer** d'un clic (elles ne
    comptent dans la caisse du trésorier qu'une fois confirmées). **Déposer en
    banque** au fur et à mesure : date, espèces, chèques (nombre), bordereau ;
    « Tout ce qui est en caisse » pré-remplit le dépôt, et un dépôt plus gros que
    la caisse demande confirmation. Liste des dépôts avec le total, annulation
    d'un dépôt saisi par erreur (il reste visible, barré), et **mouvements de la
    caisse** (remises reçues, dons hors tournée, dépôts) avec ce qu'il restait en
    caisse après chacun.
  - **📮 Dons hors tournée** (onglet « Trésorerie », droit *Dons et caisse*) : don reçu
    après la tournée sans savoir où habite la personne, enveloppe déposée dans la
    boîte aux lettres de la caserne… Montant, moyen (n° de chèque), origine et
    précisions. Il entre au registre (numéroté) et dans tous les totaux (suivi,
    bilan de l'année, dossier comptable) ; l'argent étant déjà chez le trésorier,
    il compte comme « remis » dans la chaîne espèces / chèques. Une erreur se
    corrige par une annulation avec motif.
  - **💶 Argent en plus sur une tournée** : une équipe rapporte plus que les dons
    saisis sans savoir de quelle maison il vient. Le trésorier l'ajoute à la
    tournée (onglet « Trésorerie ») en disant s'il est encore chez l'équipe (il
    s'ajoute à sa caisse à remettre) ou déjà chez lui (remise confirmée d'office) ;
    le responsable du secteur peut aussi l'ajouter depuis la caisse de son appli
    (« ＋ Argent en plus »). Aucune maison n'est validée ; le don compte dans le
    total du secteur et entre au registre comme « Sans adresse (argent en plus) ».
  - **📚 Historique des tournées** (onglet « Suivi ») : chaque année, l'appli garde
    une **photo des tournées** (maisons de chaque tournée, responsable, équipe).
    Elle suit les changements tant que les équipes passent des maisons, puis ne
    bouge plus : redécouper les tournées pour l'année suivante ne change pas
    l'historique (« 📸 Reprendre la photo » pour l'année en cours si besoin).
    Le **bilan de l'année** se lit au choix sur les **tournées d'alors** ou sur
    les **tournées d'aujourd'hui** (chaque maison rangée dans la tournée où elle
    est maintenant : un quartier qui change de tournée apporte ses chiffres), avec
    un tableau **année par année** (dons, maisons faites, € par maison).
  - **🧾 Dossier comptable** (`/fiscal.html`, bouton dans « Trésorerie », droit
    *Dons et caisse*) — de quoi répondre à un contrôle :
    - **registre des dons inaltérable** : chaque don reçoit un **numéro d'ordre**
      par année (sans trou ni doublon), horodaté, avec le secteur, l'adresse, le
      moyen de paiement, la référence (**n° de chèque**, saisi sur le terrain, ou
      n° de transaction SumUp) et la personne qui l'a saisi. **Plus rien n'est
      effacé** : une erreur de saisie est *annulée* avec son motif (qui, quand,
      pourquoi) et reste au registre ; idem pour les remises et les dépôts ;
    - synthèse (total, espèces, chèques, carte, don moyen, maisons faites),
      **journal de caisse jour par jour** avec cumul et graphique, détail par
      secteur et par personne ;
    - **suivi des espèces et chèques** du terrain à la banque : encaissé → remis
      au trésorier (confirmé ou non) → **déposé en banque** (dépôts saisis par le
      trésorier, avec le n° de bordereau) → ce qui reste dehors, en rouge ; la
      carte à rapprocher du relevé SumUp ;
    - remises, dépôts, dons annulés et paiements refusés, registre complet ;
      en-tête avec le nom, l'adresse et le n° RNA/SIRET de l'association ;
    - **exports Excel** du registre et du journal de caisse, impression / PDF ;
    - **clôture de l'année** (une fois la tournée et la caisse terminées) : les
      dons, remises et dépôts de l'année sont **figés**, le registre est archivé
      sur le serveur (`data/db/sauvegardes/clotures/`) avec son **empreinte
      SHA-256** (preuve qu'il n'a pas changé depuis ; vérifiable avec
      `sha256sum`) et une sauvegarde de la base est faite. Refusée tant qu'un
      paiement carte est en attente. Réouverture possible avec un motif (droit
      *Comptes*), gardée dans l'historique et le journal.
    Le site ne délivre pas de reçus fiscaux et ne remplace pas l'avis du
    trésorier ou du comptable : il fournit les pièces et les chiffres.
  - **🖨 Bilan de l'année** (`/bilan.html`, pour l'assemblée générale) : une page
    A4 à imprimer ou enregistrer en PDF, avec les chiffres clés (total, maisons
    faites, don moyen, moyenne par maison, absents et refus) **comparés à
    l'année précédente**, la répartition espèces / chèques / carte, un
    graphique des dons par secteur (cette année et l'an dernier), le détail
    par secteur avec les responsables, et la caisse. On choisit l'année en
    haut. Les données de l'an dernier sont rangées dans les secteurs actuels
    pour comparer à surface égale.
  - **Avancement en direct** : carte des secteurs colorés selon le pourcentage
    de maisons faites (gris → orange → vert), avec le total des dons ;
    actualisée toutes les 30 secondes.
  - **Remise de la caisse** : le responsable du secteur déclare dans son appli
    les espèces et chèques comptés et à qui il les remet ; le site les compare
    aux dons saisis et signale l'écart. L'admin (trésorier) confirme la
    réception ; la colonne « À remettre » montre ce qui reste dehors.
  - **Mémoire de l'an dernier** : le suivi est rangé par année ; sur chaque
    maison, l'équipe voit ce qui s'est passé à la tournée précédente
    (« 2026 : absent », « refus », « don de 15 € » — le montant seulement pour
    le responsable). Changer l'année dans les réglages démarre une nouvelle
    tournée sans rien effacer.
- **Espace équipe (`/equipe`)**, l'appli des équipes sur le terrain, avec 5
  onglets en bas de l'écran :
  - **Accueil** : dès la connexion, le **bilan de son secteur** : date,
    créneau et consignes, anneau d'avancement (maisons passées / total), à
    faire · faites · absents · refus (un appui ouvre la liste filtrée), dons
    (total du secteur et caisse à remettre pour le responsable, ses propres
    dons pour un équipier) et le bilan de la tournée de l'an dernier ;
  - **Carte** : le secteur seul, les maisons colorées selon leur statut, 📍 ma
    position ; toucher une maison ouvre sa fiche (statut, don, « Y aller ») ;
  - **Maisons** : liste par hameau / rue, filtres À faire · Absents · Faits ·
    Refus · Toutes, recherche, boutons ✓ ⏳ ✕ € sur chaque ligne ;
  - **Caisse** (si les dons sont activés) : totaux, paiements carte en
    attente, remise de la caisse (responsable) ou ses dons (équipier) ;
  - **Équipe** : les membres avec boutons appeler / SMS, l'avancement du
    secteur (à faire / en cours / terminé, réglé par le responsable), le plan
    à imprimer, changer de secteur, se déconnecter.
  - **Changement d'équipe le jour J** : le responsable peut **ajouter un
    équipier** (une personne de la caserne, avec « déjà prévu sur C3 le même
    jour » signalé, ou une nouvelle personne : nom et téléphone) et **retirer
    un équipier absent** (✕). L'équipier ajouté se connecte avec son propre
    code ; une nouvelle personne reçoit le sien de l'admin (onglet Équipes →
    🔑). Les responsables, eux, restent gérés par l'admin. Tout est visible
    aussitôt dans l'onglet Équipes de l'admin.
  - **▶ Commencer la tournée** (mode « maison suivante ») : une maison à la
    fois en grand, la plus proche de sa position GPS (sinon de la dernière
    maison passée), avec trois gros boutons Fait / Absent / Refus, « € Don »,
    « 🧭 Y aller » et « ⏭ Passer ». Chaque action passe à la maison suivante.
  - Après chaque marquage, un bandeau **« Annuler »** reste 5 secondes pour
    corriger une erreur de doigt.
  - **Sans réseau** (hameaux mal couverts) : le secteur, ses maisons, les
    notes, les dons et l'équipe sont gardés sur le téléphone. L'appli s'ouvre
    et fonctionne même en zone blanche (bandeau « 📴 Hors connexion ») :
    statuts, dons en espèces ou chèque, notes et signalements sont gardés et
    **envoyés tout seuls au retour du réseau** (un don n'est jamais compté deux
    fois). Seuls SumUp et la remise de caisse demandent le réseau. Onglet
    Équipe → **« Préparer la carte »** (en Wi-Fi, avant de partir) télécharge
    le plan IGN du secteur pour avoir aussi le fond de carte sans réseau.
  - **Notes par maison** (fiche de la maison) : « chien », « ne pas sonner »,
    « repasser le soir »… avec des raccourcis. Elles sont **gardées d'une
    année sur l'autre**, visibles seulement par l'équipe du secteur (et
    l'admin), affichées dans la liste et en grand en mode tournée.
  - **Signaler un problème d'adresse** : depuis la fiche (« maison vide,
    démolie ou pas une habitation », « numéro ou rue faux », autre), ou
    **« + 🏠 » sur la carte** pour placer une maison qui manque dans la liste.
    L'admin les retrouve dans « Suivi » → *Signalements du terrain*
    (et sur la carte en direct) : **« Ajouter la maison »** (elle entre dans
    le secteur, avec son hameau) ou **« Exclure l'adresse »** corrigent
    aussitôt les secteurs et les comptes. Pour une **adresse fausse**,
    **« Corriger l'adresse »** change le numéro et la rue ; dans l'onglet
    Secteurs, un clic sur la maison → « Corriger l'adresse » permet aussi de
    **déplacer le point** sur la carte. La maison garde son statut, sa note,
    ses logements et ses dons ; l'adresse d'origine reste notée (retour possible)
    et la correction est inscrite au journal.
  - **Ce que les équipes peuvent faire** (onglet « Réglages », droit *Réglages*
    ou *Équipes*) : pour chaque signalement (maison qui manque, numéro ou rue
    faux, maison vide, entreprise, autre), **proposé** à l'admin (comme avant),
    **appliqué tout de suite** (maison ajoutée, adresse corrigée, maison retirée,
    passée dans la tournée des entreprises : l'admin le voit marqué « ⚡ tout de
    suite » et peut « Défaire » un ajout ou un retrait) ou **interdit** (le
    bouton disparaît de l'appli) ; qui peut signaler (toute l'équipe ou le
    responsable) ; notes et immeubles (toute l'équipe, le responsable ou
    personne) ; annuler un don (chaque équipier ou le responsable seulement) ;
    le responsable peut-il ajouter des équipiers, indiquer l'avancement, ajouter
    de l'argent en plus. Par défaut : comme avant. L'admin peut toujours tout
    faire, et le serveur refuse ce qui n'est pas permis.
  - **Heure exacte de validation** : chaque maison (et chaque logement, chaque
    don) garde l'heure à la seconde où elle a été validée dans l'appli et qui
    l'a fait : « ✓ 14:32:05 » dans la liste, « Fait aujourd'hui à 14:32:05 ·
    par Jean » dans la fiche, « Dernière validation… » sur l'accueil, et dans le
    registre du dossier comptable.
  - **Immeubles** : dans la fiche d'une adresse, « 🏢 C'est un immeuble ? »
    permet d'indiquer son nombre de logements (gardé d'une année sur l'autre).
    Chaque logement peut être **renommé** (✏️ : n° d'appartement, étage, nom sur
    la boîte… ; l'adresse de l'immeuble, elle, ne change pas) et on peut en
    **ajouter** (« + Ajouter un logement »). Les noms sont gardés d'une année
    sur l'autre et repris dans les dons et le registre (« logement 1 (Apt 12) »).
    Chaque logement se coche séparément (✓ ⏳ ✕ €, avec l'heure), et
    l'immeuble ne passe « fait » que quand **tous** ses logements sont passés
    (« absent » s'il en reste un à repasser) : plus de « fait » affiché alors
    que ce n'est pas fini. Un don se rattache à son logement et ne marque que
    lui ; la liste affiche « 🏢 3/8 », la carte un rond plus gros (cerclé de
    vert quand l'immeuble est entamé), et la tournée « maison suivante » ouvre
    les logements et reste sur l'immeuble tant qu'il n'est pas terminé.
  - **Affichage, propre à chaque téléphone** (onglet Équipe → « Affichage sur
    ce téléphone ») : thème **Clair** par défaut, ou **Sombre** / **Auto** (pratique le soir, et
    économe en batterie), **gros texte et gros boutons**, **contraste renforcé**,
    **vibration** à chaque validation, et **ordre de passage conseillé** : les
    maisons sont numérotées dans un parcours logique depuis la mairie (à vol
    d'oiseau : un conseil, pas un GPS), la liste et la tournée « maison
    suivante » suivent cet ordre et la carte affiche les numéros en zoomant.
    Le plan imprimé a la même option (« Ordre de passage conseillé »).
  - **Reçu de paiement** (réglage « Reçus de paiement » dans l'onglet Réglages) :
    après un don, « 🧾 Reçu » affiche un **QR code** que l'habitant scanne avec
    son téléphone, ou un lien à envoyer par SMS / partage. Le reçu (montant,
    moyen, date et heure, n°, prénom du collecteur, association) ne contient ni
    nom ni adresse et précise qu'il **n'est pas un reçu fiscal**.
  - **Superviseur** (onglet Équipes → 🔑 d'une personne → case « 👁
    Superviseur ») : la personne voit **toutes les tournées** dans son espace
    équipe, avec les droits d'un responsable sur chacune (maisons, dons, caisse,
    avancement), **sans être placée dans une équipe** ni affichée comme
    référente. Son accueil commence par « Toutes les tournées » : avancement et
    dons de chaque secteur, un appui ouvre le secteur. Décocher la case la
    ramène à ses seuls secteurs.
  - L'appli installée sur l'écran d'accueil ouvre directement l'espace
    équipe pour une personne connectée ; dans le navigateur, le plan public
    garde un bouton « Mon espace équipe ».
- **Équipes (admin, onglet « Équipes »)** : qui fait quel secteur.
  - **Personnes** : la liste des membres de la caserne (nom, téléphone
    facultatif), à saisir un par un ou en collant toute une liste
    (« Nom ; téléphone », une personne par ligne).
  - **Une fiche par secteur** (des deux communes) : **responsable(s)** ★ puis
    **équipiers**, **date** et **créneau** (journée, matin, après-midi, soir),
    **avancement** (à faire / en cours / terminé) et **consignes** (rendez-vous,
    clés, véhicule…). On place les personnes avec « + Ajouter », ou en les
    **glissant** depuis la liste sur ordinateur (on peut aussi glisser une
    personne d'un secteur à l'autre) ; ☆ nomme responsable, × retire.
  - **Alertes** : secteur sans responsable, secteur sans personne, une même
    personne prévue sur deux secteurs le même jour.
  - Tout est **enregistré aussitôt**. **Exporter (Excel)** donne le tableau
    complet ; **Imprimer le tableau** sort le plan d'ensemble avec les équipes.
  - Sur le site public, chaque secteur affiche son équipe (et la liste des
    secteurs montre le responsable, la date et l'avancement) ; on peut
    **chercher son nom** pour trouver son secteur. Les **téléphones ne sont pas
    publiés** sauf si on coche l'option ; ils figurent toujours sur les plans
    imprimés depuis un navigateur connecté à l'admin. Les équipes peuvent aussi
    être masquées complètement du site public.
  - Une équipe reste attachée à son secteur quand on modifie son tracé ; elle
    disparaît si le secteur est supprimé (ou remplacé par « Importer la
    proposition automatique »).
- **Page publique (`/`)**, pensée pour le téléphone : on voit la carte
  entière avec tous les secteurs **des deux communes**, puis on touche **son**
  secteur. La carte
  zoome dessus et **assombrit tout ce qui est en dehors**, pour voir exactement
  où il se termine. On y trouve :
  - **où s'arrête le secteur**, en mots : les routes suivies par la limite
    (dans le sens des aiguilles d'une montre depuis le nord), avec les routes
    qu'elle croise comme repères ;
  - **ce que comprend le secteur** : hameaux, rues, numéros (« Rue X, n° 2 à
    14, côté pair », « en partie » si le reste de la rue est ailleurs) ;
  - un bouton 📍 qui dit **dans quel secteur on se trouve** (« Vous êtes dans
    ce secteur, limite à 150 m » / « hors de ce secteur »), un lien
    **Partager** propre au secteur, et un bouton **🖨 Plan** (plan A4 avec
    **QR code**, à imprimer ou enregistrer en PDF). Un plan d'ensemble des deux
    communes est aussi disponible.
  - sur téléphone, la liste est dans une **feuille qu'on glisse** avec la
    petite barre : repliée (carte en plein écran, avec le nom du secteur et
    « ← Secteurs »), mi-hauteur ou plein écran. Un appui sur la barre la
    replie / déplie aussi. La position est mémorisée ;
  - **« Y aller »** : toucher une maison sur la carte (ou un résultat de
    recherche) ouvre une bulle avec un bouton qui lance le GPS (Plans sur
    iPhone, choix des applis sur Android) et des liens Google Maps / Waze ;
  - **« Installer l'application »** : sur téléphone, une carte en haut de la
    liste installe le site sur l'écran d'accueil (Android : en un appui ;
    iPhone : les étapes Partager → « Sur l'écran d'accueil » sont expliquées).
- **Plan à imprimer / télécharger (`plan.html`)** : la liste « Plan » en haut
  choisit **un secteur seul**, **une commune** ou **l'ensemble**. Le bouton
  ⚙ Options règle ce qui est imprimé (choix mémorisés) :
  - autour du secteur : **masqué** (seul le secteur apparaît, par défaut),
    estompé, grisé ou visible ; secteurs voisins affichés ou non ;
  - **points des maisons** oui / non ; limite de commune oui / non ;
  - **détail** : description de la limite, hameaux et rues, liste complète
    des adresses par voie ; pour l'ensemble, tableau des secteurs et
    étiquettes (code et nom, code seul, aucune). Sans détail, la carte prend
    toute la page ;
  - **Carte seule, en pleine page** : ni titre, ni texte, ni tableau, ni
    sources ; uniquement la carte sur toute la feuille (marges de 6 mm), en
    portrait ou en paysage, toujours sur une seule page ;
  - sinon, au choix : en-tête (logo, titre), QR code, sources en bas de page,
    orientation **portrait ou paysage**. Quand rien n'est imprimé sous la carte,
    elle s'agrandit pour remplir la page.
  « ⬇ Télécharger en PDF » ouvre la fenêtre d'impression : choisir
  « Enregistrer au format PDF ».
  - une **recherche** d'adresse, de rue ou de hameau qui ouvre le bon secteur ;
  - des **pastilles** (C1, C2… B1…) qui numérotent les secteurs : vue de loin,
    la carte n'affiche que les pastilles, les noms apparaissent en zoomant ;
  - trois **fonds de carte** : OpenStreetMap, plan IGN, photo aérienne IGN.
  - Le site s'**installe sur l'écran d'accueil** du téléphone comme une
    application (menu du navigateur → « Ajouter à l'écran d'accueil »).

## Sources de données

Le pipeline (`data_pipeline/`) récupère :
- les **adresses** officielles dans la Base Adresse Nationale (export CSV du
  département, filtré sur chaque commune) ;
- le **réseau routier**, les **bâtiments** et la **mairie** dans
  OpenStreetMap (API Overpass) ;
- le code INSEE et le **contour** de chaque commune sur `geo.api.gouv.fr`.

Il regroupe aussi les adresses en **groupes d'habitations** (bourg, hameaux,
fermes isolées : deux maisons à moins de 80 m font partie du même groupe).
C'est ce qui permet à la page admin de détecter un hameau coupé.

## Installation sur le serveur Debian (avec Nginx Proxy Manager)

```bash
git clone https://github.com/youmeric/calendriers-pompiers
cd calendriers-pompiers
cp .env.example .env
nano .env        # ADMIN_PASSWORD, PROXY_NETWORK
```

**Réseau de Nginx Proxy Manager** : le site rejoint le réseau Docker de NPM
(déclaré `external` dans `docker-compose.yml`). Pour connaître son nom :

```bash
docker network ls
# ou, depuis le conteneur NPM :
docker inspect <conteneur-npm> -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'
```

Mettez ce nom dans `PROXY_NETWORK` du fichier `.env`. Si vous n'avez pas encore
de réseau partagé, créez-en un et branchez-y NPM :

```bash
docker network create proxy
docker network connect proxy <conteneur-npm>
```

Ensuite :

```bash
docker compose run --rm --build pipeline   # télécharge adresses, routes, bâtiments
docker compose up -d --build backend
```

Dans **Nginx Proxy Manager**, ajoutez un *Proxy Host* :
- Forward Hostname / IP : `calendriers-pompiers`
- Forward Port : `8000`
- onglet SSL : certificat Let's Encrypt + *Force SSL*

Le HTTPS est nécessaire : sans lui, la connexion admin ne fonctionne pas
(cookie sécurisé, voir `COOKIE_SECURE`), et les téléphones refusent la
localisation 📍 et le bouton Partager.

Le port `8000` n'est publié que sur `127.0.0.1` du serveur (accès local ou
tunnel SSH), jamais directement sur Internet.

## Utilisation

1. Ouvrez `https://<votre-domaine>/admin` et connectez-vous avec
   `ADMIN_PASSWORD`.
2. Choisissez la commune, puis dessinez les secteurs (« Dessiner un
   secteur » : cliquez point par point, puis sur le premier point pour
   fermer). Vous pouvez aussi partir de la proposition automatique (« Autres
   outils »).
3. Nommez chaque secteur, choisissez sa couleur, corrigez jusqu'à ce que les
   alertes disparaissent, puis cliquez **Enregistrer**. C'est publié
   immédiatement sur la page publique.
4. Envoyez à chaque équipe le lien de son secteur (page publique → secteur →
   **Partager**) et, si le suivi est activé, à chaque personne son **lien
   personnel** (onglet Équipes → 🔑).

Le suivi des maisons est rangé par année de tournée : une nouvelle année
repart de zéro toute seule (l'an dernier reste visible comme « mémoire »).

La description des limites suit les routes **réellement** collées par le
tracé : dessinez avec l'aimantation activée pour obtenir « suit la D50 sur
1,2 km » plutôt que « à travers champs ».

## Mises à jour

Après un `git pull`, **reconstruisez toujours les images** (sinon Docker
réutilise l'ancienne version du code) :

```bash
git pull
docker compose up -d --build backend
```

Pour rafraîchir les adresses et les routes (nouvelle année) :

```bash
docker compose run --rm --build pipeline --no-cache
docker compose restart backend
```

Les secteurs dessinés sont conservés. Les nouvelles adresses y sont
automatiquement rattachées, et la page admin signale celles qui tombent hors
secteur.

## Mentions légales, données personnelles, copie de sauvegarde

- **Mentions légales et confidentialité** (`/mentions`, lien en bas du plan
  public, de l'espace équipe et des connexions) : éditeur, directeur(rice) de la
  publication, contact et hébergeur se renseignent dans l'admin (onglet *Réglages
  → Mentions légales*). La page explique quelles données sont
  gardées, pourquoi, combien de temps, et comment exercer ses droits. Le site
  n'a ni pistage ni cookie de mesure d'audience : pas de bandeau cookies.
- **Durées de conservation** (*Réglages → Données personnelles*) : chaque jour,
  le site efface les téléphones des personnes qui ne participent plus (3 ans par
  défaut), les notes sur les maisons non modifiées depuis 3 ans, le journal des
  connexions après 12 mois et le reste du journal après 6 ans. Le registre des
  dons n'est jamais effacé. Bouton « Nettoyer maintenant » et compte rendu.
  La zone de note rappelle de ne pas y mettre d'information de santé ou de
  jugement sur les personnes.
- **Copie chiffrée hors du serveur** (*Réglages → Copie chiffrée hors du
  serveur*) : chaque nuit, la sauvegarde est chiffrée avec une phrase secrète
  puis envoyée sur un partage **WebDAV** (NAS Synology : activer « WebDAV
  Server » ; Nextcloud…) ou dans un **dossier monté** sur le serveur (partage du
  NAS monté dans le conteneur, voir `docker-compose.yml`). Les N dernières
  copies sont gardées ; l'état du dernier envoi s'affiche (✓ / ✕) et un échec est
  noté au journal. **Notez la phrase secrète en lieu sûr** : sans elle, la copie
  est illisible. Pour restaurer une copie : la mettre dans `data/db/`, puis
  `docker compose exec backend python -m app.dechiffrer /app/db/<fichier>.db.chiffre`
  (la phrase est demandée) et restaurer le `.db` obtenu comme ci-dessous.

## Sauvegarde

Tout l'état du site se trouve dans `./data/db/status.db` (secteurs, équipes, réglages, suivi, dons).

Le site en fait **une sauvegarde automatique par jour** dans `./data/db/sauvegardes/`
(30 gardées). Depuis l'admin (onglet « Réglages ») : « Sauvegarder maintenant » et
téléchargement des dernières sauvegardes. Pensez à en garder une copie ailleurs que sur le
serveur (clé USB, cloud). Pour restaurer : arrêter le site, remplacer `status.db` par la
sauvegarde voulue (renommée `status.db`), relancer.

## Développement local

```bash
pip install -r data_pipeline/requirements.txt -r backend/requirements.txt
python data_pipeline/run_pipeline.py
ADMIN_PASSWORD=test COOKIE_SECURE=false uvicorn backend.app.main:app --reload
```

Puis ouvrir `http://localhost:8000` et `http://localhost:8000/admin`.


Tests automatiques : voir [`tests/README.md`](tests/README.md) (`sh tests/run_tests.sh`).

## Organisation du code

```
data_pipeline/   récupération BAN / OSM, groupes d'habitations, proposition auto
backend/         API FastAPI : secteurs (SQLite), équipes, statuts, dons, caisse, connexions
frontend/        index.html (public), equipe.html (appli des équipes), admin.html, plan.html ;
                 Leaflet et Leaflet-Geoman intégrés
docker-compose.yml
```
