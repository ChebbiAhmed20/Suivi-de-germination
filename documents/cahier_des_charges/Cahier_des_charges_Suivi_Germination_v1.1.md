# Cahier des charges — Système de suivi de germination

**Club ISC** — Projet « Germination Monitoring »

## Comptage automatique des plantules par vision artificielle

Surveillance des plateaux de semis en pépinière, comparaison des commandes jour après jour et alerte précoce en cas de retard de levée.

| | |
|---|---|
| **Version** | 1.1 — mise à jour avec les décisions techniques et l'avancement (voir [Historique](#historique-des-versions)) |
| **Date** | 22 décembre 2026, avancement mis à jour le 24 décembre (v1.0 : 17 décembre 2026) |
| **Porteur du projet** | Club ISC |
| **Statut** | Document de référence — à valider en réunion de lancement |
| **Destinataires** | Membres de l'équipe projet, encadrants, pépinière partenaire |

*Document interne — usage du club*

---

## Historique des versions

| Version | Date | Changements |
|---|---|---|
| 1.0 | 17/12/2026 | Version initiale établie à partir du plan (version 0) |
| 1.1 | 22/12/2026 | Décisions matérielles : Raspberry Pi 5 = serveur + IA, ESP32 = contrôle, connexion 4G (pas de Wi-Fi). Plateau de référence : polystyrène blanc, alvéoles rondes ; taille et culture **variables**. Méthode de vision : plateau → **grille automatique** → **score de levée 0–1 par alvéole**, transformé en vide / levée / incertaine par deux seuils, au lieu de la détection de chaque plantule. Modèle indépendant de la culture. Phase actuelle : PC + vidéo du téléphone. Pas de marqueurs aux coins. Jeux de données publics collectés et préparés. Nouvelle section 14 « Avancement » |

---

## Sommaire

1. [Contexte et objectifs](#1-contexte-et-objectifs)
2. [Périmètre et définitions](#2-périmètre-et-définitions)
3. [Acteurs et utilisateurs](#3-acteurs-et-utilisateurs)
4. [Exigences fonctionnelles](#4-exigences-fonctionnelles)
5. [Exigences non fonctionnelles](#5-exigences-non-fonctionnelles)
6. [Architecture technique](#6-architecture-technique)
7. [Technologies retenues](#7-technologies-retenues)
8. [Données et contrats d'interface](#8-données-et-contrats-dinterface)
9. [Matériel nécessaire](#9-matériel-nécessaire)
10. [Critères de validation et recette](#10-critères-de-validation-et-recette)
11. [Contraintes et risques](#11-contraintes-et-risques)
12. [Démarche de réalisation](#12-démarche-de-réalisation)
13. [Organisation, livrables et points à valider](#13-organisation-livrables-et-points-à-valider)
14. [Avancement au 24 décembre 2026](#14-avancement-au-24-décembre-2026)

---

## 1. Contexte et objectifs

> Le projet construit un système qui compte automatiquement les plantules levées dans les plateaux d'une pépinière et alerte l'administration dès qu'une commande prend du retard.

### 1.1 Contexte

Dans la section germination d'une pépinière, chaque commande client correspond à un ou plusieurs plateaux semés. Aujourd'hui, le suivi de la levée se fait à l'œil, plateau par plateau. Un retard de germination est souvent détecté trop tard pour resemer à temps et livrer à la date promise.

### 1.2 Problème à résoudre

- Le comptage manuel est lent, subjectif et non tracé.
- Il n'existe pas d'historique jour par jour pour comparer une commande à elle-même ou à des commandes similaires.
- L'administration n'est pas prévenue automatiquement d'un retard.

### 1.3 Objectifs

1. **Compter** les plantules levées par plateau (et si possible par alvéole) à partir de la vidéo d'une caméra.
2. **Comparer** chaque commande avec la veille et avec des commandes similaires (même culture, même type de plateau, même âge).
3. **Alerter** tôt l'administration quand une commande est en dessous de la levée attendue.
4. **Stocker peu** : garder les chiffres et seulement les images qui demandent l'attention d'un humain.
5. **Embarquer** à terme le système sur un chariot mobile avec capteurs, et prédire la levée.

### 1.4 Principe directeur

**L'IA d'abord, le chariot en dernier.** On valide d'abord que le modèle de vision compte correctement. Le chariot, les capteurs et la prédiction sont conçus ensuite, à partir des limites mesurées du modèle (hauteur de caméra, vitesse, éclairage nécessaire).

---

## 2. Périmètre et définitions

> La première version vise une seule culture, un seul type de plateau et un comptage par plateau ; le reste est ajouté une fois la précision atteinte.

### 2.1 Inclus dans le projet

- Capture d'images et de vidéo des plateaux (téléphone d'abord, caméra fixe ou Raspberry Pi ensuite).
- Modèle de vision qui trouve le plateau, le découpe en alvéoles et décide pour chaque alvéole si la graine a levé.
- Traitement de la vidéo en direct, sans tout enregistrer.
- Base de données des commandes, plateaux, passages (scans) et images signalées.
- Statistiques : taux de levée, évolution jour par jour, comparaison avec des commandes similaires.
- Site web (PC et téléphone, dans le navigateur, sans installation) et alertes (email, WhatsApp, SMS).
- À terme : chariot mobile, capteurs d'environnement, prédiction de la levée, pilote en pépinière.

### 2.2 Hors périmètre (version 1)

- Diagnostic des maladies ou de la qualité des plants.
- Pilotage automatique de l'irrigation ou du climat.
- Intégration avec le logiciel de gestion commerciale de la pépinière (prévue plus tard via une API).

### 2.3 Définitions

| Terme | Définition retenue |
|---|---|
| **Plateau** | Support de semis à alvéoles, identifié par un code unique. **Plateau de référence : polystyrène blanc, alvéoles rondes.** Le nombre d'alvéoles **varie** selon les commandes (ex. 11 × 20) : le système le détermine automatiquement |
| **Culture** | L'espèce semée **varie** selon les commandes. Le modèle ne reconnaît pas l'espèce : il décide seulement si l'alvéole a levé |
| **Alvéole** | Case du plateau, une graine par alvéole. Repérée par son adresse (ligne, colonne) |
| **Score de levée** | Nombre **p entre 0 et 1** donné par le modèle pour chaque alvéole : proche de 0 = vide, proche de 1 = levée |
| **État d'une alvéole** | Déduit du score par deux seuils (valeurs de départ, à régler sur nos photos) : **vide** si p < 0,30 ; **levée** si p > 0,70 ; **incertaine** entre les deux (envoyée à un humain) |
| **Commande** | Ensemble de plateaux d'une même culture pour un client, avec une date de semis et une date de livraison |
| **Alvéole levée** | La graine a germé : **une racine visible suffit** (pointe blanche sortie de la graine), même sans pousse verte. Une pousse ou des feuilles visibles comptent aussi. Conséquence : la caméra doit voir la racine (≥ 100 px par alvéole sur l'image) et le modèle doit l'apprendre ; un score de couleur verte ne suffit pas |
| **Taux de levée** | Plantules levées ÷ alvéoles semées, en % |
| **Scan** | Un passage de la caméra sur un plateau à une date et une heure données |
| **Image signalée** | Image conservée car le modèle doute ou détecte une anomalie |
| **Vérité terrain** | Comptage manuel fait par une personne sur la même image, servant de référence |
| **Commande en retard** | Commande dont le taux de levée est sous la courbe attendue pour son âge et sa culture |

---

## 3. Acteurs et utilisateurs

| Acteur | Rôle | Ce qu'il utilise |
|---|---|---|
| **Administration de la pépinière** | Reçoit les alertes, suit les commandes, décide de resemer | Tableau de bord PC, alertes WhatsApp / email |
| **Chef de culture / technicien** | Lance les scans, vérifie les images signalées, corrige un comptage | Site web sur téléphone, chariot |
| **Opérateur de saisie** | Crée les commandes et associe les plateaux | Interface web |
| **Équipe projet (Club ISC)** | Développe, entraîne le modèle, maintient le système | Dépôt de code, outils d'annotation, serveur |
| **Annotateurs** | Étiquettent les images pour l'entraînement | Roboflow (CVAT / Label Studio en alternative) |

---

## 4. Exigences fonctionnelles

> Le système doit couvrir sept fonctions, de la capture à l'alerte ; chaque exigence a un identifiant pour la traçabilité et la recette.

**Priorité :** `P1` indispensable pour la démo · `P2` attendu pour le pilote · `P3` amélioration

### 4.1 Capture (CAP)

| ID | Exigence | Priorité |
|---|---|---|
| CAP-01 | Capturer photos et vidéos d'un plateau vu de dessus, à hauteur, angle et éclairage fixes | P1 |
| CAP-02 | Accepter plusieurs sources : téléphone, webcam USB, caméra Raspberry Pi, flux RTSP | P1 |
| CAP-03 | Verrouiller exposition, mise au point et résolution pendant un scan | P1 |
| CAP-04 | Associer chaque scan à un plateau et une commande (saisie, QR code ou code-barres) | P2 |
| CAP-05 | Horodater chaque capture et noter le jour de croissance (J+n depuis le semis) | P1 |

### 4.2 Vision et comptage (VIS)

| ID | Exigence | Priorité |
|---|---|---|
| VIS-00 | **Calibrer la caméra une fois** : la caméra est fixée sur le bras du chariot et regarde les plateaux **en biais**. Son angle et la déformation de l'objectif sont mesurés avec un damier imprimé posé à plat sur la table ; toutes les images sont ensuite corrigées de la même façon. À refaire seulement si le bras est déplacé | P1 |
| VIS-01 | Trouver le contour du plateau **sans marqueurs** (modèle de segmentation) et redresser l'image (correction de perspective) | P1 |
| VIS-02 | **Compter automatiquement les lignes et les colonnes** du plateau redressé (les alvéoles se répètent à intervalle régulier : mesure de cet intervalle), puis découper la grille. Si le comptage n'est pas fiable (plateau très feuillu, image floue), l'image est signalée | P1 |
| VIS-03 | **Donner un score de levée p (0 à 1)** à chaque alvéole à partir de son image découpée en pleine résolution, quelle que soit la culture | P1 |
| VIS-03b | Déduire l'état (vide / levée / incertaine) du score par deux seuils réglables sans réentraîner le modèle | P1 |
| VIS-03c | **Alvéoles coupées** : une alvéole dont une partie sort de l'image (plus de 20 % de sa surface) est marquée « coupée » : elle n'est **jamais notée ni comptée**, le taux de levée est calculé sur les alvéoles visibles, et le résultat est signalé « plateau incomplet ». Les alvéoles entières fixent seules la grille ; les lignes coupées sont ajoutées ensuite avec le même pas. S'il y a **plusieurs plateaux** sur la photo, chacun est compté séparément. En vidéo, on garde de préférence l'image où le plateau est entier | P1 |
| VIS-03d | **Tolérance autour de l'alvéole** : chaque alvéole est jugée sur une image qui la montre **au centre avec une demi-alvéole de bordure** (les voisines). Le modèle répond seulement pour l'alvéole du centre : une feuille ou une racine qui penche vers la voisine est comptée pour l'alvéole d'où elle sort | P1 |
| VIS-06 | **Séparer des plateaux qui se touchent** : **reporté**. Pour l'instant, des plateaux côte à côte peuvent être traités comme une seule zone ; la priorité est le comptage vides / levées | P3 |
| VIS-04 | Produire pour chaque plateau : grille détectée (lignes × colonnes), nombre d'alvéoles levées, vides, incertaines et coupées, somme des scores (comptage attendu), score et état de chaque alvéole | P1 |
| VIS-05 | Appliquer la règle temporelle : une alvéole levée la veille reste levée ; une forte baisse de score (ex. 0,95 → 0,10) est signalée pour vérification | P1 |
| VIS-05b | Entraîner un détecteur YOLO sur l'image entière comme **méthode de comparaison** ; garder la méthode la plus précise sur nos plateaux | P2 |
| VIS-06 | Signaler les cas douteux (confiance faible, plateau mal cadré, flou) et garder l'image | P1 |
| VIS-07 | Mesurer une taille approximative des plantules pour suivre la croissance | P3 |

### 4.3 Pipeline vidéo en direct (VID)

| ID | Exigence | Priorité |
|---|---|---|
| VID-01 | Traiter le flux vidéo en temps réel sans enregistrer la vidéo complète | P1 |
| VID-02 | Choisir automatiquement la meilleure image d'un plateau (nette, centrée, complète) ; seule cette image passe par la grille et la classification | P1 |
| VID-03 | Envoyer le résultat au serveur sous forme de JSON | P1 |
| VID-04 | Fonctionner hors ligne et renvoyer les résultats quand le réseau revient | P2 |
| VID-05 | Garder les vidéos de calibration (passage lent le long du banc) pendant la phase de collecte de données | P1 |

### 4.4 Gestion des commandes et plateaux (CMD)

| ID | Exigence | Priorité |
|---|---|---|
| CMD-01 | Créer, modifier et clôturer une commande (client, culture, variété, date de semis, date prévue) | P1 |
| CMD-02 | Associer des plateaux à une commande avec leur type et le nombre d'alvéoles semées | P1 |
| CMD-03 | Suivre le cycle de vie : semée → en germination → levée → livrée / resemée | P2 |
| CMD-04 | Permettre à un technicien de corriger un comptage et garder la trace de la correction | P2 |

### 4.5 Statistiques (STA)

| ID | Exigence | Priorité |
|---|---|---|
| STA-01 | Calculer le taux de levée par plateau et par commande | P1 |
| STA-02 | Comparer avec la veille (gain de plantules en 24 h) | P1 |
| STA-03 | Construire une courbe de référence par culture et type de plateau à partir de l'historique | P2 |
| STA-04 | Comparer une commande à des commandes similaires (même culture, même âge, même saison) | P2 |
| STA-05 | Prédire le taux de levée final et la date de levée complète | P3 |

### 4.6 Alertes (ALR)

| ID | Exigence | Priorité |
|---|---|---|
| ALR-01 | Déclencher une alerte si le taux de levée est sous le seuil attendu pour l'âge de la commande | P1 |
| ALR-02 | Envoyer l'alerte par email ; WhatsApp Business et SMS (Twilio) en option | P1 |
| ALR-03 | Indiquer dans l'alerte : commande, plateaux concernés, taux mesuré vs attendu, image | P1 |
| ALR-04 | Paramétrer les seuils et les destinataires par culture | P2 |
| ALR-05 | Envoyer un rapport quotidien récapitulatif | P2 |

### 4.7 Interface (IHM)

| ID | Exigence | Priorité |
|---|---|---|
| IHM-01 | Tableau de bord : liste des commandes avec statut (normal, à surveiller, en retard) | P1 |
| IHM-02 | Fiche commande : courbe de levée jour par jour, comparaison avec la référence | P1 |
| IHM-03 | Vue plateau : image annotée (alvéoles vides en rouge, plantules détectées) | P2 |
| IHM-04 | File des images signalées à valider ou corriger par un humain | P2 |
| IHM-05 | Interface adaptée au téléphone (responsive), en français | P1 |
| IHM-06 | Comptes utilisateurs avec rôles (admin, technicien, lecture seule) | P2 |

---

## 5. Exigences non fonctionnelles

> Les valeurs ci-dessous sont des cibles de départ proposées ; l'équipe les confirme ou les ajuste lors de la réunion de lancement.

| Domaine | Exigence | Cible proposée |
|---|---|---|
| **Précision du comptage** | Erreur moyenne par plateau comparée au comptage manuel | ≤ 3 % des alvéoles (ex. ≤ 6 alvéoles sur 220) |
| **Précision par alvéole** | Score de levée sur le jeu de test protégé (nos plateaux), avec les seuils retenus | Rappel ≥ 0,95 sur « vide » et sur « levée » ; part d'« incertaine » ≤ 5 % |
| **Grille automatique** | Lignes × colonnes trouvées sur le jeu de test | Exactes sur ≥ 98 % des plateaux ; les autres sont signalés, jamais comptés faux en silence |
| **Détection du plateau** | Modèle de segmentation du plateau, mAP@0.5 (masque) | ≥ 0,90 |
| **Jours mesurés** | Jours de croissance où la précision est vérifiée | J+2 à J+7 (à confirmer par culture) |
| **Vitesse** | Traitement d'un plateau (meilleure image → toutes les alvéoles classées) | ≤ 2 s par plateau sur le Raspberry Pi 5 (objectif ≈ 1 s) |
| **Fréquence vidéo** | Images analysées par seconde par le détecteur de plateau sur le Pi | ≥ 5 images/s |
| **Stockage** | Volume conservé | Chiffres + images signalées seulement ; < 5 % des images capturées |
| **Délai d'alerte** | Entre le scan et l'alerte | ≤ 15 min |
| **Disponibilité** | Serveur pendant les heures de travail de la pépinière | ≥ 99 % |
| **Robustesse** | Conditions de la serre | Humidité élevée, poussière, lumière variable : boîtier protégé (IP54 min.) et éclairage d'appoint |
| **Sécurité** | Accès aux données | Comptes avec mot de passe, HTTPS, sauvegarde quotidienne de la base |
| **Traçabilité** | Modèles et données | Chaque résultat garde la version du modèle ; jeux de données versionnés (v1, v2…) |
| **Maintenabilité** | Code | Dépôt Git unique, README, tests sur les fonctions de comptage et de statistiques |
| **Coût** | Matériel et services | Privilégier l'open source et le matériel disponible au club |
| **Ergonomie** | Utilisation en serre | Boutons larges sur téléphone, 3 clics max. pour voir l'état d'une commande |

---

## 6. Architecture technique

> **Remplacé le 25/12/2026.** Le comptage, le serveur, les rapports et le chat tournent sur **le PC**. Le Raspberry Pi du chariot prend seulement les photos et les mesures. Le prototype utilise le téléphone comme caméra. Voir [les deux architectures](../../final_architecture/ARCHITECTURE.md). Le texte ci-dessous est la décision du 22/12/2026, gardée pour mémoire.

> Tout tourne dans la pépinière, sur un Raspberry Pi 5 qui est à la fois **le modèle d'IA et le serveur**. Un ESP32 s'occupe du contrôle matériel. Il n'y a pas de Wi-Fi dans la section germination : la connexion vers l'extérieur passe par un **routeur 4G**.

**Phase actuelle (priorité) : le modèle.** Le premier prototype tourne **sur un PC**, avec **un téléphone qui diffuse la vidéo en direct** vers ce PC. Le Raspberry Pi, l'ESP32 et le chariot viennent ensuite ; les choix ci-dessous sont la cible, pas la phase en cours.

**Décisions (v1.1) :**

| Élément | Décision | Reste à préciser |
|---|---|---|
| Phase 1 (maintenant) | PC + vidéo en direct du téléphone (application de caméra IP par Wi-Fi du téléphone ou USB) | Mesurer la latence de bout en bout |
| Raspberry Pi 5 (cible) | Fait tourner les modèles **et** le serveur (API, base de données, tableau de bord, alertes) | Pi embarqué sur le chariot ou fixe : à décider selon la latence mesurée (recommandation : sur le chariot, voir ci-dessous) |
| ESP32 (idée) | Relié à des **encodeurs sur les roues** : connaît la vitesse du chariot et la distance parcourue. D'autres capteurs pourront être ajoutés | Non décidé ; hors priorité actuelle |
| Réseau | Routeur 4G pour les alertes, l'accès à distance et les sauvegardes. Le Pi garde tout en local si la 4G coupe | Opérateur, forfait, couverture dans la serre |
| Liaison Pi ↔ ESP32 | Série USB/UART (simple) ; MQTT sur le réseau local du routeur si plusieurs ESP32 | — |

```mermaid
flowchart TB
    subgraph SERRE["Section germination (pépinière)"]
        CAM["Caméra<br/>Téléphone (phase données), puis caméra du chariot<br/>Vue de dessus, réglages verrouillés"]
        ESP["ESP32<br/>Moteurs du chariot, éclairage<br/>Capteurs (température, humidité, lumière)"]
        subgraph PI["Raspberry Pi 5 : IA + serveur"]
            VIS["Vision<br/>1. YOLO-seg : trouve le plateau<br/>2. Redressement + grille automatique<br/>3. Score de levée 0–1 par alvéole<br/>4. Seuils : vide / levée / incertaine"]
            API["API FastAPI"]
            DB["Base de données<br/>Commandes, plateaux, scans,<br/>état de chaque alvéole,<br/>images signalées"]
            STAT["Statistiques + alertes<br/>Taux de levée, veille, référence"]
            DASH["Tableau de bord web"]
            VIS --> API --> DB
            API --> STAT
            DB --> DASH
        end
        CAM --> VIS
        ESP <-- "série / MQTT" --> API
        R4G["Routeur 4G"]
        PI --- R4G
    end

    subgraph EXT["Extérieur (via 4G)"]
        ALR["Alertes<br/>Email, WhatsApp, SMS"]
        USR["Administration<br/>Tableau de bord à distance"]
        BAK["Sauvegarde quotidienne<br/>de la base"]
    end

    subgraph TRAIN["Entraînement (hors ligne, PC / Colab)"]
        DS["Données publiques +<br/>nos photos annotées (Roboflow)"] --> TR["Entraînement YOLO-seg<br/>+ classifieur d'alvéoles"] --> EXP["Export NCNN"]
    end

    R4G --> ALR
    R4G <--> USR
    R4G --> BAK
    EXP -. "nouveau modèle déployé" .-> VIS
    DB -- "images signalées corrigées" --> DS
```

*Figure 1 — Architecture v1.1 : le Pi fait l'IA et le serveur, l'ESP32 le contrôle, la 4G relie à l'extérieur*

Le flux : la caméra filme, le Pi trouve le plateau, choisit la meilleure image, la découpe en alvéoles et classe chaque alvéole ; le résultat est enregistré dans la base locale ; les statistiques déclenchent les alertes, envoyées par la 4G. Les images douteuses corrigées par un humain reviennent à l'entraînement, et chaque nouveau modèle est redéployé sur le Pi. Pendant la phase de collecte de données, les photos et vidéos du téléphone sont traitées sur un PC.

**Points d'attention liés à ce choix :**

- Un seul appareil fait tout : si le Pi tombe en panne, tout s'arrête. Prévoir une sauvegarde quotidienne de la base par la 4G et une carte de rechange prête.
- La base de données doit être sur un **SSD** (NVMe), pas sur la carte microSD, qui s'use vite avec des écritures fréquentes.
- L'accès au tableau de bord depuis l'extérieur passe par la 4G : utiliser un tunnel sécurisé (par exemple Tailscale ou Cloudflare Tunnel) plutôt que d'ouvrir un port.
- Si le Pi est sur le chariot, il ne sert le tableau de bord que lorsqu'il est allumé : à décider avec le point « chariot ou fixe ».

**Pi sur le chariot ou fixe : comparaison pour la latence**

| | Pi sur le chariot | Pi fixe dans la serre |
|---|---|---|
| Trajet de la vidéo | Caméra → Pi par câble : quasi nul | Vidéo envoyée sans fil du chariot au Pi : il faut un réseau local rapide (le routeur 4G peut le fournir) |
| Latence | La plus faible | Plus élevée et variable (compression + réseau) |
| Si le réseau coupe | Le comptage continue | Le comptage s'arrête |
| Ce qui part du chariot | Un petit JSON par plateau | Toute la vidéo |
| Tableau de bord | Disponible seulement quand le chariot est allumé (ou copie des résultats vers un serveur fixe) | Toujours disponible |

**Recommandation :** Pi sur le chariot pour la vision (latence et robustesse), éventuellement avec une petite machine fixe ou un service en ligne pour garder le tableau de bord toujours accessible. À confirmer après avoir mesuré la latence en phase 1.

**Encodeurs et identification des plateaux :** si l'ESP32 connaît la distance parcourue, le système sait **quel plateau** est sous la caméra (position le long du banc × ordre des plateaux). Cela pourrait remplacer les QR codes ou étiquettes.

---

## 7. Technologies retenues

> La pile repose sur Python pour l'IA et le serveur, et sur des outils open source ; la technologie recommandée est celle à prendre par défaut.

| Couche | Technologie recommandée | Alternatives | Pourquoi |
|---|---|---|---|
| **Langage principal** | Python 3.11+ | — | Standard de l'IA, même langage pour modèle et serveur |
| **Traitement d'image** | OpenCV | PlantCV, scikit-image | Redressement du plateau, découpage en grille, flou, couleur |
| **Baseline sans IA** | OpenCV + seuillage couleur (indice d'excès de vert ExG) | PlantCV | Premier compteur simple pour avoir une référence avant le deep learning |
| **Détection du plateau** | Ultralytics YOLO segmentation (taille n : `yolo11n-seg` ou plus récent) | — | Trouve le contour du plateau sans marqueurs |
| **Score des alvéoles** | Classifieur à 2 classes (vide / levée) dont la probabilité « levée » sert de score 0–1 : Ultralytics YOLO classification (`yolo11n-cls`), images 128 × 128 : l'alvéole au centre + une demi-alvéole de bordure (VIS-03d) | MobileNetV3 (PyTorch) | Petit, rapide sur le Pi ; MobileNet si la licence AGPL d'Ultralytics pose problème |
| **Grille automatique** | OpenCV + NumPy : profil d'intensité ou autocorrélation du plateau redressé → espacement des alvéoles → lignes × colonnes | Détection des trous ronds (HoughCircles) | Fonctionne quel que soit le nombre d'alvéoles |
| **Détecteur de comparaison** | Ultralytics YOLO détection (taille n) sur l'image entière | RT-DETR | Seulement pour comparer avec la méthode par alvéole (VIS-05b) |
| **Entraînement** | PyTorch + Google Colab / Kaggle (GPU gratuit) | PC avec GPU du club | Pas besoin d'acheter un GPU au début |
| **Choix de l'image** | Meilleure image par plateau (netteté + plateau complet) | ByteTrack (si besoin de suivi) | Le comptage se fait par adresse d'alvéole : pas de double comptage possible |
| **Annotation** | Roboflow (déjà utilisé pour les jeux publics) | CVAT, Label Studio | Une boîte par alvéole, export YOLOv8 direct |
| **Préparation des données** | Script `computer_vision/scripts/build_cell_dataset.py` (Pillow) | — | Fusionne toutes les sources en un jeu par alvéole avec un fichier `manifest.csv` de traçabilité |
| **Gestion des données** | Roboflow (versions) + dossiers versionnés | DVC | Versionner v1, v2… et protéger le jeu de test |
| **Suivi des expériences** | MLflow ou Weights & Biases | Tableur partagé | Comparer les entraînements et garder les métriques |
| **Backend / API** | FastAPI | Flask, Django | Rapide, documentation automatique, validation des JSON (Pydantic) |
| **Base de données** | PostgreSQL sur le Pi (SSD) | SQLite (prototype, ou si le Pi manque de mémoire) | Fiable, requêtes statistiques ; tourne sur le Pi 5 |
| **Images signalées** | Dossier serveur ou MinIO (compatible S3) | Google Drive | Peu d'images grâce au principe « stockage minimal » |
| **Statistiques** | pandas, NumPy, SciPy | — | Courbes de référence, comparaisons |
| **Prédiction** | scikit-learn (régression, Gradient Boosting) | Prophet, LightGBM | Prédire la levée finale à partir des premiers jours et des capteurs |
| **Interface v1** | Grafana ou Metabase branché sur PostgreSQL | Streamlit | Tableau de bord en quelques jours, sans coder de front |
| **Interface v2** | **Site web** React (Vite) + Tailwind, responsive (PC et téléphone), ouvert dans le navigateur | — | Un seul site pour tous, rien à installer ni à mettre à jour sur les téléphones |
| **Alertes** | Email (SMTP) | WhatsApp Business API, Twilio SMS | Email gratuit d'abord ; WhatsApp très utilisé par les équipes terrain |
| **Tâches planifiées** | APScheduler ou Celery + Redis | cron | Rapport quotidien, recalcul des statistiques |
| **Embarqué** | Raspberry Pi 5 (IA **et** serveur) + export NCNN | Jetson Orin Nano, Coral TPU | Inférence et serveur sur place, hors ligne |
| **Contrôle** | ESP32 (moteurs, éclairage, capteurs) | Arduino | Temps réel matériel, décharge le Pi |
| **Communication** | Pi ↔ ESP32 : série USB/UART ; MQTT si plusieurs nœuds. Vers l'extérieur : HTTPS via routeur 4G | — | Pas de Wi-Fi dans la serre |
| **Accès à distance** | Tunnel sécurisé (Tailscale ou Cloudflare Tunnel) | VPN | Ouvrir le tableau de bord sans exposer le Pi |
| **Identification** | QR code / code-barres (pyzbar, OpenCV) | RFID | Associer automatiquement scan et commande |
| **Capteurs** | DHT22 / SHT31 (température, humidité), BH1750 (lumière), sonde d'humidité du substrat, reliés à l'ESP32 | — | Données d'entrée pour la prédiction |
| **Déploiement** | Docker + docker-compose | VPS, PC du club | Même environnement pour tous |
| **Collaboration** | GitHub (dépôt + Projects), Discord ou WhatsApp | GitLab, Trello, Notion | Code, tâches et discussions au même endroit |

---

## 8. Données et contrats d'interface

> Trois contrats doivent être figés avant de coder : le JSON d'un résultat de comptage, le schéma de la base et le nommage des images. Ils permettent à l'équipe IA et à l'équipe backend de travailler en parallèle.

### 8.1 JSON d'un résultat de comptage

```json
{
  "scan_id": "2026-12-17T08-30-12_T0042",
  "order_id": "CMD-2026-118",
  "tray_id": "T0042",
  "grid": {"rows": 11, "cols": 20, "auto": true},
  "crop": "tomate",
  "growth_day": 4,
  "timestamp": "2026-12-17T08:30:12+01:00",
  "count": 187,
  "empty_cells": 28,
  "unsure_cells": 5,
  "cut_cells": 0,
  "visible_cells": 220,
  "emergence_rate": 0.850,
  "expected_count": 189.4,
  "thresholds": {"empty": 0.30, "sprouted": 0.70},
  "confidence": 0.93,
  "cells": [ {"row": 1, "col": 1, "score": 0.97, "state": "sprouted", "prev_score": 0.91} ],
  "flagged": false,
  "flag_reason": null,
  "frame_ref": null,
  "model_version": "tray-seg-v1 / cell-cls-v1",
  "device_id": "cart-01"
}
```

### 8.2 Schéma de la base (première version)

> **Mis à jour le 24/12/2026 :** le schéma à utiliser est [`prototype/server/schema.sql`](../../prototype/server/schema.sql). Le code QR est maintenant celui de la **commande** (valable jusqu'à la livraison), plus celui du plateau ; les mesures des capteurs sont liées au passage. Le tableau ci-dessous est la première idée.

| Table | Champs principaux | Rôle |
|---|---|---|
| `crops` | id, nom, variété, levée attendue (%), jours de levée attendus | Référentiel des cultures |
| `tray_types` | id, nb alvéoles, lignes, colonnes, dimensions (mm) | Référentiel des plateaux |
| `orders` | id, client, crop_id, date de semis, date prévue, statut | Commandes |
| `trays` | id, order_id, tray_type_id, code QR, alvéoles semées | Plateaux physiques |
| `scans` | id, tray_id, horodatage, jour de croissance, count, confidence, model_version, device_id | Un résultat par passage |
| `cell_results` | scan_id, ligne, colonne, score (0–1, vide si coupée), état (vide / levée / incertaine / coupée) | Détail par alvéole (**obligatoire** : sert à la règle temporelle VIS-05) |
| `flagged_frames` | id, scan_id, chemin de l'image, raison, statut de validation | Images à vérifier |
| `corrections` | id, scan_id, utilisateur, ancien / nouveau comptage, date | Traçabilité des corrections |
| `alerts` | id, order_id, type, message, canal, date d'envoi | Historique des alertes |
| `sensor_readings` | id, device_id, type, valeur, horodatage | Capteurs (fin de projet) |
| `notes` | id, objet lié, auteur, texte | Remarques terrain |

### 8.3 Nommage des images et structure du jeu de données

**Nom de fichier (photos du protocole de capture) :** `<plateau>_<culture>_D<jour>_<AAAA-MM-JJ>_<HHMM>_<type>.jpg`

**Exemple :** `T03_tomate_D07_2026-12-28_1005_top.jpg` — types : `top` (vue de dessus), `tiltA` / `tiltB` (inclinées), `close1` (gros plan), `var` (conditions variées), `vid` (vidéo, `.mp4`).

**Structure actuelle du dossier projet :**

```text
cart/
  README.md                         # carte du projet
  documents/cahier_des_charges/            # ce document (.md v1.1) + PDF d'origine (v1.0)
  computer_vision/documentation/                 # fonctionnement du modèle, données, utilisation, plan
    img/
  computer_vision/collecte_photos/
    protocole_detaille/             # protocole de capture complet (page web)
    guide_simple/                   # guide en images pour l'opérateur (page web)
  computer_vision/donnees/
    README.md                       # sources, licences, correspondance des classes
    revue_des_jeux_de_donnees/      # page de revue et de notation des jeux publics
    rf_broccoli_seedling_v1/        # jeux publics bruts (format YOLOv8)
    rf_cabai_v3/
    rf_plug_tray_v9/
    rf_plant_trays_v1/              # contours de plateau (détecteur de plateau)
    kaggle_logiqs_plugs/            # licence non commerciale
    own_white_foam/                 # NOS photos annotées (à venir)
    cells/                          # jeu par alvéole généré par le script
      {train,val,test}/{empty,sprouted}/*.jpg
      holdout_unsure/               # nos alvéoles « incertaines » (réglage des seuils)
      manifest.csv  summary.json
    cells_grid/                     # mêmes alvéoles, découpées comme une vraie grille
    photos_brutes/                  # (à venir) photos du protocole de capture
      raw/<date>/  trays.csv  counts.csv  notes.txt
  computer_vision/scripts/                       # préparation des données, figures
  computer_vision/modele/                        # le modèle, version par version
    v0/                             # géométrie + score de vert (sans IA)
    v1/                             # grille automatique
    v2/                             # plateau automatique, chaîne complète
    v3/                             # classifieur d'alvéoles entraîné
```

Le découpage train / val / test se fait **par plateau ou par session**, jamais image par image, pour éviter qu'un même plateau apparaisse dans l'entraînement et dans le test.

---

## 9. Matériel nécessaire

> Le projet démarre avec un téléphone et un PC ; le matériel embarqué n'est acheté qu'après avoir mesuré ce dont le modèle a besoin. L'inventaire exact du club reste à faire.

| Étape | Matériel | Usage | Remarque |
|---|---|---|---|
| **Début** | Smartphone récent (≥ 12 MP, mode pro pour verrouiller l'exposition) | Premières photos et vidéos | Mesurer la résolution minimale pour voir une plantule à J+1 |
| **Début** | Support fixe (trépied ou potence) + niveau à bulle | Hauteur et angle constants | Hauteur de départ : 60 cm (voir guide photo), à ajuster au premier essai puis figer |
| **Début** | Panneau LED ou ring light, fond neutre | Éclairage constant | Éviter les ombres dures |
| **Début** | Plateaux identiques à ceux de la pépinière (**polystyrène blanc, alvéoles rondes, ≈ 11 × 20**), substrat, graines | Plateaux de test au club | Semis décalé pour avoir tous les âges en même temps |
| **Développement** | PC portable du club ; GPU gratuit (Colab / Kaggle) | Entraînement et serveur de test | GPU local facultatif |
| **Embarqué** | Raspberry Pi 5 (8 Go) + SSD NVMe (HAT M.2) + carte microSD + alimentation officielle 27 W + refroidissement actif | IA **et** serveur (API, base, tableau de bord) | SSD pour la base de données ; Jetson Orin Nano si le Pi est trop lent |
| **Contrôle** | ESP32 (+ drivers moteurs, relais d'éclairage selon le besoin) | Chariot, éclairage, capteurs | Périmètre exact à définir |
| **Embarqué** | Raspberry Pi Camera Module 3 (12 MP, autofocus), HQ Camera ou webcam USB 1080p | Capture vidéo | Choix selon la résolution mesurée |
| **Chariot** | Chariot à roues, bras réglable, batterie (powerbank USB-C PD), boîtier étanche | Passer au-dessus des rangées | Dimensions selon les allées de la pépinière |
| **Identification** | Étiquettes QR code résistantes à l'eau | Lier plateau et commande | Imprimables au club ; à valider avec la pépinière |
| **Capteurs** | DHT22 ou SHT31, BH1750, sonde d'humidité capacitive, reliés à l'ESP32 | Mesurer l'environnement | Fin de projet |
| **Réseau** | **Routeur 4G** + carte SIM avec forfait données (pas de Wi-Fi dans la section germination) | Alertes, accès à distance, sauvegardes, mises à jour | Vérifier la couverture 4G dans la serre ; mode hors ligne obligatoire |

---

## 10. Critères de validation et recette

> Le système est accepté quand il compte aussi bien qu'une personne sur un jeu de test que personne n'a utilisé pour l'entraînement, et quand une alerte arrive à temps sur un retard réel.

| Test | Méthode | Critère de réussite |
|---|---|---|
| **Précision du comptage** | Comparer le comptage du modèle au comptage manuel sur le jeu de test protégé, par jour de croissance | Erreur moyenne ≤ cible fixée (ex. 3 %) sur chaque jour mesuré |
| **Accord annotateurs** | Deux personnes étiquettent le même échantillon | Écart < 2 % ; sinon la règle d'annotation est clarifiée |
| **Vidéo en direct** | Passer la caméra sur 10 plateaux connus | Même résultat qu'en photo, à 1 plantule près, sans double comptage |
| **Vitesse embarquée** | Chronométrer sur le Raspberry Pi | ≤ 2 s par plateau |
| **Alerte** | Simuler une commande en retard (plateau à moitié semé) | Alerte reçue en ≤ 15 min avec les bonnes informations |
| **Interface** | Un technicien de la pépinière utilise le site web sans aide | Trouve l'état d'une commande en moins de 1 min |
| **Pilote** | 2 à 4 semaines en pépinière réelle | Précision maintenue ; au moins un retard détecté avant l'œil humain |

Chaque étape se termine par une revue courte : résultat mesuré contre la cible, puis décision **go / no-go**.

---

## 11. Contraintes et risques

| Risque | Impact | Parade |
|---|---|---|
| **Plantules trop petites à J+1 / J+2 pour être vues** | Comptage faux au début | Mesurer la résolution nécessaire ; viser la précision à partir de J+2 ou J+3 |
| **Caméra en biais (bras du chariot)** | Fond des alvéoles caché par les parois, feuilles qui semblent dans l'alvéole voisine, racines invisibles côté éloigné | Calibration une fois (VIS-00), grille au niveau du substrat, bordure autour de chaque alvéole (VIS-03d), angle le plus faible possible (≤ 20–30°) |
| **Plateaux qui se touchent vus comme un seul** | Grille décalée au niveau de l'écart entre deux plateaux | Accepté pour l'instant (VIS-06 reporté) ; à surveiller sur nos photos |
| **Feuilles qui se chevauchent dans les plateaux denses** | Sous-comptage | Raisonner par alvéole (levée oui/non) plutôt que par plante |
| **Lumière variable en serre** | Baisse de précision | Éclairage d'appoint, augmentation de données, images variées à l'entraînement |
| **Plateaux du club différents de ceux de la pépinière** | Modèle qui ne se transfère pas | Copier exactement plateau, substrat et culture ; ré-entraîner sur données réelles |
| **Trop peu de données étiquetées** | Modèle faible | Semis décalés, données publiques en pré-entraînement, données synthétiques si besoin |
| **Fuite du jeu de test** | Précision surestimée | Test protégé, découpage par plateau / session |
| **Raspberry Pi trop lent** | Pas de temps réel | Modèle YOLO nano, export NCNN / ONNX, résolution réduite, ou Jetson |
| **Humidité et eau d'arrosage** | Panne matérielle | Boîtier étanche, câbles protégés |
| **Pas de Wi-Fi, 4G instable ou coupée** | Alertes retardées | Tout est calculé et stocké sur le Pi ; file d'attente locale et envoi différé |
| **Aucun jeu public avec des plateaux en polystyrène blanc** | Modèle qui se transfère mal | Données publiques pour le pré-entraînement seulement ; ajustement et test sur **nos** photos |
| **Classes déséquilibrées** (≈ 4,5 « levée » pour 1 « vide » dans les données publiques) | Modèle qui dit trop souvent « levée » | Rééquilibrage, suivi de la matrice de confusion, plus d'alvéoles vides dans nos photos |
| **Feuilles de l'alvéole voisine qui débordent** | « Vide » classé « levée » | Juger le centre de l'alvéole ; exemples annotés dans nos photos ; classe « incertaine » |
| **Plateau trouvé sans marqueurs** | Grille décalée | Détecteur de plateau entraîné sur nos plateaux blancs ; contrôle visuel de la grille sur les images signalées |
| **Grille automatique fausse** (plateau très feuillu, alvéoles cachées, tailles variables) | Comptage faux | Mesure de l'espacement sur les bords du plateau ; contrôle de cohérence (lignes × colonnes plausibles, espacement régulier) ; sinon image signalée, jamais de comptage silencieux |
| **Score mal étalonné** (0,8 ne veut pas dire 80 %) | Seuils mal placés | Régler les seuils sur nos photos annotées ; revoir après chaque nouvelle culture |
| **Un seul Pi pour l'IA et le serveur** | Panne ou surcharge = tout s'arrête | SSD, refroidissement, sauvegarde quotidienne via 4G, carte de rechange ; mesurer la charge |
| **Licences** (Ultralytics AGPL-3.0, jeu Kaggle CC BY-NC-SA) | Blocage en cas d'usage commercial | Usage club : OK. Usage commercial : licence Ultralytics ou MobileNet, sans le jeu Kaggle |
| **Disponibilité des membres (examens)** | Retards | Tâches courtes, réunion par étape, binômes sur chaque module |

---

## 12. Démarche de réalisation

> On construit le projet en sept étapes, chacune avec un résultat mesurable ; une étape ne démarre que si la précédente atteint sa cible.

### Étape 1 — Se mettre d'accord *(1 à 2 semaines)*

Visiter la pépinière : photographier les plateaux, noter les cultures, le nombre d'alvéoles, la levée attendue et le cycle d'une commande. Choisir **une** culture à croissance rapide (ex. laitue, tomate ou chou). Fixer par écrit la définition de « levée » et la cible de précision. Créer le dépôt GitHub, le tableau de tâches et figer les contrats de la section 8.

### Étape 2 — Produire des données *(3 à 4 semaines)*

Semer 8 à 12 plateaux au club, en décalant les semis de 1 à 2 jours pour avoir tous les âges en même temps. Photographier et filmer chaque plateau matin et soir avec un protocole fixe (hauteur, lumière, réglages verrouillés). Compter à la main pour la vérité terrain. En parallèle, chercher des jeux publics (Kaggle, Roboflow Universe, articles DeepSeedling et ADS-YOLO) pour le pré-entraînement.

*Avancement (22/12) :* protocole de capture et guide photo illustré prêts ; jeux publics collectés et préparés (voir section 14). **Reste : démarrer la série de photos sur nos plateaux.**

### Étape 3 — Étiqueter *(en parallèle de l'étape 2)*

Écrire un guide d'annotation d'une page avec exemples. Annoter dans **Roboflow** : contour du plateau, et **une boîte par alvéole** avec l'état vide / levée / incertaine. Faire annoter un échantillon par deux personnes et comparer. Isoler un jeu de test (au moins 2 plateaux entiers) que personne ne touche ensuite.

### Étape 4 — Construire le modèle *(3 à 4 semaines)*

- a. **Baseline sans IA** : OpenCV redresse le plateau, découpe la grille, et un seuil de vert (ExG) décide si chaque alvéole a levé. Ce chiffre sert de référence.
- b. **Détecteur de plateau** (YOLO segmentation) entraîné sur plant-project-trays, puis sur nos plateaux.
- c. **Classifieur d'alvéoles** pré-entraîné sur le jeu public par alvéole (`computer_vision/donnees/cells`), puis ajusté sur nos photos.
- d. **Méthode de comparaison** : détecteur YOLO sur l'image entière.
- e. **Mesure** sur le jeu de test protégé (nos plateaux), jour par jour ; on garde la méthode qui bat la baseline et atteint la cible.

### Étape 5 — Passer à la vidéo et au serveur *(3 à 4 semaines · sous-équipes en parallèle)*

- a. **Équipe IA** : lire le flux, choisir la meilleure image par plateau, la découper et classer les alvéoles, envoyer le JSON, garder seulement les images douteuses.
- b. **Équipe backend** : API FastAPI sur le Raspberry Pi qui reçoit le JSON, base PostgreSQL, calcul du taux de levée, règle temporelle, comparaison avec la veille et avec la courbe de référence, envoi des alertes par la 4G.
- c. **Équipe interface** : tableau de bord Grafana / Metabase d'abord, puis site web React responsive.

### Étape 6 — Intégrer et faire une démo *(1 à 2 semaines)*

Brancher toute la chaîne : téléphone ou webcam → modèle → API → base → tableau de bord → alerte. Montrer la démo à la pépinière avec un retard simulé.

### Étape 7 — Aller sur le terrain *(4 à 8 semaines)*

- a. Collecter des images réelles en pépinière et ré-entraîner (fine-tuning).
- b. Exporter les modèles vers le Raspberry Pi (NCNN), y installer le serveur, relier l'ESP32, lire les QR codes des plateaux.
- c. Concevoir le chariot d'après les limites mesurées : hauteur, vitesse de passage, éclairage.
- d. Ajouter les capteurs et un modèle de prédiction entraîné sur l'historique.
- e. Pilote de quelques semaines, puis bilan avec la pépinière.

*Durée totale estimée : 5 à 7 mois à temps partiel pour une équipe de 6 à 10 membres. Ces durées sont indicatives et seront ajustées après chaque revue.*

---

## 13. Organisation, livrables et points à valider

### 13.1 Équipes proposées

| Pôle | Missions | Compétences |
|---|---|---|
| **Données et agronomie** | Semis, protocole de capture, comptage manuel, lien avec la pépinière | Rigueur, notions d'agronomie |
| **Vision / IA** | Baseline OpenCV, entraînement YOLO, pipeline vidéo, export embarqué | Python, OpenCV, PyTorch |
| **Backend et statistiques** | API, base de données, statistiques, alertes | Python, FastAPI, SQL |
| **Interface** | Tableau de bord, site web (PC et téléphone) | React, UX |
| **Matériel** | Raspberry Pi, caméra, chariot, capteurs | Électronique, mécanique |
| **Coordination** | Planning, réunions, documentation | Organisation |

### 13.2 Réunions et rapports

Une réunion a lieu à la fin de chaque étape. Chaque membre remplit un rapport court :

| Rubrique | Contenu attendu |
|---|---|
| **Fait** | Ce qui a été terminé, avec un lien (commit, notebook, image) |
| **Chiffres** | Métriques ou résultats mesurables |
| **Bloqué** | Ce qui manque, et auprès de qui |
| **Suite** | Ce qui sera fait ensuite |
| **Suggestions** | Idées et risques identifiés |
| **Non fait** | Ce qui a glissé, et pourquoi |

### 13.3 Livrables

- [ ] Cahier des charges validé et inventaire du matériel *(v1.1 rédigée, à valider)*
- [x] Protocole de capture (version détaillée + guide photo illustré)
- [ ] Guide d'annotation
- [x] Revue des jeux de données publics
- [x] Jeu public préparé par alvéole (pré-entraînement)
- [ ] Jeu de données v1 sur nos plateaux, avec jeu de test protégé
- [ ] Rapport de comparaison baseline vs modèle IA, par jour de croissance
- [ ] Pipeline vidéo produisant le JSON
- [ ] API, base de données et alertes déployées (Docker)
- [ ] Tableau de bord PC et téléphone
- [ ] Démo intégrée
- [ ] Version embarquée et chariot
- [ ] Rapport du pilote en pépinière

### 13.4 Points à valider avec la pépinière et l'équipe

**Réglés en v1.1 :**

- ~~Y a-t-il du Wi-Fi dans la section germination ?~~ → **Non**, mais une connexion existe : routeur 4G.
- ~~Quel type de plateau pour commencer ?~~ → **Polystyrène blanc, alvéoles rondes.** Le nombre d'alvéoles **varie** : la grille est trouvée **automatiquement** (option B retenue).
- ~~Quelle culture ?~~ → **Elle varie.** Le modèle ne reconnaît pas l'espèce, il donne seulement un score de levée.
- ~~Quelle définition de « levée » ?~~ → **Une racine visible suffit** (voir 2.3). Les alvéoles « racine seule » sont annotées « levée ».
- ~~Combien de classes ?~~ → **Un score 0–1** (modèle à 2 classes) ; « incertaine » vient des seuils, pas de l'annotation.
- ~~Quel rôle pour le Raspberry Pi ?~~ → **IA et serveur à la fois** ; l'ESP32 fait le contrôle.

- ~~Où tourne le premier prototype ?~~ → **Sur un PC, avec la vidéo en direct d'un téléphone.** Priorité actuelle : le modèle.
- ~~Rôle de l'ESP32 ?~~ → **Idée retenue pour plus tard :** encodeurs sur les roues (vitesse, distance parcourue), autres capteurs possibles. Non prioritaire.

**Encore ouverts (pour la phase modèle) :**

1. Quelles cultures et quelles tailles de plateau mettre dans les photos de test ? *(en avoir plusieurs, pour que le modèle et la grille automatique soient testés sur la variété réelle)*
2. Valeurs des deux seuils du score (départ : 0,30 et 0,70) : à régler sur nos photos annotées
3. Résolution des photos : vérifier sur nos plateaux qu'une racine est visible à ≥ 100 px par alvéole (sinon photographier plus près ou par moitié de plateau)
4. Latence acceptable entre le passage du téléphone / chariot et le résultat ? (à mesurer en phase 1)

**Ouverts, mais pas prioritaires :**

5. Quelle erreur de comptage est acceptable pour la pépinière ?
6. Qui reçoit les alertes, par quel canal, et à partir de quel retard ?
7. Comment identifier le plateau : QR code, étiquette, ou position donnée par les encodeurs ?
8. Raspberry Pi sur le chariot ou fixe ? (recommandation : sur le chariot, à confirmer après mesure de la latence)
9. Quels autres capteurs sur le chariot ?
10. Quel matériel le club possède-t-il déjà ? Couverture 4G dans la serre ?

### 13.5 Validation du document

| Rôle | Nom | Date et signature |
|---|---|---|
| Responsable du projet (Club ISC) | | |
| Encadrant | | |
| Représentant de la pépinière | | |

---

## 14. Avancement au 24 décembre 2026

> L'étape 2 (données) est bien engagée côté données publiques ; il manque maintenant nos propres photos, qui sont la donnée la plus importante.

### 14.1 Réalisé

| Élément | Résultat | Fichier |
|---|---|---|
| Revue des jeux publics | 8 sources examinées et notées par l'équipe, puis d'autres cherchées sur Roboflow et Kaggle | `computer_vision/donnees/revue_des_jeux_de_donnees/` (page interactive) |
| Protocole de capture | Version détaillée (matériel, hauteur, cadrage, vidéo, planning, comptages manuels, nommage) | `computer_vision/collecte_photos/protocole_detaille/index.html` |
| Guide photo illustré | Version simple en images pour l'opérateur : tenue du téléphone, bonne photo, 8 erreurs, vidéo | `computer_vision/collecte_photos/guide_simple/index.html` |
| Jeux publics téléchargés | 5 jeux : brocoli (plateau blanc), Cabai (stades précoces), plug-tray, plant-project-trays (contours), Kaggle (licence NC) | `computer_vision/donnees/` + `computer_vision/donnees/README.md` |
| Jeu par alvéole | ≈ 16 900 images 128 × 128, alvéole au centre + bordure (train : 3 408 vides / 8 266 levées ; val : 555 / 551 ; test : 1 223 / 2 872), séparées par plateau, plus 3 144 « incertaines » à part | `computer_vision/donnees/cells/`, script `computer_vision/scripts/build_cell_dataset.py` |
| Documentation technique | Fonctionnement du modèle, préparation des données, utilisation du jeu | `computer_vision/documentation/01_model_pipeline.md`, `computer_vision/documentation/02_dataset_preparation.md`, `computer_vision/documentation/03_using_the_dataset.md` |
| Modèle V0 | Coins cliqués, grille saisie, score de vert par alvéole (sans IA) ; testé sur des plateaux publics | `computer_vision/modele/v0/` |
| Modèle V3 | Classifieur d'alvéoles entraîné trois fois sur les données publiques. Sur 1 473 alvéoles de test Cabai découpées comme une vraie grille : 86 à 88 % des levées et 97 % des vides reconnues (objectif : 95 %). **Pas encore testé sur nos plateaux** | `computer_vision/modele/v3/` |
| Modèle V1 | Grille automatique : hors photos fisheye, 71 plateaux de test justes sur 79, 8 « non trouvée », 0 fausse (coins exacts) | `computer_vision/modele/v1/` |
| Modèle V2 | Plateau automatique, chaîne complète sans clic : objectif normal : 77 plateaux de test justes sur 79, 2 refusés, 0 faux ; fisheye : 36 sur 44, 7 refusés, 1 faux | `computer_vision/modele/v2/` |

### 14.2 Jeux publics : bilan

| Source | Statut |
|---|---|
| Brocoli (Roboflow), Cabai (Roboflow), plug-tray v9 (Roboflow), plant-project-trays (Roboflow) | Téléchargés, CC BY 4.0 |
| Germination Seedling Detection (Kaggle) | Téléchargé, **CC BY-NC-SA** (non commercial) |
| INRAE RGB-D 2025 (doi:10.57745/AMFJTK) | Public, entrepôt en maintenance le 22/12 : à réessayer |
| Plant Methods 2020 (Angers) | Données sur demande : courriel préparé, non envoyé |
| Cannabis, Université du Costa Rica | Données non trouvées en téléchargement : contacter les auteurs si besoin |
| Missing Seedling, riz UAV, Aarhus | Écartés (champ, drone, plante isolée) |

**Constat :** aucun jeu public n'utilise de plateau en polystyrène blanc à alvéoles rondes. Les données publiques servent au pré-entraînement ; la précision finale sera mesurée uniquement sur nos plateaux.

### 14.3 Prochaines actions

*Plan détaillé des versions du modèle (V0 à V5) et des tâches du site web en parallèle : [documents/work_plan.md](../work_plan.md).*

| # | Action | Responsable |
|---|---|---|
| 1 | Démarrer la série de photos : 8–10 plateaux, chaque jour de J0 à ≈ J14, + vidéos | Pôle données |
| 2 | ~~Entraîner un premier classifieur d'alvéoles sur le jeu public~~ **Fait le 24/12/2026 (V3)** | Pôle IA |
| 3 | ~~Entraîner le détecteur de plateau (plant-project-trays)~~ **Fait le 24/12/2026 (V2)** | Pôle IA |
| 4 | Écrire le script complet photo → plateau → grille → classification → comptage **Fait le 24/12/2026 sur photos publiques (V2)** | Pôle IA |
| 5 | Annoter nos photos dans Roboflow (une boîte par alvéole) et isoler 2 plateaux de test | Pôle données |
| 6 | Ajuster et tester sur nos plateaux ; comparer avec la baseline ExG et le détecteur entier | Pôle IA |
| 7 | Répondre aux points ouverts de la section 13.4 (Pi sur chariot ou fixe, rôle de l'ESP32, grille exacte, culture) | Équipe + pépinière |
