<script lang="ts">
  // French user guide, shown by Help.svelte (which holds the styles). Buttons and tabs are named
  // as the French UI shows them (lib/i18n/fr.ts): keep both in step.
</script>

<section id="help-start">
  <h2>Prise en main</h2>
  <p>
    Cette application pilote un DSP t.racks (408, 206 ou 204) par le réseau. Tous les
    téléphones, tablettes ou ordinateurs du même réseau peuvent l'ouvrir en même temps, avec le
    code d'accès. Tous voient les mêmes réglages et les vumètres en direct.
  </p>
  <ul>
    <li>
      <strong>Les changements sont immédiats :</strong> bouger une commande change le son tout
      de suite. Il n'y a rien à « envoyer ».
    </li>
    <li>
      <strong>Les réglages sont dans le DSP.</strong> Pour garder une configuration après
      l'extinction du DSP ou le rappel d'un autre preset, enregistrez-la dans un preset (voir
      <em>Presets</em>).
    </li>
    <li>Aucune connexion internet n'est nécessaire.</li>
    <li>
      <strong>Serveur :</strong> l'écran de connexion se connecte au serveur qui a servi cette page. Pour en piloter un autre (une appli, ou un autre ordinateur où tourne le serveur), tapez-y son adresse, par ex. <code>192.168.1.20:8080</code> ; les serveurs déjà utilisés sont proposés.
    </li>
    <li>
      <strong>DSP verrouillé par un code :</strong> si un code a été réglé sur le DSP (dans l'éditeur t.racks), un bandeau <em>DSP</em> le demande. Tapez ses 4 caractères (chiffres ou lettres) puis <em>Déverrouiller</em>. Le serveur le garde jusqu'à son redémarrage ; il peut aussi lui être donné au lancement (<code>--dsp HOST#CODE</code>). Un accès en lecture seule ne peut pas le saisir.
    </li>
  </ul>
</section>

<section id="help-rail">
  <h2>La barre latérale</h2>
  <p>La barre de gauche est la même dans toutes les vues. De haut en bas :</p>
  <dl>
    <dt>»</dt>
    <dd>Déplie la barre pour afficher le nom des onglets ; touchez à nouveau pour la replier.</dd>
    <dt>DSP (point, nom et modèle)</dt>
    <dd>
      Le DSP que pilote cet onglet. Le point est vert quand il est en ligne, rouge quand le DSP ou le serveur est injoignable : un bandeau en haut indique lequel (<em>SERVEUR</em> ou <em>DSP</em>). Les valeurs affichées sont les dernières connues et les commandes sont désactivées jusqu'au retour de la liaison, qui se rétablit toute seule (<em>Réessayer</em> réessaie tout de suite). <em>DEMO</em> signifie que le DSP est simulé par le serveur (pas d'appareil). Touchez-le pour la liste des DSP du serveur (un système principal et une ligne de délai, par exemple) : leur état, leur preset et les modifications non enregistrées ; touchez-en un pour y passer. Chaque onglet du navigateur peut afficher un DSP différent. <em>Ajouter un DSP</em>, en bas de la liste, connecte le serveur à un DSP de plus, réel ou simulé (<em>Démo</em>) ; ✕ le retire. Le serveur oublie les DSP ajoutés ainsi à son redémarrage ; ceux donnés au lancement (<code>--dsp</code>) restent et ne se retirent pas ici. Tant que le serveur n'a aucun DSP (lancé sans <code>--dsp</code>, ou le dernier a été retiré), l'application affiche le formulaire pour en ajouter un.
    </dd>
    <dt>Preset</dt>
    <dd>
      Le preset actuellement dans le DSP (U01…U20, ou F00). Un petit point orange signale des
      <em>modifications non enregistrées</em> : les réglages diffèrent du preset enregistré.
      Touchez-le
      pour ouvrir <em>Presets</em>.
    </dd>
    <dt>Les onglets</dt>
    <dd>Une icône par vue (voir <em>Les onglets</em>).</dd>
    <dt>👤 Votre nom</dt>
    <dd>
      Le nom donné à la connexion, tel que les autres le voient. Touchez-le pour ouvrir
      <em>Réglages</em>.
    </dd>
    <dt>🔒 Verrouiller l'écran</dt>
    <dd>Passe cet appareil en lecture seule jusqu'à ce que le code d'accès soit saisi.</dd>
    <dt>🔇 Mute général</dt>
    <dd>
      Maintenez-le une demi-seconde (une barre le remplit) pour muter d'un coup toutes les
      entrées de tous les DSP, avant toute modification en attente. Toute personne avec un accès
      complet peut le faire, mais pas depuis un écran
      verrouillé. Un DSP hors ligne est muté dès son retour. Un bandeau indique ensuite à tous
      qui l'a fait ; <em>Rétablir le son</em> ne
      touche que les entrées qui étaient actives avant. Les vumètres d'entrée montrent toujours
      ce qui arrive. Rien n'est bloqué entre-temps : démuter une entrée à la main ou rappeler un
      preset fait revenir le son.
    </dd>
    <dt>⛶ Plein écran</dt>
    <dd>Masque les barres du navigateur (téléphones et ordinateurs qui le permettent). Un iPhone ne le permet pas : ajoutez l'appli à l'écran d'accueil (Safari › Partager › Sur l'écran d'accueil) et ouvrez-la depuis son icône.</dd>
  </dl>
</section>

<section id="help-tabs">
  <h2>Les onglets</h2>
  <dl>
    <dt>🎛 Live</dt>
    <dd>
      Pour faire tourner un concert : une tranche par voie. Sous son nom, le niveau de la dernière minute en petit, avec en haut des marques de couleur quand CLIP, LIM ou CMP
      se sont allumés, puis une mini-courbe de réponse (EQ et filtres), le crossover (<em>XO</em>, par ex. 80→200 : de 80 à 200 Hz), le délai et
      les seuils du compresseur / du limiteur en dBu (<em>CMP/LIM</em> ; « — » : compresseur
      inactif). Sur un téléphone à l'horizontale, seules les deux courbes sont affichées. En dessous, de
      grands voyants CLIP / CMP / LIM, un vumètre (avec des repères aux seuils du compresseur <em>C</em> et du limiteur
      <em>L</em>, un trait blanc de crête, tenu 3 s, et un trait rose au niveau le plus haut depuis la dernière remise à zéro ; pas de repère pour un compresseur à 1:1 ou un seuil à +20 dBu, considérés comme désactivés), le fader de gain et MUTE. Touchez le nom d'une
      voie pour ouvrir sa page. Le pourcentage sous CLIP, CMP et LIM dit quelle part du temps avec du son chacun
      était allumé dernièrement (la dernière minute par défaut, voir <em>Plus › Crêtes</em>) ; CMP et LIM ont un contour de couleur quand ils sont
      restés allumés plus de deux secondes d'affilée : sans contour, ils n'ont fait que clignoter, quel que soit le pourcentage. CLIP garde un contour rouge
      dès que la voie a saturé, jusqu'à la prochaine remise à zéro.
    </dd>
    <dt>🎚 Paramètres</dt>
    <dd>
      Un réglage à la fois. Touchez <em>Paramètres</em> pour dérouler ses sous-onglets dans la barre
      d'onglets, ou les replier, puis choisissez-en un (<em>Plus</em> fonctionne de la même façon).
      <em>Liens</em> regroupe des voies pour qu'elles bougent ensemble, et permet de les renommer ;
      <em>Routage</em> relie les entrées, à gauche, aux sorties, à droite, par des câbles (voir
      les deux plus bas). Les autres montrent les voies choisies : Gain, Délai, EQ, Filtres, Comp,
      Limiteur, Gate et GEQ. La plupart s'affichent en une tranche par voie, côte à côte, pour les
      comparer et les régler ensemble. Délai montre toutes les voies sur un même axe de temps
      (voir <em>Délai</em>). EQ affiche un graphique de fréquence par voie avec
      ses bandes côte à côte : touchez une bande, ou son point sur le graphique, et les curseurs
      en dessous la règlent.
    </dd>
    <dt>🔈 Voies</dt>
    <dd>
      Tout ce qui concerne une voie sur une seule page : son vumètre avec CLIP / CMP / LIM,
      le trajet de son signal (depuis ses entrées pour une sortie, jusqu'à ses sorties pour une
      entrée ; un bloc allumé modifie le signal, le toucher ouvre son réglage dans
      <em>Paramètres</em>, et le retour ramène à la voie),
      l'historique de son niveau (10 s, 1 min ou 5 min, depuis l'ouverture de la page ; les
      marques de couleur en haut indiquent quand CLIP, LIM ou CMP se sont allumés, les
      lignes <em>C</em> et <em>L</em> sont les seuils du compresseur et du limiteur), sa
      courbe de réponse en fréquence (avec les courbes d'autres voies par-dessus si vous les
      choisissez sous <em>Comparer avec</em>), tous ses réglages, et en bas ses crêtes et ses clips (voir <em>Plus › Crêtes</em>). Choisissez la voie dans la
      rangée du haut.
      Sur un ordinateur ou une grande tablette, tous les réglages sont à l'écran en même temps,
      sans défiler : la page est réduite pour tenir, donc une fenêtre plus grande l'affiche en plus
      grand. Touchez le nom de la voie (✎) pour le changer.
    </dd>
    <dt>▥ Tout-en-un</dt>
    <dd>
      Une colonne par voie avec les réglages choisis avec le bouton en haut à droite, dans l'ordre où l'on
      règle un système : Nom, Liens, Routage, Filtres, Comp, Limiteur, Gain, EQ, Délai, puis Gate
      et GEQ (entrées seulement, masqués au départ). Le niveau de la dernière minute, avec les mêmes marques qu'en Live, et une
      mini-courbe de fréquence (EQ et filtres) sont en tête de chaque colonne, et <strong>Mute</strong> est sous
      chaque vu-mètre. Pratique sur un ordinateur pour voir tout un système.
    </dd>
    <dt>☰ Presets</dt>
    <dd>Rappeler et enregistrer les presets du DSP (voir <em>Presets</em>).</dd>
    <dt>⚙ Réglages</dt>
    <dd>
      Fréquence des vumètres, options d'affichage, qui est connecté, l'appareil (voir
      <em>Réglages</em>).
    </dd>
    <dt>❓ Aide</dt>
    <dd>Cette page.</dd>
    <dt>⋯ Plus › Témoin DJ</dt>
    <dd>
      Un grand voyant, <em>TROP FORT</em>, pour la personne qui règle le volume. Il s'allume dès qu'au moins un
      compresseur ou un limiteur de sortie agit ou qu'une voie sature, et indique lesquels ; sinon il affiche <em>VOLUME OK</em>. Qu'il clignote de temps
      en temps, ça va ; s'il reste allumé, baissez le volume. Sa luminosité se règle en bas.
    </dd>
    <dt>⋯ Plus › Crêtes</dt>
    <dd>
      Ce qui s'est passé pendant le concert, pour chaque voie : son niveau le plus haut, puis pour CLIP, CMP
      (compresseur) et LIM (limiteur) la part du temps où il était allumé (en ne comptant que le temps avec du son), le nombre d'allumages et la plus longue durée d'affilée (<em>max</em>). Un
      compresseur qui clignote, c'est le bon réglage, juste sous la limite : il s'allume souvent et <em>max</em> reste sous 2 secondes,
      même avec un pourcentage élevé. Quand <em>max</em> est plus long, il est resté allumé : le système a été trop poussé, et la case
      se colore davantage ; <em>&gt; 2 s</em>, dans le détail, dit pendant quelle part du temps. Le limiteur et CLIP doivent
      rester à 0. Deux périodes sont comptées : une période glissante (la dernière minute par défaut), dont la longueur se
      règle en haut de la page ou dans Réglages, et depuis la dernière remise à zéro ; le bouton du haut choisit celle affichée. C'est le serveur qui compte :
      rien n'est manqué pendant qu'un téléphone est en veille, et tout le monde voit les mêmes chiffres. Touchez
      une voie pour voir les deux périodes en détail et la remettre à zéro ; <em>↺ Toutes</em> remet à zéro toutes les voies, pour tout le monde. La page dit qui l'a fait. La
      remise à zéro ne touche pas la période glissante. Les chiffres sont perdus à l'arrêt du serveur.
    </dd>
    <dt>⋯ Plus › Calcul limiteur</dt>
    <dd>
      Calcule des seuils de compresseur et de limiteur qui protègent vos enceintes, à partir du
      gain de l'ampli, de la puissance et de l'impédance de l'enceinte et du type de caisson,
      puis les applique aux sorties choisies (voir <em>Limiteur</em> plus bas). Le seuil est
      arrondi au pas de 0,5 dB du DSP vers le bas, ou vers le haut si vous le choisissez (jusqu'à
      0,5 dB au-dessus de la valeur calculée). Il propose aussi une attaque pour le compresseur de
      chaque voie (sub, kick, mid, high), que vous pouvez modifier.
    </dd>
  </dl>
</section>

<section id="help-channels">
  <h2>Choisir les voies affichées</h2>
  <p>
    Dans Live, Paramètres et Tout-en-un, un petit bouton en haut à droite indique combien de voies
    sont affichées (par exemple 12/12). Touchez-le pour les choisir, touchez à côté du panneau
    pour le refermer :
    <strong>Toutes</strong>, <strong>In</strong> (entrées seules), <strong>Out</strong>
    (sorties seules), puis un bouton par voie (A–D pour les entrées, 1–8 pour les sorties, avec
    leurs noms). Un bouton allumé signifie que la voie est affichée ; touchez une voie pour
    l'afficher ou la masquer.
  </p>
  <ul>
    <li>Dans Tout-en-un, le même panneau choisit aussi les réglages affichés dans les colonnes.</li>
    <li>
      Dans Live et dans les vues en tranches de Paramètres, <strong>Largeur</strong> règle la
      largeur des voies (en pourcentage de leur largeur habituelle), pour en voir plus à la
      fois ; <strong>Ajuster à l'écran</strong> partage la largeur de l'écran entre les voies
      affichées (et suit une rotation ou un autre choix de voies), ↺ revient à la largeur par
      défaut. Mémorisé sur cet appareil.
    </li>
    <li>
      Dans Live, <strong>Historique du niveau</strong> et <strong>Réponse en fréquence</strong>
      affichent ou masquent les deux petits graphes sous le nom des voies. Mémorisé sur cet appareil.
    </li>
    <li>
      Live et Paramètres partagent le même choix (et la même largeur), Tout-en-un a le sien ;
      mémorisé sur cet appareil.
    </li>
    <li>
      Chaque voie a sa couleur, la même partout. Les voies liées partagent la couleur de leur
      groupe.
    </li>
    <li>
      Avec <em>Fusionner les voies liées</em> (Réglages), un groupe de voies liées s'affiche comme
      une seule voie, par exemple « Out 1+5 ».
    </li>
    <li>La bande marquée <em>IN | OUT</em> sépare les entrées des sorties.</li>
  </ul>
</section>

<section id="help-controls">
  <h2>Faders, champs et boutons</h2>
  <dl>
    <dt>Faders</dt>
    <dd>
      Un fader ne bouge que si le glissement <strong>commence sur son bouton</strong> : faire
      défiler la page ne le déplace jamais par erreur. − et + avancent d'un pas ; maintenez-les
      pour répéter. Touchez la valeur au-dessus d'un fader pour taper un nombre. Les
      graduations des faders et des curseurs donnent l'échelle ; quand la place manque, il y a
      moins de traits et de chiffres.
    </dd>
    <dt>Champs numériques</dt>
    <dd>
      − / + changent la valeur d'un pas du DSP (maintenir pour répéter) ; le curseur dessous la
      déplace rapidement ; touchez le nombre pour le taper. Les valeurs sont toujours arrondies à
      ce que le DSP sait enregistrer.
    </dd>
    <dt>Boutons On / Off</dt>
    <dd>Allumé (vert) signifie actif. MUTE et Bypass s'allument en rouge quand ils sont actifs.</dd>
    <dt>Sections</dt>
    <dd>Touchez le titre d'une section (avec la flèche ›) pour la replier ou la déplier.</dd>
    <dt>Graphique d'EQ</dt>
    <dd>
      Chaque bande d'EQ a un point numéroté sur le graphique de fréquence : faites-le glisser
      sur les côtés pour sa fréquence et vers le haut / bas pour son gain ; avec une souris,
      tournez la molette dessus pour changer son Q. Les points gris sont des bandes sans effet
      (désactivées, ou à 0 dB).
      La courbe est calculée à partir des réglages, sans le gain de la voie, la dynamique ni le
      délai ; celle du DSP peut différer légèrement.
    </dd>
    <dt>Badges</dt>
    <dd>
      Un réglage marqué « non vérifié » n'a pas encore été testé sur un vrai DSP 408 ; sur un
      vrai DSP, il ne peut être modifié que si le serveur a été lancé avec
      <code>--experimental</code>.
    </dd>
  </dl>
</section>

<section id="help-together">
  <h2>À plusieurs en même temps</h2>
  <p>
    Tout le monde peut tout modifier ; le dernier changement l'emporte, et tout le
    monde le voit aussitôt.
  </p>
  <dl>
    <dt>🔒 Verrouiller l'écran</dt>
    <dd>
      Passe <strong>cet</strong> appareil en lecture seule, pour un téléphone ou un ordinateur
      laissé sans surveillance : tout reste visible (vumètres compris) et la vue ne bouge pas,
      mais on ne peut rien modifier ni changer de vue. <em>Déverrouiller l'écran</em> demande le code
      d'accès. Le verrouillage résiste au rechargement de la page.
    </dd>
    <dt>👁 Accès en lecture seule</dt>
    <dd>
      Se connecter avec le code de consultation ouvre un accès en lecture seule : tout est affiché (niveaux,
      réglages, presets), rien ne peut être modifié, et le serveur le refuse quoi qu'affiche
      l'écran. Pour un invité, ou un téléphone laissé à la régie. La barre latérale affiche
      <em>Accès en lecture seule</em>, et la liste des clients les
      signale. Pour modifier, déconnectez-vous et reconnectez-vous avec le code d'accès. Le code de consultation est affiché dans
      Réglages › Clients connectés (aux sessions ouvertes avec le code d'accès) ; sauf si le
      serveur le fixe (<code>--view-pin</code>), c'est un nouveau code aléatoire à chaque
      démarrage, et <code>--view-pin off</code> désactive l'accès en lecture seule.
    </dd>
  </dl>
</section>

<section id="help-presets">
  <h2>Presets</h2>
  <p>
    Un preset est une configuration complète (tous les réglages de toutes les voies) enregistrée
    dans le DSP lui-même. Le DSP en garde 20 (U01–U20), plus le réglage d'usine (F00).
  </p>
  <dl>
    <dt>Rappeler</dt>
    <dd>
      Charge un preset : <strong>tous les réglages actuels sont remplacés</strong>. Si la
      configuration actuelle a des modifications non enregistrées, elles sont perdues
      (l'application demande d'abord). Cela prend quelques secondes.
    </dd>
    <dt>Enregistrer</dt>
    <dd>
      Enregistre la configuration actuelle dans un emplacement de preset, avec un nom (14
      caractères simples au plus). Cela écrase le contenu de cet emplacement. F00 ne peut pas
      être écrasé.
    </dd>
    <dt>Modifications non enregistrées</dt>
    <dd>
      Signalées par un point orange dans la barre latérale et « ● modifications non enregistrées » sur cette
      page, avec un bouton <em>Enregistrer dans Uxx</em> pour les enregistrer dans le preset en cours.
      La liste en dessous montre ce qui a changé, une ligne par réglage (valeur enregistrée →
      valeur actuelle), avec <em>Annuler</em> pour revenir sur un réglage, ou <em>Tout annuler</em> ;
      rappeler un preset liste ce qui sera perdu. Le serveur connaît le preset enregistré dès
      qu'il l'a vu rappelé ou enregistré : avant, les changements ne peuvent pas être listés.
    </dd>
    <dt>Exporter / importer un .prs</dt>
    <dd>
      Fichiers de preset de l'éditeur officiel t.racks. <em>Exporter la config. en cours</em>
      enregistre la configuration actuelle dans un fichier. <em>Importer un .prs…</em> charge un
      fichier dans le DSP
      (<strong>tous les réglages actuels sont remplacés</strong> ; les sorties sont coupées pendant
      le chargement) et peut l'enregistrer dans un emplacement en même temps. Les niveaux de matrice
      et le bypass du PEQ ne sont pas transportés par ces fichiers. Si le DSP est perdu pendant le
      chargement, les sorties restent coupées : un bandeau propose alors de remettre les réglages
      d'avant (tant que le serveur n'est pas redémarré).
    </dd>
    <dt>Sauvegarder tous les presets / restaurer une sauvegarde</dt>
    <dd>
      <em>Sauvegarder tous les presets</em> enregistre tous les presets du DSP (U01 à U20) dans un seul
      fichier, sans les rappeler : le son ne change pas. Les emplacements jamais utilisés n'y sont
      pas. Les changements pas encore enregistrés non plus : enregistrez-les d'abord. <em>Restaurer une
      sauvegarde…</em> montre les presets d'un tel fichier ; ceux que vous cochez écrasent ceux du DSP,
      chacun dans son emplacement. La configuration en cours ne change pas : rappelez un preset
      restauré pour l'entendre. Le fichier est un ZIP de fichiers <em>.prs</em> : chaque preset s'ouvre
      donc aussi dans l'éditeur officiel. Comme dans tout fichier <em>.prs</em>, le bypass du PEQ n'est
      pas gardé ; les niveaux de matrice le sont. Sur un vrai DSP, les deux demandent pour l'instant
      l'option <code>--experimental</code> du serveur.
    </dd>
  </dl>
</section>

<section id="help-settings">
  <h2>Réglages</h2>
  <dl>
    <dt>Vumètres · Fréquence de rafraîchissement</dt>
    <dd>
      La fréquence de mise à jour des vumètres (1 à 10 fois par seconde). Elle s'applique à tous
      les appareils connectés.
    </dd>
    <dt>Vumètres · Période glissante</dt>
    <dd>
      Jusqu'où remontent les compteurs glissants de l'onglet <em>Crêtes</em>, de 10 secondes à 1 heure (1 minute par défaut). La dernière heure est toujours gardée : une période plus longue montre aussitôt le passé. Elle s'applique à tous les appareils connectés.
    </dd>
    <dt>Vumètres · Bas / haut de l'échelle</dt>
    <dd>
      La plage affichée par tous les vumètres, de −40 à +20 dBu par défaut (+20 dBu est le
      maximum du DSP). Les niveaux, CLIP et les couleurs ne changent pas. Cet appareil uniquement.
    </dd>
    <dt>Vumètres · Segments</dt>
    <dd>
      Affiche les vumètres en barre continue (par défaut) ou en segments de 1, 2, 5 ou 10 dB,
      comme un vumètre à LED : un segment s'allume quand le niveau l'atteint et prend la couleur
      de son haut. Cet appareil uniquement.
    </dd>
    <dt>Affichage · Langue</dt>
    <dd>
      La langue de l'application (aussi sur l'écran de connexion et en haut de cette aide). Elle
      suit celle du navigateur jusqu'à ce qu'on en choisisse une. Les unités et les termes du DSP
      (PEQ, HPF, dBu…) restent tels quels. Cet appareil uniquement.
    </dd>
    <dt>Affichage · Fusionner les voies liées</dt>
    <dd>
      Affiche chaque groupe de voies liées comme une seule voie dans toutes les vues (sauf
      Liens et Routage). Un changement s'applique à tout le groupe ; les noms et le
      routage restent par voie. Cet appareil uniquement.
    </dd>
    <dt>Affichage · Voyant de signal (SIG)</dt>
    <dd>
      Le niveau au-dessus duquel SIG s'allume (−60 dBu par défaut). Une entrée non branchée lit
      environ −86 dBu. Cet appareil uniquement.
    </dd>
    <dt>Clients connectés</dt>
    <dd>Toutes les personnes qui utilisent l'application en ce moment.</dd>
    <dt>Appareil</dt>
    <dd>
      L'état, le modèle et le firmware du DSP, et la version de l'application.
      <em>Relire l'appareil</em> relit tous les réglages depuis le DSP : à utiliser après en avoir
      changé un sur sa façade, ce que l'application ne voit pas (elle remarque d'elle-même un preset
      rappelé sur la façade). <em>Déconnecter du DSP et
      arrêter</em> arrête proprement le serveur : il libère le DSP (qui n'accepte qu'un
      programme à la fois, par exemple pour utiliser l'éditeur t.racks), puis arrête
      l'application pour tout le monde. Le DSP garde ses réglages.
    </dd>
    <dt>Ce navigateur</dt>
    <dd>
      <em>Se déconnecter</em> quitte l'application sur cet appareil seulement ; le serveur continue de
      tourner.
    </dd>
  </dl>
</section>

<section id="help-audio">
  <h2>Les réglages audio expliqués</h2>
  <p>
    Chaque <strong>entrée</strong> (A–D) est un signal qui arrive ; chaque
    <strong>sortie</strong> (1–8) alimente un amplificateur. Le DSP traite les entrées, les
    envoie vers les sorties (routage), puis traite à nouveau chaque sortie.
  </p>
  <dl>
    <dt>Niveaux et vumètres (dBu)</dt>
    <dd>
      Les niveaux sont en dBu. Les vumètres montent jusqu'à +20 dBu, le maximum que le DSP
      supporte : <strong>CLIP</strong> s'allume quand un signal l'atteint et sature. Couleurs :
      vert jusqu'à 0 dBu, jaune jusqu'à +6, orange jusqu'à +12, rouge au-delà. Le niveau passe
      en orange quand un compresseur agit, en orange foncé quand un limiteur agit, en rouge en
      cas de clip. <strong>SIG</strong> s'allume tant qu'une voie porte du signal (au-dessus de
      −60 dBu, réglable dans Réglages).
    </dd>
    <dt>Gain</dt>
    <dd>Le volume de la voie, en dB (−60 à +12). 0 dB laisse le niveau tel quel.</dd>
    <dt>Mute</dt>
    <dd>Coupe le son de la voie (ses réglages sont conservés).</dd>
    <dt>Phase (Ø)</dt>
    <dd>
      Inverse la polarité du signal. Utile quand deux enceintes (par exemple un sub et un
      satellite) s'annulent autour de leur fréquence de coupure : essayez, et gardez ce qui sonne
      le plus plein.
    </dd>
    <dt>Délai (retard)</dt>
    <dd>
      Retarde le signal, réglé en millisecondes ou en mètres (la distance parcourue par le son
      pendant ce temps). Sert à aligner des enceintes placées à des distances différentes du
      public, pour que leurs sons arrivent ensemble. Les − / + à côté
      d'<em>Auto</em> zooment le curseur : ils choisissent où il s'arrête, de 2 ms (réglage fin) au
      maximum du DSP ; <em>Auto</em> suit les délais réglés (10 ms au moins). Un délai au-delà de la fin du curseur
      (») se modifie avec ses propres − / + ou en le tapant.
    </dd>
    <dt>Filtres (passe-haut / passe-bas)</dt>
    <dd>
      Un filtre <strong>passe-haut</strong> (high-pass) enlève ce qui est sous sa fréquence (par
      exemple les graves envoyés à un petit satellite) ; un <strong>passe-bas</strong>
      (low-pass) enlève ce qui est au-dessus (par exemple les aigus envoyés à un sub). Ensemble,
      ils répartissent le son entre les enceintes (filtrage actif). La pente indique la raideur
      de la coupure (6 à 48 dB par octave) et sa forme : BW (Butterworth), BL (Bessel) ou LR
      (Linkwitz-Riley, le choix habituel pour raccorder deux enceintes). <em>Off</em> désactive
      le filtre et garde sa pente pour quand il est réactivé.
    </dd>
    <dt>EQ (égaliseur paramétrique)</dt>
    <dd>
      Jusqu'à 8 bandes sur les entrées, 9 sur les sorties, chacune renforçant ou atténuant une
      plage de fréquences. Une bande a un <strong>type</strong> (Peak : une cloche autour de sa
      fréquence ; Low / High Shelf : tout ce qui est en dessous / au-dessus ; LP / HP :
      passe-bas / passe-haut ; Allpass : ne change que la phase), une
      <strong>fréquence</strong>, un <strong>gain</strong> (+ renforce, − atténue) et un
      <strong>Q</strong> (la largeur : un Q élevé est étroit, un Q faible est large). Chaque
      bande peut être désactivée, et <em>Bypass</em> désactive tout l'EQ.
    </dd>
    <dt>GEQ (égaliseur graphique)</dt>
    <dd>Sur les entrées : 31 bandes fixes, une par tiers d'octave, chacune avec son gain.</dd>
    <dt>Compresseur</dt>
    <dd>
      Sur les sorties. Au-dessus de son <strong>seuil</strong> (threshold), il réduit le niveau
      selon son <strong>ratio</strong> (par exemple 1:4 : 4 dB de plus en entrée donnent 1 dB de
      plus en sortie ; <em>Limit</em> est le plus fort). L'<strong>attaque</strong> (attack) est
      sa vitesse de réaction, le <strong>relâchement</strong> (release) sa vitesse de retour, le
      <strong>knee</strong> la douceur de son entrée en action. CMP s'allume pendant qu'il agit.
      Le graphique montre le niveau qui sort pour chaque niveau qui entre (courbe théorique ; le
      knee du DSP peut différer légèrement), avec le limiteur en pointillés.
      Sur la page d'une voie, sur grand écran, un seul graphique montre les deux, agrandi autour
      des seuils : <em>C</em> marque celui du compresseur, <em>L</em> celui du limiteur. Dans la partie
      plus claire, le niveau ne change pas et l'échelle est plus serrée. Le point blanc est le signal,
      avec un halo quand le compresseur ou le limiteur agit. Le DSP ne mesure le niveau qu'après eux :
      le niveau avant est calculé d'après la courbe. Là où la courbe est plate, il est impossible à
      connaître : le point s'arrête au coude. Pendant l'attaque, le
      niveau peut dépasser la courbe : le point la quitte alors en suivant la ligne pointillée (niveau
      inchangé), et y revient à mesure que le niveau est réduit.
    </dd>
    <dt>Limiteur</dt>
    <dd>
      Sur les sorties : un plafond que le niveau de sortie ne dépasse pas, pour protéger amplis
      et enceintes. LIM s'allume pendant qu'il agit ; s'il reste allumé, le système est trop
      poussé. L'onglet <em>Calcul limiteur</em> calcule un seuil sûr pour vos enceintes.
    </dd>
    <dt>Noise gate</dt>
    <dd>
      Sur les entrées : ferme (coupe) la voie tant que son niveau est sous le seuil, par exemple
      pour supprimer le bruit de fond d'un micro entre deux phrases. Attack, hold et release
      règlent la vitesse d'ouverture, la durée d'ouverture minimale et la vitesse de fermeture.
      Le graphique montre le niveau qui sort pour chaque niveau qui entre : rien sous le seuil,
      aucun changement au-dessus (courbe théorique).
    </dd>
    <dt>Routage</dt>
    <dd>
      Quelles entrées alimentent chaque sortie. Faites glisser une entrée (à gauche) sur une
      sortie (à droite), ou l'inverse, pour les relier ; toucher l'une puis l'autre fait la même
      chose. Pour débrancher, touchez le câble, puis ✕ ; à la souris, un clic droit ou un
      clic molette sur le câble suffit. Les petites cases dans une sortie sont les entrées
      qu'elle reçoit. La matrice, au-dessus des câbles, règle le même routage, entrées en lignes et
      sorties en colonnes : touchez une case pour relier, encore une fois pour débrancher. Un
      changement dans l'une se voit dans l'autre ; utilisez celle qui vous convient. L'interrupteur
      en haut affiche les câbles, les deux, ou la matrice (choix retenu dans ce navigateur).
    </dd>
    <dt>Liens</dt>
    <dd>
      Les voies liées bougent ensemble : un changement sur l'une s'applique à toutes (gain,
      mute, EQ, filtres, dynamiques, delay…), sauf leurs noms et leur routage. Au moment du lien,
      la première voie (le plus petit numéro) est la maîtresse : ses réglages sont copiés sur
      les autres. Sert aux paires stéréo (par exemple les subs gauche et droit). Sous les voies,
      <em>Noms des voies</em> permet de renommer chacune en même temps.
    </dd>
  </dl>
</section>

<section id="help-safety">
  <h2>Bonnes habitudes</h2>
  <ul>
    <li>
      Enregistrez votre configuration dans un preset dès qu'elle sonne bien ; gardez un preset
      libre pour faire des essais.
    </li>
    <li>Baissez le volume avant de gros changements de filtres, d'EQ ou de routage.</li>
    <li>
      Surveillez l'onglet Témoin DJ ou les voyants LIM : un limiteur qui reste allumé veut dire
      qu'il faut baisser.
    </li>
    <li>Verrouillez l'écran d'un appareil laissé sans surveillance.</li>
  </ul>
</section>
